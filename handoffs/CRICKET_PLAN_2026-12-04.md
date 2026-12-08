# Cricket network: the to-do plan (started 2026-12-04, refined that afternoon)

Branch: `claude/cricket-network-2026-12-04`, from `main-assembly` @ `6edb760`, with
`cricket-network-2026-12-03` @ `1699e8d` merged in. `main` is not touched. The earlier version of this plan is in
git at `31ebd59a`.

Josie, 2026-12-04: "I want everything that we talked about and built yesterday. I want the to-do plan, and then
I want to start going down that plan one by one and getting all the Crickets updated, the network updated, the
communications paths, the protocols, the workflows. I want it all together. Because, you know, just like Alex is
the heart, Jeremy is the brain, but the Crickets, they're going to be, you know, they're going to be the nerve
endings and the muscle."

On refining it, the same day: "Well, go through and refine them and make sure that there aren't any dead ends or
redundancies, especially those created by systems or departments that we don't even have."

Marks used below: **[J]** is Josie's design. **[C]** is Claude's proposal, not confirmed by Josie; strike any.

## 1. What actually exists (checked in this branch, 2026-12-04, by reading and searching code)

| Name in the design | In the program today |
|---|---|
| Owner | Real account. |
| Host | Real account, role `mod`. |
| Security | **No account can be given it** through any route found. `security` is a rank in `modules/chat_rooms.py` only. New local crew accounts are retired; invited people are `guest`. |
| Jeremy | Alex-Jeremy bridge and room signals exist. **No way found for a person's question to reach him.** |
| Jeremy Cricket (coordinator) | **Not built.** The name is already taken by `modules/jeremy_cricket.py`, which is per-character memory, a different thing. |
| Pub Manager | Real (`modules/pub_manager_authority.py`, `pub_manager_decision.py`). Approves **actions** (mute, kick, ban, freeze). It does not take questions. |
| E-Pete | Real as engine diagnostics (`modules/pete_enhanced.py`, status and control routes). No message intake found. |
| Jeeves | **No worker found.** Only named as a recommended use in `modules/llm_framework.py`. |
| Cadets | `modules/cricket_network.py` exists; nothing but its test imports it. |
| Camera Cadet and Drone | Not in this branch. Branch `camera-operator-hardening-2026-12-03` exists, not merged, not re-read here. |
| Nudge (through Crickets) | Not built. An unrelated bot-director "nudge" exists in `modules/room_conductor.py`. |
| Departments | Real only as department-to-account assignments inside an open slate (`modules/studio_slate.py`). |
| User manual | **None found.** Started later the same afternoon: `USER_MANUAL.md` on `main-assembly`. |
| Appeals | None. |
| Virus or intrusion scanning | None found. |
| Logs | `audit_log` in `modules/governance.py` (who did it, who it was about, tamper chain, readable by host and owner). Also a production event log and a host tracker log. |
| Address (IP) with an action | Not found stored. The sign-in routes use it for rate limiting only. |
| Cutting someone's mic | Mute and solo buttons on the production mixer page (`static/production25d_audio_panel.js`). **It runs in that browser; no record of who pressed it was found.** Governance "mute" is logged and blocks chat. |

## 2. Rules, refined so none ends at something that is not there

### Authority: the owner, and what the owner delegates
- **[J]** All user-side responsibilities go to the primary owner of the program running the session, unless
  delegated away. Delegating never removes the owner's own power to decide.
- **[J]** Director, host, security manager and moderator are positions with preset authorities, assigned to people.
- **[J]** Usually there is no host. The director is in charge of a shoot; the host of a social gathering or other
  event; with neither, the owner.
- **[J]** Whoever is in charge is made aware of every boot and can step in.
- **[J]** Passwords, and anything not delegated, go to the owner. How-to questions are not for the host.
- **[J]** A position is given in each session separately (three sessions, three grants). A regular one can be saved
  and assigned automatically. The owner ticks which sessions a saved one covers, with "all my sessions" as a choice.
- **[J]** Automatic system security and a human head of security are two different things.
- **[J]** Every available function needs a control (button, switch, dial, slider, toggle: whichever is simplest and
  most accurate), in line with the existing style.

#### DRAFT authorities, for Josie to correct. **[C]** all of it

| | Director | Host | Security manager | Moderator |
|---|---|---|---|---|
| Boot (until the app restarts) | yes | yes | yes | yes |
| Ban for good | | | | |
| Send to the waiting room and bring back [J] | yes | yes | yes | yes |
| Ban for a day, only after warnings [J] | yes | yes | yes | yes |
| Let back in | yes | yes | yes | |
| Mute and unmute chat | yes | yes | yes | yes |
| Open a production slate | yes | | | |
| Answer help requests | yes | yes | | yes |
| Answer "ask for the host" and "ask for Jeremy" | yes | yes | | |
| Answer security flags | | | yes | |
| Answer password questions | | | | |
| Read the security log | | | yes | |
| Hears of every boot | yes | yes | yes | |

**[J]** Ban for good is in **no** preset: only the owner, until the owner chooses to give it to someone (changed
2026-12-04 at her direction; it was in the security manager's preset before). The owner gives it with "Also give
them…", for one session or in a saved assignment. A moderator or admin account does not get it automatically.
**[C]** A timed ban longer than 24 hours, or with no end time, counts as banning for good.

**[J]** Waiting room and day ban (2026-12-04, evening): staff may send someone to the waiting room, and may ban for a
day "only after multiple violations on the same day, and only after a cooldown period with explicit warnings in the
waiting room." Director is included because a director is the host during a shoot.
**[C]** How the program reads that, each open to change: a violation is a time-out or talking-to with a typed warning
that reached the person's walking page (a tune-up is not one); a cool-down is such a stay of at least 5 minutes that
ran its full time; the day ban opens when another warning comes after a cool-down, the same calendar day on the
computer running PubCast; a day is 24 hours; the owner, and anyone given "ban for good", need no warnings.

The owner has every row. Password answering is in no preset; the owner can add it, or any row, as an extra when
giving a position. A moderator **account** (the older `mod` role) keeps what it could already do.

Rules the program applies around that, **[C]**: only the owner acts against the owner; someone holding only a
position cannot act against a moderator account or another position holder; only the owner undoes the owner's own
boot; a position limited to rooms only reads requests from those rooms.

### Who handles what
- **[J]** Procedural questions the manual can answer are handled by the person's own Cricket. It raises them to
  Jeremy Cricket only if needed. Jeremy Cricket has the wider view and can get extra help.
- **[J]** Jeremy Cricket identifies whether a request is for the host, security, the owner or Jeremy.
- **[J]** Jeremy can talk to anybody. Only Alex, the Pub Manager and E-Pete talk to Jeremy directly; most others
  are filtered through Jeremy Cricket. (Sept 22 also gave owner and host a direct line. Claude assumes that
  stands; Josie has not said.)
- **[J]** Dec 3 chain: Cricket, Jeremy Cricket, Jeremy, Pub Manager, user. It stays as the design.

Where each goes today. The owner reads all of them:

| Cricket choice | Also goes to |
|---|---|
| Help me | Holders of "answer help" |
| Ask for Jeremy | Holders of "answer host", labelled for Jeremy; the receipt says he cannot receive it yet [C] |
| Ask for the host | Holders of "answer host" |
| Ask the owner | Nobody else |
| Password help | Holders of "answer passwords" only |
| Flag security | Holders of "answer security" |

- A report naming someone is hidden from that person. If it names the owner, a moderator account or a position
  holder, only the owner reads it. [C]
- Nobody around: it stays waiting, nothing expires. [C]
- An appeal is "Ask the owner". [C]

### Order of attention
- **[J]** Mission-critical (the system crashing) comes first.
- **[J]** A simple reasonable request that has waited about 20 seconds goes ahead of an important, not critical,
  one. Little tasks must not be buried, and important ones must not be buried either.
- **[C]** After one waited small request, an important one takes the next turn.
- **[C]** Within a level, longest waiting first. Crash words start as critical, security as important, the rest as
  simple; staff can change it.

### The log
- **[J]** All questions and requests go into the system security log. The public never sees it. The user, owner
  and host may want to; the system needs it.
- **[J]** Who reported (person or system) is recorded separately from who or what it concerns.
- **[J]** For an incident or a decision such as booting someone, highlight all related events; failing that,
  everything in the date and time range, or recent incidents of that type.
- **[C]** The existing governance `audit_log` is the one log. The words of a request are kept once, with the
  request; the log carries who, concerning whom, kind, request number, incident, room, session and time.
- **[C]** The owner sees everything. "Read the security log" sees everything except reports about that reader.
  Anyone else sees only their own entries. Looking is itself recorded.
- Retention: keep everything for now. Nothing is deleted.

### Names
- **[J]** If a name is given, do not ask who it is about. If not, it is probably about a thing; ask who only
  after finding the thing was caused by someone.
- **[C]** When a name matches two people it is left unset and shown to staff as "which one".

### Investigation (not built)
- **[J]** Unknown culprit (someone cutting a mic): raise to security, otherwise Jeremy Cricket. With three other
  similar reports, work the checklist: system error, hack, virus; trace the command to an address, then an
  account; decide whether it was on purpose or something caught and spread without knowing.
- **[C]** Each report is heard at once; three starts the investigation, not the help. Count different people.
  Say a command "came from this account", not that the person did it.
- **Dead end today:** the mixer mute is not recorded, so there is no command to trace.
- **Dead end today:** PubCast cannot inspect anyone's computer. A person asks the account holder.

## 3. Removed as redundant or leading nowhere

- A separate security department or inbox.
- An appeals department or process of its own.
- An impact-and-urgency scoring grid (Josie's three levels already do it).
- "A pile of small requests counts as one important one" and "alternate turns": now one rule.
- A separate "problem" record (the incident number already groups).
- "Send to host marked unsorted and copy security" (same people).
- A new security log.
- Jeeves as a destination, until he exists.
- A direct Jeremy Cricket to E-Pete path. It goes through Jeremy. [C] Personal Crickets have none (Sept 22).
- A "who is this about?" question on every report.

## 4. The list, in order

1. [x] **The private line and the Cricket** on World Walk and the host line.
2. [x] **Authority:** sessions, positions, saved assignments, boot notices with undo, controls for each.
3. [x] **The log:** every request written, who and concerning apart, related events, tamper check, who may read.
   Not done: addresses are not recorded.
4. [ ] **The user manual and "how do I".** Done: `USER_MANUAL.md` on `main-assembly`, signed entries for this build.
   Not done: table of contents, derived index, Tell me / Show me / Take me.
5. [ ] **Jeremy Cricket's desk.** Today only: grouping lookalike reports and ordering the desk, with no AI. Still
   to do: sorting by him, three-report investigation. Own file name; the memory module keeps working untouched.
6. [ ] **Mute record and trace** (the production mixer).
7. [ ] **A way for Jeremy to receive.** Then E-Pete to Jeremy.
8. [ ] **Across linked copies:** several owners, one security person, everyone warned, one press to boot.
9. [ ] **Automatic system security** (see open decisions).
10. [ ] **Session privileges for Crickets and bots.** Request to central Jeremy; grant or deny; revoke at once.
11. [ ] **Cricket identities and cartridges.** Retention and visibility need Josie's decisions first.
12. [ ] **Cadets**, then **Camera Cadet** (the Cadet chooses the shot; Alex on matters of the heart).
13. [ ] **Maintenance worker (Jeeves), specialists, the Nudge.** Not destinations until built.
14. [ ] **Acceptance.** Sept 22 scenarios, offline, revocation, restart, and the Windows laptop.

## 5. Rules every item keeps

- Preserve existing bots, AI actors, names and direct actions. No forced renames.
- A personal Cricket may open menus and show controls; it does not change settings or run equipment (Sept 22).
  Cadets run equipment within their assignment (Dec 3).
- One Cricket per independently participating human or full AI character; background bots get none.
- Privileges are requested per session from central Jeremy and enforced by PubCast, not self-granted.
- Personal Crickets have no path at all to E-Pete.
- Alex is consulted on matters of the heart only.
- The English manual is the one authority; the machine copy is derived from it. Works offline.
- Done means proven through the real page and real server.

## 6. State of the work (2026-12-04, end of the afternoon build)

Section 1 describes the program **before** this build.

Reason: the Cricket line, then Josie's authority design ("Codify it, code it, integrate it").

New files: `modules/cricket_line.py`, `modules/positions.py`, `modules/positions_routes.py`,
`modules/security_log.py`, `static/cricket_line.js`, `static/positions.html`, `static/positions.js`,
`tests/test_cricket_line.py`, `tests/test_cricket_line_live.py`, `tests/test_positions.py`,
`tests/test_positions_live.py`.
Changed: `main.py`, `modules/governance.py`, `modules/governance_routes.py`, `modules/security_authority.py`,
`modules/studio_slate.py`, `modules/hub.py`, `static/world_chat_widget.js`, `static/world_walk.html`, `static/world_walk_live.js`, `static/host_line.html`.
Previous versions are in git (this branch before this commit).

Where the controls are:
- **Cricket button** (walking page and host line): the six requests, conversations, the desk with urgency and
  "concerns", boot notices with Undo, "Waiting to be let in", "People here" (mute switch, Boot, Ban), "Out right
  now" (Let back in), and a link to the next page.
- **`/positions`**: sessions, giving and taking back positions, saved assignments, the preset list, the log.
- **Colors:** top of the style block in `static/cricket_line.js` and in `static/positions.html`.

Other behavior that changed:
- A boot or ban no longer sends its reason to everyone in the rooms. The reason is in the log.
- The log chain now covers who did it and who it was about. Older entries are counted, not judged. Removing the
  newest entries cannot be detected from the log alone.
- A moderator account no longer sees private requests other than help, unless given a position.

### Tested
- 27 new checks: rules by themselves, plus the real server with sign-in required and real Chromium pages.
- Older features (76 test files): 630 passed, 1 failed, 2 skipped. The one failure,
  `tests/test_admitted_guest_recording_browser.py::test_independently_admitted_guests_mix_record_reconnect_and_export`,
  also fails on the untouched starting point.

Found and fixed before commit:
- Unmuting or letting someone back in through a stand-in governance engine raised an error (older test caught it).
- A message naming two people, one of them staff, was not hidden from that staff member. It now goes to the owner
  alone, the sender is told so, and nothing is noted on the host line.
- The "Chat muted" switch did not silence the studio chat; only an older socket checked mutes. It does now.

### Not tested
Windows and PowerShell 5, real phones (only a phone-width window), a screen reader, upgrading her existing data
folder's log, more than a handful of people at once.

### Limits to know
- The studio does not separate people by session, so a boot removes someone from the whole copy.
- A boot is written in the log as "duration=permanent" although it ends at restart (older wording, left as is).
- Door knocks, guest admission and the older "waiting to be let in" list cannot be delegated yet.
- Positions cannot freeze avatars or take control; those stay with admin accounts and the owner.
- The control room permission is recorded but nothing enforces it. There is no control room password.
- No forgotten-password reset.
- Any position that can mute can also unmute, including a mute the owner set.
- Other server actions with no button: `handoffs/NO_BUTTON_YET_2026-12-04.md`.

### Added after that: only the owner bans for good
Reason: Josie's order of 2026-12-04 (section 8, last entry).
Changed: `modules/positions.py`, `modules/governance_routes.py`, `static/world_walk.html`, `static/positions.html`,
`static/positions.js`, `tests/test_positions_live.py`. Previous versions are in git at `76a70c8a`.
What it does: the server refuses a lasting ban from anyone but the owner or someone given it; the host panel hides
"Ban for good" from the others (the Cricket already did); saved assignments gained "Also give them…"; position
lists show what extra was given.
Tested: 29 checks, including both screens in a real Chromium page. Older features (76 files): 630 passed, 1 failed
(the same one as above), 2 skipped. Not tested: Windows, real phones.

### Added after that: the waiting room for staff, and the day ban after warnings
Reason: Josie's two messages of 2026-12-04 evening (section 8).
Changed: `main.py`, `modules/positions.py`, `modules/positions_routes.py`, `modules/governance_routes.py`,
`modules/host_control.py`, `static/cricket_line.js`, `static/world_walk.html`, `static/positions.js`,
`tests/test_positions_live.py`. Previous versions are in git at `722c6d1b`.
What it does: Cricket "People here" has Why / How long / Warning / Send to waiting room / Bring back / Ban for a day;
the host panel has Why, Warning and Ban for a day; the server refuses a timed ban until the rule is met; the
waiting-room screen shows the typed words and "This is a warning. If it happens again today, after this cool-down,
you can be banned for a day." (**[C]** wording, hers to change) and has a "Write back (your Cricket)" button, because
the screen covered the Cricket; whoever is in charge is told of each send and can bring the person back; the owner's
own send cannot be undone by anyone else, and nobody but the owner can send the owner.
Tested: 31 checks, including the real pages in Chromium. The five-minute cool-down was not waited out: the test moves
the record into the past. Older features (76 files): 630 passed, 1 failed (the same one), 2 skipped. A first run also
failed two host-control checks (fixed in the code, tests unchanged) and one dog check that passed when rerun.
One check from earlier the same day was changed on purpose: a moderator's 6-hour ban with no warnings is now refused.
Not tested: Windows, real phones, crossing midnight.

Limits: the waiting room does **not** silence studio chat or microphones. Warnings count only from the walking page.
A PubCast restart empties the waiting room, and a stay cut short that way does not count. Boot still needs no
warnings, and lasts until PubCast restarts, which can be longer than a day.

Her personal-mute, room-mute and chat-ban rules were **not built** at that point; they were built 2026-12-06 (see "Added after that: mutes and the chat ban" below).

### Added after that: the tune-up and the talking-to (22:28)
Reason: Josie's definitions (section 8, "Night"). Commit `bcaae483`.
Changed: `main.py`, `modules/positions.py`, `modules/positions_routes.py`, `modules/host_control.py`,
`modules/cricket_line.py`, `static/world_walk.html`, `static/cricket_line.js`, `static/positions.js`,
`tests/test_positions_live.py`. Previous versions are in git at `f107245d`.

What it does:
- **Tune-up:** no timer. The picture and avatar controls stay usable; they can walk in that picture but use no door.
  Others don't see them and they see nobody. They come back with "I'm sorted: take me back"; staff can also bring
  them back. Never a warning. A restart ends it.
- **Talking-to:** no timer; survives a restart. A private typed conversation in both Crickets. Held by the owner, a
  host or director, or someone one of those appoints; if the owner sent them, only the owner or the owner's appointee.
  Ends only by "Let in: it was a glitch" (counts for nothing), "Let in: last warning" (shows and keeps her sentence)
  or "Let go for the day" (temporary ban until local midnight).

Readings made by Claude, **[C]**, hers to change:
- "Host" includes the director. Moderators and the security manager can send, but hold a talk only if appointed.
  Her older waiting-room notes also named security for talks.
- Letting go from a talking-to needs no earlier warnings.
- A talk counts as a warning (and a cool-down sat out) only when it ends in a last warning.
- No automatic permanent ban after a last warning: staff see "Had a last warning on <date>"; the owner decides.
  Her warning sentence says "permanently banned", which hosts cannot do.
- "Ban for a day" is still 24 hours; only letting go ends at midnight.
- Wording that is Claude's: "Someone will come and talk with you. There is no timer.", "Nobody can see you, and you
  don't see them. Sort out your avatar with the controls, then come back.", "Banned for the rest of the day, not
  permanently.", and the button names.

Tested: Cricket and position checks on the real server and real Chromium pages (35 passed, then the tune-up browser
check passed again after more assertions were added); older features (76 files): 630 passed, 1 failed (the same one),
2 skipped. One earlier check was changed on purpose: its second warning is now a second time-out, because a
talking-to no longer counts as a warning by being sent. Not tested: Windows, real phones, screen reader, crossing
midnight.

Limits: talking is typed only (no voice, nobody walks into the room). The appoint list offers people who are on the
walking page then. The waiting room still does not silence studio chat or microphones.

### Added after that: the two system warnings, and Freeze (22:50)
Reason: Josie's answer (section 8, "22:50"). Commit `e1994fb9`.
Changed: `main.py`, `modules/governance_routes.py`, `modules/host_control.py`, `modules/positions.py`,
`modules/positions_routes.py`, `static/cricket_line.js`, `static/positions.js`, `static/world_walk.html`,
`static/world_walk_live.js`, `tests/test_positions_live.py`. Previous versions are in git at `a9559c4a`.

- Her words used on screen: "You are misbehaving." and "This can't continue."
- "Ban for a day" stays 24 hours, as she answered. Letting someone go after a talking-to still ends at midnight
  (her "rest of the day"). [C] reading: her answer was about "Ban for a day" only.
- [C] Both messages (not just one) before Freeze, time-out, talking-to or Boot, following her ladder.
- [C] "Verbal warning" built as a written on-screen message; nothing is spoken aloud.
- [C] "Frozen" built as: can see and hear, cannot move or use doors, until unfrozen or sent to the waiting room.
  Chat is not silenced. It is on the walking page only, and a restart of PubCast ends it.
- [C] The owner, and anyone given "ban", need no warnings first (as with the day ban). A tune-up needs none.
- [C] Warnings count for the same day, by the host computer's clock.
- RAN: Cricket and position tests, 36 passed (real server, real browser). Older set: 630 passed, 2 skipped,
  1 failed (`tests/test_admitted_guest_recording_browser.py`, failing before this work).
- NOT RUN: Windows, real phones, screen reader, crossing midnight. A person who is only in studio chat, not on the
  walking page, cannot receive a warning, so staff cannot Boot them until they do (the owner can).

### Added after that: mutes and the chat ban (2026-12-06)
Reason: Josie's 18:24 words of 2026-12-04 (section 8, "Later again, on muting and banning") and, 2026-12-06 09:36,
"I would love to get the communication network up and functioning." Commit `473d3200`.
New: `modules/speech_limits.py`, `modules/mute_routes.py`, `tests/test_speech_limits.py`, `tests/test_speech_limits_live.py`.
Changed: `main.py`, `modules/hub.py`, `modules/chat_rooms.py`, `modules/governance.py`, `modules/governance_routes.py`,
`modules/participant_audio.py`, `modules/positions.py`, `modules/positions_routes.py`, `static/cricket_line.js`,
`static/world_chat_widget.js`, `static/world_chat.css`, `static/positions.js`, `tests/test_positions_live.py`.
Previous versions are in git at `e1994fb9` (copies of the changed files also in /tmp/prevspeech in that session).
A new routes file first overwrote the existing `modules/speech_routes.py` (speech-to-text/text-to-speech) by name
clash; it was restored from git before anything else ran (`git diff` on it is empty) and mine is `modules/mute_routes.py`.

What it does:
- **Personal mute:** any signed-in person presses **Mute** beside another person's chat line (World Chat page and host
  line). Their lines are not sent to that person any more, nor in reloaded history. Nobody else is told. Kept in
  `speech_limits.db`. Listed in the Cricket under "People you have muted" with Unmute. System lines are never hidden.
- **Staff and owner mute** (the existing switch, now "Muted"): chat refused as before, and now the guest's microphone
  frames are read and counted but not passed to the production mix (`participant_audio.SILENCED`).
- **The owner's mute is the owner's:** staff can neither lift it nor mute again over it ("The owner made that
  decision. Only the owner can undo it."). The switch reads "Muted by the owner" and is greyed for staff.
- **Chat ban:** new authority `chat_ban` ("Ban someone from chat, and lift it"), in no preset: the owner's unless given
  by name. Text only, microphone untouched, kept across restart, in the log as CHAT_BAN / CHAT_UNBAN. The owner's ban
  is the owner's to lift. Cricket: "Banned from chat" switch beside the person, and a "Banned from chat" list.
- Chat is refused for muted or banned people on every road in: the page's send, the keyed and unkeyed sockets.

Readings made by Claude, **[C]**, hers to change:
- "Mute someone" by host, moderator or security = the existing room mute, now also silencing the microphone. Her words
  give the owner "mute somebody for the whole room, making them unable to speak at all" and separately "ban them from
  chat"; I built the owner's mute as the same switch with extra protection, and the chat ban as its own, longer lasting,
  text-only thing. If she meant staff to have only chat mute and the owner alone to silence the microphone, that is a
  small change.
- This answers the open question "Should the owner's mute be protected like the owner's boot": built as yes.
- A personal mute hides chat lines only. I found no voice between people walking in the world in the code (the only
  microphone path found is a guest's microphone into the production mix); so there is nothing else to mute for yourself.
- A staff or owner mute still ends when PubCast restarts (as before). A chat ban and a personal mute do not.
- All four positions can mute (already so); none gets the chat ban.
- Words that are Claude's: "Muted", "Muted by the owner", "Banned from chat", "Let back into chat", "People you have
  muted", "Only you don't hear them. Nobody else is told.", "You are banned from chat, so this was not sent."
- Two earlier checks were changed on purpose (switch name "Chat muted" to "Muted"; "can chat again" to "can speak again").

RAN (Claude's Linux workspace, real `uvicorn main:app` with sign-in required, real chat/audio sockets, real Chromium):
- Cricket, positions and speech suites with the audio suite: 53 passed. New: 6 rule-level, 3 on the real host
  (personal mute with three people on real chat sockets; staff and owner mute with a real audio desk and microphone;
  chat ban with a real microphone, both chat roads, and a position holder given the ability), 1 in real pages.
- Older features (76 files): 630 passed, 2 skipped, 1 failed
  (`tests/test_admitted_guest_recording_browser.py::test_independently_admitted_guests_mix_record_reconnect_and_export`,
  failing before this work too).
- Screenshots looked at: owner's Cricket (switches and list), host's Cricket ("Muted by the owner" greyed).
NOT RUN: Windows and PowerShell 5, real phones, a real microphone, a screen reader, restarting the whole host with a
chat ban or personal mute in place (only tested at the module level), more than a handful of people.

Limits: someone only in studio chat (not on the walking page) is not in "People here", so staff cannot mute or chat-ban
them from the Cricket (the routes accept it). Nothing silences a person's microphone in the waiting room.
Warnings still reach only the walking page.

### Added after that: the desk fixes (2026-12-07, branch `claude/cricket-desk-fixes-2026-12-07`)
Written by Claude Opus 5.5. This branch starts from `claude/cricket-network-2026-12-04` at `5eafa795`; that branch
is not changed. Neither is in `main-assembly` yet. Conversation record: `handoffs/transcripts/2026-12-07_CRICKET_DESK_FIXES.md`.

Reason: Josie was away from her laptop and asked what we could do that night. Claude ran made-up situations through
`modules/cricket_line.py` and found the problems below. She answered "Go" (21:42; the rest of her message was cut off).

Problems found (checked by running the code with made-up reports, before any change):
1. A staff reply like "One moment" marked a request Answered and dropped it below everyone still waiting; when the
   person wrote back, the wait restarted from zero, behind people who asked after them.
2. "PubCast keeps freezing", "It locked up", "The program quit", "Nothing is working", "The studio went black" were
   ranked simple. "Why am I frozen?" (staff Freeze) and "crash course" were ranked mission-critical.
3. A crash told in a later message ("Now the whole program crashed") left the request simple.
4. "Someone keeps muting my mic", "My microphone keeps cutting out", "Who is turning off my mic?" were not linked as
   possibly the same problem, so her three-report rule could never start from them.

What changed (`modules/cricket_line.py`, `static/cricket_line.js`, two test files; previous versions in git at `5eafa795`):
- **Still working on it**: a new desk button beside **Answered** (the old **Answer**). Sends the typed words, or
  "Still working on it." if nothing is typed; the request stays waiting in the same place; the card reads
  "<name> is working on it". Written in the security log as CASE_STILL_WORKING. Staff only (403 for anyone else).
- A person writing back keeps the place in line they had from the start. Their wait is never restarted.
- Crash words widened and a list of phrases that are not failures added (`_CRITICAL_WORDS`, `_NOT_FAILING`).
- A person's later message can raise urgency, never lower it; written in the log as CASE_URGENCY by "system".
  Staff can still set any urgency.
- Jeremy Cricket's matching treats mic/microphone, mute/muting/cutting out/turning off, audio/sound/can't hear,
  cam/camera, crash forms, freeze forms, and anyone/everyone as the same word (`_SAME_PHRASE`, `_SAME_WORD`).
- The line's file gains one column, `working`; an older file is upgraded on start and keeps everything.

Readings made by Claude, **[C]**, hers to change:
- The button words "Answered" and "Still working on it", the stock message "Still working on it.", and the note
  "They keep their place in line."
- Keeping the first place in line applies even after a full answer, until the request is closed. So a follow-up
  hours later goes near the front. If she wants that only within a time window, it is a small change.
- "Still working on it" does not count as a turn in the small/important alternation.
- "Still working on it" can be pressed on an Answered request too; it puts it back to waiting.
- The word lists are Claude's. Every phrase checked is in `tests/test_cricket_line.py` (CRASHES, NOT_CRASHES).
  Being frozen by staff is not a crash; "my avatar is frozen" still counts as one.
- Matching is still a guess shown to staff as "may be the same problem (not confirmed)". The three-report
  investigation itself is still not built.

RAN (Claude's Linux workspace, Python 3.11, real `uvicorn main:app` with sign-in required, real Chromium):
- `tests/test_cricket_line.py` and `tests/test_cricket_network.py`: 73 passed (16 new phrase checks pass as
  mission-critical, 16 as not; plus five new rule tests).
- New real-page test `test_desk_fixes_through_the_real_pages`: a guest sends a request through her Cricket; the
  owner presses **Still working on it** on the host line; the guest sees the words and still "Waiting"; the
  request stays above a later one; she types "Now the whole program crashed" and the owner's card turns
  Mission-critical and moves to the top; three mic reports show "May be the same problem as 2 others".
  Screenshots looked at.
- Cricket, speech-limit, two-player and door tests together: 100 passed.
- `tests/test_positions.py` with `tests/test_positions_live.py`: 3 failed, 19 passed, **and the same 3 fail on
  `5eafa795` without these changes** (409 session name already open, client id already in use, a ban answered 200).
  Each of the 3 passes when run alone, with these changes. They interfere with each other on a shared server; not fixed.
- Full test folder (4,062 tests): the run was stopped by Claude's 50-minute limit after 3,435 results, before pytest
  printed its summary. Failures were named by matching their positions to the collected order. 13 failed, none in
  a file that mentions the Cricket or loads the walking page or host line (the only pages with `static/cricket_line.js`):
  - 4 in `test_positions_live.py`: 3 fail identically on `5eafa795`; the 4th (waiting-room warning, then day ban)
    passes alone with these changes. All 4 pass alone.
  - `test_admitted_guest_recording_browser.py` (failing before this work, as recorded on 2026-12-04).
  - `test_participant_audio_browser.py` and `test_clacker_recording_browser.py`: fail identically on `5eafa795`.
  - `test_2i_format_matrix.py` m4a, mp4, mov: the test browser here is Chromium's headless shell; not compared.
  - `test_recording_integration_browser.py` panic and `test_recorded_sync_browser.py`: pass alone with these changes.
  - `test_recording_modes_e2e.py` data-only: once a sound file came out 7.06 s against a 7.0 s limit; passed on rerun
    with these changes, and once without them.
  - Of the 627 tests never reached, the 7 files that mention the Cricket or the walking pages were run on their own
    with these changes: all passed (57 here, plus `test_speech_limits_live.py` and `test_two_player_world.py` in
    the 100 above). The other 80 files were not run.
NOT RUN: Windows and PowerShell 5, a real phone, a screen reader.

### Added after that: the Cricket answers from the manual (2026-12-08, same branch)
Written by Claude Opus 5.5. Plan item "The user manual and how do I" — the **Tell me** part only.

Josie's words (2026-12-08):
> "Yes, that question has been answered for some time now. It's a procedural question, very simple. I mean, for
> fuck's sake, give them the answer because it's written down in the damn manual. You know, not to say that the
> cricket can't have a little bit of personality or something, so they don't have to read, you know, technical
> type. But in essence, yeah."

> "I want the crickets to feel like the college TA, you know, who's a couple years ahead of you in school, but
> you're still peers, but, you know, knows the layout a lot better than you. But doesn't show it off, just is happy
> to point out the right direction. If you're wondering where you can get something printed or get a copy."

What it does (`modules/cricket_manual.py`, new; `modules/cricket_line.py`, `static/cricket_line.js`):
- A **Help me** request that reads as a how-to question, or quotes a message from "If something goes wrong", is
  matched against USER_MANUAL.md (next to main.py, or where PUBCAST_MANUAL points). No AI, no internet.
- If one entry clearly answers, the person's own Cricket replies at once with that entry's "How to reach it" and
  "How to use it" (or the one "goes wrong" line), word for word with the bold marks removed, inside a friendly line
  before and after. If two entries fit about equally, it gives the first and names the second.
- The request counts as Answered. Writing back sends it to people, keeping the first place in line.
- Never answered by the manual: anything but Help me, anything ranked mission-critical, anything naming a person.
- Hosts are not pinged for a request the manual answered; they are pinged once if the person writes back.
- Log: CASE_MANUAL_ANSWER (which entry) and CASE_MANUAL_MISS (the words of a how-to question it couldn't answer, so
  the manual can grow).
- The manual is read again whenever the file changes. With no manual file it answers nothing and all goes to people.

**Where the manual is:** USER_MANUAL.md is on `main-assembly`, not on this branch. Until this branch is merged there
(or PUBCAST_MANUAL is set), this branch's Cricket finds no manual and behaves exactly as before.

Readings made by Claude, **[C]**, hers to change:
- The Cricket's lines, written for her TA description: "Sure, here's where that is." / "Yep, that one's a little
  tucked away." / "Oh, that's over here." / "No problem, here's the way." For a message on screen: "Oh, that
  message. Here's what it means." / "Yeah, that one trips people up." / "Ah, I've run into that one." Then
  "It's in the manual under “…”:" and the closer "Did that get you there? If not, just write back and I'll find
  someone who can sort it out." All in `OPENERS`, `OPENERS_FOR_A_MESSAGE`, `CLOSER` at the top of the file.
- The answer is the manual's words, not a friendlier rewrite of them, so nothing drifts from the one authority.
  The friendliness is only in the lines around it.
- The matching rules and thresholds. 33 sample questions against the real manual: 21 answered, 12 to a person,
  none answered with a wrong entry, except that "how do I record a take" gets "Pausing a take" (with "Rendering a
  data-only take" named), the closest entry the manual has; there is no recording entry yet.

Not built: **Show me** (point at the control) and **Take me there** (walk or teleport), which need the systems map;
answering a follow-up question inside a conversation; the "every step names a real room or control" check.

RAN (Linux, Python 3.11, real `uvicorn main:app` with sign-in required, real Chromium):
- `tests/test_cricket_manual.py` with a sample manual, and its real-manual test with PUBCAST_MANUAL set to
  main-assembly's USER_MANUAL.md (including the 2026-12-07 desk entry): all passed.
- `tests/test_cricket_manual_live.py` (new), with the real manual and with the sample: passed both ways. A guest asks
  "How do I freeze someone?" on /walk and gets the answer in her Cricket; "Where is the bar?", a mic complaint and a
  crash go to people; the owner's desk shows hers Answered; the hosts were pinged for the others and not for her;
  she writes back and it reaches a person with one ping, and a second write-back does not ping again. Screenshots
  looked at.
- Cricket, network, speech-limit, two-player, doors, private, walking-page and positions rule tests: 164 passed,
  1 skipped (the real-manual test, no manual on this branch). The 4 positions live tests that fail together pass
  one at a time, as before.
NOT RUN: the full test folder again; Windows and PowerShell 5; a real phone; a screen reader.

Josie's mute rule, 2026-12-08 00:48 (her words, recorded here; nothing changed for it tonight):
> "If any user wants to mute somebody except the host, they're allowed. But them muting somebody on their computer
> does not mute them for everyone else. It's that simple. However, if the user, if the host, if the owner does it,
> or someone the owner is given authority to, that may, if they so decide, mute that individual for everyone."
Compared with what is built: muting for yourself exists for anyone and affects nobody else, but covers chat only,
not their voice; it currently lets anyone mute the owner and staff too. Muting for everyone belongs to the owner,
host, director, security manager and moderator (positions the owner gives). Open question put to Josie: whether
"except the host" means nobody can mute the host for themselves.

## To-do, 2026-12-05 (added by Claude Sonnet 5.5)

Her words are in section 8 below, under 2026-12-05.

1. [Josie] Look at the GitHub account: the automatic checks fail in a few seconds without starting.
2. [Josie decides] Switch off, or keep, the automatic checks "Camera Cadet integration gate" and "Rust receiver
   authority gate". In a browser: repository, Actions, click the check's name, the three-dot button,
   Disable workflow. Claude tried to switch them off; the session's permission check refused it. Nothing was changed.
3. [Claude, DONE 2026-12-06, commit 473d3200] From her 18:24 words: personal mute (only for the person muting), room-wide
   mute (host, moderator, security, owner), chat ban. Her readings to check are in the ledger above.
4. [Claude, waiting for her GO] Let the system warnings reach someone who is only in studio chat. Today they
   reach only people on the walking page, so staff cannot Boot a chat-only person.

RAN 2026-12-05, on Claude's own Linux workspace (not GitHub, not Windows):

- Camera Cadet check steps, main-assembly at 4c211415, Python 3.11: compile passed; tests 25, 14, 4, 10, 5
  and 12 (70 in all) passed.
- Rust receiver check steps, rust-receiver-authority-2026-12-05 at 4143137f, cargo 1.97.0: dependency fetch
  passed; 6 receiver tests passed (11 filtered out by the check's own filter); ws_renderer built.
- NOT RUN: the newer branches claude/camera-cadet-live-2026-12-05, claude/renderer-continuous-2026-12-05 and
  participant-audio-generation-fix; any Windows run; any real camera picture.

## 7. Open decisions

- Answered 22:50: Boot needs a warning first. Still open: should Boot end after a day? Today it lasts until restart.
- Answered 22:50: "Ban for a day" is 24 hours. Should letting go from a talking-to stay "until midnight"? It does today.
- Should the security manager be able to hold a talking-to without being appointed?
- Move this code into `main-assembly`? It is on this branch only. The manual there says so in every entry.
- Should the owner's mute be protected like the owner's boot (only the owner undoes it)?
- Correct the DRAFT authorities in section 2.
- How much may automatic security do on its own? [C] suggestion: follow the Pub Manager rule (reversible steps
  alone only when time is short; permanent ones always a person).
- Can a personal Cricket ever change a control when asked? Until decided: it does not.
- Does owner and host direct access to Jeremy stand?
- Does a guest outside the door get a Cricket? Interim: no; Knock and "Ask to speak with the host" stay.

## 8. Josie's words, 2026-12-04 afternoon

> "Yes, Jeremy can talk to E.T. if they need to. Jeremy can talk to anybody. Jeremy has to talk to pretty much
> everybody at some point. But the difference is, like, Jeremy's time is valuable. So typically Jeremy talks to
> other people. Other people don't talk directly to Jeremy, except for Alex and the pub manager and EP. You know,
> EP as the orchestrator and engine control operator and the AI. Most everyone else is filtered through by Jeremy
> Cricket, who helps determine the order of importance and urgency. We just have to make sure that a somewhat
> trivial task doesn't constantly and permanently get buried under tasks that are more important, but that the
> tasks that, you know, like, aren't mission critical, let's say, still get attention and taken care of in a timely
> manner, you know, and aren't, you know, just like permanently put off. I mean, if the system's crashing,
> obviously that takes priority. But if the system is humming along normally, but there are still important
> decisions to make, even the important decisions, you know, can wait after a simple, reasonable request has been
> already waiting for, you know, 20 seconds while Jeremy's attention is needed to be elsewhere. They can take it,
> Jeremy can, you know, then make even an important task, not a mission critical task, but an important task, and
> make it wait another 50 microseconds. You know, while he looks at the" (message cut off here)

> "Well, you don't want them to bury the important tasks, but, you know, if you let the little tasks get buried,
> then you're still causing a systems crash because the system isn't working and nothing is happening."

> "No, procedural questions that can be answered by the manual should be handled by the crickets, and if the
> individual crickets have to elevate it to Jeremy Cricket will hopefully be able to look at the request and get
> some extra assistance if needed. You know, because he may have to. You may need a more highly elevated view to
> see some problems, which he has since he talks to all the crickets."

> "So yeah, Jeremy Cricket should be able to look at the request and identify whether it's like, okay, this is a
> question for the host, this is a question for security, this is a question for the owner, this is a question for
> Jeremy."

> "And all security questions, they don't necessarily have to go to Jeremy for an answer, but the security log
> should be updated. You know, with the system security log. I mean, yeah, the public doesn't need to see the
> security log. The user may want to, the owner and host may want to. The system obviously needs it, but there's
> no reason for that. But yeah, all questions and requests go to the security log. Go into the security log. So if
> there's been an incident, or if a question that has had to be raised to Jeremy for a decision, or to the host to
> make a decision on, say, booting somebody, you know, they can go through the security event log, and it can
> automatically highlight all events that relate to this incident. Or, if it can't automatically find them, at
> least all updates within the time and date range, or incidents of this, recent incidents of this type."

> "Well, if there's a username linked to the incident, there should be the person who reported it, or the system
> that reported it, and then it should be it should separately label the person or system that the report is
> concerning. Just like if Jack is acting up, and swearing inappropriately, or has ruined 3 takes, then, Jack's
> name is going to come up, because he's going to be specifically named and called out. One would hope."

> "Don't bother asking, because if there's a name, then the person will name them. If there isn't a name, then
> it's probably about a something. And then the bot should be able to determine if that something is caused by a
> someone, then they ask a further question, if that person isn't named. And if the person is named, they don't
> need to ask the question."

> "See, I mean, that's a great question to elevate to security. And if security, and if not security, Jeremy
> Cricket. And if security or Jeremy Cricket has gotten 3 other reports, just like of, you know, someone also
> screwing with their mics, you know, then they start looking into it, just like, is this a system error? Is this
> a hack job? Is this a virus? And they start going through that checklist. And eventually, if they say, okay,
> this originated from a command that came from this IP address who is hosting this individual, well, now it's
> linked to an account number. And then it has to be determined, is this something that they did intentionally?
> Or is this something, a virus that they caught and are spreading unknowingly?"

> "What are the best practices in similar systems for similar types of programs? What do they do? Let's consider
> emulating that."

### Later the same afternoon, on authority

> "Well, go through and refine them and make sure that there aren't any dead ends or redundancies, especially those created by systems or departments that we don't even have."

> "Yeah, exactly. Just the highest level stuff. Like everybody, all bootings should be run by the host. I mean, just like, if not for permission, just make them aware that it happened. And so that way the host always has a chance to intervene. And all password stuff. I mean, basically, like, whatever he doesn't delegate away goes to him. After Jeremy, of course, don't ask the host how to turn on the console, but maybe you need to ask the host what the password is for the control room if the host isn't around and the owner hasn't delegated that responsibility to anybody else."

> "Most of the time, there will be no host. The host is just a position we invented for events. Like, the director is basically the host when you're doing a shoot. And the host is basically the director when you're just having a social gathering or a different sort of event. But if neither is really going on, then it's all to the owner."

> "All user end responsibilities go to the primary owner of the program that is running the session, unless they are delegated away."

> "and under them a director or host or security manager or moderator. All of these are going to be positions with preset authorities that can be assigned to people. But that doesn't mean that the owner is giving away their ability to take authority over those decisions."

> "Well, there are two types of security. There's the automatic system security, and then there's security like a moderator or a real person who is heading security, because maybe there's an event that's going to be rather involved. A lot of people, checklists, different sort of thing, who knows? I mean, if you're doing a shoot and you end up having to manage 15 people, you might want someone in charge of that. Especially if you're doing multiple people over multiple different sessions simultaneously to collaborate. Yeah, you'll want somebody in charge of that, making sure the lists and people, nobody's causing problems."

> "Right, so all that has to do is the owner would presumably be hosting multiple sessions, or multiple owners are hosting multiple sessions, and one person is given authority in all of them and hopping between them, managing the situation because it's all collectively for the same cause."

> "Right, and if one owner is hosting 3 different sessions, then they need to give that same person security authority in each session, so they have to give it to them 3 different times in 3 different places. And if they do that position regularly, then they can save them and auto-assign them whenever they're logged in."

> "Absolutely." (to: the owner ticks which sessions a saved assignment covers, with "all my sessions" as one choice)

> "I love it. Codify it, code it, integrate it."

> "Yes, and make sure that the UI, that at least a basic UI is already in place in functions, because I don't want available functions to not be able to be implemented because there's no button to push. So even if I change it later, make a rudimentary AI that's hopefully in line with the style that we already have going. But yeah, don't spend too much time on it because I'm probably going to change it. But, you know, make the effort to make it look in line and maybe my job easier by having something that I'd agree, this is a good idea, this makes sense, this is clear, cogent, simple, and all I want is I want it in a different color, perhaps. Thank you."

> "Oh, and just so you know, if it's somehow pertinent, and it may not be, they don't have to be buttons. They can be switches or dials or sliders, toggles, you know, just whatever your judgment tells you is best to most simply, efficiently, and accurately administer control over said feature ability."

> "And please don't forget to make any updates to the official manual as to the presence of these new features and abilities, and the how to reach them and how to troubleshoot them."

> "Well, after you update Pubcast with these features, create an MD file in main assembly. This file is intended to be separate, and it's going to be the official user manual. And go ahead and, without entering anything else, just put in this entry, and we'll make sure in the future that it is placed appropriately according to the table of contents, which does not exist yet."

> "Well, make an entry for every feature and function that you were working on. It's the user manual. So if you're working on multiple things that someone might need to know how to do it within the program, then yes, you're responsible for making sure that information is in the manual and is accurate, current to your contribution, your current contribution. We should add this to the workflow overall."

> "And make sure every entry is signed and dated by the AI or person or entity that submits it, so we can easier track its creation and other information we may need later."

### Later again, on muting and banning (not built yet)

> "any user, any guest can mute any individual that they want, only to them though, not to the whole room. Only the host, moderator, or security can mute someone. And obviously, it goes without saying, the owner can mute somebody for the whole room, making them unable to speak at all. And then also ban them from chat. And also kick them back into the waiting room for either a timeout, a tune-up, or a talking to, or boot them from the entire event. And banning should be up to the owner. Only the owner should be able to permanently ban somebody. But security should be able to ban somebody for the session. Be able to ban them for 6 hours. Maybe the day. I don't know."

> "Yeah, change that. Security and moderators should not be able to permanently ban somebody. Not automatically. Like, any privilege the owner can give to anybody. But in the automatic setup, in the presets for the privileges different positions get, only the owner should be able to permanently ban for now. If they want to give somebody else that power later, that can be up to them. I think it's probably better this way, though."

### Evening, on the waiting room and the day ban

> "Yes, they should be able to boot somebody to the waiting room. And let's say they can ban somebody for a day."

> "But only after multiple violations on the same day, and only after a cooldown period with explicit warnings in the waiting room."

### Night, on the tune-up and the talking-to

> "A tune-up would be if there is an error with the avatar that's creating a technical problem, and the person just needs some alone time to sort out the issue. Perhaps there's an item that's interfering with the rest of the avatar, or something of that sort. A talking to means they have to sit in the waiting room until the host or someone appointed by the host can go talk to them and say, was this a glitch? What is going on? Well, look, this is what has to happen now. This is your last warning. If this continues, you're going to be permanently banned. And then they can either be let in or they'll, let them go. And if they just let them go, they'll be banned for the rest of the day, but not permanently."

**22:50**

> "It should be 24 hours. And boot, yes, boot should get a verbal warning too. It doesn't necessarily have to be, it doesn't necessarily have to happen in the waiting room, but there definitely needs to be a warning before we escalate to that level, because the levels of discipline, you know, just are system message, a message from the system, you know, that you are misbehaving, and a second message that, you know, just like this can't continue. And then after that, you might be frozen, or you might be booted to the waiting room, where you're given a talking to, and if it persists after that, you're banned."

2026-12-05, 12:56, answering whether the Camera Cadet check should only run when she starts it:

> I don't know, just do whatever you think is best. And can you bundle it with a couple of other tasks to make it a to-do?

2026-12-06, 09:36, with nothing else in the message:

> I would love to get the communication network up and functioning.

## 9. Outside practice consulted

- Ranking and "when in doubt, higher": https://www.pagerduty.com/resources/incident-management-response/learn/incident-priority-matrix/ and https://www.atlassian.com/incident-management/itsm
- Security log fields: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- Reports about people: https://discord.com/safety/360044103651-reporting-abusive-behavior-to-discord
- Limits of IP evidence: https://www.cyber.gov.au/business-government/protecting-devices-systems/hardening-systems-applications/network-hardening/geo-blocking-in-context-realities-risks-and-recommendations
- Appeals: https://www.tspa.org/curriculum/ts-fundamentals/content-moderation-and-operations/user-appeals/

## Sources read for this plan

- `handoffs/CRICKET_CORPS_NETWORK_2026-12-03.md`, `PUBCAST_CROSS_SYSTEM_DESIGN_2026-12-03.md`,
  `REALITY_OPERATOR_ROADMAP_2026-12-03.md`, `DIRECTOR_AND_DRONE_DESIGN_2026-12-03.md` (Cricket lines only).
- `handoffs/transcripts/2026-12-03_CONVERSATION_RECOVERED_PARTIAL.md`. **Partial**; the morning is not word for word.
- Drive: the Sept 22 Cricket Corps addendum and its `-4` copy, and the Sept 22 clarifications. Copies `-1` to `-3`
  and packet files `00` to `06` were not read.
- Josie's walkie-talkie design, 2026-11-23: basic help, escalate to Jeremy, flag security, ask for the host, all
  privately.
