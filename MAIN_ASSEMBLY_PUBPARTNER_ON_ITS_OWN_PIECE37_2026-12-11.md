# Piece 37: PubPartner opens inside PubCast or on its own, and the pubpartner branch is a full copy

Written by Claude (AI, Anthropic), December 11, 2026, about 11:40 PM Pacific time (December 12, 07:40 UTC).

## Her direction

Relayed December 12, 06:47 UTC (December 11, 10:47 PM Pacific): "Make the full copy". The coordinator's note: make the pubpartner branch a full copy, like 2i. Same code as main-assembly, standalone with the shared sign-in, tested before and after, alone and inside PubCast; handoff, ledger, push. Check the old branch for anything better before replacing it (her rule: better wins by quality, archive the rest). Behind it, her decision of December 10: "They do need to be identical. They just need to be able to stand alone." and "Right, and of course the sign-in have to match."

## What was wrong (found by testing before)

- On main-assembly, `run_pubpartner.py` started PubPartner on port 8000 (PubCast's port), kept accounts in the `data` folder inside the repository, and kept its sign-in secret in `data/pubpartner/secure/`, not where PubCast reads it (`secure/jwt_secret.txt`). So PubCast refused PubPartner's sign-in (401) and PubPartner refused PubCast's (401), even on the same folder.
- Run while PubCast was up, the launcher did not defer: it started a second host on the repository's own `data` folder and wrote 14 runtime files there, changing the tracked Alex vessel file `data/pubpartner/vessels/alex.pubpartner` (the before copy was restored with git; blob `96fa66a7` checked afterwards).
- The pubpartner branch (one commit, `da0f2a9`, November 25, a pre-dec copy) could not start: 32 modules missing, and its preflight blocks. It also had the memory leak fixed on main-assembly in piece 36.

## The change on main-assembly (commit 1ce18878; manual 7068cb52)

- `modules/pubcast_presence.py` (new): the check 2i's launcher already used, moved out so both launchers share it. PubCast counts as running only if `127.0.0.1:8000/api/auth/status` answers 200 JSON with `ok`, `auth_enforced` and `setup_required`, and no `X-2i-Host` or `X-PubPartner-Host` header.
- `2i/open_2i.py`: imports that check instead of its own copy. Same behaviour.
- `pubpartner_app.py`: answers with header `X-PubPartner-Host: pubpartner-standalone`, so one PubPartner never mistakes another for PubCast.
- `run_pubpartner.py`: if PubCast is running, opens `http://127.0.0.1:8000/pubpartner` and starts nothing. Otherwise starts on port 28744 (`--port`), data folder `reach_userdata` beside the repository (`--data-dir`, `PUBPARTNER_DATA_DIR`, `PUBCAST_DATA_DIR`), secret at `<data>/secure/jwt_secret.txt` like `run_reach.py`. `--pubcast-port` finds PubCast on another port. If accounts exist in the old `data` folder and no `--data-dir` was given, it names that folder and how to open it; nothing is moved.
- `run_smollm.py`: new `--pubpartner`; `choose_app()` starts PubPartner on its own (port 28744, PubCast's model gemma4-e2b) in a copy that has `run_pubpartner.py` but no `run_reach.py` and no `2i/open_2i.py`, which is the pubpartner branch.
- `modules/pubpartner_preflight.py` (default port 28744), `RUN_PUBPARTNER_WINDOWS.bat`, `run_pubpartner_windows.ps1`, `run_pubpartner_mac_linux.sh`: report path and start wording.
- `tests/test_pubpartner_on_its_own.py` (new, 6 tests); `tests/test_2i_writing_partner.py` (one source-check line follows the new `choose_app`).
- `USER_MANUAL.md`: signed entry "Opening PubPartner on its own".

Provenance: the switch, lock and sign-in code already used by `2i/open_2i.py`, `2i/standalone_host.py` and `run_reach.py` on main-assembly; no donor code.

## The pubpartner branch (commit 8399b749, fast-forward from da0f2a9)

378 files copied by path from main-assembly 1ce18878, listed in `BRANCH_FILES.txt`, each blob and mode checked equal. BRANCH.md rewritten in the 2i branch's form.

How the set was found: the static import closure (function-level imports included, top-level names resolved through `modules/`) of `run_pubpartner.py`, `pubpartner_app.py`, `scripts/bootstrap_dependencies.py`, `pubpartner/*`, `modules/pubpartner*`, `modules/pub_partner*`, plus `modules/cre_eq` found by a runtime import trace; then the pages the host serves, the packages and data PubPartner reads, the launchers, model starters, scripts, docs and the tests whose own imports stay inside the set. A trial copy of just these files was run before the copy was made.

Not on the branch, on purpose: Alex's vessel file and friend profile (alex branch; PubPartner seeds default friend profiles in its data folder from code), 2i, `main.py`, runtime data, and the offline responders `modules/bots.py` can start (Pete, Sir Purfluous, Repete).

Old branch compared file by file: 24 files changed; main-assembly's version was better on every one (durable writes, collision-proof names, torn rows handled, nothing missing). The old branch had no Alex vessel and no `alex.json`. Previous versions: `pubpartner-branch-previous-versions/2026-12-11/<path>.before-piece37` (24 files and BRANCH.md). The 8 records that left the branch (REACH_IMPORT_004/007/012, REACH_PYTEST_PUBPARTNER_COMBINED/CORE/FEDERATION.txt, `modules/event_agency.py`, `tests/pubpartner_vessel/test_agency_observation.py`) were already on the archive branch at the same paths, same blobs.

## The 2i branch (commit 0d6bfb18, fast-forward from 9b8b9ba)

Copied by path from 1ce18878: `modules/pubcast_presence.py` (new, added to BRANCH_FILES.txt), `2i/open_2i.py`, `modules/pubpartner_preflight.py`, `run_smollm.py`, `tests/test_2i_writing_partner.py`, and `modules/pubpartner_engine.py`, whose piece 36 docstring the branch had missed. Every listed file now equals main-assembly. BRANCH.md names the shared check. Previous versions: `2i-branch-previous-versions/2026-12-11/<path>.before-piece37` (with BRANCH.md and BRANCH_FILES.txt).

## Tests, before and after

Real launchers and the real PubCast (`run_reach.py`), stand-in Ollama model (`ollama_stub.py`, outside the repo), by HTTP. Script `pp_shared.sh` (outside the repo). After: run on main-assembly, and again with PubPartner from the pubpartner branch's copy and PubCast from main-assembly.

| Check | Before (4ebb04d0) | After, main-assembly | After, pubpartner branch |
|---|---|---|---|
| Account made alone; turn with Alex | yes; 200 | yes; 200 | yes; 200 |
| Secret where PubCast reads it | no | yes | yes |
| Restart: old token / login / turn | 200/200/200 | 200/200/200 | 200/200/200 |
| PubCast on the same folder while PubPartner holds it | exit 3, names PubPartner | same | same |
| PubCast checks PubPartner's token | 401 | 200 | 200 |
| Same account signs in to PubCast; /pubpartner; turn inside PubCast | yes; 200; 200 | yes; 200; 200 | yes; 200; 200 |
| Launcher while PubCast runs | timed out; started its own host in the repo's `data` | exit 0, opens inside PubCast | exit 0, opens inside PubCast |
| PubPartner alone checks PubCast's token | 401 | 200 | 200 |

Two accounts on the branch's copy (`proof_pp_memiso.sh`): the writer's own turns got the writer's words back; the other account, same project id and another project, did not. The words sit in the writer's own folders (`alex/writer`, the writer's scoped Jeremy store, `pubpartner/verbatim`, `sessions`, `relationship`), as on main-assembly.

2i branch, real launcher: with a real PubCast up, `open_2i.py` opened 2i inside it and started nothing; without it, 2i started on its own (status 200, page 200).

Test runs:
- `tests/test_pubpartner_on_its_own.py` on the code before: 4 failed, 1 passed (5 tests then); after: 6 passed.
- PubPartner set on main-assembly (`pp_related.sh`): before 8 failed, 476 passed, 5 skipped; after 8 failed, 481 passed, 5 skipped. The same 8 both times: `test_pubpartner_connections` x4 and `test_pubpartner_menus_browser` x4, which need Chromium.
- Model and launcher tests (test_2i_writing_partner, smollm_lifecycle, default_model, model_registry, 2i_standalone_host, 2i_offline_launcher): before 79 passed, 1 skipped; after (with the new file) 85 passed, 1 skipped.
- Pubpartner branch alone, whole tests folder: 577 passed, 4 failed, 1 skipped, 16 errors. All 20 need what the branch doesn't hold: Chromium (the browser tests), `run_reach.py` (connections), `main.py` (the both-hosts calibration check), 2i (portable_2i x2), Alex's vessel file (the cartridge restart test). Listed in its BRANCH.md. The old branch couldn't start, so it has no before run.
- 2i branch (standalone_host, offline_launcher, writing_partner, desktop_app): 41 passed, 2 skipped, before and after.
- git status clean and Alex vessel blob `96fa66a7` unchanged after every run on main-assembly; the branch copy holds no vessel file.

## Not done or not checked

- A real model, a real browser (the workspace can't download Chromium), Windows, the .bat file and PowerShell 5.
- Old shared Jeremy memories from PubPartner on its own before piece 36: still on disk, unread; moving them into her account waits on her word.
- BYOK keys still keyed by browser cookie, not account (reported in piece 36).
- The alex branch was not touched.

## Commits

archive (this record), main-assembly 1ce18878 and 7068cb52, pubpartner 8399b749, 2i 0d6bfb18, parts-assembly ledger: see `handoffs/INTEGRATION_RUN_2026-12-09.md` on parts-assembly.
