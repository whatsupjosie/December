# Data-only take reconstruction at 1080p, 1440p and 2160p

In main-assembly from December 7, 2026, after the real browser test passed (see the third review at the end). The paragraph below is kept as it was written on December 6.

Not yet in main-assembly. Josie's workflow puts a part into main-assembly once it is proven to work, and the pictures at the new sizes have not been drawn in a real browser yet (see Tests). The 720p path is proven unchanged.

Written by Claude (AI, Anthropic), December 6, 2026 (UTC; December 5 in Los Angeles).
Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK
Branch: claude/reconstruction-resolution-2026-12-06, cut from main-assembly 92e44a6. Code commit e4cf6c9.

## What Josie asked for

Asked what picture quality a data-only take gives, she was told 720p. Her words: "We have to be able to do 1080p, and we should be able to do at least 2K. So, yes."

## What was wrong

Reconstruction (turning a stopped take's show data into video) drew every frame at 1280x720. The size was fixed in three places: `static/production25d_renderer.js` (W=1280, H=720, the picture's units), `modules/render_host/reconstruct.html` (the canvas) and the render host's canvases in `modules/render_host/reconstruct.js`. Making the canvas bigger alone would only have stretched a 720p picture.

## What changed (exact paths)

- `static/production25d_renderer.js`: optional `renderScale` in the scene state. `renderWorld` and `renderCamera` set that scale on the canvas, and the camera crop is taken from the bigger world canvas. All drawing stays in the 1280x720 units, so every shape, line and letter is drawn at the new size. Left out, it is 1. This is the live studio's renderer; the live studio does not pass `renderScale`.
- `modules/render_host/reconstruct.js`: `prepare()` takes `width` and `height`, resizes its three canvases, and passes `renderScale` and the actors' `pixelScale` at that size. Sizes allowed: 1280x720, 1920x1080, 2560x1440, 3840x2160 (scales 1, 1.5, 2, 3).
- `modules/render_host/reconstruct.html`: comment updated (it said the studio code is "unchanged"; it now names the one addition).
- `modules/reconstruction.py`: `SIZES`, `DEFAULT_SIZE = "720p"`; `Request.size`; the render host is prepared at that size; fewer frames go to the browser per trip at bigger sizes (12, 5, 3, 1) so each trip carries about the same amount; the finished file is refused if ffprobe shows another size; the manifest records size, width and height; file names carry the size when it is not 720p.
- `modules/reconstruction_routes.py`: the request accepts `size`; capabilities list the sizes.
- `tests/test_production25d_render_scale.cjs` (new), `tests/test_reconstruction_sizes.py` (new), `tests/test_reconstruction_e2e.py` (two more renders, 1080p and 1440p, and a new check).
- `USER_MANUAL.md`: new entry "Rendering a data-only take at a chosen size".

The previous version is main-assembly 92e44a6. Nothing was deleted.

## Choices made, to check with Josie

- 720p stays the default when no size is given, so anything that already asks for a reconstruction gets what it got before.
- "2K" is taken as 2560x1440, the common use of the word; it is also larger than the cinema 2K of 2048x1080, so either reading is met. 4K (3840x2160) was added because it is the same work.

## Provenance

New work in this session, on the existing reconstruction (modules/reconstruction.py and its render host) and the existing 2.5D renderer. The actors already took a pixel scale (`pxScale` in `static/world_walk_glb.js`); it is now passed at the picture's scale.

## Tests

- RAN: `node --test tests/test_production25d_render_scale.cjs`: 5 passed. Drawing calls recorded for all 42 camera shots of all 8 production packages: with renderScale left out or 1 they are identical; at 1.5, 2 and 3 the only changes are the two scale settings and the camera crop, and actors get the matching pixel scale.
- RAN, once, not kept in the repo: the same recording compared against the renderer as it was before this change (a saved copy): identical calls for all 42 shots.
- RAN: `node tests/production25d.test.cjs` (47 assertions) and `node --test` on the production25d core, wiring, capture, archive and switcher bridge tests and `test_studio25d_confidence.cjs`: 30 passed.
- RAN: `pytest tests/test_reconstruction_sizes.py`: 7 passed. The real reconstruct() and real FFmpeg made a file at each of the four sizes (sizes checked with ffprobe); a file of the wrong size was refused and nothing was added; the API took a size and refused an unknown one. The browser was replaced by a stand-in that returns plain frames, so these do not check the drawing.
- RAN: `pytest tests/test_performance_capture.py tests/test_module_router_parity_guards.py` with the above: 45 passed.
- NOT RUN: `tests/test_reconstruction_e2e.py`, the only test that draws real pictures. It needs Playwright and a browser; neither is in this sandbox, and installing a browser here was refused. Its new check (`test_a_bigger_size_is_the_same_picture_drawn_with_more_detail`) has two thresholds that have never been run: brought down to 720p the 1080p and 1440p pictures differ from the 720p one by less than 6 on average, and at full size they hold more than 1.15 times the fine detail of the 720p picture blown up. Adjust them on first run if the pictures are right and a number is not.
- NOT RUN: the real host. In this sandbox it would not start: `pubpartner/memory_store.py` needs scikit-learn, which is in requirements.txt but not installed here (and not okayed to install).
- NOT RUN: Windows. Render times at each size not measured.

## Still open

- A real render at each size, looked at, on a machine with a browser (on Windows the reconstruction uses Microsoft Edge).
- No screen asks for a reconstruction; it is reached through the server only. The manual entry says so.

## Second review (December 6, 2026, Claude)

Josie asked for the work to be gone over three times, looking especially for the mistakes commonly made in this kind of work, before it goes into main-assembly. Three problems were found and fixed. Previous versions of each changed file are at commit 7fb6415 on this branch.

1. Close shots were not really sharper. The bigger picture was drawn whole, then a close camera cut out part of it and enlarged it, so a 1080p close-up at zoom 2.5 had about 432 lines of real detail. Now, at 1080p and above, `renderCamera` in `static/production25d_renderer.js` draws the world straight at the camera's framing (`paintWorld`, scale = size scale x zoom, shifted by the crop's corner) and copies it across one to one, and the actors are rendered at the pixels they really cover (`pxScale` x zoom). Where everything lands is the same as before; tested to within a millionth of a pixel for every camera. 720p is untouched, so a 720p reconstruction still draws exactly what the live studio draws.
2. Colors were off in most players, at every size including 720p (this was there before the size work). FFmpeg converted the frames with the SD color matrix and wrote nothing about it into the file, and players read an untagged HD file as HD. Measured: a green drawn as 30,140,60 played back as 19,123,56. `modules/reconstruction.py` now converts with the HD (BT.709) matrix and writes it into the file.
3. The final read-back of the file (ffprobe, then decoding every frame, then the checksum) ran on the server's own loop. For a long take, and far longer at 4K, the whole studio server would stop answering until it finished. Those now run beside the loop (`asyncio.to_thread`). Running out of time on the read-back used to stop the job with an unhandled error and leave the half-made file; it now refuses the file cleanly and sets it aside. The time allowed is an hour or four times the take's length, whichever is longer.

Also checked and found sound: canvas sizes are exact (no rounding at 1.5x); a dissolve's second camera is blended at the right size; text and lines are drawn at the new size; no blur or shadow settings that a scale would miss; the browser's largest canvas is far above 4K; H.264 at 4K picks a valid level; picture sizes are even.

Known limit, not changed: the 3D actor renderer (`static/world_walk_glb.js`) never renders an actor taller than 1100 pixels. At 1080p and 1440p that is never reached in a normal shot. At 4K, the closest shots draw the performers at 1100 and enlarge them up to about 1.6 times. Raising it means changing the live actor renderer, which could not be checked without a browser, so it was left alone.

### Tests, second review

- RAN: `node --test tests/test_production25d_render_scale.cjs`: 5 passed (rewritten for the new close-shot drawing: every camera of every package at 1.5x, 2x and 3x; only the world's transform, the actors' pixel scale, the output's transform and the copy change; points land in the same place).
- RAN, once, not kept in the repo: the live studio's drawing (no size given) compared call for call with the renderer as it was at 92e44a6, for every camera, with and without a pixel scale and with actor-frame reuse: identical in all 126 cases.
- RAN: `pytest tests/test_reconstruction_sizes.py`: 13 passed. New: colors play back as drawn at 720p and 1080p, standard and master quality (fails without the fix: the file was untagged or tagged as SD); the server keeps answering while the file is read back (fails without the fix: it stood still 1.13 seconds against a 1-second read); a read-back that runs out of time refuses the file and adds nothing.
- RAN: `node tests/production25d.test.cjs` (47 assertions) and the production25d core, wiring, capture, archive and switcher bridge tests (26 passed); `pytest tests/test_camera_cadet_renderer_gate.py` (5 passed).
- NOT RUN, unrelated and unchanged: `tests/test_packaged_renderer_bridge.py` needs the `websockets` library, not installed here; same with and without this work.
- STILL NOT RUN: `tests/test_reconstruction_e2e.py` and any real drawing in a browser. No browser is on this machine and one cannot be installed here. Windows not tried.

## Third review and real browser test (December 7, 2026, Claude)

Josie's condition for main-assembly: go over it three times, test it, and put it in only if the test comes back positive. The browser test (`tests/test_reconstruction_e2e.py`) was run for the first time, in Josie's CodeWords sandbox (Linux, Debian 13, 4 cores, headless Chromium from Playwright 1.56.0), against three FFmpeg builds: 8.1 (BtbN static build), 7.1.x (Debian's package) and 6.1 (conda-forge). It records a real take with two cameras and a network microphone over UDP, pauses and resumes it, and turns the show data into video at 720p, 1080p, 1440p and 2160p.

### What the first runs found, and the fixes

1. The 1080p detail check's threshold (1.15, set without a run) was too strict for 1080p. Measured 1.136 to 1.354 with correct pictures (1080p is only 1.5 times 720p). Now 1.08 for 1080p, 1.15 for the others. Stills of the 1440p and 2160p files were looked at: lettering, lines and performers are sharp, not stretched; the stretched 720p is visibly softer.
2. Sound after a pause was 0.10 to 0.22 s late with FFmpeg 7.1 and 8.1 (6.1 passed). Two causes, both fixed:
   - `modules/capture.py` (commit 5753797): the start of each piece of sound was held at the moment FFmpeg was started, but a network microphone's first packet holds about 0.36 s of sound recorded before that. The start is now kept as FFmpeg's own reports put it, up to 1 s before the spawn (`_MAX_EARLY_SECONDS`). FFmpeg 8.1 also reports only every 0.5 s, too seldom to see that moment; capture now asks for a report every 50 ms (`-stats_period 0.05`, `_PROGRESS_PERIOD`). Measured with a diagnostic run that copied every piece and timed its beeps: the probe's starts then matched the beeps to within 1.4 ms.
   - `modules/reconstruction.py` (commit d169d45), `sound_placement`: a piece whose sound began before the take, or inside a pause, was moved later as a whole. It is now trimmed at the front instead, and a piece that holds only sound from before the take or from a pause is left out with a note.
3. Side effect of the 50 ms reports, measured: with FFmpeg 7 and 8 a pause or stop now takes effect promptly. FFmpeg acts on the `q` that ends a piece only between reports, so with the default half second it kept recording up to 0.5 s after the button. Same live-camera test, three rounds each, FFmpeg 8.1: files of 15.73, 16.03 and 16.03 s on this branch, 16.14 s every time on main-assembly. With Ubuntu's FFmpeg 6.1.1 both were the same (15.52 to 15.62 s). This is also why three recording tests that fail on main-assembly with 8.1 pass on the branch (files longer than the take).
4. Colors (from the second review) now also say BT.709 explicitly on FFmpeg 7.1, which had left the color fields empty.

Previous versions: `modules/capture.py` and `modules/reconstruction.py` before each fix are the versions at commits dd331d7 and 5753797 on this branch.

### Tests, third review (all at commit d169d45 unless stated)

- RAN: `tests/test_reconstruction_e2e.py`, the real browser test: 15 of 15 passed with FFmpeg 8.1, 15 of 15 with 7.1, 15 of 15 with 6.1.
- RAN: `tests/test_capture_clock_probe.py` (4, new), `tests/test_reconstruction_sound_placement.py` (4, new; 2 fail on the old code), `tests/test_reconstruction_sizes.py` (13): 21 passed with each of the three FFmpeg versions, and again here with Ubuntu's 6.1.1.
- RAN: the recording tests (`test_recording_modes_e2e.py`, `test_recording_pipeline_e2e.py`, `test_capture_engine_safety.py`, `test_recording_modes_unit.py`, `test_camera_capture_cleanup.py`), branch against main-assembly (b5a7d30):
  - FFmpeg 8.1: branch 61 passed; main-assembly 58 passed, 3 failed (files longer than the take, explained in point 3).
  - FFmpeg 7.1: branch 61 passed. Main-assembly not run on 7.1.
  - FFmpeg 6.1 (conda-forge build): branch 60 passed, 1 failed; main-assembly 60 passed, 1 failed, the same test (`test_a_paused_stretch_is_not_in_a_live_cameras_file`). The encoder ran at 0.81 to 0.91 times real time in that sandbox with that build, on both, three rounds each. With Ubuntu's FFmpeg 6.1.1 here the test passes on both. Not caused by this work, not changed by it.
- NOT RUN: Windows, Microsoft Edge (the reconstruction uses Edge on Windows), the real host started by `run_reach.py`, and how long each size takes.
- Credits: the CodeWords runs for this review cost roughly $7 to $8 of Josie's credits (estimated from run times at about $1.66 an hour; the tool reports no cost).

### Still open

- Known limit kept from the second review: at 4K the closest shots draw performers at 1100 pixels and enlarge them.
- A take recorded before December 7 keeps its old timing record, so its sound after a pause may stay off by up to about 0.2 s when reconstructed (FFmpeg 7 and 8 only).
- No screen asks for a reconstruction yet.
