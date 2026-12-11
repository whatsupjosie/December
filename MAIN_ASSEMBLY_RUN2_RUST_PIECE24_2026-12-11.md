# Piece 24: run2_rust, the August copy of the Rust renderer

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What was installed and moved

- main-assembly commit afa91f3c: `use super::JointTransform;` added to `rust_crate/src/animation_data_library.rs` (carried from `run2_rust/animation_data_library_FIXED.rs`; the live file is now byte-for-byte that file), and the note in `rust_crate/Cargo.toml` updated.
- `run2_rust/` (11 files) left main-assembly; the same blobs are at `run2_rust/` in this branch:
  - `run2_rust/RUST_CRATE_README.md` (blob 14dca1251ed2593eaeb78b1e9e816310edf36657)
  - `run2_rust/animation_data_library_FIXED.rs` (blob ba8522d59d05fb370b339915b6eb8b12bec60832)
  - `run2_rust/lib.rs` (blob 0cf48bec426f57d3eb5c3b8e004194844205d8c6)
  - `run2_rust/motion_capture.rs` (blob 132ce1d354029b920defa4d62f4c7950849a524a)
  - `run2_rust/pubcast_renderer_v5_5_ready.rs` (blob d71a6126423624ce681dd83345fc0c8a608ec450)
  - `run2_rust/renderer.rs` (blob a3ea8455259b79c594d962215b038b1be10427b4)
  - `run2_rust/scene.rs` (blob 53968ac09eb487aa462ddd7496039b6130258c22)
  - `run2_rust/skeleton.rs` (blob 43203d1c0da5ca3ada88b7a1f984619425b4050f)
  - `run2_rust/skeleton_v2_hardened.rs` (blob 64c918e689410971ff2f37c74fc90f427ad31a4d)
  - `run2_rust/voxel.rs` (blob 84ff62b1efa08f67199dd19c9064e3a321347f8e)
  - `run2_rust/voxel.wgsl` (blob f502526ba30e6cb9b5e7d971c06f29e44223c286)
- Previous versions: `main-assembly-previous-versions/2026-12-11/rust_crate/src/animation_data_library.rs.before-piece24` and `rust_crate/Cargo.toml.before-piece24`.

## Which version won, and why

`run2_rust/` is the 2026-08-23 (Run 2) copy of the renderer crate, kept beside `rust_crate/`, which is the program's crate (`bin/ws_renderer` is built from it). File by file (RAN, diff):

- `lib.rs`, `scene.rs`, `skeleton.rs`: older versions of the live files. The live `scene.rs` adds blended animation targets and a test; the live `skeleton.rs` is `skeleton_v2_hardened.rs` (one line different), which replaced the old tracking-error filter with one that reuses the last good frame and flags it. Nothing in the old copies is missing from the live ones.
- `pubcast_renderer_v5_5_ready.rs` and `voxel.wgsl`: installed into `rust_crate/src/native_frame.rs` on 2026-12-04 (main-assembly `handoffs/installed/RUST_NATIVE_FRAME_INSTALLED_2026-12-04.md` names these two blobs); `scene.rs` was installed 2026-12-03 (`RUST_SCENE_QUEUE_INSTALLED_2026-12-03.md`).
- `renderer.rs` (a desktop window renderer) needs `crate::camera` and `winit`, neither of which exists in this crate; `voxel.rs` (a chunked voxel world) has no caller. The live renderer draws voxel chunks headless in `native_frame.rs` for the Program camera. Not carried.
- `motion_capture.rs` (MediaPipe and ARKit frame merging in Rust): the live motion capture path is in Python (`modules/avatar_performer.py`, `modules/performance/avatar_adapter.py`) and sends finished joint frames to `ws_renderer`. Not carried.
- `animation_data_library_FIXED.rs`: had one import the live file lacked. Carried (above).
- `RUST_CRATE_README.md`: its build notes are superseded by `rust_crate/VENDORED.md`; its note that `--port` was ignored no longer holds (`ws_renderer.rs` reads `--port` now).

## Tests, before and after (RAN)

Cargo, on a copy of `rust_crate` outside the repo (`cargo check --offline --locked`, the registry cache already on this machine):
- Default build: clean before and after.
- With `--features full-animation`: 49 errors before, 33 after (16 "cannot find JointTransform" gone). The rest are the missing types the README describes (`BoneMask`, `AnimationLibrary` and others) and is on her list.
- `cargo test --offline --locked -- --test-threads=1`: before and after, library 28 passed; renderer 14 passed and 1 failed (`gpu_readback_is_png_and_camera_cut_changes_pixels`: this machine has no GPU adapter).
- Python, file by file (`test_rust_native_frame_route`, `test_rust_native_renderer_launcher`, `test_rust_program_authority`, `test_00_integrity`, `test_dependency_and_entrypoint_authority`): the same before and after: 84 passed, 1 failed (the launcher test, a baseline failure on this machine).
- After the removal: see the ledger entry for piece 24 in parts-assembly `handoffs/INTEGRATION_RUN_2026-12-09.md`.
