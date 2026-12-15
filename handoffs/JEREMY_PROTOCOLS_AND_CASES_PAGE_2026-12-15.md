# Jeremy's protocols and the Cases control (December 15, 2026)

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*

## What Josie asked, in her words

"Fix both", answering the two gaps found when she asked whether Jeremy is functional, wired and ready:

1. The automated check `tests/test_cricket_manual.py::test_every_entry_that_sends_a_person_to_a_page_names_controls_that_page_has`
   failed: a manual entry sent people to the Positions page for "Jeremy → Cases", which is not there.
2. A fresh start gave Jeremy no protocols: "Jeremy's starting library: 251 added ({'the user manual': 93, "Jeremy's
   protocols": 0, 'the test kit': 158})".

## 1. The Cases control

**Cause.** Codex commit ae1cbf1 renamed "For Jeremy" to "**Jeremy → Cases**" across the manual. That is a path (the
Jeremy button, then the Cases section in the panel it opens), and no page holds that literal text. Separately, the
"Automatic security" entry named it as a control on /positions, where Jeremy's case desk has never been: it lives in the
Jeremy panel of the Cricket, which is on the walking page and the host line (static/cricket_line.js,
section('cricketJeremy', 'Cases')); positions.html loads only reach_auth.js and positions.js.

**Fix, following her design (the case desk stays where she put it):**

- `modules/manual_map.py`: new `_holds(text, label)`. A label written as a path is found on a page when every step of
  it is. Both the page finder and the found check use it. "For Jeremy: Jeremy's intake" and "Cricket, Jeremy and the
  Memory library" now resolve to /walk with the control found.
- `static/cricket_show_me.js`: `find(label)` takes the last step of a path, then earlier steps, and lights the first one
  visible. With the Jeremy panel closed it lights the **Jeremy** button; open, it lights **Cases**.
- `USER_MANUAL.md`, "Automatic security: what the system notices on its own": the third place now says the cases are
  on the walking page or the host line, not on the Positions page. Marked with a Changed-by note.

## 2. Jeremy's protocols

**Where they were meant to come from.** Nothing in December ever called `SystemMemory.store_protocol`, though the
starting library (blueprint 9.3, "Jeremy's protocols") and the conductor's pre-session briefing both read them. The
source is The-Prime (commit ecf01ba, August 15, 2026), `governance_waiting_room.py`, `seed_default_protocols`: "GAP 4 —
Protocol seed: seed_default_protocols() populates SystemMemory on first boot so Jeremy can answer rule questions
immediately." December's `modules/governance_waiting_room.py` is a different, simpler line (April 18, 2026) without it.
Nothing was found in her blueprint, the pre-dec or Beyond-October storage repos that adds protocols beyond that seed.

**What was ported and what was not.** The-Prime's eight texts were checked against today's program and several no
longer match it, so they were not copied word for word:

| The-Prime topic | Today | Done |
|---|---|---|
| entry | door, contract, owner or moderator lets in | kept, worded from the manual |
| timeout | two system warnings first; tune-up needs none; Bring back | kept, worded from the manual |
| conduct | only a person kicks or bans; Pub Manager approves automatic holds | kept, worded from the manual |
| consent | Airlock consent choices; microphone consent box | kept, worded from the manual |
| session_roles | director, host, security manager, moderator | kept, worded from the manual |
| chat (waiting room chat kept apart) | false today: the waiting room does not silence chat or microphones yet | replaced by waiting_room_chat, which says so |
| proving_ground | no such course in this program | left out |
| avatar | no manual entry says it | left out |
| (new) warnings | Warnings from the system | added |
| (new) day_ban | Banning for a day | added |

Each protocol is sentences copied from the manual entry that holds the rule today; `tests/test_jeremy_protocols.py`
checks every one is still there. Her written examples were not invented: none were found, and the library still says
so.

**Wiring.** New `modules/jeremy_protocols.py` (`PROTOCOLS`, `seed_protocols`). `main.py` calls it right after
`SystemMemory.init()` at step 4, before the starting library at step 15. It adds a protocol only for a topic that has
none, so nothing is added twice and an owner's own protocol is kept. Nothing is deleted. Never fatal. No AI, no
network.

## 3. Jeremy answers from his protocols (second part, same day)

The first report said "Jeremy holds the protocols, but nothing in the program answers a rule question from them
yet." The coordinator session asked for that to be wired in, as part of her "Fix both". Done, with no model:

- `modules/jeremy_protocols.py`: `rule_question(words)` (a question about a rule, and which topic, by cue lists marked
  [C]), `rule_topic`, `held_rule(system_memory, topic)` (the protocol as it stands in his store, so an owner's own
  wording wins), `protocol_situation`/`protocol_course` (the same situation and course the starting library uses, so
  real results and the library's first guess line up), `answer_text`, `AUTO_SECURITY_TOPICS`. The conduct protocol
  gained the manual's sentence "Only the owner has it, until the owner gives it with Also give them…."
- **Cricket line** (`modules/cricket_line.py`, `jeremy_answers_rule`): for Help me and Ask for Jeremy, never a crash,
  and only when Jeremy Cricket would not send it to the host, security or the owner. For Help me the manual is still
  tried first. Jeremy answers as "Jeremy" with the rule word for word; the request counts as answered. A try goes into
  Jeremy's case memory (situation "protocol: <topic>", action "protocol", a new harmless course in JEREMY_COURSES) and
  the person's own book. Writing back marks it red and then sends it where Jeremy Cricket would have (for Ask for
  Jeremy, the intake); closing it themselves marks it green. A rule that failed a person is not given to them again.
  The report's answer has a new field, `rule`.
- **Intake and automatic security** (`main.py`, `_jeremy_rule_for`, called from `_jeremy_first_look`): the rule that
  applies is kept with the item's check note (seen under Jeremy → Cases); the host line names the rule. Automatic
  security's "burst" and "chat_flood" map to the warnings rule; sign-in guessing has no rule.
- **Conductor briefing** (`modules/room_conductor.py`): each room keeps the rule topics it loaded, shown under
  `rules_by_room` in `/api/internal/room-conductor/status`. Jeremy still never answers in a room (her design: he is
  not a chat bot).
- **Cadet reports: not changed.** A Cadet's questions are about which equipment choice to take (a shot, a camera),
  and no protocol covers that; the manual-then-host-line path stays as it was.
- Existing stores keep the protocol wording they were seeded with (only a topic with none is added). A store seeded
  from c1432a3 keeps the shorter conduct rule.

Checks for this part (Linux):

- New tests: tests/test_jeremy_protocols.py (now 25, including the matcher, the intake rule and the store's own
  wording) and tests/test_jeremy_protocols_live.py (real server: answer word for word, case try kept, write-back sends
  it to the intake with red, close gives green, appeal still to the owner, non-rule Ask for Jeremy still to the intake,
  no tracebacks). On the old code (c1432a3) the live test fails (no rule answer) and the unit file does not load.
- Related files after: test_cricket_manual, test_jeremy_queue_live, test_cricket_line_live, test_jeremy_reasoning_chapter,
  test_jeremy_cases with the two new files: 65 passed, 2 skipped.
- Real start, sign-in required, no model, no keys: "Who can ban someone?" to Jeremy got the conduct rule signed
  Jeremy; every room listed its eight rules; only Pete, RePete and Sir Purfluous loaded as bots; no tracebacks.
- Wider set after this part: see the end of this file.

**Not wired, noted only.** `modules/cricket_network.py:protocol_evidence` (reads protocols filtered by a permit) has no
caller outside its test. It was not part of this job and was left as it is.

## Checks

**Verified (Linux):**

- New and changed checks: tests/test_jeremy_protocols.py (6), tests/test_cricket_manual.py, tests/test_cricket_manual_live.py:
  21 passed, 1 skipped. On the old code, 3 of them fail (the path label, the automatic security entry, and the one that
  was already failing).
- Real start with sign-in required, no model, no keys: "Jeremy's protocols: 8 added, 0 already there"; "Jeremy's
  starting library: 259 added, 0 already there ({'the user manual': 93, "Jeremy's protocols": 8, 'the test kit': 158})";
  "Jeremy pre-session: 8 protocol(s) loaded" for all seven rooms; /api/cricket/place for "For Jeremy: Jeremy's intake"
  gives /walk with Jeremy → Cases found; only Pete, RePete and Sir Purfluous loaded as bots; no tracebacks.
- The wider Jeremy, Cricket, conductor, manual, case and partner tests, before and after: see the section below.

**Not tested:** Windows; Show me and the rule answer in a real browser. (When this part was first pushed, nothing
answered a rule question from the protocols; section 3 wires that in.)

## Wider tests, before and after

77 files whose names hold jeremy, cricket, conductor, manual, case, bot, system_memory, person, library or partner,
each run on its own (Linux).

- **After:** 766 passed, 9 failed, 8 skipped. The 9 are
  horizon_ref_pubpartner_repair4_continuity.py (1), test_pubpartner_connections.py (4) and
  test_pubpartner_menus_browser.py (4).
- **Before (the same three files and tests/test_cricket_manual.py on 5f5e606):** the same 9 fail, plus the Cases check
  in test_cricket_manual.py. So the 9 are not from this change; they are the PubPartner connection and menu pages, and
  were already failing.

**After section 3 (the same 77 files, each run on its own, Linux):** 786 passed, 9 failed, 8 skipped. The 20 more
passes are the new checks; the 9 failures are the same PubPartner connection, menu and repair4 tests that failed
before either part of this work.
