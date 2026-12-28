# Studio replacement encoder · focused verification · December 28, 2026

Codex · [base 601d9c981d97fa9be4dba32cd78c0e930560dcc1](https://github.com/whatsupjosie/December/commit/601d9c981d97fa9be4dba32cd78c0e930560dcc1) · [checked files](../../handoffs/recovery/2026-12-28-studio-clock/files.json) · [numeric evidence](2026-12-28_encoder_verification.json)

**Scope.** The owner requested verification with the sustained test held. No endurance invocation, shortened endurance run, scheduled recording or live recorder promotion. The installed page remains on its native path. The [preparation procedure](../../handoffs/recovery/2026-12-28-studio-clock/README.md) checks 27 file pairs before enabling the candidate in a new detached checkout. No personal recordings or live accounts were used.

## Which path ran

The original recovery overlay was pinned to bf13a93 and conflicted with later Studio changes. Rebuilt it in an isolated checkout, reconciled it with current `main-assembly` and preserved microphone queuing, checked input reuse, pre-roll, guest interruption reporting, feed timing and non-destructive post copies. The tested entry point is the actual `/login` → `/static/production25d.html` → Start → Record → Stop flow, using the production mixer, renderer, IndexedDB journal and session list. Set and actor cases use the login form. Several fault tests initialize their own authenticated test browser state.

- `production25d_app.js`, `production25d_sources.js` and `production25d_capture.js` use the shared sample boundaries. Catching the same Stop for all encoders includes PANIC. Recovery retains a source's own committed clock window. WebCodecs is independent of MediaRecorder and canvas capture support.
- `production25d_sample_cursor.js`, the clacker worklet and the recording tap agree on the sample position. Recording starts after a clock-ready message. The worker validates incoming PCM continuity and packet order. The stage still samples actual sets and actors, and the worker records held pictures separately from pulse timing.
- `production25d_video_worker.js` and `production25d_webm.js` finish the codec lookahead and express the final trim with signed WebM DiscardPadding. The muxer rejects a discontinuity or insufficient coverage. Stop remains the operator's sample boundary. No post-Stop microphone input is requested for padding.
- The long-test harness now checks the encoder in the first durable journal and the final manifest, counts decoded samples on Program and the reference, and compares the saved video count to the submitted frames. A native fallback cannot qualify as a successful WebCodecs test.

## Findings and decisions

1. A set trial initially failed its assertion about the artificial 140 ms stall. The context advanced by 4,224 frames at 44.1 kHz, or 95.782 ms. A longer sleep, a smaller tolerance and measuring both clocks were considered. The probe now checks the full wall delay on every event, requires independent audio progress, preserves both observations and checks the saved pixels against the original sampled frame. The saved timestamp limits were retained.
2. Two early WebM files decoded to 132 and 443 extra 48 kHz samples. A metadata-only duration edit leaves extra samples in the decoder. Cutting to full 20 ms packets can remove real PCM. Instead the worker supplies one silent codec tail and accounts for Opus pre-skip, trims the last retained packet and counts actual decoded samples in the acceptance checks.
3. A repeat timed out waiting for the fourth set change. Instrumentation confirmed Studio had stopped and marked the partial take incomplete. Program and the reference both saw a stale worklet reading. The sequence included 519680, 519680, 519936 with distinct 128-frame buffers. A synthetic 997 Hz tone stayed continuous across both boundaries. Its maximum two-sample prediction error was below 0.00000003 in normalized PCM. Dropping the repeated block loses samples. Ignoring all clock jumps hides real gaps. The cursor counts the delivered frames and accepts a single stale reading only after the very next callback confirms that count. It reports confirmed repeats in the take. A gap, second repeat or unconfirmed ending still fails. A real repeat occurred during a subsequent successful actor trial. The deterministic test replays the observed sequence and checks every input value and the clacker onset.
4. A separate cold-start issue appeared in the first packaged run. Three cases passed, while the subsecond and blocked-renderer cases timed out before arming. Added startup diagnostics and reproduced a clacker callback expecting 224000 and receiving 249344 before any take began. One standalone retry passed and the next failed. Allowing an arbitrary mid-take reset would hide evidence. Adding a fixed startup delay cannot prove readiness. The worklet now requires three consecutive render callbacks before signaling ready, preserves the original production-clock origin and fails a bounded startup if the clock never settles. A test exercises a 25,344-frame startup jump and a repeated stamp at a pulse boundary.
5. The first worktree rehearsal rejected a valid sibling path containing `..`. Normalized the path before checking links. A second rehearsal verified exact replacements and refusals for an edited source, changed target, existing destination and attempting to run the replacement checks in the original checkout. The verified build uses a fresh 27-file manifest.

## Reproduction and scope

Linux, Python 3.12.16, Playwright 1.62.0, sandboxed headless Chromium 158.0.8127.0 with SwiftShader, FFmpeg and FFprobe 7.1.6, Node 24.24.0. Disposable loopback hosts and generated signals. Browser builds, service dependencies and device timing can differ elsewhere. Use the browser paths and fresh scratch data described in the preparation procedure. The pytest installation reported deprecation warnings. Existing optional server hardware and facial-analysis integrations were unavailable. No physical-device or model claims follow.

```sh
node --test --test-concurrency=1 tests/test_{studio_sample_clock,studio_worker_packets,clacker_worklet,production25d_capture,production25d_wiring,participant_audio_generation,program_audio_timing}.cjs tests/test_program_audio_runtime_node.js
python -m pytest -q --tb=short -rs tools/acceptance/test_measure_recorded_clacker.py tests/test_studio25d_recording_guard.py tests/test_recording_integrity_audit.py tests/test_recorded_slate_sync.py tests/test_camera_recording_contract.py tools/acceptance/test_recording_endurance.py::test_tone_check_detects_dropped_audio_and_accepts_phase_changes
python handoffs/recovery/2026-12-28-studio-clock/verify_short.py
```

The JavaScript checks passed 38 cases, including both 44.1 and 48 kHz packet adapters. The Python checks passed 15. Eleven production scripts passed `node --check`. The separate 1,800-second case was only collected with `python -m pytest --collect-only -q tools/acceptance/test_recording_endurance.py::test_thirty_minute_program_two_admitted_peers_and_reload` (one collected).

The following browser groups passed five cases each during development after the Opus change, before the final worklet changes. They include admitted guests with an independent reconnect, crash recovery of voice and Program, an interrupted server archive with restart, recorder failure, the blocked renderer, subsecond boundary, fallback, stopped clock and pre-roll.

```sh
python -m pytest -q --tb=short -rs -s tests/test_admitted_guest_recording_browser.py tests/test_participant_audio_browser.py::test_renderer_crash_recovers_independent_voice_and_program_without_overwriting tests/test_studio25d_archive_browser.py::test_completed_take_reopens_from_server_after_browser_and_host_restart tests/test_studio25d_capture_browser.py::test_actual_renderer_crash_recovers_committed_video_and_program_audio tests/test_production25d_browser.py::test_recorder_error_preserves_available_media_as_incomplete
python -m pytest -q --tb=short -rs -s tests/test_studio25d_capture_browser.py::test_subsecond_sample_clock_take_stops_at_operator_boundary tests/test_clacker_recording_browser.py::test_recorded_mark_survives_a_blocked_studio_render_thread tests/test_clacker_recording_browser.py::test_browser_without_generated_tracks_keeps_native_recording tests/test_clacker_recording_browser.py::test_stopped_audio_clock_preserves_incomplete_takes_and_can_restart tools/acceptance/test_microphone_startup.py::test_local_check_reuses_live_stream_and_saves_room_tone_before_cue
```

An intermediate rerun before the readiness handshake passed 8 of 11. The native fallback, remote PANIC and recorder-error cases timed out at startup. This was the same stage of startup as the two packaged failures. A separate instrumented reproduction exposed the early clock jump. The three timeout traces alone do not establish its cause in each case.

```sh
python -m pytest -q --tb=short -rs tools/acceptance/test_studio_scene_clock.py tests/test_participant_audio_browser.py::test_renderer_crash_recovers_independent_voice_and_program_without_overwriting tests/test_participant_audio_browser.py::test_input_clock_failure_marks_the_recorded_segment_and_keeps_program tests/test_clacker_recording_browser.py::test_browser_without_generated_tracks_keeps_native_recording tests/test_clacker_recording_browser.py::test_stopped_audio_clock_preserves_incomplete_takes_and_can_restart tests/test_production25d_browser.py::test_remote_panic_stops_real_capture_blacks_program_and_silences_audio tests/test_production25d_browser.py::test_recorder_error_preserves_available_media_as_incomplete tools/acceptance/test_microphone_startup.py::test_local_check_reuses_live_stream_and_saves_room_tone_before_cue tests/test_studio_actor_frame_reuse_browser.py
```

## Measurements from the final short run

| Signed-in trial | Submitted and decoded pictures | Individually matched timestamps | Worst timestamp error | Decoded frames per audio track | Gaps in packet sequence |
| --- | ---: | ---: | ---: | ---: | ---: |
| Set | 120 | 102 | 0.4966 ms | 542,511 | 0 |
| Actor | 121 | 100 | 0.4966 ms | 542,511 | 0 |

Each trial recorded one confirmed repeated clock reading and zero late scenes, late edges or held pictures. All four downloaded files matched their originals after reloading. Each Program and reference stream contained 566 consecutive 20 ms Opus packets. Each decoded length matched the 44.1 kHz start/stop window converted to 48 kHz. Both files were VP8 at 1280×720 with stereo Opus.

For the eight timed changes, the actual inserted wall delays were 140.8–142.7 ms. The saved set or actor change landed 10, 21, 33 and 44 ms after the detected tone in each trial. The scene was sampled 11.429–45.714 ms after the target. The separate sampled-picture comparison tests mux timing. It cannot certify instantaneous rendering, sub-frame scene reaction at 30 fps or continuous 30 fps output.

A deliberate renderer block across the reference pulse produced one 1,916 ms picture gap and the operator's PICTURE HELD warning. That file contained 146 of 146 submitted pictures. One cold-start clock reset was observed before arming. Against the intended audio sample, both the recorded dash and timestamp-preserving audio pulse were 0.483 ms late. Default timestamp-normalized playback measured video 7 ms ahead of audio. The positions relative to wall-based production timecode differed by approximately 150 and 143 ms, respectively. These are different comparisons. A single mark does not test long-term cadence, the prior change at mark 13 or the minute-five interruption.

The packaged acceptance command passed all five named cases with no skips. The other two completed scenarios were the subsecond Stop with both native recorder interfaces removed and the independently admitted two-guest take with reconnection and original-file export. The guest case verified the three decoded voice lengths, shared initial and final boundaries and a separate non-overlapping rejoined segment.

The final focused regressions use

```sh
python -m pytest -q --tb=short -rs tests/test_clacker_recording_browser.py::test_browser_without_generated_tracks_keeps_native_recording tests/test_clacker_recording_browser.py::test_stopped_audio_clock_preserves_incomplete_takes_and_can_restart tests/test_production25d_browser.py::test_remote_panic_stops_real_capture_blacks_program_and_silences_audio tests/test_production25d_browser.py::test_recorder_error_preserves_available_media_as_incomplete tools/acceptance/test_microphone_startup.py::test_local_check_reuses_live_stream_and_saves_room_tone_before_cue tests/test_participant_audio_browser.py::test_renderer_crash_recovers_independent_voice_and_program_without_overwriting tools/acceptance/test_feed_timing.py::test_offline_copy_pads_a_voice_without_touching_original
```

All seven passed, including native fallback, recovery after a stopped clock, remote PANIC, recorder error, microphone pre-roll, renderer crash with independent voice and Program recovery, and making an offset WAV copy without changing the recorded voice. The three prior startup timeouts passed in this run. The same candidate therefore passed **38 JavaScript, 15 Python, five packaged browser and seven additional browser cases**, with no skipped tests in those four groups. The other development runs above are excluded from that count.

## Remaining decision

**Ready to begin the separately authorized sustained check.** The owner asked to hold it. No 30-minute recording or shortened endurance invocation was made. Neither the earlier six-minute packet shift nor the earlier storage-pressure failure can be declared resolved at those durations from short samples. Stable operation under sustained concurrent load, both long-run microphone modes, physical devices, independent clocks and the user's Windows hardware remain unverified. Keep MediaRecorder as the installed default until those results have been reviewed. Do not upload local capture bytes or private test artifacts.

Codex · December 28, 2026
