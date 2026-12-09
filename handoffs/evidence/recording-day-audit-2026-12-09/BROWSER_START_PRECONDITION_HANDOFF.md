# Browser encoder-start precondition follow-up — December 9, 2026

## Final result and change

The final `tests/test_recording_integration_browser.py` file passed **all five tests, with zero skips, in 51.18 seconds**, without the external observation plugin. The only follow-up repository change is a test fixture precondition: for the deliberately delayed-delivery cases, observe the Program MediaRecorder's real native `start` event and require zero delivered media chunks before exercising the original Stop/PANIC sequence. Production JavaScript was not changed again.

The existing 500ms setup delays, 1000ms PANIC bound, immediate encoder-inactivity assertions, positive-media requirements, delayed-timer exercise, real-final-event race regression and explicit empty-journal guard remain. The fixture now establishes the encoder-start condition its comments previously assumed from elapsed time. It does not assert that arbitrary immediate pre-start PANIC must create video.

Final hashes:

- `static/production25d_app.js`: `47c80f7d7c0509e86a801a045ea924970ffeb25f7f53b78d0d278c095f75df2d`
- `tests/test_recording_integration_browser.py`: `eea7c25655688cf6c1710b9bcf3220392b5140704de5faa0c2eb1b86cd40deca`

The final run started at repository HEAD `4c65cbe24cde56cae6ae50942cc2a524a6940cfb` with that test-only edit present; all nine recorded source/test hashes were unchanged during the run. Root subsequently committed the measured test delta as `7a38d65` and owns its Ready port. Exact command, environment, worktree status, versions and hashes are in `browser-final-precondition-command.json`; actual log and JUnit are `browser-final-precondition.txt` and `.xml`.

## Failure kept separate from the repaired ordering defect

The first expanded full-candidate run produced **337 passed, seven failed and one skipped**, including an original 500ms-setup ordinary-Stop/PANIC case that rejected an empty journal. That failed snapshot is preserved. It was not automatically rerun or relabeled green.

The next observation ran the original three tests unchanged. It produced **two passes and one failure in 39.25 seconds**. The original ordinary/PANIC node passed, but the other original fixed-500ms PANIC case failed with the same explicit empty-journal error. Its real Program input stream supplied **five frames before Stop**, yet Chromium emitted a trusted final `dataavailable` event containing **zero bytes**. Native `stop` and the application's only trusted native finalizer followed in the correct order. One zero-byte capture journal with zero committed chunks remained retained; no saved Program media was present.

This real zero-output case differs from the previously repaired manual-finalizer race. The observer saw no premature or manual finalizer. Seeing input frames was therefore insufficient evidence that encoding had started. The observation uses a cloned video track and can itself affect scheduling; it does not justify a claim that every empty output has the same cause. Its unchanged-source failure and the earlier ordering red/green proof both remain in the evidence.

## Measured scratch diagnostic

A scratch copy added only the real native-start precondition to the delayed-delivery fixture and retained the original timings and positive-media checks. The original three cases then passed in **35.28 seconds**. In both PANIC cases, the observer recorded no media chunk delivery before Stop and one trusted native finalizer afterward.

| Original PANIC case | Real native start after synchronous `start()` | Stop after `start()` | Saved bytes |
| --- | ---: | ---: | ---: |
| Interrupt an ordinary Stop already waiting | 1,523.3ms | 2,147.5ms | 47,009 |
| Stop despite delayed short timers | 847.0ms | 1,365.6ms | 27,225 |

Those observed native-start delays exceed the original 500ms assumption. No byte or time tolerance was loosened. This diagnostic checks the actual saved byte counts; it does not independently decode those two diagnostic blobs. Its exact scratch file, source hashes, command, JUnit and curated initialization timeline are included in the shareable evidence. Raw traces and runtime state are excluded.

## Final execution without observer

After porting the measured precondition, all five tests passed without the extra input/event observer. The final stronger race test records both encoders as inactive immediately after PANIC, no finalization before native delivery, a trusted 34,873-byte final data event, exactly one native finalizer, and both Stop callers fulfilling. The actual saved blob was independently played by Chromium's HTML video decoder, producing a 1280×720 frame. This is recorded in `browser-final-precondition-event-order.json`.

The separate empty-journal regression still requires the exact explicit error, zero encoded bytes/chunks, no successful session, and retained interrupted capture. No genuine zero-output event is converted into a successful take. The real pre-start empty-output observation remains evidence of an explicit refusal with retained journal; the positive recording tests now establish native encoder startup first.

## Remaining limits

This is a focused browser follow-up on the exact recorded hashes, not a green rerun of the entire current candidate. The failed full snapshot and later focused checks remain separate. Main-camera off-air-duration failures remain in the capture agent's evidence, including the unchanged `efe6255` target's 7.433s clip against its 3.7915s live interval plus the existing 3.5s allowance. The full native candidate is held for Parts under root's integration decision.

No Windows/browser-engine matrix, physical microphone/camera, hardware GPU, long-take endurance, browser-storage exhaustion, or arbitrary startup latency guarantee is claimed. The original Stop/PANIC production repair and its W3C source attribution remain in `BROWSER_STOP_ORDER_HANDOFF.md`.
