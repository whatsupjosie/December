# Rust scene queue installed

Source: `whatsupjosie/pre-dec`, `claude/studio-line-missing-fixes-2026-11-24`, commit `a4fafd1cf611cc1c77aad38c013c35a4f5e5ed35`.

December now compiles the recovered `run2_rust/scene.rs` inside the existing `rust_crate` instead of leaving it beside the program. The compatibility reconciliation keeps December's current skeleton and live-capture behavior. The running `ws_renderer` mirrors each accepted performer into the active `SceneManager`, applies the same mocap frame to that admitted scene avatar, and emits visible scene objects as a model-matrix draw queue.

The existing authenticated Rust camera connection now also accepts `pubcast.renderer.snapshot.v1`. A snapshot succeeds only with the configured camera token and an explicitly selected Program camera. It returns that Program camera, live avatar world matrices, and the active scene draw queue. It remains truthful: `stage` is 2 and `frame_path_proven` is false because this change does not claim GPU pixels. Crew can reach the same connection through `GET /api/camera/rust-control/snapshot`; disconnected or rejected native service requests return HTTP 503. The checked-in `bin/ws_renderer` was rebuilt from this source as a static x86-64 Linux executable, so the mounted launcher no longer points at the older service behavior.

Verification on the reconciled destination:

- Rust 1.85 `cargo test --locked --lib --bin ws_renderer`: 40 passed (28 library, 12 service).
- Python modules and focused regression file compile with `py_compile`.
- Focused Python socket contract passed with an authenticated Stage 2 response and retained `frame_path_proven: false`.
- The rebuilt packaged `bin/ws_renderer` started and returned the authenticated Studio snapshot. A real source-built service accepted camera register and Program selection, one performer mocap frame, and an authenticated snapshot. The returned Studio scene contained the performer with 71 finite joint matrices. Preview was not substituted for Program.

Not claimed: GPU draw submission, pixel readback, Studio monitor display, or Windows execution. Those remain the next native-renderer candidate. December's browser renderer, recording modes, clocks and IndexedDB v3 were not replaced.
