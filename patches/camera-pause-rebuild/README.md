# Camera pause rebuild

The behavior is already in December. The commands and verification instructions below describe the historical source export. The current destination passed a short Data Only run through the mounted pause route, the focused pause/resume capture cases, and unchecked-join and restart-join checks on Linux. Loopback multicast and Windows remain unverified. Keep the patch for provenance and use the current implementation for further testing.

This is the pause rebuild for the recording studio, kept here as a patch because it is still being built: it has not been tried on Windows yet.

What it does, from its commit message: "Pause really pauses in every take mode." It changes modules/capture.py, modules/production_routes.py, modules/recording_modes.py, the two recording tests and the studio-line handoff.

Where it came from: pre-dec branch `claude/studio-line-missing-fixes-2026-11-24`, commit a4fafd1 (Nov 25). The patch file here is that commit, exported as it is. It was not changed.

Why a patch and not the files: the files it changes belong to main and main-assembly. Copying the changed files in here would put two different versions of capture.py in December. The patch applies cleanly on top of pre-dec's assembly branch (checked with `git apply --check`, nothing applied).

The current destination is documented in [PARTS.md](../../PARTS.md) and [PRE_DEC_HARVEST_LEDGER.md](../../PRE_DEC_HARVEST_LEDGER.md#december-3-resume).
