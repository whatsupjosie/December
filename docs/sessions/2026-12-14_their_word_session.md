# Session: their word stands (piece 39)

Claude Opus 5.5 (AI, Anthropic), December 14, 2026. Session https://claude.ai/code/session_013UWB25c4zYWPhRYxK66uYW.

Labels: RAN = run and seen. READ = opened and read. GUESS = reasoning, not checked.

## What was asked

The owner's decision on when Alex may question what a person says about themselves, given over five messages on December 14. Her words are quoted in full in the archive record `MAIN_ASSEMBLY_THEIR_WORD_PIECE39_2026-12-14.md`. In short: their word stands; at most one gentle check-in when it is serious and the reading is well above even odds; once more an open door if the same answer comes and the reading holds; a third time, only if needed, explaining from their own words ("tell me if I'm misunderstanding, but you said this, this, and this, and I'm a little worried ... I'm here if you do, or I'll drop it"); walking on or "drop it" closes it for good; write down when a step was wrong and learn from it; resources in full when asked, never unasked; never suggest they may hurt themselves, aren't safe or need to call someone, because that is the 5150 accusation.

She then said she is done with this subject. Don't raise it with her again; put anything further in the records.

## What was done

See the manual entry "When Alex takes someone at their word, and the one time it may gently check in" and the archive record. Code: `modules/situation_reading.py`, `modules/emotional_orchestrator.py`, `modules/alex_core.py` (the reader's state is now saved; it never was), `tests/test_their_word.py`.

## Found on the way

- RAN: the first version could never check in, because the "says fine" window closed before the two quiet turns had passed. It got its own three-turn window.
- RAN: the 600-character card cut the "never mention" line off. Lines are now dropped in a fixed order and the steps, resources and the "do not" line are protected; the worst case is under 600.
- READ: nothing saved the situation reader's state on the real host, so lessons were lost on restart. Fixed in `alex_core.py`.

## Not checked

A real form-filling model, a real reply model, a browser, Windows or PowerShell 5.

## Review, the same day (the owner asked: "double check it")

Found and fixed:

- RAN: `check_reply` had no caller outside the tests, so nothing checked what the model wrote. The same patterns now run on every reply in `modules/pubpartner_voice.py` through `modules/alex_reply_check.py` (`remove_accusing_sentences`), the way the "what they feel" check already did. Judgment calls, written in the code: left alone when they asked for resources; hint sentences left alone when the person raised it themselves in that message (threats, holds and "crazy" never); only sentences said to the person ("you", "your"), so 2i's story talk is untouched. Real host: the stand-in model's "I hear you. Are you safe right now? I'm here." reached the person as "I hear you. I'm here."
- RAN: a check-in waiting for the reading to hold never closed if the person moved on. Saved across restarts, it held back Alex's ordinary offer on unrelated matters 60 days later. It now lapses (other matter, faded, six replies or six hours) and is closed for good with no mark against them.
- RAN: patterns that flagged everyday sentences ("Have you held the baby yet?", "you have committed to the plan", "do you have a plan for the weekend", "thinking about ending the chapter", "did you go to the hospital", "I don't believe it, that's brilliant") were narrowed; each has a test, and the real cases still match.
- The manual entry overstated the reply check; corrected with a signed line.
