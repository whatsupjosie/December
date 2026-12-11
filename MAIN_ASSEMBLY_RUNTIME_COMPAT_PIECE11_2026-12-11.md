# Piece 11: runtime_compat_bootstrap checked against the live mount; one fix carried (2026-12-11)

From handoffs/AUDIT_WHAT_THE_HOST_LOADS_2026-12-01.md ("NO code caller").

## Which one wins
- modules/runtime_compat_bootstrap.py `mount_runtime_compat_routes` mounted
  create_runtime_control_router and create_stage_compat_router, passing the running
  performance manager and choreography controller.
- The live host already mounts both routers: modules/production_routes.py
  create_production_router (main.py, include_overlapping_compat_routes=False), so main.py's
  own choreo/performance/state routes keep one owner each
  (tests/test_full_host_route_authority.py checks no method and path has two owners; the
  bootstrap mounts the overlapping routes too, so mounting it would break that).
- Winner: the live production_routes mount.

## What was carried
- The live routers find the running systems on app.state. main.py put performance_manager
  there but kept choreo_controller only in a module variable.
- Before (real launcher, main-assembly 946c121, port 8159, owner token):
  GET /api/choreo/status -> {"status":"unavailable","available":false,"subsystem":"choreo_controller"}
  while the log said "[2c/12] Choreography controller ready — 30.0 Hz | 70 actions".
- Fix (main.py, step 2c): application.state.choreo_controller = choreo_controller.
- After (91c00f5, port 8159): GET /api/choreo/status -> {"status":"ok","available":true,
  "running":false,"fps":30.0,...}. /api/performance/status and /api/switcher unchanged.
  0 tracebacks.
- Previous version: main-assembly-previous-versions/2026-12-11/main.py.before-piece11.

## Tests
- Before: tests/test_runtime_compat_bootstrap.py + tests/test_full_host_route_authority.py:
  6 passed. New tests/test_choreo_status_live.py (boots the full app): failed before
  ("unavailable"), passes after.
- After the fix: choreo test, test_runtime_control_routes, test_full_host_route_authority,
  test_runtime_compat_bootstrap: 11 passed.
- After the move: test_choreo_status_live, test_runtime_control_routes,
  test_full_host_route_authority: 10 passed, 1 warning.

## Moved here
- modules/runtime_compat_bootstrap.py (268ed888c994b88ca32f282fc43d0bf3a430378f)
- tests/test_runtime_compat_bootstrap.py (d5190466022fda3eefe1914dcf17e561ff240e33)
