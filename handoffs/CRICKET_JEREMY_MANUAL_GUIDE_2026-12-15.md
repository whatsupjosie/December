# Cricket and Jeremy: the manual brought up to date, and one working guide (December 15, 2026)

Written by Claude Opus 5.5 (AI, Anthropic), main-assembly. Follows `handoffs/JEREMY_REASONING_CHAPTER_2026-12-15.md`.

## What the user asked

Her words, December 15, 2026 (two messages, the first cut off):
"Update the user manual with all pertinent information concerning"
"Jeremy what the user might need to know to troubleshoot situations and the use and operation of the crickets and cricket network troubleshooting them fixing them and using them optimally"

## What was done

1. **A new entry at the end of USER_MANUAL.md:** "Crickets, the Cricket network and Jeremy: a working guide". It covers who does
   what, which parts use an AI model, how a request travels, how to use them well (everyone, the desk, the owner in For
   Jeremy, directors with Cadets), the start-up lines that show each part is running, the owner's addresses for checking,
   where everything is kept in the saved-work folder, a fix list by symptom, and what is not built yet. It points to the
   detailed entries by their titles instead of repeating them.
2. **Corrections to entries that no longer matched the program** (each has a signed "Changed" line):
   - "Sending a private request": **Ask for Jeremy** said Jeremy could not receive messages. He can since December 13;
     it lands in For Jeremy unless Jeremy Cricket reads it as someone else's.
   - "Your Cricket answers how do I": now says the Cricket asks which entry when two fit equally well, and does not offer
     a person again an entry that didn't get them there.
   - "For Jeremy: Jeremy's intake": one try at a time, **It was undone**, and the line that says what to do now.
   - "Jeremy's case memory": how the starting library moves the first guess (half weight, never counted as results), and
     that Pub Manager's rules decide who may make a try.
   - "Jeremy's conductor offers": the status lists are under `stats` (the entry said they were at the top).
   - "How Jeremy decides": the lean-on rule said "worked three or more times"; the program needs three known results of
     any kind (`LEAN_ON = 3` in `modules/jeremy_cases.py`, `check()`). Wording now matches the code.
3. **One code fix found while checking:** For Jeremy showed a request as "Asked for jeremy", because the line was made with
   Python's `capitalize()`, which lowers every letter after the first. `modules/cricket_line.py` now has
   `intake_summary(kind, why)`, which raises only the first letter. Test: `test_intake_summary_keeps_jeremys_name` in
   `tests/test_jeremy_reasoning_chapter.py`. It failed on the old code and passes on the new.

## Her decision on where each person's record lives

Asked in the reasoning chapter (Jeremy's vessel or Alex's book). Her answer, December 15, 2026: "put it with the other Jeremy
files. That makes sense." It already is: `main.py` makes `PersonCases` over Jeremy's vessel
(`pubpartner/vessels/jeremy.pubpartner`). Nothing was moved.

How memory is set up, as told to her: each keeper has its own store (Alex's vessel, Jeremy's vessel, the characters'
memory bank in `memory/pubcast_memory.db`, Jeremy's case memory in `system/system_memory.db`). Inside a store every record
says which person it is about, so one person's records can be pulled out of that store. There is no file per person, and
no one page that searches every store for one person. The memory map (`/api/pubpartner/memory`, owner) says which stores
exist and whether they read; `/api/memory/<character>/search` searches one character's memories (owner and staff).

## Found, not changed (for the user to decide)

- **Jeremy's voice uses Ollama only.** `modules/bots.py` `_call_ollama` goes through `llm_orchestrator` (which uses
  Ollama) and then straight to `OLLAMA_HOST`. The model that START_GEMMA_WINDOWS.bat runs (llama-server, reached through
  `PUBCAST_LOCAL_MODEL_URL`) is never used for him. So on a laptop started with the Gemma file and no Ollama, Jeremy speaks
  canned offline lines. Read in the code, not tested on Windows. The guide says so plainly. Pointing Jeremy at the built-in
  model would be a change to how characters reach models, so it was not made without her word.
- The fallback line in `went_to("jeremy", …)` still says "Until he can receive it". It is only shown when Jeremy's intake is
  not running, where it is true, so it was left.

## Verified, and how

- On a real running PubCast (uvicorn main:app, sign-in required, Linux, temporary data folder with Jeremy's wardrobe and
  bot file copied in, Ollama pointed at a dead port): the five start-up lines the guide lists; a guest's Ask for Jeremy
  landing in For Jeremy as "Jeremy Cricket's reading: it is about the characters, their memory or the system"; "How do
  I open the log?" asked back with the two entries and "the second one" answered from "The security log"; "How do I
  freeze someone?" answered from "Freezing someone"; E-Pete's critical "twin engine health" item waiting at start with no
  camera renderer; `/api/cricket/jeremy`, `/api/cricket/jeremy/library` and `/api/internal/room-conductor/status`
  answering the owner (the conductor lists under `stats`); a guest refused the intake.
- Every file path in "Where everything is kept" was seen in that data folder, and the security log table (`audit_log`) is
  in `governance/governance.db` (`modules/governance.py`).
- Tests: see the end of this file.

## Not verified

- Nothing was pressed in a real browser (none can be installed here; the For Jeremy buttons were checked with jsdom in the
  previous job). Nothing on Windows, a phone or a screen reader. The Windows-style paths (`crickets\roster.db`) are the
  same files as on Linux, written with Windows separators because she runs Windows.

## Tests

- Before (718be86, same file list as the reasoning chapter's): 636 passed, 7 skipped.
- After (this commit, same files plus the reasoning chapter's two test files): 638 passed, 7 skipped, the same skips
  (browser tests and ALEX_ENGINE_DIR). One of the two extra passes is the new summary test; the other was not traced.
  The Cricket, Jeremy and manual test files alone: 196 passed, 4 skipped.
