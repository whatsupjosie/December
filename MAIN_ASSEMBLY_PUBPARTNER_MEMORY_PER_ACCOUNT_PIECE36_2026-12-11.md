# Piece 36: PubPartner on its own keeps each account's memories apart

Written by Claude (AI, Anthropic), December 11, 2026, about 7:50 PM Pacific time (December 12, 03:50 UTC).

## Her direction

Relayed December 12, 03:17 UTC (December 11, 7:17 PM Pacific): "Cool and fix the memory leak". The coordinator's note named the leak reported in piece 34: PubPartner on its own shares Jeremy's memory across accounts. Each account keeps its own, on its own and inside PubCast, keeping her rule that her Alex's memories of her never reach Alex Core, another user or the public. Same code to the pubpartner branch. Say whether the BYOK keys-per-browser issue is part of the same leak.

## What was wrong

`pubpartner_app.py` started the writing partner engine with `scoped_memory` left at False. With False, `PubPartnerSpine.memory_scope()` returns the friend id, so every account wrote to and recalled from one Jeremy store per friend (`data/jeremy/alex...`). One account's turns ("Exact user turn preserved as ...") came back in another account's prompt. PubCast's host (`main.py`) and 2i on its own (`2i/standalone_host.py`) already passed True, which keys the store by a hash of account, friend, project and room.

## The change

- `pubpartner_app.py`: `writing_partner_engine(app, DATA_DIR, host="pubpartner_only", scoped_memory=True)`, with a comment saying why and that the old shared store stays on disk, unread.
- `modules/pubpartner_engine.py`: the docstring of `writing_partner_engine` now says every host passes True and why False remains (older single-account callers and tests). No code change.
- `tests/test_pubpartner_memory_per_account.py` (new, 2 tests): drives the real host through `/api/pubpartner/turns/live` with two accounts and reads what the second account's turn hands to the model; checks the host passes `scoped_memory=True`.
- `USER_MANUAL.md`: signed entry "Each account keeps its own memories in PubPartner".

Provenance: the same flag and scope code already used by `main.py` and `2i/standalone_host.py` on main-assembly; no donor code.

Previous versions: `main-assembly-previous-versions/2026-12-11/<path>.before-memory-per-account` for the three changed files (blobs equal to main-assembly `8f148b07`).

## Old memories

Jeremy memories saved by PubPartner on its own before this change sit in the friend-wide store and are no longer read by anyone. They are not deleted or moved. They mix all accounts' words, so handing them to one account needs attribution. The turn memories carry the account and project as tags, and the PubPartner page always sends project `pubpartner`, room `phone`, so an import for each account's own memories is possible; it was not done here (her call).

## Tests, before and after

Real host, two real accounts (setup account plus one made in users.db and signed in), stand-in Ollama model (`scripts/ollama_stub.py` outside the repo), five turns, reading each prompt the stand-in received. Script: `proof_pp_memiso.sh` (outside the repo).

| Check | Before (8f148b07) | After |
|---|---|---|
| PubPartner alone: second account, same project id, gets the writer's words | yes (leak) | no |
| PubPartner alone: second account, another project | no | no |
| PubPartner alone: writer gets own memories back | yes | yes |
| PubCast (run_reach.py): second account, same project id | no | no |
| Alex Core's shared folder (`alex/default`) holds the words | no | no |

After the fix the words sit in the writer's own folders only: `alex/writer` (Alex's per-account memory), the writer's scoped Jeremy store `jeremy/pp_...`, and `pubpartner/verbatim`, `sessions`, `relationship`.

Tests:
- New test on the old code: 2 failed; with the flag assertion removed, it fails on `assert "Biscuit" not in readers` (the leak itself). On the new code: 2 passed.
- PubPartner set (every `tests/test_pubpartner_*.py`, the vessel tests, host and 2i writing partner tests): before 9 failed, 458 passed, 4 skipped; after 8 failed, 461 passed, 4 skipped. The 8 are browser tests whose Playwright needs Chromium, which the workspace can't download (same 8 both times). The ninth before, `test_occupied_connector_port_never_reports_ready`, passed twice when run alone: a port clash from running both copies at once.
- Alex vessel blob checked unchanged after the runs.

## Not done or not checked

- The pubpartner program branch: it holds a single commit (`da0f2a9`, November 25), an older pre-dec copy of PubPartner that its own BRANCH.md says cannot run alone (32 files missing from main-assembly). Its `pubpartner_app.py` has the same leak. It has no `modules/pubpartner_engine.py` and no BRANCH_FILES.txt, so copying this fix by path would put new files beside old ones that don't fit. Making the branch whole like 2i (closure of main-assembly files, BRANCH_FILES.txt) is the PubPartner-on-its-own piece; the fix goes there with it.
- A real model, a real browser, Windows with PowerShell 5.

## BYOK keys

Not the same leak. `modules/byok_routes.py` keys saved API keys by the `pubcast_uid` browser cookie, not the signed-in account: two accounts in one browser share keys, and one account sees different keys in another browser. The writing partner never reads those keys into a prompt. Reported, not changed.

## Commits

main-assembly, pubpartner branch: see the ledger (parts-assembly `handoffs/INTEGRATION_RUN_2026-12-09.md`).
