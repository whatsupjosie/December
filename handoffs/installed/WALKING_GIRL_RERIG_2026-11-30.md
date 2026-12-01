# Installed: re-rigging finished models onto the PubCast skeleton, and Walking girl as the Studio's woman (2026-11-30)

**Status (merged 2026-11-30 evening):** main-assembly already had her as a selectable library avatar from 9dff254, which
another session ported from Claude's `claude/walking-girl-selectable-2026-11-30` with Josie's authorization, together with a
face-study variant (`handoffs/installed/WALKING_GIRL_FACE_STUDY_2026-11-30.md`). Merged now on Josie's "Merge now": the
general re-rig tool (`modules/avatar_likeness/rerig.py`, `tools/avatars/rerig_model.py`), the A-pose retarget fix and its
tests. **Not merged, waiting on her decision:** the Studio female-performer swap described below. 9dff254 deliberately left
it out ("Do not adopt unrelated Studio default-performer replacement"), and that disagrees with the earlier swap, so it
stays on `claude/walking-girl-selectable-2026-11-30` until she says which she wants. The face-study handoff's "WROTE, NOT
RUN" tests were run here on 9dff254: avatar imports, avatar from a picture, the GLB walker, Pub World host integration
and the character-art lesson, 65 passed.

## Why, in her words

She asked for a woman for the Studio who "actually work[s]" and doesn't "look like monsters". She picked Walking girl
from the renders of every woman model we have ("I like walking girl 34"), then said: "the entire point is I want to rig
her with one of our skeletons and use our animations in our world and our system. That's the whole point. I just
wanted one that looked not ugly."

## What went in

- `modules/avatar_likeness/rerig.py`: a general converter, not a one-off. It takes any Mixamo-rigged GLB, including
  Sketchfab exports with numbered names like `mixamorig:Spine1_03`, an A-pose, Z-up axes or centimetre units. It reads
  the skin in its bind space, finds the axes from the skeleton itself, and keeps the artist's weights. Fingers, toe ends
  and the exporter's root are folded into the nearest canonical bone. Each bone is turned into the canonical T-pose with
  linear blend skinning; the feet are moved but not turned, and the neck and head turn with the chest so the face keeps
  its angle. It then scales to the exact height asked for and writes the PubCast skeleton (`skeleton.BONES`). The output
  carries our Idle and Walk (`motion.default_clips`), plus every clip of the given motion sources retargeted as
  `Mocap_<name>`. The credit travels in `asset.extras.pubcast_rerig`. Models it can't handle are refused with the plain
  reason: no skin, not a Mixamo-style humanoid, more than one material, a separate texture file, or an impossible height.
- `modules/avatar_likeness/retarget.py`: `source_rest_offsets` plus an optional `rest_offsets` argument to
  `retarget_clip`. A source resting in an A-pose (the bundled MakeHuman bodies hold the upper arm 48 degrees below level)
  used to come out with every arm 48 degrees too high. A T-pose source gives offsets under 1 degree on the limbs, so
  existing callers that leave the argument out are unchanged.
- `modules/avatar_likeness/gltf_io.py`: `write_glb` takes `extras_key` (so a re-rigged model is never mistaken for a
  rebuildable picture avatar) and `wrap_repeat` (keeps a model's tiling texture coordinates). Defaults are unchanged.
- `tools/avatars/rerig_model.py`: the command, PowerShell 5 usage in its docstring.
- `static/world/test_avatars/WalkingGirl.glb`: built by that command from
  `recovery/2026-10-21/avatars/retrieved/avatar_catalog/walking-girl.glb`. She is 68 inches tall with the 25 canonical
  joints and has these clips: Idle, Walk, Mocap_agree, Mocap_headShake, Mocap_idle, Mocap_run, Mocap_sad_pose,
  Mocap_sneak_pose, Mocap_walk and Mocap_Wave. Credit is in `static/world/test_avatars/CREDITS.md` and inside the file.
- **World walker:** a "Walking girl" demo button (`static/world_walk.html`).
- **Studio:** the female performer of every show package is now WalkingGirl.glb instead of MakeHuman_Female.glb. This is
  changed in all four places that name her: `static/production25d_app.js` (the load and the shared-camera check),
  `static/camera_pool_worker.js`, and `modules/render_host/reconstruct.js`. MakeHuman_Female.glb stays in the repository.
  The male performers are still MakeHuman_Male.

## How it was proven (Linux, real Chromium)

- `tests/test_avatar_rerig.py` (8 tests) checks that:
  - the Sketchfab names are read;
  - the result is the canonical skeleton at 68 inches as `avatar_imports.measure_glb` measures it, with our clips and the
    credit;
  - all 2,418 vertices and 3,776 triangles survive, with weights summing to 1;
  - the rest pose is the canonical T-pose, facing +Z, left on +X;
  - the A-pose Wave from MakeHuman lands the upper arm within 8 degrees of the source's direction in every frame (and
    more than 30 degrees off without the offsets);
  - Xbot's offsets are under 1 degree;
  - the refusals give the right reasons;
  - the shipped file matches what the tool builds today.
- `tests/test_production25d_browser.py`, new test: the Studio's first performer loads from WalkingGirl.glb with 25 bones
  and Idle, Walk and Mocap_Wave. The real Gesture button logs the cue with no "No matching real gesture animation" error.
  Two copies of her drawn through the same time steps, one gesturing and one idling, end on different pixels.
- `tests/test_world_walk_glb_browser.py`: the new button loads her in the real walker with her own Walk (no procedural
  gait needed).
- These all ran together with the change: test_avatar_likeness, its analysis and routes tests, the GLB motion
  retargeter, the avatar-from-picture browser test, both world-walk files, the Studio browser test, the camera-pool review
  browser test, reconstruction end to end, performance capture, Studio frame reuse, the avatar import tests, the Node
  Studio and camera-pool tests, and the new rerig tests. Result: 197 passed, 2 skipped. Node: 0 failures.
- Renders: `handoffs/walking_girl_2026-11-30/` shows the candidates, her T-pose, Idle, Walk and mocap clips, and the
  Studio Program pictures for four show types. The walker draws her at the same pixel height as the MakeHuman bodies
  (301 px each in a probe), so she is not shrunk.

## Not done, and limits

- **No talking mouth.** She has no face shapes; the Studio's speech mouth needs a `vis_open_ah` shape. That is separate
  work.
- **Fingers:** folded into the hands, so they don't move on their own.
- **Wave is weak.** It is MakeHuman's own bundled Wave, a small two-key arm swing, carried over faithfully.
- **Style mismatch:** she is textured and realistic; the Studio's men are still the grey MakeHuman bodies.
- **Not run:** Windows, a phone, a real show.
- **Look:** her outfit (blonde ponytail, bra top, shorts, thigh holsters, fingerless gloves) is close to Lara Croft's
  classic look. Fine for in-house use. For public work, a change of hair colour or outfit would keep her clear of it.

## Update, same evening: she is selectable inside PubCast

Her words: "from inside Pubcast or inside the Avatar Foundry, somewhere inside Pubcast, under Avatar or whatever, we need
to make her selectable."

- **The avatar library now holds the avatars that ship with PubCast** (`modules/avatar_imports.py`, `BUNDLED_AVATARS`).
  Walking girl is listed first for everyone. Every picker that reads the library therefore offers her: Pub World's
  "Your saved avatars", a PubPartner cartridge friend's avatar, the Bella Faux Pas Studio, the asset manifest, and the
  Foundry card below.
  - She is served from `static/world/test_avatars/WalkingGirl.glb` through the library's own URL
    (`/api/avatars/imports/walking-girl/model.glb`).
  - She is measured and height-checked like any import. A shipped file that is missing or fails its check is left out
    and logged, never shown broken.
  - She is read-only: deleting her answers 403, even for a moderator.
- **Avatar Foundry** (`static/avatar_foundry.html`): a new "3D Avatars" card lists the library. Each entry shows name,
  height, animation count, a "built in" badge and the credit. Its "Wear in Pub World" button opens
  `/world-walk?avatar=<id>`.
- **Pub World** (`static/world_walk.html`): `?avatar=<library id>` puts that avatar on the character you walk as. It is
  saved exactly like a choice from the library list. An id that isn't in the library changes nothing.
- **Tests:** `tests/test_avatar_imports.py` covers that she is listed, served byte-for-byte and can't be deleted, and
  that a bad shipped file is left out. `tests/test_world_walk_host_integration.py` (real PubCast host, real Chromium)
  goes from the Foundry card through "Wear in Pub World" into the walker: she's loaded on the character, the library
  select shows her, and the choice is in the saved progress. Three existing library tests now look past the built-in
  entry. The avatar library, cartridge, Bella Faux Pas, saves, picture-avatar and world-walk tests ran together:
  112 passed.
- **Screenshots:** `handoffs/walking_girl_2026-11-30/foundry_3d_avatars.png` and `pub_world_wearing_walking_girl.png`.
- **How Pub World works today:** an avatar is worn by a character (you walk as Pete, RePete or Purfluous), at that
  character's height. Wearing her as Pete draws her at Pete's 5'8".
