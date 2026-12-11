# Piece 33: the 2i-only files wired in (Chat Archive, 2i Chat on its own, the desktop app, two tests)

Written by Claude (Opus 5.5), 2026-12-11, for the integration task, on Josie's direction of 2026-12-11: "Wire those in" (relayed), "All of the things you mentioned wired in." and "2i should be independent and also wired directly into Hubcast. It's our communications, so we need it." Also her earlier rule for this work: "don't be dumb about it. Don't be redundant."

## What it is

Sixteen files were only on the 2i program branch (commit 02c49742 there) and never in main-assembly: the Chat Archive page (`static/twoi_chat_archive.html`, `.js`), the Windows desktop app (`tools/desktop-2i/`, 8 files), two tests (`tests/conversation_ownership/test_twoi_chat_exports.py`, `tests/test_pubpartner_portable_2i.py`) and two older 2i reports (`handoffs/2I_BETA_POLISH_2026-11-17.md`, `handoffs/2I_WORDPAD_PARITY_2026-11-21.md`). The page was in main-assembly's links already, but its address answered "not found" in PubCast, and the server routes it uses (private chat exports, direct message export, attachments in the zip) were missing. 2i on its own had no Chat at all.

## What was kept, what was archived, and why

- Chat Archive page: one version only (the 2i branch's blobs are identical to the pre-dec donor's). Kept, wired in.
- The server side of the archive: main-assembly's `modules/conversation_routes.py` and `modules/package_service.py` were older subsets of the donor's (pre-dec `claude/studio-line-missing-fixes-2026-11-24` a4fafd1, patch copies on parts-assembly at `patches/twoi-chat-archive-pre-dec/source/`). The donor's are a superset: same routes plus the private exports, library attachments and the approved attachment list. The donor's won; main-assembly's previous versions are on archive (below). Before, the all-chats export failed with "Unapproved export attachment".
- `modules/writers_room.py` and `modules/chat_rooms.py`: main-assembly's kept; the donor's two missing pieces were added (`export_writer_chats`, the direct message export route), nothing else changed.
- Desktop app: one version (the 2i branch's). Kept, with two fixes (below).
- Tests: kept both. One stale line in `tests/test_pubpartner_portable_2i.py` changed: the editor's title is "Pubcast 2i" now, not "Writer's Room".
- The two old 2i reports: records, not program. Moved to this archive branch at the same paths (`handoffs/`), taken off the 2i branch.
- Not redundant: 2i on its own serves PubCast's own chat modules on the same data folder; no second chat was written.

## What changed (main-assembly, after 569debef)

- `main.py`: the conversation router gets the hub and PubPartner spine (as the donor's router expects); new page `/2i/chat/archive`.
- `pubpartner_app.py`: mounts the same conversation router, serves `/2i/chat/archive`, and `/2i/chat` now serves `twoi_chat.html`, the same page `main.py` serves (owner commit acdfdf41, Dec 9).
- Links, as the donor had them: 2i Chat header (`static/twoi_chat.html`), General Chat header (`static/general_chat.html`), Contacts (`static/human_contacts.html`), the Counter's Me menu (`static/foresight_counter.html`) and its program entry (`static/foresight_programs.js`). PubPartner and PubPartner chat had the link already.
- `2i/standalone_host.py`: 2i Chat, the Chat Archive and the personal mute list on its own, from the same modules `main.py` mounts (chat rooms, live connection, conversation exports, mute list) with the same chat bans and mutes wired into the hub as `main.py` step 7. The live connection refuses any page not opened from this computer (code 1008). If a package is missing, the editor keeps working and Chat says what to install (`py -m pip install -r 2i\requirements-2i.txt`). `/login` goes to `/2i`.
- `2i/requirements-2i.txt`: `httpx[socks]` (copied from `requirements.txt`), which the chat modules import.
- `tools/desktop-2i/main.js`: no spell-check languages, so Electron fetches no dictionary at start (it connected to redirector.gvt1.com on every launch). `tools/desktop-2i/stage.mjs`: stages the "2i Hand" font the notebook desk loads (it was missing in the app).
- Tests: `tests/test_2i_standalone_host.py` (the "Chat needs PubCast" test replaced by three: Chat and archive on its own on the same rooms; live connection answers this computer only; without the chat packages the editor works and Chat says what to install), new `tests/test_2i_desktop_app.py` (4), plus the two tests above.
- `USER_MANUAL.md`: "2i Chat and the Chat Archive, in PubCast and on its own", signed and dated; the earlier "Chat needs PubCast" line in "What 2i can do on its own" now points to it.

The desktop app is the offline, no-account edition by its own design (README: opens the offline editor with no sign-in). It does not use the shared sign-in. Not changed; reported to Josie.

Previous versions: `main-assembly-previous-versions/2026-12-11/<path>.before-piece33` for every main-assembly file changed, and `2i-branch-previous-versions/2026-12-11/tools/desktop-2i/{main.js,stage.mjs}.before-piece33` for the two desktop files.

## Tests, before and after (RAN)

- Chat Archive inside PubCast, real Chromium (Electron 45's, over CDP), real host: before, stopped at the first step (no Chat Archive link on 2i Chat; the page, its script, private exports and DM export answered 404). After, 15 of 15: account, message, 2i Chat link, World download byte-exact, nothing shared before Share is pressed, shared file exact, all-chats zip holds the room, saved on host, link from General Chat, PubPartner chat, PubPartner, Contacts, Counter Me menu tray download, no page errors.
- PubPartner's own host (`pubpartner_app.py`): before, `/api/conversations` and `/2i/chat/archive` 404; after, 200.
- 2i on its own, then PubCast (`run_reach.py`) on the same folder, then on its own again, real Chromium: before, 2 passed then failed (no live chat). After, 12 of 12: account made in the editor, Chat live, message shown, archive download exact, PubCast shows the line and sends a reply, on its own again shows both, 0 tracebacks in all three logs, no page errors.
- 2i on its own over HTTP (proof_2i_alone, only the packages in `2i/requirements-2i.txt`): before, `/2i/chat` the "needs PubCast" page, no archive, no rooms. After, chat 200 (the real chat page), archive 200, rooms 200, everything else as before, 0 tracebacks. Same result on the 2i branch after the copy.
- Desktop app on Linux (Electron, the staged app): before, one or two connections to redirector.gvt1.com per launch and the handwriting font not loaded. After, no network attempts and the font loaded. Both: typing offline, text kept after restart, outside requests refused, no page errors. Both: five scripts the editor loads by absolute /static/ addresses (reach_auth, program_audio_runtime, speech_client, ai_choice_help, foresight_files) don't load in the offline app; they are server features; not changed. The Windows app and its installer (2i-Setup-0.1.0.exe, NSIS) were built here; on a machine that never built it, `npm run dist` stops at the installer step with "No NSIS toolchain"; `npx electron-builder --win nsis --x64` once fixes that.
- Chat tests (conversation_ownership, world_chat_integration, standalone host, portable 2i, desktop, Foresight conversation auth, Counter layout host, front door, PubPartner wiring): before 8 failed, 110 passed; after 2 failed, 118 passed. The 2 left need Chromium, which can't be downloaded here (one is on the starting list of 2026-12-09; the other is the new archive browser test, whose steps the Electron probe above ran).
- 2i-related tests (Python): before (569debef) 150 passed, 23 failed, 62 errors; after 156 passed, the same 23 and 62, all on the starting list and all needing a browser. Node: 51 passed before and after.
- 2i branch: its own test list before (bb8c64c5) 71 passed; after the copy 77 passed (adds the desktop tests and the new chat tests); the program audio node test passes.
- Full suite on main-assembly with this piece (RAN alone, `pytest --timeout=180 -o addopts=`): 46 failed, 3930 passed, 481 skipped, 99 errors. Against the starting list of 2026-12-09 (145 entries), one is new: `tests/conversation_ownership/test_twoi_chat_exports.py::test_2i_archive_download_save_and_share_preparation`, the new browser test, which needs Playwright's Chromium (its steps ran in the Electron probe above, 15 of 15). None is gone. Node files: `test_reach_editor.cjs` and `test_ai_choice_ui_node.js` fail as on the starting list; `smollm_browser_dom.cjs` and `test_contact_switch_node.cjs` failed only because the worktree had no `node_modules` (jsdom); with it both pass; 91 others pass. The Alex vessel blob is unchanged (`96fa66a7`), and the runs left no data files in the repository.

## Not tested

Installing and running the desktop app on Windows; its native Save dialog (Ctrl+S showed "Saving…", the dialog itself not confirmed); PowerShell 5; the two browser tests under Playwright's own Chromium.

## Found, not fixed

PubPartner's own host doesn't mount the mute list and doesn't wire chat bans and mutes into its hub (it never did). That belongs to the PubPartner-on-its-own task.

## Commits

- main-assembly: `0f1be7b9` (this piece), pushed `569debef..0f1be7b9`.
- 2i branch: the commit after `bb8c64c5` (recorded in the parts-assembly ledger), the same files by path, no merge; BRANCH_FILES.txt and BRANCH.md updated; the two old reports removed there after this archive commit was read back.
