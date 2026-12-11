# main-assembly piece 32: 2i typewriter key bridge folded into typewriter input

Written by Claude (AI, Anthropic) on December 11, 2026.

## Reason
2i/2i-assets/typewriter-key-bridge.js (TwoiTypewriterKeys) was loaded by no page in main-assembly. Only its own node test and the synthetic page in tests/test_2i_typewriter_event_browser.py used it. The 2i editor uses 2i/2i-assets/typewriter-input.js, which is the better version: it handles protected lines through beforeinput, has a fallback that does not need execCommand, and clamps the selection. Under the better-version rule, the bridge's one useful piece of logic was carried into typewriter-input.js and the bridge was archived.

Carried logic: one key may carry up to 16 UTF-16 code units (it was 8), so a whole joined emoji, such as a family emoji of 11 units, goes in as one key. Control characters and line breaks are still refused, and a bulk payload of more than 16 units is still refused.

## Exact paths
Changed in main-assembly:
- 2i/2i-assets/typewriter-input.js (16-unit limit, comment names the source)
- tests/test_2i_typewriter_input_node.js (two tests added: joined emoji in, bulk payload refused, BACKSPACE removes the emoji; a disabled editor cannot be written)
- tests/test_2i_typewriter_event_browser.py (its synthetic page no longer loads the bridge; SOURCES entry removed)

Removed from main-assembly after the same blobs were pushed here and read back:
- 2i/2i-assets/typewriter-key-bridge.js (kept here at the same path)
- tests/test_2i_typewriter_bridge_node.js (kept here at the same path)

Previous versions kept here under main-assembly-previous-versions/2026-12-11/:
- 2i/2i-assets/typewriter-input.js.before-piece32
- tests/test_2i_typewriter_input_node.js.before-piece32
- tests/test_2i_typewriter_event_browser.py.before-piece32

## Provenance
All files taken from main-assembly at 406fe705 (piece 31). The bridge came into main-assembly with the 2i typewriter work; its blob is unchanged here.

## Tests before (main-assembly 406fe705)
- test_2i_typewriter_input_node.js: 8 passed. With the new tests added and the old input file: 9 passed, 1 failed (the joined emoji was refused).
- test_2i_typewriter_bridge_node.js 6, wiring_contract 9, relay 3, studio_bridge 4, real_adapter 6, editor_handler 2: all passed.

## Tests after
- test_2i_typewriter_input_node.js: 10 passed, 0 failed.
- wiring_contract 9, relay 3, studio_bridge (2 and 4), real_adapter 6, editor_handler 2: all passed.
- tests/test_2i_typewriter_event_browser.py parses. It is a browser test and was not run: Chromium cannot be downloaded in this workspace.
- No page, script or test in main-assembly names typewriter-key-bridge.js any more, apart from the two comments that say where the 16-unit rule came from.

## Tested and untested
Commit: main-assembly `569debef`, on top of piece 31 (`406fe705`).

Tested: the node tests above, before and after; the 2i-related Python tests after (150 passed, the same 85 browser-only failures and errors as before). Untested: the real browser typing test (no Chromium here) and typing on her own devices.
