# Handoff: PEQ reads signs in the whole line and follows up (2026-12-01)

Branch: claude/peq-symptoms-2026-12-01, built on claude/peq-observer-2026-12-01 (the watcher). Nothing merged. main untouched.

## Why

Owner's words this session: even without a language model the systems should "read these lines and then detect symptoms and then label symptoms and then... put that forward as something to potentially pursue and investigate. In the background, as you put together the fucking EQ scores." Her original PEQ design (donor docs, parts-assembly: PEQ_ARCHITECTURE.md, README_PEQ.md, HANDOFF_CRE-EQ_v0.1.md) is: observations -> baseline deviations -> competing hypotheses -> pick the test that best tells them apart -> see what the test showed -> rerun the determination. A suspected lie, sarcasm or contradiction is a trigger to investigate, not a verdict.

What was found before this change (VERIFIED by reading code and running it): the extractor measured only word count, capitals, !/? and repeated words; PEQ State's text reading was a keyword list; the engine could plan a follow-up test but nothing ever ran one (the broker called PEQ with no tests), and the broker's output wall passes no hypotheses or labels out.

## What changed

- NEW modules/peq/signs.py: 21 named signs read from the whole line and the person's recent lines, each with a plain label, what was seen (no chat text), a strength, how it points at each state, and, where the line is ambiguous, a follow-up question. 11 are measured and not word lists: high_activation (shouting against the person's own usual, !/? bursts, stretched letters), much_shorter/longer_than_usual, trailing_off, question_flood, lines_shrinking/swelling (the last several lines), stopped_finishing_lines, emoji_dropped, repeating_themselves, rush_of_short_lines (how many lines arrived within 20 seconds; never turned into typing speed). 10 are word lists: good_outcome_language, blocked_goal_language, laughter_marker, disbelief, dismissal, hedging, worry_language, tiredness_language, low_hope_language, incongruity (stock sarcasm). Cues are not counted when negated right next to them.
- modules/peq/state.py: PEQ State now weighs the signs as evidence next to everything it already weighed (two small edits). A sign is filed as individual-baseline evidence only when it was actually measured against this person's usual.
- modules/peq_broker.py: PEQObservation has a tests field; the broker turns each answer into a discriminating test PEQ weighs, dropping malformed ones. The output wall is unchanged (still no hypotheses or labels leave PEQ).
- modules/peq_observer.py: PEQ's private notes now record, per line, the signs seen, the questions it opened, the ones later lines answered, and the ones that expired after three lines unanswered. Open questions are saved and survive a restart. The next lines of the same person answer them: "is the energy good news or a blocked goal" (valence_next), "is the pull-back passing or lasting" (length_returns), "sarcasm or meant" (clarified). An answer goes to PEQ as a test and the reading is rerun. Notes hold labels and measurements, never the chat text.
- tests/test_peq_signs.py (22 tests) and tests/test_peq_observer.py (the host-boot test now runs in its own process, because a host only starts up once per process).
- tools/audit_2026-12-01/peq_state_demo.py (earlier) and tools/audit_2026-12-01/peq_sign_battery.py (new): the lines below run through the real engine.

## Measured on the real engine (PEQ State, leading state and its confidence; "none" = no usual yet, "calm" = a quiet person's usual)

| line | before | after (none / calm) |
|---|---|---|
| OH MY GOD it worked!!! | neutral 35% / neutral 48% | excitement 60% / 63% |
| keep grinning at my screen | neutral | excitement 52% / 52% |
| so happy, it worked | excitement 52% | excitement 80% / 73% |
| ugh. fine. whatever | neutral 76% | frustration 48% / 51% |
| oh great, another error | not measured | frustration 55% / 60% (read as excitement without a usual before the sarcasm and error cues) |
| i'm so tired of this, nothing works | not measured | fatigue 73% |
| what if it breaks again and I lose it all | not measured | anxiety 49% |
| lol that was hilarious / thanks, that helped a lot | not measured | excitement 48% / 56% |
| fine. / ok / everything is fine / I guess maybe it's fine, I'm not sure | not measured | neutral (51% to 76%). Honestly ambiguous; a question is opened and later lines answer it |

## Tests

- tests/test_peq_signs.py + tests/test_peq_observer.py: 34 passed.
- All EQ/PEQ/affect/VDI/PubPartner-chat suites together: 248 passed, 1 skipped (llama-cpp-python not installed; same skip as before).
- NOT run: the full repo suite; Windows; a real AI provider; a live browser session; a real conversation over days.

## What is still wrong (read this)

- The strengths and directions in signs.py are my first-draft weights. They are rules, not calibrated numbers, and they are the owner's to review. Nothing here learns yet.
- Word lists still carry half of the signs, and a list can be fooled ("finally" can be exasperation). The measured signs do not depend on words but are weaker.
- PEQ has no calm-positive state, so "thanks, that helped a lot" reads as excitement.
- A reader that understands a sentence (a language model) is still not built. The owner is not on her laptop and is not using Gemma; the plan is to use whichever provider the host is configured with, with the rules as the fallback. Not started.
- Typing speed, pauses, deletions, voice and face are not in the saved chat and are not faked. "Time between lines" is deliberately not turned into typing speed (the EQ recorder's rule).
- PEQ's word-count comparison is still dead (feature is named message_word_count, the baseline field is avg_message_words). Not changed.
- "fine" is still on PEQ's neutral keyword list. The new dismissal sign outweighs it in "ugh. fine. whatever" but a lone "fine." still reads neutral. Owner's call.
- The care scale and the clinical pattern registry came with the donor code and are untouched.
- Earlier chat message said 17 signs; the real count is 21 (11 measured, 10 word lists).

## Next steps

1. Owner reviews the sign list and weights in modules/peq/signs.py (each one is a few lines).
2. Decide the sentence reader (provider-agnostic) and whether "fine" stays neutral.
3. Watch General Chat too.
