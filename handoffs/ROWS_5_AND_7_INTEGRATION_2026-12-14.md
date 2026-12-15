# Rows 5 and 7 integrated into main-assembly (2026-12-14, Claude)

The owner, 2026-12-14 22:58 Pacific: "Please integrate row 7 and row 5 into the program."
Rows are those of the integration ledger, `handoffs/INTEGRATION_RUN_2026-12-09.md` on `parts-assembly`.

Read this first if you are picking up: everything below marked **checked** was run in this session; everything marked
**not checked** was not. Nothing was pushed until the checks at the end passed.

## Row 5: the host webcam drives a Studio performer

Branch `claude/studio-desk-framing-2026-12-09` (tip `dae9cf1c`), which holds Codex's
`chatgpt/studio-live-performer-2026-12-08` (`fdbe6d19`).

- New files copied in: `modules/performance/studio_webcam.py`, `static/studio_live_pose.js`,
  `static/production25d_webcam.js`, `requirements-studio-webcam.txt`, its tests and test pictures, its handoffs.
- `modules/mocap_precision.py` was unchanged in main-assembly since the branch was cut, so the branch's version went in.
- `main.py`, `modules/avatar_performer.py`, `static/production25d.html`, `static/production25d_app.js` and
  `static/world_walk_glb.js` had changed on both sides: only the branch's added lines were put into today's files.
  One clash (the `window.PubCastGLB` list): both sides' functions kept.
- **Fixed while putting it in** (the branch's own handoff listed them as unfixed; plain bugs):
  - Sideways performer: limb directions are turned into the performer's own body frame (facing from the hips, or
    the shoulders at a desk; eased in from 10 to 30 degrees of turn; smoothed). A forward reach stays forward.
  - The hidden far arm, which MediaPipe copies from the near arm, is driven only at confidence 0.75 or more when the
    performer is turned 45 degrees or more. Measured on the branch's own side-on pictures: real far arm 0.86 and 0.90,
    copied far arm 0.56.
  - Head bow: the neck is aimed at a new joint, `Ears` (midpoint of MediaPipe landmarks 7 and 8), not the nose.
    Facing the webcam the bow went from about 55 degrees to about 30; turned sideways the tilt went from about
    45 degrees to under 10.
  - Tried and **not** shipped: rebuilding depth from bone length. On the real tracker frames it made results worse
    (MediaPipe's flat lengths are not steady enough).
  - Still wrong from the side, said in the manual: a raised near arm leans out about 45 degrees, a far arm reaching
    forward drifts outward. That is MediaPipe's depth estimate.
- MediaPipe is pinned at 0.10.21 because the code uses its Holistic tracker, removed in later versions. 0.10.21 exists
  for Python 3.12 (Windows build checked to exist) and not for 3.13. The Windows launcher prefers 3.12. Without
  MediaPipe, PubCast starts normally and the webcam button says to install it.

**Checked (Linux):** row 5's tests on its own branch first (3 passed); on the combined program with Python 3.12 and
real MediaPipe: tracker, framing and one recorded take in the real 2.5D Studio in Chrome (4 passed), which now also
asserts the sideways and head results above. **Not checked:** a physical webcam, a real person, Windows.

## Row 7: the renderer and recording line

The stack, lowest first: `rust-receiver-authority-2026-12-05`, `claude/renderer-continuous-2026-12-05`,
`claude/renderer-stage-2026-12-05`, `claude/studio-multicam-recording-2026-12-06`,
`chatgpt/recording-reconciliation-2026-12-09`, tip `chatgpt/day-audit-2026-12-09` (`0bd2e2b9`); plus
`chatgpt/studio-mocap-wiring-2026-12-06` (two commits). Row 6 (`claude/camera-cadet-live-2026-12-05`) is inside the
stack except its last handoff commit, which was added to `handoffs/CAMERA_CADET_LIVE_AND_TEST_REPAIR_2026-12-05.md`.

What it adds: continuous Program video, recording Rust cameras through the studio's own recorder, the renderer
drawing the painted 2.5D rooms with avatars, live motion moving an avatar, and face and hand tracking kept through
mocap (it was dropped before: test fails on old main-assembly, passes now).

How it went in:
- Files main-assembly did not have: copied. Files unchanged in main-assembly since `bbaa03cd`: row 7's version.
- Files changed on both sides: 3-way merged. Comment-only clashes took row 7's wording where it describes the
  native cameras now present; later main-assembly work (Cadet tests, the redraw-while-saving flag, PubPartner's
  meaning reference) kept.
- `rust_crate/src/native_frame.rs`: row 7's renderer as the base (depth buffer, multicamera video, rooms), with
  today's protections carried in: adapter choice (DirectX 12, Vulkan, OpenGL; hardware before software; a test cube
  before trusting a device), driver errors caught instead of crashing, a lost device reopened and the frame retried
  once, a 10 s limit on reading pixels back, the adapter named on every frame. Only device faults reopen the device;
  a request that cannot be drawn does not.
- `modules/rust_camera_runtime.py`: today's start, crash watching, restart limit, log file and exit-with-PubCast,
  with row 7's room restore and video key built into the connect step, and row 7's rule that a recording is finished
  before its renderer is stopped.
- `rust_crate/src/camera_control.rs`: row 7's one-camera-per-role rule kept; today's duplicate of it removed.

**The problem that held row 7 back, fixed.** ChatGPT, 2026-12-09: "the actual delayed-resume diagnostic exceeds the
unchanged six-frame bound" (a camera resuming 0.35 s late came out 12 frames off). Fix, as multicamera recorders do
it with one timecode:
- `rust_crate/src/camera_video.rs`: a feed may ask `&start=<unix>`; it begins on that shared slot. Earlier slots are
  not sent; a reader that connects late is sent black for the slots it missed, counted as `missing_at_start`.
  `GET /video/end?take=&at=` ends every live feed of a take on one slot after sending what is owed.
- `modules/native_video.py` and `modules/capture.py`: every start and resume gives all of a take's Rust cameras one
  start a quarter second ahead; every pause and stop ends them on one frame and lets FFmpeg finish by itself (3 s,
  then the old way). The take report warns when a camera began late, in seconds, as missing coverage.
- `tests/test_native_video_recording.py`: the two-camera pause test now runs normally and with camera 2 resuming
  0.35 s late, and requires equal frame counts and the second jump on the same frame counted from each whole file
  (it used to allow 6 frames apart). It also now picks `ws_renderer.exe` on Windows (it launched the Linux file).

**Checked:** renderer tests 39 of 39 on Linux (Vulkan, OpenGL, default) and as the Windows build under Wine 11
(default and DirectX 12); the two-camera test three times on Linux and twice under Wine with the Windows renderer
(identical frame counts every time, late camera's missing frames reported); the full run below. Once under Wine the
normal case came out with 328 frames for 7.4 s; it did not happen again in two further runs. Not explained; a slow
first FFmpeg start under Wine is a guess, not a finding.

**Not checked:** real Windows, a real graphics card, long takes, many cameras at once, the owner's laptop.

## Full run on the combined program

All on Linux, on the combined program, once:

- 228 test files (every file that starts PubCast, plus every recording, renderer, Studio, camera, mocap and
  performer test): **1,990 passed, 72 skipped, 3 failed**, 41 minutes. Of the 3:
  - `test_native_pose_only_refusal_is_preserved_at_admission_and_capture` expected main-assembly's interim refusal
    words "pose control only"; the refusal now says the renderer's camera video is not connected (row 7's wording,
    true now that Rust cameras can be recorded). Same behaviour, nothing starts. Test words updated; passes.
  - `test_native_launch_keeps_the_shared_clock_crash_safety_and_child_ownership` expected the feed address without
    the new shared start. Test updated to require the exact start time; passes.
  - `test_workspace_import_restores_appearance_and_rejects_partial_layout`: its browser cannot start its sandbox as
    the administrator account here; passes as an ordinary user (below).
- 6 row 7 tests skipped because `PUBCAST_TEST_RENDERER` was not set: run with it, the two files give **41 passed**.
- Browser tests skipped for want of a sandbox, run as an ordinary user (`tester`), 14 files: **68 passed**, then:
  - `test_pete_speaks_and_returns_to_neutral` fails, and fails the same way on main-assembly `be3bfbd` before today.
  - `test_full_browser_process_crash_preserves_take_in_reopened_profile` hangs, and hangs the same way on
    `be3bfbd`. Left out of the run.
- Webcam tests on the final tree with Python 3.12 and real MediaPipe: 4 passed.
- A real `run_reach.py` start with no settings was run after row 5 and before row 7 only; the final tree was
  exercised through the host tests above (`test_native_recording_host_integration.py` starts the real host).

## Next step

Ledger: rows 5, 6 and 7 are done. Next in table order is row 8 (walking girl experiments), which needs her call
(build or archive), then rows 9 onward.

*Claude (AI, Anthropic), 2026-12-14.*
