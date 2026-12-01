# Walking girl: relaxed standing idle and 22 more animations (2026-12-01)

Branch `claude/walking-girl-animations-2026-12-01`, cut from `origin/main-assembly` at 43d1fef. Not merged, not pushed to
`main` or `main-assembly`. Written for a reader who has seen none of the conversation.

## Why

Josie, 2026-12-01: "We need to equip Josie there with a lot more animation, including idle standing. She looks like she's
trying to take a poop standing up." The Walking girl's `Idle` was the procedural one from `motion.make_idle`: legs dead
straight and together, hands held out from the body. It reads as a stiff mannequin. The file also had only ten clips.

She then attached existing animation files (see "What was read in her uploads"). Her standing rule is to check for a more
advanced existing version before building; none of them contained a usable standing idle for a skinned human, so the
animation itself comes from a CC0 library and one procedural clip written for her skeleton.

## What changed (exact paths)

New:
- `modules/avatar_likeness/motion_library.py`: which Quaternius clips are taken, the names they get, which of them stand in place.
- `modules/avatar_likeness/motion_sources/quaternius/`: `AnimationLibrary_Godot_Standard.glb`, `UAL2_Standard.glb`, `License_UAL1.txt`, `License_UAL2.txt` (14.7 MB; CC0 1.0). Kept so the clips can be rebuilt.
- `modules/avatar_likeness/regraft.py` and `tools/avatars/regraft_vertices.py`: lay one GLB's POSITION and NORMAL data over another GLB with the same mesh (used for the Face Study).
- `tests/test_walking_girl_animations.py` (18 tests).
- `recovery/2026-12-01/avatars/previous/WalkingGirl_before_animations_2026-11-30.glb` (sha256 b982da8d9e968f1b676b0688ddd6c085ffda0a2718cd58f9f38d40d2c186209f, byte-identical to the file shipped before) and `WalkingGirl_FaceStudy_before_animations_2026-11-30.glb` (sha256 starts a3b9e88b85fd278b; git blob c94353fa9a4dd06cf545236ab29586b2b6510113, the blob named in the face-study handoff).
- `handoffs/walking_girl_animations_2026-12-01/`: six render sheets, each comparing the source mannequin with her at the same moments, front and side.

Modified:
- `modules/avatar_likeness/retarget.py`: reads rigs named like Mixamo, Unreal (`pelvis`, `upperarm_l`) or Rigify (`DEF-hips`); `SourceRig.naming`; `source_rest_offsets` now uses accumulated rest transforms; `retarget_clip` gets `rest_offsets` and `hips_from_rest`. The Mixamo arithmetic is unchanged.
- `modules/avatar_likeness/rerig.py`: `MotionSource` (a library, which clips to take and what to call them, and the limits below), `relaxed_idle` option, `motion_credits` written into the file.
- `modules/avatar_likeness/motion.py`: new `make_relaxed_idle`, `neutral_stance`, `stand_relaxed`, `STANCE_ABDUCT_DEG`. `make_idle` and `default_clips` are untouched, so every other avatar builds as before.
- `tools/avatars/rerig_model.py`: `--quaternius` and `--relaxed-idle`.
- `static/world/test_avatars/WalkingGirl.glb` (1,553,144 bytes, 36 clips) and `WalkingGirl_FaceStudy.glb` (same size, same 36 clips, her face edit kept).
- `static/world/test_avatars/CREDITS.md`, `STATUS.md`, `tests/test_avatar_rerig.py` (one test changed, see below), `tests/test_world_walk_glb_browser.py` (one test added).

## The idle, and one thing I got wrong on the way

First attempt: I took Quaternius's own `Idle_Loop` as her `Idle`. It retargeted faithfully (her angles equal the source's), which is exactly the problem: it is an athletic ready stance, thighs about 38 degrees apart, knees bent about 27 degrees, head forward. Rendered on her it is too close to the look she objected to. I had claimed that faithful retargeting meant a good idle; that was wrong, and the posture measurements and close-up renders showed it. It is not used.

What ships instead is `motion.make_relaxed_idle`, 6 seconds, 12 keys per second, closing exactly on its first frame:
- feet about a hip width apart (thighs 6.3 degrees apart at most, measured), soles kept flat (0.0 degrees from level);
- the weight rolls slowly from one leg to the other: the loaded leg stays straight, the free knee softens (9 degrees at most), the pelvis rolls up to 2.8 degrees and the shoulders roll the other way;
- breathing in the chest and collarbones every 3 seconds; arms hang a little forward with soft elbows (at most 17.4 degrees from straight down, with bent elbows and hands relaxed) instead of held out; small head drift;
- no hip translation, so the avatar's own standing height is used.

The library clips that stand in place (Talking, Arms_Folded, Talking_Phone, Yes, No, Consume, Interact) were recorded on that same wide mannequin stance. They keep their upper body exactly as recorded (checked: the world orientation of spine, neck, head, arms and hands matches to 1e-6) and stand on the same planted, hip-width legs as her Idle (`motion.stand_relaxed`). Sitting, walking, jogging, dancing, jumping, picking up, carrying and throwing use the recorded legs, since the legs are the motion.

## The clips she now has (36, in file order)

Unchanged, first: Idle (replaced, see above), Walk, Mocap_agree, Mocap_headShake, Mocap_idle, Mocap_run, Mocap_sad_pose, Mocap_sneak_pose, Mocap_walk, Mocap_Wave. Then, from Quaternius: Talking, Walk_Formal, Walk_Casual, Jog, Sprint, Sit_Down, Sit_Idle, Sit_Talking, Sit_Up, Dance, Interact, Pick_Up, Jump_Start, Jump_Loop, Jump_Land, React_Flinch, React_Flinch_Head, Crouch_Idle, Crouch_Walk, Arms_Folded, Talking_Phone, Yes, No, Walk_Carry, Consume, Throw.

Order matters: the walker takes the first clip matching `/walk/i` ("Walk") and `/idle|stand|breath/i` ("Idle"), and the Studio's Gesture takes the first match of its pattern ("Mocap_Wave"). The new clips come after those, so nothing the world or Studio picks has changed except what `Idle` looks like. A test pins this.

## Provenance

- Quaternius "Universal Animation Library [Standard]" and "Universal Animation Library 2 [Standard]", CC0 1.0, https://quaternius.itch.io/universal-animation-library and https://quaternius.itch.io/universal-animation-library-2. Downloaded in this session; licence files are beside the GLBs.
- Her model: "Walking-girl" by 7minutes, CC-BY 4.0, rebuilt from `recovery/2026-10-21/avatars/retrieved/avatar_catalog/walking-girl.glb`.
- Why these clips of the 89 (second pass below adds four more): the packs are game-oriented (swords, pistols, spells, swimming, zombies, farming). I took only what makes sense for a woman in a studio, a bar or a podcast. Left out on purpose: clips that need a prop or surface PubCast does not draw (a rail to lean on, a wall to push) and `LayToIdle`, whose pose ends with the legs apart. The choice of which clips to include is mine, not hers.

## Second pass (same day): "look for any animations we can use that we don't have right now"

Her words, after I had been looking at her new uploads only for a standing idle: "Don't just look at them for standing idle, look for any animations we can use that we don't have right now." So I went back through everything for clip data, not names.

What was found, by source:
- Her uploads (17 files: 14 loose and 3 zips; 8 of the loose ones have a copy already in the repo): none contains recorded or keyframed skeletal clips that fit her skeleton. `animation_presets_complete.py`/`.js` is a gesture vocabulary whose axis conventions and units are inconsistent (names and intent, not values). `FemAffect_AnimPack` is a layer model with parameters and a state machine, no clips. `Cinematic_AnimPack_Extension` is a name list and selectors. `pubcast_animation_hardened.zip` has joint limits and sine-wave walks. `enhanced_animation_system.py.pdf` is an ethereal/neon avatar keyframe description. `animation_data_library_FIXED.rs` has real keyframes only for walks.
- Already in the repo, byte-identical (checked by git blob hash against tracked files; six distinct files, two of them uploaded twice): `animation_presets_complete.py` (`modules/wired/`), `animation_presets_complete.js` (`static/`), `animation_presets.js` (`static/js/`), `animation_data_library_FIXED.rs` (`run2_rust/`), `avatar_animation_system.rs` and `complete_animation_controller.rs` (`rust_crate/src/`). Not in the repo under those names: `animate.d.ts`, `Animation.js`, `test_animation_layer.py`, the `.pyc`, the chat dump and the PDF (the repo does have `modules/animation_authority.py` and `runtime/spine/performers/animation_authority.py`; I did not compare them with her `.pyc`).
- The two Quaternius libraries already in the repo (89 clips): the only real clip data found. I rendered the unused ones against their source mannequin and took four more.

Added (4): `React_Flinch` (Hit_Chest, 0.33 s) and `React_Flinch_Head` (Hit_Head, 0.43 s), standing in place on her relaxed legs like the other standing clips; `Crouch_Idle` (Crouch_Idle_Loop, 2.93 s) and `Crouch_Walk` (Crouch_Fwd_Loop, 2.00 s), with her feet planted (below). Credit and licence are the same as the other Quaternius clips.

Foot planting (`motion.plant_feet`, `MotionSource.plant_clips`): measured by forward kinematics on her skeleton, the retargeted crouches hovered about 6 cm (Crouch_Idle lowest foot 0.134 m against 0.076 m standing). The cause is not established: her legs are longer than the mannequin's (about 1.03 m hip to ankle against 0.83 m, from the two files' joint offsets), so it is not simply that hers are shorter. The fix does not depend on the cause. Each crouch clip now gets one vertical shift of the pelvis, the same for every frame, so the lowest foot of the clip is at her standing foot level; the motion is untouched. Measured after: Crouch_Idle lowest foot +0.0000 m, highest-of-lowest +0.003 m; Crouch_Walk +0.0000 and +0.030 m (a stride lifts a foot).

Looked at, rendered against the source, and left out (renders: `handoffs/walking_girl_animations_2026-12-01/second_pass_*.png`):
- `Hit_Knockback`: she ends lying on her back; it is a fall, not a stagger.
- `Push_Loop`: leans on a wall PubCast does not draw.
- `Chest_Open`: bends over a chest PubCast does not draw.
- `Fixing_Kneeling`: retargets with the knee joint on the floor (0.00 m) while the rear toe is 0.05 m below it and the front foot is 0.05 m above her standing level. One vertical shift cannot fix both; it would need leg IK. I did not ship it and did not write the IK.
- The remaining ~60 clips are combat, swimming, farming, driving, zombies, spells and weapon handling.

Not done, and why: the gesture catalog in her presets (shrug, hands on hips, hand to chin, pointing, head tilts, leaning, touching hair or face, finger tapping, glancing down, seated crosses and pivots, knocking) has no usable clip data. Making them would be new authored animation, and which of those she wants and how they should look is hers to say. Other free sources exist (Quaternius's paid Pro/Source tiers have more clips; CMU motion capture is free to use in products but may not be resold directly, and needs a BVH reader that does not exist here yet). Nothing was downloaded from them.

## What was read in her uploads, and what was not used

All seven were opened and read; none supplied a clip.
- `animate.d.ts`, `Animation.js`: Svelte compiler files, unrelated.
- `animation_authority.cpython-313.pyc` (from `...codex_construction_pubcast_20260614\runtime\spine\performers\animation_authority.py`): a layer arbiter. `AnimationCommand` has priority, layer, weight and a pose of bones; `submit` replaces a command in the same layer and sorts by priority; `resolve` takes, for each bone, the first transform by priority. It is the right idea for putting a gesture over an idle. It is not a clip source and I did not wire it in.
- `animation_data_library_FIXED.rs`: real keyframes only for the forward, backward, female, male and high-heel walks. Its idles and most other clips are placeholders.
- `animation_presets_complete.js`: a 35-preset gesture vocabulary (nods, head tilts, shrug, hands on hips, hand to chin, wave, fidgets, seated, emotional overlays). Its axis conventions are inconsistent and the numbers are tiny, so it is useful as names and intent, not as values.
- `animation_presets.js`: simple walk/sit/wave/type/idle; its idle is 0.03 radians of chest breathing.
- `pubcast_random_code_contst_animations_and_more_10-11-25.md` (498 KB): a chat dump of ideas (a living-world gesture catalog, neon-head avatar idle loops), not skeletal data.

## Tested (all run in this session, Linux, Python 3.13, Chromium with SwiftShader WebGL)

- `tests/test_walking_girl_animations.py`: 20 passed. Covers: clip list and order; the walker's and Studio's first-match picks; the ten old clips unchanged (within 2e-7); mesh, skeleton joints and 1024 x 1024 atlas identical to the previous file; idle posture thresholds taken from measurements; weight shift and breathing; feet flat and no hip translation; planted legs on every standing library clip; upper body of a stand-fixed clip equal to the recorded one; loop seams; sitting lowers the hips; the flinches are short one-shots and crouching lowers the hips; the crouch clips' lowest foot sits on her standing foot level (within 0.1 mm) and a lifted foot lifts at most 3 cm; credits in the file; naming detection and limb offsets of both libraries; refusal of a missing library clip; Face Study keeps its face and has the same clips; the graft changes only the two vertex buffers and refuses a different mesh.
- `tests/test_world_walk_glb_browser.py`: 9 passed, including a new real-browser test: she loads, has all 36 clips, `Dance` changes the drawn picture frame to frame with her feet on the same row, `Sit_Idle` makes her shorter in the picture, a clip she does not have is refused.
- Regression, all passing: `test_avatar_rerig` (8), `test_glb_motion_retargeter`, `test_avatar_likeness`, `_analysis`, `_routes`, `test_avatar_imports` (incl. the Face Study test), `test_avatar_manifest_contract`, `test_world_walk_host_integration`, `test_avatar_import_browser`, `test_studio_actor_frame_reuse_browser`, `test_camera_pool_review_browser`, `test_production25d_browser`, `test_pubworld_doors`, `test_two_player_world`; node: `test_production25d_wiring.cjs` (5 of 5), `test_avatar_glb_motion_consumer_node.js`, `test_glb_buffer_repair_node.js`. Two skips are pre-existing (cut-out network and pose detector not installed).
- By eye (renders in `handoffs/walking_girl_animations_2026-12-01/`): every one of the 22 library clips against its source mannequin at the same moments, and the new Idle against the old one, front and side.

Existing test changed: `tests/test_avatar_rerig.py::test_the_shipped_file_is_what_the_tool_builds_today` compared the shipped file with a build that had only the Xbot and MakeHuman clips. The shipped file now has more, so it builds the way the tool does now (`--quaternius --relaxed-idle`) and compares against that. It still compares skeleton, clip durations and mesh.

## Numbers worth knowing (measured, not estimated)

- Old procedural Idle: legs 0.0 degrees apart, arms 12 degrees out. `Mocap_idle`: legs 17.2 apart, knee bend 12.2. Quaternius Idle (not used): about 38 apart, knees about 27. New Idle: 6.3 apart, knee 9.0, arms 17.4, feet 0.0 from level, loop seam 0.04 degrees (float rounding).
- Loop seams of the library's own loops: worst is Walk_Formal at 1.2 degrees, then Jog and Sprint 0.65, Arms_Folded 0.53; the rest are float rounding. These are the packs' own end-to-start mismatches; I did not alter them.
- Hips: standing clips sit at the avatar's standing height; sitting clips are lower (Sit_Idle 0.655 against 1.109).

## Deviations and costs, stated plainly

- The eight Mocap clips are not byte-identical to before: their values differ by at most 6e-8 (float rounding) because `source_rest_offsets` now accumulates rest transforms more cleanly. `Walk` is identical, and so are the mesh, the skeleton's joints and the atlas. The previous code rebuilt the previously shipped file byte for byte; the new code, given the same inputs, differs in 2,107 of 901,652 binary bytes. Visually and numerically the same.
- The repository grows by about 15 MB of source GLBs, plus 0.5 MB in each of the two avatar files.
- `Walk_Carry` holds her hands at her waist, as the recording does; it was recorded carrying something that PubCast does not draw. `Consume` and `Interact` are likewise recorded against a prop.
- Her shoes are high-heeled boots on the model; the feet are kept flat in the idle (no ankle roll), which looks right in the renders but was only checked from front and side.
- The Face Study variant is a protected bundled avatar. It had to be updated for its test (which requires its animations to equal the original's) and so that her preferred face does not keep the old stiff stance. Its face was not rebuilt: the previous file is kept in `recovery/`, and its 2,418 positions and normals (226 of them different from the original's) are laid over the rebuilt original byte for byte; the test compares them with the saved previous file. I did not render the face close-up again; the check is by bytes and by the existing test, not by a new face render.

## Not tested, not done

- Windows and PowerShell 5: nothing here was run on Windows. The commands below are written to work in PowerShell 5 but are untested there.
- A real GPU. All rendering was SwiftShader in headless Chromium.
- Any user-facing way to choose an animation. None exists: the walker plays "Walk" and "Idle" by name, the Studio plays its Gesture pattern (still `Mocap_Wave`). The new clips are in the file and playable through `PubCastGLB.playClip`, but nothing in the app calls them yet. Adding a picker would touch `static/world_walk_glb.js`, which the unmerged dog branch (`claude/dog-program-2026-12-01`, 8c11bed) also changes.
- Layering a gesture over the idle (the idea in her `animation_authority`), gesture clips from her preset vocabulary (nod, shrug, hands on hips, hand to chin, point, a better wave), and switching her default walk to `Walk_Formal`: not started; her call.
- Rebuilt for the Walking girl only. Other avatars (Xbot, MakeHuman, the picture avatars) still have the old stiff `Idle`, because `make_relaxed_idle` is only used when `--relaxed-idle` is asked for.

## To rebuild (PowerShell 5, from the repository folder; untested on Windows)

python tools\avatars\rerig_model.py recovery\2026-10-21\avatars\retrieved\avatar_catalog\walking-girl.glb static\world\test_avatars\WalkingGirl.glb --height-in 68 --name walking_girl --title "Walking-girl" --author "7minutes" --url "https://sketchfab.com/3d-models/walking-girl-2f9e0425e4c24166a15bf8c5f7326d6c" --license "CC-BY-4.0" --quaternius --relaxed-idle

python tools\avatars\regraft_vertices.py static\world\test_avatars\WalkingGirl.glb recovery\2026-12-01\avatars\previous\WalkingGirl_FaceStudy_before_animations_2026-11-30.glb static\world\test_avatars\WalkingGirl_FaceStudy.glb

Run both, in that order, any time the Walking girl is rebuilt, or the Face Study will fall behind and `test_face_study_is_a_separate_protected_bundled_avatar` will say so.
