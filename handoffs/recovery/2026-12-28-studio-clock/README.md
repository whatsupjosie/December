# Studio sample-clock recording • recovery checkpoint • 2026-12-28

**Reconstructed source, inactive.** Base [bf13a93df33827455bb889b6748527cb0dabe245](https://github.com/whatsupjosie/December/commit/bf13a93df33827455bb889b6748527cb0dabe245). The live Studio already carries the sample frame through the native route. MediaRecorder can rewrite it. This candidate adds the local WebCodecs VP8/Opus encoder, streaming WebM, shared mixer taps, matching stem boundaries, journal checkpoints, bounded scene ordering, GPU pacing and held-picture warnings on the existing Studio page. A separate recovery directory keeps unverified code from handling user recordings.

The execution host disconnected with 29 files staged, before the candidate was published. This copy was rebuilt from the observed source and GitHub base. It cannot be identified byte for byte with the lost worktree. In particular the worklet was recovered from its contract and tests. The original browser results do not certify these reconstructed files.

## Validation procedure

Use a separate clean local checkout of main-assembly. Run `python handoffs/recovery/2026-12-28-studio-clock/prepare.py` to validate the base and populate that checkout with the candidate files. It refuses any target that differs from the recorded base. Preserve concurrent work and review any conflict by hand. The script makes no commits or remote changes.

Run `node --test tests/test_studio_sample_clock.cjs tests/test_clacker_worklet.cjs`. Twelve cases passed in a V8 adapter against the reconstructed sources including window ordering, delayed delivery, blackout, sample continuity, a tap tail, storage boundaries and late edges. Run the signed-in checks and the full loaded endurance procedure in the [session ledger](../../../docs/sessions/2026-12-28_studio_sync.md) before activation. Recompare actual decoded set and actor changes, reference tone and video PTS. Check recovery, archive, rejoin and fallback. Do not replace the live build on the strength of these unit cases.

## Signed-in and concurrent checks

The native measurement helper and native set and actor tests live in `tools/acceptance` in the repository. The additional files under `source` contain the matching WebCodecs acceptance case, sample timestamp analysis, complete 50 ms guest coverage, both selectable microphone paths and the browser regressions. The preparation step above copies only candidate files. Run it in a fresh checkout which also contains the native helpers from this branch.

Use a browser with WebCodecs support, local FFmpeg and FFprobe, and isolated temporary PubCast data. Run the browser groups serially. Use separate temporary data for each coordination round. The long test logs in as the local test owner, starts the real 2.5D Studio, admits two independent guests, cuts cameras, blocks the page for 900 ms at minute five and interrupts and reconnects the second guest at minute fifteen. It reads the downloaded file after reopening. Keep any failed output local. Do not commit recording bytes or user information.

```sh
node --test tests/test_studio_sample_clock.cjs tests/test_clacker_worklet.cjs tests/test_studio_worker_packets.cjs
python -m pytest -q --tb=short -rs tools/acceptance/test_studio_scene_clock.py tools/acceptance/test_encoded_scene_clock.py
python -m pytest -q --tb=short -rs tools/acceptance/test_measure_recorded_clacker.py tests/test_studio25d_recording_guard.py tests/test_recording_integrity_audit.py tests/test_recorded_slate_sync.py tests/test_camera_recording_contract.py
python -m pytest -q --tb=short -rs tests/test_studio_actor_frame_reuse_browser.py tests/test_production25d_browser.py -k "stationary or preview_reuses or makehuman_wave or the_studio_actress"
python -m pytest -q --tb=short -rs tests/test_clacker_recording_browser.py tests/test_studio25d_capture_browser.py tests/test_production25d_browser.py tests/test_participant_audio_browser.py tests/test_admitted_guest_recording_browser.py tests/test_studio25d_archive_browser.py -k "not test_each_genre and not test_the_studio_actress and not test_makehuman and not test_two_real_pages and not test_anonymous and not test_build_mp4"
PUBCAST_ENDURANCE_INPUT=chromium PUBCAST_ENDURANCE_SECONDS=1800 python -m pytest -q --tb=short -rs -s tools/acceptance/test_recording_endurance.py
```

During endurance repeat the following command in another process with its own scratch data. Also test the original oscillator input by omitting `PUBCAST_ENDURANCE_INPUT`. A pass with either signal is limited to that signal.

```sh
python -m pytest -q --tb=short -rs tests/test_horizon_auto.py tests/test_partner_delegation.py tests/test_companion_docking.py tests/test_pubpartner_coordination_scope.py tests/test_alex_vessel_canonical.py
```

Before activation check the manifest really says `webcodecs`. Require the full scene and voice checks, raw and packet-timed audio, original hash after reopening, all markers, no unexplained interruptions, no encoded picture loss, and review the reported holds separately. Keep the original native comparison. A held picture can still have a perfectly timed dash.
