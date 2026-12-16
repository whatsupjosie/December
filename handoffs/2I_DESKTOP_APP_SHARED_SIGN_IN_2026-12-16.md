# 2i desktop app: the same startup switch and sign-in as 2i's launcher (2026-12-16)

By Claude Opus 5.5 (AI, Anthropic), December 16, 2026 (Pacific time). Branch main-assembly, started from 5017d6f.
Linux cloud machine, Python 3.13, the repository's Python packages and requirements-dev.txt installed with Josie's
yes, Node 22, Electron 45.4.1 from `npm install` in tools/desktop-2i.

Her request, Dec 16: "I want you to complete the 2i standalone right now." Her design, Dec 10: "They do need to be
identical. They just need to be able to stand alone." and "Right, and of course the sign-in have to match."

## What was already done

The "16 unwired 2i files" were wired into main-assembly on Dec 11 by commit 0f1be7b (piece 33): tools/desktop-2i,
the Chat Archive page (static/twoi_chat_archive.html and .js), their tests, and the two older 2i reports moved to the
archive branch. Nothing more to wire from that list. Pieces 34, 35 and 37 later gave 2i on its own its writing
partner and model choice.

## What did not match her design, and what changed

The Windows app (tools/desktop-2i) was the offline, no-account edition only. Piece 33's handoff said: "It does not
use the shared sign-in. Not changed; reported to Josie." That contradicts "of course the sign-in have to match", so
it is changed now. The app makes the same decision `2i/open_2i.py` makes each time it opens:

- PubCast running (the same check as modules/pubcast_presence.py): the window opens 2i inside PubCast, port 8000,
  and PubCast's own sign-in page. Title "2i (inside PubCast)".
- PubCast not running: the app starts `2i/open_2i.py --no-browser --account-only --exit-with-stdin` from the
  PubCast folder (port 28742, the same data folder and sign-in as PubCast) and opens it. Title "2i". When the app
  closes, for any reason, 2i's host closes cleanly and frees the data folder.
- Neither can run (no PubCast folder, no Python 3.10+, or 2i's packages missing): the app's own offline copy, as
  before, with the reason shown. Title "2i (offline, no sign-in)".

The window reaches only the one place 2i was opened on (the PubCast or 2i address, or file: when offline); the
internet and other local ports stay refused, and Electron's spell-check download stays off.

Two problems in 2i itself turned up while checking this in the app's window, and are fixed in reach.js:

1. Signed out inside PubCast, 2i wrote a placeholder manuscript id into its address before it knew who was signing
   in. PubCast's sign-in page sends the visitor back to that address, so after signing in 2i opened that placeholder:
   an empty new manuscript. Now the id goes into the address only once the owner is known.
2. A browser that had never opened 2i for this account opened a blank manuscript, even when the account had saved
   ones. 2i on its own (port 28742) and 2i inside PubCast (port 8000) are different addresses, so each keeps its own
   browser notes, and the first time inside PubCast after writing on its own showed a blank page. Now that case
   opens the account's latest saved manuscript. With no saved manuscripts it is still "New manuscript, not yet saved".

## Exact paths

Changed (previous versions on the archive branch, main-assembly-previous-versions/2026-12-16/):
- `tools/desktop-2i/main.js` (rewritten: the startup switch, finding the PubCast folder and Python, starting and
  stopping 2i's host, the one-address window)
- `tools/desktop-2i/stage.mjs` (writes app/source.json with the folder the app was built from)
- `tools/desktop-2i/package.json` (description)
- `tools/desktop-2i/README.md` (the three ways it opens, pubcast-folder.txt, PUBCAST_HOME, PowerShell 5 lines)
- `2i/open_2i.py` (`--account-only`: exit 3 with the reason instead of the offline editor; `--exit-with-stdin`:
  close cleanly when standard input closes)
- `2i/2i-assets/reach.js` (the two fixes above)
- `tests/test_2i_desktop_app.py`, `tests/test_2i_standalone_host.py`

New:
- `tools/twoi_checks/desktop_app_probe.py`: launches the real app and drives its own Chromium window over the
  DevTools port with Playwright (Playwright's own browser is not used; it can't be downloaded here).
- `tests/test_2i_sign_in_keeps_manuscript_node.js`

Source: all of it written in this session; nothing taken from a donor repository.

## Tests, before and after

The 2i test set (`tests/test_2i*`, `test_twoi*`, `test_writers_room*`, `test_foresight_file*`,
`test_foresight_workspace*`, `test_reach_writers_room*`, `test_pubpartner_portable_2i*`, the 2i chat export and
chat host browser tests, `-n 6`), plus every 2i Node test file:

| | passed | failed | errors | skipped | Node files |
|---|---|---|---|---|---|
| Before (5017d6f) | 120 | 26 | 62 | 186 | all pass |
| After | 126 | 25 | 62 | 186 | all pass, one new |

Every failure and error, before and after, is a test that launches Playwright's own Chromium ("Executable doesn't
exist"): adversarial saves, the format matrix, save freshness, the Foresight file workspace, rich-surface stress,
typewriter sound, the chat export download, the chat host browser test. The one failure that left the list
(test_reach_writers_room fiction test) was this machine missing pytest-asyncio, fixed by installing
requirements-dev.txt. The six new passes are the new tests. Run one by one:
`tests/test_2i_desktop_app.py tests/test_2i_standalone_host.py`: 25 passed.
`tests/test_2i_sign_in_keeps_manuscript_node.js`: 3 pass; on the reach.js before this change, 2 of 3 fail.

The app itself, `python3 tools/twoi_checks/desktop_app_probe.py`:
- Before (5017d6f): fails at its first step. The app only opens its offline copy from file:, never 2i with
  sign-in.
- After: 30 of 30 steps pass. On its own: a new account in the editor's account box, typed text saved to the host,
  the internet and another local port refused, 2i Chat round trip and the Chat Archive. Closing the window stops the
  host and frees the data folder. Restarted: the same account signs in and the editor shows the manuscript. PubCast
  (run_reach.py) on the same data folder: the app opens 2i inside PubCast and starts no host of its own; 2i sends
  the visitor to PubCast's sign-in, which returns to 2i; the same account and password sign in; the editor shows the
  manuscript written on its own; an edit saved inside PubCast is kept; 2i Chat shows the line sent on its own. On its
  own again: the edit made inside PubCast is there. Without 2i's packages: the offline copy opens, refuses the
  network, leaves no host running, and says why.
  Before the two reach.js fixes, the probe stood at 29 of 30: inside PubCast the editor opened an empty manuscript.

## Checked and not checked

Checked: everything above, on Linux, in Electron's Chromium under a virtual screen (xvfb).

Not checked here (added to TESTS_A_PERSON_RUNS.md): Windows, the installer (`npm run dist`) and PowerShell 5; the
app finding `py -3` on Windows; the browser tests that need Playwright's own Chromium; the native Save dialog;
`pubcast-folder.txt` after the PubCast folder moves; the probe on Windows (electron.cmd).

## Originals

The previous versions of every changed file are on the archive branch under
main-assembly-previous-versions/2026-12-16/ and 2i-branch-previous-versions/2026-12-16/. Nothing was replaced
wholesale by another program's copy, so nothing else moved.

## The 2i branch

The same files copied by path onto the 2i branch, with the new ones added to its BRANCH_FILES.txt, and the one file
that had drifted there (`modules/pubpartner_memory_map.py`, main-assembly's newer "For Jeremy in the Cricket"
wording) brought level. Commit ids are in the session record.
