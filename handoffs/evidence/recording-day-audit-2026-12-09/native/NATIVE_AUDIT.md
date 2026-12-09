# Native recorder and runtime audit — December 9, 2026

Prepared by ChatGPT (OpenAI). This is a component handoff for the parent integration audit, not a full application or hardware acceptance claim.

## Code and scope

Work began on local audit merge `d5b9d83`, which includes published reconciliation `fa7bd631d5c086887440c1743d28307366721ab7` and concurrent main-assembly `a5f8d21434a821d918a559ad08638f467c8bc9c5`.

Production edits are limited to `modules/rust_camera_runtime.py` and `modules/rust_program_recorder.py`. New tests are in `tests/test_native_recording_lifecycle_audit.py` (13 parameterized cases). Existing recorder and stage tests were not weakened or edited. Rust source, packaged binaries and original assets were not modified. No commit, push or Actions operation was performed by this subtask.

## Reproduced defects and repairs

1. **A failed/canceled renderer connection could bypass cleanup after launching an owned renderer.** The retry loop preceded `start()`'s cleanup-protected block. Two controlled regressions left its process handle owned and its stop hook uncalled. Connection attempts and retries now live inside the same cleanup scope as hello and camera setup. A second pair of red regressions showed that a cleanup exception masked the original start exception/cancellation; the original failure is now re-raised with the cleanup failure chained as its cause.
2. **Native Program start did not recheck room permission after awaiting its stream handshake.** A room could become private or uncertain before the ACK while start still reported success. Existing per-frame filtering protected private pixels, but admission was wrong. The same room gate now runs before and after the handshake, before creating an encoder task or a take. Refusal closes the stream. Both private and uncertain transition regressions failed before repair and passed afterward.
3. **Canceling a stop caller could abandon encoder finalization.** The caller directly awaited the recorder task; cancellation propagated into FFmpeg's finalization wait, leaving the process un-reaped and no summary. `stop()` now shields the owned recording task and waits through repeated caller cancellation, then re-raises cancellation after finalization. The supporting tests cover both one and two cancellations. A real-FFmpeg regression independently decodes the finalized file and checks its on-disk summary.
4. **A full media pipe could keep native stop/PANIC waiting indefinitely.** Native PNG writes awaited `stdin.drain()` without a deadline, so the existing finalization timeout could never be reached when FFmpeg stopped accepting input. The red regression kept stop pending beyond the configured deadlines. Native writes now have a five-second deadline, followed by the capture engine's existing eight-second finish/five-second terminate grace periods and a bounded five-second kill/reap wait. The partial file and explicit failure summary survive. Additional regression coverage ensures an exceptional pipe close still reaches terminate/kill. A real Linux SIGSTOP test fills FFmpeg's input pipe, observes backpressure, invokes stop and proves SIGKILL/reap plus independent decode of retained early media.
5. **An encoder that failed every bounded stop attempt could lose its owner and appear stopped.** Root review identified this intermediate failure mode; a controlled regression reproduced `recording=false` while the process still had no exit code. The recorder now retains its process handle, reports `recording=true`, `encoder_running` and `finalization_pending`, blocks a new take and keeps room permissions constrained. A subsequent shielded stop retries finalization. The regression keeps the first kill ineffective, then allows a later retry to terminate/kill/reap successfully. Reaping clears the pending state while retaining the failed take, original error and partial file.

The native finalizer records cleanup errors instead of presenting a successful take. An exceptional summary-file write remains an exception for the caller/runtime to report. Windows process signaling was not executed here.

## Executed verification

These runs overlap. Do not add their counts as independent coverage. Early red runs are historical before-repair evidence, not current failures.

| Evidence | Actual result | Meaning |
| --- | --- | --- |
| `lifecycle-before.{txt,xml}` | 4 failed | Owned-renderer cleanup and room-ACK admission defects reproduced. |
| `stop-cancel-before.{txt,xml}` | 1 failed, 4 deselected | Stop-cancellation failure reproduced at encoder finalization. |
| `double-failure-before.{txt,xml}` | 2 failed, 2 passed, 5 deselected | Original start/cancellation was masked by failing cleanup. |
| `encoder-stall-before.{txt,xml}` | 1 failed, 9 deselected | Stalled media input held stop open. |
| `encoder-close-before.{txt,xml}` | 1 failed, 1 passed, 9 deselected | Intermediate cleanup implementation did not kill after an exceptional close; corrected before delivery. |
| `encoder-close-after.{txt,xml}` | 10 passed, 1 real case deselected | Final controlled boundary regressions, before adding the second real fault test. Uses simulated sockets/processes and short test-only deadlines. |
| `native-real-faults.{txt,xml}` | 2 passed, 0 skipped, 7.81 s | Actual FFmpeg cancellation and SIGSTOP/backpressure tests; each fully decoded retained media independently. Small synthetic PNG inputs, no Rust renderer/GPU. |
| `encoder-unreaped-before.{txt,xml}` | 1 failed, 12 deselected | Intermediate implementation falsely reported an unreaped encoder stopped. |
| `encoder-retry-corrected-after.{txt,xml}` | 11 passed, 2 real cases deselected | Retained ownership, refusal of a new start and successful later retry, plus previous controlled regressions. |
| `native-final-audit.{txt,xml}` | **13 passed, 0 skipped, 7.95 s** | Complete final native audit file, including both real FFmpeg fault/media tests after the retained-ownership correction. |
| `native-source-media.{txt,xml}` | 49 passed, 1 failed, 0 skipped, 39.17 s | Recorder, stage/privacy and initial lifecycle cases against a freshly built **debug** Rust renderer. Run preceded the bounded-drain repair. Failure below. |
| `native-packaged-continuity.{txt,xml}` | 1 passed, 0 skipped, 8.87 s | The exact failed debug continuity case passed unchanged with packaged Linux `bin/ws_renderer`. Run preceded the bounded-drain repair. |

The parent agent is responsible for the final combined run on the complete merged/frozen sources. `native-audit-manifest.json` records final source hashes, JUnit hashes/counts and independent probes/hashes of retained real media. Raw disposable runtime data and assets should not be copied into Git as evidence. One additional intermediate fixture failure (`encoder-retry-after`) accidentally put the fake encoder's `can_exit` switch on a different test's fixture; correcting that fixture required no production change, and the intended retry assertion passed in the corrected and final runs. It is retained as test-development history, not a new product defect.

### Actual media from the first complete pair of real fault tests

- Canceled stop: completed VP8 64×36 WebM, **34 decoded frames**, **1.133 s**, 1,539 bytes. The stored summary reports 31 received frames, 34 handed to the encoder, one repetition and two initial black frames. Full FFmpeg decode returned zero with no error output. SHA-256 `83257fd25526d139b5dc2aa173fc5622b219e667b09f24c886b26a7b939bf409`.
- Stalled encoder: failed take, original `.part.webm` retained, **62 independently decoded frames**, 6,955 bytes. Summary reports 82 received / 87 handed-to-encoder frames; these exceed the decodable prefix after the forced kill and are not proof that the buffered tail survived. The live WebM has no reported format duration. Full FFmpeg decode returned zero with no error output. SHA-256 `d567ac7cd539aeadc0ab6502aeaffc7898266a685f4c59204122eee741f5186f`.

The final 13-case rerun repeats both real media checks after the retained-ownership correction; its current probes/hashes and final process flags are included separately under `pytest-native-final/` in the manifest. Only files created by real FFmpeg are listed as media evidence; the controlled-process fixtures deliberately contain non-media bytes.

### Source-debug throughput failure remains in the evidence

`test_records_continuous_program_through_cuts_and_a_gap` required at least 90 fresh frames and observed **73** with the source-built unoptimized debug renderer. It wrote a complete 640×360 VP8 file with 151 decoded frames, 48 repetitions and 30 black gap frames, 5.033 s. The failure occurred after completed-state, dimensions, decoded-frame-count, total duration-frame range and camera-list assertions passed; later assertions in that test were not executed in that failed run.

The same unchanged test passed with the packaged renderer: **121** fresh frames, 152 decoded frames, one repetition and 30 black frames, 5.066 s. This comparison supports distinguishing debug-build throughput from packaged behavior. It does not by itself prove an optimized source build performs identically; the environment agent is separately building release mode and the parent will record that result. No threshold was lowered, failure hidden or repeated test substituted for the failing result.

## Limits and follow-up ownership

The new race/failure tests validate the native component boundaries. They do not establish a full host, browser, camera/microphone or multi-computer run by themselves. Native Program remains video-only. No Windows/macOS execution, physical devices, long-take throughput or high-resolution load was performed by this subtask. The Linux SIGSTOP test uses accelerated deadlines to exercise the real pipe/termination/file-preservation path in bounded time; the final normal recorder suite should verify ordinary finalization using production deadlines.

The earlier target already launched its renderer without `child_lifetime` wiring. Parent-kill cleanup of that renderer process is not established by these tests; it was not changed in this narrow audit. The encoder still uses existing child-lifetime protection. Root owns the final promotion decision, destination lease checks, full handoff, report publication and remaining acceptance queue.
