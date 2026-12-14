# October forward candidates: recovered source (staged, not installed)

Staged December 14, 2026 by Claude Opus 5.5 (AI, Anthropic), session https://claude.ai/code/session_013UWB25c4zYWPhRYxK66uYW, at the owner's direction: "bring in the five October candidates from the zip", then "Look inside of zips, read the contents, go 5 folders deep in your search".

The five candidates are the ones named in `handoffs/DECEMBER_CHAT_COMPARISON_2026-12-13.md` (ChatGPT, December 13). That comparison read them from `PubPartner_FORWARD_INTEGRATION_2026-10-06.zip`, saved version 2. Its own line 14 says that copy is in ChatGPT's file Library (`libfile_8b61acfa8e248191897e93496d20e78f`), not in a repository or in Drive.

## What is here, and from where

Everything under `donor/` is byte-for-byte from **`PubCast_Reach_STEP2_NEW_AND_CHANGED_FILES_2026-10-03.zip`** in the owner's Google Drive:
- Drive file id `1_N9Md1VqWIYmrLt0qq-cGx2UT0CaUBjr`, 132,910 bytes, uploaded 2026-11-16.
- SHA-256 `de32d592299e39ed1d1f3660c796c7e257e174750e2a2626adead62466363922`.

It is the October 3 "Step 2" delivery, three days before the FORWARD_INTEGRATION zip. Paths keep the zip's own layout. Nothing was edited.

| File | SHA-256 |
|---|---|
| `donor/modules/affect_context_engine.py` (2766 lines) | `3db89acbb3fde8bad6619f2e5e570111cd2f321375b6946496f75bf78234ffb6` |
| `donor/modules/explicit_language.py` (421 lines) | `16341386bf53df4c4cc3530da178bb76644439d5c123619306690d59911f89d5` |
| `donor/modules/alex_jeremy_bridge.py` (1033 lines) | `467f06cf7135ab437346b63aa518896562c3a1093f17c2940c671ed24960aa68` |
| `donor/tests/data/explicit_language_labeled.json` (115 labeled sentences) | `1a8fa7e6b3f77593bff1a3dc8e1e29d40e7b098f9d6e2decfe6a896b2dc2a003` |
| `donor/tests/test_explicit_language.py` | `99dfb4c41472e4849bc9511aff900ba35f2af183f9d9ff7b7e19fdb39b1e9675` |
| `donor/tests/test_explicit_language_labeled.py` | `6763dfc52ba50618837036b3256c7941054da01389fb80a1197e9a30a00fc05c` |
| `donor/tests/test_conversation_posture.py` | `f9cbf4a6dd08ebf42fdb43772b6511d8bef15fb7851ac1af8a91f0c19ea5e961` |
| `donor/STEP2_HANDOFF_2026-10-03.md` (the October author's own record) | `1ba42cd2c1b578b5f32724ad8f802f9b5a5be962452012f535a87ec251693ae1` |

`explicit_language.py` is also loose in Drive folder `pubcast_agent_continue` (file id `19tnpmFGCfnVsCmDfyfpGHTwigWWlzY0j`). That copy has the same SHA-256, so the reader did not change between October 3 and the folder's upload.

Left out of the zip on purpose, because none of the five candidates needs them: `main.py`, `static/launch.html`, `static/basebar.js` and `tests/test_frontend_route_contract.py`. Those carry the October 3 route fixes (recording control URLs and bot delete), which are a separate matter.

## The five candidates, one by one

| # | Candidate (comparison doc) | Found here? |
|---|---|---|
| 1 | Time-aware personal baseline with fast/slow trajectories | **Yes.** `PersonalBaseline` in `affect_context_engine.py` has `first_seen_at`, `last_seen_at`, `session_ids`, `recent_mean` and `recent_alpha`, and its maturity counts days and sessions as well as samples. |
| 2 | Cross-turn cause-confidence checks | **Yes.** `apply_cause_stability()` (line 718) caps a cause's confidence at 0.45 on one turn, raises the cap by 0.15 for each further supporting turn up to 0.90, and takes off 0.20 for each contradicting turn. The engine calls it at lines 2400 and 2445. |
| 3 | Direct-statement evidence reader plus 115-sentence regression corpus | **Yes.** `explicit_language.py` (`read_expressed`, `explicit_evidence`), wrapped by `extract_explicit_self_report()` in the engine (line 264) and called on every turn (line 2215). The corpus has exactly 115 entries. |
| 4 | Richer typed response guidance, canonical-policy precedence (`modules/conversation_policy.py`) | **Partly.** The October 3 bridge has the posture block, the `celebrate_with` need and the one-line "Empathy:" whisper; that is the start of this work. `conversation_policy.py` itself, and the `jeremy_whisper()` precedence fix, are **not** here. |
| 5 | Six-level initiative policy (`modules/pubpartner_initiative.py`) | **No.** |

## Checks run here (RAN)

- **Isolated copy, standard library only.**
  - `test_explicit_language.py` plus `test_explicit_language_labeled.py`: **30 passed, 5 failed.** All five failures are the same `ModuleNotFoundError: modules.alex_core`. Those tests build the October bridge, which needs the whole October build. No failure came from the reader or the corpus.
  - `test_conversation_posture.py` could not be collected, for the same reason.
- **Direct call.** `extract_explicit_self_report("I feel exhausted but proud")` returned:
  - load 1.0 and valence 0.743;
  - matched `exhausted` and `proud`;
  - risk tier `none`;
  - `advisory_only: True`.
- **Compared with current December code.** main-assembly `859efdf` has no `modules/explicit_language.py`. Its `modules/affect_context_engine.py` (SHA-256 `058d5d85…`, 123,624 bytes) has none of `apply_cause_stability`, `extract_explicit_self_report`, `recent_mean`, `first_seen_at` or `session_ids`. It is the same size as the October-24 repository's copy, so this work was lost on the way to December.

Not run: any of this inside December, a real model, or a browser.

## Where the other two are, and where they are not

Searched on 2026-12-14 and not found:
- **Repositories.** Every object in the full history of Pubcast-Reach, Wednesday-, The-Prime, October-24, Beyond-October, pre-dec, Parts-Live-Archive, NowCurtsey-Build, October (private) and December (all branches). Matched by file name and by function name.
- **Zips inside those repositories.** Opened and read to five nested levels. The only zip in Pubcast-Reach is an Iteration Wallet copy.
- **GitHub code search.** Across all the owner's repositories, for `apply_cause_stability`, `extract_explicit_self_report` and `pubpartner_initiative`.
- **Google Drive.** By title and full text. Also read: the small October and November patch zips (CARE unified patch, Alex changes only, Alex memory reach changes, PubPartner-Best, Conversation Memory milestone, changes on main 1f2b130).

The October 11 recovery catalog in Drive (`PubCast_Recovery_Catalog_and_Reassembly_2026-10-11.zip`, `00_DOCUMENTATION/MISSING_AND_LIMITATIONS.md`) already lists `PubPartner_FORWARD_INTEGRATION_2026-10-06.zip` as "not yet recoverable as raw bytes".

Two places can still be checked:
1. **`PubCast_Reach_ADAPTED_CONVERSATION_POLICY_2026-10-03.zip`** in Drive (12,566,234 bytes; six copies, e.g. file id `17J4BtcqqrBaHup-Nkvg7mPZEyAWbi7XP`). By its name it should hold `conversation_policy.py` (candidate 4). The Drive connector refuses downloads over 10 MB, so it was not opened. It is unconfirmed until read.
2. **The FORWARD_INTEGRATION zip in ChatGPT's Library.** It is the only known copy of `pubpartner_initiative.py` (candidate 5) and of the October 6 to 18 versions of all five.

Either can be brought in by putting the zip, or just the needed files, somewhere this work can read. For example, commit it to `parts-assembly` under this folder, or upload a copy under 10 MB to Drive.

## Before installing (from the comparison doc, still binding)

- Keep the current baseline calibration and the falsifier/prior mechanisms.
- Keep the companion advice.
- Do not restore the old crisis wording or the automatic restatement rules.
- The self-report-over-higher-confidence-observer precedence is the owner's decision.
- The initiative module's obligation bypass of `never` needs reconciling with current authority and user preferences.
- The 115 sentences were used during development. Passing them is regression evidence, not accuracy. The October author measured 55–80% on fresh sentences.
- The safety floor in this bridge needs review by someone qualified before real users (see the October handoff).
- Blueprint law 11 applies: shadow first.
