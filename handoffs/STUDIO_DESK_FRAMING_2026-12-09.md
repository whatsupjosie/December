# Studio webcam: desk framing fix and sideways test (December 9, 2026)

Written by Claude (Anthropic) for whoever picks this up next.

## Branch and base

- Branch: `claude/studio-desk-framing-2026-12-09`, built on Codex's `chatgpt/studio-live-performer-2026-12-08` at `fdbe6d19`. That branch is built on December `main-assembly` at `bbaa03cd`.
- Commit 1, `cd8bdd15`: the desk-framing fix only.
- Commit 2: the real-Studio browser test, its pictures, the manual entry, this handoff and the conversation record.

## Josie's instruction, as relayed (quoted exactly)

"Fix desk framing on a branch based on Codex's fdbe6d1. Only drive a limb when both of its endpoints are inside the webcam image and meet the existing confidence threshold. Use the tracker's 2D image landmarks for that check. When an endpoint leaves the frame, stop applying that limb's tracked pose so the avatar's normal animation takes over. Keep tracking the face and any limbs still in view.

"Test it in the real Studio by going from full body to desk framing and back during one take. The legs should stop following the tracker when cropped and resume when visible again. Then turn sideways and raise one arm at a time. If the wrong arm moves or twists, report that separately. Keep the desk-framing fix in its own commit."

## What changed (commit 1)

- `modules/mocap_precision.py`:
  - `JOINT_IMAGE_LANDMARKS` lists the pose landmarks each body joint is built from. The clavicles count both shoulders.
  - `PoseProcessor.joints_in_image()` marks a joint inside the picture when every one of those 2D image landmarks lies in 0..1 on both axes.
  - The capture loop puts that map on each frame as `joints_in_image`.
- `modules/avatar_performer.py`: `PrecisionMocapFrame` gains `joints_in_image`, empty by default, so other producers are unaffected.
- `modules/performance/studio_webcam.py`: each joint is now sent as `[x, y, z, confidence, in_image]`, where in_image is 1 or 0.
- `static/studio_live_pose.js`:
  - A limb is applied only when both ends have in_image 1 and confidence of at least 0.35. That is the same floor as before.
  - Any other limb is left alone for that frame. Because every applied pose is undone after each render, a skipped limb shows the avatar's own animation.
- Tests:
  - `tests/test_studio_webcam.py` is updated for the fifth value.
  - `tests/test_studio_webcam_framing.py` is new. It runs the real MediaPipe tracker on a full-length picture and a desk-cropped picture, through the same capture loop, and checks every frame.

## Evidence

Measured before the fix on the desk-cropped picture: the old confidence-only check would have moved a hidden leg in 171 of 309 frames (15 seconds). With the fix it moved one in 0 frames.

### Real Studio, one take

Run by `tests/test_studio_webcam_browser.py`. It passed.

- **Setup:**
  - PubCast ran on Linux with Chromium, software WebGL and real MediaPipe on CPU.
  - The webcam was a stand-in, `tests/studio_webcam_fake_camera.py`. It serves whichever picture the test writes. No physical webcam was used.
  - The pictures, in `tests/fixtures/studio_webcam`, are the Studio's own Walking Girl posed and rendered by `render_performer.html`.
- **Take:**
  - The take ran about 150 seconds.
  - It included a real Program cut to the anchor close-up.
  - It was saved locally as complete and decoded with ffprobe and ffmpeg.
- **Framing results:**

  | Framing | Limbs driven | Legs |
  | --- | --- | --- |
  | Full | 12 of 12 | follow the tracker |
  | Desk | 6 of 12 (torso and arms) | keep the animation |
  | Full again | 12 of 12 | follow again |

- **Files:**
  - Per-phase data: `handoffs/studio_desk_framing_2026-12-09/phases.json`.
  - Frames pulled from the recorded take: `take_frames.png`.
  - The webcam pictures used: `webcam_pictures.png`.
- **Test-only change to be aware of:**
  - On this two-core test machine, the Studio's recorder stopped every take after about 10 seconds with "Local saving cannot keep up". This happened even with the webcam off.
  - The test raises the recorder's backlog limit (8 unsaved chunks becomes 240) for its own take only. Nothing in the Studio itself was changed.
  - This is a property of the slow test machine, not of the webcam feature.

## Sideways results, reported separately (not fixed)

The performer turns 90 degrees, right side toward the camera. The avatar faces the audience. Directions are in the avatar's own frame: +x her left, +y up, +z toward the audience.

| Pose | Avatar result | Verdict |
| --- | --- | --- |
| Facing camera, either arm up or forward (control, offline) | Right arm, right direction | Correct |
| Sideways, left arm overhead | Left arm up (0.95 up) | Correct |
| Sideways, right arm overhead | Right arm up but leaning about 49 degrees forward | Right arm, tilted |
| Sideways, left arm forward | Left arm goes out to her left side instead of forward | Twist |
| Sideways, right arm forward | Right arm crosses her body to her left. The left arm, which is down, also lifts straight out to her left side. | Twist and wrong arm moves, in the Studio and offline |
| Sideways, arms down | The far arm (left) is usually not driven, because its confidence is low. It keeps the animation. | Reasonable |

Cause:

- `studio_live_pose.js` sets each bone to the limb direction as the camera sees it.
- `PoseProcessor` builds the arms from MediaPipe's world landmarks, which are camera-oriented.
- Nothing turns those directions into the performer's own body frame. A forward reach while sideways therefore becomes a sideways reach on the avatar.
- The wrong-arm case is MediaPipe placing the hidden far arm along the visible near arm.

Possible fix, which needs Josie's go-ahead:

- Measure the performer's facing from the hips and shoulders.
- Rotate limb directions into that body frame before applying them.
- Then drive the far arm only when its own picture evidence is good.

## Also seen in the take, unrelated to framing (not fixed)

The avatar's head bows sharply forward even when the performer faces the camera, and tilts sideways when the performer turns.

- The neck limb is aimed from the shoulder midpoint at the `Head` joint, which is landmark 0, the nose.
- The nose sits in front of the neck, so the neck bone pitches forward.
- A fix would aim the neck at the ear midpoint, landmarks 7 and 8, or use the ears for head tilt and the nose only for head turn.

## Not verified

- A physical webcam or a human performer.
- Windows.
- A body part sitting right at the edge of the picture. The rule there switches the limb between tracker and animation with no blending, so it may visibly snap.
- Pete, with a face. Walking Girl has no facial rig, so face values were sent but not shown.

## Next step

Ask Josie whether to fix the sideways arm direction and the head bow, each in its own commit on this branch.
