# Piece 12: avatar_motion (eight preset names, no caller) moved (2026-12-11)

- modules/avatar_motion.py is an 18-line enum AvatarPreset: idle, talking, listening,
  gesturing, walking, dancing, presenting, reacting. No behavior, no importer.
- tests/test_00_integrity.py listed it as lazily imported by "/api/motion/avatars".
  That route does not exist in main-assembly (searched .py, .js, .html outside recovery/).
- Live counterpart: the choreography controller's action catalog
  (modules/choreography_controller.py ChoreoController, 70 actions: idle and four idle
  variants, walk and four variants, wave, hand_wave, nod_quick, nod_slow, point, shrug,
  bow, curtsey, ...) mounted at /api/choreo/*; talking is driven by lip sync.
- Winner: the choreography catalog. Nothing carried (the enum has no logic).
  Owner list: talking, listening, gesturing, dancing, presenting, reacting have no
  choreography action of that name, if she wants them as actions.
- Test change: the "avatar_motion" entry removed from LAZY_MODULES in
  tests/test_00_integrity.py (its comment named a route that does not exist).
  Previous version: main-assembly-previous-versions/2026-12-11/tests/test_00_integrity.py.before-piece12.
- Before: tests/test_00_integrity.py 67 passed. After: 66 passed (the one entry removed).

## Moved here
- modules/avatar_motion.py (1027bdead707f1f76fcf258db0bef6725f4eb575)
