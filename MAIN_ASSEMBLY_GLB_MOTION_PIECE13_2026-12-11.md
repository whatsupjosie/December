# Piece 13: glb_motion_retargeter checked against the live motion consumer; live wins (2026-12-11)

- modules/glb_motion_retargeter.py: Python normalizer for avatar motion commands (canonical
  bone names, aliases, 35 degree clamp, finite numbers, kinds mocap_pose / overlay /
  procedural_animation / hold). No importer; own test (4 passed).
- Live counterpart: static/avatar_glb_motion_consumer.js, loaded by stage.html,
  stage_3d.html, control.html, camera_avatar_live.html and avatar_walk_test.html. It does
  the same work where the motion is applied: canonical aliases, finite check, 35 degree
  clamp, per-kind scales (overlay 0.45, procedural 0.55, hold 0.35, motion 1.0).
  Node test tests/test_avatar_glb_motion_consumer_node.js passes.
- Direct check: the live host's motion command (modules/camera_view_routes.py demo_motion,
  kind "motion") run through the Python normalizer comes back None, and a payload of it
  comes back with no commands: "motion" is not one of its kinds. Putting it in the path
  would drop every live motion command.
- Winner: the browser consumer. Nothing carried (every rule it has, the consumer already
  applies, and it also knows "motion").
- After the move: tests/test_avatar_likeness.py, tests/test_beefed_up_recovery_wiring.py,
  tests/test_00_integrity.py: 71 passed, 1 skipped; the consumer node test passes.

## Moved here
- modules/glb_motion_retargeter.py (e29254b693070d003931ac8e7edad708fa8d6980)
- tests/test_glb_motion_retargeter.py (d32ce4ec71049901544c578eaaa7847880416637)
