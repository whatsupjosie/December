# Jeremy is not a chat bot (December 15, 2026)

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*

## What Josie asked, in her words

- "Why the fuck does Jeremy need Olama? He doesn't talk to anybody. He's a systems bot."
- "Don't fucking turn auto replies off. Delete the fucking section because it shouldn't fucking exist. He's not a chatbot. He talks to the system."
- "And find out what other fucking communications are wired through there like some idiot put. Is Jeremy now completely broken? Is he now completely disabled? Can he communicate with anybody since you fucking retards thought the main brain of the fucking system was a fucking chatbot?"
- "So stop asking me about it and fucking fix it!"

## The answer to her questions

Jeremy was not broken or disabled. Every path he uses to talk to the system ran without a model before this change and
still does. What was wrong was an extra layer: since at least the November snapshot, `data/bots/jeremy.json` also made
him a room chat bot (auto reply on, five rooms, a chatty persona). Commit 8762e12 (mine, earlier today) only moved that
file from paid Anthropic to Ollama Gemma; it should have been deleted. It now is.

## Every communication path through Jeremy

### Systems paths, kept (none needs a model)

| Path | Where |
|---|---|
| Room conductor: watching rooms, turn offers, reflections, starters (actor `system:jeremy`) | modules/room_conductor.py |
| Context Jeremy composes for a character's own model | modules/bubble_stack.py (build_ai_context, `jeremy_prompt`) |
| Jeremy Cricket sorting requests into For Jeremy | modules/jeremy_queue.py, modules/cricket_line.py (jeremy_cricket_reads) |
| Host line notices (knocks, "something is waiting"), author Jeremy | hub.post_system_message on HOST_LINE |
| Case memory, starting library, system memory | modules/jeremy_cases.py, system memory |
| CricketKeeper memory | modules/jeremy_cricket.py |
| Vessel: identity and each person's own record | modules/jeremy_vessel.py, PersonCases in main.py |
| Whisper to Alex through the bridge, into Alex's prompt and PubPartner packets | modules/alex_jeremy_bridge.py, pubpartner_core.py, pub_partner_chat.py, affect_context_engine.py |
| "Jeremy guidance" in the local prompt; "direction" in the PubPartner provider | modules/smollm_prompt.py:91, pubpartner_provider |
| PEQ broker readings to Jeremy | modules/peq_integration.py:491 (subscribe_jeremy) |
| Governance counts jeremy as an AI actor (limits his authority) | modules/governance_routes.py:82 |
| Pub Manager requests default to requested_by "jeremy" | modules/pub_manager_authority.py:464 |
| Session resurrector primes him at start | modules/session_resurrector.py:285 |
| Memory ingestor's cricket registry; universal memory bank "jeremy" | main.py |

### Chat and model paths, removed

| Path | What was done |
|---|---|
| `data/bots/jeremy.json` room chat (auto reply, 5 rooms, Ollama Gemma) | Deleted with git rm on her order |
| BotManager loading or registering a bot named jeremy | `NOT_CHAT_BOTS` in modules/bots.py: skipped at load (logged, file left on disk), refused at register (400), refused at model call |
| Adding Jeremy's identity to his model calls (`wear_identity`) | Removed; `keep_jeremy_identity(DATA_DIR)` keeps it in his vessel with no bot manager |
| PubPartner chat role "jeremy" and its persona | Removed; role jeremy now returns `jeremy_is_not_a_chat_bot` with a fixed line, no model call, nothing written |
| Switchblade auto-routing help questions to the jeremy role | Now routed to Alex |
| Model slot "jeremy" | Renamed "gemma" (same profiles), label "Gemma helper model" |
| run_reach seeding jeremy.json | Removed from `_BUILTIN_BOT_CONFIGS` |
| Partner chat page DM list entry, map page file entry | Removed |
| Conductor registering jeremy's memory bank as a character; "hey jeremy" detected as talking to a character | Both skip FACILITATOR_ID |

The Cricket line's fallback text for a request sent to Jeremy while his intake is not running now says "His intake is
not running right now" instead of "Until he can receive it".

## Tests

- Before, on 99 test files at 6643956: 5 failed, 1259 passed, 10 skipped. The 5 failures are not about Jeremy
  (2i chat export, four PubPartner connection screen tests).
- New: tests/test_jeremy_not_a_chat_bot.py, 9 checks. They fail on the old code (collection error) and pass on the new.
- After, on the same 99 files plus the new one: 8 failed, 1265 passed, 10 skipped. Three of those were old tests that still expected Jeremy to answer on Ollama or through the jeremy chat role (test_default_model, two in test_jeremy_conductor_live); they were rewritten to check the opposite and now pass. The other 5 are the same 5 as before.
- Real start (Linux, uvicorn, temp data folder with an old jeremy.json, no model, no keys, dead Ollama port): bots list
  was pete, repeat, sir_purfluous; registering jeremy gave 400; direct and bot chat for jeremy 404; partner chat role
  jeremy gave the fixed line with model ''; Ask for Jeremy landed in For Jeremy; manual answers and the which-entry
  question worked; E-Pete's critical item present; conductor ready, 4 characters, no jeremy, watching 7 rooms; identity
  in vessel (869 characters); starting library 243 added; no tracebacks.

## Not verified

Windows, a real browser, and a real Ollama for the characters Jeremy invites. Person-run checks are in
TESTS_A_PERSON_RUNS.md under "Jeremy is not a chat bot".

## Still open from earlier jobs

Her written examples for the starting library; her threshold for saved conversations; whether to switch calibration,
Alex, PEQ and CRE-EQ to the one question chooser.
