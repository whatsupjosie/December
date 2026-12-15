# The 2.5D room stage on the Rust renderer, 2026-12-05

Branch `claude/renderer-stage-2026-12-05`, written by Claude Sonnet 5.5.
Session: https://claude.ai/code/session_013UWB21Q9mLkHxo3VStMWij

## Why
The native Program picture was a figure of small cubes on a dark background. The World Walker already
shows her painted rooms with an acceptable avatar, so the renderer now follows it.

## Base and provenance
- From `claude/renderer-continuous-2026-12-05` (965a336), merged with `claude/camera-cadet-live-2026-12-05` (665a665).
- Floor, cut-outs and size rule: `static/world/world.json` and `static/world_walk.html` (read, not changed).
- Lights and the 8 degree view: `static/world_walk_glb.js`. Avatar: `static/world/test_avatars/WalkingGirl.glb`
  (CC-BY, see its CREDITS.md). No picture, boundary or saved record is edited.

## Design
Three approaches were considered: Python computes the 2.5D layout and Rust draws (chosen: one source of truth
for the verified rules); reimplementing the rules in Rust (a second source of truth); capturing the walker in a
browser (needs a browser open). Flat paintings get a pan and zoom camera, not an orbit.

Defaults chosen by Claude, open to her change: `rust_cam_1` wide, `rust_cam_2` medium; medium and close framing
amounts; picture starting spot when there is no saved one.

## Paths
- New: `modules/rust_stage.py`, `rust_crate/src/{glb,stage,stage_gpu}.rs`, `rust_crate/src/stage_frame.wgsl`,
  `tests/test_rust_stage_2026_12_05.py`, `tests/test_mocap_parent_space_2026_12_05.py`.
- Changed: `main.py`, `modules/{rust_camera_runtime,rust_camera_routes,rust_program_recorder,avatar_performer}.py`,
  `rust_crate/src/{ws_renderer,native_frame,program_stream}.rs`, `static/studio25d_remote_feed.js`,
  `tests/test_studio25d_confidence.cjs`, `tests/test_rust_program_authority.py` (its stand-in connect now accepts the
  larger frame limit the host passes; a 1,000,000 byte picture is over the library default once encoded),
  `USER_MANUAL.md`, `STATUS.md`, `bin/ws_renderer.exe`.
- Previous versions: the parent commit.

## Two faults found and fixed on the way
1. `MocapRetargeter` sent world rotations as parent-relative ones. Reproduced with the real converter and the
   real renderer (arms hanging down drew with forearms folded across the ribs); the new test fails on the old file.
2. The Control Room native monitor refused frames over 240,000 bytes; room frames are about 380,000 to 520,000.
   The native limit is now 1,000,000, matching the server. The 2.5D preview limit is unchanged.

## Tested (RAN, Linux, Mesa software Vulkan)
- Rust: 53 tests passed (single thread).
- Python, files matching rust/camera/record/avatar/mocap/world/studio_progress/integrity, browser files excluded:
  596 passed, 19 skipped, 1 failed; the failure was a wrong method name in the new test, then 16 of 16 passed.
  The whole repository suite was not run. Node: 10 of 10 confidence monitor tests.
- Green room against the World Walker in Chrome: same spot (642, 579.6), same height (411.71 picture pixels),
  silhouette boxes within 4 pixels at 1260 wide. Same cut-out behaviour at the coffee table.
- All 15 views with a floor drew. Control Room in Chrome. (Both with sign-in off.)
- Separately, via `run_reach.py` with sign-in on: sign in, saved spot, stage, cut, frame, short take, clear.
- Recording: 31 s take, 935 frames, 0 black. Dressing room refused; green room refused without permission;
  switching a take into the dressing room refused; a room set on the renderer behind the host's back recorded black.
- Windows executable cross-built.

## Untested or open (UNKNOWN)
- The Windows executable has never run. No real GPU. The manual's PowerShell was not executed.
- Imported avatars (only GLB, one skin, PNG textures, linear or step animation are read).
- No button, no sound, no movement across the floor, nothing but the first performer is followed.
- The dressing room may be shown on Program and the monitor; only recording is blocked. Her call.
- Camera Cadet moves are applied as pan and zoom; its framing of 3D marks was not tuned for paintings.
- Preview monitor for a native camera shows the Program frame (existing behaviour). Control Room overlay
  text sits on top of the picture (existing).
- Camera capture to avatar: MediaPipe's downward y axis is not visibly flipped, and `POSE_LANDMARK_MAP` names
  leg points by where a bone starts but arm points by where it ends. Read in code, not reproduced.
- The coffee table cut-out in the green room leaves the decanter and glass out. Traced data left unchanged.
- The renderer listens on all network interfaces and accepts motion without a token (existing). Stage and camera
  requests do need the token.

## Session record
She asked how PubCast was doing; then for a full download and for Claude to take over the renderer because GPT
kept saying it could not do it in its environment. Claude delivered continuous native video (965a336) and asked
whether to draw a real avatar and set next. She answered: "just make sure to use the lessons we have from the
World Walker." This branch is that work. No further reply from her arrived while it was done. Her standing
preference in force: "stop lying to me and ruining what im trying to do. If the first way you try to do
something doesn't work don't just give up think about the problem and try to think of another way".
