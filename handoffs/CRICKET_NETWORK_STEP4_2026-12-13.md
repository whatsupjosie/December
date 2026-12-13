# Cricket network, step 4: the investigation at three reports, and linking a connection to an account (2026-12-13)

For a cold reader. Branch: `main-assembly`. Task: "Build the Cricket network into PubCast". Written by Claude Opus 5.5. Earlier steps: `handoffs/CRICKET_NETWORK_STEP1_2026-12-13.md` to `handoffs/CRICKET_NETWORK_STEP3_2026-12-13.md`.

## What the user asked for (her words, unchanged)

2026-12-04 (handoffs/CRICKET_PLAN_2026-12-04.md): "See, I mean, that's a great question to elevate to security. And if security, and if not security, Jeremy Cricket. And if security or Jeremy Cricket has gotten 3 other reports, just like of, you know, someone also screwing with their mics, you know, then they start looking into it, just like, is this a system error? Is this a hack job? Is this a virus? And they start going through that checklist. And eventually, if they say, okay, this originated from a command that came from this IP address who is hosting this individual, well, now it's linked to an account number. And then it has to be determined, is this something that they did intentionally? Or is this something, a virus that they caught and are spreading unknowingly?"

## What now works, and where

| What | File |
|---|---|
| Opening: when a new help or security report is linked by Jeremy Cricket with others as the same problem and three different people have sent them, one investigation opens for that incident. More people are added later. | `modules/investigation.py` (`Investigations.consider`, `INVESTIGATE_AT`), `modules/cricket_line.py` (`CricketLine.incident_people`; the report route calls `investigate`) |
| Where it goes: security (anyone holding `answer_security` in an open session, for that session's rooms) and the owner. With no one from security on duty it also goes into Jeremy's intake, and Jeremy takes his first look. Jeremy says on the host line that it opened, with no names or words. | `modules/investigation_routes.py` (`investigate`), `main.py` (`_security_on_duty`, `_investigation_opened`, wiring) |
| The checklist (her three questions) and the decision (system error, hack, on purpose from an account, a virus an account caught and spread without knowing, not found). The two that involve an account need its name. | `modules/investigation.py` (`CHECKS`, `OUTCOMES`, `check`, `decide`) |
| The trace: commands in the security log that reached those people, from 30 minutes before the first report, grouped by account and connection address (the address recorded since step 3), plus every account seen at that address. Paperwork lines are left out. It says "came from account", never "did it". | `modules/investigation.py` (`trace`, `accounts_at`, `reading`), GET `/api/cricket/investigations/{id}/trace` |
| Routes: GET `/api/cricket/investigations`, GET `/{id}/trace`, POST `/{id}/check`, POST `/{id}/decide`. Anyone else gets 403 on the list and 404 on one. Kept in `data/crickets/investigations.db`. | `modules/investigation_routes.py` |
| Security log lines: `INVESTIGATION_OPENED`, `INVESTIGATION_JOINED`, `INVESTIGATION_TRACED`, `INVESTIGATION_CHECK`, `INVESTIGATION_DECIDED` (the account named is the line's subject, so "same person" in the related-events view links it with that account's other lines). Each carries `incident=`, so they link with the reports. No one's words. | `modules/investigation.py`, `modules/investigation_routes.py` |
| The page: **Looking into it** in the Cricket panel, for security and the owner: who reported it, the checklist with Yes and No, **Trace the commands**, and **Decide**. | `static/cricket_line.js` (`renderInvestigations`) |
| Manual entry "Looking into a problem three people reported". | `USER_MANUAL.md` |

## How it was proved

- Before it went in: `tests/test_investigation.py` (4): three different people open it and one person three times does not; it is kept on disk; the trace groups by account and address and leaves out paperwork, self-acting lines, lines before the window and other people; the address lists its accounts; the reading never says "did"; checklist and decision checks; the Cricket line names the different people behind one problem.
- After it went in: `tests/test_investigation_live.py` on the real host, signed in, temporary data folder, stopped and started again. The steps are in the manual entry's Checked line. The same test failed on the code without this step (no route, no panel section).
- Not proved: anything pressed in a browser (none can be installed here); Windows; a real virus or hack. PubCast cannot look inside anyone's computer: deciding "virus" is the security person's call after talking with the account holder.

## Choices Claude made that the user may change

- Three *different* people start it. Her words say "3 other reports"; if she means four in all, change `INVESTIGATE_AT`.
- The trace looks back 30 minutes before the first report (`LOOK_BACK`).
- The outcome words.

## Next

Step 5: logging mutes and solos made on the production mixer, so the trace can reach them.
