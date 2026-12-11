# Piece 16: character_engine checked against the live room conductor and profiles; live wins (2026-12-11)

modules/character_engine.py (dated 2026-03-24) had no caller in main-assembly; only tests imported
it. The audit of 2026-12-01 listed it under "named inside bots.py, status unknown"; bots.py names
the offline runtimes (pete_character_runtime, sir_purfluous_runtime, repete_runtime), which load on
use and stay. character_engine is not among them.

## Each part against what runs
- SpeakingSlotEnforcer (one bot at a time, minimum gap): the live modules/room_conductor.py does
  this with request_speaking_slot / release_speaking_slot, started by main.py step 12.
- ThoughtLogger: wrote every full prompt and reply into a plain SQLite file (thought_log.db).
  Prompts now carry the user's personal memory block (piece 2b), which her rule keeps out of every
  log, so it is not carried. The live llm_orchestrator already keeps call counts and latency.
- PROMPT_TEMPLATES / get_prompt_template: older character prompts. The live ones are
  data/bots/*.json and modules/character_profiles.py (Pete's look there: "short pink bobbed hair,
  blue-gray eyes, black leather jacket"). The old Pete text, Purfluous and Jeremy templates are kept
  here as they were. Sir Purfluous's canon test moved with the function; his live canon stays tested
  in tests/test_purfluous_ai_wiring.py (system prompt, monologues, borrowed lines, offline note).
- NudgeCalibration / NUDGE_CALIBRATIONS: per show mode Jeremy nudge curves. The same numbers
  (cooldown and threshold per mode) are already in the live modules/mode_resolver.py.
- BotTestHarness: a test helper with no runner.

## Finding (not changed here)
mode_resolver's nudge_cooldown and nudge_threshold have no reader: Jeremy (room_conductor) nudges
the same on air as in rehearsal (90 s between nudges, necessity 0.65). room_conductor's necessity
uses its own weighted scale, so the mode numbers can't be dropped in without retuning on a real
show. Listed for the owner.

## Tests
- tests/test_pubcast.py + test_purfluous_ai_wiring.py + test_purfluous_cue_cards.py +
  test_00_integrity.py: 180 passed before; 173 passed after (the 7 tests that only exercised
  character_engine left: TestCharacterEngine's 4 and the 3 template cases).
- Real launcher after the move (port 8162): health 200, 0 tracebacks, no import errors.

## Moved here
- modules/character_engine.py (bb1ed4b555cf67644a7dabcfe26e3d40e064b69c)
- main-assembly-previous-versions/2026-12-11/tests/test_pubcast.py.before-piece16 and
  test_purfluous_ai_wiring.py.before-piece16 (the test files before the 7 tests left).
