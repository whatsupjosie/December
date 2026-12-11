# Piece 27: experiments/ (October 24 camera audit and Prime Rust recovery)

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What was installed

main-assembly ca5804e: `tests/test_camera_recording_contract.py`, carried from `experiments/camera_recording_audit/test_camera_contract.py`. Only its opening note changed (where it came from and how to run it); the four tests are as written. It had been marked "not run". RAN against main-assembly: 4 passed. It is the only test that checks a `virtual://` camera records a test pattern instead of passing for PubWorld output (risk 1 in the audit), and that the twin engine follows the program camera after a take. Negative check (RAN): with the virtual input in `modules/capture.py` changed to pass the raw endpoint, it fails on its assertion; `capture.py` was put back and shows no change.

## What was moved

`experiments/` (9 files) left main-assembly. The same blobs are at `experiments/` in this branch, read back after the push:
- `camera_recording_audit/STATE_OF_UNION.md` and `test_camera_contract.py`: the October 24 audit (a record) and the test now in `tests/`.
- `prime_rust_recovery/` (Cargo.toml, README, file inventory, `src/camera.rs`, `irm.rs`, `lib.rs`, `renderer.rs`): four files recovered from The-Prime. Not carried. Its own README says compiling was never verified and that it renders nothing; RAN: `cargo test --offline` cannot build it here (its `crossbeam` crate is not on this machine). CLAUDE.md rules out old Prime overlays. Part by part, the program already has the better version: preheating is a shot state in `modules/camera_engine.py`; compute donation is `modules/camera_boxer.py` (wired in `main.py`, three stress tiers, an override and routes) instead of one donor mode; `RenderBackend` is a trait with no renderer, while the live Program camera draws through `rust_crate/src/native_frame.rs`; `irm.rs` is one health number.

## Tests, before and after (RAN)

Before, file by file: the contract test in its old place 4 passed; twin engine contract 3, camera broadcast 11, live sources 11, capture engine safety 12 passed. After: see the main-assembly commit for piece 27 and the ledger entry in parts-assembly `handoffs/INTEGRATION_RUN_2026-12-09.md`.
