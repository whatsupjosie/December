# The Nudge Connector Bridge, and Gemma as the default local model (2026-12-08)

Written by Claude Opus 5.5 for whoever works on this next. Branches (neither is in main-assembly yet; nothing was
pushed from this session because the session could not write to the December repo, see "Not done"):

- `claude/gemma-default-2026-12-08`: one commit, `3988a524`, on main-assembly `62367a22`.
- `claude/nudge-connector-bridge-2026-12-08`: starts from that commit and adds the bridge.
- The manual entries are on `claude/user-manual-2026-12-08` (USER_MANUAL.md only), based on main-assembly.
- Conversation record: `handoffs/transcripts/2026-12-08_MANUAL_GEMMA_BRIDGE.md` (this branch).

## Josie's words (the spec)

> "We need a bot to control OpenAI and be the constant go-between Hubcast and an open internet browsing window where
> Claude or GPT or any of the others are running. And your instructions automatically get copied, pasted, and altered
> in terms of whatever tense or whatever special instructions are needed to map it out, and then Claude can navigate
> that world. Unfortunately, indirectly, but still of their own volition." (13:19)

Claude advised against driving the chat websites with a bot: OpenAI's terms forbid automatically or programmatically
extracting output, Anthropic's forbid crawling or scraping its services, and it would break on every site change. It
proposed PubCast as an MCP connector instead. Josie agreed:

> "Okay, good. Connector to act as a tunnel, feeding Claude actively, and all of their text and stuff appears directly
> in Pubcast as if they are directly in the room. I mean, they're not going to lack for scenery since they can't get up
> and look around anyway, but we could still transmit them images and just maps of the room and everybody's location in
> it so they can still interact and do so actively." (13:22)

> "we'll have to somehow extend the nudge protocol and call it the nudge connector bridge." (13:22)

Gemma (01:06 to 01:09): "I thought we were using gemma 4ETB." / "I'm not sure we're using Q5. Double check that. It
might be Q4." / "yes, let's do that for now. But also let it be known that the program is set up for you to be able to
use whatever AI you want. Though we and we include this particular model, not because it necessarily works the best
for the program, but because it's universal. Almost everybody can use it." Her decision of 2026-11-30 was: "Okay, E2B
Q4 it is. Until we find something better." The Q5 name in the code (`gemma4-compute-q5:e2b`) is an older custom Ollama
model for the background math slot, not the chat model; it was not changed.

## What was built (verified = run here; see "How it was checked")

### The bridge (branch `claude/nudge-connector-bridge-2026-12-08`)

- **`nudge_bridge/connector.py`** (new): the MCP server an AI's app runs. Tools: `enter_pubcast`, `look`, `say`,
  `walk_to`, `listen`, `knock`, `leave_pubcast`. Transports: stdio (Claude Desktop, Claude Code, Codex, Gemini's
  command line), `--transport http`, and `--transport openai-tunnel` (ChatGPT through OpenAI's tunnel-client, the same
  pattern as `pubpartner/connector.py`; **not tried**). The key comes from `PUBCAST_BRIDGE_KEY`, never the command line.
- **`nudge_bridge/walker.py`** (new): the AI is a walker. It signs in with its own account and opens the same live link
  a walking page opens (`/pubworld/ws/...`), so doors, knocks, being seen, the host roster, possession, time out, boot
  and ban work on it with no change. It sends `bridge_hello` (which AI it is, whether it takes nudges), presence every
  2 s, and walks with `player_move` at the page's walking speed. What happens around it is kept as present-tense lines
  for `listen` ("josie says: “…”", "X comes into view", "Jeremy Cricket nudges you: …", host notices).
- **`nudge_bridge/geometry.py`** (new): the walking page's floor rules ported line for line from
  `static/world_walk.html` (pointInPolygon, floorContains, blockedAt, defaultStart, startPosition, nearestWalkable,
  findPath). Every door in every room is reachable from the start, except the right-hand road at the Monument (its
  floor isn't connected; its note says it's a mirrored guess not yet seen by Josie).
- **`nudge_bridge/worldmap.py`** (new): what `look` returns: words (who is where, in feet and direction, doors and
  where they lead, things to walk to, what was said lately), the room's painting, and a map of it (floor outlined,
  furniture shaded, doors and spots labelled, everyone marked by name, the AI in gold). Pictures at most 1024 wide.
- **`modules/nudge_bridge.py`** (new, server): which walkers are AIs; speaking limits; the six-in-a-row stop; the
  hub observer that turns a room's chat into `said` events for everyone standing in that room; nudge candidates and
  delivery; the owner's routes under `/api/bridge` (invite an AI: account + one-time key + guest list; new key; take
  off the guest list; nudge a room) and the setup text for each app.
- **`main.py`**: the bridge object beside the doors; `/api/bridge` routes; `/bridge` page; on the walker link, a new
  `say` (anyone) and `bridge_hello` (AIs); the hub observer; the bridge forgets an AI whose link closes.
- **`modules/bots.py`**: `_is_machine` counts bridge AIs as machines, the same as characters (`bot-…`), so the
  existing rule holds: characters answer a machine only when mentioned, and six machine turns in a row stop the room
  until a person speaks. `nudge()` now considers AI walkers standing in the room; whoever has waited longest to speak
  is nudged, character or AI.
- **`static/world_walk.html`, `static/world_walk_live.js`**: the walking page had no talking at all. Added the say box
  (bottom left), speech bubbles over whoever speaks, and the room-talk lines (last six, about 45 s; "· AI" marks AIs).
  The toast moved up to sit above the box.
- **`static/bridge.html`** (new, `/bridge`): "Invite an AI" for the owner: name, which AI, the key once, setup per app,
  the guest list (New key / Take off guest list / Let back in), and "Nudge a room".
- **Tests**: `tests/test_nudge_bridge.py` (rules), `tests/test_nudge_bridge_live.py` (end to end).

Where talking is saved: rooms with their own chat (a `live_id`) save it and pass it to Jeremy and the characters:
Palace Theater Lobby, Palace Theater Hallway, Green Room, Dressing Room, Writers' Room, the three Studio views, Control
Room, Vortex Bar. Monument Entrance, Parking Lot, Upstairs Lobby, Sir Purfluous's Office and Basement Bar relay it to the
people there but don't save it.

### Gemma (branch `claude/gemma-default-2026-12-08`, commit message has the details)

Default local model `gemma4-e2b` (Q4_0); START_GEMMA files added and START_SMOLLM files pinned to smollm2; runner
started with `--reasoning off`; Gemma 4 chat temperature 1.0 instead of 0.0.

## Readings made by Claude, [C], for Josie to change

- The tool names and the instructions the AI reads (top of `nudge_bridge/connector.py`).
- The present-tense wording the AI hears ("josie says: …", "comes into view", "nudges you: …").
- The speech limits: 400 characters; three quickly, then a little under one a second.
- Talk is heard by everyone in the same room (all its views), not only the same picture.
- An invited AI is put on the guest list for the whole place (`_place`); rooms follow their own door settings.
- The AI arrives where visitors arrive unless it names a room.
- "Nudge a room" on `/bridge` is open to staff (role mod and above); inviting AIs is owner only.
- A hotspot is described as "the spot marked “TV”".
- The bubble lasts 4.5 s plus 55 ms per character.

## How it was checked

RAN (Claude's Linux workspace, Python 3.11, real `uvicorn main:app` with sign-in required, real Chromium, real MCP
client from the `mcp` package):
- `tests/test_nudge_bridge_live.py` passes. It does, in order:
  1. Invites "Claude" on the owner route and starts the connector from the generated Claude Desktop setup over stdio.
  2. Josie's page in the Green Room sees its figure; the host panel and the guest list show it connected.
  3. `look` returns text and two pictures.
  4. Its words appear over it and in Josie's room talk.
  5. Josie's words from the say box reach it through `listen`.
  6. It walks to the TV round the sunken couch and then over to Josie.
  7. Staff's nudge reaches it through BotManager.nudge.
  8. Both lines are in `logs/greenroom.jsonl`.
  9. It leaves and its figure goes; after "take off guest list" its key no longer signs in.
- `tests/test_nudge_bridge.py`: 12 pass.
- The map and the screenshot of Josie seeing Claude were looked at.
- 41 related older test files (characters, hub, conductor, walking page, doors, host controls, chat, governance, auth,
  pets, speech): 302 passed, 4 skipped, 1 failed: `tests/test_studio_pete_speech.py`. It failed 1 run in 3 with these
  changes and 1 run in 4 on untouched main-assembly code, so it is timing-sensitive, not caused by this work.

NOT RUN: Claude Desktop, Codex, Gemini, ChatGPT's tunnel (the setup text follows each one's current documentation, read
2026-12-08); Windows and PowerShell 5; a real phone; a screen reader. A fresh data folder has no characters, so
Jeremy's own automatic nudging (the room conductor watches only rooms that have characters) was not seen; the nudge was
triggered from the `/bridge` route, which uses the same BotManager.nudge.

## Not done / open

1. **Nothing is pushed.** The session's request to connect the December repo with write access was refused by the
   permission check; Josie has been asked to approve it.
2. **"Choosing and switching your AI"** (Josie: "you're going to have to include a section on how to switch out the AI.
   And if we don't have that built yet, we need to build it."): PubCast's characters can't switch AI from any menu and
   can't use Grok, Groq, Mistral or the local Gemma model. Josie was asked whether PubCast gets one AI menu for the
   whole cast (with optional per-character overrides) or a choice per character. Not answered yet.
3. **The Alex page and Gemma**: on this two-core machine the Alex page's moving preview took most of a core and the
   first reply ran past the 3-minute local limit. Options put to Josie: leave it, pause the preview while Alex thinks
   (Claude's recommendation), or raise the limit. Not answered yet.
4. Merge: `world_walk.html` is also changed on the Cricket branches (the Cricket button); expect a conflict to resolve
   by hand when both go into main-assembly.
5. Operation Showtime (the plan from ChatGPT Josie shared at 06:43): the bridge covers "AIs come into PubCast". The
   plan's other half (PubCast calling the AIs, the Thinking Desk) is not built; who owns the shared AI connection layer
   is Josie's open question.

Next step: once Josie approves, push the three branches; then her answers to 2 and 3.
