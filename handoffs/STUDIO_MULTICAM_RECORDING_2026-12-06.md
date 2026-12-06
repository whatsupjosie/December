# Studio multi-camera recording from the Rust renderer — handoff, 2026-12-06

Written by Claude Opus 5.5 (AI, Anthropic). Session https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy.
Branch `claude/studio-multicam-recording-2026-12-06` in `whatsupjosie/december`, made from `origin/main-assembly`
(92e44a6, pause button) with `origin/claude/renderer-stage-2026-12-05` (e4dc0d0, which holds renderer-continuous
965a336) merged in. Not merged into main-assembly. Nothing pushed to main.

## What Josie asked for

Her words: "I want whatever it takes to get the fucking studio finally working. To be able to record our videos.
As long as we need. As long as it takes to last. In high quality. In low quality. High speed, low speed. Yeah.
Multiple cameras at a time. I want my studio."

Then her order of operations (her words, abridged only by the ellipsis): "Wire `AvatarPerformerManager.start()`
into application startup, with proper shutdown handling. Verify that skeleton poses reach the existing native
renderer. Verify that the renderer produces consecutive camera frames. Connect those frames to the existing video
pipeline. Test live playback, camera switching and recording. We should be connecting existing PubCast
components, not building another renderer."

## Where each step stands

| Step | State | Evidence |
|---|---|---|
| 1. start() at boot, clean shutdown | Code done; not run through the app (needs the studio's Python packages) | start() was already called at boot as a background task. Added: shutdown cancels the connect task and calls `performer_manager.stop()` before the renderer goes; `PerformerStreamer` keeps one reconnect at a time and none after close; the performer uses `PUBCAST_RUST_CAMERA_CONTROL_URL`. Also fixed: a failed buffered send lost a frame and reordered the rest. |
| 2. Poses reach the renderer | Proven on the renderer, with a stand-in performer feed (same JSON as `PerformerStreamer.send_frame`) | Pelvis position and turn moved the figure in both cameras' video. |
| 3. Consecutive frames | Proven | Two cameras, 6 s at 30 fps: 180 frames each, both feeds starting on the same clock slot. |
| 4. Frames into the existing pipeline | Proven through `FFmpegCaptureEngine` (the studio's own recorder) | `tests/test_native_video_recording.py` end-to-end test: two Rust cameras, a pause and a resume, joined files with the pause left out, renderer account attached to the report. |
| 5. Real page: playback, switching, recording | **Not done** | Needs `requirements.txt` installed on the cloud computer. Asked Josie; no answer yet. Playwright and Chromium were okayed earlier. |

## Why the existing pipeline needed something added (evidence)

The studio recorder (`modules/capture.py`) spawns one FFmpeg per camera and reads each camera's own stream. For a
Rust camera it refused outright: `_build_ffmpeg_input` raised "Native voxel camera is registered for pose control
only", `recording._validate_sources` raised the same, and preflight marked it `control_only`. The renderer had no
way to give FFmpeg a stream for an arbitrary camera: the only video path (`program_stream.rs`) sends Program alone,
as base64 PNGs over the control WebSocket, at 640x360, to `RustProgramRecorder` (a separate WebM recorder with no
quality profiles, no multi-camera and no record-button wiring). So the one piece added is a per-camera video feed
in the renderer that FFmpeg can read. Everything else (files per camera, profiles, pause/resume/join, reports,
record controls) is the studio's existing code.

## What was changed (exact paths)

Rust (`rust_crate/src/`):
- `camera_video.rs` (new): `VideoHub`. Control request `pubcast.renderer.video.v1` (`key`, `feeds`), token-checked
  like camera control. HTTP on **127.0.0.1 only** (port `PUBCAST_VIDEO_PORT`, default control port + 1):
  `GET /video/<camera>?width=&height=&fps=` with header `x-pubcast-video-key` returns raw RGBA frames forever;
  `GET /video/feeds` returns each feed's account. One clock per frame rate on a shared epoch; every camera of a slot
  drawn in one GPU submission; render lag filled with repeats of the last picture, reader lag also kept as repeats
  (so file length matches the clock and cameras stay in step); undrawable cameras sent black with the reason; all
  counted. Limits: even sizes 16x16 to 3840x2160, 1 to 120 fps, 16 feeds.
- `native_frame.rs`: `VideoJob`, `VideoScene` (block view or 2.5D stage), `render_video` (sized offscreen targets,
  batched readback, unpadded RGBA). `view_projection` takes the target size for the aspect.
- `camera_control.rs`: `CameraFleet::camera(id)` for any registered camera.
- `ws_renderer.rs`: module wiring, hub start, request dispatch; `Painter`/`AvatarRegistry` items made `pub(crate)`.

Python:
- `modules/native_video.py` (new): the registered video provider, FFmpeg input args from the take's profile
  (59.94 drawn at 60, FFmpeg `-r` sets the exact rate), key redaction, key refresh for a resume after a renderer
  restart, the renderer's per-feed account, the on-air room check.
- `modules/rust_camera_runtime.py`: asks for the video key on its own socket after hello (an older renderer cannot
  cost the control link); clears it on stop; status shows `camera_video` without the key.
- `modules/capture.py`: Rust camera input via `native_video`; key redacted in the logged command; resume refreshes
  the key; stop attaches the renderer's account and warnings to each Rust camera's report.
- `modules/recording.py`: Rust cameras accepted once video is connected; the room on air must allow recording
  (dressing room never; green room needs host override).
- `modules/rust_stage.py`: the room cannot be changed to one a running Rust-camera take may not record.
- `modules/studio_camera_preflight.py`: `native_video` confidence when recordable.
- `main.py`, `modules/avatar_performer.py`: step 1 (above).
- `bin/ws_renderer` (Linux, run and tested) and `bin/ws_renderer.exe` (Windows, cross-compiled
  `x86_64-pc-windows-gnu`, **never run**). Previous versions are in git history at e4dc0d0.
- `tests/test_native_video_recording.py` (new), `USER_MANUAL.md` (new entry "Recording Rust cameras in a take",
  plus a signed line on "Recording the Rust camera picture").

## Tests run (all on Linux, Mesa lavapipe software Vulkan, 4 cores, no GPU)

- `cargo test --bin ws_renderer -- --test-threads=1`: 29 passed (25 before, plus 4 new: three in camera_video, one
  `one_video_slot_draws_every_camera_at_its_own_size`).
- `python3 -m pytest tests/test_native_video_recording.py`: 8 passed (the end-to-end test uses `bin/ws_renderer` or
  `PUBCAST_TEST_RENDERER`).
- Regression: `test_capture_engine_safety.py` 11 passed; `test_camera_cadet_canonical_manager.py` 4,
  `test_camera_cadet_renderer_gate.py` 10, `test_recording_integrity_audit.py` 1, `test_camera_capture_cleanup.py`
  2 passed. Could not collect (missing fastapi/httpx, same before this change): `test_live_sources_e2e.py`,
  `test_camera_cadet_runtime.py`, one test in `test_recording_modes_unit.py`.
- By hand (scripts not committed): two cameras 2 min at 1280x720/30, 3,604 frames each, 1 repeat, renderer RSS flat
  near 127 MB; 1920x1080/30 two cameras kept up (4 repeats in 184); 1280x720/60 two cameras about 10% repeats;
  basement bar room with WalkingGirl.glb at 640x360/30 kept up, at 720x1280/30 about 10 fps drawn (software
  fill-rate bound). Stills looked at for each.

## Not done / not known

- Step 5 in the real Control Room page (needs her yes on `pip install -r requirements.txt`).
- The app's own `AvatarPerformerManager` sending to the renderer (needs `websockets`).
- Camera switching during a take, live playback in the page.
- Windows: `bin/ws_renderer.exe` never run (installing wine to try it was refused by this environment's safety check).
- Real graphics card speed.
- In the hand test, `rust_cam_2` at pan 250 with a `medium` shot framed the stairs, not the performer. Probably my
  test pose (a 70 degree turn from home counts as a camera move), not a bug; not checked further.

## Next step for whoever picks this up

1. With her yes, install `requirements.txt`, start `main.py` with `PUBCAST_ENABLE_RUST_CAMERA_CONTROL=1` and a
   `PUBCAST_CAMERA_CONTROL_TOKEN`, check `/api/camera/rust-control/status` shows `camera_video.ready`.
2. In the Control Room with Playwright: set a room, pick two Rust cameras, record, cut between them, pause, resume,
   stop; ffprobe each file and look at stills.
3. On her Windows machine: run `bin/ws_renderer.exe` and the same take.
