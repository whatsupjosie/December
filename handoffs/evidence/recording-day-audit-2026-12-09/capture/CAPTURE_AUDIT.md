# Capture audit checkpoint — December 9, 2026

Prepared by ChatGPT. These results are scoped to the capture agent's executed checks; the root agent must pin and verify the final combined tree.

Later same-day follow-ups are recorded in `INDEPENDENT_READY_REVIEW.md` and `MODE_OWNERSHIP_FIX.md`. The latter documents the additional mode startup/stop ownership corrections, their controlled failing/passing regressions, and the frozen source handed to root for combined verification.

## Corrections made

`modules/capture.py` now finishes already-opened encoders if a later source spawn or startup check fails/cancels. Repeated cancellation waits for cleanup, while a cleanup error is logged and ownership remains available for retry. Handles stay in the existing `_active` registry so the ordinary stop path can measure, join and register partial files. A synthetic source remains marked synthetic. A subsequent stop of an already-ended process retains its original stop time instead of inflating the capture window.

Six controlled process-boundary regressions in `tests/test_capture_start_lifecycle.py` failed before the cleanup fix and passed after. Two additional stop-time assertions failed before the follow-on timestamp correction, and the same six tests then passed. These tests substitute process creation, exit and probe results; they are not media acceptance.

`tests/test_capture_engine_safety.py` adds one real FFmpeg test: first source writes PCM audio, second source's spawn is deliberately held, startup is cancelled, the first process finishes, normal stop returns its file, and independent ffprobe/full decode accepts it.

The two local multicast fixtures now select `localaddr=127.0.0.1` for both sender and receiver. Before correction, an ordinary socket multicast join on the default interface failed with ENODEV; explicitly selecting loopback received the actual payload. This fixes a fixture that claimed loopback but never selected it. Production transport handling is unchanged.

The now-executable fault suite exposed a wrong test comparison: it compared assembled Program duration to take stop time, ignoring the existing Program origin. Existing ordinary mode acceptance already subtracts that origin. Before changing this assertion, the actual fault file was independently probed and decoded: 5.774 seconds + origin 0.911 seconds = take stop 6.6735 seconds within 11.5 ms. Red camera frames and the 3.062546-second black tail were independently observed. The fault assertion now applies the same origin contract without widening its 0.6-second tolerance, and adds full Program decode plus red-picture/black-tail pixel checks. Assembly production code is unchanged.

## Executed results

| Run | Result |
| --- | --- |
| New lifecycle tests before cleanup correction | 6 failed |
| New lifecycle tests after cleanup correction | 6 passed |
| Stop-time assertions before timestamp correction | 2 failed, 4 deselected |
| Final six lifecycle tests | 6 passed, 3.83 s |
| Four-file capture run: lifecycle, engine safety, clock probe, crash safety | 27 passed, 77.30 s; before the later stop-time assertion and correction |
| First corrected-multicast fault run | 4 passed, 1 failed on ignored origin, 1 skipped |
| Final fault run with independent origin/pixel/decode checks | 5 passed, 1 skipped, 54.69 s |

The final fault run executes real authenticated host and FFmpeg paths: encoder SIGKILL in camcorder, main-camera and data-only modes; next take after encoder failure; host SIGKILL, encoder ownership and restart recovery. The disk-full case was skipped because this environment cannot mount the required disposable tmpfs. It is not counted as passed.

`run-results.json` lists exact executed case names and outcomes. Each command used `/workspace/scratch/7b1ba44565f8/day-audit-env/bin/python -m pytest -q`, a dedicated `PUBCAST_DATA_DIR`/`PUBCAST_ASSETS_DIR`, and the JUnit path matching its log. Final fault command added `-rs`, `tests/test_recording_faults_e2e.py`, `--basetemp=/workspace/scratch/7b1ba44565f8/day-audit-evidence/capture/fault-final-work` and `--junitxml=/workspace/scratch/7b1ba44565f8/day-audit-evidence/capture/faults-after.xml`.

## Preserved behavior and limits

The capture clock probe, crash-safe output builder, piece measurement/timing, target duration reporting, pause and join implementations remained AST-identical to the fetched target at `efe62550e2690b1971c1d60beab3332f0418a490` when checked. See `preserved-target-implementations.json`. No duration tolerance was widened and no warning was suppressed.

Pending OS subprocess creation cancellation was inspected in the installed CPython implementations: both Unix and Windows transport creation close and await the transport on cancellation. Linux real encoder cancellation was exercised; Windows behavior was not executed. Direct simultaneous engine start/stop serialization was not redesigned. Root was informed that mode starts occur before the existing camcorder-specific shield/task registration, so caller-level ownership needs separate assessment.

No physical cameras/microphones, Windows/macOS, high-rate/long-take, external network-loss, full-disk or full repository acceptance is claimed here. Runtime databases and credentials are disposable test data, not publication artifacts.

## Publication safety

Use `shareable-manifest.json` as the explicit list of evidence files safe to publish. Raw `faults.txt` and `faults.xml` include a generated local fixture password in pytest's argument representation. Publish the `shareable/` copies instead. `shareable/redactions.json` records original and redacted hashes and the single credential redaction; do not publish entire runtime work/data directories.

No commits, pushes, Actions, main changes or original asset edits were made by this agent.

## Native multicamera pause/readiness investigation

The root agent requested investigation of the concurrent Parts report: a combined run differed by seven frames against the existing six-frame bound, then passed alone. I inspected the actual renderer and capture paths. The renderer shares a frame-rate epoch, but each feed starts receiving slots only after its own FFmpeg HTTP reader connects. Resume already uses `asyncio.gather`; that does not synchronize encoder and HTTP readiness. No production synchronization implementation or clock was changed.

`tests/test_native_video_recording.py` now moves the real performer a second time after resume, independently counts the first pieces before joining, and locates both encoded movements using each piece's own native first slot. It retains the six-frame count, per-source active-time, and original jump bounds. It also writes actual timing measurements before those assertions so a failing count check does not hide the resumed-picture evidence.

The normal packaged-renderer case passed in 11.76 seconds: 186 versus 184 frames, first pieces 94 versus 91 frames. Each actual movement appeared on precisely the same slot in both cameras using the corresponding piece's native clock. Treating each entire joined file as if its initial origin were sufficient put the resumed movement two frames apart (about 66.7 ms). A first-piece-only proof therefore does not establish single-offset alignment after pause.

The controlled latency diagnostic then delayed only the second camera's actual resume launch by 0.35 seconds. Real renderer/FFmpeg/frames and all acceptance assertions stayed in use. The existing six-frame bound failed in 12.99 seconds: 195 versus 183 frames. The second camera's resumed first slot was 0.3666665 seconds later (eleven frames). Both encoded movements still matched exactly using each piece's own native clock, while joined files aligned only by their initial origins put the second movement eleven frames apart. The generic FFmpeg clock estimate was approximately 2.5–3 frames later than the native slot in that run; native slot data must be retained explicitly. This demonstrates a real readiness sensitivity, not the exact cause of the other actor's separate combined-run failure.

Available timing can explain alignment; it cannot recover the missed early resumed frames. Coordinated multicamera readiness and bounded start/resume skew remain open Parts acceptance work. A safe future correction needs coordinated renderer feed readiness/trigger/stop semantics, bounded failure behavior and compatible source/binary delivery. Merely increasing the allowed frame difference, adding padding, running the test until it passes, or inventing a clock would not resolve it. No such change was made.

The stop report initially had no unambiguous artifact filename when names were reserved or collided. It now includes `output_file`, the actual basename from the capture handle. A new assertion covers it in the existing real file-preservation test, and the six controlled lifecycle tests passed with that field in 2.53 seconds. The new reserved-name assertion awaits the root's final combined verification; the same real test already passed before this assertion was added. The report implementation remains AST-identical to target apart from that one basename field; see `preserved-target-implementations-final.json`.

Root owns the durable sidecar change. The previous camcorder path returned per-piece/native timing in memory/STOP only; the service and browser did not retain it over restart. Persisting a portable report through the existing `attach_data_file` path is needed to preserve known piece clocks. Recommended mapping is actual `output_file`, ordered `timing[]`, the corresponding `renderer.pieces[]` native slots/fps/counts, join outcome, and registered artifact identities. Successful joins can locate original pieces by their measured durations. Do not claim an NLE automatically consumes this or that a single initial offset aligns the whole joined file. A renderer restart may also lose earlier in-memory feed accounts; absent correspondence must stay explicit.

Diagnostic evidence: `multicam-summary.json`, `multicam-normal-timing.json`, `multicam-delayed-timing.json`, both textual results, `multicam_latency_repro.py`, per-run JUnit and launch observations. The controlled-delay run is a failing acceptance result, not a pass.

All owned production and test files are frozen for root review/final verification. No source synchronization change was made after these measurements.
