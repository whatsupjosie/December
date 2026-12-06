# Studio debugging, 2026-12-06

Branch: claude/studio-debug-2026-12-06, started from main-assembly at b5a7d30. Nothing is merged. Code commit: b4e34cf.
Labels: RAN = I ran it and saw the result. READ = I read the code. GUESS = my reasoning, not checked.

Request (Josie): "Continue to troubleshoot and debug Studio."
Scope I took: the Studio-area tests (38 test files: production25d, studio25d, recording, participant audio, guest, clacker, pause, capture, studio console). Not the whole suite.

## Fixed

1. Stopping a take took about 20 seconds on a computer without a graphics card. This is why two tests had been red since November 13:
   - tests/test_participant_audio_browser.py::test_two_peers_mix_controls_separate_durable_stems_and_original_server_export
   - tests/test_admitted_guest_recording_browser.py::test_independently_admitted_guests_mix_record_reconnect_and_export (it runs the first one inside it)
   Cause (RAN): the Studio redraws the 3D stage up to about 30 times a second (static/production25d_app.js, function frame). Drawn in software, each redraw is a 50 to 60 ms task, so the page's thread was busy nearly all the time. Every save step after Stop (settle, read, assemble, save) waits for the thread. Timed in the page: stop took 19 to 21 seconds, against the test's 20 second limit. With the redraw loop slowed to about 2.5 per second just before Stop, the same stop took 0.1 seconds.
   Fix: from the moment the program encoder is told to stop until the take is saved, the stage redraws at most 4 times a second (state.finalizingTake, SAVE_FRAME_MS = 250). It is cleared when saving ends and when a new take starts. No encoder needs a frame after that point (READ).
   Result (RAN): the two-peer test passed 3 of 3 (about 28 s each, against 48 s or more before); the guest test passed in the group run.
   Side effect to know about: for the few seconds a take is being saved, the Program and Preview pictures, and the feed published to the shared switcher, update about 4 times a second instead of 30. On a fast computer the save takes well under a second, so it should not be noticeable. NOT checked on a real graphics card or on Windows.
   Not added: a test that checks the 4-a-second limit directly. The two tests above are the regression check.

## Found, not fixed

2. Pete's mouth cannot be seen moving, because his model is broken. tests/test_studio_pete_speech.py::test_pete_speaks_and_returns_to_neutral times out waiting for the picture to change.
   RAN: speech starts in 0.5 s and the jaw value rises, but the drawn picture is identical with the jaw open or closed (0 pixels differ). The jaw shape itself is in the file and works: drawing the face mesh alone, 155 pixels change. Hiding node_pelvis_mesh alone makes the mouth change show (76 pixels), so the pelvis mesh is drawn over his face.
   RAN: a picture of Pete as drawn (with and without the pelvis) shows the body parts scattered, the legs and forearms detached, and a large pelvis shape covering the torso and head. This matches the earlier report that his model has identity bind matrices and inside-out meshes. The model file is unchanged since the test was written (blob b0b21ea0bf12fcc1e6d33dd1916cc9716e3ba51e at both 6707e7c and now), so I do not know how the test passed on the earlier machine. GUESS: it was checking something else, or ran on a different model.
   Not changed: she has said there is no good Pete 3D model and to treat it as her call. Choices: rebuild Pete's skin (the re-rig tool that fixed Walking girl may apply), or cast a different avatar for the speech test. Hiding the pelvis in code would hide the fault, not fix it, and I did not do it.

3. FIXED (second fix, requested by Josie 2026-12-06): tests/test_recording_modes_e2e.py::test_data_only_records_no_picture_every_sound_and_the_show_data failed about 1 run in 3 here: the sound file is 7.06 s and the test allows 7.0 s for a take stopped at 6.0 s (RAN: 2 passes, 1 fail on 3 repeats; the failing value was 7.061333 both times it failed). It fails the same way without my change. GUESS: the encoder's stop takes just over a second on this 2-processor machine; I did not find an app fault. I did not widen the limit. If you want it widened, 8.0 would still catch a runaway file.

## Not a fault

4. tests/test_studio25d_capture_browser.py::test_full_browser_process_crash_preserves_take_in_reopened_profile failed here only because this workspace's Playwright (1.56) wanted a browser build that is not installed. With a folder of links to the installed build (PLAYWRIGHT_BROWSERS_PATH), all 8 tests in that file passed (RAN). Nothing to change in the repo.

## What was run

- RAN: 38 Studio-area test files, with the fix: 266 passed, 8 skipped, 3 failed (items 2, 3 and 4 above). The same three failed without the fix (RAN, with the change stashed).
- NOT RUN: the rest of the suite (the Studio group is about 280 of roughly 3,400 tests), Windows and PowerShell 5, a real graphics card, a real microphone.
- Environment: 2 processors, no graphics card, Chrome 158, Playwright 1.56. Tests need PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/google-chrome and PUBCAST_DATA_DIR pointing at a scratch folder (booting on the repo's own data folder rewrites the tracked Alex vessel file).

## Next

- Her decision on item 2 (Pete's model).
- Her decision on item 3 (widen the limit or leave it).
- Run the same two recording tests on her laptop to see whether the save was ever slow there.

## Update: item 3 fixed, item 2 dropped

- Item 2 (Pete's model): Josie said not to worry about it; the model will not be used again. Nothing changed.
- Item 3, real cause (RAN, timed with a scratch test): ModeTake.end stopped each camera's sound file one after another, after the picture files. A later camera's sound kept recording past the end of the take: the second file ended 0.17 to 0.62 s after the stop call and was up to 7.06 s long for a take stopped at 6.0 s. One slow encoder would also have held every source behind it back (up to 8 + 5 s). It was a real defect, not only a tight test.
- Fix: modules/recording_modes.py, ModeTake.end now closes picture segments, every sound source and the microphone in one asyncio.gather, then collects media in the old order. Every stop is tried before any failure is raised.
- After (RAN): sound files end 0 to 0.32 s after the stop call; longest file 6.74 s (was 7.06). The data-only test passed 5 of 5 repeats (was failing 1 in 3). New unit test tests/test_recording_modes_unit.py::test_sound_sources_and_microphone_are_stopped_together_not_one_after_another failed on the old code (stops began 0.80 s apart) and passes now.
- Regression (RAN): 85 passed across test_recording_modes_e2e (all modes, pause included), test_recording_modes_unit, test_capture_engine_safety, test_recording_pipeline_e2e, test_camera_capture_cleanup, test_segmented_capture_and_preservation, test_studio_console_action_routes, test_studio_console_actions.
- NOT tested: Windows, more than two cameras, a real microphone take (the microphone path was changed the same way; READ and covered by the shared code, not run against a real input).
- Remaining spread: the two files still differ by about 0.1 s from encoder jitter. The files also start 0.1 to 0.6 s before the start call returns (they begin when the encoder is launched); this was not changed.
