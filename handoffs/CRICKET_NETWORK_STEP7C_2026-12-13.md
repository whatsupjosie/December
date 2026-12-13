# Cricket network, step 7c: automatic security acts on system trouble and drafts for people trouble (2026-12-13)

For a cold reader. **Read the step 7d part at the end first: the per-room "nobody on duty" setting described below was taken out the same day, and automatic security now never sends a warning by itself.** Branch: `main-assembly`. Task: "Build the Cricket network into PubCast". Written by Claude Opus 5.5. Step 7a (noticing only) and 7b (linked copies) are in `handoffs/CRICKET_NETWORK_STEP7_2026-12-13.md`. This step builds the user's answer to the question 7a left open.

## What the user decided (her words, unchanged)

"let it act alone on trouble with the system, not on trouble with people, and never let it do anything that can't be undone."

Alone, immediately: "Block a hack, a flood of sign-in attempts, or an unknown source sending commands to mics, cameras or controls." "Lock a control someone is tampering with until a person unlocks it." "Quarantine a suspicious file." "Slow down a spam flood." "After any of these it logs itself as the one who acted, tells security or Jeremy, and a person can reverse it with one press."

People trouble (swearing, ruined takes, harassment): notice it, log it, pull related events, and suggest the next step on the discipline ladder. The host decides.

Never: "permanent bans, booting someone from the event, acting against the owner or host, reading memories, or deciding whether someone meant it."

Nobody on duty: option 3, the owner chooses per room, with notice-only as the default.

On whether automatic security sends the first two warnings itself: "Whichever you think is best. There's so many things the host might not see, I'm not sure, so I'll trust your judgment." So the warnings rule below is the builder's call, not hers.

## What now works, and where

| What | File |
|---|---|
| The holds store: one hold per kind and key, kept through restarts, each with what it holds, why, and who undid it. Also the connections trusted because the owner or a staff account signed in from them, the per-room choice, and the drafts. `DATA_DIR/security/holds.db` (runtime data). | `modules/security_holds.py` |
| Routes under `/api/security`: `GET /holds`, `POST /holds/{id}/lift`, `GET /suggestions` (open drafts carry related events, no addresses), `POST /suggestions/{id}/send`, `POST /suggestions/{id}/set-aside`, `GET /rooms`, `POST /rooms` (owner only). | `modules/security_holds_routes.py` |
| The watcher now decides holds from the security log: 10 failed sign-ins from one connection in 10 minutes; 5 refused or unsigned control commands from one connection in a minute; 3 different connections on one control in a minute; 3 chat-flood refusals for one account in a minute. Only events after the last Undo of that hold count. It never holds this computer (127.0.0.1), a trusted connection, or the owner, a host or staff for slow chat. People findings: only an investigation decided `on_purpose` that names an account. | `modules/auto_security.py` (`acts`, `act_words`, `people_anchors`, `AutoSecurity.look`) |
| Sign-in: a held connection is refused (423) before the rate limits and before the password is checked; a successful owner or staff sign-in trusts that connection. | `modules/auth_routes.py` (`SIGN_IN_HELD`, `ON_SIGNED_IN`), `main.py` |
| Controls: the guard now sees every control route. A held connection or locked control gets 423 (a lock lets staff and the owner through; a held connection lets the owner through). Refused commands are logged `CONTROL_REFUSED`; when sign-in isn't required, a command from another computer with no sign-in is logged `CONTROL_UNSIGNED` and still passes. At most one log line per second per address and control. | `modules/control_plane_guard.py` |
| Chat: a slowed account may send one message every 20 seconds; a flood refusal is logged `CHAT_FLOOD_REFUSED` (at most once in 5 s per user). | `modules/hub.py`, `main.py` |
| Upload: a file that runs when opened (by extension, or by MZ, ELF or Mach-O bytes whatever its name) uploaded to imports by anyone but the owner goes to `DATA_DIR/quarantine` and is held. Undo moves it to imports under a free name. | `main.py` (`/api/upload`, `_security_hold_lifted`) |
| People: a draft of the next ladder step (first warning, second warning, or "the next step is the host's to choose"). The host's **Send this warning** goes through `positions.warn`, logged `AUTO_SECURITY_WARNING_SENT` with `pressed_by=`. Senior people, yourself, someone you may not act on, and a changed warning count are refused. | `main.py` (`_auto_security_considers`, `_send_drafted_warning`) |
| Telling: every hold and draft is said on the host line, and goes to Jeremy's intake when nobody is on security duty. Undo is said on the host line with the person's name. | `main.py` (`_auto_security_tells`, `_security_hold_lifted`) |
| The Positions page's **Automatic security** section: holds with Undo, drafts with Send this warning and Set aside, and the owner's per-room choice. | `static/positions.html`, `static/positions.js` |
| Manual entry "Automatic security: what it does by itself, and what it drafts for the host", and update lines on the 7a entry and the "not built yet" list. | `USER_MANUAL.md` |

Security log lines: `AUTO_SECURITY_ACTED` (actor `system_security`, details `hold= kind= rule=`), `AUTO_SECURITY_UNDONE` (actor the person who pressed), `AUTO_SECURITY_DRAFTED`, `AUTO_SECURITY_WARNING_SENT`, `AUTO_SECURITY_SET_ASIDE`, `AUTO_SECURITY_ROOM_RULE`, plus the evidence lines `CONTROL_REFUSED`, `CONTROL_UNSIGNED`, `CHAT_FLOOD_REFUSED`.

## Choices I made (tell me if any is wrong)

- **Warnings (her "I'll trust your judgment"):** with a host on duty, automatic security drafts the first and second warnings and the host sends with one press, with related events beside it. With nobody on duty, it sends them itself only where the owner chose that for the room; the default is notice-only. Everything it drafts or sends is logged with automatic security as author.
- **"Nobody on duty"** means no one holding `answer_security` in an open session and no host or director in charge of that room.
- **What counts as people trouble to draft on:** only an investigation that a person from security decided was on purpose. A burst of discipline by a moderator is staff work, so it is still noticed and logged (7a) but drafts nothing; drafting on it would put the system against staff, which she ruled out.
- **The tamper lock covers the control routes** (switcher, stage, vision, audio, mic, boxer, choreo, performance). A separate mixer lock wasn't built, because only staff operate the desk and staff pass a lock.
- **This computer and trusted connections are never held,** so the owner can't be locked out of their own PubCast. The owner's own uploads aren't quarantined.
- **Thresholds** (10, 5, 3, 3; 20 s slow chat) are mine, as constants at the top of `modules/auto_security.py` and `modules/security_holds.py`.
- **The "hold" choice for an empty room** (freeze or waiting room until a person looks) is not offered. The coordinator's note: "don't pick the length yourself, ask her." It waits on her time limit.

## How it was proved

- Full test folder before any change in this task: 146 names failing (kept from the start of the task). Full run after this step: see the session record `docs/sessions/2026-12-13_cricket_network_step1_session.md`.
- Before: on the code without this step, `tests/test_security_holds.py` couldn't import `modules.security_holds`, and both tests in `tests/test_security_holds_live.py` failed (404 on `/api/security`).
- After: 8 unit tests and 2 live tests pass. The live tests run the real server, sign-in required, on a temporary data folder, from other connections on the same machine (127.0.0.2 to 127.0.0.6). What they press and check is in the manual entry's Checked line: every hold, every refusal, a restart with the holds still there, a guest unable to see or undo, Undo by the owner and a staff account, no ban, mute, freeze or boot by `system_security`; the investigation draft, the host's send, no draft for the owner, and the nobody-on-duty send where the room allows it.
- The 7a live test (`tests/test_auto_security_live.py`) still passes.
- Alex vessel blob checked at commit time: `96fa66a728d07d5ff43b0d3d7fc17a466765cec1`.
- Not checked: the Positions page in a browser (none can be installed here), a really separate computer, Windows, a phone, a screen reader.

## What is left

- Her time limit for the optional holding step when nobody is on duty.
- A hack that isn't one of the patterns above (for example, odd requests to other routes) isn't detected yet; tell me which you see.

---

# Step 7d: the host is always there, so automatic security never sends a warning itself (2026-12-13)

## What the user said (her words, unchanged)

Asked how long a hold could last when nobody is on duty, she answered: "There's never going to be nobody there because the hosts always there otherwise nobody turns the program on"

## What changed

- `main.py`: `_auto_security_considers` only drafts; it never sends. `_send_drafted_warning` needs the person who pressed. `_security_rooms`, `_person_room` and `_someone_on_duty` are gone. Drafts still go to Jeremy when nobody holds security duty, as in 7a.
- `modules/security_holds_routes.py`: `GET` and `POST /api/security/rooms` are gone.
- `modules/security_holds.py`: the room choice (`room_choice`, `set_room_choice`, `room_choices`, `NOTICE`, `WARNINGS`, `ROOM_CHOICES`, the `room_rules` table for new databases) is gone. An older `holds.db` keeps an unused `room_rules` table; nothing reads it.
- `static/positions.html`, `static/positions.js`: the "When nobody is on duty" part of the Automatic security section is gone. Old `AUTO_SECURITY_ROOM_RULE` log lines still read in words.
- `USER_MANUAL.md`: the entry now says a person always presses Send.
- The hold-time question is closed: no hold is built.

## Why this is the right reading

When no host position is given out, `positions.in_charge` falls back to the owner, who is the one running PubCast. Before this change that counted as "nobody on duty" and, if the owner had picked "warnings", automatic security would have sent warnings with the owner sitting right there. Her answer rules that out.

## How it was proved

- Before (code at 1c02649): `test_there_is_no_setting_that_lets_it_send_warnings_by_itself` and `test_the_positions_page_shows_holds_with_undo_and_drafts_with_send` failed (the setting and page part existed), and the live `test_people_trouble_is_drafted_for_the_host_and_never_sent_by_itself` failed (`GET /api/security/rooms` answered 200).
- After: those, the rest of `tests/test_security_holds.py` and `tests/test_security_holds_live.py`, and both automatic-security test files pass (15). The live test has no host position given out: a second on-purpose investigation leaves its draft open with nothing sent until the owner presses Send, and the log shows automatic security as author with `pressed_by=josie`.
- Full test folder after: see the session record.
