# Capture and mode handoff — December 9, 2026

Prepared by ChatGPT (`/root/capture_day_audit`). Root owns final branch tips, publication and the consolidated Ready acceptance outcome. This document reports this agent's source work and executed evidence; its counts overlap other suites and must not be added together as unique coverage.

## High-priority inherited acceptance failure

**The existing main-camera mode still exceeds its three-and-a-half-second allowance for recording a source beyond its on-air stretch. Untouched `main-assembly` target code fails the same test.** Do not describe the entire recording subsystem as accepted or claim this latency criterion was fixed by the ownership work.

| Run | Result at the unchanged allowance |
| --- | --- |
| Root's first combined audit run | Red 7.266 s versus 3.6645 s on air + 3.5 s allowed |
| Current isolated two-case mode run | Blue 7.733 s versus 3.685 s on air + 3.5 s allowed; main-camera failed, corrected paused case passed |
| Detached, untouched `efe62550e2690b1971c1d60beab3332f0418a490` target | Red 7.433 s versus 3.7915 s on air + 3.5 s allowed; one failed test in 37.38 s |

The baseline's production files were byte-identical before and after execution. Only four multicast test URLs selected loopback; the exercised fixture and assertions were identical to the current versions. The current cut, first-frame wait, pause and encoder-setting implementations also match the target's AST. The baseline's assembled Program met the duration, sampled color/camera and camera-clock checks that execute before the failing off-air assertion. Its later sound assertions did not execute.

The saved combined-run red source and both assembled Programs were independently probed and fully decoded with exit zero and empty error output. Their hashes stayed unchanged. The paused failure was **3.455 s of actual paused time**, not a 3.455-second Program. The fixture had shortened its promised four-second pause by resuming on an absolute schedule after Pause waited behind a cut. Root authorized scheduling from actual pause admission; the same original 3.5–4.5 s bound and all media assertions then passed at 4.038 s paused. No production encoder default, synchronization clock or tolerance changed.

Detailed evidence and limitations are in `MODE_TIMING_INVESTIGATION.md`, `mode-baseline-result.json`, `mode-baseline-prepared.json`, `mode-latency-target-preservation.json`, `mode-current.txt/xml`, `mode-baseline.txt/xml`, and `mode-fullrun-independent-media.json`.

## Corrections handed to integration

Capture startup now retains ownership when later spawning or startup checks fail or are cancelled, finishes already opened encoders without replacing the original exception, and leaves partial files for the normal stop/registration path. Repeated stop of an already ended process preserves the original stop time. Reports include the actual `output_file` basename, including reserved names.

Mode startup now settles all picture/sound jobs before returning an error and owns each key before awaiting startup. Failed partial sound, microphone and Program outputs remain collectable. Stop failures retain keys and the take, finish unaffected siblings, keep completed media pending through metadata-registration failures, and propagate a retryable error to root's direct Stop/PANIC handling. Failed background segment cleanup remains retryable. An independently found reserved-name edge is corrected: a recovered Program segment uses its actual returned `-2` output instead of an unrelated existing predicted filename.

The new controlled mode suite initially had **15 failures**, then **15 passes** with unchanged assertions. It now has **17 passing cases** after adding completed-sibling retention and the independently reproduced collision regression. These tests use controlled encoder boundaries and real session/artifact storage; they are not camera or renderer acceptance. The collision itself failed against frozen source and passed against the exact scratch candidate before application, then all seventeen cases passed against the modified repository module. Root committed the mode work as `72476dd` and the collision correction as `ecf8b7d`; the approved pause fixture correction is in `4c65cbe` with the other agent's separately tested fault readiness changes.

Current owned source hashes are `5f910611de23807a0d75eaf464b2642e7131671642f72bb3275f1bb78fc895fb` for `modules/recording_modes.py` and `bf1d2f70d2a1d8cc606dc24f5c4cf8062dbd0fc71e56cc3c1f3189aab1220860` for its failure lifecycle test. `MODE_OWNERSHIP_FIX.md` preserves the before/after runs and initial source hashes without conflating them with later revisions.

## Preserved scope and remaining limits

The independent Ready review found its generic lifecycle, preflight, report persistence, mode ownership and browser changes consistent with the audited implementations. Target capture-clock, piece timing, measurement, pause/join and report behavior remain unchanged apart from the report's explicit output filename. Ready retains all target `rust://` raw-media refusal boundaries; no donor native video module, renderer binary, installation or artwork replacement is part of the reviewed generic promotion.

The separate native multicamera readiness issue remains Parts work: the actual delayed-resume diagnostic exceeded the original six-frame bound while per-piece timing explained the recorded picture. No clock padding, threshold change or repeated-run selection resolved it. Durable timing records explain available media and do not recover missing early frames or imply automatic NLE reconstruction.

In-process retry is verified. Automatic discovery of an unattached sidecar or unregistered media after a crash during failed metadata attachment remains outside the implemented recovery guarantee. Physical cameras/microphones, Windows/macOS execution, high-rate long takes and full-disk behavior were not accepted here. The original disk-full fault test skipped because the disposable tmpfs mount was unavailable.

## Evidence publication

Use `shareable-manifest.json` as the curated file list. Current and baseline mode evidence contains no matches for the scanned named-credential, Bearer or JWT patterns; `mode-evidence-credential-scan.json` records that check. Do not publish runtime/data directories. The earlier raw `faults.txt/xml` contain a generated fixture credential: only their existing sanitized `shareable/` copies belong in publication.

No commits, pushes, GitHub Actions, changes to `main`, original media assets or original owner text were made by this child agent. The only additional worktree is the isolated, detached target baseline, retained for reproducibility.
