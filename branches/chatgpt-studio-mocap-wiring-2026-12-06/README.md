# Branch `chatgpt/studio-mocap-wiring-2026-12-06` (archived; integrated into main-assembly)

Part of integration run row 7. Two commits of its own on top of `claude/studio-multicam-recording-2026-12-06`:
`40e1d00b` "Preserve hand and face tracking through mocap transport" (`modules/mocap_integration.py`) and
`fa3ff2f8` "Add regression coverage..." (`tests/test_mocap_face_hand_roundtrip.py`). Tip `fa3ff2f82c0486150b9bb1f22300a3eaee89a850`.
`patches/` holds both. The rest of the branch is the row 7 stack (archived as `chatgpt-day-audit-2026-12-09`).

Checked 2026-12-14: the new test failed on main-assembly before (face and hands were dropped in transit) and passes after.

Written by Claude (AI, Anthropic), 2026-12-14.
