# First full recording audit run — December 9, 2026

## Result and exact scope

The first expanded audit run at `72476dd979bae869017af8add2cea899b0ae37d4` completed with **337 passed, 7 failed, and 1 skipped** in **391.07 seconds**. The five subsequent Node test files reported **12 passed, 0 failed, and 0 skipped**. All **62 recorded source/test/binary hashes remained unchanged** during execution. This is a failed consolidated run; the separate green focused runs do not make it green.

The command selected the original 24 recording reconciliation test files, the new lifecycle and persisted capture-report regressions, recording modes and fault E2E, concurrent-target dependency/release/bridge regressions, and one existing PubPartner appearance browser acceptance case: 36 Pytest selections, expanded by parameterization to 345 cases. Exact commands, environment overrides, source hashes, results, and initial worktree status are in `full-audit-consolidated-command.json`. The packaged Linux renderer was used. Python, Chromium, and runtime dependency versions are documented separately in `ENVIRONMENT_AND_RUST_HANDOFF.md`.

This run predates the later controlled mode filename-collision repair and any ensuing fixture corrections. Later targeted checks must be reported separately, with their own source hashes. No automatic retry followed this first result.

## Actual failures

| Test | Observed failure |
| --- | --- |
| `test_panic_interrupts_an_already_waiting_ordinary_stop` | The real browser's recording finalization rejected an empty journal. The test assumes a fixed 500 ms delay supplies encoded media. |
| `test_camcorder_records_as_before_and_keeps_the_show_data` | Exact sidecar list did not include the newly required `capture_report.json`. |
| `test_main_camera_records_only_the_camera_on_the_live_screen` | Recorded live-red duration was 7.266 s, exceeding its measured 3.6645 s live interval plus the existing 3.5 s tolerance. |
| `test_a_paused_main_camera_take_leaves_the_pause_out_of_the_program` | Program duration was 3.455 s, below the existing 3.5 s lower bound. |
| `test_an_encoder_killed_mid_take_is_named_and_everything_handed_over_decodes[camcorder]` | The handed-over `live_red.webm` did not decode. |
| `test_sanitizer_removes_runtime_secrets_user_profiles_and_generated_state` | Sanitizer refused a directory with a Git ancestor. |
| `test_release_cli_omits_local_memory_and_preserves_bundled_seeds` | The same sanitizer guard caused CLI exit 2. |

The sanitizer cases used a disposable path outside the PubCast checkout, but `/workspace` itself is a Git ancestor. The existing guard therefore correctly rejected the location. A follow-up needs a `/tmp` basetemp; no sanitizer weakening is warranted. The mode and killed-encoder failures were delegated to the agents owning those areas; this handoff does not assign them a cause before their diagnosis.

The sole skip was `test_a_disk_that_fills_mid_take_ends_the_take_cleanly_and_keeps_what_was_written`: **the environment cannot mount the test's tmpfs**. Disk-full behavior was not verified by this run. Deprecation warnings were retained rather than suppressed.

## Targeted browser observation after the failed consolidated run

The three original browser tests were then executed unchanged at the same source/test hashes, with an external observational plugin. It records native MediaRecorder events, application finalization calls, durable-journal activity, and actual video input frames through a cloned Program track and `MediaStreamTrackProcessor`. It does not block recording, force frames, change the tests' fixed waits, or relax their time/byte assertions. The observer itself can affect scheduling, so this is qualified observational evidence.

That targeted run produced **2 passed and 1 failed in 39.25 seconds**. The originally failing ordinary-Stop/PANIC test passed in this run, with four observed input frames and a 10,390-byte saved take. The other original fixed-500-ms PANIC case, which delays short timers, failed with the same explicit empty-journal error.

In that measured failure, five actual Program input frames had arrived before Stop. The real browser then emitted a trusted final `dataavailable` event containing **zero bytes**, followed by trusted native `stop`, followed by the application's only native finalizer. There was no manual or premature application finalization. This demonstrates that seeing input frames, or waiting a fixed elapsed interval, does not guarantee that this Chromium encoder has produced final media. It does not demonstrate a remaining journal event-order defect. No recording-source code was changed during this investigation.

The test result remains a failure. It has not been converted to a pass by accepting an empty take. The existing explicit empty-journal guard and the newer controlled real-native-event-order regression both passed in the full audit. The user-facing empty-output behavior and the fixture's encoded-media precondition need to remain distinct when resolving the test.

The curated event timeline is `browser-input-observation-summary.json`; original diagnostic logs, JUnit, exact command, and hashes are `browser-input-observation.*`. Raw observer traces include synthetic browser details and are excluded from the shareable manifest. The prior reproduced manual-finalizer defect and its independent red/green evidence remain documented in `BROWSER_STOP_ORDER_HANDOFF.md`.

The later scratch native-start diagnostic and final test-only precondition correction are complete and documented separately in `BROWSER_START_PRECONDITION_HANDOFF.md`: three diagnostic passes, followed by five uninstrumented final browser passes. These focused follow-ups leave the original 337/7/1 snapshot intact. No later complete full-candidate rerun is claimed; the remaining main-camera duration failure is also reproduced on the untouched target in the capture agent's evidence.

## Evidence and publication limits

`full-audit-first-run-summary.json` provides machine-readable results and all seven assertion messages. The first command, log, JUnit, Node log, observational command/log/JUnit, curated timelines, and reproducibility scripts are separately listed and hashed in `full-audit-first-run-shareable-manifest.json`.

The raw consolidated TXT and XML each contained one generated disposable test password in pytest's failed fixture representation. Those originals remain local. The shareable manifest selects only `full-audit-consolidated.redacted.txt` and `full-audit-consolidated.redacted.xml`; one password value is replaced in each, while all assertions and 345 JUnit cases remain intact. `full-audit-consolidated-redaction.json` records both original and shareable SHA-256 values and the redaction counts. The shareable selection passed scans for credential-shaped values.

Runtime directories, authentication material, browser raw traces, media clips, and host configuration are intentionally absent from that manifest. Independent media probes and hashes belong in the relevant agents' evidence rather than copying large recordings or runtime state into the repository.

This handoff is evidence for the full candidate's first audit, not an assertion that all of it is ready for Main. Root owns the final split, concurrent-tip verification, integration commits, and pushes. Windows execution, hardware GPU behavior, long endurance, and unavailable disk-full coverage remain outside the verified scope.
