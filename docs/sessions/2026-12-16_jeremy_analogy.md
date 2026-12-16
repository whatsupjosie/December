# Jeremy's brain: learning from alike matters (2026-12-16)

Claude Opus 5.5 (AI, Anthropic), December 16, 2026, main-assembly. The session record; the engineering detail is in
handoffs/JEREMY_ANALOGY_2026-12-16.md.

## The conversation

- Earlier the same session: the November 9 Blackbox handoff zip was checked against December
  (docs/sessions/2026-12-16_blackbox_handoff_zip_check.md).
- Josie: "Lets.fpcia on jeremys brain" (read as "Let's focus on Jeremy's brain").
- Claude read the blueprint (sections 2, 3, 6.3, 7, 9.3 to 9.8, 10, 12), the December 14 and 15 Jeremy handoffs and
  `modules/jeremy_cases.py`, then told her (sent as a message, in full):
  - Built and wired: his case memory, the starting library, verify-or-ask, Pub Manager's gate on tries, trails, the
    one question chooser, the not-a-chatbot cleanup.
  - The gap at his core: her design says "logicking its way through accurate examples" and recall is "a proximity
    search, not just a word search, like a series of Venn diagrams", and the blueprint says a case takes the shape of
    her stepping stones. What was built: a new problem learned from a past one only if half the words were the same,
    every match counted the same, and cases had no who/what/where/how.
  - What Claude would build: the stepping-stone shape for every case, the stones' proximity recall reused, closer
    cases counting more, a course that failed in the same situation never put first, tested before and after on the
    real server, no model. "Starting now."
- She did not reply before the work was done.

## What happened

- Measured the old matching on the real starting library first (see the handoff, "What was wrong").
- Built `modules/case_shape.py` and wired it into Jeremy's case memory, his first look at each intake item, For
  Jeremy and the tried route.
- Calibrated on the real library; three rules were added on the way: Alex's moments read by their parts (opposite
  loads matched 75% before), "take" dropped from the equipment list ("Take me there" is not a recording take), and
  when what or how shares nothing the two are not alike enough to learn from.
- Found while building: an intake item raised again keeps only its newest summary, so the case was made to follow the
  newest account.
- Found while testing: the library page's per-row alike search took 28.4 s on a 3,000-case store; the page now counts
  each matter by itself (0.1 s), and alike matters are weighed on the item.
- The live test uses the real E-Pete's own report instead of a planted one, after the first version raced it.
- Tests: before 635 passed, 3 skipped; after 651 passed, 3 skipped; 27 more server and browser files 145 passed, 24
  skipped, 1 flaky failure older than this work (the avatar foundry save test).

## Next

The same shape for each person's record in Jeremy's vessel (`modules/person_cases.py`), then confidence bands. Or
Josie's choice of the next piece of Jeremy's brain.

*Claude Opus 5.5 (AI, Anthropic), December 16, 2026.*
