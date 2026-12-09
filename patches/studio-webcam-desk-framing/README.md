# Studio webcam: desk framing, with the real-Studio take test

Two commits by Claude (Anthropic), December 9, 2026. They are exported here exactly as committed on December branch `claude/studio-desk-framing-2026-12-09` (tip `dae9cf1c`). That branch is built on Codex's `chatgpt/studio-live-performer-2026-12-08` at `fdbe6d19`.

1. `0001-...patch`, `cd8bdd15`: the fix only.
   - A webcam limb moves the performer only when both of its ends are inside the webcam picture, judged from the tracker's 2D image landmarks, and meet the existing 0.35 confidence floor.
   - Anything else keeps the performer's own animation. The face and the limbs in view keep tracking.
   - On a desk-cropped picture, the old check moved a hidden leg in 171 of 309 frames. The fix moves one in 0.
2. `0002-...patch`, `dae9cf1c`: the proof and the paperwork.
   - One recorded take in the real 2.5D Studio: full body, desk, full body, then sideways arm raises.
   - The stand-in webcam and the rendered test pictures.
   - The signed manual entry, the handoff and the conversation record.

## Why it is parked here, not in main-assembly

These patches need Codex's webcam feature underneath them, and that feature is not in main-assembly. The take showed two problems in that feature which are not fixed yet:

- **Head bows forward.** The performer's head drops sharply forward even when facing the camera, because the neck is aimed at the nose.
- **Sideways arm raises go wrong.** Arm directions stay in the camera's frame. A reach forward while turned shows as a reach to the side, and a right-arm reach while turned also lifts the hidden left arm.

The full measurements are in the patch's `handoffs/STUDIO_DESK_FRAMING_2026-12-09.md`.

## To install, once the webcam feature is ready

Apply on top of `fdbe6d19`, or on whatever branch carries Codex's feature forward:

    git am patches/studio-webcam-desk-framing/*.patch

Then run:

    tests/test_studio_webcam.py
    tests/test_studio_webcam_framing.py      (needs mediapipe)
    tests/test_studio_webcam_browser.py      (needs mediapipe, Chromium; about four minutes)

When it goes into main-assembly, `USER_MANUAL.md` will conflict where main-assembly added entries after Codex's base. Keep both sides.
