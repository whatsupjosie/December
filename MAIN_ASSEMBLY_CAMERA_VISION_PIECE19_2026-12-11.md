# Piece 19: camera vision runs on the room's own cameras

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What was installed

- main-assembly commit: a4918259 (on top of 1c65fe5b, piece 18).
- The vision routes (`/api/vision/...`, `modules/pubcast_vision_routes.py`) and `main.py` now use `modules/vision.py`'s `PubcastVisionManager`.
- `modules/pubcast_vision_integration.py` (blob b472166d737ab90f36b1216d136f00636bca1511) left main-assembly. The same blob is in this branch at `modules/pubcast_vision_integration.py`.
- Previous versions of the edited files are in `main-assembly-previous-versions/2026-12-11/`: `main.py.before-piece19`, `modules/vision.py.before-piece19`, `modules/pubcast_vision_routes.py.before-piece19`.

## Which version won, and why

Two versions of the same vision manager were in main-assembly.

- `pubcast_vision_integration.py` (the one the host used) imported `camera_manager`, a module that does not exist at the top level, so it always ran detached ("CameraManager not available, using standalone mode"). It saw none of the room's cameras, answered "Switched to camera nope" for a camera that does not exist, never moved the room's Program, and captured no frames during a broadcast unless a scene update was posted.
- `vision.py` (no caller) binds to `modules.cameras.CameraManager`, the same manager the switcher uses: it builds a vision camera for each room camera, starts with the room's Program, registers new vision cameras with the switcher, moves Program on a switch, refuses unknown cameras, scores cameras for auto-select by quality, avatars, objects and focus, and runs a capture loop (6 per second) while broadcasting.

`vision.py` wins. Carried from the old file into it: `frames_captured` and `broadcasts_started` in the status, `shutdown()`, and synchronous `set_primary_camera` and `stop_broadcast` (the routes and the stream socket call them without waiting; `vision.py` had them as coroutines, which the routes would have dropped). Fixed while there: a seen object's screen position is now measured from where the camera points (it ignored the camera's rotation, as `handoffs/REALITY_OPERATOR_ROADMAP_2026-12-03.md` notes). The routes now give 404 over HTTP, and an error on the stream socket, for an unknown camera.

Not wired: `vision.py` can send its events (broadcast start and stop, primary camera) to a callback; nothing in the host listens for them, and the camera manager already announces Program changes itself.

## Tests, before and after (RAN)

Real host (`run_reach.py`, owner token, script `vision_proof.py`):
- Before (port 8167, 1c65fe5b): vision cameras 0, primary none; switch to "nope" 200; switch to cam_test 200 but the switcher's Program stayed wide_shot; 0 frames in 1.5 s of broadcast; 0 tracebacks.
- After (port 8168, working tree of a4918259): vision cameras 6, primary wide_shot; switch to "nope" 404; switch to cam_test moved the switcher's Program to cam_test; 63 frames in 1.5 s of broadcast (7 cameras), none after stop; 0 tracebacks.

New `tests/test_vision_room_cameras.py` (5 tests): 5 failed before (run against the old manager), 5 passed after.

Every test file that names `modules.cameras`, the switcher or `/api/cameras` (67 files) plus `test_06_regression`, `test_03_health`, `test_02_routing` and the new file: 12 failed before, 7 failed after; the same 7 fail before and after (Chromium, native renderer and host-recovery tests), plus 15 errors in `test_reconstruction_e2e.py` both times. Vision guard tests (`test_dedicated_socket_and_stage_security`, `test_request_guards`): 41 passed before, 46 with the new file after.
