# Cricket network: going back over the day's work and fixing what was found (2026-12-13)

For a cold reader. Branch: `main-assembly`. Task: "Build the Cricket network into PubCast". Written by Claude Opus 5.5
(AI, Anthropic). Built on `aba85ae` (another session's host-rule commit, which followed this task's `c110c33`).

## What the user asked for (her words, unchanged)

> "I want you to go over all of your work and find everywhere you may have cut corners. I want you to find every
> mistake and every opportunity to do better, improve code. And give us a better program to be proud of."

The work reviewed: steps 1 to 7d of the Cricket network (`90a6602`, `5247043`, `1c02649`, `c110c33`), their manual
entries and handoffs. Every fix below has a test that failed on the code before the fix and passes after it (RAN).

## What was wrong, and what changed

1. **Asking to see a memory told you whether it existed (security).** `POST /api/memory/access` answered 404 "There is
   no such memory" for a made-up id. Ids are made from a memory's own words, so anyone signed in could test a guessed
   sentence against what a character remembers. The ask no longer checks; Jeremy finds out when he raises it, which
   still refuses a memory that isn't there. `modules/memory_access_routes.py`.
   Test: `tests/test_memory_access_live.py::test_asking_does_not_tell_anyone_whether_a_memory_exists` (real server).
2. **The investigation's trace read only the newest 2,000 log lines.** On a busy evening the commands it looked for
   fell outside them and it said "That points to a system error", steering security the wrong way. It now reads every
   line since half an hour before the first report, and the accounts at an address from the whole log
   (`GovernanceEngine.get_audit_log_since`, `GovernanceEngine.accounts_at_address` in `modules/governance.py`;
   `modules/investigation_routes.py`; `main.py`). The list-based `accounts_at` in `modules/investigation.py`, which
   nothing used any more, was taken out. Test: the restart part of
   `tests/test_investigation_live.py::test_three_people_report_the_same_problem_and_security_traces_it_to_an_account`
   adds 2,500 later lines and traces again; `tests/test_investigation.py::test_the_whole_log_links_...`.
3. **Automatic security repeated itself under a flood.** It read the newest 1,000 lines; with more than that in ten
   minutes, its own "already said" line scrolled out of sight and it told the host again on every look (every five
   seconds), exactly when there is most trouble. It now reads everything in its longest window (ten minutes), with a
   ceiling of 50,000 lines so one look stays cheap. `modules/auto_security.py`, `main.py`.
   Test: `tests/test_auto_security.py::test_a_flood_of_lines_does_not_make_it_say_the_same_thing_again_and_again`
   (on the real security log).
4. **A connection the owner or staff signed in from was trusted for ever.** A shared connection (a café, a hotel)
   could then never be held, whoever guessed passwords from it. Trust now lasts 14 days from the last such sign-in
   (`TRUST_SECONDS`, `modules/security_holds.py`; a [C] number for the user to change). Test:
   `tests/test_security_holds.py::test_a_connection_the_owner_once_used_is_not_trusted_for_ever`; on the old code,
   15 days later it was still trusted.
5. **A Cadet's order with no holds ran in one go.** Up to 100 steps × 50 rounds of switches with no wait between them
   ran without giving way once, holding up the whole program until the end, and a hand on the switcher could not take
   it back part way. The Cadet now gives way after every step; an order repeated with nothing that takes time (no
   hold, cue or hold after each take) is refused, because every round would flash past at once.
   `modules/cricket_cadets.py`. Test: `tests/test_cricket_cadets.py::test_a_long_order_with_no_waits_...`.
6. **"let go CAMERA" logged a let-go that didn't happen** where the rehearsal cameras aren't running. It is now refused
   up front, as framing is. Test: `tests/test_cricket_cadets.py::test_letting_go_of_a_camera_is_refused_...`.
7. **Boot on every linked copy asked the copies one after another**, ten seconds allowed each, so one copy that was
   off held up every copy behind it. They are asked together; the answers keep the copies' order.
   `modules/linked_copies.py`. Test: `tests/test_linked_copies.py::test_one_press_asks_every_copy_at_once_...`
   (three copies each taking 0.4 s: 1.2 s before, under 0.9 s after).
8. **One account, two Crickets.** Account names are one account whatever the capitals (`modules/userdb.py`, COLLATE
   NOCASE) and the sign-in keeps them as typed, so "Sam" and "sam" got two Crickets in the same session and issuing
   one didn't retire the other. `modules/cricket_roster.py` now matches the person without regard to capitals.
   Test: `tests/test_cricket_roster.py::test_the_same_account_typed_in_other_capitals_keeps_one_cricket`.
9. **The open panel re-proved the Cricket's cartridge every 4 seconds** (several YAML files read and checked on every
   poll). It is proven once and again only when one of its .yaml files changes; a broken edit is still refused.
   Test: `tests/test_cricket_roster.py::test_an_open_panel_does_not_reread_the_cartridge_every_few_seconds`.
10. **Two routes nothing called**, `GET /api/cricket/manual` and `GET /api/cricket/systems` (step 1). The user: "A route
    that exists but that nothing calls doesn't count." Taken out; Show me and Take me there use `/api/cricket/place`
    as before. `ManualMap.copy()` and `.systems()` stay, used by `/place` and the tests.
11. **The machine copy's promise that a wrong manual entry "shows up" was kept nowhere**, because only the dead routes
    showed it. It is now a test over the real manual:
    `tests/test_cricket_manual.py::test_every_entry_that_sends_a_person_to_a_page_names_controls_that_page_has`. It
    found one wrong entry, this task's own: "Mixer mutes and solos in the security log" sent a person to /positions
    and named the studio's buttons, so Show me would light up nothing. The entry's "How to reach it" now names only
    what is on that page.
12. `UniversalMemorySystem.find` built every memory's record twice while looking; it now hashes and builds only the
    match. Covered by the existing find tests.

Looked at and left as they are: the Cricket's per-consultation note in `modules/cricket_line.py` (no other step can
run between setting and reading it, because nothing waits in between); the control guard and the chat-flood note (the
address is read the same way as the security log's); the Cricket panel and Show me scripts (no page text is ever
inserted as HTML, and Take me there only goes to an address on this same PubCast).

## Still the user's to decide

- **What releases someone from a talking-to.** When the host lets someone go, they are banned until midnight (her
  answer is still open). Let go at 11:59 PM, that ban lasts one minute. Her rule for a day ban is 24 hours. Asked
  again in the report.
- *Answered later the same day:* the user chose "24 hours". Done in
  `handoffs/CRICKET_NETWORK_TALKING_TO_24H_2026-12-13.md`.

## Checks (RAN unless marked)

- Each fix's test failed before and passed after, as listed.
- Related folders after the fixes: memory access, Cricket roster, line, permissions, manual, investigation, Cadets,
  linked copies, automatic security and holds, live and unit: all pass.
- The whole test folder, after the fixes: the full test folder: 48 failed, 4047 passed, 481 skipped, 99 errors (45 minutes). 147 names fail or error. 145 are the same names that failed before any change in this task. The 2 others are `tests/test_security_page_browser.py::test_automatic_security_is_worked_from_the_positions_page[desktop]` and `[phone]`, a browser test that came with another session's commit aba85ae; it fails the same way on a clean copy of aba85ae without these fixes, because Chromium isn't installed in this workspace (untested here). No test was loosened or skipped. Alex vessel blob: 96fa66a728d07d5ff43b0d3d7fc17a466765cec1.
- Not checked: Windows and PowerShell 5, a browser (no Chromium in this workspace), a phone or a screen reader.

## Next step

The user's answer on the talking-to release; then the next piece of her plan.
