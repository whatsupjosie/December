# Recording rebuild: why it "failed", and what changed (December 15, 2026)

Written by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026, for the task "Fix the recording rebuild".
Branch: main-assembly. Started from dbeb5c0, then rebased onto af44ca4 (the e-Pete fix pushed meanwhile). Code commit: 109f4b0. Docs commit: the one that adds this file.

## What was asked

The coordinator's morning test run on dbeb5c0 found all 15 tests in tests/test_reconstruction_e2e.py ending with the
rebuild job "failed" instead of "complete", and tests/test_recording_modes_e2e.py
`test_main_camera_records_only_the_camera_on_the_live_screen` failing. Josie: "Start all three". Find the real cause
and fix the program, tested before and after.

## What was broken (verified)

- **The rebuild itself was not shown to be broken.** Every rebuild job failed because this cloud machine has no
  browser to draw the frames. Verified on dbeb5c0 by calling the render host directly:
  `The rendering browser could not start (Playwright's own Chromium): BrowserType.launch: Executable doesn't exist at
  /opt/pw-browsers/chromium_headless_shell-1194/chrome-linux/headless_shell`.
  This machine sets PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers, the folder does not exist, and the browser download is
  blocked on purpose (PLAYWRIGHT_DOWNLOAD_HOST points at a dead address). I did not go around that block.
- **The real bug:** `find_browser()` in modules/reconstruction.py answered "available: Playwright's own Chromium" on
  any non-Windows computer where Playwright was importable, without checking a browser was there. So the server
  accepted every rebuild and each one ended "failed", and the end-to-end test ran and failed instead of skipping with
  the reason. On Windows it likewise said Edge was there without looking.
- Evidence the drawing works when a browser exists (read, not rerun): USER_MANUAL.md says the same 15 checks passed
  15 of 15 on December 7, 2026 in a cloud sandbox with headless Chromium. Since then modules/reconstruction.py
  changed only in d1038c1 (the encoder now ends with the host). The renderer's web files may have changed since
  (5f5e606 and later); that is NOT checked, because nothing here can draw.

## The fix (commit 109f4b0)

`find_browser()` now names a browser only when one is on disk, in this order: `PUBCAST_RENDER_BROWSER` (unchanged);
`PLAYWRIGHT_BROWSERS_PATH` (now finds both layouts of the headless shell); on Windows, Microsoft Edge where
Playwright's msedge channel looks for it; Playwright's own headless Chromium at the revision its own browsers.json
expects, in the folder Playwright itself uses; then a Google Chrome, Chromium or Edge installed the ordinary way (the
module's own docstring already promised Google Chrome). Otherwise it answers "not available" with a plain reason that
names where it looked and how to install one. The render host already refuses with that reason before starting
anything, so a rebuild now ends with the reason, and the end-to-end test skips with it.

Windows keeps its old preference (Edge first). Nothing is installed by the program.

## Tests, before and after

Cloud machine: Linux, 4 cores, Python 3.13, FFmpeg 6.1, packages from requirements.txt and requirements-dev.txt in a
venv (Josie said yes to installing them), Playwright 1.56.0 with no browser.

| | dbeb5c0 (before) | 109f4b0 (after) |
|---|---|---|
| tests/test_reconstruction_find_browser.py (new, 13) | 11 failed, 2 passed | 13 passed |
| test_reconstruction_e2e.py (15) | 15 errors: job "failed" | skipped, with the reason |
| test_reconstruction_sizes, _sound_placement, test_recording_modes_unit | passed (34 with the line above) | passed |
| test_capture_clock_probe, test_performance_capture, test_capture_engine_safety | 43 passed | passed |
| test_recording_modes_e2e.py (11) | 11 passed, 4 runs of 4 | 11 passed |

After, all of those files in one run: 101 passed, 1 skipped; the same again after rebasing onto af44ca4. Real start: `run_reach.py` on Linux,
`/api/reconstruction/capabilities` now reports `"available": false` with the reason, instead of claiming a browser.

## The main-camera test (not changed)

It passed every time it was run alone (4 of 4 on dbeb5c0, once more after) and with three busy programs beside it.
It failed only when I starved the CPU on purpose (eight busy programs on four cores), twice of twice:
`B: picture time drifts by 1.11 s across the cuts`. The take's record showed why: the last blue camera piece took
1.19 s to start recording (the others about 0.1 s), and its picture then sat about a second behind real time for the
rest of the piece, so that stretch of the program came on about a second late. The recorder's timing measure
(capture.py `_ClockProbe`) can only see such a lag if the encoder later catches up, and a starved encoder never does.
I did not change the recorder's timing: no fix could be proved here, and that code is held by many tests. This
morning's failure most likely came from other tests running at the same time. Whether it happens on Josie's laptop
with PubCast and the studio running is on TESTS_A_PERSON_RUNS.md.

## Not checked

- A real rebuild drawing a picture: no browser here.
- Windows, Microsoft Edge, PowerShell 5: not run. The person tests are in TESTS_A_PERSON_RUNS.md.
- The whole test suite: only the rebuild and recording files listed above were run.

## Docs

USER_MANUAL.md, "Rendering a data-only take at a chosen size": new "No browser for rendering" troubleshooting line and
a signed December 15 note. TESTS_A_PERSON_RUNS.md: "The recording rebuild draws a real take on your laptop".
