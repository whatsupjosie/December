# December 16, 2026: the personal baseline now counts time, not only messages

Claude Sonnet 5.5 (AI, Anthropic), session `https://claude.ai/code/session_013UWB24bN3cMNv2nLXNRd8B`. Owner's request that started it: "Start on the baseline fix and the missing October files."

## What was done (RAN)
- **The defect, reproduced on main-assembly:** `PersonalBaseline.maturity` was turns/12. Fourteen identical messages in one minute gave maturity 1.0, so the affect engine treated a stranger as fully known. ChatGPT found it on Dec 13 (`handoffs/DECEMBER_CHAT_COMPARISON_2026-12-13.md`, candidate 1); I reproduced it myself.
- **The fix**, in `modules/affect_context_engine.py`, recovered from the October 3 donor staged in `patches/october-forward-candidates/` on parts-assembly: maturity is now 25% messages, 35% separate sessions (full at 3), 40% elapsed days (full at 7). `update()` takes `observed_at` and `session_id`, and the engine passes both. A separate fast `recent_mean` is kept and returned as `affect.recent_trajectory_z`.
- **Not taken from the donor:** its slower decay (alpha 0.01 against December's 0.05). The comparison calls its settings design choices, not fixes, and nothing showed December's alpha was wrong.
- **Added beyond the donor:** (1) baselines saved before this change keep the familiarity they had (`time_tracked` is false for them and is saved), because their history cannot be dated and a naive port would drop every existing person from 1.0 to 0.25; (2) stored session ids are capped at 16, because only three are ever needed; (3) a saved baseline with junk in the new fields loads safely.

## Tests (RAN)
- New: `tests/test_affect_baseline_time.py`, 12 tests. With only the product change reversed, 11 of the 12 fail; the 12th (old saves keep their familiarity) passes on both by design, and fails if the donor is ported naively (checked by planting that change).
- Existing: the 20 test files that touch the affect engine, Alex core or the observation layer: **448 passed, 3 skipped before; 460 passed, 3 skipped after** (448 plus the 12 new). The 3 skips are the same before and after (no llama-cpp; an engine directory not set).
- One threshold in my own tests was wrong on first run (I guessed 1.5 for the fast trajectory; the engine gives 1.44) and was changed to 1.0 with the reason: the property is "moves past the norm while the norm stays put".

## Consequences the owner should know
1. **A new person cannot be called struggling by this engine in a first sitting.** The engine refuses care states below maturity 0.65, and a first sitting now tops out at 0.25. Reaching 0.65 takes roughly three sessions and a day or more. This is the intent of the fix, and it is a real change in behaviour. Alex's separate crisis-safety path is described as independent of this engine (READ, a comment in `modules/alex_core.py` near line 840; not run), and I did not run a crisis message through a brand-new account end to end.
2. **Existing people keep their familiarity.** Whether to re-time them from now is her call.
3. **The weights and the 7-day, 3-session thresholds are the October author's choices, not measured.** Owner question: keep them?

## Not done
- **The two missing October files.** `conversation_policy.py` and `pubpartner_initiative.py` are not in this repository or in any readable Drive file. The Drive zip that should hold the first is 12.6 MB, over the connector's 10 MB limit, and this workspace's network refuses the Drive download hosts. Owner offered to download the files and hand them over; the exact names were given in chat. Nothing is installed for them.
- **Candidates 2 to 5** (cross-turn cause stability, the direct-statement reader and its 115-sentence corpus, canonical-policy precedence, initiative policy) are still staged on parts-assembly, not installed.
- **Not tested:** a real model, a phone, Windows, a week of real use, the check-in end to end with a new person.
- parts-assembly's ledger and the staged candidate README were not updated in this commit (candidate 1 is installed; the other four are not).
