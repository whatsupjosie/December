# Autonomous camera operator hardening — December 3, 2026

## Authority and scope
User decision: the recovered Camera Engine v2 is a supplemental operator, not a replacement camera registry, director, switcher, or recording path. A human and automated camera operator can work simultaneously. This branch preserves the legacy engine and its standalone API, adds a pose-only adapter, and has no application startup hook. Do not promote or mount until tests pass.

## Changes
- Manual, locked, and external sources cannot be moved by recovered autonomous ticks.
- Opt-in adapter consumes canonical CameraManager source IDs, writes only update_pose rotation/FOV, never selects Program/Preview, and fails closed on external edits, offline/replaced sources or errors. Manual command entry must explicitly release ownership before edits (including idempotent manual commands); serialize on host event loop.
- Use live scene data supplied by host; no default scene is created by adapter.
- Pitch sign explicitly supplied by caller; verify actual renderer yaw, pitch, roll, FOV and coordinate conventions against projected images before enabling.
- Preserve roll, shot target settings, and original intent during fallback; clear removed camera references. Copy shot queues to avoid shared mutation.
- Apply framing labels and valid explicit FOV overrides; framing currently uses approximate object extents, not projected image bounds. Adjustable angular dead zone, bounded lookahead, elapsed-time interpolation. Shot readiness requires settled orientation and FOV.
- Seventeen focused unittest regressions authored. Not run: execution environment cannot clone private repository (DNS/network unavailable); GitHub connector provides content writes but no direct test runner.

## Stationary PTZ restraint (user request)
Explicit camera-level `MotionConstraint.STATIONARY_PTZ` anchors XYZ and roll at assignment. Both requested and interpolated transforms are constrained; fallback cannot bypass it. Pan, tilt and zoom remain available. Canonical adapter enables it by default; standalone legacy callers may explicitly select unrestricted mode (not a promise of implemented mobile rig motion). Repositioning requires release/reassignment or an explicit re-anchor; manual ownership remains separate. Tests cover attempted translation/roll and target-loss fallback.

## Creative shooting style (user request)
- Per-camera ShootingStyle with optional per-shot override: framing_lock (close, medium, wide and additional sizes), pan_style (deliberate, smooth, whip, shaky), acquisition (rapid or styled), visible_zoom toggle and bounded shake strength.
- Deliberate and smooth motions share progress across pan, tilt and FOV; whip mode is faster and capped; shake is an output-only angular offset, not feedback drift. Stationary PTZ remains enforced.
- Rapid acquisition is allowed only when host explicitly confirms camera absent from Program AND all recording/output paths; unknown exposure is treated as visible, Program and recording-only roles are always protected. Host must supply authoritative unexposed_sources on each tick; no inference from Preview or standby alone.
- Visible zoom off holds FOV during exposed footage, reports when reframing requires an off-air lens change, and cannot falsely mark a shot ready based on the frozen FOV. Visible zoom on permits style-coordinated zoom. Explicit framing lock takes precedence over shot FOV override.
- Style defaults in adapter: smooth, rapid acquisition when proven unexposed, visible zoom off, no framing lock. Legacy standalone nodes without style retain prior behavior. Six additional regressions authored, not executed. Motion rates and shake amplitude are provisional tuning values; real renderer footage, recording routing, shot-readiness/continuity, exposure transitions, and UI controls remain integration gates.

## Research and next work
References: Unity Cinemachine composer https://docs.unity.cn/Packages/com.unity.cinemachine%402.10/manual/CinemachineAimComposer.html ; Unreal cinematic cameras https://dev.epicgames.com/documentation/en-us/unreal-engine/cinematic-cameras-in-unreal-engine ; intelligent cinematography review https://link.springer.com/article/10.1007/s10462-024-11089-3 ; real-time cinematography https://doi.org/10.2312/SCA/SCA10/139-148 ; CineMPC https://arxiv.org/abs/2401.05272 .
- Use named shot intents and hard geometric constraints with optional AI intent compilation. Keep Python orchestration; profile before moving hot geometry into existing Rust renderer. Offline deterministic operation required.
- Next: verify projected framing with live avatar skeleton landmarks, aspect ratio, bounds, focus, headroom, lead room; multi-target shots, true occlusion/depth tests, continuity/eyeline, screen direction, safe camera path constraints, explicit camera crew assignment/de-duplication, cue scheduling and reliable shot lifecycle with canonical switch events. Provide distinct operator profiles and record director corrections for later training. No claim that learning or natural-language interpretation already exists.
- Existing legacy tick-loop bus schedules independent publishing tasks; bound queues/backpressure and test shutdown. Existing role APIs are retained for legacy callers; adapter must not instantiate a second CameraEngine. Full canonical Program/Preview state tests and capture/recording regressions required.
- Integration acceptance: human + autonomous coverage, immediate manual override, target lost/reacquired, no duplicate registry, source deletion, shot readiness, simultaneous coverage, render/record consistency, 30-minute endurance and offline operation. Run real browser/renderer proof on Windows. Verify target branch after recent main promotion before porting. Do not merge into main automatically.
