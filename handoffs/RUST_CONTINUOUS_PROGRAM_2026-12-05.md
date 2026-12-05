# Rust renderer: continuous Program video and recording (2026-12-05)

By Claude Sonnet 5.5. Branch `claude/renderer-continuous-2026-12-05`. Not merged; main-assembly and main untouched.
Base: `rust-receiver-authority-2026-12-05` (4143137) merged with `claude/camera-cadet-live-2026-12-05` (0ae2d6a).

## Owner's request, her words
"You mind setting up a download of the full repo that I can have? And while I download that, you want to see if you can
step in and work on the renderer, because I don't think GPT is going to be able to do this. Keep saying that it can't do
it in this environment or some shit, I don't know."

## Session record
1. Asked how PubCast was going. Answered from chats and notes; a first attempt to attach the repo was refused by a
   permission check, and the answer said so. main-assembly had not replaced main.
2. Request above. Delivered `December_all_branches_2026-12-05.bundle` (63 branches, full history, 211,145,828 bytes,
   sha256 bba4fbca6e1b7edc9ae9dd49927ce49215f09b056615804c29350040a3200b63), taken before this branch existed.
3. Renderer work below.

## Verified first
The 01b code (14c6c3d), recorded as never compiled, builds; its 45 Rust tests passed unchanged.

## Changed
- **Depth buffer** (`native_frame.rs`). Before: later-drawn geometry painted over nearer geometry. A failing test showed
  it, then passed.
- **Wrong-camera race** (`native_frame.rs`). Before: simultaneous requests shared one camera uniform, and a frame could be
  drawn with another request's camera but labelled as its own. A failing test showed it, then passed.
- GPU drawing and readback now run on a blocking thread; fast PNG compression.
- Frame requests no longer advance scene time (each snapshot used to add an extra tick).
- **New** `program_stream.rs`: `pubcast.renderer.stream.v1`, token protected, one frame in flight per connection,
  missed slots skipped and visible in `slot`, explicit `gap` messages.
- **New** `modules/rust_program_recorder.py` and routes `/api/camera/rust-control/recording[/start|/stop]`.
- wgpu `dx12` feature enabled (it was off, leaving Windows with Vulkan or OpenGL only). Cargo.lock updated.
- **New** `bin/ws_renderer.exe`, cross-compiled `x86_64-pc-windows-gnu`. NEVER RUN. The emulator available crashed on its
  own basic commands. `bin/ws_renderer` (Linux) is deliberately unchanged and lacks streaming.
- Three tests that failed since 4c21141 were updated to the stricter reply identity. One changed meaning: a "successful"
  snapshot with no frame is now expected to be refused (the test was renamed).

## Results
- Rust: 47 passed (`cargo test --locked -- --test-threads=1`, online crates; `.cargo/config.toml` moved aside because
  `vendor/` is incomplete, now also missing the dx12 crates). Running GPU tests in parallel panics inside wgpu's EGL
  backend here, so keep one test thread.
- Python: all `tests/test_rust_*.py` and `tests/test_camera_*.py` passed with PUBCAST_TEST_RENDERER set; 6 browser tests
  skipped (no Playwright). The whole repository suite was not run.
- Live server (uvicorn main:app): 60.3 s take, 30 fps, six cuts, 1801 frames received, 8 repeated, 1 black, 1 skipped,
  full decode clean. Software GPU. Test performer sent only a moving Pelvis.

## Judgment calls the owner can change
Start/stop need `mod`; video is VP8 WebM 640x360 with no sound; black (not a frozen picture) during a gap; two hour cap.

## Not done (queue task 01 stays ACTIVE)
- Run on Windows and real graphics hardware.
- The renderer draws only joint blocks: no set, room art, meshes or skin. This is the largest gap in what the video shows.
- Studio confidence monitor still polls single frames. No recording button. No audio (task 02, with the 30 minute run).
- Receiver still keeps stale non-selected slots until restart.

Next step: have the owner try `bin/ws_renderer.exe`; then decide what the native picture should draw first.
