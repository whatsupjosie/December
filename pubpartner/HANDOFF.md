# Installed: PubPartner, from December's model plus the cartridge character piece (2026-11-29)

**Status: installed in main-assembly (be3f305) and proven, except four connection screens and one calibration screen that need a real browser. Copied to Parts-Live-Archive as `pubpartner/`. Update later on Nov 29: those five screens have since been run in a real browser and pass; see "Update: the five browser screens" at the end of this file.**

Her words (Nov 29): "I want you to go through uh, parts assembly and find everything that should go in Pub Partner I want you to troubleshoot and debug each file you find there that's appropriate. And then I want you to go through and try to give each one a tune-up so that they'll more smoothly integrate uh, into Pub Partner. And then I would like you to uh, integrate into main assembly."

"Remember, we're looking for market qua- market ready, quality, functional, real code only."

"...We could use the model that's in December." "If it doesn't have that, then you should add it, but the missing piece from December, it actually talks to the character."

## What went in

December's PubPartner was the base, as she said. Everything was copied into main-assembly by path and committed as one change, be3f305, on top of 63f3ef4. Nothing was merged with `git merge`.

1. **December's PubPartner stack** (the PubPartner half of PARTS item 24): branches `claude/pubpartner-prep-2026-11-27` (6eb64c1), `claude/pubpartner-memory-tuneup-2026-11-27` (2e1bb1f), `claude/pubpartner-memory-debug-2026-11-28` (7d502b8) and `claude/pubpartner-recall-stones-2026-11-28` (be75c72). This brings the memory tune-up (vessel backups, the memory map, start and stop steps shared by both hosts), the memory debug fixes and the stepping stones. EQ is not part of this install; see "Left out on purpose".
2. **Cartridge characters in every turn** (PARTS item 14, `patches/pubpartner-cartridge-context/`): the missing piece. New `modules/pubpartner_cartridge_context.py`, adapted from pre-dec `feat/pubpartner-cartridge-context-2026-11-22` (7b8c7ea, blob fdf5d30) and reconciled with December rather than copied over it. Full account: `docs/PUBPARTNER_CARTRIDGE_CONTEXT_2026-11-29.md`.
3. **Connector baseline** (PARTS item 8, `patches/pubpartner-connector-baseline/`): connection setup, ChatGPT consent, owner-managed connector, local model finding and starting. Documented in `docs/PUBPARTNER_CONNECTOR.md`.
4. **Provider files from the pre-dec studio line** (PARTS item 16): `modules/llm_framework.py`, `modules/ollama_provider.py` and `modules/provider_capabilities.py` from pre-dec `claude/studio-line-missing-fixes-2026-11-24` (a4fafd1), byte for byte. `tests/test_companion_mode.py` and `tests/test_link.py` from pre-dec `claude/integrate-strongest-parts-2026-11-24` (ec7895a), byte for byte. Item 24 said the integration needed these.
5. **Beyond-October Nov 22 PubPartner work** (`patches/pubpartner-nov22/`): cartridge memory wiring, existing wiring, identity checkpoint and unification foundation were already in December's PubPartner in a newer form, and came in with it. Checked line by line against main-assembly: every added line of the first three is present; unification's backup selection, Blackbox Light export and private-only capture are present in December's newer wording. Calibration is in too, except its GitHub Actions workflow, which was left out because tests run on the cloud computer only.
6. **PARTS item 23** (`patches/pubpartner-nov22-onto-eq/`) was already marked superseded: both its commits were in December's `pubpartner` branch, which is what went in.

`modules/pubpartner_blackbox_light.py` is in and its import resolves.

## Stubs, placeholders and weak code found, and what replaced them

- **Cartridge characters only reached the model as a copy taken when the cartridge was made** (name, summary, cadence). Replaced by reading the cartridge's own `character.yaml`, `voice_profile.yaml` and `appearance.yaml` fresh on each turn, validated, size-limited and refusing symlinks. Values, boundaries, tendencies, verbal tics, formality and appearance now reach the model, and an edit reaches the next turn with no restart.
- **The PubPartner page's provider label said "mock"** before any provider was chosen, though the default provider is Ollama. It now says "ollama".
- **PubPartner would not start without the EQ module installed.** `modules/pubpartner_core.py` and `modules/pubpartner_routes.py` now load EQ observation only when it is installed and report `eq_observation: not_installed` otherwise. A broken EQ install still fails loudly.
- **A test required a tune-up manifest file that only the prep branch has.** Made optional so the test runs in main-assembly.
- **PubPartner on its own failed to start when 2i was not part of the build** (it mounted 2i's asset folder unconditionally). `pubpartner_app.py` now mounts it only when present, and its 2i pages answer 404 with "2i is not included in this PubPartner build" instead of crashing.
- **Memory start-up was written twice**, once per host. It is now one file, `modules/pubpartner_memory_startup.py`, used by both `pubpartner_app.py` and `main.py`.
- **Kept, judged not to be stubs:** the mock, echo and offline providers are labelled "diagnostics only" or "test" in the provider list and are used by the tests. Every remaining `pass` is cleanup inside an error handler.
- **Found, not changed (hers to decide):** `static/pub_partner_chat.html` line 214 adds a fixed list of names (josie, pete, sir_purfluous, jeremy) to the DM menu, with the comment "hardcoded for now — would come from presence". It is PubCast's chat page, older than this install. Replacing it with the real presence list changes who shows in that menu.

## How it was proven (Nov 29, Linux cloud computer, Python 3.13)

- **Fresh checkout of main-assembly be3f305:** the PubPartner tests plus `tests/test_alex_memory_reach.py` and `tests/test_production_notes.py`: 487 passed, 4 skipped, 5 failed. All 5 failures drive a real browser (see "Not tested"). Federation tests: 14 passed.
- **Cartridge characters:** `tests/test_pubpartner_cartridge_context.py`, 10 passed. The cartridge is made through the signed-in route, turns go through the real spine, and the model is reached over HTTP at a local server that speaks Ollama's API and records what it was sent. `run_pubpartner.py` was launched as a real program with sign-in on, talked to, quit and started again, and the next turn carried the same character. With the bridge switched off, 9 of the checks fail, so they detect its absence.
- **Creator-only memories kept:** cartridge memories reach only the cartridge's creator, on a private turn, after checking the creator in both the friend profile and `appearance.yaml`. Another user and a shared room get the character but no memories; changing only the profile's creator does not unlock them.
- **Connector:** `tests/pubpartner_core/test_connector.py` and the occupied-port test now pass with the MCP package installed. These were what kept the connector baseline out on Nov 25.
- **PubCast host:** `run_reach.py` started; `/pubpartner`, `/static/pubpartner.js` and `/health` answered 200; PubPartner's APIs refused unsigned requests (401); the memory status read ok with host pubcast, EQ not installed and stones ok; it shut down cleanly and wrote a vessel backup. The "pubcast.bridge TCP connection failed" line is the Rust bridge not running, as before this install.
- **Probes:** `pubpartner_memory_probe`, `restart_probe`, `smoke` and `control_plane_probe` all exit 0.
- **Whole test suite:** main-assembly before (63f3ef4): 2848 passed, 39 failed, 389 skipped, 113 errors. With PubPartner in: 3017 passed, 44 failed, 390 skipped, 113 errors. Every new failure was either a browser test that needs Chromium or one of the two test fixes below. In both runs, 126 of the failures and errors need Chromium. One test that failed before passes now (`test_frontend_contract_compat::test_no_broken_static_api_refs_after_startup`).
- **Identity checkpoint under simultaneous turns:** `REPOSITORY_SWEEP.md` in parts-assembly warned that turns sent at the same moment could get the same checkpoint number. Five turns sent at once to one session through the real spine got numbers 1 to 5, the receipt chain stayed valid, and the next turn was number 6. (A one-off check, not a saved test.)
- The canonical Alex vessel blob 96fa66a728d07d5ff43b0d3d7fc17a466765cec1 is unchanged.

## Two test fixes

- `tests/test_alex_memory_reach.py`: with stepping stones on, the same remembered sentence arrives once, from the stones, instead of twice. The test now runs with stones off and on and checks the sentence arrives exactly once in a private room and not at all in the lobby.
- `tests/test_production_notes.py`: failed when run after another test left database handles for the garbage collector (also on main-assembly before this install). It now collects garbage before counting open connections.

## After be3f305

Three 634-byte clips, `assets/vod/repeat.webm`, `repeat_1.webm` and `repeat_2.webm`, were committed in be3f305 by mistake. `tests/test_control_page_end_to_end.py` uploads them into the real `assets/vod/` folder during a full test run. They were removed from main-assembly in the commit that added this handoff. The test still writes there; it should use a temporary folder.

## Left out on purpose

- **EQ observation layer.** Her go covered PubPartner only, and "The EQ stuff stays with Alex." PubPartner runs without it. It can be brought in later from `claude/eq-prep-2026-11-27`.
- **Code Collector** (not in main-assembly, her words).

## Moved out of parts-assembly (2026-11-29)

Her words: "that session isn't over until a handoff is written, documenting that the piece has been installed, and then the part itself is moved out of part assembly into parts archive." Her go for this move, Nov 29: "Yes, do it."

- **Installed:** December main-assembly be3f305, handoff c961398. main-assembly was not touched by this move; it still stands at c961398.
- **Moved out of parts-assembly:** December parts-assembly fast-forwarded from ff52ca3 to f18088f. That commit takes 29 files out of parts-assembly (patches/pubpartner-cartridge-context/, patches/pubpartner-nov22-onto-eq/, four folders of patches/pubpartner-nov22/, and five pre-dec studio-line files) and updates PARTS.md and pre-dec-studio-line/README.md to say where they went.
- **Archived here:** every one of those 29 files is in `pubpartner/from-parts-assembly/` at its parts-assembly path, checked blob by blob against parts-assembly ff52ca3: 29 identical, 0 different. Archive commits 67a77a8 and 3d059a6, merged into this repo's main with this section.
- **Still in parts-assembly on purpose:** the PubPartner connector baseline (PARTS item 8) and calibration, until their browser tests run in a real browser. *Update, later Nov 29: they ran, and both were moved; see "Moved out of parts-assembly, second move" at the end.*

This section is in the archive copy only. The copy in main-assembly was left as it was, since this move does not change main-assembly.

## Not tested

- **Five browser screens:** the four connection-screen tests in `tests/test_pubpartner_connections.py` (connection screen and saved key, cancelled callback, choosing a local model, late ChatGPT sign-in) and `tests/test_pubpartner_menus_browser.py::test_calibration_answer_and_explicit_approval`. Chromium could not be downloaded on this machine; the download was refused and not worked around. Because of this, the connector baseline and calibration stay listed in parts-assembly until a browser has run them.
- Windows, PowerShell 5, and a real model's reply.

## Still hers to decide

- The stepping-stones choices in `docs/PUBPARTNER_RECALL_STONES_2026-11-28.md` section 11, items 1 to 5, and items A to C there. The defaults in the code stand until she picks.
- The fixed DM list in `static/pub_partner_chat.html`.

## Noticed, not changed

In `run_turn`, the saved-provider lookup sits outside the Blackbox-witnessed block (noted Nov 27).

## Update: the five browser screens (Nov 29, later the same day)

The five screens listed under "Not tested" ran in real Chromium. Four passed outright; the calibration one passed only after a race in its own test was fixed (below). Chromium could not be downloaded on the machine used for the install, so the test machine's own preinstalled browser was reached instead: Playwright 1.56.0 (the version `requirements-dev.txt` pins) with its browser folder pointing at the preinstalled Chromium through an alias. Nothing was downloaded.

- `tests/test_pubpartner_connections.py::test_connection_screen_and_saved_key`: passed.
- `...::test_cancelled_callback_keeps_retry_control`: passed.
- `...::test_choose_detected_local_model_without_typing`: passed.
- `...::test_late_chatgpt_signin_does_not_redirect_after_switching_provider`: passed.
- `tests/test_pubpartner_menus_browser.py::test_calibration_answer_and_explicit_approval`: passed in the run above, but that pass was luck of order. Later the same day it failed when run alone, and in the whole suite, on untouched main-assembly (c961398). Cause: the page draws its first question, which clears the answer box, only after it has loaded the archived moments, and the test typed before that. A wait for "Main question 1" was added to the test (4e15ee9); it now passes alone three times and with its file. The page itself was not changed: a person who types faster than that request returns would also lose what they typed, which is hers to decide.

Run together with the rest of those two files: 33 passed, 1 skipped. The skip is `test_workspace_tunnel_creation` ("Optional OpenAI tunnel client unavailable"); it is not one of the five.

This clears the two things that kept the connector baseline (PARTS item 8) and calibration listed in parts-assembly, so both were moved to Parts-Live-Archive under `pubpartner/from-parts-assembly/patches/`.

Still not tested: Windows, PowerShell 5, and a real model's reply.

## Moved out of parts-assembly, second move (2026-11-29, later)

- **Moved here:** the PubPartner connector baseline (`patches/pubpartner-connector-baseline/`, PARTS item 8) and the calibration patches (`patches/pubpartner-nov22/calibration/`), 5 files in all, each copied into `pubpartner/from-parts-assembly/` at its parts-assembly path and compared by SHA-256 before it was removed from parts-assembly.
- **Why now:** the five browser screens that kept them there ran in real Chromium (section above). The calibration one needed a race in its own test fixed first; that fix is main-assembly commit 4e15ee9. The fix is a test-only change to `tests/test_pubpartner_menus_browser.py`, a test that was already in main-assembly before PubPartner went in; its diff is `UPDATE_2026-11-29.patch` in this folder (it applies to main-assembly c961398).
