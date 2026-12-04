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
| User manual | **None found.** |
| Appeals | None. |
| Virus or intrusion scanning | None found. |
| Logs | `audit_log` in `modules/governance.py` (who did it, who it was about, tamper chain, readable by host and owner). Also a production event log and a host tracker log. |
| Address (IP) with an action | Not found stored. The sign-in routes use it for rate limiting only. |
| Cutting someone's mic | Mute and solo buttons on the production mixer page (`static/production25d_audio_panel.js`). **It runs in that browser; no record of who pressed it was found.** Governance "mute" is logged and blocks chat. |

## 2. Rules, refined so none ends at something that is not there

### Who handles what
- **[J]** Procedural questions the manual can answer are handled by the person's own Cricket. It raises them to
  Jeremy Cricket only if needed. Jeremy Cricket has the wider view and can get extra help.
- **[J]** Jeremy Cricket identifies whether a request is for the host, security, the owner or Jeremy.
- **[J]** Jeremy can talk to anybody. Only Alex, the Pub Manager and E-Pete talk to Jeremy directly; most others
  are filtered through Jeremy Cricket. (Sept 22 also gave owner and host a direct line. Claude assumes that
  stands; Josie has not said.)
- **[J]** Dec 3 chain: Cricket, Jeremy Cricket, Jeremy, Pub Manager, user. It stays as the design.

Where each goes **until the missing piece exists** [C]:

| Request | Goes to | Why |
|---|---|---|
| How do I | Host (later: own Cricket from the manual, then Jeremy Cricket) | No manual yet |
| For the host | Host. If the host is the one asking, the owner | |
| Security | Host and owner, logged, labelled security | No security account |
| For the owner | Owner only | |
| For Jeremy | Host and owner, labelled "for Jeremy"; the receipt says so | Jeremy cannot receive it |
| Action needing permission | Pub Manager's approval queue | Exists |
| System fault | Host and owner at top level; engine diagnostics attached later | E-Pete takes no messages |
| Maintenance | The same desk | No Jeeves |
| Department matter | The account assigned in the open slate; otherwise host | |
| Appeal of a decision | A message to the owner through the same line | No appeals body needed [C] |

- When host and owner are the same person, they get one card, not two. [C]
- Nobody online: it stays waiting, the person is told, nothing expires. [C]
- There is nobody above the owner. A complaint about the owner is logged and the person is told that. [C]
- A complaint about a host goes to the owner only, and is hidden from that host in the log. [C]

### Order of attention
- **[J]** Mission-critical (the system crashing) comes first.
- **[J]** A simple reasonable request that has waited about 20 seconds goes ahead of an important, not critical,
  one. Little tasks must not be buried, and important ones must not be buried either.
- **[C]** After one waited small request, an important one takes the next turn, so a pile of small ones cannot
  hold it back.
- **[C]** Within a level, longest waiting first. Unsure between two levels: take the higher.
- Urgency decides the order, not the category.

### The log
- **[J]** All questions and requests go into the system security log. The public never sees it. The user, owner
  and host may want to; the system needs it.
- **[J]** Who reported (person or system) is recorded separately from who or what it concerns.
- **[J]** For an incident or a decision such as booting someone, highlight all related events; failing that,
  everything in the date and time range, or recent incidents of that type.
- **[C]** Use the existing governance `audit_log`. Do not add another log.
- **[C]** The words are kept once, with the request. The log entry carries time, place, who, concerning whom or
  what, kind, request number and linked incident, and opens the words for those allowed.
- **[C]** Related events are labelled "linked", "same time" or "same type".
- **[C]** The reported person is not told who reported. A person sees their own entries; owner and host see the
  log, with the complaint exceptions above.
- Retention: keep everything for now. Nothing is deleted.

Gaps in the existing `audit_log` to close first:
1. No address, linked-incident or concerning-system field beyond actor, target and free text.
2. The tamper chain covers entry number, time and details only, so a changed actor or target would not show, and
   nothing found checks the chain.
3. A host may submit a different name as the actor on governance actions (`bound_actor` override in
   `modules/route_security.py`). The signed-in account should be recorded as well.
4. Reading the log is not recorded.

### Names
- **[J]** If a name is given, do not ask who it is about. If not, it is probably about a thing; ask who only
  after finding the thing was caused by someone.
- **[C]** Ask which, only when a name matches two people. Accept "I don't know".

### Investigation
- **[J]** Unknown culprit (someone cutting a mic): raise to security, otherwise Jeremy Cricket. With three other
  similar reports, work the checklist: system error, hack, virus; trace the command to an address, then an
  account; decide whether it was on purpose or something caught and spread without knowing.
- The host hears of **each** report at once and can unmute. Three starts the investigation, not the help. [C]
- **[C]** Count different people. Watch for several people piling on one.
- **[C]** Allow "someone else was using their account". Say a command "came from this account", not that the
  person did it. The signed-in account is stronger evidence than an address.
- **Dead end today:** the mixer mute is not recorded, so there is no command to trace. Record each mute and unmute
  with the signed-in account, time and address before building the trace.
- **Dead end today:** PubCast cannot inspect anyone's computer. "Is it a virus" is answered by a person asking the
  account holder, never claimed by the program.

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

1. [ ] **The private line and the Cricket on World Walk.** Built, not committed (see section 6). Still to change:
   order by urgency, the destinations in section 2, owner-only items.
2. [ ] **The log.** Close the four gaps, write every request to it, related-events highlighting.
3. [ ] **The user manual and "how do I".** English manual, derived index, Tell me / Show me / Take me (walk or
   teleport yourself), a check that every step names a real room or control. Start: saving, turning things on,
   finding places. Moved ahead of the desk so the first level can answer.
4. [ ] **Jeremy Cricket's desk.** Sorting into host, security, owner, Jeremy; grouping without losing who said
   what; order of attention; three-report investigation. Its code gets its own file name so the memory module
   keeps working untouched. [C]
5. [ ] **Mute record and trace.**
6. [ ] **A way for Jeremy to receive.** Then E-Pete to Jeremy.
7. [ ] **Session privileges.** Request to central Jeremy; grant or deny; recheck on role change; revoke at once.
8. [ ] **Cricket identities and cartridges.** Retention and visibility need Josie's decisions first.
9. [ ] **Cadets**, then **Camera Cadet** (the Cadet chooses the shot; Alex on matters of the heart).
10. [ ] **Maintenance worker (Jeeves), specialists, the Nudge.** Not destinations until built.
11. [ ] **Acceptance.** Sept 22 scenarios, offline, revocation, restart, and the Windows laptop.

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

## 6. State of the work

- The private line (`modules/cricket_line.py`, `static/cricket_line.js`, two test files, small edits to `main.py`,
  `world_walk.html`, `world_walk_live.js`, `host_line.html`) passed its own 8 tests, including a real two-person
  browser run. **It is not committed.**
- The check on older features was interrupted at about three quarters, with one failure not yet identified.
- Not tested: Windows and PowerShell 5, phones, a screen reader.
- It does not yet follow section 2: it orders security first then longest waiting, has no owner destination,
  writes nothing to the log and records no "concerning".
- This refinement changed this document only.

## 7. Open decisions

- What belongs to the owner and not the host? [C] suggestion: complaints about a host, appeals, accounts and
  permissions.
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
