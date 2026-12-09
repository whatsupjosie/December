# Browser Stop/PANIC final-event ordering — December 9, 2026

Prepared by ChatGPT (OpenAI). Scope: `static/production25d_app.js` and `tests/test_recording_integration_browser.py`. Publication and branch disposition belong to the parent integration audit.

## Observed defect and repair

An ordinary Stop waits briefly for initial media. If PANIC interrupts that wait, the real `MediaRecorder.stop()` changes the recorder's state to `inactive` immediately. Its final `dataavailable` and `stop` events arrive asynchronously. The ordinary Stop continuation previously treated the inactive state as completed delivery and called the application's `onstop` handler itself.

That manual invocation could start `writer.settle()` before the final native data event had pushed its bytes into the journal writer. Waiting for independent audio-source finalization sometimes hid the race, but that wait did not establish ownership of the Program recorder's final event.

The repair keeps the existing completion promise and only calls native `stop()` when the encoder is still active. An already inactive encoder is allowed to deliver its real final events; those events own journal finalization. The immediate PANIC path still stops Program and independent audio/reference encoders synchronously. Existing exception handling, the three-second ordinary media wait, original tests' 500 ms fixture waits, original one-second PANIC limit, byte thresholds and storage semantics are unchanged.

This follows the [W3C MediaStream Recording method contract](https://www.w3.org/TR/mediastream-recording/#dom-mediarecorder-stop): the state transition is synchronous and the final data/stop event sequence is asynchronous. No package, polyfill, new state owner or timing workaround was added.

## RAN: before and after

| Check | Actual result | Evidence |
| --- | --- | --- |
| Original three tests, unchanged production and test source, with observation-only event tracing | **3 passed.** The empty-journal exception did not reproduce in this run. The premature finalizer invocation did reproduce. | `browser-order-before-command.json`, `browser-order-before.txt`, `browser-order-before.xml`, `browser-order-before-timeline.json` |
| Targeted new regression on old production JS | **1 failed, 1 passed**, 18.42 s. Failure is the explicit assertion that journal finalization must not precede native final media. | `browser-race-red-command.json`, `browser-race-red.txt`, `browser-race-red.xml`, `browser-race-red-event-order.json` |
| Full browser file after correction | **5 passed, zero skipped**, 47.40 s. Includes the original three cases and both added regressions. Hashed code/test files stayed unchanged during the run. | `browser-race-green-command.json`, `browser-race-green.txt`, `browser-race-green.xml`, `browser-race-green-event-order.json` |

In the unchanged observational run, Program Stop returned inactive 1.7 ms after invocation, the app manually entered finalization at 4.0 ms, and the genuine 31,924-byte final data event arrived at 9.6 ms. The genuine stop event followed at 10.3 ms. This evidence identifies the ordering error without claiming that this successful run lost the take.

The new regression controls the ordering of the already-scheduled ordinary Stop poll, then uses the real browser's MediaRecorder output. It does not fabricate encoded bytes or suppress data events. Before correction, the premature manual callback was recorded before the trusted 16,618-byte native final event. After correction, there was no premature callback; the trusted 32,071-byte data event preceded the single trusted native finalizer. Both encoders were immediately inactive, both Stop callers fulfilled, one take was stored, and a separate HTML video decoder in Chromium played a 1280×720 frame from the saved blob.

The second regression creates an actual empty durable IndexedDB capture journal, reads it back and checks that assembly explicitly rejects it while retaining the interrupted capture for recovery. This is a journal guard test; it does not claim that every browser/device produces an identical zero-byte MediaRecorder event under an immediate startup stop.

The native `onstop` EventHandler and the extra observing stop listener can be called in registration order during the same event dispatch. The added test checks the meaningful guarantee—data first and exactly one trusted native finalizer—rather than imposing an order between those two listeners.

## Initial correction source hashes

- `static/production25d_app.js`: `47c80f7d7c0509e86a801a045ea924970ffeb25f7f53b78d0d278c095f75df2d`
- `tests/test_recording_integration_browser.py`: `de86faf926c520da4f7b994d229a0860f02561da58cf7f60dfa2393f5a19a537`

At this initial correction stage, the original three tests were unchanged; two tests and a JSON import were appended. A scan for manual `onstop()` calls found only this conditional and the existing exceptional-stop fallbacks in the same production file; the independent source-recorder implementation already waits for native events.

## Later full-audit failure and final fixture verification

The expanded full-candidate run later reported 337 passes, seven failures and one skip. One failure was an original 500ms-setup PANIC case rejecting an empty journal. A targeted observational follow-up reproduced genuine zero-byte native final output in the other original PANIC case despite five actual input frames. Native data, native stop and the application's sole native finalizer occurred in the correct order; the zero-byte journal remained retained. This distinct outcome did not warrant another production-JavaScript change.

A scratch diagnostic measured real Program native-start events 1.523s and 0.847s after the synchronous `start()` call, beyond the test's original 500ms startup assumption. It established that event and asserted no chunk delivery before retaining the original test timing and positive-media requirements. All three original cases passed. The fixture precondition was then ported, and the final five-case file passed without the external observer: **5 passed, zero skipped, 51.18s**. Its stronger race regression saved and independently decoded a 34,873-byte 1280×720 video while both encoders became immediately inactive.

The production JS hash above remains unchanged. The final test SHA-256 is `eea7c25655688cf6c1710b9bcf3220392b5140704de5faa0c2eb1b86cd40deca`. Full diagnostic and final proof are in `BROWSER_START_PRECONDITION_HANDOFF.md`. The first full run remains a failed snapshot; these focused passes do not turn it into a green consolidated result, and no guaranteed video is claimed for PANIC before encoder startup.

## Boundary and follow-up

Executed in real Chromium 151.0.7922.34 against the authenticated local host, with disposable data/assets and software browser rendering. No physical microphone/camera, Android device, Windows browser, other browser engine, long take, browser crash recovery or browser-storage exhaustion is claimed by this change. The independent native renderer verification is a separate workstream.

The reported concurrent Parts handoff's three-test empty-journal exception and this audit's successful original three-test run are both retained as facts. The controlled failing regression and observed native event timeline establish the repaired race; they do not establish that every possible empty take has this cause. Truly empty journals continue to fail explicitly.

### Modern Web Guidance

I searched Modern Web Guidance for stopping and finalizing MediaRecorder capture; its returned guides concern other canvas/export capabilities, so none applied to this event-order repair. I used the primary W3C MediaStream Recording stop contract and the measured browser event sequence.
