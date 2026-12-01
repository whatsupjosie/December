# Bundled avatar credits

## WalkingGirl.glb

- Original: "Walking-girl" by 7minutes, https://sketchfab.com/3d-models/walking-girl-2f9e0425e4c24166a15bf8c5f7326d6c
- Licence: Creative Commons Attribution 4.0 (CC-BY 4.0), https://creativecommons.org/licenses/by/4.0/
- Changes made: re-rigged onto the PubCast skeleton (canonical joint names, T-pose rest), scaled to 68 inches, given
  PubCast's Idle and Walk and retargeted mocap clips (Xbot's agree, headShake, idle, run, sad_pose, sneak_pose, walk;
  MakeHuman's Wave). Built with `tools/avatars/rerig_model.py` (method in `modules/avatar_likeness/rerig.py`) from the
  Sketchfab download kept in `recovery/2026-10-21/avatars/retrieved/avatar_catalog/walking-girl.glb`.
- 2026-12-01: more animation. `Idle` is now a relaxed standing idle written for her skeleton (`motion.make_relaxed_idle`),
  and 26 clips were added from Quaternius's Universal Animation Library (Talking, Walk_Formal, Walk_Casual, Jog, Sprint, Sit_Down, Sit_Idle, Sit_Talking, Sit_Up, Dance, Interact, Pick_Up, Jump_Start, Jump_Loop, Jump_Land, React_Flinch, React_Flinch_Head, Crouch_Idle, Crouch_Walk, Arms_Folded, Talking_Phone, Yes, No, Walk_Carry, Consume, Throw), retargeted onto her skeleton. The mesh, skin and texture are
  unchanged. Built with `tools/avatars/rerig_model.py ... --quaternius --relaxed-idle`.
- Animation credit: "Universal Animation Library [Standard]" and "Universal Animation Library 2 [Standard]" by Quaternius,
  https://quaternius.itch.io/universal-animation-library and https://quaternius.itch.io/universal-animation-library-2,
  Creative Commons CC0 1.0 (public domain; no credit required, given anyway). Licence texts:
  `modules/avatar_likeness/motion_sources/quaternius/License_UAL1.txt` and `License_UAL2.txt`. The source files are kept
  beside them so the clips can be rebuilt.
- The same credits are inside the file, in `asset.extras.pubcast_rerig` (`credit`, and `motion_credits` with the clip names).

CC-BY 4.0 lets PubCast use, change and share the model, including commercially, as long as this credit is given and
the changes are noted. Wherever she appears in published or shared work, credit the original as above.

## WalkingGirl_FaceStudy.glb
Derivative of the above re-rigged Walking Girl by 7minutes (CC BY 4.0). PubCast changed eye and lip vertex positions and corresponding normals; topology, texture atlas, UVs, weights and rig retained. On 2026-12-01 its animation data was brought in step with the original's (relaxed Idle and 26 Quaternius CC0 clips, see above) by laying the face-edited vertex data over the rebuilt original with `tools/avatars/regraft_vertices.py`; the face vertices are byte-for-byte the ones approved. Original source: https://sketchfab.com/3d-models/walking-girl-2f9e0425e4c24166a15bf8c5f7326d6c . License: https://creativecommons.org/licenses/by/4.0/ . The original and derivative ship separately; the derivative is not a new default performer.

## Husky_36in.glb

- Original: Husky from the Ultimate Animated Animal Pack by Quaternius, https://quaternius.com/packs/ultimateanimatedanimals.html
  (the same file as `Husky.glb` and `tests/fixtures/avatars/husky.glb`; see `tests/fixtures/avatars/README.md`).
- Licence: CC0 1.0 (public domain). No credit is required; it is given anyway.
- Change made: one root node added that stands it at 36 inches with its feet on the floor
  (`tools/avatars/scale_glb_to_height.py`). Mesh, skeleton (49 bones), skin and all 12 animations are the original bytes.
