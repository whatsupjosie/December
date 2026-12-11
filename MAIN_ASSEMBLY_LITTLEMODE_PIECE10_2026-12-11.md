# Piece 10: littlemode_protocol checked against the live Little One; live wins (2026-12-11)

From handoffs/AUDIT_WHAT_THE_HOST_LOADS_2026-12-01.md ("NO code caller").
modules/littlemode_protocol.py ("LittleMode Protocol v2.0 ... Built for Josie", 577 lines,
blob below) had no caller, no test and no route.

## Live version
modules/alex_little_one/ (care_profile.py, care_routines.py, about 1,980 lines) with
modules/care_eq.py, behind ENABLE_ALEX_LITTLE_ONE (main.py, modules/session_runtime.py).

## Feature by feature
- Exit word: v2.0 exits on "parachute" only after it is said 3 times within 60 seconds,
  calmly (emotional intensity 0.4 or less), and otherwise answers "The baby is testing" or
  "Let's breathe first". The live code ends care mode at once on "parachute"
  (care_eq.py, checked before anything else) and on stop, pause, "big mode now" and
  "blanket off" (care_routines.py). docs/EQ_BUILD_PLAN_2026-12-02.md records the
  immediate exits as "built as the owner asked" (2026-12-02), newer than v2.0.
  Kept: the live immediate exit. Not carried: the 3-times rule (owner list).
- Variety: v2.0 avoids repeating recent lines; live rule "A routine is not repeated while
  alternatives remain" (care_routines.py) with outcome weighting. Live covers it.
- Distress reading: v2.0 counts swearing, coherence and intensity into three levels;
  live estimate_bid reads caps, stretched sounds, strain, fuss, laughter, sleepiness,
  repetition and energy against recent turns, with confidence caps. Live is fuller.
- Personal sensory preferences: v2.0 hard-codes her own care preferences in code. The live
  design keeps preferences in her care profile (runtime data, not code). Not carried
  into code: personal details stay out of public code; owner list.
- Winner: modules/alex_little_one with care_eq.py. Nothing carried as code.

## Tests and host
- Before the move: tests/alex_little_one, tests/test_alex_little_one_disabled.py,
  tests/test_public_baby_role.py: 129 passed, 2 skipped. After the move: 129 passed, 2 skipped (same command).
- Real launcher after the move, with ENABLE_ALEX_LITTLE_ONE=1 (port 8158): health 200,
  0 tracebacks, no import errors.

## Moved here
- modules/littlemode_protocol.py (5fbf1f28390503001741fc10eda58f78530235f8)
