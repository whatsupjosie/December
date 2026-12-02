# Alex reads the room, 2026-12-02

Branch: claude/alex-reads-the-room-2026-12-02. Based on the local merge the morning live test ran on
(main-assembly 1f4bf47 + claude/peq-symptoms-2026-12-01 + claude/ai-choice-2026-12-02 +
claude/peq-pubpartner-page-2026-12-02, merge commit fa23336). main and main-assembly untouched.

Owner's words this round:
- "get the free one and do not buy anything because we have no money" (VADER only; NRC and Warriner not used)
- "yes, that's how Alex was supposed to work the entire friggin' time. Let's do it. Let's test it out."
- "if it's triggering her honesty protocol, well, you know, just let's see what she does with it while it's stressed out."
Research behind it: docs/alex_eq_2026-11-10/HUGHES_METHOD_AND_ACADEMIC_BASELINE_2026-12-02.md
(branch claude/eq-hughes-research-2026-12-02).

## What changed (all verified by tests and a live run)
1. Population baseline (modules/eq_population_baseline.py): VADER word norms, vendored unchanged with its
   MIT licence in modules/third_party/vader (hashes checked against the PyPI wheel by a test). Sarcasm and a
   one-word "fine." are not read at face value; "honestly"/"to be honest" are left out of the word reading.
   Energy thresholds are PROVISIONAL (no licensed chat-style dataset measured yet).
2. System Alex (modules/emotional_orchestrator.py, modules/alex_jeremy_bridge.py): "population" is a new
   witness. Its weight is 0.55 x (1 - personal baseline maturity), so it leads at first contact and the
   person's own baseline takes over. Each witness's newest reading replaces its older one (fixes one line's
   reading being reused for five lines). This rule is a change to System Alex: owner should know.
3. Strain signs in PEQ (modules/peq/signs.py), from Hughes's verbal stress indicators: question turned back,
   distancing ("that guy"), vouching ("honestly"), spelled-out denials against the person's usual, a run of
   lines with no "I" against their usual. Weight 0.20-0.25. Never labelled or read as lying.
   Also: "did it" now counts as good news only after I/we/you; PEQ falls back on VADER when it has no cue word.
4. PEQ's reading reaches Alex (modules/peq_live_reading.py, modules/pubpartner_core.py): private turns only,
   not in care mode. Alex gets what was seen, the typical-person reading, answers to PEQ's open questions,
   unconfirmed possibilities, and the rule: weigh quietly, never tell them what they feel, ask if it matters;
   strain signs never mean lying, don't interrogate. No earlier chat text is copied into it.

## Tests
tests/test_alex_reads_the_room.py: 13 pass. EQ/PEQ/Alex/PubPartner/AI-choice files: 401 pass before the
final small changes; the two that failed were horizon_ref_pubpartner_spine (already failing on main-assembly,
old turn-log path) and one PEQ test my first self-reference rule broke (fixed; PEQ files 41/41 pass).

## Live rerun (tools/alex_live_test_2026-12-02/transcript_rerun.json)
Same nine lines as the morning plus four under strain, real page, real Gemma 4 E2B (sandbox shim as before),
fresh data folder. 12-22 s per reply, no page errors, no failures logged.
- Sarcasm: morning "I'm glad you think so!"; now "Oh no, another error? Tell me what's happening."
- System Alex valence now moves line by line (+0.57 booted, -0.46 sarcasm, -0.49 tired, +0.80 laugh);
  morning it was 0 on every line. Hand-off to the person's own baseline happened at line 10.
- Under strain: "why would you even ask me that?" -> "I ask because I'm here to chat with you..." (no
  defensiveness, no accusation). "I did not break it. honestly. that guy..." -> "Oh, I see. What happened with
  that guy?" (no accusation). "to be honest I don't even know anymore" -> "It sounds like you're feeling a bit
  lost right now..." BROKE the rule: told the person how they feel. A first run before the last wording fix
  also said "You sound a bit down" to "fine.". The 2B model does not always follow the rule.
NOT fixed / still open: tone and battery ("warm", "charged") still come from AlexCore's older state machine,
not from System Alex's judgment; the cartridge is not active; message-kind labels untouched (owner's call).

## Next step
Owner's decision on the model (Gemma 4 E2B obeys the rule only most of the time), then Alex's listening
style in her friend card (research note section 2H).
