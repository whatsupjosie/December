# Jeremy's reasoning chapter, built and wired in (2026-12-15)

Written by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026, on main-assembly. For a cold reader: what was asked,
what was built, what calls what in the running program, what was tested before and after, what is not tested, and
what is left for Josie to decide.

## What was asked

After Jeremy's conductor files and identity were wired in (handoffs/JEREMY_CONDUCTOR_WIRING_2026-12-14.md), Josie
asked for the rest of the reasoning chapter of START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md, sections 9.3 and 9.4,
built and wired in. Her words in the main chat: "Build it after wiring", and "Implement it. Wire it in so it works. And
it's not just forgotten like every other fucking file you've done there." In this task's thread: "Yes, connect with the
repo, push to main assembly, wire it in and implement it if it meets the standards."

The pieces (blueprint 9.3 and 9.4, not built until now, as its December 14 update said):
1. verify-or-ask, with Pub Manager's decision classes as the safety gate on tries (one try at a time, a failed try
   undone before the next, unknown courses last and only when harmless and undoable, pass it up when the list runs out);
2. the per-person home of the case memory, in the vessel's EvidenceMemory;
3. trails of association beyond one step, with a priority limit on how far to dig;
4. the one question chooser;
5. the starting library.

## What already existed, and what was adapted (checked before building)

- `modules/jeremy_cases.py` (December 14): the whole-copy home, odds, ranking. Extended, not replaced.
- Pub Manager's `ACTION_POLICIES` (`modules/pub_manager_decision.py`): authority classes A to D, rollback actions.
  Used as the gate as they stand; nothing in them was changed.
- `modules/pubpartner_vessel/memory.py` EvidenceMemory: claims with support and contradiction rows, the
  tentative / corroborated / confirmed ladder, independence keys. Used as it stands for the per-person home.
- Question choosers already in the program: CRE-EQ's `DiscriminationPlanner` (asks only when the top two are within
  0.35), Alex's `select_probe` in `modules/affect_context_engine.py` (value = reversibility × legibility ×
  plausibility, refusable phrasing, never naming the state), the calibration screen's fixed interview, PEQ's sign
  follow-ups. The new chooser takes CRE-EQ's close-call rule (0.35) and Alex's scoring (information gain × legibility
  × reversibility). None of the four was replaced; see "Decisions for Josie".
- `modules/cricket_manual.py`: already ranked manual sections and already noticed when two answered about as well.
  It now says which two tied instead of silently giving up.

## What calls what in the running program

Start-up (`main.py`, after `jeremy_cases = JeremyCases(DATA_DIR / "system" / "system_memory.db")`):
- `modules/case_library.seed_library(jeremy_cases, manual=CricketManual())` reads the user manual
  (`from_manual`), Jeremy's protocols in SystemMemory's own table (`from_protocols`) and the test kit's development
  cases (`from_testkit`: `tools/alex_eq_testkit/cases_dev.py` DEV and `cases_v2_extra.py` EXTRA), and hands them to
  `JeremyCases.seed_many`. Logged as "Jeremy's starting library: N added, M already there (...)". On the repository's
  own data folder today: 241 added (manual 83, test kit 158, protocols 0, because none exist yet). A second start adds
  nothing. Never fatal.
- `PersonCases(EvidenceMemory(VesselStore.open(jeremy vessel)))` (`modules/person_cases.py`), opened on
  `data/pubpartner/vessels/jeremy.pubpartner` (the vessel `wear_jeremy_identity` made at the start of the same start-up),
  logged as "Each person's case record is kept in Jeremy's vessel". Passed to the Cricket as
  `LineHost(..., person_cases=person_cases)`.

A person asks their Cricket (`POST /api/cricket/reports`, `modules/cricket_line.py`):
- `not_again_for(user)` asks `PersonCases.failed_for(user)` which manual entries did not get this person there before;
  that becomes `skip` for `consult` / `what_the_cricket_knows` / `CricketManual.answer(..., skip=)`. Per person only.
- When no entry wins, `ask_which` calls `CricketManual.find_or_tie`; on a tie between two entries,
  `question_chooser.choose` decides whether to ask and words it ("Is it “A” you're after, or “B”?"). The Cricket posts
  it (`CASE_CRICKET_CLARIFY` in the log) and remembers the two options.
- A manual answer calls `manual_tried`: `JeremyCases.record_try(..., action="manual_entry", actor="system:cricket")`,
  which goes through the gate, and `PersonCases.tried(person, ...)`.

The person writes back (`POST /api/cricket/reports/{id}/messages`):
- If the Cricket had asked which entry, `question_chooser.match_answer` reads the reply ("the second one", or words
  from a title), `CricketManual.answer_with` answers from that entry, and `manual_tried` records it.
- Otherwise the first write-back after a manual answer is `manual_result(rid, "red", ...)`: `JeremyCases.settle` and
  `PersonCases.result`, which writes an EvidenceMemory claim (predicate `case_course`) with a contradiction row. Closing
  it themselves is `green`, a support row. Two separate greens make it corroborated, three confirmed (the vessel's own
  ladder).

Something reaches Jeremy's intake (`_jeremy_first_look` in `main.py`):
- `_what_led_to(item)` finds the Cricket case of the request itself, or else the same person's own request in the last
  day whose manual answer did not get them there, and `open_case(..., led_from=that case)`. That is the trail's link.

The owner opens For Jeremy (`GET /api/cricket/jeremy`, `with_library`):
- `JeremyCases.suggest(situation, case, urgency=item's urgency, up_to="you, the owner")`:
  - `odds` counts results seen, with the starting library kept apart as a first guess at half weight, said in words;
  - `check` says, for each course: lean on it (3 or more results, fresh), ask (fewer than 3), check first (worked only
    on another build, or last known result older than 180 days), or untried;
  - `gate` (Pub Manager's classes) marks who may try each course; unknown courses are offered only when harmless and
    undoable;
  - `trail` digs through what led to the case, what it led to, and matters where the same course worked, as many steps
    as the urgency allows (low 1, medium 2, high and critical 3), only when fewer than two courses are offered;
    `dug.came_from` always shows what led to it;
  - `_next` says one thing to do now: try the best course; or ask one question (through `question_chooser.choose`,
    only at medium or high urgency, never holding up a critical one); or pass it up with every try listed.
- `static/cricket_line.js` shows that "next" line, the lean / ask / check-first word on each course, what led to the
  item, and an **It was undone** button on a failed try that has an undo.

Recording a try (`POST /api/cricket/jeremy/{id}/tried`, optional `action` and `undo`):
- `record_try` refuses with 403 (`Refused`) when the gate does not allow the actor, and with 409 (`NotYet`) when the last
  try has no result yet or failed and has an undo not yet done. Each try keeps the build it ran on.
- `POST /api/cricket/jeremy/{id}/undone` (owner only) records that the failed try was undone.

Jeremy's conductor (`modules/room_conductor.py`, `_record_case`): its invitations go in as
`action="invite", actor="system:jeremy"`, so they pass the same gate (an invitation a character may decline is
Jeremy's own harmless course).

## Tests

Before (fresh clone of 8762e12, the commit before this work, same file list: every test_cricket_*, test_jeremy_*,
test_investigation*, test_peq_*, the vessel tests, test_pub_manager_recovery, test_system_memory_conductor_wiring,
test_01_startup, test_crew_desk_wiring, test_peekaboo_play_frame, test_their_word, test_situation_reading, test_affect_v2,
test_eq_broker_and_presence): **618 passed, 7 skipped**.

After (this work, the same files plus the two new ones): **636 passed, 7 skipped**. The same 7 skip in both: browser
checks (no browser on this machine) and two that need the real affect engine folder. Nothing that passed before fails.

New:
- `tests/test_jeremy_reasoning_chapter.py` (14): the gate per class, a refused automatic try is never recorded, one try
  at a time and undo before the next, lean / ask / check first, pass up with everything tried, a close call asks and a
  critical one is not held up, a trail follows what led to what, each person's record in a vessel with its ladder, the
  manual's skip and tie, the chooser's rules (no telling feelings, no safety-check questions, jokes are jokes, asking is
  fine), the library seeded once and counted apart from results, held-out test kit cases never seeded, a library entry
  is a first guess not a result, Jeremy's protocols read from SystemMemory.
- `tests/test_jeremy_reasoning_live.py` (5), on `uvicorn main:app` with sign-in enforced and Jeremy's own wardrobe: the
  library is seeded at start and the log says so; an entry that did not help Sam is not offered to Sam again but still is
  to Tia, and Sam's miss is a claim in Jeremy's vessel; "How do I open the log?" makes the Cricket ask which of two
  entries, and "the second one" gets that entry; a failed mute is refused a next try (409, naming unmute_user) until it
  is recorded undone; a crash after a failed how-to is linked to it and For Jeremy shows what led to it.
- Also run on a real start against the repository's own data folder: the log shows the identity vessel, "Jeremy's
  starting library: 241 added" and the per-person record opened; `/api/cricket/jeremy/library` answered with the library
  counts.
- For Jeremy's new lines and the **It was undone** button were checked by loading `static/cricket_line.js` in jsdom
  against a real running server: the button showed on a failed mute, pressing it recorded the undo, and the card then
  said "Undone". That is not a real browser.

## Verified and not verified

- Verified (RAN): everything in the Tests section, on Linux.
- Not verified: a real browser (none here), Windows, a phone, a screen reader. No model is called anywhere in this
  chapter, so Ollama does not matter to it.
- Not built: picking a Pub Manager action on the For Jeremy page. The page records what a person typed; naming the
  action (so its undo is known) works through the API only (`action` on `/tried`).
- Not built: Josie's written examples and her saved conversations in the library (below).

## Decisions for Josie

1. **Where each person's record lives.** It is in Jeremy's own vessel (`jeremy.pubpartner`, keeper `jeremy_cricket`),
   not in Alex's book. Section 8 says Cricket data should not cross into Alex's PubPartner book without her say.
   Alex's book is the other choice, and it is hers.
2. **Her written examples** for the starting library were not found anywhere in the repository. Where are they?
3. **Her saved conversations, for her own Alex only.** Not read. What counts as a general lesson, and the threshold
   for letting one go up, are marked as hers to decide in section 8.
4. **The one chooser and the four older ones.** The Cricket's clarifying question and Jeremy's verify-or-ask use it.
   Not switched, so nothing she already tested changes: the calibration screen (a fixed interview in a set order, not a
   choice between possibilities), Alex in conversation (`select_probe` chooses an action to learn from, not a question),
   PEQ's follow-ups (things to watch for in the next lines, not questions asked) and CRE-EQ's planner (its scores are not
   probabilities, so the shared rule would change when it asks). Should they be switched?
5. **Alex's moves from the test kit** are in the library as fits and misses for each kind of moment, but Jeremy never
   offers them himself: nobody has said they are harmless and undoable. They are there for when Alex uses the library.
6. The test kit's held-out cases and the blind cases are never seeded, so the readers are not judged on answers the
   library has seen.

## Where things are

- New: `modules/question_chooser.py`, `modules/person_cases.py`, `modules/case_library.py`,
  `tests/test_jeremy_reasoning_chapter.py`, `tests/test_jeremy_reasoning_live.py`, this handoff.
- Changed: `modules/jeremy_cases.py`, `modules/cricket_line.py`, `modules/cricket_manual.py`, `modules/room_conductor.py`,
  `main.py`, `static/cricket_line.js`, `USER_MANUAL.md`, `TESTS_A_PERSON_RUNS.md`,
  `START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md` (updates under 9.3 and 9.4).
- Not committed: `data/pubpartner/vessels/jeremy.pubpartner` (made at each start, ignored by git) and
  `data/system/system_memory.db` (runtime data).

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*
