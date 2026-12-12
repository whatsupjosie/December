# PubPartner memory: items A, B and C installed (2026-11-30)

Branch `claude/pubpartner-memory-abc-2026-11-30`, cut from `main-assembly` at 7723ded. Nothing pushed to `main`, nothing deleted.

## Why

The debugging pass of 2026-11-27 (`docs/PUBPARTNER_MEMORY_TUNEUP_2026-11-27.md`, section 8) left four items for Josie to decide.
On 2026-11-30 she decided: "Well, clearly we should put in the memory items A to D from the debugging path, and we should
absolutely put in the stone. I don't know if they should count double against Jeremy, but we'll see. Let's see what happens."
Then: "Go for it. Remember, we're long past the rehearsal. We're getting ready for showtime. Market ready code only."

- **D** (the recall defect) is what the stepping stones fixed. The stones were already installed in `main-assembly` on Nov 29
  (be3f305), so D needed nothing new. The "stones count double against Jeremy" weighting was left as it is, by her word.
- **A, B and C** are below.

## A. One program per data folder

**Problem (reproduced 2026-11-27):** two programs on one data folder forked the verbatim audit chain (1 run in 3) and raced
on Alex Core's `_affect_state.tmp`. PubCast (`main.py`) and PubPartner (`pubpartner_app.py`) both default to the same `data`
folder, so running both at once was enough to cause it.

**Fix:** `modules/data_folder_lock.py`. The first program to start takes an operating-system lock on
`<data>/.data_folder.lock` before its first write and keeps it while it runs. A second program on the same folder stops at
start-up with a plain message naming the holder (program, process number, computer, start time), for example:

> This data folder is already in use by PubPartner (pubpartner_app.py) (process 3962, on vm, since 2026-11-30 15:06:55):
> ... Close the other window first, or give this one its own folder with PUBPARTNER_DATA_DIR (PubPartner) or
> PUBCAST_DATA_DIR (PubCast).

- The operating system lets the lock go when the program ends for any reason, including a crash or a killed window, so
  nothing is ever left locked and there is nothing to clean up.
- Windows uses `msvcrt.locking`; macOS and Linux use `fcntl.flock`. The holder details live in `.data_folder.lock.json`
  because Windows does not let another process read a locked byte. Both files are in `.gitignore`.
- Within one process the hold is counted, so a host started twice in the same process (the test client does this) does not
  lock itself out.
- Wired into `pubpartner_app.py` (the lifespan takes the hold, then starts the friend layer; let go when it stops) and
  `main.py` (taken before the first boot step, let go at the very end of shutdown; a re-entered boot takes it again).
- Escape hatch, in case the lock ever misbehaves on a new machine: in PowerShell 5, `$env:PUBPARTNER_DATA_LOCK = "off"`
  before starting. The start-up log then says the folder is not protected. It is not meant for everyday use.

**Side effect in the tests (expected, not a bug):** the test session keeps one PubCast host open on its shared test folder.
`tests/test_workbench_preflight.py` started a second real host on that same folder, which the lock now refuses. The test
now lets the preflight make its own disposable folder, the way it does when a person runs it.

## B. A row torn by a power cut no longer blocks anything

**Problem (reproduced on 7723ded):** a receipt row cut short by a power cut made every later turn of that session fail with
"Cannot establish identity checkpoint sequence: receipt chain invalid". The verbatim audit chain and the encounter ledger had
the same shape of bug: after a torn row they wrote a poison value (`UNREADABLE_AUDIT`, `UNREADABLE`) into the next row,
breaking the chain for good.

**Fix:** `modules/pubpartner_durable.py` gained `chain_rows`, `last_chain_hash` and `torn_warning`, used by
`pubpartner_receipts.py`, the vault audit in `pubpartner_core.py` and the encounter ledger in `pubpartner_relationship.py`.

- A row that cannot be read at all is skipped, and reported in `torn_rows` with a plain warning, only when the rows on both
  sides of it still link to each other. The next row links to the last row written whole.
- Still fails closed: a readable row whose content or link is wrong, and a garbage row that hides a removed row (the next row
  then does not link).
- The encounter ledger and guidance file now write through `append_row` (flushed to disk, and a new row never glues onto a
  torn one), like the other logs already did.
- The friend backup skips torn rows in receipts and the encounter ledger (both live in one person's folder). It still refuses
  a turn log with an unreadable row, because a session can be reused with another friend and a torn row cannot be attributed.

## C. Names two people can never share

**Problem (reproduced on 7723ded):** user `a_b` with session `c` and user `a` with session `b_c` shared one receipt chain and
one turn log. Ids that differ only in unusual characters (`x/y`, `x y`, `x_y`), only after character 120, or only in
capitals (on Windows) also merged.

**Fix:** `modules/pubpartner_names.py`.

- `id_stem(id)`: an id that is already a safe lowercase name (`u_3f9c...`, `pubpartner_live`, `alex`) is used exactly as it
  is, so the ids PubCast actually makes keep their folder names. Anything else becomes a short readable part, `~` and 20 hex
  digits of the SHA-256 of the exact id (`Josie Test` becomes `josie-test~2444...`). Capitals and Windows device names
  (`con`, `nul`...) always take the second form, so names are distinct even on a disk that ignores case.
- Sessions and receipts now live in a folder per user: `sessions/<user>/<session>.json`,
  `sessions/<user>/<session>_turns.jsonl`, `receipts/<user>/<session>.jsonl`. The verbatim vault, relationship ledger and
  guidance file use `id_stem` too.
- Readers updated to match: the friend backup, the memory map (counts, chain checks, and a new `file_names` entry), and the
  stones sync, which now reads vault records by file (`VerbatimVault.load_file`) instead of treating folder names as ids.
- `VerbatimVault.load` now refuses a record that names a different user or session than the one asked for.

**The move from the old names** (`migrate_legacy_names`) runs when `PubPartnerSpine` starts, before the first turn and inside
the data-folder lock. A file or folder moves only when its contents prove whose it is:

- every readable row or record names the same owner;
- the old name is exactly what the old code made from those ids;
- nothing already exists at the new name.

A turn log has no owner field, so it is proven through the vault: every turn must point at a saved message whose record names
that user and session. A session's state file and turn log move together or not at all. A move is a rename on the same disk
(all-or-nothing, no extra space). Anything that fails a check stays exactly where it is, nothing is deleted or rewritten, and
the reason goes to `pubpartner/name_migrations.jsonl` (once per reason, not once per start). The memory map lists anything
still waiting. In practice that is a file two people really did share: splitting it would break its hash chain, so it waits
for a person to decide. Until then neither person is shown it.

Not renamed (they already check their contents or never collided): stones (already `slug-hash`), calibration, profiles,
cartridges, work notes, Jeremy.

## Evidence

Labels follow START_HERE/QUALITY_STANDARDS.md: RAN means run here with the output read.

- RAN: `tests/test_pubpartner_memory_abc.py`, 19 tests, all pass. They cover: refusal with the message; a SIGKILLed holder
  leaves nothing locked; counted holds in one process; the off switch; both real hosts hold and release; a torn receipt,
  audit row and encounter row each no longer block, while edited or hidden rows still fail; 4,000 random ids plus every
  known colliding pair get distinct names under case folding; the `a_b`/`c` pair no longer share; old-layout folders move with
  nothing lost; shared, mis-pointing and already-taken files are left and reported; vault folders are read by record.
- RAN on the old code (7723ded) and the new, with the same script: torn receipt (old raises "receipt chain invalid"; new goes
  on to reply 2), torn audit row (old `ok: False`; new `ok: True` with `torn_rows: [2]`), torn encounter row (same), and
  `a_b`/`c` against `a`/`b_c` (old one chain of 2 entries and 2 shared turns; new 1 each).
- RAN, old code writes, new code reads: a data folder written by 7723ded (two `u_...` sessions, one named `Josie Test`, a
  capitalised user `Josie`, guidance) opened by the new code. 12 files and folders moved, 0 left. Turn history was identical
  turn for turn, receipt counts were unchanged, and the next reply was number 4 (the chain carried on). Stones found all 6
  messages already read, the memory map was ok with both chains verified, and the friend backup verified.
- RAN, real hosts (uvicorn): PubPartner on a folder; a second PubPartner on it exited with the message (exit 3); PubCast
  (`main.py`) on it exited the same way; the first stayed up; after the first was stopped, a new one started.
- RAN: `scripts/pubpartner_restart_probe.py` passes; `scripts/pubpartner_memory_probe.py` 17 of 17 checks (two real
  launcher boots on one data folder, one after the other).
- Updated tests: their file paths changed with the new layout, and nothing was loosened. `test_pubpartner_memory_debug.py`,
  `test_pubpartner_memory_tuneup.py` (also expects the new `file_names` map entry), `test_pubpartner_stones.py`,
  `test_pubpartner_backup_isolation.py` and `test_pubpartner_blackbox_light.py` (fixtures write the new layout),
  `test_restart_persistence_e2e.py` (now also asserts there was a turn log to tear; before, an empty glob would have passed
  silently), `test_workbench_preflight.py` (see A), and `tools/run_vault_and_history_check.py`.
- Full suite: see "Whole test suite" below.

## Not tested

- Windows and PowerShell 5. The Windows lock (`msvcrt.locking`) and directory renames on NTFS are written from the documented
  behaviour and have not been run.
- A real model provider (mock only), a real show, a data folder much larger than the test ones.
- `tests/horizon_ref_*.py` still name the old flat files. They are reference copies of older tests, and pytest does not collect
  them (`python_files = test_*.py`).

## Whole test suite

RAN on this branch (17602b7, Linux, 2 CPUs, real Chromium): 3,902 passed, 4 failed, 14 errors, 13 skipped, in 55 minutes.
Every one of the 18 was then re-run on the old code (7723ded):

- 14 errors, `tests/primp_chromium/test_mirror.py`: the same 14 errors on the old code ("fixture 'page' not found"; the
  pytest-playwright plugin is not installed on this machine, and installing it breaks hundreds of asyncio tests).
- 3 failures (`test_admitted_guest_recording_browser.py`, `test_participant_audio_browser.py`,
  `test_studio_pete_speech.py`): fail the same way on the old code. These are the known slow-stop recording tests and
  Pete's broken model from the Nov 29 tune-up.
- 1 failure, `test_clacker_recording_browser.py`: it waits 15 seconds for a recording to stop, the same slow stop as above.
  Run alone, it passed once on the old code, then failed twice on the old code and three times on this branch, every time
  at that same wait. It is the known slow-stop timing on this machine, not this change.

## Windows lock, emulated

Not a Windows run. With `sys.platform` set to `win32` and a stand-in `msvcrt` built on POSIX byte-range locks, the Windows code
path took the hold, refused a second process with the message, and let go on release while its process was still alive.
A stand-in that raises an unrelated error (bad file handle) is now reported as that error, not as "folder in use": only
EACCES/EDEADLOCK (what Windows gives for a byte another process holds) count as "in use".
