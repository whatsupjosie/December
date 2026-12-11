# Piece 29: evidence/, records of earlier test runs

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What was moved

`evidence/` (401 files, about 3.6 MB) left main-assembly. The same blobs are at `evidence/` in this branch, read back one by one after the push. It holds logs, JUnit XML, JSON results, three screenshots and notes from runs between 2026-11-01 and 2026-11-27, in 15 dated folders:

- 2i-professional-2026-11-15 (1), 2i-unified-2026-11-20 (4)
- clacker-integration-2026-11-05 (21), clacker-timecode-2026-11-14 (3)
- engine-endurance-2026-11-27 (2), guest-admission-2026-11-05 (19)
- participant-clock-2026-11-13 (3), profiles-2026-11-05 (5)
- readiness-checks-2026-11-06 (102), recording-integration-2026-11-05 (19)
- recovery-completion-2026-11-01 (8), recovery-floor-2026-11-01 (6)
- reliability-audit-2026-11-06 (66), scope-completion-2026-11-05 (130)
- speech-system-2026-11-01 (12)

## Why it is not part of the program

Nothing in the program reads it. RAN: no Python, JavaScript, PowerShell, batch or JSON file outside the folder names `evidence/` (the `handoffs/evidence/` folder is a different folder and stays). The one script inside, `recovery-floor-2026-11-01/scale_probe.py`, is a one-off probe written for that day's report. These are records of what was run, so they are kept here unchanged; nothing was carried and nothing needed fixing.

Some handoffs and docs in main-assembly link to files in it, for example `docs/RECOVERY_ACCEPTANCE_2026-11-01.md`, `docs/SPEECH_SYSTEM.md` and the November `handoffs/SESSION_ENDING_*` notes. Those links now resolve on this branch at the same paths. Those documents were left as written.

Some logs hold sign-in tokens minted for throwaway test servers on localhost during those runs. They were already public in main-assembly, open nothing now, and are not secrets of a running install.

## Tests, before and after (RAN)

Before, file by file on main-assembly 69c51bc: integrity 66, Python sources parse 3, dependency and entry point 4, doctor paths 11, capture report portability 10 passed; data checkpoint host recovery 2 passed and 1 failed (that failure is on the starting list from 2026-12-09). After: see the main-assembly commit for piece 29 and the ledger entry in parts-assembly `handoffs/INTEGRATION_RUN_2026-12-09.md`.
