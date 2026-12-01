# The dog program (Pub World)

Branch `claude/dog-program-2026-12-01`, cut from main-assembly `43d1fef`. Written for a cold reader.

## What Josie asked for (her words)

2026-11-30: "it'll follow you around and program in some simple commands. Here, fetch, sit, stay, play dead with like
little animation or something. But, you know, just like sit, stay, speak, fetch, you know, and we just do a little
animation of the human throwing something. You know, a ball just appears out of nowhere. Who cares where it comes
from? Treat. Give it a treat. Or just the person just pulls a treat out of their pocket. Dog comes up, nom nom nom nom
nom nom nom ... and it barks with a happy face, or barks with a sad face, or barks with a confused face. You know,
emojis." 2026-12-01: "Nope, silly dog program. That's what I want."

The six extra ideas I offered (a name it answers to, a mood meter with zoomies, following between rooms and greeting
the other player, napping, "find it", liking whoever gave the last treat) were NOT picked and are NOT built. Following
you into the next picture is built only as far as "Here/follow" needs it (a following dog arrives beside you).

## What was built (exact paths)

| Path | What |
|---|---|
| `static/world_pet.js` (new) | The dog. "Bring your dog" loads the library's Husky (36 in). Commands: Here (follows, gallops when far), Sit, Stay (stands where it is; if you walk more than ~200 in away for 7 s it gives a sad bark now and then), Speak (happy bark and a hop), Fetch (your avatar's own arm clip, a tennis ball appears in your hand, arcs out 8 to 14 ft into the open floor, the dog gallops after it, picks it up, brings it back, drops it at your feet, happy bark), Treat (a bone appears in your hand, the dog comes up, eats with "nom nom nom", happy bark), Play dead (its Death clip, held; any next command first plays it backwards to get up). Confused bark ("Woof?") when a command cannot be done (fetch with no floor, a second fetch mid-fetch, speak while playing dead). Barks are speech bubbles with the face: happy, sad, confused. There is no bark recording in the file, so there is no sound. |
| `static/world_walk_glb.js` | `act(character, spec)`: hold a clip (once and keep the last frame, loop, or backwards) or a pose, fading in and out; a replaced clip fades out by itself. `hasPose()`. Galloping (`motion.run` uses a Gallop/run clip). `motion.face`: which way to look while standing. `POSES.sit`: a sit built from the Husky's own bones (body pitched back about the planted front paws, back legs folded, head up, tail down); only rigs with every named bone get it, others are refused. Each avatar now gets a frame wide enough for its own body: before this the Husky was cut off when seen side-on (see `0_husky_frame_fixed_five_directions.png`); people are unchanged (never narrower than before). |
| `static/world_walk.html` | "Your dog" panel; the dog is drawn and occluded like any avatar; ball, treat and bark bubbles over the picture; other players' dogs shown with the same body moves; the dog travels in presence. |
| `modules/pubworld_private.py` | The dog's fields other players receive: act, mood, run, ball and its height, the person's throw/treat cue, and the bubble's words, which must be one of the dog's own barks (`PET_WORDS`), so a pet can never carry a message around the chat and its moderation. |

## Verified

- `tests/test_world_pet_browser.py`: two real browsers on the real host. Josie (Walking girl) brings the dog; Vee sees
  it in its own body; it follows Josie across the bar; Sit (Vee sees it sit); Speak (Vee sees "Woof! Woof!" with the
  happy face); Stay (stays put while Josie walks off); Fetch (the ball in the air on Vee's page with Josie's throw cue;
  the ball reaches the dog's mouth and is dropped at Josie's feet, happy bark); Treat (Vee sees "nom nom nom"); Play
  dead (Vee sees it); Speak while dead is confused; Here gets it up and following; sending it home removes it from both
  pages. Screenshots: `handoffs/dog_2026-12-01/`.
- `tests/test_pubworld_doors.py`: the bark whitelist and cleaned fields.
- Regression: walker, two-player, host control, Studio (production 2.5D), camera pool, Studio actor frame reuse,
  avatar likeness, Bella Faux Pas, integrity, reconstruction: all passed.

## Not done / not verified

- The sit is a pose I built (no sit clip exists in the file). Josie asked to see it before keeping it:
  `0_sit_pose_four_sides.png` and `1_vee_sees_the_dog_sit.png`.
- The sad bark when left staying was not exercised by the test (the Vortex Bar is too small to walk 200 in away);
  only the code path's conditions are written, not watched.
- No woof sound (no recording; a synthesized one was offered and not answered).
- The throw uses the arm clip the avatar has (Walking girl: Mocap_Wave). There is no real throw or pocket clip.
- Not run: Windows, PowerShell 5, phones.
