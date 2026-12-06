# Data-only take reconstruction at 1080p, 1440p and 2160p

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
