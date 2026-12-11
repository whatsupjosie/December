# Piece 15: universal_avatar_builder_v1 checked against the live avatar pipeline; live wins (2026-12-11)

- modules/universal_avatar_builder_v1.py: skeleton definitions (89-bone UE5-style with twist and
  finger bones, 39-bone), validation, and a builder class. No importer anywhere in main-assembly.
- Direct check (main-assembly 4c02479): `UniversalAvatarBuilder.from_bone_count(89, gender="MANNY")`
  validates, but `build(dir)` prints "Would build ..." and writes no file (the directory stays
  empty). Its own comment says "Placeholder - actual build logic would go here". The docstring
  promises `from_glb` and `retarget_to`; neither exists on the class.
- Live counterpart: modules/avatar_likeness (retarget.py, rerig.py) reads a real GLB, maps it to
  the canonical skeleton (retarget.MIXAMO_MAP, 22 bones) and rebuilds a rigged GLB. The 22 live
  canonical bones are all present in this module's 89-bone list, so nothing in it is missing
  from the live path.
- Winner: the live avatar_likeness pipeline. Nothing carried. The 89-bone list (twist and finger
  bones) stays here in the archive if a finer rig is ever wanted.
- Tests: tests/test_avatar_likeness.py + tests/test_00_integrity.py: 66 passed, 1 skipped
  before the move and 66 passed, 1 skipped after.

## Moved here
- modules/universal_avatar_builder_v1.py (1917bf1c014cd3a64dea080677b648438ecb48ae)

## Also stored
- main-assembly-previous-versions/2026-12-11/modules/media_intake_routes.py.before-piece14:
  media_intake_routes.py as it stood before piece 14 (uploads now need the crew role and land in
  the host's data directory; see the ledger on parts-assembly).
