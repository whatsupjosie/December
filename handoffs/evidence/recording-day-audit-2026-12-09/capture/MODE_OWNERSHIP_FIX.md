# Mode failure ownership correction — 2026-12-09

Prepared by `/root/capture_day_audit` after root authorized the narrow correction. This supersedes the two open mode defects in `INDEPENDENT_READY_REVIEW.md`; the final combined media run is still owned by root.

## Changes

Only `modules/recording_modes.py` and the new `tests/test_recording_mode_failure_lifecycle.py` were edited by this agent. Root independently changed `modules/production_routes.py` to translate the new `ModeFinalizationError` into `CaptureNotFinished` and the direct Stop route's retryable 409 response.

The existing take remains the owner. Both startup gathers wait for every source outcome before returning an error. Sound, microphone and picture keys are stored before awaiting startup, so a failed start's retained partial output can be collected. Successful and failed source results use the existing mode record rather than introducing a separate controller registry.

Stop retains a source key until its encoder has finished. Returning while `is_capturing(key)` remains true is treated as unfinished. Other sources still receive their stop request when one fails. Completed outputs remain in the take's pending-media dictionary until artifact registration reaches session metadata. A retry registers only remaining outputs and does not stop already finalized stems again. A failed background picture stop stays `closing`, so final Stop retries it. The controller releases the take only after source finalization and artifact registration succeed.

The take's first stop timestamp is preserved on retry. No capture-clock algorithm, synchronization offset, media tolerance, or native renderer behavior was changed.

## Executed evidence

| Check | Actual result | Scope |
| --- | --- | --- |
| Initial targeted regression suite before correction | **15 failed**, 3.90 s | Controlled encoder boundaries, real session/files/routes |
| Same 15 cases after correction | **15 passed**, 3.22 s | Same assertions; no assertion loosened |
| Existing mode unit suite + tracked-start unit cases + 15 new cases | **33 passed, 1 deselected**, 8.26 s | Includes the existing short real FFmpeg restart-assembly test and color decode; canceled-request media test deselected |
| Final controlled batch after adding a completed-sibling retention case | **33 passed, 2 deselected**, 5.71 s | New file has 16 cases; both real-media cases explicitly deselected for this final narrow run |
| `git diff --check` on owned files | Passed | Whitespace/error check only |

The 16 new cases cover inner sound and outer picture/sound startup settlement; partial output retention after failed sound, microphone and picture starts; exception and still-recording stop failures for all three; failed registration followed by a retry; a finished sibling preserved while another stop fails; direct Stop 409 and PANIC retaining an active session; and failed background segment cleanup. The controlled engine writes small PCM fixture files directly. Its outputs are used to test storage/ownership, not to claim actual encoder or renderer acceptance.

Evidence files: `mode-failures-before.txt/xml`, `mode-failures-after.txt/xml`, `mode-unit-after.txt/xml`, `mode-final.txt/xml`. The tests' primary before/after outcomes are preserved even though the final file adds a sixteenth assertion case after the first green run.

## Frozen source

Source was frozen on audit base `6e0fdb1dc800b4ef24d63ec4092dc5c98d5f3ce8` without a commit by this agent. `mode-freeze.json` records exact hashes, including root's matching production-route wrapper. `mode-ownership.diff` contains the two owned files for review/porting.

- `modules/recording_modes.py`: SHA-256 `fd51591ad3cb86637df513a16dbba2a16b6a64960ac35586d37df55b1392d5ed`
- `tests/test_recording_mode_failure_lifecycle.py`: SHA-256 `893f58088100ad63162a46618d59b31011ddb2d2e50ca7b9e7bce9557e5a8941`

Root and the Ready owner were notified of the freeze. No commits, pushes, Actions, media assets or original owner text were changed by this agent.

## Limits

The final broad real-media modes/fault/native acceptance runs were not rerun by this agent after this correction; root's consolidated run must determine their actual outcome. Pending in-memory artifact registration after a host crash is still governed by existing recovery behavior; this correction guarantees in-process ownership and retry. The separate native multicamera start/resume readiness limit remains unchanged and belongs in Parts.

## Independent reserved-filename review follow-up

The Ready reviewer found one concrete metadata edge after the initial freeze: when picture startup raises after the engine reserves a `-2` filename, the segment initially predicts the unsuffixed filename. If an original already occupies that predicted path, the previous fallback condition kept pointing the segment at that original even though artifact registration correctly used the new `-2` output. No original bytes were overwritten, but the mode record's segment identity was wrong.

While root's consolidated run remained frozen, the correction and regression were prepared only under `mode-collision-work`. The added regression failed against the unchanged repository module (**1 failed, 16 deselected**, 0.55 s) and passed against the scratch candidate module (**1 passed, 16 deselected**, 0.45 s). It asserts preserved original and new partial bytes, the actual registered path, `segment.file`, report `output_file`, and the filename in the saved mode record. The proposed source correction simply selects the actual path returned for that segment when one exists.

After root released the completed consolidated run, the exact proposal was applied to the full audit checkout. All **17 controlled mode cases passed**, 3.13 s, and `git diff --check` passed. Root committed the correction as `ecf8b7d9b86772d42bd41107c86eb6cd8399c78d`; the Ready owner handles its port. `mode-collision-work/proposal-manifest.json` records original and candidate hashes, while `applied.txt/xml` records the run against the actual modified repository module.

The corrected source SHA-256 is `5f910611de23807a0d75eaf464b2642e7131671642f72bb3275f1bb78fc895fb`; the now 17-case test file SHA-256 is `bf1d2f70d2a1d8cc606dc24f5c4cf8062dbd0fc71e56cc3c1f3189aab1220860`. These supersede the earlier initial-freeze hashes for current source identity, without changing that earlier run's evidence.
