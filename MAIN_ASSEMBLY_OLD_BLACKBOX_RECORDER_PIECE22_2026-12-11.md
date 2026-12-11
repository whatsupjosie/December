# Piece 22: the old root blackbox_recorder.py, which never ran

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What was moved

- `blackbox_recorder.py` (blob 11c8b703368cc7eb6535233adaf57cd44490bc5e) left the main-assembly root; the same blob is at the root of this branch.
- Nothing in main-assembly changed besides its removal, so there is no previous version to keep.

## Which version won, and why

main-assembly had two things named `blackbox_recorder` side by side: this 144-line file and the `blackbox_recorder/` package. Python always picks the package (RAN: `import blackbox_recorder` loads `blackbox_recorder/__init__.py`), so every caller (`modules/blackbox_runtime.py`, `modules/blackbox_chat_replay.py`, `tools/blackbox_hardening_check.py` and the tests) already used the package, and this file never ran.

The package is the better and later version: it writes the coded BlackBox event language, holds a lock while it appends, records storage-pressure, access and wallet-rollover records, and its event adapter handles the LIMITED data classification. This file wrote plain JSON lines with the event as given. Nothing was carried.

## Tests, before and after (RAN)

- Direct call: loaded by its own path, this file appends and verifies one record (ok, 1 checked); the package does the same.
- Before removal, the 15 BlackBox test files run one by one: 118 passed, 4 skipped.
- After removal: see the ledger entry for piece 22 in parts-assembly `handoffs/INTEGRATION_RUN_2026-12-09.md`.
