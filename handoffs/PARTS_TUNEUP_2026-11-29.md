# Parts tune-up, Nov 29 (evening)

Branch `claude/parts-tuneup-2026-11-29`, from main-assembly 8d52fed. Written by Claude.

Her words (Nov 29, 19:55): "Please fix everything and use your best judgment and integrate whatever is left after. You give everything a little bit of attention, a tune-up, and a fix. So long as they're not broken, dangerous, stubborn, and unusual."

## Installed (each has its own handoff in handoffs/installed/)

| Part | Commits | Handoff |
| --- | --- | --- |
| Avatar from a picture | 7581733 | AVATAR_FROM_PICTURE_INSTALLED_2026-11-29.md |
| On-set mini console, and in Pub World | c241792, 956666f | MINI_CONSOLE_INSTALLED_2026-11-29.md |
| EQ half of item 24 | 5bce15a | EQ_INSTALLED_2026-11-29.md |
| Sir Purfluous | baaf8e7 | SIR_PURFLUOUS_INSTALLED_2026-11-29.md |

Two of these (7581733 and c241792) were made earlier the same evening by a Claude pass whose notes did not survive into this one. Their commit messages were read and their tests were run again here; the Pub World half of the mini console was left in a stash and finished here (956666f).

## Fixed

- **Calibration lost what was typed (a4d64fe).** In `static/pubpartner_calibration_ui.js` the first question was drawn only after the archived moments had loaded. Drawing it clears the answer box, so anything typed while that request was in flight was lost. A failure message from loading the moments was also overwritten at once. A new test holds the request back two seconds and types straight away: it fails without the change and passes with it.
- **14 Primp errors in every whole-suite run (334576d).** `tests/primp_chromium` is built on pytest-playwright, which the main test environment does not install. They now skip with the install line as the reason, only when the plugin is missing. In an environment built from that folder's requirements.txt, with axe-core 4.14.1 for the accessibility check, all 14 pass, so Primp's mirror itself works.
- **Tests leaving files in the repo folder (d1f5690).**
  - `tests/test_liars_dice_browser.py` wrote six screenshots into the working folder on every run, because `Path("")` is ".".
  - `tests/test_control_page_end_to_end.py` left uploaded clips in the real `assets/vod`. It now removes only the clips it added.
- **The EQ acute-moment gate (in 5bce15a)** now follows her rule as written, "unless the person asks, no referring to services". It had blocked a service even when the person asked for one. Safety-check questions stay blocked.

## Found, not fixed

- **Pete's 3D model renders broken.** `assets/pete_avatar_pubcast_v56.glb`, made by `modules/pete_avatar.py`, has two faults read from the file and one seen in renders:
  - every inverse bind matrix is the identity, so each part bound to a joint other than the root is pushed out of place by that joint's position (his legs and hands sit too high);
  - three meshes (jacket body, torso underlayer, neck) have every triangle wound inside out, so from the front they do not draw;
  - his face, hair and jacket do not show in a front render at all. The face's own triangles are wound the right way, so why the face is missing was not found.

  So his mouth movement, which works in the numbers (the jaw goes to 1, the speech is audible), changes no pixel, and `tests/test_studio_pete_speech.py` fails on untouched main-assembly too. A plain three.js render of the file with no studio code shows the same thing, so it is the file, not the studio. Not fixed because it means rebuilding her character's model in the generator, and the file's SHA-256 is pinned in several manifests (FORESIGHT_FILE_MANIFEST_SHA256.json and others). Hers to decide; the generator is the place to fix it.
- **Stopping a recording is slow on this machine.** In `tests/test_participant_audio_browser.py` (two peers) and `tests/test_clacker_recording_browser.py`, Stop takes about 30 seconds and the tests allow 15 to 20. While it waits, the local capture journal holds 8 or 9 unwritten chunks, over its limit of 8, and an error is recorded. That is the backpressure that stops a take "to preserve available media". This machine has 2 CPUs and software graphics, so it is most likely the machine. Not confirmed on a real one; the tests were not loosened.
- **Two tests that fail only under load:** `tests/test_capture_engine_safety.py::test_a_paused_stretch_is_not_in_a_live_cameras_file` (a duration check) and `tests/test_2i_format_matrix.py::test_images_display_rotate_and_keep_the_original[gif]`. Both pass on their own. Not looked into further.
- **The older EQ wired cards** still hold "Are you safe right now?" and 988 lines (see EQ_INSTALLED_2026-11-29.md).
- **Correction to an earlier note:** what was called a sign-in "bounce" earlier on Nov 29 is a single, intended redirect. With auth not enforced, `/login` forwards to `/foresight` and stays there. That was checked in a real browser: 2 navigations and no 401 in 10 seconds.

## Left in parts-assembly, and why (also in its PARTS.md)

- October Airlock: switching it on beside the waiting room that is already live is the dangerous kind.
- Camera Engine v2 and the VDI engine: both run in a smoke test, but each would replace a running system (`modules/cameras.py` and `modules/director_engine.py`; EVO's VDI). Which one runs is her call. The VDI's report said 0 active users while 5 were chatting, which looks like a bug.
- Camera pause rebuild: the stubborn kind, a hand rebase inside the recording engine.
- Collections and references (Purfluous material, Pete and RePete, the story bible, avatars and mocap, the studio line, the two studios, the 3D character, ws_renderer, saved plans): not installable parts.

## Whole test suite

Machine: Linux, Python 3.13, 2 CPUs, Playwright 1.56.0 with real Chromium. Command: `python -m pytest -q --timeout=240` over the whole `tests/` folder, nothing else running.

| Run | Passed | Failed | Errors | Skipped |
| --- | --- | --- | --- | --- |
| Untouched main-assembly c961398 (morning) | 3553 | 5 | 14 | 11 |
| main-assembly 8d52fed (after the morning's three installs) | 3570 | 6 | 14 | 11 |
| This branch at d1f5690 | 3844 | 6 | 0 | 27 |

Compared by test name (junit files), this branch against 8d52fed:

- **New:** 282 tests. All pass except the 2 avatar tests that need model files placed by hand (skipped).
- **Fixed:** the 14 Primp errors are now skips with their reason (all 14 pass in their own environment, above). The 2i GIF test failed in the 8d52fed run and passed in this one.
- **New failure:** `tests/test_frontend_contract_compat.py::test_no_broken_static_api_refs_after_startup` failed on one reference, the Avatar-from-a-picture page's router base `/api/avatars/likeness`. Fixed after the run (c7fc872); that file now gives 4 passed. The whole suite was not run again after that one-line test change.
- **Failing before and after, not from this branch:**
  - `tests/test_studio_pete_speech.py` (Pete's model, above);
  - `tests/test_participant_audio_browser.py`, `tests/test_admitted_guest_recording_browser.py` and `tests/test_clacker_recording_browser.py` (slow Stop, above);
  - `tests/test_capture_engine_safety.py::test_a_paused_stretch_is_not_in_a_live_cameras_file` (fails under load only).
- **Skipped (27):** 14 Primp, 2 avatar model files, and 11 that were skipped before (speech models, `ALEX_ENGINE_DIR`, the optional OpenAI tunnel client and similar).
