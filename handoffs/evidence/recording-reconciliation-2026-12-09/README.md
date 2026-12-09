# Executed recording reconciliation evidence

These observed outputs accompany the [integration handoff](../../RECORDING_BRANCH_RECONCILIATION_2026-12-09.md). The handoff distinguishes executed checks, a retained failing test, six skipped fault cases and untested behavior. Counts from subsets overlap; do not add them together.

Copied test text/XML has only trailing whitespace normalized for the patch. The evidence manifest retains the original copy's hash and the committed artifact's hash; assertions, results, timings and messages are unchanged.

## Primary records

- `consolidated.txt` / `consolidated.xml`: **265 passed, one failed, zero skipped**, 266 cases across 24 files, 185.57 s. Do not relabel this an all-pass run. `consolidated-command.json` records exact arguments, selected environment and SHA-256 of the exercised code/test files.
- `baseline-focused.txt` / `.xml`: **39 passed** at exact target `3205654`, across seven focused files before integration.
- `reconciliation-unit.txt` / `.xml`: **28 passed**, included in the combined result.
- `concurrent-target.txt` / `.xml`: the new browser test from concurrent target `f35c922` **passed unchanged** after that commit was incorporated.
- `node-contracts.txt`: **12 passed**, five files covering native confidence and recording/capture logic.
- `fault-suite-skips.txt` / `.xml`: **six skips, no passes**, because loopback multicast was unavailable.
- `native-host-media-proof.json`: hashes, independent probes and scoped summary of the three actual native files from the combined full-host run. The executed tests fully decoded them and checked nonflat pixels.
- `environment.json`: executed Python, pytest, framework, WebSocket, Playwright, Node, FFmpeg and ffprobe versions; `pip check` found no broken requirements.
- `history-verification.json`: source/merge commits, comparison counts, preserved-file hashes and code-hash verification after the concurrent merge.

`baseline-pause.txt`, `.xml` and `baseline-pause-media-proof.json` retain the failing unchanged test on the untouched target, including independent successful full decode. `integration-pause-retry.txt` / `.xml` retain a separate integration rerun that also failed. The baseline and integration fail at different assertions/values; the handoff describes them explicitly.

## Before-repair evidence

`microphone-before.txt`, `performer-reentry-before.txt`, `native-lifecycle-privacy-before.txt` and `native-resume-before.txt` retain genuine failures before the respective repairs. These are historical red results, not additional current failures or passes. The final tests retain their substantive safety assertions.

## Browser setup and limits

`chromium-readiness.txt`, `chromium-browser.json` and `chromium-readiness.png` document actual local page interaction in Chrome for Testing 151.0.7922.34. Playwright's CDN returned 403; the exact official Google distribution worked. `chromium-downloads.json` records provenance and hashes. No repository browser behavior was changed. The recording fixtures retained their existing headless SwiftShader arguments; the concurrent target test retained its sandbox-enabled launch.

The screenshot contains only the setup button and response. It is not PubCast manual acceptance. Application recording browser cases are in the combined JUnit and check MediaRecorder/IndexedDB stop contracts, not physical capture, independent blob decode, playback after reload or whole-application acceptance.

## Reproduction

The exact isolated Linux command is a structured argument list in `consolidated-command.json`. Its `tests/...` arguments can be passed to `python -m pytest` with repository/test dependencies installed. `PUBCAST_TEST_RENDERER` must name the tested renderer or opt-in tests may skip. The combined run explicitly set it to the donor's packaged Linux binary. Paths in the command describe this executed environment; they are not assumed to exist on another computer.

Other executed selections:

- `python -m pytest -q tests/test_capture_clock_probe.py tests/test_capture_crash_safety.py tests/test_recording_start_gate.py tests/test_studio_camera_preflight.py tests/test_rust_native_frame_route.py tests/test_rust_program_authority.py tests/test_camera_capture_cleanup.py` at `3205654`.
- `python -m pytest -q tests/test_recording_branch_reconciliation.py`.
- `python -m pytest -q -rs tests/test_recording_faults_e2e.py`.
- `python -m pytest -q -rs tests/test_capture_engine_safety.py::test_a_paused_stretch_is_not_in_a_live_cameras_file` separately on baseline and integration.
- `python -m pytest -q -rs tests/test_pubpartner_menus_browser.py::test_workspace_import_restores_appearance_and_rejects_partial_layout` after preserving the concurrent commit.
- `node --test tests/test_studio25d_confidence.cjs tests/test_production25d_capture.cjs tests/test_capture_browser_contracts_node.js tests/test_operator_recording_controls_node.js tests/test_operator_recording_session_node.js`.

All application runs used disposable data/assets and generated credentials. Runtime databases, session stores, browser caches/downloads and unaudited server logs are excluded. No GitHub Actions test run was requested. Short synthetic input and software rendering do not establish physical-device, long-take, Windows or source-build acceptance.
