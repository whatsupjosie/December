# Branch `participant-audio-generation-fix` (archived; integrated into main-assembly)

What it was: a two-commit fix for the participant microphone page. When a participant disconnected and connected again with a new microphone, a late "ended" event from the old microphone could close the new connection.

- Tip: `75662704731b7610c094784df47ff15b2004556e`, 2026-12-05 08:55, authored under the name `whatsupjosie <whatsupjosie@gmail.com>` (which AI or person made it is not recorded in the commits).
- Its own commits, on top of `4c211415` ("Fix native Program authority without replacing Rust renderer"):
  - `e0198edc` "Guard participant microphone disconnect by connection generation" (`static/participant_audio.js`)
  - `75662704` "Regression test for stale participant microphone events" (`tests/test_participant_audio_generation.cjs`, new)
- `patches/` holds both commits as `git format-patch` files. Checked 2026-12-10: applying them to `4c211415` gives tree `ca6fe4ff`, the same tree as the branch tip.

What went into main-assembly (2026-12-10, integration run Phase B row 1):
- Merge commit `27c0d7ca` (parents: main-assembly `914ee969` and this branch's tip `75662704`). No conflicts. Nothing in main-assembly was overwritten.
- `502cc662`: a new USER_MANUAL.md entry, "Sending your microphone to a production (participant audio)".
- Pushed to main-assembly by fast-forward: `914ee969..502cc662`.

The record of how it was checked is `INSTALLED.md` next to this file. The scripts and results are in `evidence/`.

The branch name `participant-audio-generation-fix` is still on GitHub. It is on the "names to remove" list in the ledger and comes off only with Josie's yes.

Written by Claude (Opus 5.5), 2026-12-10, session https://claude.ai/code/session_013UWB22nvWkZD1tA3TZUG46.
