# Jeremy learns from matters alike to the one in front of him (2026-12-16)

Written by Claude Opus 5.5 (AI, Anthropic) on December 16, 2026, on main-assembly. For a cold reader: what was asked,
what was wrong, what was built, what calls what, what was tested before and after, and what is not done.

## What was asked

Josie, December 16, 2026, in the main chat: "Lets.fpcia on jeremys brain" (read as "Let's focus on Jeremy's brain").
Claude read the blueprint, the December 14 and 15 Jeremy handoffs and the code. It told her what was built, named the
gap below, and said it was starting. Her standing rules applied: wiring first, test before and after, do the job
before talking.

Her design this follows (her words, from START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md):
- December 12: "Higher end it can still be programmatic. It can just be programmed to basically try to operate through
  metaphor, logicking its way through accurate examples, determining a best probabilistic course."
- November 27: recall should be "a proximity search", not "just a word search", "like a series of Venn diagrams";
  "Every memory is a stepping stone to and from somewhere".
- Blueprint 9.3: "The shape is her stepping stones. Who, what, where, when, why and how, with unknowns kept as
  unknowns."

## What was wrong (VERIFIED, measured on main-assembly a3cdfe9 before any change)

`JeremyCases._similar` called a matter similar when at least half its words matched another's (`CLOSE_MATCH = 0.5`),
and every similar case then counted in full. Cases were one line of text with no shape. On the real starting library
(111 manual entries, the test kit), the probe script in this session gave:
- "how-to answered from the manual: Recording a take" matched "Show me and Take me there", "Pausing a take",
  "Importing a seated Rigify recording" and "Recording Rust cameras in a take", all at full weight. Every how-to shares
  the words "how-to answered from the manual", so unrelated entries looked alike.
- "Opening the security log" matched "Sessions: opening and closing" and "Opening a production with a position".
- E-Pete's "emergency" and "incomplete" reports were one matter: the symptom (the item's summary) never reached the
  match, because only the subject did.
- Nothing could be learned across different wording at all unless half the words were the same.

## What was built

1. **`modules/case_shape.py` (new).** `shape_of(situation, detail)` answers the six questions from the program's own
   words; unknowns stay empty. It reads each situation form the program writes: how-to, protocol, Alex's moment (load,
   gap, someone new or known, each as one answer), conductor offers, and intake items (`<sender>: <subject>`, with
   automatic security's rule and Jeremy Cricket's reading as "why", and a Cadet's name as "who"). "Where" comes from a
   list of PubCast places and equipment, which is Claude's [C] (`PLACES`, `EQUIPMENT`). `closeness(a, b, rarity)` is
   the Venn diagram: for each question both answer, the rarity-weighted share of details in common, weighted by the
   question (`WEIGHT`, Claude's [C]) and by how telling its details are. Unknown on either side is left out. When
   what or how shares nothing, the score is multiplied by `CORE_MISS = 0.6`. The same shape is 1, anything else at most
   0.95. Rarity is the stones' own `_idf` (modules/pubpartner_stones.py), reused, not copied.
2. **`modules/jeremy_cases.py`.**
   - New table `case_shapes` (case_id, shape_key, shape, detail, reader). At opening, any case without a shape (a store
     from before today) gets one from its own situation. Nothing is dropped.
   - `open_case(..., detail="")` keeps the program's account; a later different account replaces it (the intake keeps
     only an item's newest summary, so the case follows what is happening now); opening without one changes nothing.
   - `detail_for_intake(item)`: E-Pete's summary; for a Cadet, only the error after the step (the step can carry the
     director's typed cue note). Nothing for requests or automatic security.
   - `_near` replaces `_similar`: every shape at least `CLOSE_ENOUGH = 0.5` alike, closest first, each with why.
   - `odds` counts each case by how alike it is; `worked`/`failed`/`partly` stay plain counts, `chance` uses the
     weighted ones. New fields: `known_w`, `on_similar`, `alike` (up to three, with the reason). The basis is said from
     cases that were actually tried ("the same kind of matter", "similar matters", "the same kind of matter and 2
     similar ones").
   - `check`: results only on similar matters must be worth three together before **lean on it**; otherwise **ask**.
   - `suggest(..., detail="")`, `trail` uses `_near`, new `alike()` for reading.
   - `situations()` (the library page) now counts each kind of matter by itself (`exact=True`). With the alike search
     for every row it took 28.4 s on a 3,000-case store; now 0.1 s. Alike matters are weighed on the item instead.
3. **Wiring.** `main.py` `_jeremy_first_look` opens the case with `detail=detail_for_intake(item)`.
   `modules/cricket_line.py` `with_library` (For Jeremy) passes the detail to `suggest`, and `/jeremy/{id}/tried`
   opens the case with it. `static/cricket_line.js` already shows each course's `said` and `how_sure`, so the
   "learned from ..., NN% alike (...)" note shows on the page with no change there.

## Calibration on the real starting library (VERIFIED, after)

| Query | Alike (score) | Not alike |
|---|---|---|
| Recording a take | Recording Rust cameras in a take (0.50) | Show me and Take me there (0.33), Pausing a take (0.33), Rigify recording (0.20) |
| Opening the security log | The security log (0.71) | Positions and security log page (0.43), Sessions: opening and closing (0.22) |
| Twin engine emergency | same emergency (0.95), incomplete (0.70) | |
| Cadet stopped by a missing camera | another Cadet, missing camera (0.88) | Cadet stopped by a busy renderer (0.43) |
| Alex: nothing weighing, someone known | itself | something heavy weighing (0.37) |

The cut at 0.5 drops "Pausing a take" and "The Positions and security log page", which are loose relatives. That is
the cost of keeping unrelated ones out; the numbers are Claude's [C] and can be tuned.

## Tests

- **Before** (code at a3cdfe9, 40 files: every test_cricket_*, test_jeremy_*, test_investigation*, test_peq_*, the
  vessel tests, test_pub_manager_recovery, test_system_memory_conductor_wiring, test_01_startup, test_crew_desk_wiring,
  test_peekaboo_play_frame, test_their_word, test_situation_reading, test_affect_v2, test_eq_broker_and_presence):
  **635 passed, 3 skipped.** Chromium was installed this time, so the browser checks skipped on December 15 ran.
- **After**, same files plus the two new ones: **651 passed, 3 skipped.** Nothing that passed before fails.
- **New:** `tests/test_jeremy_analogy.py` (12): the six questions with unknowns kept, only the program's words (a cue
  note naming a person never reaches a shape), the before-failures on the real library now kept out and the real
  relatives kept in, opposite Alex moments, E-Pete near not same, Cadets by what stopped them, a near matter lends its
  course but is not leaned on, the same matter outweighs a near one, a course that failed here is not rescued by a near
  success, the case follows the newest account, a pre-shape store is filled in on opening with nothing lost, `alike()`
  says why. `tests/test_jeremy_analogy_live.py` (4), on `uvicorn main:app` with sign-in enforced: the data folder holds
  three twin engine emergencies fixed by a restart; the **real** E-Pete then reports its own state (no renderer on the
  test machine) through the real intake and Jeremy's real first look; For Jeremy offers the restart, learned from a
  similar matter, not leaned on, with the reason; the kept detail is E-Pete's current account; a Cadet stopped by a
  missing camera is not offered the restart; shapes were filled in at start; a failed try goes last; the library page
  answers. Run three times, 4 passed each time.
- **Other server and browser tests** (27 more files that start the real program or touch the changed code): 145 passed,
  24 skipped, 1 failed: `test_world_walk_host_integration.py::test_foundry_saves_profile_and_only_confirms_a_successful_write`.
  Re-run on the new code it passed; run on the untouched code it failed (avatar name MANNY vs SHELA). It is flaky and
  older than this work. Not fixed here.
- **Speed** (Linux test machine, not Josie's laptop): 3,000 cases, one item's suggestions about 0.1 s, the library
  page 0.1 s.

## Verified and not verified

- Verified (RAN): everything above, on Linux.
- Not verified: Windows, Josie's laptop speed, the Cases page in a real browser (the page code did not change, and the
  API it reads was checked live), a phone. Person checks are in TESTS_A_PERSON_RUNS.md under "Jeremy learns from
  matters alike to this one". No model is used anywhere in this work.

## Not built

- The same shape for the per-person home in Jeremy's vessel (`modules/person_cases.py` still matches exact
  situations).
- Confidence bands beyond the plain-words certainty; verify-or-ask uses the weighted count only.
- "When" is always unknown: no part of the program records when in the show something happened (rehearsal, live).
- Cross-kind analogies (a Cadet's camera trouble learning from a how-to about cameras) stay under the bar; the trail
  still links matters where the same course worked.

## Calls for Josie (none blocks anything)

1. The bar (`CLOSE_ENOUGH = 0.5`), the question weights and the places and equipment list are Claude's [C]. Tell
   Claude if Jeremy should reach further (more loose relatives, more noise) or stay stricter.
2. Earlier open items stand: her written examples for the starting library, her saved conversations, where each
   person's record lives, and switching the older question choosers.

## Where things are

- New: `modules/case_shape.py`, `tests/test_jeremy_analogy.py`, `tests/test_jeremy_analogy_live.py`, this handoff,
  `docs/sessions/2026-12-16_jeremy_analogy.md`.
- Changed: `modules/jeremy_cases.py`, `modules/cricket_line.py`, `main.py`, `USER_MANUAL.md` (new entry "Jeremy learns
  from matters alike to this one", signed line on "How Jeremy decides what to try next"), `TESTS_A_PERSON_RUNS.md`,
  `START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md` (update under 9.3).
- Runtime data, not committed: `data/system/system_memory.db` gains the `case_shapes` table on first start.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 16, 2026. main-assembly.*
