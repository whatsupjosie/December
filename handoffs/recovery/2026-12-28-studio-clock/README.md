# Studio sample-clock recorder · verification build · December 28, 2026

The replacement is isolated from normal takes. The installed Studio still uses MediaRecorder. The separate checkout runs the same signed-in production page, mixer, renderer, storage and archive with the proposed WebCodecs VP8/Opus path. Do not enable it for general recording until owner-authorized sustained tests and review. [Results and limits](../../../docs/sessions/2026-12-28_encoder_verification.md).

The first recovered source came from [bf13a93](https://github.com/whatsupjosie/December/commit/bf13a93df33827455bb889b6748527cb0dabe245) after a lost worktree. This revision was reconciled with [601d9c9](https://github.com/whatsupjosie/December/commit/601d9c981d97fa9be4dba32cd78c0e930560dcc1), including mic admission, pre-roll, actual feed timing, gap reports and offline voice copies. Only measurements made on the named revision count for it.

## Prepare without recording

Start at the root of an up-to-date Git checkout of `main-assembly`. Compare the remote head first. Use the project's Python requirements, pytest, Playwright Chromium, Node.js, FFmpeg and FFprobe. Point `PLAYWRIGHT_CHROMIUM_EXECUTABLE` and `PUBCAST_TEST_CHROMIUM_EXECUTABLE` to a Chromium executable if needed. Use an account that can run sandboxed Chromium with WebCodecs and WebGL.

```sh
python handoffs/recovery/2026-12-28-studio-clock/prepare.py
python handoffs/recovery/2026-12-28-studio-clock/prepare.py --output ../pubcast-clock-check
cd ../pubcast-clock-check
```

The first command only checks the source and target files. The second creates a detached worktree in a new directory. It checks the original Git blob IDs and verifies every replacement after writing it. No in-place overlay, tests, commits, branch changes, deployment or network transfer occur. If a target changed, preserve it, inspect the new work and reconcile before preparing a new version. A changed dependency outside the manifest still requires review.

## Run only the short checks

Inside the prepared worktree run

```sh
python handoffs/recovery/2026-12-28-studio-clock/verify_short.py
```

The runner uses five specific cases with disposable local accounts and generated inputs. It checks set and actor changes through the real sign-in page, reopened downloads, a subsecond Stop without the native APIs, a blocked renderer crossing a clacker pulse, and two admitted guests with a reconnect and export. Skips fail the runner. Each case ends its own take. The command never selects an endurance test. The private output directory is printed locally. Keep temporary credentials, media, manifests and server logs out of Git.

## Later sustained checks require a separate decision

Only after the owner requests a sustained run, use the prepared checkout and new isolated data for each process. Select the 1,800-second test explicitly. The first durable Program checkpoint must identify WebCodecs. A native fallback fails the candidate check.

```sh
PUBCAST_DATA_DIR="$(mktemp -d)" PUBCAST_ENDURANCE_INPUT=chromium PUBCAST_ENDURANCE_SECONDS=1800 python -m pytest -q -rs -s --tb=short tools/acceptance/test_recording_endurance.py::test_thirty_minute_program_two_admitted_peers_and_reload
```

Also run with `PUBCAST_ENDURANCE_INPUT=oscillator` in fresh data. Repeat coordination in a separate process with its own scratch data during each authorized run.

```sh
PUBCAST_DATA_DIR="$(mktemp -d)" python -m pytest -q --tb=short -rs tests/test_horizon_auto.py tests/test_partner_delegation.py tests/test_companion_docking.py tests/test_pubpartner_coordination_scope.py tests/test_alex_vessel_canonical.py
```

Review the actual downloads, guest voice segments and 50 ms coverage, rejoin, Program and reference packet sequences, decoded lengths, clock repeats, frame counts, held pictures, scene timings and hashes. Inspect the 900 ms render stall at minute five separately from the second guest's interruption at minute fifteen. A timed dash alone cannot prove a moving scene. Neither signal certifies physical microphones or a five-device session. Keep the native comparison and the [earlier sync history](../../../docs/sessions/2026-12-28_studio_sync.md).

Codex · December 28, 2026
