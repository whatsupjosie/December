# Studio sample-clock recording • recovery checkpoint • 2026-12-28

**Reconstructed source, inactive.** Base [bf13a93df33827455bb889b6748527cb0dabe245](https://github.com/whatsupjosie/December/commit/bf13a93df33827455bb889b6748527cb0dabe245). The live Studio already carries the sample frame through the native route. MediaRecorder can rewrite it. This candidate adds the local WebCodecs VP8/Opus encoder, streaming WebM, shared mixer taps, matching stem boundaries, journal checkpoints, bounded scene ordering, GPU pacing and held-picture warnings on the existing Studio page. A separate recovery directory keeps unverified code from handling user recordings.

The execution host disconnected with 29 files staged, before the candidate was published. This copy was rebuilt from the observed source and GitHub base. It cannot be identified byte for byte with the lost worktree. In particular the worklet was recovered from its contract and tests. The original browser results do not certify these reconstructed files.

## Validation procedure

Use a separate clean local checkout of main-assembly. Run `python handoffs/recovery/2026-12-28-studio-clock/prepare.py` to validate the base and populate that checkout with the candidate files. It refuses any target that differs from the recorded base. Preserve concurrent work and review any conflict by hand. The script makes no commits or remote changes.

Run `node --test tests/test_studio_sample_clock.cjs tests/test_clacker_worklet.cjs`. Twelve cases passed in a V8 adapter against the reconstructed sources including window ordering, delayed delivery, blackout, sample continuity, a tap tail, storage boundaries and late edges. Run the signed-in checks and the full loaded endurance procedure in the [session ledger](../../../docs/sessions/2026-12-28_studio_sync.md) before activation. Recompare actual decoded set and actor changes, reference tone and video PTS. Check recovery, archive, rejoin and fallback. Do not replace the live build on the strength of these unit cases.
