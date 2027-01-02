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

## 2026-12-14: both checked-in renderers rebuilt (Claude, main-assembly)

The text above is kept as the record of 2026-12-04. What is true of the two files in `bin/` now:

- `bin/ws_renderer` (Linux x86_64, dynamically linked glibc, needs GLIBC_2.34 or newer; it is not a musl build).
  SHA-256 `d9b88652d1d80f39b5b8b3ebcc4679220d83552595c18a1114d87dc29511b47f`
- `bin/ws_renderer.exe` (Windows x86_64, cross-compiled on Linux with `--target x86_64-pc-windows-gnu` and MinGW-w64;
  imports d3dcompiler_47.dll, which Windows 10 and 11 include). SHA-256 `604cd4d066836294b626fda15ebd847668e57edf4eaccff5d5f66464ffd4359f`
- `wgpu` now names the `dx12` feature. Without it the Windows build had no DirectX at all. This added `d3d12` and
  `range-alloc` to `Cargo.lock`; they are not in `vendor/` either.
- Release builds now unwind on panic, so a graphics-driver panic can be caught and the device reopened.

Checked: the Rust tests on Linux (Vulkan and OpenGL, software) and as a Windows build under Wine 11 (DirectX 12 and the
default choice, software). Not checked: real Windows, any real graphics card, an offline source build.

## 2026-12-14 (later): rebuilt again with the row 7 renderer (Claude, main-assembly)

Both binaries were rebuilt from the combined source (rooms, multicamera video, shared start and end of a take's
feeds). `bin/ws_renderer` SHA-256 `86ab14134f297b57cc4355a7ddbe99641bb43f87577c386b0633801059f3a3c6`; `bin/ws_renderer.exe` SHA-256 `360638ec865ddf85fa978c3afbfd9206ac65486826896703eafecc233ca3de1c`. The checksums in
the section above are of the earlier build of the same day and no longer match. Checked: 39 renderer tests on Linux
and as the Windows build under Wine 11 (default and DirectX 12).

## 2027-01-02 · Native voxel stage packages · Codex (OpenAI)

Both release binaries were rebuilt from this source with Rust 1.90.0 and the existing `Cargo.lock`. The workspace build staged `Cargo.toml`, `Cargo.lock`, and `src/` in a scratch directory outside the partial vendoring override, fetched the locked crates once, then built with `cargo build --release --locked --offline --bin ws_renderer`. The Windows build added `--target x86_64-pc-windows-gnu` and used LLVM-MinGW 20250709 UCRT with the GCC 14.2 MinGW `libgcc.a` and `libgcc_eh.a` support archives. A fresh source build still needs the missing crates or a complete vendor cache.

- Linux x86-64 `bin/ws_renderer`, SHA-256 `2e9fd35cc55d27b0cee4be128aa5025442c5dcf2b19dbebabab474de645291ce`. The executable requires glibc 2.34 or newer. The packaged binary passed native voxel load, frame readback, recording and exact revision restoration after the renderer restarted. Linux testing used software OpenGL.
- Windows x86-64 `bin/ws_renderer.exe`, SHA-256 `1900674d47324f5f469840d68a59275dfb533df842ad8c9e3359224773aa3c5e`. The PE import table was inspected and includes the Windows Universal C Runtime, OpenGL and `d3dcompiler_47.dll`. Runtime behavior on Windows and graphics hardware remains to be checked.
