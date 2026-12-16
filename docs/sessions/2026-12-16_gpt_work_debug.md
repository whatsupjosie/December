# Debugging GPT's recent work on main-assembly (2026-12-16)

Claude (AI, Anthropic), December 16, 2026. Requested by Josie: troubleshoot and debug, as hard as possible, the work GPT/Codex pushed to December in the last few days, in main-assembly. GPT's commits carry the author name `whatsupjosie`; Claude's carry `Claude`.

## What was in scope
- Merged on main-assembly: ae1cbf1 (Dec 14, Cricket / Jeremy / Memory library destinations) and the 24 earlier GPT commits since Dec 9 (recording safety, Studio audio tracks, 2i Chat, Sir Purfluous, mini console and others). 33 test files were touched by them.
- Not merged, GPT branches: `gpt/character-memory-mixed-identity-2026-12-13` (3 commits) and `chatgpt/shared-eq-reconciliation-2026-12-14` (1 commit, "unverified candidate", owner said do not promote).

## Found and fixed on main-assembly
1. **The Jeremy and Memory windows ran off the screen and could not be scrolled** (ae1cbf1, `static/cricket_line.js`). A `<dialog>` is `height: fit-content` with 1em padding by default; the restyle overrode max-height but not height. With 15 cases the window was 2,121 px tall on a 700 px screen; wheel, End and scrollIntoView could not reach the last case. GPT's tests seeded a handful of cases at 1280×900, so they could not see it. Fix: `height: auto; padding: 0`. Regression test added to `tests/test_jeremy_library_live.py` (fails without the fix: Memory library bottom 2179 px in a 480 px window; passes with it).
2. **Stale text** (`modules/pubpartner_memory_map.py`): the Memory library told the owner to look "under For Jeremy in the Cricket", a section ae1cbf1 renamed. Now says Jeremy → Cases.

## Found and fixed on the unmerged character-memory branch (NOT on main-assembly)
GPT's own real-host probe (`tools/probe_character_memory.py .`) failed 4 of 19 checks with its three commits applied: a person (Ann) was listed, read back and registered by the conductor as a character after a restart. Cause: the filter recognises a person by `feature_id = 'personal_ai'`, but the real writer (`modules/memory_ingestor.py`) leaves `feature_id` empty and records the source in `payload_json`. GPT's unit tests hand-insert `feature_id='personal_ai'`, a row the program never writes, so all of them passed while the fix did nothing on real data. (The same dead column was in the original guard; it only held because of room naming.) Fix: a row is a person's if either marker is there, with `json_valid()` so one malformed payload cannot raise. Two tests added (real writer through `MemoryIngestor`; malformed payload). Probe after the fix: 19/19. This is local branch `tmp/gpt-mem`; it was not put into main-assembly, because the branch itself is not there.

## Checked and found clean
- All 33 GPT-touched test files on the main-assembly tip: pass, including the real renderer lifecycle and browser suites (a software Vulkan driver, Mesa lavapipe, was installed in the test container because it has no GPU).
- Cricket / Jeremy / memory suites: 127 passed with the fixes.
- `chatgpt/shared-eq-reconciliation-2026-12-14`: cannot be applied to current main-assembly (conflicts in USER_MANUAL.md, modules/bots.py and companion_support/eq_foundation.py, which both sides added). Its six new test files run against today's code: 83 pass, 1 fails, `test_firsthand_uncertainty_and_correction_contract_reaches_provider`, which is the feature the candidate would add (main-assembly's EQ foundation lacks the firsthand/uncertainty/correction clauses). Left alone as instructed.

## Not tested
Windows, a real GPU, a phone, a screen reader, a real local model, the Windows launchers. The rule-17 style person checks in TESTS_A_PERSON_RUNS.md were not run.

## Method note
A first broad run showed 43 failures. All were my test environment (no pytest-asyncio; a Chromium path mismatch; no software Vulkan adapter), not defects; each was re-run once the environment was complete and passed.

## Update, later on December 16: integrated into main-assembly
- GPT's three commits from `gpt/character-memory-mixed-identity-2026-12-13` (author kept) and the real-writer correction were added to main-assembly after the owner said to integrate what is ready. 90 tests (character memory, memory access, Jeremy, Cricket, PubPartner memory) pass on the combined tree, and the real-host probe `tools/probe_character_memory.py .` passes 19 of 19. Signed manual line added under "Character memory".
- Known consequence, said in the manual: a character that shares a handle with a person who uses personal AI stops showing its memories (kept on disk).
- Left out on purpose: `chatgpt/shared-eq-reconciliation-2026-12-14` (never run, conflicts in three files, owner said do not promote). On GitHub as its own branch; patch also in the download bundle.
- Not yet done: reading `handoffs/INTEGRATION_RUN_2026-12-09.md` on parts-assembly to find everything else that belongs in main-assembly; the Dec 6-9 GPT branches (day-audit, recording-reconciliation, shared-eq-human-context, studio-live-performer, studio-mocap-wiring) were not examined.
