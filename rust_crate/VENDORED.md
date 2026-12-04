# Renderer crates, vendored (installed 2026-11-30)

`rust_crate/vendor/` holds the dependency set used by the earlier Stage-2 renderer build, and `.cargo/config.toml` tells
Cargo to use vendored crates instead of the internet. The Stage-3 native frame work added `wgpu`, PNG encoding, hashing,
base64 and bytemuck dependencies on 2026-12-04. Those new source-build dependencies are locked in `Cargo.lock` but are
not yet present in `vendor/`; claiming that the current source can be rebuilt offline would therefore be false.

The checked-in Linux `bin/ws_renderer` is complete and runs without Cargo or network access. It dynamically loads the
machine's installed Vulkan/OpenGL graphics driver, which is required for genuine GPU submission and readback. A source
rebuild currently needs one online Cargo fetch, or a deliberately refreshed vendor tree. This does not change 2i's
offline runtime or its IndexedDB v3 data path.

Source: parts-assembly item 4, from pre-dec branch `claude/renderer-crates-vendored-2026-11-24`. These are the same crates
used for the locked offline December build at 75b2e33, which produced the `bin/ws_renderer` in this branch
(musl target, Cargo 1.100.0, blob df4556efe76c29c45332c1e121cc00b81c6812f7; see parts-assembly `REPOSITORY_SWEEP.md`).

Current source build (PowerShell 5 or bash, from the repository root):

    cargo build --manifest-path rust_crate/Cargo.toml --release --locked
    cargo test --manifest-path rust_crate/Cargo.toml --locked -- --test-threads=1

Checked 2026-12-04 on Linux (x86_64-unknown-linux-gnu): the locked source build succeeded; all 43 Rust tests passed,
including native GPU texture submission/readback and changed pixels after a Program camera cut. The checked-in stripped
binary was rebuilt from this exact source. Not checked: a Windows build, or an offline source rebuild with the incomplete
vendor tree.

To restore offline source builds, refresh `vendor/` from this exact `Cargo.lock`, verify both build and tests with
`--offline --locked`, and commit the refreshed vendor tree with the lockfile. Do not describe that work as complete until
the Windows target-specific crates and a Windows build have also been checked.
