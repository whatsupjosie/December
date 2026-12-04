# Recovered Rust scene crate

The scene source is `whatsupjosie/pre-dec`, branch `claude/studio-line-missing-fixes-2026-11-24`, commit `a4fafd1cf611cc1c77aad38c013c35a4f5e5ed35`. Exact files remain on December [main-assembly at the verified revision](https://github.com/whatsupjosie/December/tree/cdbab504df054bd3c629fa11534fdcee51de8119/run2_rust). The staged patch contains only the reconciliation.

| Pinned path | Git blob |
| --- | --- |
| `run2_rust/scene.rs` | `53968ac09eb487aa462ddd7496039b6130258c22` |
| `run2_rust/pubcast_renderer_v5_5_ready.rs` | `d71a6126423624ce681dd83345fc0c8a608ec450` |
| `run2_rust/voxel.wgsl` | `f502526ba30e6cb9b5e7d971c06f29e44223c286` |
| `rust_crate/src/lib.rs` | `852ab527917e700a2c1a7eb45c4d88abd43f8f07` |
| `rust_crate/src/skeleton.rs` | `64c918e689410971ff2f37c74fc90f427ad31a4d` |

In a disposable checkout of the pinned December revision, copy `run2_rust/scene.rs` to `rust_crate/src/scene.rs`, then apply [the patch](0001-reconcile-scene-animator.patch) from the repo root. Run `cargo test --locked --lib --bin ws_renderer` inside `rust_crate`. Reapplied the patch in a clean source copy and got 39 passes with Rust 1.85, including the recovered scene tests and a new test that follows the scene's target pose into world matrices and verifies live mocap takes over.

The live native candidate remains incomplete. The recovered window renderer's `render_frame` takes `_scene_manager` but only draws separately queued handles. It requires a camera view-projection adapter, a window-backed surface and wgpu dependencies. It has no frame readback to Studio. The packaged `ws_renderer` accepts motion and camera control, and has no scene-load or pixel-output contract. The 2.5D browser frame transport already verified for the Director Switcher is independent.

The next renderer step is to consume an admitted scene's visible object geometry and transforms from `SceneManager`, with the authoritative camera matrix, through the recovered shader and a readable render target. Verify real pixel readback and a changed frame from the same scene after a camera cut. Then connect that frame to the Studio monitor under the existing source admission contract. The Rust crate source and the packaged binary remain on their current assembly revision.
