# Piece 30: manuscript intelligence for 2i, wired in

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What it is

2i's notes panel (`2i/writers-room-v22.html`, the `pp*` functions) sends every chapter to PubPartner as the writer works, then shows the characters and places it knows, continuity questions, and a count of what it knows; it also asks PubPartner to continue the text and reports when the writer accepts, rejects or rewrites a continuation. Those calls go to `/api/pubpartner/manuscript/*`, mounted in `main.py` and in `pubpartner_app.py`.

## Which version won, and why: a combination

- **The route 2i had** (`modules/manuscript_intelligence.py`, 122 lines): signed-in writer only, size and id checks, generation through the PubPartner spine with the writer's chosen AI. But it only found a character after the words "named" or "called", never opened a continuity flag, and stored voice signals without using them. RAN before, direct call with two short chapters about Ana Reyes and Marcus: characters [], locations [], flags [], health "entities 0"; no correct route (404).
- **The October donor** (`recovery/2026-10-21/communications/recovery_donors/pubpartner-manuscript-intelligence.zip`, the engine 2i's panel was written against): a rules indexer for characters, places, plot threads and objects with aliases and confidence; continuity checks worded as questions; a style profile from accept, reject and rewrite signals; a ledger; a hash gate that matches 2i's own hash so unchanged chapters are skipped; a commit that never fails because indexing failed. RAN before: its own suite 105 checks passed, 0 failed; its end-to-end demo ran to the end. But its router took the writer's id from the request body with no sign-in check and kept every writer in one store.

Installed in main-assembly (commit after 35ae4a2):
- `modules/manuscript/`: the donor engine, without its router. Three changes, each marked in the code: the chapter limit is 500 to match the route 2i had; the store can drop chapters the writer removed (the earlier route did) and keeps a small settings table; correcting a record that was already replaced now returns "not found" instead of making a second live record for the same person.
- `modules/manuscript_intelligence.py`: rewritten around the engine. Kept from the earlier route: writer from the signed-in identity, the same size and id checks, generation through the PubPartner spine. New: one store file per writer under `data/writers_room/intelligence/`, the engine's prompt (characters, places, open threads, voice guidance, this chapter's continuity questions) sent to the spine, and `/correct` and `/merge`. On first use for a writer it copies that writer's voice signals from the earlier single file `data/writers_room/intelligence.sqlite3`, which it opens read-only and leaves as it is; chapters are re-learned on 2i's next commit.
- The donor's `client/2i_intelligence_patch.js` was already in 2i (every function in it is in `writers-room-v22.html`), so nothing was carried from it.
- Tests: `tests/test_manuscript_engine.py` (the donor's 19 tests; its `check()` now raises so pytest can fail) and `tests/test_manuscript_intelligence_routes.py` (10 route tests).

The earlier route is kept here as `main-assembly-previous-versions/2026-12-11/modules/manuscript_intelligence.py.before-piece30`. The donor zip is kept here at its same path; `recovery/2026-10-21/MANIFEST.json` in main-assembly still lists it, and that path now resolves on this branch.

## Tests, before and after (RAN)

- Donor's own suite before: 105 passed, 0 failed. After, as pytest: engine 19 passed, routes 10 passed.
- Negative checks: with every writer sharing one store, the separation test and the correct-and-merge test fail; with the hash gate turned off, both hash-gate tests fail. Restored; 29 passed.
- Real host (`run_reach.py`, a stand-in model server on the Ollama port), with a signed-in owner and a second signed-in writer: commit indexed chapters 0 and 1, then skipped both on an unchanged commit; characters Marcus, Anna Reyes, Ana Reyes; one flag ("Anna Reyes" is very close to "Ana Reyes". Same person, or two different characters?); the second writer saw no entities and no flags and got 404 resolving the owner's flag; no token 401; voice signal recorded; generation returned lines, and the request that reached the model held the character list, the instruction and that continuity question; the owner resolved the flag; after a restart the counts were the same; 0 tracebacks.
- Related files before and after, the same: Foresight cohesive program 4, writers room real HTTP 1, 2i standalone host 10, saves survive restart 1, integrity 66, parse 3, dependency 4, companion Horizon host 2, PubPartner wiring 3, calibration static 5, stones 70 passed; 2i single page 9 skipped; 2i adversarial saves 8 errors both times (on the starting list from 2026-12-09).

Not tested: 2i in a browser against the new routes (no browser in this workspace).
