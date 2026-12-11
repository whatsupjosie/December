# Piece 28: launcher/, an older Windows launcher

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What was moved

`launcher/` (5 files) left main-assembly: `start_pubcast.cmd`, `start_pubcast.ps1`, `PubCast_Launcher.sed` (an IExpress recipe that packs the two into "PubCast Launcher.exe" from a folder on her own computer, not from this repo), and two C# launcher sources with identical contents (`PubCastLauncher.cs` and `Pubcast program launcher.cs`). The same blobs are at `launcher/` in this branch, read back after the push. Nothing was carried.

## Which version won, and why

The program's Windows launcher is `OPEN_REACH_WINDOWS.bat`, which finds 64-bit Python 3.11 or newer and runs `start_reach.py`, then `run_reach.py`. CLAUDE.md names `main.py` and `run_reach.py` as the owners of "the local authenticated host and launcher".

`launcher/start_pubcast.ps1` skips that and starts `python -m uvicorn main:app` on port 8000. RAN on a copy of main-assembly: the host comes up (health 200), but logs "PUBCAST_JWT_SECRET is not set ... Tokens will not survive restart" and "PUBCAST_OWNER_PASSWORD is not set. The owner account will NOT be auto-created." `run_reach.py` gives the host a persistent secret and owner sign-in, seeds the four built-in character configs on first run and starts the 2i service. The older launcher also has her computer's paths written into it. Its useful parts, waiting for the health check and then opening the browser, are already in `start_reach.py` (`_open_when_ready`).

For her list: whether she wants a one-click "PubCast Launcher.exe" built around `OPEN_REACH_WINDOWS.bat`, as this recipe did for the older launcher.

## Tests, before and after (RAN)

Before, file by file: doctor paths 11, dependency and entrypoint 4, integrity 66, Reach launcher 3 passed. After: see the main-assembly commit for piece 28 and the ledger entry in parts-assembly `handoffs/INTEGRATION_RUN_2026-12-09.md`.
