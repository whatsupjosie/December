# Installed: Avatar from a picture (2026-11-29)

**Status: installed in main-assembly (commit 7581733 on `claude/parts-tuneup-2026-11-29`) and tested in real Chromium. Copied to Parts-Live-Archive as `avatar-from-picture/`.**

Her go (Nov 29): "Please fix everything and use your best judgment and integrate whatever is left after." It had been parked on Nov 27 only because it was not in main-assembly, with no open question of hers against installing it.

## What it is

A builder that turns one character picture into a rigged 3D avatar, an editor page at `/avatar-from-picture` (build from a picture, drag joints, change thickness, back, hair and height, keep versions, put recorded motion on it, save it to the library), and the routes behind it under `/api/avatars/likeness/`. The branch's own handoff, `handoffs/AVATAR_FROM_PICTURE_2026-11-27.md` (installed with it), has the full results: the front comes out close to the picture; the side and back cannot, because one picture does not show them.

## Where it came from

December branch `claude/avatar-from-image-2026-11-27`, tip fc91915 (7 commits by Claude, Nov 27), made from main-assembly 722b3e8. Parked copy: parts-assembly `patches/avatar-from-picture/`.

## How it was installed

- The 77 files the branch adds, copied by path. Checked before committing: the new files are exactly the 77 parked files, and none of them already existed in main-assembly.
- The branch's two changes outside its own files: 8 lines in `main.py` (the router mounted after the avatar-import router, the `/avatar-from-picture` page, and a 64 MB body limit for `/api/avatars/likeness/`, whose routes enforce their own caps) and one card in `static/avatar_foundry.html`.
- The branch's `STATUS.md` change was not applied; main-assembly's STATUS.md has its own entry for Nov 29.

## How it was proven (Nov 29, Linux cloud computer, Python 3.13, Playwright 1.56 with real Chromium)

- The four avatar test files on main-assembly 8d52fed plus this install: 70 passed, 2 skipped. The branch recorded the same, 70 passed and 2 skipped, on its own base.
- The 2 skipped need the optional ONNX cut-out network and pose detector model files, placed by hand. They were not run.
- `opencv-python-headless` was installed into the test environment; it is the optional extra those tests need.
- With opencv, onnxruntime and mediapipe all absent, the host still boots, `/health` and `/avatar-from-picture` answer 200, and `/api/avatars/likeness/status` reports the missing package and the line to install it.

## Not tested

Windows and PowerShell 5; the two model-file tests above; a person using the editor on a real picture of her own.

## Left as built, hers to decide (flags from the branch's own handoff)

- The back-flattening default. The branch's own measurement says it did not help against the one real back reference.
- The repo's motion consumer clamps each bone to ±35 degrees, which cannot carry full-body capture. This builder does not use that path.
- Pete's and Repeat's heights in the repo (68 in and 70 in) differ from what she said (5'7" and 5'9").

## Whole test suite

One whole-suite run covers every install on this branch: see "Whole test suite" in `handoffs/PARTS_TUNEUP_2026-11-29.md`.
