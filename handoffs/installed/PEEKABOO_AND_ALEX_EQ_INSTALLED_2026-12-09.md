# Installed 2026-12-09: the peekaboo principle, and Alex's EQ branches from December 1 and 2

Written for a cold reader by Claude (Opus 5.5), session https://claude.ai/code/session_013UWB24RoKpBUHrxB475eKF.
Branch `claude/peekaboo-eq-principle-2026-12-09`, fast-forwarded into `main-assembly` (not forced). `main` was not touched.

## The owner's words

- On the idea (from Dan Harmon's talk on comedy and the first laugh): "I want to incorporate it into Alex, Jeremy, and all of our EQ systems at the appropriate point and juncture in their thinking and consideration of communication and thoughts about and with humans."
- After a write-up with no code: "Everything you just said wasn't integrated. Should be integrated! How do you leave that fucking part out? Fix it."
- After the first wiring, with the Alex EQ branches still unmerged: "You're supposed to be integrating it all into one fucking program, not just making another pile."
- Permission: "Yes you can modify December and if it's ready integrate it for God's sakes don't just park it there".

## What is now in main-assembly

1. **The play-frame reader:** `companion_support/play_frame.py`. It reads a joke about something frightening as the person handling it, and reads draining lightness as "watch". The knowledge note `docs/eq_knowledge/LAUGHTER_AND_FEAR_PEEKABOO_2026-12-09.md` has the research, the principles and every wiring point.
2. **Where the play frame is wired:** Alex's pacing, Alex's prompt guidance, PEQ's word evidence and signs, PEQ's live reading (what Alex's model sees), Alex's stress reading, Jeremy's whisper, and Alex's training kit (`same_face_on_a_joke`, 285 pairs, plus eval lines).
3. **Merged branches that had never reached main-assembly:**
   - `claude/eq-step0-provable-turns-2026-12-02`, which contains alex-reads-the-room, peq-observer, peq-symptoms, peq-pubpartner-page and ai-choice.
   - `claude/design-is-the-spec-2026-12-02`
   - `claude/eq-hughes-research-2026-12-02`
   - `claude/eq-small-model-test-2026-11-29`
   - `claude/alex-live-test-2026-12-02`
4. **Conflicts resolved:**
   - `modules/default_model.py` is now the one source of the default model. It is still `gemma4-e2b`, and `model_registry.DEFAULT_LOCAL_MODEL` reads from it.
   - `run_smollm.py` keeps both `--reasoning off` (2026-12-08) and Alex's LoRA adapter option (2026-12-02).
   - In USER_MANUAL.md, both sides' new entries are kept.

## Tests (RAN, in a Linux sandbox)

- `tests/test_peekaboo_play_frame.py`: 29 passed. Each of the wiring points was broken on purpose once, and the tests caught every break. They include a full PubPartner turn showing the guidance in the prompt the model receives (hosted and local Gemma prompts), and a full Alex-Jeremy bridge turn whose saved packet holds no user words.
- The suites for Alex, EQ, PEQ, PubPartner, models, providers, AI choice, guest identity, Sir Purfluous, walker voice and route guards (non-browser), run after the merge with main-assembly `91779538`: 919 passed, 4 skipped, 4 failed.
- The 4 failures are in `tests/test_pubpartner_connections.py`. Diagnosed later the same night: this sandbox has Playwright's Chromium build 1243, and the tests expect 1194. With the shim in `handoffs/INTEGRATION_RUN_2026-12-09.md` ("Browser tests here"), all 30 pass on this branch.
- Real Chromium, PubPartner and PEQ pages: `tests/test_peq_observer_pubpartner_page.py` and `tests/test_pubpartner_menus_browser.py`, 12 passed and 1 failed. The failure is `test_workspace_import_restores_appearance_and_rejects_partial_layout`. It also fails on main-assembly `91779538` before this merge; its log says "Chromium sandboxing failed!".
- The Alex vessel blob is unchanged.

## Not done

- Alex's LoRA adapter has not been retrained with the new family.
- No real model reply has been checked by eye with this guidance.
- Not run on Windows.
- The "my dog / my mom" heavy-grief false flag in `GriefWeightDetector.HEAVY_SIGNALS` was found but not changed. It needs the owner's word.

## Not merged, on purpose

`alex` and `claude/eq-prep-2026-11-27` have no shared history with main-assembly. They are the Alex program's own standalone branch (WORKFLOW.md: "Their own folders are for them").

About 30 other branches are also not in main-assembly: studio, recording, renderer, avatars and camera. Several are other AIs' work from 2026-12-09. They are listed in the session reply to the owner. Which of them graduate is the next job.
