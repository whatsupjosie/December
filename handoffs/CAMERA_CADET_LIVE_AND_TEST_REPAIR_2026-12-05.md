# Camera Cadet live mirroring, Rust test repair, typewriter keys — 2026-12-05

Written by Claude Opus 5.5 (session https://claude.ai/code/session_013UWB21WSHtb6cAk7zfoDew).
Branch: `claude/camera-cadet-live-2026-12-05`, built on main-assembly `4c21141`. Not merged.

## The owner's words this session

- On the Camera Cadet: "It needs to run on its own and the camera move can't interrupt the bot unless the camera move is the bot actively executing the move and that is why it's busy" and "It doesn't have to wait on anyone."
- On how to choose: "Do it the way the results show is the best."
- On this pass: "address this and straighten it out. So we are working flawlessly with all departments connected, functional, effective, and hopefully fun."

## Done and verified

1. **Camera Cadet never waits** (`modules/camera_cadet_runtime.py`). The `camera_mirror_busy()` check before each tick is removed; `camera_mirror_busy()` in `modules/rust_camera_runtime.py` is now report-only.
2. **One reconciler, newest state wins** (`modules/rust_camera_runtime.py`, `_on_camera_event` / `_mirror`). Built on top of the other AI's Program authority fix (`4c21141`, handoff `handoffs/RUST_PROGRAM_AUTHORITY_2026-12-05.md`), not replacing it. That handoff listed this as open: "Existing per-event mirror tasks ... still require bounded/coalesced control."
   - Evidence, real packaged renderer `bin/ws_renderer`, 300 rapid moves: 4c21141 alone peaked at 274 waiting tasks and 299 reconcile passes; with this change, 1 task and 43 passes. Frames still render from the Program camera; after a cut to a non-Rust camera the renderer no longer treats the Rust camera as Program.
   - Why not have the renderer glide: `rust_crate/src/camera_control.rs` keeps only the latest pose per camera and cannot interpolate. Read, not run as Rust (no cargo here).
3. **Three Rust tests repaired** (`tests/test_camera_fixes_2026_11_21.py`, `tests/test_rust_native_frame_route.py`). They broke at 4c21141 because their stand-in sockets replied "ok" without camera_id/revision. Stand-ins now answer like `camera_control.rs` and `ws_renderer.rs` (read; and checked against the real binary: a snapshot it cannot draw returns ok=false, stage 2, with the reason). Each test keeps its purpose. Previous versions are in git history at 4c21141.
4. **Typewriter bottom-row keys** (`2i/2i-assets/studio-desk.css`, one rule: `pointer-events:none` on `#twoiDeskScene figcaption`). The caption strip lay over the A row and below in the compact view and caught presses. Found by tracing `tests/test_foresight_tray_typewriter_browser.py`: the click reached the tray at the A key's position, but the topmost element there was FIGCAPTION. Before: 1 of 6 runs passed. After: 8 of 8, test file unchanged. The caption still covers those keys visually; moving it is the owner's design call and was NOT done.
5. **User manual**: Camera Cadet entry and a new typewriter entry, both signed.

## Test ledger (this machine: Linux, 2 CPUs, no GPU)

- Camera Cadet + Rust Program files: 76 pass. Older Rust files: 74 of 74 pass.
- Full suite without browser tests, side by side with 4c21141: no new failures on the branch.
- Browser tests (Playwright Chromium headless shell): 349 pass, 3 fail; 2i/typewriter/tray set: 351 pass after the fix.
- **Not tested:** Windows, PowerShell, a real GPU, touch screens, the typewriter in a studio seat, Rust compiled from source.

## Still failing here, and why (not fixed)

- `test_admitted_guest_recording_browser.py::test_independently_admitted_guests_mix_record_reconnect_and_export` and `test_participant_audio_browser.py::test_two_peers_mix_controls_separate_durable_stems_and_original_server_export`. The studio stops with "Local saving cannot keep up" (`static/production25d_capture.js`, more than 8 chunks waiting). Measured with nothing else running: the studio page was frozen 21.2 of ~25 seconds (software 3D via SwiftShader on 2 CPUs); IndexedDB stalls only during those freezes, and a separate probe database stalled at the same moments. The capture code behaves as designed (stop rather than drop video). These fail the same way on 4c21141 and were already listed as failing in `handoffs/SESSION_CHECKPOINT_2026-11-13_FABLE_INTEGRATION.md` and `handoffs/PARTS_TUNEUP_2026-11-29.md`. Whether they pass on the owner's laptop is unknown to me.
- Recording tests that failed during a heavily loaded full run pass alone: 42 of 42.

## Open items, not touched

- `.github/workflows/camera-cadet-integration-gate.yml` still runs on every push to main-assembly, and 4c21141 added its own branch to that list. The owner's standing rule is not to use GitHub Actions; she also said "It needs to run on its own", which I read as the Cadet. Not changed; needs her answer.
- Rust control has no reconnect after a fault short of restarting PubCast.
- Version labels disagree (startup log v5.6, app version 5.5). "Rearview Foresight LLC" vs "Rear View Foresight LLC" in headers; the LLC is still forming.

## Next step

Owner decides whether to merge `claude/camera-cadet-live-2026-12-05` into main-assembly, whether to move the typewriter caption, and what to do with the workflow trigger.
