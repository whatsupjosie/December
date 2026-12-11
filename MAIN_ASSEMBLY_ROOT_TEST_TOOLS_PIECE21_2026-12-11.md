# Piece 21: four loose test files at the main-assembly root

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What was installed

- main-assembly commit 74a16f08: two tests carried into `tests/test_04_websockets.py`.
- main-assembly commit 6fba9edc: new `tests/test_alex_affect_persistence.py`.
- main-assembly commit e501c94f: new `tests/test_python_sources_parse.py`.
- Four root files left main-assembly; the same blobs are at the root of this branch:
  - `conftest_FIXED.py` (blob 6ed493419c3815fdb693ac54e49f4a4915e8fa66)
  - `test_04_websockets_FIXED.py` (blob 2d7395415342379dd43e2d3691dbe879ed0c52fa)
  - `test_run1_live.py` (blob d4dea0d5d655e7698e9ad8c2a9c39462734c11bf)
  - `codex_ast_check.py` (blob 0ea4be8e2c670ac01a1cd0351fd651f7fdddf91c)
- Previous version: `main-assembly-previous-versions/2026-12-11/test_04_websockets.py.before-piece21`.

## Which version won, and why

- `conftest_FIXED.py` is an older copy of the root `conftest.py`. The live one is better: it runs every test against a temporary copy of the data folder (`PUBCAST_DATA_DIR`) and sets the import paths. Nothing in the FIXED copy was missing from it.
- `test_04_websockets_FIXED.py` is an older copy of `tests/test_04_websockets.py`. The live one is better: each test uses its own room, cleans up its room logs, and tests the `/ws/unity` and `/ws/studio` aliases. The FIXED copy also tested the canonical `/unity/ws/{id}` and `/studio/ws` endpoints, which the live file did not; those two tests were carried.
- `test_run1_live.py` was a hand-run harness that printed a 16-turn Alex affect table (its own handoff, `handoffs/RUN1_HANDOFF_2026-08-23.md`, calls it a harness). Nothing tested that Alex's per-user affect baseline is saved and loaded back after a restart. Its turn battery is carried into `tests/test_alex_affect_persistence.py`, which checks every turn is read, the baseline is saved in Alex's own MemoryCore store under that user's data folder, and a restarted AlexCore loads it back. The data stays in Alex's private store; nothing goes to Alex Core shared material or anything public.
- `codex_ast_check.py` parsed files named on its command line. It read them as plain UTF-8, so it wrongly failed the 20 Iteration Wallet files that start with a byte-order mark. `tests/test_python_sources_parse.py` reads each file as bytes, the way Python does, and checks all 1148 build sources on every run (the legacy `tests/horizon_ref_*.py` references are left out, as before).

## Tests, before and after (RAN)

- `tests/test_04_websockets.py`: 10 passed before; 12 passed after. The FIXED file alone: 10 passed.
- `test_run1_live.py` run directly: the affect engine imported, all 16 turns were read, and the baseline held 16 observations. New `tests/test_alex_affect_persistence.py`: 2 passed. With the reload in `AlexCore._load_affect_state` switched off, the restart test failed, so the test catches a broken reload.
- `codex_ast_check.py` over the 1147 tracked sources: 1126 OK, 21 false failures (byte-order marks). New `tests/test_python_sources_parse.py`: 3 passed; with a planted broken file under `modules/`, it failed and named that file.
- After the removal: see the ledger entry for piece 21 in parts-assembly `handoffs/INTEGRATION_RUN_2026-12-09.md`.
