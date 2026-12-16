# 2i

Her words about these branches: "Main is for them all to be buddies and work together. Their own folders are for them, so they are separate individuals ready to go and do what we need without everyone else's baggage."

## What is here

2i, the writing program (Writer's Room): the 2i/ folder, its offline launcher and Windows desktop app, its spell and language data builders, its backend (2i-backend/), the server pieces modules/writers_room.py, modules/manuscript_intelligence.py with its notes panel engine modules/manuscript/, modules/twoi_rich_document.py, modules/foresight_file_formats.py (opening and exporting files), modules/foresight_workspace.py (the private file workspace) and the speech pieces (modules/speech_routes.py, speech_worker.py, speech_preferences.py, stt_engine.py, tts_engine.py), the typewriter console pages, and the 2i tests, docs, handoffs and evidence. The two old GitHub workflow files and the older 2i reports and evidence that main-assembly moved to the archive branch on 2026-12-11 were taken off this branch the same day; the same files are on the archive branch.

## Where it came from

Every file here is copied exactly from pre-dec branch `claude/integrate-strongest-parts-2026-11-24` at commit d727f09 (its newest state at 04:26 UTC, Nov 25), with `claude/liars-dice-bar-2026-11-24` (736273e) merged on top in a local working copy. This branch starts fresh (it shares no history with main), so the history of each file is in main-assembly's history and in pre-dec. Nothing was deleted from pre-dec or Beyond-October.

## How 2i runs on its own (added 2026-12-11)

Her words, Dec 10, 2026 (Pacific time): "They do need to be identical. They just need to be able to stand alone." And: "Right, and of course the sign-in have to match."

So the 2i files on this branch are byte-for-byte the same files main-assembly uses inside PubCast. `BRANCH_FILES.txt` lists every one of them. What changes is only how 2i starts, decided by `2i/open_2i.py` each time it opens:

- **PubCast is running** (port 8000 answers as PubCast; the check is `modules/pubcast_presence.py`, the same one PubPartner's launcher uses since 2026-12-11): the launcher opens 2i inside PubCast at `http://127.0.0.1:8000/2i` and starts nothing of its own. PubCast handles sign-in, settings and saving.
- **PubCast is not running:** the launcher starts 2i's own small host from `2i/standalone_host.py` at `http://127.0.0.1:28742/2i`. It uses PubCast's own sign-in code (`modules/auth.py`, `modules/auth_routes.py`, `modules/userdb.py`) and PubCast's own manuscript store (`modules/writers_room.py`), with the same data folder layout (`users.db`, `secure/jwt_secret.txt`, `writers_room/documents.sqlite3`). Point both at the same data folder and the same account and manuscripts show up in both.
  While 2i runs on its own it holds that data folder with PubCast's own lock (`modules/data_folder_lock.py`), so PubCast started on the same folder stops with a message naming 2i instead of writing it at the same time. Close 2i's window first, then start PubCast.
- **The sign-in packages are missing**, or `--offline` is given: the launcher opens the older offline editor at `/standalone`, with no sign-in. It prints the install line: `py -3 -m pip install -r 2i\requirements-2i.txt`.

The data folder is `reach_userdata` next to the repository folder, the same default as PubCast's `run_reach.py`. `--data-dir` picks another one.

What 2i answers on its own (since 2026-12-11): sign-in, saving, the notes panel, opening and exporting files (PDFs and spreadsheets too, with `2i/requirements-2i.txt` installed), the private file workspace, dictation and read-aloud where the speech parts are installed, and 2i Chat with its Chat Archive and the personal mute list (later on 2026-12-11). Chat on its own is PubCast's own chat code (`modules/chat_rooms.py`, `modules/conversation_routes.py` and the modules they use) on the same data folder, so the rooms and messages are the same ones PubCast shows; its live connection answers only pages opened from this computer. Since piece 34 (later on 2026-12-11), 2i on its own also has its writing partner: the voice that answers, with Alex and Jeremy behind it, started from `modules/pubpartner_engine.py`, the same engine PubPartner's own host starts, with the same AI choice, account keys and host keys (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) and Alex's EQ engine. Its memories are kept per account, manuscript and room, as inside PubCast. It answers at three speeds (`modules/writing_pace.py`): conversation, prose and writing prose. The PubPartner, Alex and EQ modules it needs are on this branch for that reason, byte for byte main-assembly's, and listed in `BRANCH_FILES.txt`. With the bundled local model: `START_GEMMA_WINDOWS.bat` (or `run_smollm.py`) starts the model and, in this copy, 2i on its own beside it; the model runtime goes in `runtime\windows-x64`, as for PubCast. Two parts belong to PubCast and answer only inside it: Run Python (PubCast's Foresight shell), which on its own opens a page that says so; and the studio's program audio, which 2i stops asking for.

## Bringing newer 2i files over from main-assembly

Copy by path, never merge. In PowerShell 5, from the repository folder with this branch checked out:

```
git fetch origin main-assembly
git checkout origin/main-assembly -- (Get-Content BRANCH_FILES.txt)
```

If main-assembly gains a new 2i file, add its path to `BRANCH_FILES.txt` first.

## The Windows desktop app

`tools/desktop-2i/` builds 2i as its own Windows program. Since 2026-12-16 it makes the same choice as `2i/open_2i.py`: inside PubCast when PubCast runs; on its own with PubCast's sign-in and data folder when it does not (it starts `2i/open_2i.py --account-only --exit-with-stdin` from the PubCast folder, found as `PUBCAST_HOME`, `%APPDATA%\2i\pubcast-folder.txt`, the folder it was built from, or the repository it runs in); and its own offline copy, with no sign-in, only when neither can run. Its window reaches nothing but the place 2i was opened on. `tools/twoi_checks/desktop_app_probe.py` drives the real app through all three (it needs `run_reach.py`, so its PubCast steps run on main-assembly). Before 2026-12-16 it was the offline edition only. Since 2026-12-11 it is in main-assembly too, and listed in `BRANCH_FILES.txt` like every other 2i file, along with the Chat Archive page (`static/twoi_chat_archive.html` and `.js`) and the tests `tests/conversation_ownership/test_twoi_chat_exports.py`, `tests/test_pubpartner_portable_2i.py` and `tests/test_2i_desktop_app.py`. Nothing is on this branch alone any more. The two older 2i reports that were only here (`handoffs/2I_BETA_POLISH_2026-11-17.md`, `handoffs/2I_WORDPAD_PARITY_2026-11-21.md`) are records and moved to the archive branch, at the same paths.

## Tests that need PubCast or another branch

On this branch alone, run `py -3 -m pytest tests/test_2i_standalone_host.py tests/test_2i_desktop_app.py tests/test_2i_offline_launcher.py tests/test_writers_room_real_http.py tests/test_foresight_file_formats.py tests/test_foresight_workspace.py tests/test_manuscript_engine.py tests/test_manuscript_intelligence_routes.py`, and `node tests/test_program_audio_no_feed_node.js`. These tests need files that only main-assembly or the pubpartner branch has, so they run only there:

- Need `main.py` or PubCast's other modules (run them on main-assembly): `tests/test_2i_adversarial_rich_saves.py`, `tests/test_2i_adversarial_saves.py`, `tests/test_2i_save_freshness_browser.py`, `tests/test_2i_format_matrix.py`, `tests/test_twoi_rich_document.py`, `tests/test_2i_hosted_layout.py`, `tests/world_chat_integration/test_2i_chat_host_browser.py`, `tests/conversation_ownership/test_twoi_chat_exports.py`, `tests/test_2i_wiring_contract_node.js`, `tools/twoi_checks/desktop_app_probe.py`.
- Need the pubpartner branch: `tests/test_reach_writers_room.py`, `tests/test_pubpartner_portable_2i.py`.
- Browser tests need Playwright's Chromium installed; `tests/test_reach_editor.cjs` needs the Node package jsdom.

## Working rule

Never `git merge` this branch into main-assembly or the other way round: the branches hold different sets of files on purpose. To bring a file across, copy it by path (for example `git checkout 2i -- <path>`). The full map of where main-assembly expects this program is in main-assembly at handoffs/DECEMBER_PLUG_POINTS_2026-11-25.md.
