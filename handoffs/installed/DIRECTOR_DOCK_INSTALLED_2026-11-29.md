# Installed again: Director Dock restore (2026-11-29)

**Status: installed in main-assembly (commit 1bbc818 on `claude/parts-integration-2026-11-29`) and proven in a real browser. Copied to Parts-Live-Archive as `director-dock/`. This replaces the Nov 25 install, which was withdrawn (see `DIRECTOR_DOCK_INSTALLED_2026-11-25.md`).**

## What it is

The Director Dock is the row of "Summon Consoles" buttons on the Control page (Switcher, Audio, Editor, Chyron, Prompter, VTR). Pressing one moves that console into the summoned area; pressing it again puts it back.

## Why it was withdrawn on Nov 25 and what is different now

Her words, as recorded in parts-assembly: "Move it back". The reason given was that it was not proven: it had no tests of its own, and serving its pages is not the same as using them. What would prove it was using the Control Room and the dock in a real browser. That was not possible on Nov 25 because no browser could be run. It is possible now (Chromium 153 and 158 are on the test machine, reached by Playwright 1.56 through a browser-folder alias), so this install comes with real-browser tests.

## Where it came from

pre-dec merge `2d0be28d` (Nov 22, "Merge origin/codex/restore-director-dock into the one-source branch"), which brought in `codex/restore-director-dock` (f66f285, which holds `codex/live-production` 17b29be). This time it was carried onto main-assembly with a real three-way merge of that commit, not by applying the old exported patch (`patches/director-dock/`), because the patch no longer applied.

## What went in, and why it is smaller than the Nov 25 install

The Nov 25 install changed six page files. Three of them (`static/camera_pool_controller.js`, `static/director_switcher.html`, `static/production25d_app.js`) conflicted with main-assembly in seven places. In every one, main-assembly already held the dock's change in a newer, larger form: absolute `/static/` script and worker paths, the `startingProduction` / `endingProduction` / `panicActive` guards on Start and Record, and later voxel, framing and remote-program work on top. Each place was resolved by keeping main-assembly's side. Nothing of main-assembly's was dropped. A fourth file, `static/control_stations.js`, merged with no net change, so it was already there.

What the dock still added, and is now in:

- `static/control.html`: the dock moves out of the Bot Administration panel and into the Control Room itself, as a sibling of the summoned area; its six buttons get `type="button"` and `aria-pressed="false"`, so their state is reported from the first paint and not only after the first press.
- `static/editor_sync_station.js`: the Editor's I, O and Space shortcuts ignore key presses while the keyboard is on a dock button (one line).
- `tests/test_director_dock_browser.py`: new, 4 tests.

## How it was proven (Nov 29, Linux cloud computer, Python 3.13, Playwright 1.56.0, real Chromium, real host)

- The 4 new tests start the real app and sign in as the owner. On untouched main-assembly (c961398) 3 of the 4 fail: the dock is nested inside the Bot Administration panel; the buttons have no type and no pressed state; and pressing I while a dock button has the keyboard marks an In point in the Editor. With this change all 4 pass. The fourth (summoning moves the console in and pressing again puts it back) passes both ways, so it is a guard and not a proof of the change.
- Regression: every test file that names the dock or the Control page (`test_00_integrity`, `test_beefed_up_recovery_wiring` and the new file): 76 passed. `test_control_page_end_to_end` and `test_console_touch_browser`: 51 passed.
- Full-suite comparison before and after: see "Whole test suite" at the end of this file.

## Not tested

- Windows and PowerShell 5.
- A real operator session with a live studio and live cameras.
- The resolution of the seven conflicting hunks was done by reading each one against the common ancestor (the merge shown with its base text), not by a test that exercises the older behaviour. The tests above and the full-suite comparison are what cover it.

## Where it plugs in

`/control`. Nothing outside the page: no routes, no host code.

## Whole test suite

All three installs of 2026-11-29 (Director Dock, slate launcher, studio long-take harness) and the PubPartner calibration test fix are one branch, `claude/parts-integration-2026-11-29`, so they were measured together. Machine: Linux, Python 3.13, 2 CPUs, Playwright 1.56.0 with real Chromium. Command: `python -m pytest -q --timeout=240` over the whole `tests/` folder.

- **Before** (untouched main-assembly c961398): 3553 passed, 5 failed, 14 errors, 11 skipped, 16 subtests passed, 53 minutes. This run shared the machine with my other test runs, so its timing-sensitive results are less reliable.
- **After** (this branch at 4e15ee9, with these handoffs not yet committed): 3570 passed, 6 failed, 14 errors, 11 skipped, 16 subtests passed, 52 minutes, nothing else running.

What changed between them, by test name (compared from the two junit files):
- 18 new tests, all passing: 4 in `tests/test_director_dock_browser.py`, 2 added to `tests/test_studio_slate.py`, 12 in `tests/test_studio_slate_launcher_browser.py`.
- `tests/test_pubpartner_menus_browser.py::test_calibration_answer_and_explicit_approval` failed before and passes after (the test race fixed in 4e15ee9; see `PUBPARTNER_INSTALLED_2026-11-29.md`).
- Two failures appear only in the after run, both timeouts waiting on a page: `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[gif]` (10 s wait) and `tests/test_clacker_recording_browser.py::test_recorded_clacker_is_separate_silent_in_program_and_aligned_to_video` (15 s wait). Run again on their own afterwards, on an idle machine: the 2i GIF test passes on both the branch and untouched main-assembly; the clacker test fails on both (untouched main-assembly too), although it passed in the before run. So this branch did not cause the clacker failure, and its result depends on timing. The 2i GIF failure was seen once and passed on rerun; I did not find its cause, and I have no evidence it comes from this branch, but I did not prove that it does not.

Failing both before and after, so not from this branch:
- 14 errors, all `tests/primp_chromium/test_mirror.py`, at setup: "fixture 'page' not found". That folder needs the pytest-playwright plugin, which is not installed in the test environment, so those 14 tests never ran.
- `tests/test_admitted_guest_recording_browser.py::test_independently_admitted_guests_mix_record_reconnect_and_export` and `tests/test_participant_audio_browser.py::test_two_peers_mix_controls_separate_durable_stems_and_original_server_export`: fail on untouched main-assembly alone too (assertion about source tracks). Not looked into.
- `tests/test_studio_pete_speech.py::test_pete_speaks_and_returns_to_neutral`: fails on untouched main-assembly alone too. This machine has no `flite`, `espeak` or `espeak-ng`, so this is probably the machine, not the code; not confirmed.
- `tests/test_capture_engine_safety.py::test_a_paused_stretch_is_not_in_a_live_cameras_file`: failed in both whole-suite runs and passes on its own (a duration check that missed under load; not looked into).

For this part: its 4 tests are among the 18 new ones; three of the four fail on untouched main-assembly (see above). The Control Room page tests that already existed (`tests/test_control_page_end_to_end.py` and the rest) are in the 3570 and none of them is in the failure lists.

