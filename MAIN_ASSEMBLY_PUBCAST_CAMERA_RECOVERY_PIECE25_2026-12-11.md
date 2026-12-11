# Piece 25: pubcast_camera_recovery, the reconstructed camera crate

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What was moved

`pubcast_camera_recovery/` (35 files: a 203-line Rust crate named `pubcast_camera`, its August assessment, its static check and the two transcript copies it was rebuilt from) left main-assembly. The same 35 blobs are at `pubcast_camera_recovery/` in this branch, read back after the push. Nothing was carried; nothing in main-assembly was changed besides the removal.

## Which version won, and why

The crate is the "camera brain first" milestone rebuilt from a transcript in August. Its own assessment (`CAMERA_RECOVERY_ASSESSMENT_2026-08-23.md`) says it was never wired to PubCast and was never meant to be at that stage. Nothing in main-assembly builds it, imports it or names it (searched `.py`, `.rs`, `.toml`, `.js`, `.html`, `.ps1`, `.cmd`).

The program's camera brain is `modules/camera_engine.py` (1417 lines, used by `autonomous_camera_operator.py` and `camera_cadet_runtime.py`). Part by part (RAN, read):

- Shot queue: the crate's is a plain first-in, first-out list. The live `ShotQueue` loads `ShotSpec`s that carry fallback shots, and `ShotResolver` scores them.
- Fallback: the crate's `FallbackLevel` is a three-value enum with no logic. The live one has an order (`worse_than`) and a `FALLBACK` shot status.
- Per-frame packet: the crate's `CameraPacket` (the one part recovered word for word) fills only the camera id, visible objects and lens; its target summary, priority regions, mask regions, cue flags and notes are always empty. The live `CameraFrame` fills visible objects from `SceneGraph.query_frustum`, real cue flags, and whether camera movement is on air.
- Targeting: the crate has a target struct with a priority number; the live `TargetTracker` and `TargetSpec` track and lead targets.
- Renderer: the crate's voxel renderer is a stub that returns counts. The live Program camera draws through the Rust `native_frame` renderer.

The live system is the better version on every point, so nothing was carried.

## Tests, before and after (RAN)

The crate, copied outside the repo, before the move: `cargo build --offline` clean; `cargo run --bin pubcast_camera_demo` printed `camera=cam_wide visible=1 rendered=true`; `cargo test` ran 0 tests (it has none).

Live camera tests, one file at a time, before: camera operator hardening 25 passed, Cadet runtime 10 passed, Cadet canonical manager 4 passed, camera moves 46 passed, camera fixes 2026-11-21 39 passed and 2 failed (both on the baseline failure list), integrity 66 passed. After: see the main-assembly commit for piece 25 and the ledger entry in parts-assembly `handoffs/INTEGRATION_RUN_2026-12-09.md`.
