# Piece 31: 2i on its own, with everything that can work without PubCast wired in

Written by Claude (Opus 5.5), 2026-12-11, for the integration task, on Josie's direction of 2026-12-11 (relayed): every time 2i is worked on, focus on 2i's independence and on it being completely wired in.

## What it is

2i opens two ways (`2i/open_2i.py`): inside PubCast when PubCast is running, and on its own host (`2i/standalone_host.py`) when it isn't, with PubCast's sign-in and manuscript store on the same data folder. Until now 2i on its own answered only sign-in, settings and saving. The editor page is the same in both, so on its own the notes panel, opening and exporting files, the private file workspace, dictation and read-aloud all answered "not found", the Chat button led to a blank "not found", and the program audio poller asked a missing feed once a second for as long as the page was open.

## What changed (main-assembly, after the piece 30 commits)

- `2i/standalone_host.py`: mounts the same routers `main.py` mounts for these parts, built the same way: `modules/manuscript_intelligence.py` (notes panel), `modules/foresight_file_formats.py` (open, convert, export), `modules/foresight_workspace.py` (private file workspace), `modules/speech_routes.py` with STT and TTS engines configured but not loaded, as `main.py` does. Body limits now match `main.py`'s BodySizeLimitMiddleware for these routes (44 MB files and workspace, 3 MB document saves, the dictation limit, 1 MB otherwise), and streamed bodies with no length are counted too. `/2i/chat` answers with a short page saying 2i Chat is PubCast's world room and leading back to `/2i`, and `/static/foresight_shell.html` (opened by "Run Python" for a .py workspace file in `static/foresight_files.js`) answers with the same kind of page for PubCast's Foresight shell. Notes panel generation goes through PubPartner, which is not on this host, so it answers 503 and the editor uses the writer's own chosen AI, as it already did.
- `static/program_audio_runtime.js`: a 404 from the program audio feed stops the polling (two lines). Inside PubCast the feed answers, so nothing changes there.
- `2i/requirements-2i.txt`: added `openpyxl>=3.1.5,<4` and `pypdf>=5.0,<7`, copied from `requirements.txt`, so 2i on its own opens spreadsheets and PDFs.
- Tests: `tests/test_2i_standalone_host.py` (4 new: notes panel, files, workspace and speech on their own; large bodies refused with and without a length; the Chat and Run Python pages; the package list copies PubCast's lines and covers file opening), and new `tests/test_program_audio_no_feed_node.js`.
- `USER_MANUAL.md`: "What 2i can do on its own", signed and dated.

Not wired on its own, on purpose: the world chat (PubCast's shared room), the Foresight shell that runs Python on the host, the writing partners' live turns and PubPartner generation, and the program audio feed. Each needs PubCast or PubPartner running.

Previous versions are kept on archive at `main-assembly-previous-versions/2026-12-11/<path>.before-piece31`. No donor file was used; nothing was moved out of main-assembly in this piece.

## Tests, before and after (RAN)

- 2i on its own over HTTP, the real launcher (`runs` script proof_2i_alone.sh). Before: sign-in, settings and saving 200; notes panel, files export and convert, workspace, speech status and `/2i/chat` 404. After, in a fresh Python environment holding only `2i/requirements-2i.txt`: all 200, except notes panel generation 503 (no PubPartner) and program audio 404; a PDF and a spreadsheet opened; `/2i/chat` gave the Chat-needs-PubCast page; no token 401; 0 tracebacks. In that same environment before the two package lines were added, opening the PDF and the spreadsheet answered 503 "Install the declared document dependencies".
- PubCast (`run_reach.py`) on the folder 2i had used on its own: the document, the notes panel (character Marcus) and the workspace file were there; 0 tracebacks.
- Inside PubCast, before and after the same: every 2i route 200, generation 200 through a stand-in model server, program audio POST 405, no token 401, 0 tracebacks. After, also: PDF and spreadsheet opened, and `/2i/chat` served the world chat page.
- `tests/test_2i_standalone_host.py`: 14 passed after (rerun after the Run Python page was added). With the previous host: the three new standalone route tests fail; with the previous package list the package test fails. `tests/test_program_audio_no_feed_node.js` passes; with the previous runtime it fails ("a 404 feed is asked once, then left alone").
- Every 2i, Foresight files and workspace, manuscript, program audio, speech and writers room test (Python): before 146 passed, 23 failed, 62 errors; after 150 passed, the same 23 failed and 62 errors. All 85 are on the starting list of 2026-12-09, and all need a browser (Chromium can't be downloaded in this workspace). Node tests for the same parts: 51 passed before, 52 after (the new one), none failed.
- Full suite on main-assembly `406fe705` (RAN, `pytest --timeout=180 -o addopts=`): 46 failed, 3920 passed, 481 skipped, 99 errors. Against the starting list of 2026-12-09 (145 entries), one is new: `tests/test_recording_modes_e2e.py::test_main_camera_records_only_the_camera_on_the_live_screen`, a recording test that ran under load; run alone on `406fe705` it passed 3 of 3. None is gone. Node files: `test_reach_editor.cjs` and `test_ai_choice_ui_node.js` fail as on the starting list; `smollm_browser_dom.cjs` and `test_contact_switch_node.cjs` failed only because the test copy had no `node_modules` (jsdom); with it, both pass. The Alex vessel blob is unchanged (`96fa66a7`).

## Commits

- main-assembly `406fe705` (this piece), followed by `569debef` (piece 32, the typewriter key bridge).
- The 2i program branch gets the same files by path, no merge: see the 2i branch section of the ledger on parts-assembly.

Not tested: 2i clicked through in a real browser; Windows and PowerShell 5.
