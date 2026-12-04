# Rust native frame installed — 2026-12-04

## Source and scope

- donor repository: `whatsupjosie/pre-dec`
- donor branch: `claude/studio-line-missing-fixes-2026-11-24`
- donor commit: `a4fafd1cf611cc1c77aad38c013c35a4f5e5ed35`
- reconciled donor files:
  - `run2_rust/pubcast_renderer_v5_5_ready.rs` (`d71a6126423624ce681dd83345fc0c8a608ec450`)
  - `run2_rust/voxel.wgsl` (`f502526ba30e6cb9b5e7d971c06f29e44223c286`)

The donor supplied useful native renderer intent, but its vertex/shader contract diverged and its fallback only logged a
draw. December keeps its newer scene manager, camera authority, live-mocap admission and render queue. This installation
adds the missing native GPU submission and readable result without importing the donor mismatch or a false fallback.

## Installed program path

1. Reach starts `RustCameraRuntime` during its real application lifespan.
2. When the enabled local socket is absent, the runtime starts the packaged `bin/ws_renderer`, passes the private camera
   token and port, waits for its authenticated hello, and owns shutdown.
3. canonical `CameraManager` Program/Preview and pose events remain authoritative and are mirrored to Rust.
4. live performer joints and admitted scene objects become GPU instances in `native_frame.rs`.
5. the authoritative Program camera builds the native view/projection matrix.
6. `wgpu` submits indexed draws into a 640×360 RGBA texture, copies the padded texture to a readable buffer, maps it,
   encodes PNG, and reports its SHA-256.
7. crew-authenticated `/api/camera/rust-control/frame` accepts only a Stage-3 response with valid base64, PNG signature,
   size and checksum.
8. the existing Director Switcher confidence monitor recognizes `rust_cam_*`, fetches only that verified route, decodes
   before display, and labels the result `NATIVE RUST GPU FRAME · PROGRAM CAMERA · LOW-RATE CONFIDENCE`.

This is an operator confidence frame, not a claim of full-rate Program capture or a completed endurance run.

## Verification

- Rust: 43 passed (28 library, 15 renderer), including real headless GPU readback and different pixel hashes after a
  Program camera cut.
- Python focused destination suite: 73 passed. This includes launcher-owned process startup/shutdown, a real packaged
  renderer, admitted `running_dog_proof` motion, 71 native instances, authenticated PNG validation, existing camera
  fixes, packaged bridge compatibility and shared switcher behavior.
- JavaScript confidence path: 4 passed, including exclusive use of the verified native frame route and rejection of
  unproved/stale content.
- Real source-built WebSocket proof: `rust_cam_1` and `rust_cam_2` produced distinct 640×360 PNG hashes around a Program
  cut while the admitted running-dog proof remained in the installed draw queue.
- Real Reach host proof: the application started and owned the checked-in renderer; authenticated switcher selection and
  the native frame route returned a verified `rust_cam_1` PNG. Browser execution was not available in this environment:
  the installed Chromium wrapper has no browser payload and Playwright's browser CDN returned HTTP 403. The committed
  browser test stops honestly at that boundary instead of claiming a page-level pass.

## Build and platform boundary

- checked-in binary: stripped GNU/Linux x86-64, dynamically loads the host Vulkan/OpenGL driver
- SHA-256: `3809cc88fe66195d5a04a7d66cdaab44129f163c2242b970217c59f83cbe1235`
- Windows binary/build: not run in this environment
- packaged Linux runtime: offline after checkout
- source rebuild: currently needs the locked new dependencies online because the old Stage-2 `vendor/` tree does not
  contain `wgpu` and the new encoding/hash crates; `rust_crate/VENDORED.md` now states that limitation instead of making
  the prior offline-source claim

## Preserved behavior

The change does not alter 2i, recording modes, show clocks, IndexedDB v3, browser 2.5D JPEG confidence, or camera
authority. Renderer initialization or frame failure returns an explicit error and never claims proven pixels.
