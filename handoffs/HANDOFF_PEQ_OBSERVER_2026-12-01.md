# Handoff: PEQ now watches the chat (2026-12-01)

Branch: claude/peq-observer-2026-12-01, built on origin/main-assembly at cacba21. Nothing pushed. main untouched.

## Why

Owner's words this session: everything that runs off the chat "should be able to just observe the chat", go back in it, read it live, and keep its own notes and tasks for its role. PEQ was being handed chat by one hook on the hub's chat callback, and it was handed only the person's id, the text and the room. Alex (PubPartner) chats never reached it. PEQ's own design (parts-assembly, peq_v0_1_backbreaker_hardened/peq_claim_work/PEQ_ARCHITECTURE.md) weighs seven kinds of evidence, including the person's own usual and their recent history. Five of the seven were empty in the live path.

## What changed (all VERIFIED by running tests, see the end)

- NEW modules/peq_observer.py: PEQ's watcher. Reads the chat the system already saves (data/logs/<room>.jsonl and data/pub_partner_chat/*.jsonl), read-only. On start it goes back through the last lines of each file to build history and each person's usual WITHOUT assessing them again. Then it follows new lines. For each new line from a person it gives PEQ the line, the person's earlier lines, and the person's usual. Characters, system lines and assistant lines are never read as a person. Keeps its own notes per person under data/peq/people/<hash>/ (state.json = their usual; notes.jsonl = PEQSignal summary only, no chat text).
- modules/peq_broker.py: PEQObservation has a new baseline field; the broker passes it to PEQ as cre_eq Baseline (unknown keys and non-finite numbers dropped). Before this, nothing could carry a baseline into PEQ at all.
- modules/peq_integration.py: observer_enabled(), start_observer().
- main.py: starts the watcher instead of wrapping hub.on_chat_callback; stops it at shutdown. PUBCAST_PEQ_OBSERVER=off puts the older hook back. PUBCAST_PEQ=off still turns PEQ off.
- modules/pub_partner_chat.py: the user's line in the PubPartner history now also records user_id, so Alex chat and room chat are one person. Older lines without it are kept under the file name and are NOT merged with the room identity.
- NEW tests/test_peq_observer.py (12 tests).

## What was NOT changed, and what is still wrong (read this)

- PEQ still cannot understand a sentence. Run on the real engine: "OH MY GOD it worked!!!" reads neutral at 35 percent with no usual and neutral at 48 percent with a calm person's usual (excitement and frustration tied behind it). "keep grinning at my screen" still reads neutral. The usual now adds real evidence (a test proves the individual-baseline evidence appears with a usual and is absent without) but PEQ spreads arousal evenly over excitement, frustration, anger and anxiety, and nothing in PEQ reads "it worked" as good news. This needs a reader that understands the sentence. The planned Gemma 4 E2B reader was NOT tested: this workspace has no model file.
- "ugh. fine. whatever" reads neutral at 76 percent. The word "fine" is on PEQ's neutral keyword list (peq/state.py KEYWORDS). That contradicts the design principle that people are unreliable narrators of themselves. Not changed: your design, your call.
- PEQ's word-count comparison is dead: the extractor labels it message_word_count but the Baseline field is avg_message_words, so the lookup finds nothing (cre_eq/engine.py _baseline_value). The observer sends avg_message_words anyway; it has no effect today. Not fixed, because it would add weights nobody chose.
- No typing speed, voice or face reach PEQ. The saved chat has no keystroke data, and the EQ recorder's own rule is never to derive typing speed from message gaps. Missing stays missing.
- The care scale (AMBIENT, ATTENTIVE, CARE, TOTAL_CARE_MANDATE) and the trauma/psychosis registry came with the donor code. Not touched. peq_enrich only whispers softer tone and no hotline text, but whether the scale stays is hers.
- General Chat (conversation_archive) is not watched yet. Only room chat and PubPartner chat are.
- The hub's callback no longer feeds PEQ when the watcher is on. The bots' whisper (peq_enrich) still reads PEQ's latest signal as before.
- Latency: the watcher polls once a second, so PEQ's signal can be about a second behind the line.

## Tests (run on a copy in the sandbox, Python 3.13)

- tests/test_peq_observer.py: 12 passed, including a boot of the real host in which a line saved to a room log reaches PEQ with nothing delivering it, and the watcher stops cleanly.
- Run together with test_peq_and_affect_v2_on, test_eq_broker_and_presence, test_eq_observation, test_emotional_orchestrator, test_care_eq_integration: 126 passed.
- test_pub_partner_chat, test_vdi_chat_input, test_blackbox_chat_replay: 39 passed.
- NOT run: the full suite, Windows, a real model, a live browser session.

## Next steps

1. Owner decides whether "fine" stays a neutral word, and how PEQ should read a whole sentence (Gemma reader on her laptop vs something else).
2. Watch General Chat too.
3. Fix or drop the dead word-count comparison, with her say-so on weights.
