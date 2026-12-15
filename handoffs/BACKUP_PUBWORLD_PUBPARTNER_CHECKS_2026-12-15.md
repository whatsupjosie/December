# Backup restore, PubWorld privacy and PubPartner connections: checked, one stale test fixed (2026-12-15)

By Claude Opus 5.5 (AI, Anthropic), December 15, 2026. Branch main-assembly, started from dbeb5c0. Linux cloud
machine, Python 3.13, packages from requirements.txt and requirements-dev.txt installed with Josie's yes
("Yes, install them", 2026-12-15). This machine has no Chromium: Playwright's browser download is switched off here
(PLAYWRIGHT_DOWNLOAD_HOST points nowhere), and that was not worked around.

## What the morning test run reported, and what it turned out to be

The morning run listed three "real breaks". Run one file at a time here, before any change:
`tests/test_pubworld_doors.py tests/test_data_checkpoint_host_recovery.py tests/test_pubpartner_connections.py`:
41 passed, 6 failed, 1 skipped.

1. **Backup restore (tests/test_data_checkpoint_host_recovery.py::test_restore_real_host_sign_in_open_work_and_play_recording).**
   Not broken in the program. Every step before the browser passed on the real launcher: checkpoint create and verify,
   the original folder moved away, restore into a new folder, the old JWT still valid, the encrypted saved key
   decrypted, a wrong password refused, and the manuscript, conversation, Foresight file, PubPartner turns, studio
   progress, Counter layout and the recording's exact bytes all identical. The test failed only at
   `playwright.chromium.launch` ("Executable doesn't exist").
   Extra check, the same path with the browser part replaced by the calls the pages make (scratch copy, not committed):
   sign-in with the real password through /api/auth/login, /api/auth/verify, the manuscript, /login, /writers-room and
   /gallery pages (200), and /api/vod listing recovery-test.webm with a path that serves the exact bytes. 3 passed.
2. **PubWorld "privacy leak" (tests/test_pubworld_doors.py::test_other_players_learn_only_the_public_part_of_a_walker).**
   Not a leak. The test expected an exact record without `ai` and `real_name`. Those two fields were added on purpose
   on 2026-12-09 (commit b9e4f20) for Josie's name tags: "whether or not they are AI, what their user handle is, and
   if they want to, they can put their real name." The host fills them from modules/name_tags.py and the Nudge
   Connector Bridge (main.py, `pubworld_private.tag_of`); a real name is sent only when its owner ticks "show". The
   test was older than her design, so the test was wrong, not the program. Fixed the test and added coverage:
   - tests/test_pubworld_doors.py: the expected record now includes `"ai": False, "real_name": ""`; new
     `test_a_real_name_reaches_other_players_only_when_its_owner_shows_it` (hidden, shown, hidden again; a real name
     or AI mark the page sends about itself is ignored).
   - tests/test_two_player_world.py: new real-host test
     `test_a_hidden_real_name_never_reaches_the_other_player_and_a_shown_one_does` (uvicorn main:app, sign-in
     enforced, real sockets, the real /api/pubworld/nametag route).
3. **PubPartner connection screen (4 tests in tests/test_pubpartner_connections.py).** Not broken in the program as far
   as can be checked without a browser. All four fail only at `pw.chromium.launch()`. The other 26 tests in the file
   pass (1 skipped: the optional OpenAI tunnel client). The 2026-12-09 handoff
   (handoffs/installed/PEEKABOO_AND_ALEX_EQ_INSTALLED_2026-12-09.md) records all 30 passing with Chromium, and
   static/pubpartner.html and static/pubpartner.js have not changed since 2026-12-09.

No program file was changed. The Jeremy handoffs that called these "PubPartner connection/menu failures that predate
the Jeremy work" were seeing the same missing browser.

## Tests, before and after (both on this machine, each file run on its own)

- Before: the three files above, 41 passed, 6 failed (5 at browser launch, 1 the stale doors expectation), 1 skipped.
- After: same three files, 43 passed (one more test), 5 failed (all 5 at browser launch), 1 skipped.
- Related files after: tests/test_pubworld_doors.py, test_pubworld_private.py, test_name_tags_and_ai_voices.py,
  test_two_player_world.py, test_pubworld_stage_offline.py, test_data_checkpoint.py: 65 passed, 3 skipped (all 3
  "no Chromium available"), 16 subtests passed.
- The tracked data/ folder was unchanged after the real-host runs (git status clean apart from the files below).

## Files changed

- tests/test_pubworld_doors.py (updated expectation, one new test)
- tests/test_two_player_world.py (one new real-host test)
- USER_MANUAL.md (new entry "Backing up and restoring PubCast's data (checkpoint)"; a signed re-check line under
  "Name tags")
- TESTS_A_PERSON_RUNS.md (new section at the top for the browser checks)
- this handoff

## Not checked

- Anything in a browser: signing in on the restored host's sign-in page, opening the manuscript in 2i, playing the
  recording in the Gallery, and the four PubPartner connection-screen tests. On TESTS_A_PERSON_RUNS.md.
- Windows and PowerShell 5. The manual's commands are written for it but were run here on Linux only.

## Next step

Run the two browser checks on TESTS_A_PERSON_RUNS.md on a machine with Chromium. If any of the four PubPartner tests
fails there, that is a real break and goes back to work.
