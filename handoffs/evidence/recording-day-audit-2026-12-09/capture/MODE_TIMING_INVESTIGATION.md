# Mode timing findings from combined acceptance — 2026-12-09

Prepared by `/root/capture_day_audit`. This records actual retained-file evidence and distinguishes the fixture scheduling correction from an unresolved production latency criterion. No production encoder defaults, capture clock, mode cut/pause clock or media tolerance was changed.

## Two distinct failures

The first combined run failed the existing main-camera off-air recording allowance: the first red segment held 7.266 s of media for a 3.6645 s on-air stretch, exceeding the unchanged 3.5 s allowance by 0.1015 s. The next source opened at take time 3.6779, but the old source was not told to stop until 7.2344, after the new encoder produced picture. Its assembled Program was complete at 13.674 s against its recorded expectation of approximately 13.667 s.

The paused case failed on **`paused_seconds=3.455`**, not on Program duration. The Pause request waited behind a cut. Actual pause admission was take time 7.2155; the fixture still sent Resume at its fixed schedule around 10.6701. The file therefore correctly represented a 3.455 s pause. Its assembled Program was 11.208 s against recorded expected duration 11.2 s.

Independent ffprobe and full FFmpeg decode were run on the offending red file and both assembled Programs. Actual durations were 7.266, 13.674 and 11.208 s. All three decoded with exit code zero and empty error output; SHA-256 checks confirmed the originals were unchanged. See `mode-fullrun-independent-media.json` and `mode-fullrun-timing-inspection.json`.

## Narrow pause fixture correction

The test now holds its promised four seconds from the mode's actual recorded pause admission, rather than counting time the request spent waiting for a cut. Its original 3.5–4.5 s pause bound and all Program, pixel, camera-clock and sound assertions are unchanged. The real server and production `web_stream` profile are unchanged.

A fresh isolated run of the two existing tests returned **one pass, one failure**, 59.22 s including host setup. The corrected paused case passed every original assertion and recorded a 4.038 s pause. The unmodified main-camera case still failed the off-air allowance: blue 7.733 s versus 3.685 s on air plus 3.5 s allowed. The complete result is in `mode-current.txt/xml`.

## Target attribution boundary

AST comparison with target `efe62550e2690b1971c1d60beab3332f0418a490` found identical `_first_frame`, `_cut`, `_work`, `set_paused`, live encoder arguments, FFmpeg output builder and capture clock. See `mode-latency-target-preservation.json`. The ownership correction therefore does not contain a latency repair.

An isolated detached target worktree was prepared at `PubCast-mode-baseline-2026-12-09`. Its production files remain byte-identical to that target, verified again after execution. Only the four test transport URLs select loopback explicitly. The host fixture, multicast probe, Program checker and main-camera test are AST-identical to the current test versions. `mode-baseline-prepared.json` records the hashes and scope.

The untouched target reproduced **the same off-air allowance failure: one failed test, 37.38 s**. Its first red source held 7.433 s against an on-air stretch of `3.8933 - 0.1018 = 3.7915` s plus the unchanged 3.5 s allowance, exceeding that allowance by 0.1415 s. The assembled Program was 13.608 s against its recorded frame-quantized expectation of 13.6 s. Its existing Program duration, sampled camera/color and camera-clock checks passed before the later off-air assertion failed. Sound checks after that failing assertion did not run and are not claimed.

This real target comparison establishes that the failed criterion predates today's ownership corrections. It remains a production latency requirement that has not been repaired; an isolated success in a later run would not erase these failures. Keep the original test and bound in final acceptance. `mode-baseline.txt/xml` preserves the actual failure; `mode-baseline-result.json` records its exact saved report, media hashes and post-run unchanged target source.

The installed FFmpeg help was inspected and reports a configurable VP9 lookahead option. No candidate encoder-default change or test-only encoder wrapper was implemented or measured. Production quality/latency policy is outside this ownership correction.
