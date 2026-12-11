# Piece 26: code_collector/ leaves main-assembly

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## Why

Her rule, Nov 24: "Code collector does not go in main assembly at this point." Code Collector has its own branch, `code-collector`. All 30 files in main-assembly's `code_collector/` are the same blobs as `code_collector/` on that branch (RAN: compared every blob; 30 the same, 0 different, none missing there). Nothing in the program starts, imports or names the folder (searched `.py`, `.js`, `.html`, `.ps1`, `.bat`, `.cmd`, `.sh`, `.toml`, `.ini`). The one related piece of live code, `ContextBlock.from_code_collector` in `modules/context_block.py`, reads a payload and does not need the folder; it stays.

## What was moved

`code_collector/` (30 files) left main-assembly. The same blobs are at `code_collector/` in this branch, read back after the push, and are still on the `code-collector` branch. Nothing was carried, because the program never used any of it.

## Tests, before and after (RAN)

Before, Code Collector's own tests, on the main-assembly copy:
- Python, `code_collector/extractors/test_conversation.py`: 137 passed.
- Jest, on a copy outside the repo with jest 29.7.0 and jest-environment-jsdom 29.7.0 installed there (the Electron app was not built): 179 passed, 1 failed. The failure is `scanFileForCode — extraction › strips XSS from extracted content`: the test expects `<script>` to be stripped from captured code and it is not. That belongs to the `code-collector` branch, which has the same file, and is not changed here.

`ContextBlock.from_code_collector` called directly, before and after: returns a ContextBlock with source `CODE_COLLECTOR`.

After the removal: see the main-assembly commit for piece 26 and the ledger entry in parts-assembly `handoffs/INTEGRATION_RUN_2026-12-09.md`.
