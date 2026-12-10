# Installed: participant microphone generation guard (2026-12-10)

Integration run, Phase B row 1. Ledger: `handoffs/INTEGRATION_RUN_2026-12-09.md` on `parts-assembly`.
By Claude (Opus 5.5), session https://claude.ai/code/session_013UWB22nvWkZD1tA3TZUG46.

Labels: RAN = run and seen. READ = opened and read.

## What and why

`static/participant_audio.js`, `join()`: each microphone track got an `ended` listener that always called `close()`. After DISCONNECT and CONNECT with a new microphone, a late `ended` from the old track closed the new connection. The listener now closes only if the connection is still open, still the same generation, and still using that microphone (`!this.closed && generation === this.generation && this.stream === media`). READ: `close()` increments `this.generation` and clears `this.stream`, so a retired microphone's event fails the check.

Provenance: branch `participant-audio-generation-fix`, commits `e0198edc` and `75662704` (2026-12-05), base `4c211415`. Main-assembly had no version of this guard (READ: its line 75 still had the unguarded listener).

## Readiness test (the ledger's five points)

1. Its own words: no handoff. The commits say nothing held or blocked. The only other mention (READ) is `handoffs/CRICKET_PLAN_2026-12-04.md` in main-assembly, listing it as "NOT RUN".
2. Her words: participant microphones are an existing feature of hers. The change keeps a reconnected participant connected and adds nothing new.
3. Merge: clean, no conflicts, onto main-assembly `914ee969`. Merge commit `27c0d7ca`.
4. Tests (RAN, Linux sandbox, two cores, no GPU):
   - `tests/test_participant_audio_generation.cjs`: passes merged; fails on clean main-assembly (expected false, got true). So it catches the bug.
   - Node: merged 8 of 8 (`test_participant_pcm_diagnostics.cjs` plus the new test); clean 7 of 7 (without the new test).
   - Python, all six participant-audio files (`test_participant_audio.py`, `test_participant_audio_browser.py`, `test_participant_audio_resilience.py`, `test_admitted_guest_recording_browser.py`, `test_clacker_recording_browser.py`, `test_speech_limits.py`), with real Chromium: merged 24 passed, 2 failed. The same two fail on clean main-assembly at the same assertion: `test_participant_audio_browser.py:127`, which checks that every recorded track is pre-fader, complete and tied to the take. They are `test_two_peers_mix_controls_separate_durable_stems_and_original_server_export` and `test_independently_admitted_guests_mix_record_reconnect_and_export` (which runs the first one's body). Evidence: `evidence/two_recording_tests_clean.txt` and `_merged.txt`, and their browser error logs.
   - Why those two fail (RAN, measured on clean main-assembly, `evidence/capture_save_timing_clean.log`): in both copies the studio stopped the recording itself with "Local saving cannot keep up. Recording stopped to preserve available media." `static/production25d_capture.js` stops a take once more than 8 chunks or 8 MB wait to be saved. Chunks were small (under 0.5 MB waiting in total) and arrived about once a second per recorder. Each save (SHA-256 then IndexedDB) took 2.0 to 3.7 seconds inside the studio page, so the queue passed 8 about 14 seconds into the take. The same kind of save on an idle page in the same browser took 1.4 ms (median of 20; 12 ms at most). So in this sandbox the busy studio page starves its own saving. What exactly takes the time was not pinned down. Not checked on Josie's laptop. Earlier handoffs record the same two tests failing on untouched main-assembly since at least 2026-11-29 (`handoffs/installed/DIRECTOR_DOCK_INSTALLED_2026-11-29.md`, "Not looked into"); the last recorded pass is 2026-11-13 (`handoffs/RECORDING_ENDURANCE_2026-11-13.md`).
   - `test_speech_limits.py::test_a_muted_persons_microphone_is_read_but_not_passed_to_the_mixer` hung once in the long clean run (waiting at line 162). Run alone afterwards: 3 of 3 passed on clean, 3 of 3 on merged. Cause of the one hang not established. The merge changes no Python.
   - Browser launch here needs `PLAYWRIGHT_CHROMIUM_EXECUTABLE` pointed at a small launcher that adds `--no-sandbox` (the sandbox runs as root, where Chrome's own sandbox can't start). Without it all 8 browser tests are skipped, not passed.
   - After the runs: no changed files in either copy; Alex vessel blob still `96fa66a728d07d5ff43b0d3d7fc17a466765cec1`.
5. Real path (RAN, `evidence/real_path_row1.py`, results `evidence/real_path_clean.json` and `_merged.json`): the real host (`uvicorn main:app`, sign-in enforced), the real director page (`production25d.html`: START PRODUCTION, OPEN AUDIO DESK) and the real participant page (`participant_audio.html`) in Chromium, using the page's own buttons: CONNECT MICROPHONE, DISCONNECT, CONNECT MICROPHONE again with a new microphone, then the old microphone's `ended` event.
   - Clean main-assembly `914ee969`: the participant was cut off ("Disconnected. Microphone contribution is off.") and the director's peer count fell to 0. The bug, on the real page.
   - Merged `27c0d7ca`: the participant stayed connected on the new microphone, and the director kept the peer. Ending the current microphone still disconnected them (peer count 0).
   - No page errors on either.
   - Not real: the microphones were test tones, and the `ended` event was sent by hand (`dispatchEvent`); a physical unplug isn't possible here. No model is involved in this feature.

## Not tested

Windows and PowerShell 5, phones, a real microphone, a real unplug, a browser other than Chromium.

## Manual

New entry at the end of `USER_MANUAL.md` (main-assembly `502cc662`): "Sending your microphone to a production (participant audio)". There was no entry for this page before. Its messages were checked against `static/participant_audio.js`, `participant_audio_page.js` and `production25d_audio_panel.js`.
