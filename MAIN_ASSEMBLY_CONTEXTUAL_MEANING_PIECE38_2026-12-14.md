# Piece 38: the Contextual Meaning Resolver reads every PubPartner turn, in shadow

Written by Claude Opus 5.5 (AI, Anthropic), December 14, 2026. Session https://claude.ai/code/session_013UWB25c4zYWPhRYxK66uYW.

Labels: RAN = run and seen. READ = opened and read. GUESS = reasoning, not checked.

## Her direction

December 14, 2026: "ChatGPT just added a few things from an older build of Pubcast. Can you look for the recent pushes in parts assembly, read them, and decide whether implementation is appropriate? And then, if that is true, then explore how to do it properly and execute the integration into the system in the branch main assembly."

Earlier, December 13 (quoted in ChatGPT's staging note): "Could you please put meaning resolver in parts assembly?" Behind both, December 9: "if it's ready integrate it for God's sakes don't just park it there".

## What was in parts-assembly (READ)

- `9c136c7`, ChatGPT (OpenAI), December 13: `modules/contextual_meaning.py` and `tests/test_contextual_meaning.py`, byte for byte from `PubPartner_FORWARD_INTEGRATION_2026-10-06.zip` (`pubcast_agent_continue/`), with `patches/contextual-meaning-resolver/` (provenance, the old FCP1 prompt wiring as reference, known limits). Those four files are now here under `parts/contextual-meaning-resolver/` at their parts-assembly paths, same blobs (checked with `git hash-object`), and have left parts-assembly.
- `f54c6d7`, ChatGPT, December 13: a comparison of the October package with December, naming five more candidates. Their code is not in December (RAN: searched main-assembly, parts-assembly, archive, pubpartner, 2i); it is only in the zip in ChatGPT's file library. Not integrated; it stays in parts-assembly.

## Decision, both sides

- **For integrating:** programmatic, offline, deterministic (blueprint law 1). December has nothing that reads one message's meaning (`modules/wired/meaning_maker.py` is across sessions). Its information request is her loop's step 5, "the question that best separates the possibilities". It never replaces the exact words.
- **Against putting it in the prompt now:** nothing in the build feeds it witnesses or attention, so on its own it says "surface reading" or "unknown referent". As recovered it called every plain sentence ambiguous (RAN), which in the prompt would push the model to ask a clarifying question every turn. So it runs and is recorded on every turn, with `influence: "none"`, as the EQ observation layer was brought in (law 11).

## Defects found by running the donor, fixed

| Donor (RAN) | After |
|---|---|
| "I finished the chapter today." ambiguous; request says "multiple readings remain materially plausible" with one reading | not ambiguous, confidence 0.55 (surface only) |
| witness confidence `"high"` raises ValueError, which would end the turn | witness skipped, `annotations` says why |
| witness confidence NaN becomes 1.0 and outranks everything | skipped |
| contradictions `"abc"` stored as `a`, `b`, `c` | witness skipped |
| attention confidence `"?"` raises | attention ignored |
| empty message called ambiguous | `empty_utterance` |

Weights, thresholds, deictic rule, speech-act rule and schema are the donor's.

## The change

main-assembly `859efdf` (from `fbffd54`):
- `modules/contextual_meaning.py` (new): donor plus the fixes and `ref_only()` (the donor's FCP1 source-custody compaction, as a function).
- `modules/pubpartner_core.py`: `PubPartnerSpine.meaning_resolver`; `_resolve_meaning()` on every turn after relationship lessons (none on shared turns), reading `task.attention` and `task.active_frame`; `meaning_state` on the turn result; a failure gives `status: unavailable` and the turn continues; `_append_turn()` logs the reading with the words replaced by refs. FCP1 packet, `llm_prompt_text` and `modules/smollm_prompt.py` unchanged.
- `tests/test_contextual_meaning.py` (donor's 3 unchanged + 13; 12 of the 13 fail on the donor), `tests/test_pubpartner_meaning_shadow.py` (5).
- `USER_MANUAL.md`: "What PubPartner understood a message to mean (the meaning reading)", signed.
- `docs/sessions/2026-12-14_contextual_meaning_integration_session.md`.

pubpartner branch `dfdd5ce` (from `8399b74`) and 2i branch `bdd8eb8` (from `0d6bfb1`): the same core, module and tests copied by path, blobs checked equal; new paths in `BRANCH_FILES.txt`. The core imports the resolver, so the branches need it to start.

Previous versions (here): `main-assembly-previous-versions/2026-12-14/` (`modules/pubpartner_core.py`, `USER_MANUAL.md`), `pubpartner-branch-previous-versions/2026-12-14/` and `2i-branch-previous-versions/2026-12-14/` (`modules/pubpartner_core.py`, `BRANCH_FILES.txt`), each `.before-piece38`.

## Tests

| Run | Before | After |
|---|---|---|
| Donor resolver tests, in a copy of the donor (RAN) | 3 passed | — |
| main-assembly: every `tests/test_pubpartner*`, `test_smollm*`, `test_2i_*` file and every other test file that imports the spine or `smollm_prompt` (79 files; after, plus the 2 new) | 935 passed, 2 failed, 1 skipped | 956 passed, same 2 failed, 1 skipped |
| pubpartner branch, whole `tests/` | 577 passed, 4 failed, 16 errors, 1 skipped | 598 passed, same 4 failed and 16 errors, 1 skipped |
| 2i branch, the set its BRANCH.md says runs alone, plus `test_2i_writing_partner*` | 85 passed, 1 skipped | 101 passed, 1 skipped |

The 2 main-assembly failures are on the untouched code too: `test_pubpartner_portable_2i.py` (its host lacks `/api/writers-room/documents`) and `horizon_ref_pubpartner_repair4_continuity.py` (expects an old turn-log file name). The pubpartner branch's 20 are the ones its BRANCH.md lists (Chromium page fixtures needing PubCast, `main.py`, 2i, Alex's vessel). Browser tests ran with the Chromium shim from the integration ledger.

Real host (RAN; script and output in `evidence/contextual-meaning-2026-12-14/`): `run_reach.py --no-browser --no-legacy-2i` on a temporary data folder; owner made through `/api/auth/setup` (201); two turns through `POST /api/pubpartner/turns/live` to a stand-in Ollama server that kept each request. Both 200 with the stand-in reply. "Why is that doing that?" with `task.attention` {"current_focus": "Connection Failed dialog", "confidence": 0.91}: referent from attention, not ambiguous, a question. "I finished the chapter today.": a plain statement, not ambiguous. Each message reached the model; none of `ambiguity_remaining`, `literal_reading`, `information_request`, `candidate_meanings` or `pubcast.meaning.v1` was in any model request. The turn log through `GET /api/pubpartner/sessions/live1/turns` (200) held both readings without the words.

Not checked: a real model (none can be downloaded in this workspace); the PubPartner page driven in a browser (it posts to the `/turns/live` route checked above); Windows or PowerShell 5; whether the readings are right, since nothing scores them yet.

## Known limits, kept

- The deictic rule counts any "this", "that", "these", "those", "there", "it", so "it's raining" asks for a referent. `history` is accepted and unused. Relationship lessons add provenance refs, not interpretation. All the donor's; noted in the manual.
- No witness producers exist. The spine's `_resolve_meaning()` is where System Alex, PEQ or a page would pass them.

## Next step

Feed it and score it: a page sends `task.attention` (the Counter or 2i know what is open), System Alex's and PEQ's readings go in as witnesses, and whether its readings held up is recorded (blueprint 9.2). Only then decide, with her, whether it enters the prompt. The five other October candidates need their code brought into parts-assembly from the zip first.
