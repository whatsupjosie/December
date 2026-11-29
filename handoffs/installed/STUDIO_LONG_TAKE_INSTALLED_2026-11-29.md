# Installed: Studio long-take acceptance harness (2026-11-29)

**Status: installed in main-assembly as `tools/acceptance/studio_long_take.py` and proven by a real 2-minute run of the whole path. The full 30-minute take has NOT been run. Copied to Parts-Live-Archive as `studio-long-take/`.**

## What it is

An acceptance harness, not a feature. It starts the real host and the 2.5D studio in a real browser, starts a production, records the Program, and every minute checks that the recording kept growing (non-empty chunks only go up). At the end it stops, reloads the page, reopens the saved take, plays it, downloads it and measures it with `ffprobe`: the decoded video packets must span at least the length of the take.

It is run on purpose, by path (the file is not named `test_*.py`, so a normal test run does not collect it):

PowerShell 5:
- `$env:PUBCAST_LONG_TAKE_MINUTES = "2"` (optional; 1 to 240, default 30)
- `$env:PUBCAST_EVIDENCE_DIR = "C:\some\folder"` (optional; keeps the exported `studio-long-take.webm`)
- `python -m pytest -qs tools/acceptance/studio_long_take.py`

It needs a browser Playwright can launch, and `ffprobe` on the path.

## Where it came from

parts-assembly item 15. The exact Beyond-October blob `45d34e44d7516cf60207ca1e8ba3596874141419`, introduced at `884c1cd` on `codex/main-debug-20261119` and retained at `eacde8753402447e3454b07622fb2fcec8dd17e7` on `integration/main-debug-union-trial-2026-11-20`. It imports six helpers from `tests/test_production25d_browser.py` (`production_browser`, `production_server`, `recorder_chunks`, `studio`, `wait_for_actors`, `wait_for_media_chunk`); all six exist in main-assembly.

## What was changed from the original, and why

Three changes, all found by running it:

1. **Length is now `PUBCAST_LONG_TAKE_MINUTES`, default 30.** Without this the only way to try it was a 30-minute run. The default behaves as the original did; every check scales with the setting (growth each minute, and packet span of at least minutes times 60 seconds instead of the fixed 1800).
2. **A bug in how it read `ffprobe`'s answer.** It asked for `-of csv=p=0`, which on this machine's ffprobe prints a trailing comma after each value (`0.000000,`), so `float()` crashed with `ValueError` after the take had already been recorded and downloaded. It had never been run end to end, so this had not been seen. It now asks for one plain value per line, skips `N/A`, and fails with a clear message if there are no video packets at all.
3. Its docstring says the above.

## How it was proven (Nov 29, Linux cloud computer, Python 3.13, Playwright 1.56.0, real Chromium)

- First run, 2 minutes: the take recorded and downloaded (4,518,791 bytes), then the harness failed on the `ffprobe` parse (change 2). Reading the same saved file with the fixed parse: 745 video packets spanning 122.495 seconds.
- Second run after the fix, 2 minutes, whole path: passed. Chunks 114 after minute 1 and 227 after minute 2; the take reopened after reload and played; the download was 4,456,678 bytes; 732 video packets spanning 122.909 seconds (needed at least 120); no page errors. 1 passed in 182 seconds.

## Not tested, and what to know

- **The 30-minute take.** Not run, as before. Only 2 minutes were. A longer run can fail in ways a short one cannot (memory growth, chunk handling over time, storage), which is what the harness is for.
- Windows and PowerShell 5, and `ffprobe` on a Windows path.
- As written in parts-assembly item 15, the harness assumes the default Program recording path and a 1280-pixel playback width. In production proof, reconcile those assumptions against each selected recording mode and keep the exported WebM beside its timing numbers. That was not done here.

## Where it plugs in

Nowhere. It is a tool; nothing imports it.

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

For this part: it is a tool under `tools/acceptance/`, not a pytest test, so the whole-suite run does not exercise it. Its proof is the 2-minute run described above; the suite only shows that adding the file broke nothing.

