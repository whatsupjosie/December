# e-Pete renderer restart loop (2026-12-15)

Written for an agent or person with no other context. Signed: Claude (AI, Anthropic), session of 2026-12-15,
branch main-assembly, base commit dbeb5c04.

## The problem (verified by reading the code and on a real start)
- `modules/pete_enhanced.py` `_twin_engine_monitor_loop` checks health every 2 s. With no renderer alive the health is
  EMERGENCY, and `_handle_twin_engine_emergency` ran on **every** check, for as long as PubCast ran: an ERROR line,
  `voxel_integration._restart_voxel_engine()` and `_activate_emergency_protocols()` (a WARNING line with metrics).
- `_restart_voxel_engine` (modules/pubcast_voxel_integration.py) is a placeholder: it logs a warning and returns False.
  So nothing was really restarted, yet `restart_count` went up by one every 2 s.
- Two owners for one renderer: the camera runtime (modules/rust_camera_runtime.py) starts `bin/ws_renderer` with the
  camera-control password and has its own crash restarts (5 a minute). e-Pete's `VoxelWebRTCBridge` also started a
  password-less copy on the same port 8765 whenever nothing was listening.

## What changed
- `modules/pete_enhanced.py`
  - The 2-second check body is now `_twin_engine_check_once()`; the loop calls it (same steps, same order).
  - One emergency = one episode. On its first check: one ERROR line, emergency protocols **once**.
  - Tries to bring the renderer back after waits of 2, 4, 8, 16, 32, 60 s (`RENDERER_RETRY_DELAYS_S`, about 2 min).
    `restart_count` now counts real tries.
  - After the 6th failed try: one ERROR line and **one** `_tell_jeremy("critical", ...)` with the last reason. It
    goes through the existing path (`to_jeremy` → `main._e_pete_to_jeremy` → `JeremyIntake.raise_item("e_pete",
    "twin engine health", ...)`), so it updates the item already raised for the emergency: one item, counted 2.
  - Then it only looks every 60 s (`RENDERER_WATCH_S`) whether the renderer's port answers, and starts nothing. When
    it answers, e-Pete connects its probe and restarts its frame monitor; the health leaves EMERGENCY and
    `_end_emergency_episode()` resets the tries for the next emergency.
  - Renderer turned off, no renderer file, or no renderer connection part: no tries at all, one word to Jeremy why.
  - New `renderer_owner` attribute. With an owner, recovery calls `owner.start()` (the camera runtime's own start,
    with its password and lifecycle lock) and e-Pete's `VoxelWebRTCBridge` is made with `auto_start=False`, so e-Pete
    never starts its own copy. With no owner (standalone e-Pete) the old self-start path is used.
- `main.py`: sets `candidate_pete.renderer_owner = application.state.rust_camera_runtime` before e-Pete starts.
- `modules/voxel_webrtc_bridge.py`: `connect_renderer_websocket` does not start a second renderer while one it started
  is still running but not listening yet.
- `tests/test_epete_renderer_recovery.py` (new, 9 tests), USER_MANUAL.md section **e-Pete when the camera renderer is
  not running** (and one line in the Jeremy troubleshooting list), TESTS_A_PERSON_RUNS.md entry.

## Tested before and after (Linux cloud computer, no graphics card: the renderer exits with "no native GPU or
standards-compliant software adapter is available", which is exactly the case being fixed)
- **Harness** (e-Pete's real monitoring loop, 30 pretend minutes, no renderer; script kept outside the repo):
  before: 900 restart calls, restart_count 900, emergency protocols 900, 900 WARNING/ERROR lines (all ERROR).
  After: 6 tries, restart_count 6, emergency protocols 1, 13 WARNING/ERROR lines (2 ERROR), Jeremy raised twice into
  one item.
- **New tests**: before (copied onto dbeb5c04) 9 failed; after 9 passed.
- **Every test file that touches e-Pete, the renderer bridges or the camera runtime** (21 files) plus
  test_jeremy_queue.py: before 16 failed, 178 passed, 6 skipped; after 16 failed, 187 passed, 6 skipped. The same 16
  fail both times, all needing a renderer that can draw (no graphics adapter here):
  test_rust_renderer_lifecycle.py (8), test_native_video_recording.py (2), test_native_recording_host_integration,
  test_packaged_renderer_bridge, test_performer_host_lifecycle, test_rust_native_renderer_launcher.
- **Real start**, `python run_reach.py --port 8811 --data-dir <fresh folder> --no-browser --no-legacy-2i`:
  before (100 s): 47 `ERROR pubcast.pete_enhanced` lines, "Twin engine system failure - attempting recovery" every 2 s.
  After (330 s): 2 ERROR lines. Log lines:
  `e-PETE: twin engine emergency: no renderer is alive. Trying to bring it back 6 times over about 122 seconds.`
  `e-PETE: starting the renderer again (try 1 of 6)` ... `next try in 4 seconds` ... through try 6, then
  `e-PETE: I tried to start the camera renderer 6 times over about 122 seconds and it did not come up. Last reason:
  the camera runtime could not start it: packaged Rust renderer exited with code 1. ...` and then nothing more.
  Jeremy's intake (data/crickets/jeremy_intake.db): one `e_pete` "twin engine health" item, critical, times 2.
- **Real start, renderer comes up later:** after e-Pete gave up, a stand-in answering `{"ok": true}` on 127.0.0.1:8765
  was started: `e-PETE: renderer is answering again (found on a once-a-minute look)` 4 s later, then
  `twin engine emergency over (health now critical)` (critical = alive but no browser stream, as before). When the
  stand-in stopped, a new emergency began with fresh tries.

## Not checked
- Windows, Josie's laptop, a real graphics card, a real renderer coming back (only the stand-in), the browser.
- On a renderer that is back, Jeremy's item stays open until someone settles it in Jeremy → Cases (no automatic
  close; JeremyIntake has no sender-side close and I did not add one).
- The camera runtime's own answer when e-Pete's `owner.start()` finds the renderer alive but the camera link broken
  was only exercised through the stand-in, whose hello the camera runtime may not accept; e-Pete's own probe decides.

## Next
- A person runs the checks in TESTS_A_PERSON_RUNS.md, "e-Pete when the renderer is not running".
