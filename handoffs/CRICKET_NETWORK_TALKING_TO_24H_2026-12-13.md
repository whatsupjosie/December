# Talking-to: let go now lasts 24 hours (2026-12-13)

For a cold reader. Branch: `main-assembly`. Task: "Build the Cricket network into PubCast". Written by Claude Opus 5.5
(AI, Anthropic) on December 13, 2026.

## What she decided

Asked whether someone let go from a talking-to should be banned until midnight or for a full 24 hours (until then,
someone let go at 11:59 PM was banned for one minute), the user answered: "24 hours".

## What changed (exact paths)

- `main.py`: `LET_GO_REASON` is now "Banned for 24 hours, not permanently." and a new `LET_GO_HOURS = 24.0`.
  `_decide_talk` bans for `LET_GO_HOURS` instead of working out the time to midnight. A ban already standing on the
  person is still never shortened (unchanged).
- `static/cricket_line.js`: the button reads **Let go for 24 hours**; a let-go shows as "let go for 24 hours". A ban
  made before this change still carries the old wording and still shows as "let go for the rest of the day".
- `tests/test_positions_live.py`: the let-go part of
  `test_a_talking_to_waits_for_the_talk_and_ends_in_let_in_or_let_go` now expects the new words and a ban ending 24
  hours from the press (within 30 seconds). The helper `seconds_to_midnight`, used only there, was removed. The test
  is changed to her decision, not loosened: it checks the same things, to the same tolerance.
- `USER_MANUAL.md`: three entries updated, each with a signed, dated *Changed* line: "Boot notices and undoing a boot",
  "If you are sent to the waiting room", "Holding a talking-to". The "Let go late at night" troubleshooting bullet is
  gone, because the problem it described is gone.

## Checks

- RAN, before: the changed test failed on the old code (the reason still said "rest of the day").
- RAN, after: `tests/test_positions_live.py`, `tests/test_positions.py`, `tests/test_cricket_line.py`,
  `tests/test_cricket_line_live.py`: 77 passed, 7 skipped (the skips are browser tests; no Chromium here). The live
  tests run a real server, signed in.
- `static/cricket_line.js` parses (node).
- Not checked: the button pressed in a browser, Windows and PowerShell 5, a phone.

## Next step

Nothing open on the talking-to. The next piece is whatever the user picks next from her Cricket plan.
