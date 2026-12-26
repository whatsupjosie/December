# pubpartner

Her words about these branches: "Main is for them all to be buddies and work together. Their own folders are for them, so they are separate individuals ready to go and do what we need without everyone else's baggage."

## What is here

PubPartner, the friend layer, with its persistent memory: the vessel in modules/pubpartner_vessel/, the cartridge and memory store in pubpartner/ (with pubpartner/claude_desktop/ and pubpartner/pubpartner_federation/), its routes, core, backup, calibration, receipts, relationship, guidance, voice and provider pieces (modules/pubpartner*.py, modules/pub_partner_chat.py), its host (pubpartner_app.py) and launcher (run_pubpartner.py with RUN_PUBPARTNER_WINDOWS.bat, run_pubpartner_windows.ps1, run_pubpartner_mac_linux.sh), its pages (static/pubpartner.html, .css, .js, the calibration, AI choice, avatar import, chat and world chat pages, with the bundled three.js and test avatars), the example cartridge, the bundled local model starter (run_smollm.py, setup_smollm.py, START_GEMMA_WINDOWS.bat and the others), and PubPartner's docs, tests and handoffs.

It also holds every module PubPartner needs to run, byte for byte main-assembly's: PubCast's sign-in (modules/auth.py, modules/auth_routes.py, modules/userdb.py, modules/data_folder_lock.py), the AI choice and providers, Jeremy (modules/jeremy_cricket.py), and Alex's EQ engine (modules/alex_core.py, modules/eq_observation/, modules/cre_eq/ and the modules they use). Her rule: "Persistent memory stays with pub partner. The EQ stuff stays with Alex." The EQ code is here only because PubPartner runs it; it is the same code as on main-assembly and the alex branch.

Not here, on purpose:

- Alex's own vessel file (data/pubpartner/vessels/alex.pubpartner) and Alex's friend profile (data/pubpartner/profiles/friends/alex.json). They are her memories and stay on the alex branch. PubPartner makes its default friend profiles, Alex's included, in its own data folder the first time it starts.
- 2i, main.py and the rest of PubCast.
- The offline friends that modules/bots.py can start (Pete, Sir Purfluous, Repete). bots.py is here because PubPartner reads it; without their files those friends do not start.
- Runtime data: accounts, keys, memories and recordings live in the data folder, never in the repository.

## Where it came from

Every file here is copied by path from main-assembly at commit 1ce18878 (2026-12-11, piece 37). Before that, this branch held an older copy from pre-dec branch `claude/integrate-strongest-parts-2026-11-24` (d727f09, Nov 25). The 24 files that changed were compared one by one with main-assembly's, and main-assembly's were better on every one (saves that survive a crash, file names that cannot collide, torn rows handled, nothing missing). The older versions are on the archive branch under `pubpartner-branch-previous-versions/2026-12-11/`, and the 8 older records that left this branch are on the archive branch at their own paths.

## How PubPartner runs on its own (added 2026-12-11)

Her words, Dec 10, 2026 (Pacific time): "They do need to be identical. They just need to be able to stand alone." And: "Right, and of course the sign-in have to match." And Dec 12: "Make the full copy".

So the files on this branch are the same files main-assembly uses inside PubCast. `BRANCH_FILES.txt` lists every one of them. What changes is only how PubPartner starts, decided by `run_pubpartner.py` each time it opens:

- **PubCast is running** (port 8000 answers as PubCast): the launcher opens PubPartner inside PubCast at `http://127.0.0.1:8000/pubpartner` and starts nothing of its own. Your PubCast sign-in and PubPartner's memories there are used.
- **PubCast is not running:** the launcher starts PubPartner's own host at `http://127.0.0.1:28744/pubpartner`. It uses PubCast's own sign-in code with the same data folder layout (`users.db`, `secure/jwt_secret.txt`), so one account and one sign-in work in both. Each account keeps its own memories.
  While PubPartner runs on its own it holds that data folder with PubCast's own lock, so PubCast started on the same folder stops with a message naming PubPartner instead of writing it at the same time. Close PubPartner's window first, then start PubCast.

The data folder is `reach_userdata` next to the repository folder, the same default as PubCast's `run_reach.py`. `--data-dir` picks another one. Earlier copies of PubPartner kept their data in the repository's own `data` folder; if accounts are found there, the launcher names that folder and how to open it with `--data-dir`. Nothing is moved.

With the bundled local model: `START_GEMMA_WINDOWS.bat` (or `run_smollm.py`) starts the model and, in this copy, PubPartner on its own beside it, with the same model PubCast uses (gemma4-e2b). The model runtime goes in `runtime\windows-x64`, as for PubCast.

## Private calibration and the memory library

In **Memory → Calibration → User Calibration**, select an archived exchange, answer in your own words, and finish the formal interview. **Review this archived moment** shows the exchange alongside your saved interview answer. Long messages are marked as excerpts. Choose the summary that fits and select **Approve summary** to score the private observation. You can reopen the interview to review the same exchange after it leaves the recent list. Approval is available while its observation is retained. **Approve and apply correction** saves guidance for future turns.

The owner's **Memory library** lists **EQ observations** and **PEQ watcher notes** by store counts, location and reading problems. To check the catalog offline, run `python -m modules.pubpartner_memory_map --data-dir <your data folder>` or open `pubpartner/memory_status.json` in that folder. PubPartner can list existing PEQ watcher files from the shared data folder. PubCast runs that watcher.

*Codex, December 26, 2026.*

## Bringing newer PubPartner files over from main-assembly

Copy by path, never merge. In PowerShell 5, from the repository folder with this branch checked out:

```
git fetch origin main-assembly
git checkout origin/main-assembly -- (Get-Content BRANCH_FILES.txt)
```

If main-assembly gains a new file PubPartner needs, add its path to `BRANCH_FILES.txt` first.

## Tests that need PubCast or another branch

On this branch alone, run `py -3 -m pytest tests`. These tests need files that are not on this branch, so they run only where those files are:

- Need `main.py` or `run_reach.py` (run them on main-assembly): `tests/test_pubpartner_calibration_integration_static.py` (the test that checks both hosts), `tests/test_pubpartner_connections.py`.
- Need the 2i branch: `tests/test_pubpartner_portable_2i.py`.
- Need Alex's vessel file (alex branch or main-assembly): the restart test in `tests/test_pubpartner_cartridges.py`.
- Browser tests need Playwright's Chromium installed: `tests/test_pubpartner_menus_browser.py` and the other browser tests.

## Working rule

Never `git merge` this branch into main-assembly or the other way round: the branches hold different sets of files on purpose. To bring a file across, copy it by path (for example `git checkout pubpartner -- <path>`). The full map of where main-assembly expects this program is in main-assembly at handoffs/DECEMBER_PLUG_POINTS_2026-11-25.md.
