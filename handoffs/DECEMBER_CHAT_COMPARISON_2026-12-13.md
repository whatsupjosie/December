# December versus this chat's earlier 2i and PubCast packages

ChatGPT (OpenAI), December 13, 2026, Pacific time.

## Finding

December's main-assembly is the stronger overall build. The older October forward-integration package still contains useful affect/interpretation work that is not fully represented in it. Recover selected mechanisms and their tests; do not overlay the older build on December.

The Contextual Meaning Resolver is already staged at the owner's request in parts-assembly commit `9c136c70472dc69f06d0c3d8852c29baaa7620b3`. This comparison identifies further candidates. It does not install or stage those additional modules.

## What was compared

- December main-assembly `147c280960164a0b75aa4b2ded6d827559ba0228`, main `d4c9c30fb3c6e5ac083bd255a210d9b5e6f14063`, 2i `0d6bfb1889e9b54b053c8e34f2f9e5f4979c03fd`, PubPartner `8399b749f3754184c14f99588759dc72393741e6`, archive `1a10503b47275d79df6685ab58733dc3c476887c`.
- Actual extracted source from `PubPartner_FORWARD_INTEGRATION_2026-10-06.zip` (saved version 2, Library ID `libfile_8b61acfa8e248191897e93496d20e78f`); its root is `pubcast_agent_continue/`. The October filename is not its last-modified date: the saved version was modified October 18.
- Actual extracted source from `PubCast_Reach_SmolLM2_2i_Restored_2026-11-04.zip` (`libfile_f2ebcc31955881918831abe915aa1c71`) and `PubCast_Reach_CURRENT_PROGRAM_ROUND9_CORNER_AUDITED_2026-09-28(1).zip` (`libfile_57aba6cbe9b081918d82ad9d403c03ba`).

This is a targeted source and behavior comparison, not a claim to have read every vendored dependency or certified the whole production system. The recorded integration decisions were read and checked against selected current code. Their historical test totals were not presented as new runs.

## Further recovery candidates

| Candidate | Older implementation | Current December comparison | Disposition |
| --- | --- | --- | --- |
| Time-aware personal baseline and separate recent trajectory | `modules/affect_context_engine.py`: retains elapsed time and session IDs, slow personal norm and fast recent mean; serializes the extra state | Current `PersonalBaseline` maturity depends only on sample count and does not retain those fields. Fourteen identical turns in one burst gave current maturity 1.0 versus donor 0.250043. | High-priority comparison candidate. Preserve current population baseline and observation/calibration system. The donor's weights and seven-day/three-session settings are design choices, not validated psychological constants. |
| Cross-turn checks on proposed causes | Same donor module: `apply_cause_stability()`, per-session support/conflict counts, re-evaluation of a latched explanation and withholding after conflicts | Current engine has history, priors, a cause latch and falsifier checks; it lacks this additional support/conflict confidence gate. Donor helper caps a first supporting turn at 0.45 and four supports at 0.90 for raw confidence 0.98. | Useful additional guard, not a missing causal engine. Preserve the existing falsifier/prior mechanisms. Correlated adjacent turns are not independent evidence merely because the donor calls them that. |
| Direct emotional statements as a distinct evidence channel, plus regression corpus | `modules/explicit_language.py`, `extract_explicit_self_report()`, bridge publication to `participant_self_report`; 115 labeled regression examples | Current broker registers that source, but current bridge processing does not publish this reader's output. Current companion observer recognizes some direct statements, and observation/calibration already records fine/not-fine reports. Those overlap but do not reproduce the donor's channel. | Recoverable reader and test asset. English lexical rules only; no production-accuracy claim. The 115 sentences were used during development, so passing them is regression evidence, not independent validation. Preserve the current play frame, consent and source-handling rules. |
| Richer typed response guidance and canonical-policy precedence | `modules/conversation_policy.py`; explicit tentative needs, response posture, celebration guidance and `jeremy_whisper()` preference for canonical guidance over legacy fields | Current `_conversation_guidance()` retains the simpler signals/guidance/avoid contract. Current companion support already handles celebration, pacing, anti-parroting and agency. But the richer typed fields and precedence fix are absent. In a deliberately conflicting packet, current whisper emits the legacy sentinel; donor honors canonical celebration guidance. | Recover the precedence rule and any nonduplicated fields. Reconcile with current companion advice and actual provider prompt. Do not restore the donor's old crisis wording or automatic restatement rules; they conflict with later design. |
| Contribution-driven initiative settings | `modules/pubpartner_initiative.py`: six levels, relevance/novelty/urgency/confidence/interruption scoring, speak/queue/discard disposition and explicit obligation handling | Current BotManager/conductor already schedules nudges, checks presence, limits bursts and records turn requests. This six-level policy module is absent. | Small tested policy seed, not a formerly working complete feature: original usage search found only its tests, no host wiring; queue persistence and a setting UI are absent in the donor too. Its obligation bypass of `never` needs reconciliation with current authority and user preferences. |

One further behavior difference needs a design decision rather than blind recovery: the donor can prefer a credible first-person report even when another observer assigns itself greater confidence. The current broker compares confidence first and uses source priority to break ties. The same synthetic inputs selected participant self-report (donor) versus EQ (current), both retaining disagreement. Neither output establishes which reflects reality. The current blueprint requires evidence weighting, uncertainty and later calibration; do not silently substitute the donor's rule.

## What December already kept or improved

- The finite-number evidence rejection, PEQ/CRE-EQ source-class restriction and fair per-source retention from the October hardening are already in current `modules/emotional_orchestrator.py`. Both source roots rejected NaN evidence and prevented a PEQ-only signal from becoming the canonical load reading in the probe. These are not missing fixes.
- The older `pubpartner_verified/pubpartner_federation/` largely duplicates current `pubpartner/pubpartner_federation/`: protocol, identity, memory, service and package initializer are byte-identical. Current engine/store add transactions, causal-clock rollback and forwarding records. Do not restore the older copies.
- Several missing `modules/wired/` names were archived deliberately. Current companion support retains or adapts pacing, acceptance and disambiguation; current host/conductor/provider paths replace the old servers and orchestrators. Current acceptance-engine file is byte-identical to the donor under its newer package path.
- Earlier event-agency/observation code is preserved on archive and documented in parts. Its exposure/salience record is still a possible distinct capability, but lacks a scoped producer and retention contract. Do not report it as lost source or add a competing turn ledger beside current SQLite receipts and Blackbox.
- Older GLB motion normalizer, camera recovery crate, vault engine, vision integration and character engine already have better-version decisions in the integration ledger. Selected donor behavior was carried in several cases. Missing filenames do not establish missing production capabilities.
- Current STT/TTS retain offline transcription and local voice generation through owned worker processes. Deleted helper names were replaced by worker implementations, including bounded audio decoding, actual cancellation, explicit local model paths and additional voice backends. They are not lost speech features.

## 2i

No specific useful older 2i function was established as missing. Searches for function names from the November `reach.js`, both writer-room HTML names, desk controls, phone code and legacy backend found every name represented in current editor assets/backend. That is an inventory check, not behavioral equivalence proof.

The absent duplicate filename `2i/pubcast-2i-writers-room-v22.html` is not itself a lost editor: current `2i/writers-room-v22.html` retains the functions and has substantial later work. Current 2i adds richer formatting, save/conflict handling, manuscript isolation, disk recovery/backups, typewriter integration, narrative protection, annotations and a standalone host with shared PubCast sign-in. `/2i/chat/archive` exists in both the full and standalone hosts. The Windows desktop packaging source also exists on the `2i` branch; it was not verified on Windows here.

The prior turn's fresh Node run on this exact main-assembly revision passed 226 tests (zero failed) across `tests/test_2i_*_node.js`. These are component/state/source checks, not real-browser or Windows acceptance. No complete production recording or real model inference was run for this comparison.

## Reproducible behavior evidence

Files under `patches/chat-baseline-comparison/`:

- `probe.py`: read-only behavior comparison; takes one source root as its argument, imports that root's actual modules, and prints JSON. Run each root in a separate process.
- `donor-results.json`: October package output.
- `december-results.json`: main-assembly output.

The baseline step probe first established 24 zero-valued samples across three sessions, then supplied twenty one-valued samples. Donor slow mean moved to 0.182093 while fast recent mean reached 0.999202; current mean reached 0.641514 with no separate recent mean. These are synthetic algorithm checks. They neither measure clinical accuracy nor prove the donor's parameters are optimal.

Additional executed tests in this continuation:

- Donor: contextual meaning, initiative, conversation policy, conversation posture, explicit reader, labeled corpus, affect foundation and emotional orchestrator — **102 passed** (one dependency deprecation warning).
- Current: emotional orchestrator, companion recovery, affect v2 and affect persistence — **64 passed, 1 skipped**. Skip: `tests/test_affect_v2.py:161`, missing optional `llama-cpp-python`. This is not real-model acceptance.
- Initial current run lacked `pytest-asyncio`: four async tests could not execute. After installing the test plugin locally, those tests ran as part of the 64-pass result. No repository requirement or test was altered. A mistyped nonexistent test filename also caused one collection attempt to stop before running tests; corrected before the reported run.

## Recommended order

1. Baseline time/trajectory and causal-confidence guards, preserving the current architecture and verifying persistence/migration.
2. Direct-statement evidence reader and its regression corpus, evaluated against fresh examples and the current observation path.
3. Canonical response-guidance precedence and any nonduplicated posture fields, through the actual local/hosted model prompt.
4. Initiative settings only after checking the desired user controls, authority and durable pending-thought lifecycle.

The staged meaning resolver remains separate. None of these findings justify replacing the current PubPartner spine, removing current learning/calibration, or claiming the old package is the better overall build.
