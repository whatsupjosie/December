# Piece 35: 2i on its own starts Gemma 4 E4B at Q4; PubCast keeps Gemma 4 E2B at Q4

Written by Claude (Opus 5.5) on December 11, 2026, Pacific time (03:40 UTC December 12), for a cold reader. Sir Purfluous, which was to be piece 35, moves to the next free number.

## Her words (relayed, unchanged)

- "Try Q4." (about Gemma 4 E4B, after the Q6 report in piece 34)
- "Lets test both 4b in 2i and 2b in pub"
- "I allowed it" (huggingface.co, in her network settings)
- "We said 2b q6 or 4"
- "Cool" (to keeping PubCast on E2B at Q4)

## What changed (main-assembly `8f148b07`, after `a67368b1`)

- `modules/default_model.py`: 2i's own default, `DEFAULT_2I_MODEL_ALIAS = "gemma4-e4b"`; `default_alias("2i")` reads `PUBCAST_2I_DEFAULT_MODEL`, and `default_alias()` is unchanged (PubCast's, `gemma4-e2b`, `PUBCAST_DEFAULT_MODEL`). Still the one place that holds defaults.
- `run_smollm.py`: `--2i-model`. `model_alias(args)` picks: PubCast, `--model` else `default_alias()`; 2i on its own, `--2i-model` else `--model` else `default_alias("2i")`, so a start file that names only `--model` (SmolLM's) still starts that model for 2i. A missing 2i model file stops the start with a message that names the install line and `--2i-model <PubCast's model>`; it never swaps to E2B without saying so. `--model`'s parser default is now None, filled in by `model_alias`.
- `START_GEMMA_WINDOWS.bat` and `start_gemma.sh`: `--model gemma4-e2b --2i-model gemma4-e4b`, so each start file still names its models (the 2026-12-08 rule its test checks).
- USER_MANUAL.md: "Which model 2i and PubCast use", signed and dated; the earlier `--2i --model gemma4-e4b` line struck through with an Edit note (it still works, but is no longer needed).
- Tests: `tests/test_2i_writing_partner.py` new check (defaults, settings, PubCast, 2i with and without the E4B file, explicit choices); the two source-text checks in `tests/test_default_model.py` and `tests/test_model_registry.py` updated to the new wording and to the start files naming `--2i-model gemma4-e4b`.
- Not changed: the model list. PubCast's E2B is `gemma4-e2b`, file `gemma-4-E2B-it-Q4_0.gguf`, 2,841,481,184 bytes, SHA-256 `8e30dff3…6a52` (read from `modules/model_registry.py` and `tools/install_local_model.ps1`). E2B at Q6 (`gemma4-e2b-q6`) is 4,501,721,184 bytes and about twice as slow; kept Q4, her choice of 2026-11-30, and she said "Cool". E4B is `gemma4-e4b`, file `gemma-4-E4B-it-Q4_0.gguf`, 4,590,807,392 bytes.
- 2i inside PubCast uses PubCast's model (E2B): one computer runs one model at a time, and both (about 7.4 GB of files) would not fit in 8 GB with Windows.

## Tests, before and after (RAN)

All model replies and model files here are stand-ins, not real models.

- Launcher with the real `run_smollm.py`, a stand-in llama-server and two stand-in files registered as `standin-e2b` and `standin-e4b` (`scripts/proof_launcher_models.sh`, outside the repo). Before: PubCast started E2B; 2i (`--2i`) started E2B; `--2i-model` was refused ("unrecognized arguments"). After: PubCast (start-file arguments) started E2B; 2i started E4B; with the E4B file missing, 2i stopped with the message naming both ways on; with `--2i-model standin-e2b` it started E2B; with only `--model` (as SmolLM's start file) it started that model. The 2i branch's copy, with no `run_reach.py` and no `--2i`, started 2i on E4B.
- New check on the code before: fails (no `default_alias("2i")`). On the code after: passes.
- Launcher and model list tests (default model, model registry, launcher lifecycle, route boundaries, installer, 2i writing partner): 53 passed before, 54 after.
- PubPartner, AI choice, launcher and 2i set (`ai_related`): 342 passed, 1 skipped before; 343 passed, 1 skipped after.
- Manual tests (cricket manual): 14 passed, 1 skipped, before and after.
- 2i branch, its own command plus the writing partner tests: 83 passed, 2 skipped before; 84 passed, 2 skipped after. `BRANCH_FILES.txt` (461 paths) all the same blob and mode as main-assembly `8f148b07`.
- Full suite: not rerun for this piece (the change is the launcher's model choice; the launcher, AI and 2i sets above cover it).

## Not tested

- Real replies and real timing from E4B or E2B. huggingface.co was still refused (403) at 03:16 and 03:17 UTC, after she said she allowed it; no other hosts were tried (the workspace's proxy note: "Don't test which hosts work"). A setting may only reach a session started after the change; not confirmed.
- Windows and PowerShell 5, including the start files.

## Previous versions

`main-assembly-previous-versions/2026-12-11/<path>.before-e4b-for-2i` for the 8 changed files, as they were at `a67368b1` (blobs checked identical). The 2i branch's 5 changed files were the same blobs as main-assembly's, so these copies cover them.

## Commits

- main-assembly `8f148b07` (fast-forward from `a67368b1`).
- `2i`: the 5 files copied by path (see the ledger for its commit).
- archive: this record and the previous versions.
