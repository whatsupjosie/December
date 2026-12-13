# Cricket network, step 1: one Cricket per person per session (2026-12-13)

For a cold reader. Branch: `main-assembly`. Task: "Build the Cricket network into PubCast". Written by Claude Opus 5.5.

## What the user asked for (her words, unchanged)

From her brief of 2026-12-13 (message cmsg_01BPAqofw3UZCm4Spbm6j6j7Nn27xGkh43AE6vbFWrJZMf), step 1 of seven:

> "Individual. That multiple cookies can be issued to all guests and users in session, and the conversation between them and the person you're helping are private. And they are able to read the manual and help their users with basic questions and look the answers up in the manual, and for answers that they do not have or more advanced questions that they need assistance with, that they can raise an item in the queue with Jeremy Cricket"

> "I want the crickets to feel like the college TA, you know, who's a couple years ahead of you in school, but you're still peers, but, you know, knows the layout a lot better than you. But doesn't show it off, just is happy to point out the right direction."

> "You don't need executive thinking for that."

And her rule for every piece: "A route that exists but that nothing calls doesn't count. A write-up doesn't count either." "Test it before you put it in! And after. It has to work both times!"

## What now works, and where

| What | File |
|---|---|
| One Cricket identity per person (a PubPartner cartridge: character.yaml, voice_profile.yaml, appearance.yaml, cricket.yaml), and one issue of it per person per session. A new session retires the old issue. Closing a session retires its Crickets. With no session covering the room, the session is the standing "Everyday" one. Kept in `data/crickets/roster.db` and `data/crickets/cartridges/<id>/`. A half-written cartridge is renamed `.unfinished-<time>`, never deleted. | `modules/cricket_roster.py` (new) |
| The Cricket answers through `CricketNetwork.consult`, which checks the person's binding first (a Cricket answers only its own person, only while its session is open). It answers greetings, thanks and "who are you" in a few TA lines (marked [C], Claude's lines), and how-to questions from the manual in its own voice. Everything else goes to people as before. | `modules/cricket_line.py` (`create_cricket_router`, `answer_by_cricket`), `modules/cricket_manual.py` (`answer(..., voice=)`) |
| Which session covers a room: newest open session naming the room, else newest open session with no rooms. | `modules/positions.py` (`session_for`), `main.py` (`_cricket_session_here`) |
| The manual's machine copy and the systems map, read from USER_MANUAL.md, the page routes in main.py and `static/world/world.json`, and re-read when any of them changes. No separate file to keep up to date: the two new entries below appeared in it by themselves. | `modules/manual_map.py` (new) |
| Show me (green outline and "Here:" tag, never presses anything) and Take me there (opens the page with `?show=`, or on /walk walks to the room). Injected into every HTML page by the slate middleware. | `static/cricket_show_me.js` (new), `modules/studio_slate.py`, `static/world_walk.html` (`PubCastWalk.takeMeTo`), `static/cricket_line.js` (buttons under a manual answer, greeting, session in the title) |
| Who has a Cricket, for the owner and staff, on the Positions page. Never a conversation. | `static/positions.html`, `static/positions.js`, route GET `/api/cricket/issued` |
| The connection address, kept per request for the security log (step 3 uses it). Forwarded headers are not trusted. | `modules/request_address.py` (new), `main.py` (outermost middleware) |

New routes, all signed-in: GET `/api/cricket/place?title=`, `/api/cricket/manual`, `/api/cricket/systems`, `/api/cricket/issued` (owner and staff only). (Later the same day: `/api/cricket/manual` and `/api/cricket/systems` were taken out, because nothing called them; see `handoffs/CRICKET_NETWORK_REVIEW_2026-12-13.md`.) GET `/api/cricket` now also returns `issued` (session, greeting, skills, new). POST `/api/cricket/reports` now also returns `place`.

## How it was proved

- Before it went in: `tests/test_cricket_roster.py`, 9 tests on the roster, small talk, the network's binding check, the cartridge loading through `pubpartner.cartridge.load_cartridge`, and the machine copy on the real manual. All pass.
- After it went in: `tests/test_cricket_roster_live.py`, on the real host (`uvicorn main:app`, sign-in enforced, temporary data folder), real HTTP and walker sockets, the way `tests/test_two_player_world.py` does it. Two guests, a hello, a how-to with its place, opening and closing a session, the staff-only list, every page carrying the Show me script, and a stop-and-start of the server with the same Cricket afterwards. Both pass.
- The existing Cricket, positions and participant audio tests still pass (104 passed, 3 skipped for no browser).
- Full test folder before and after: see the session record `docs/sessions/2026-12-13_cricket_network_step1_session.md`.
- Not proved: anything pressed in a browser. Chromium cannot be installed in this workspace; the download host is blocked and getting it another way was refused. Not tried on Windows.

## Waiting on the user (her six decisions, asked 2026-12-13, unanswered)

1. Who approves privileges (the owner meanwhile). 2. The position table. 3. What "except the host" means. 4. How long a boot lasts (until restart today). 5. What releases someone from a talking-to (midnight today). 6. Who besides the owner and staff may read characters' memories.

Also: how long a Cricket keeps anything about its person. Today it keeps nothing ("none kept: retention is the owner's decision" in cricket.yaml).

## Next

Step 2: Jeremy Cricket's queue (intake, the priority rule, routing to host, security, owner or Jeremy, no small task buried).
