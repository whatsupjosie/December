# Jeremy's conductor files and identity wired in (2026-12-14)

Written by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly. For a cold reader: this says what
was asked, what was built, where it lives, what was tested and what was not.

## What was asked

Josie, December 14, 2026, answering whether to wire her two older conductor files and Jeremy's identity file into
his current conductor, keeping him on her free Ollama setup: "Yes, wire them in".

Her files (uploaded to the thread, not committed except the wardrobe):
- `jeremy_cricket_orchestra_conductor.py` (EnhancedJeremyCricket): suggestions as a choice, asking before a
  reflection is shared, speaking slots, a second deeper reflection pass.
- `jeremy_cricket_conductor.py` (AdvancedJeremyCricket): memory-based conversation starters (trigger type,
  priority, timing) and memory callbacks for character replies.
- `jeremy.ppwear`: Jeremy's identity, a PubPartner memory wardrobe (format 1.1).
- `jeremy.json`: her version of his bot settings (compared below; only the provider and model were switched).

## Which conductor is live

The conductor that runs is `modules/room_conductor.py` (`RoomConductor`, built in main.py step 15b and stored as
`app.state.room_conductor`). `thinking_context/jeremy.py` is an older copy mounted under `/thinking-context`; it is
not the one that watches rooms. Her uploaded `jeremy.py` matches that older copy except one comment line. Everything
below went into `room_conductor.py`; the older copy was left as it is.

Before this work the live conductor never reflected or shared anything: main.py gave it an empty adapter registry and
nothing called `process_conversation_turn`.

## What was built

### Model calls: free local providers only (`modules/room_conductor.py`)
- `FreeLocalAdapters(bot_manager)` is the adapter registry main.py now passes. It is looked up live on each call,
  so moving a character to Ollama (or off it) needs no restart. Only characters whose provider is `ollama` are in
  it. Jeremy (`FACILITATOR_ID = "jeremy"`) is never in it: he conducts, he is not a participant.
- `BotProviderAdapter.complete(messages, system_prompt)` calls `BotManager._call_provider` with the character's own
  settings, its own prompt first and Jeremy's framing after. It refuses any other provider, and treats a canned
  offline line (`REPLY_WAS_OFFLINE`) as no answer.

### Reflections, and asking before sharing (from the orchestra file)
- main.py `communications_chat_callback`: a person's line (not a character's `bot-…` id, not an AI walker on the
  Nudge bridge, not an internal nudge) starts `conductor.process_conversation_turn(text, {"room_id", "user_id"})`
  in the background, so chat never waits on it.
- `facilitate_reflection` now takes two passes: a first thought, then the older file's deeper pass. Both are kept
  (`ai_initial_response`, `ai_reflection`). Unchanged: only lines over 10 words, at most one reflection per
  character per 5 minutes, and only characters set up for that room.
- `offer_reflection_share` requests a `REFLECTION_SHARING` speaking slot. When the slot is free (now, or later from
  the queue, see next point) `_deliver_share` asks the character through `BotManager.request_turn(..., actor=
  "system:jeremy", required=False)`. That is the voluntary turn the program already had: the character answers
  accept, defer or decline, and only on accept speaks, in its own words. The ask happens when the slot is free, so
  a yes means speak now (in the older file the ask came first and the share could wait behind others).
  `wants_to_share`, `sharing_approved` and `share_outcome` record the answer. The slot is always given back.
- `ConversationOrchestrator.next_ready()` and `RoomConductor._drain_queue()`: the watcher (every 5 s) hands a freed
  slot to the next queued contribution and delivers it if it is a waiting share. Before, queued items were never
  delivered.

### Memory-based conversation starters (from the conductor file)
- `determine_trigger_type`, `trigger_priority`, `suggest_timing` follow the older file. Today's memory entries have no
  feeling score, so the type comes from tags and memory type only (project/task tags: project check-in;
  success/achievement: celebration; problem/concern: concern check; episodic or event: memory follow-up;
  idea/inspiration: creative; otherwise memory share). Priority is the older formula unchanged:
  (0.4 + importance x 0.3 + 0.2 if under a day old or 0.1 if under a week) x the type weight. Made at 0.3 or
  above, offered at 0.6 or above, as in the older file.
- `timing_allows`: immediate at any time but the room's peak; next_break once energy falls or the room is quiet;
  when_appropriate only in a quiet room.
- `_offer_starter` runs in the watcher's `_tick` when the room already needs a nudge (the existing drama-necessity
  rule), before the generic nudge. It looks only in the eligible character's own bank, never offers the same memory
  twice, never uses live room lines or private reflections (a character may have chosen not to share), and skips
  memories tagged for another room. The starter is offered to that character as a choice through `request_turn`.
  If no starter qualifies, the generic nudge runs exactly as before.
- Starter text suggests and asks; if feelings come up the character is told to ask rather than tell (blueprint law
  9). The older templates that told people how they feel ("You should be proud of...") were not kept.

### Case memory and the decision log
- `set_case_memory(jeremy_cases)` (main.py step 15b passes the running `JeremyCases`). Each offer is a case
  (`source "conductor"`) with one try: completed is green, declined red, deferred partial, anything else unknown.
  Situations are in the program's words: "reflection share offer to <id>", "conversation starter offer to <id>";
  courses "ask when a speaking slot is free", "offer a <kind> starter". The odds from earlier tries weight the next
  starter's priority (x (0.5 + chance), so no evidence leaves it unchanged).
- `_decide(room, what, why)`: every choice is written down with its reason in plain words (blueprint law 15), in the
  log and in `get_stats()["recent_decisions"]`, with `starters_offered`, `pending_shares`, `free_local_characters`,
  `case_memory`. Seen at `GET /api/internal/room-conductor/status` (moderator or higher).

### Jeremy's identity: his wardrobe in his own vessel (`modules/jeremy_vessel.py`)
- Her file is committed byte for byte as `data/pubpartner/wardrobes/jeremy.ppwear`
  (sha256 7f014fcf...a6169c; a test pins it).
- At start-up (main.py, right after BotManager) `wear_jeremy_identity` checks the format mark and every file's
  sha256 against the wardrobe's own checksums.json, then puts it into Jeremy's own vessel
  `data/pubpartner/vessels/jeremy.pubpartner`, the same SQLite identity vessel the program uses for Alex: identity
  records (identity, voice, skills, working rules, wearing instructions, every model note, manifest, facts, journal,
  privacy rules), Alex as an entity with the relationship the wardrobe describes, and the wardrobe file itself as an
  asset. This follows blueprint 9.7 ("every mind is a cartridge in the vessel"); no new loader existed (no `.ppwear`
  reader anywhere in any branch). Alex's vessel is never opened. A changed wardrobe updates the records; nothing is
  deleted. The vessel file is a living, per-machine file built from the wardrobe, so it is in `.gitignore`.
- `BotManager.wear_identity` / `_wearing`: on every model call for Jeremy, the identity text read from the vessel is
  added after his own prompt (the wardrobe says the model "wears the outfit, not an identity replacement").
  `data/bots/jeremy.json` is never written; his own prompt there stays his own.
- A missing or bad wardrobe is logged and Jeremy runs without it; start-up never stops for it. The result is at
  `app.state.jeremy_vessel` and in the status route as `jeremy_identity_vessel`.

### Jeremy on Ollama (`data/bots/jeremy.json`)
Only three fields changed: provider `anthropic` to `ollama`, model `claude-sonnet-4-6` to
`google_gemma-3-1b-it-Q4_K_L:latest`, api_key_env `ANTHROPIC_API_KEY` to empty (as in her version).

## For Josie to decide: her jeremy.json and the repo's

| Field | Repo (kept) | Her uploaded version |
|---|---|---|
| rooms | studio, controlroom, greenroom, dressing, stage | studio, green_room, main |
| system_prompt | "orchestrator and conductor of Belle Époque Studios..." | "the memory keeper and conversation conductor. You rarely speak directly..." |
| auto_reply | true | false |
| mention_only | false | true |
| shadow_presence | true | false |
| max_history | 20 | 25 |
| temperature | 0.75 | 0.6 |
| model | (now) google_gemma-3-1b-it-Q4_K_L:latest | default |

Worth knowing: with the repo's auto_reply true and mention_only false, Jeremy now answers lines in his five rooms
from the local model whenever Ollama is running. On the Anthropic setting he only did that when a key was set. Her
version would have him speak only when named.

## Not ported, on purpose
- The older file's memory "callbacks" that splice a memory into a character's finished reply: every reply already
  gets its relevant memories before it is written (`CricketKeeper.enrich_context` in modules/bots.py), and splicing
  after the fact puts words in a character's mouth.
- Its `_update_relationship_patterns` (an empty placeholder) and its relationship trigger (called but never
  written in that file).

## Found and fixed along the way
- `room_conductor.py` read `profile.name`, but `CharacterProfile` has `display_name`. Any registered profile would
  have crashed `detect_directed_ai` and reflections. Now it reads `display_name` and falls back to the id.

## Found and not fixed (outside this work)
- `RoomConductor.on_message` saves a line to `memory._banks[user_id]`, but characters speak as `bot-<id>` while the
  banks are keyed `pete`, `jeremy`..., so characters' own live lines never reach their banks.
- main.py `_cadet_ai_speaking` reads `conductor.state`; the conductor keeps it at `conductor.orchestrator.state`, so
  it always answers "nobody".
- The generic nudge (unchanged) can still invite a character on a paid provider when the room goes quiet; that was
  already so before this work. The new offers never do.

## Tests

Before (main-assembly at 98cce1d, nothing changed): the six conductor and Jeremy test files, 62 passed, 2 skipped
(Chromium missing). A probe showed reflections were never shared or asked about and no starter existed.

After: see Results below.

New tests:
- `tests/test_jeremy_conductor_offers.py` (12): free-local-only registry and adapter; the two passes; asked before
  sharing (completed and declined); a share waiting for the slot and delivered by the watcher; no offer to a
  character not in the room or on a paid provider; trigger type, priority and timing against the older formula; a
  starter offered as a choice, recorded, never repeated, private reflections and other rooms skipped; a starter
  waiting for its timing; the tick offering a starter before the generic nudge; main.py wiring; the running app.
- `tests/test_jeremy_vessel.py` (6): her file unchanged; a tampered or foreign wardrobe refused; vessel made, read
  back and verified, Alex's untouched; a bad wardrobe reported, not fatal; worn over his own prompt, once, without
  changing the stored config; the running app wears it and jeremy.json does not contain it.
- `tests/test_jeremy_conductor_live.py` (2). The second is the real server: `uvicorn main:app` with sign-in
  enforced, the owner's line sent over HTTP to `/api/chat/rooms/studio/send`, the conductor's status read over HTTP
  (refused without sign-in). It shows the vessel loaded at start, Nova as the only free character, Nova asked and
  answering yes, Nova's line in the studio history, and Jeremy answering on the Ollama model with his identity.
  The first is main.py's real start-up, hub, chat callback and BotManager, with a
  stand-in Ollama server on this machine. A person's line in the studio led a test character on Ollama to reflect
  twice, be asked, accept and speak in the room; the case and the decision were recorded; Jeremy's own call went to
  `google_gemma-3-1b-it-Q4_K_L:latest` with his vessel identity after his own prompt.

Not tested (on TESTS_A_PERSON_RUNS.md): her real Ollama with the 1B model; whether that small model returns the
`{"decision": ...}` JSON the voluntary turn needs (if it doesn't, the turn ends "failed" and nothing is said); the
studio page in a browser; Windows.

## Ollama address
The program's Ollama calls go to `OLLAMA_HOST`, default `http://localhost:11434`. Her smoke log for the Jeremy slot
used `127.0.0.1:11435` (config/ai_runtime.json profile gemma3_1b_q4_local), and no launcher sets `OLLAMA_HOST`. If her
1B model is served on 11435, set `OLLAMA_HOST=http://127.0.0.1:11435` before starting PubCast, or pull the model into
the Ollama on 11434.

## Who can use the new offers today
Only characters on Ollama. Today that is Jeremy alone, and he is excluded as the facilitator. Pete, RePete and Sir
Purfluous are on Anthropic or OpenAI, so reflections and starters have no one to work with until a character is moved
to Ollama (its provider and model in data/bots/<id>.json). That is deliberate: nothing here bills.

## What calls what (on a real start)

- `main.py` lifespan, after BotManager: `modules/jeremy_vessel.wear_jeremy_identity` -> `ensure_jeremy_vessel`
  (VesselStore) -> `identity_text` -> `BotManager.wear_identity("jeremy", ...)`. Every model call for Jeremy goes
  `BotManager._call_provider` -> `_wearing` (adds the identity after his prompt) -> `_call_ollama`.
- `main.py` step 15b: `create_room_conductor(..., adapter_registry=FreeLocalAdapters(bot_manager),
  case_memory=jeremy_cases)` -> `app.state.room_conductor`; its watcher calls `RoomConductor._tick` every 5 s.
- `main.py` `communications_chat_callback` (every committed room line) -> `RoomConductor.on_message`, and for a
  person's line `RoomConductor.process_conversation_turn` -> `facilitate_reflection` (two passes through
  `BotProviderAdapter.complete` -> `BotManager._call_provider`) -> `offer_reflection_share` ->
  `ConversationOrchestrator.request_contribution` -> `_deliver_share` -> `BotManager.request_turn` (the
  character's accept, defer or decline, then `_generate_and_send` on accept) -> `_record_case` (`JeremyCases`) and
  `_decide`.
- `RoomConductor._tick` -> `_drain_queue` (`ConversationOrchestrator.next_ready` -> `_deliver_share`) and, when a
  nudge is due, `_offer_starter` -> `generate_conversation_starter` (bank `.recent`, `determine_trigger_type`,
  `trigger_priority`, `JeremyCases.odds`) -> `timing_allows` -> `BotManager.request_turn` -> `_record_case`.
- `GET /api/internal/room-conductor/status` -> `RoomConductor.get_stats` plus `app.state.jeremy_vessel`.
- Proven on a real `uvicorn main:app` start: everything above except `_offer_starter` and `_drain_queue`, which
  run on the 5 s watcher after a room goes quiet and are tested on the conductor itself, not on a running server.

## Results

Run on Linux, Python 3.13, in a clone of main-assembly at 98cce1d with this work applied, against a clean clone of
98cce1d for the "before" column.

- New tests: `test_jeremy_conductor_offers.py` 12 passed, `test_jeremy_vessel.py` 6 passed,
  `test_jeremy_conductor_live.py` 2 passed (one through main.py's own start-up, one on a real uvicorn server).
- After rebasing onto main-assembly e2233a8 (two Windows and camera renderer commits that touch none of these
  files): the new tests, the six files checked first and the four files that build a BotManager without set-up,
  157 passed, 2 skipped (Chromium missing).
- The six conductor and Jeremy files that were checked first: 62 passed, 2 skipped (Chromium missing), the same as
  before.
- Every test file that touches BotManager, the room conductor, the memory map, PubPartner vessels, `request_turn`,
  `_call_provider` or Jeremy (about 70 files). Before: 954 passed, 4 failed. The first run after the change: 964
  passed, 12 failed. Eight of those failures were mine: tests that build a BotManager without running its set-up had no
  `_worn_identity`. Fixed (such a manager wears nothing). Re-run: those 8, all four files that build a BotManager that
  way (76 passed) and the new tests pass. The other 4 failures are in `test_pubpartner_connections.py` (the connection
  screen) and fail the same way before this work. They are not touched here.
- Running PubCast for the tests changes the tracked `data/pubpartner/vessels/alex.pubpartner`. That change was thrown
  away each time and is not in the commit.
