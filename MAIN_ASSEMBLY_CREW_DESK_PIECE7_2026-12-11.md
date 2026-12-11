# Piece 7: production conduct desk wired into live chat (2026-12-11)

main-assembly commit: b386c3a (on top of 8bdb413).

## What it was
modules/response_execution_layer.py: production sessions (live, recorded, rehearsal),
content rating (children to mature), disclaimer per rating, three strikes, director
channel, crew directives with suggested lines. Listed in
handoffs/AUDIT_WHAT_THE_HOST_LOADS_2026-12-01.md as "should be live in chat, no caller".
Nothing read its rating word lists. Nothing else in main-assembly does content rating
or conduct strikes, so there was no duplicate to compare.

## What was wired
- response_execution_layer.py: rating_violation() (whole words; a stricter rating
  forbids the looser lists too; platform hard floor always) and CrewDesk (one session per
  stretch of live or rehearsal show mode; strikes fed from chat; what the character said
  is logged for the session report). Her lists, templates and disclaimer texts unchanged.
- bots.py: each human chat line goes past the desk once; disclaimer posted once per room
  as a system line from "Production"; on a strike the first free character in the room
  speaks the request in its own voice (private one-line stage note).
- models.py ProductionState.content_rating (default adult, the module's own default).
- control.html and app.js: Content Rating select; crew desk line from
  GET /api/production/crew (mod and up), read every 5 s.

## Not wired (and why)
- RECORDED mode: the hub has no "recording without air" flag to pick it from.
- Emotional and violence signals: nothing in the host produces them yet.

## Tests, before and after
Direct call before (module as found, temp db): live and rehearsal give escalate,
escalate, bridge_to_break and a director cut_to_break; recorded only steers; violence
gives hard_cut. Session report counted 0 responses because nothing called execute().

Real launcher, stand-in Ollama, guest on air rated teen sends "hello everyone" then
three lines with "fuck":
- Before (8bdb413): no disclaimer, no crew line in any prompt, /api/production/crew 404,
  content_rating dropped by the production state.
- After (b386c3a): disclaimer posted; the three prompts carry escalate, escalate,
  bridge_to_break; strikes 3; director cut_to_break; guest 403 on the desk; rating adult
  gives 0 strikes for the same word; off air the desk holds and keeps the last report;
  0 tracebacks.

tests/test_crew_desk_wiring.py: 5 tests, fails to import on 8bdb413, 5 pass on b386c3a.
Bot, chat, hub, production, control and world chat tests: 392 passed, 1 failed
(test_2i_chat_host_browser, failing on the 2ca7404 baseline too).

## Previous versions
main-assembly-previous-versions/2026-12-11/*.before-piece7 (the 8bdb413 blobs).
