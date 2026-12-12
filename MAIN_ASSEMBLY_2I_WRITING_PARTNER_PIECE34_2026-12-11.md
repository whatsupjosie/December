# Piece 34: 2i's writing partner on its own (Alex and Jeremy behind the voice that answers), three speeds

Written by Claude (Opus 5.5), 2026-12-11, for the integration task, on Josie's direction of 2026-12-11 (relayed, 19:37 UTC): "2i needs the same API keys that we have for guest avatars in Pubcast. And he needs an AI. It needs an AI. It doesn't have to be pub partner, but basically you need to give them Alex and Jeremy. With the writing avatar at the center." Her answer in the task thread, 19:48 UTC, to whether the writing avatar is the voice that answers or the face on the page: "The voice that answers". On speed (relayed, 19:40 UTC): "In 2i, we can afford to be a little slower because we're talking about manuscript writing. And we can even change that to almost quick answer for conversational, and then prose, and then writing prose." On the model (relayed, 19:39 UTC): "Let's try E4BQ6."

## What it is

Inside PubCast, 2i's writing partner already answered through PubPartner's spine: Alex's packet (the intention behind and between the words, read with the EQ engine) and Jeremy's whisper (logic, workflow, memory) go to the one voice that answers. On its own, 2i had none of that: `/api/pubpartner/turns/live`, the partner profiles and the AI choice answered "not found", and the notes panel's "Generate next" said PubPartner wasn't running.

Now 2i on its own starts the same writing partner, from the same code, on the same data folder: the spine, Alex (`AlexJeremyBridge`, one Alex per account), Jeremy (`CricketKeeper`), the vessel, the memory start-up, the AI choice, the account key store and the host keys (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, the same environment names PubCast's guest avatars read), and Alex's EQ engine (PEQ with its population baseline).

## What was kept, what was archived, and why

- Not redundant: no second partner was written. `pubpartner_app.py` built the engine inline; that block moved, as it was, into `modules/pubpartner_engine.py`, and both `pubpartner_app.py` and `2i/standalone_host.py` start it from there. `main.py` (PubCast) keeps its own start-up, unchanged.
- `modules/alex_core.py`: not changed and not newly wired into PubCast. It is reached through `AlexJeremyBridge`, which PubCast's `main.py` and `pubpartner_app.py` already used.
- Previous versions of every main-assembly file changed: `main-assembly-previous-versions/2026-12-11/<path>.before-piece34` (11 files). The 2i branch's copies of the six files it shares were the same blobs as main-assembly's before this piece (checked), so those previous versions cover the 2i branch too.

## What changed (main-assembly, after 0f1be7b9)

- New `modules/pubpartner_engine.py`: `writing_partner_engine(app, data_dir, host=..., scoped_memory=...)`, the engine block from `pubpartner_app.py`, plus PEQ started the way `main.py` starts it (`peq_integration.start_for_host`). Before, PubPartner's own host never started PEQ, so the Alex bridge logged "No module named 'cre_eq'" and read without the population baseline; now every host reads with the same EQ knowledge.
- `pubpartner_app.py`: starts the engine from that module (same routers, same state, same log line). Memory scope there unchanged (see Found, not fixed).
- `2i/standalone_host.py`: starts the engine (`host="2i_only"`, `scoped_memory=True`, as `main.py`) and mounts `modules/pubpartner_routes.py`. If a package the partner needs is missing, the editor keeps working and the partner's addresses answer 503 with the install line (`py -m pip install -r 2i\requirements-2i.txt`). `/api/byok` and `static/byok.html` are not mounted on its own (see Found, not fixed).
- `2i/requirements-2i.txt`: `numpy`, `scikit-learn`, `pyyaml`, `cryptography`, each line copied from `requirements.txt`.
- New `modules/writing_pace.py`, the three speeds: conversation (the partner chat; 192 reply tokens, 3 recalled memories), prose (Collab's "Generate next" and the partner's reading of a scene; 448, 6, which is the 6 it always used), writing prose (the narrative room's scene draft; 896, 12). `modules/pubpartner_routes.py` reads `pace` on a turn; `modules/manuscript_intelligence.py` uses prose for "Generate next"; `2i/2i-assets/reach.js` sends the pace from where the request comes from. `modules/pubpartner_provider.py`: the local launcher path sends the pace's reply length, capped at the model's own limit (`_reply_tokens`). Ollama already honored it. A hosted service with a key still writes at its fixed 1024; there the pace changes only how many memories are recalled.
- `run_smollm.py` (the local model launcher): `--2i` starts 2i on its own beside the model instead of PubCast (port 28742). A copy without `run_reach.py` (the 2i branch) starts 2i by itself, the same startup switch as `2i/open_2i.py`. `START_GEMMA_WINDOWS.bat --2i` passes it through.
- Tests: new `tests/test_2i_writing_partner.py` (6); `tests/test_2i_standalone_host.py` (one comment); `tests/test_manuscript_intelligence_routes.py` ("Generate next" now sends the prose pace's reply length).
- `USER_MANUAL.md`: "2i's writing partner on its own", signed and dated; the "needs PubCast" line in "What 2i can do on its own" struck through with an edit note.

## Found and fixed while testing

One writer's words reached another account. With the engine as `pubpartner_app.py` had it (`scoped_memory` off: one Jeremy store per friend for everyone), 2i on its own put the first writer's preserved turns ("my late dog was named Biscuit…") into a second account's prompt, on the same manuscript id. PubCast's `main.py` scopes Jeremy's memory per account, manuscript and room; 2i on its own now does the same, which it must anyway, since it shares PubCast's data folder and accounts. Checked over HTTP with two accounts: the writer's own partner still recalls; the other account gets nothing, on the same manuscript id and on another. The new test fails without the fix and passes with it.

## Tests, before and after (RAN)

Every model reply below is from a stand-in (`scripts/ollama_stub.py`, or a stand-in llama-server for the launcher path) that always answers "Proof reply.". They prove the wiring and the reply lengths sent; they are not real model replies.

- 2i on its own, before (only 2i's packages): partner profiles, AI choice, turns/live 404; "Generate next" 503 "PubPartner inference not running"; no-token 404.
- 2i on its own, after (2i's packages): profiles 200 (alex, craig, friend); turns/live 200 at no pace and each of the three, with Alex's packet and Jeremy's whisper; "Generate next" 200 (pace prose); no-token 401; 0 tracebacks; "PEQ on for 2i_only". Reply lengths received by the stand-in: 512 (no pace), 192, 448, 896, 448.
- PubCast (`run_reach.py`), before: everything 200, Alex and Jeremy present, every reply length 512. After: the same answers, lengths 512, 192, 448, 896, 448. 0 tracebacks both times.
- Local model launcher, real `run_smollm.py` with a stand-in llama-server and a stand-in model file registered with its own SHA-256: before, `--2i` was refused ("unrecognized arguments"); PubCast through it sent 512 for every request. After, with `--2i`: 2i on its own came up beside the model, the partner answered at every pace through the launcher's keyed local path (lengths 512, 192, 448, 512, 448: writing prose capped at the model's own 512), and SIGTERM stopped 2i (vessel backup written) and the model. PubCast through it: the same lengths.
- Host keys on its own: with stand-in values for both keys, the AI choice listed OpenAI and Anthropic as host keys, pay per use; no call was made.
- Missing package on its own (the older environment without `cryptography`): partner addresses 503 with the install line naming it; `/2i` and the writers-room config 200; 0 tracebacks.
- Two accounts (above): before the fix, the other account's prompt held the writer's words; after, it doesn't; PubCast the same as after.
- Test sets. PubPartner, AI choice, model launcher and 2i on its own (`ai_related`): 336 passed, 1 skipped before; after, 1 failed (the generate test's old provider contract, updated), then 342 passed, 1 skipped. 2i-related Python: 23 failed, 156 passed before; after, the same 23 plus that same generate test, which passes in the AI set above once updated; the same 62 errors (all Playwright's Chromium, which this workspace can't download); node files 51 of 51 both. Chat set: the same 2 failed before and after (both need Playwright's Chromium), 118 passed.
- Full suite on main-assembly `835f9bf5` (RAN alone, 37 minutes): 46 failed, 3936 passed, 481 skipped, 99 errors. The 145 failure and error entries are the same list as after piece 33 (`0f1be7b9`: 46 failed, 3930 passed); the 6 more passes are the new `tests/test_2i_writing_partner.py`. Node files: the same 4 fail as after piece 33 (`smollm_browser_dom.cjs`, `test_contact_switch_node.cjs`, `test_reach_editor.cjs`, `test_ai_choice_ui_node.js`). `git status` clean after the run.
- The 2i branch, copied by path from main-assembly (154 files; `BRANCH_FILES.txt` now lists 461 paths, every one the same blob and mode as main-assembly), run with only 2i's packages: the two-account check passed the same way; profiles, every speed, "Generate next" and the no-token 401 matched main-assembly, with the same reply lengths; the launcher with no `--2i` flag started 2i by itself because this copy has no `run_reach.py`. Its tests: before 25 failed, 103 passed, 180 skipped, 14 errors; after 26 failed, 114 passed, 180 skipped, 16 errors. Every difference is a test file that could not load before and now loads: `test_twoi_chat_exports` now runs and fails only on Playwright's Chromium, as it does on main-assembly; `test_reach_writers_room`'s 4 tests now load and stop at setup because they need PubCast's `main.py`, which the 2i branch does not carry. No test that passed before fails after.
- Alex vessel (`data/pubpartner/vessels/alex.pubpartner`) unchanged, blob 96fa66a728d07d5ff43b0d3d7fc17a466765cec1.

## Gemma 4 E4B at Q6

Free download, 7,074,929,792 bytes (unsloth `gemma-4-E4B-it-Q6_K.gguf`; ggml-org publishes E4B only at Q4_0, Q8_0 and BF16). Too large for the phone target (3 to 6 GB) and tight on an 8 GB laptop. Not in the model registry, not downloaded and not tried: huggingface.co is refused by this workspace's network (403), and only Josie can allow that host. The E2B copy is untouched.

## Not tested

- A reply from a real model, and real reply times for each speed. No model runtime or model file is in this workspace, and huggingface.co is refused.
- 2i clicked through in a real browser (Playwright's Chromium can't be downloaded here).
- Windows and PowerShell 5, including `START_GEMMA_WINDOWS.bat --2i` and the `[Environment]::SetEnvironmentVariable` line in the manual.
- A hosted service with a real key (nothing that bills).

## Found, not fixed

- `pubpartner_app.py` (PubPartner on its own) still keeps one Jeremy store per friend for every account. Turning scoping on there changes which of its existing memories are recalled, so it is left for the PubPartner-on-its-own work and her call.
- Keys saved on `static/byok.html` (`/api/byok`) belong to the browser's cookie, not the account, so the writing partner, which looks keys up by account, never sees them. Keys for the writing partner are the account key store (PubPartner's providers page) or the host environment variables.
- A hosted service with a key writes at a fixed 1024 tokens; the speeds don't change its reply length.
- With a key set, the AI choice can pick a pay-per-use service as the best available one or switch to it after a usage limit (her design of 2026-12-01). The manual says so.

## Commits

- main-assembly `835f9bf5` (fast-forward from `0f1be7b9`): the writing partner engine, the three speeds, the 2i host, the launcher's `--2i`, the package list, the tests, USER_MANUAL.md.
- `2i` `1bc95c39` (fast-forward from `45042997`, no merge): the same files copied by path, `BRANCH_FILES.txt` and `BRANCH.md`.
- archive: this record and `main-assembly-previous-versions/2026-12-11/*.before-piece34` (the 11 main-assembly files as they were at `0f1be7b9`, blobs checked identical); the `2i` branch's `BRANCH.md` and `BRANCH_FILES.txt` as they were at `45042997` under `2i-branch-previous-versions/2026-12-11/` (its other changed files were identical to main-assembly's, so the main-assembly copies cover them).

## Later the same evening: Gemma 4 E4B at Q4

Her words, December 11 (03:04 UTC December 12): "Try Q4." E4B at Q4 was already in the model list (`gemma4-e4b`, ggml-org `gemma-4-E4B-it-Q4_0.gguf`, 4,590,807,392 bytes, SHA-256 in `modules/model_registry.py`) and in `tools/install_local_model.ps1` with the same size and checksum; the size equals what Hugging Face lists (read through the Hugging Face connector). RAN: `run_smollm.py --model gemma4-e2b --2i --model gemma4-e4b` (the arguments `START_GEMMA_WINDOWS.bat --2i --model gemma4-e4b` passes on) picks E4B and stops with the missing-file message naming the install line. NOT RAN: the download (huggingface.co refused, 403; per the workspace's proxy note no other hosts were tried, and only Josie can allow a host), so no real reply and no timing at any speed, for E4B or E2B. Fit: the file alone is 4.6 GB, so an 8 GB laptop holds it with less room for other programs (estimate, not measured); a 3 to 6 GB phone does not; the phone-sized E4B in the list is `gemma4-e4b-q2`. Manual note added: main-assembly `a67368b1`, previous manual kept here as `main-assembly-previous-versions/2026-12-11/USER_MANUAL.md.before-e4b-q4-note`; the manual tests (cricket manual, 14 passed, 1 skipped) the same before and after. USER_MANUAL.md is not on the 2i branch.
