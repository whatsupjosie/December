# Recording branch reconciliation — 2026-12-09

Prepared by ChatGPT (OpenAI), branch `chatgpt/recording-reconciliation-2026-12-09`.

**Status: prepared for review, with a retained failing check.** The combined run produced **265 passes and one failure**, with zero skips. The unchanged failing test also fails on the untouched target baseline at a different assertion. Six separate network fault cases were skipped. No merge to `main` or `main-assembly`, deployment or production acceptance is included.

## Pinned source history

- Initial target: `main-assembly` at `3205654bfceed7408bc87079f2cc55bab9b81b62`.
- Latest target incorporated during this task: `f35c922f987b8928289b8747e0927ecc608aebe3`.
- Donor: `claude/studio-multicam-recording-2026-12-06` at `02f13b7ecf3e95c36ddd259dae51dad46f200459`.
- Common ancestor: `92e44a6a50046c3e346b20d31709921d7d3f37a0`.
- Initial remote `main`: `d4c9c30fb3c6e5ac083bd255a210d9b5e6f14063`.
- Current comparison at start: donor has 14 unique commits, target has 33 (the December 8 report had 29). Both GitHub compare and `git ls-remote` were queried; local full-history `git rev-list --left-right --count` returned `33 14`.
- While verification ran, `main-assembly` advanced by one commit to `f35c922`, making the live comparison **14 donor-only / 34 target-only commits**. That commit fixes imported PubPartner workspace appearance across reload. Both changed files are retained byte-for-byte, and its new browser regression passed after integration.
- All changes are in a new checkout with independent index/refs; existing worktrees were not edited. The initial target, latest target and donor tips are verified ancestors of this branch. No remote source/target branch was updated.
- Published code merge: `923dedd2ca0cbfa2bbac011769a5b0ff97ba7c49`, parents `3205654` and `02f13b7`; its tree exactly matches local validation commit `2c736fcc96d921b4a4f2f7b6f57f882e41463163`.
- Published concurrent-work merge: `c5194fb2a970b6e70b6cea89af38bede38fc5d14`, parents `923dedd` and `f35c922`; its tree exactly matches local validation merge `3de4c37a90671d73aa4be8ca1da4486a7b0e9e70`.
- A following documentation commit contains this handoff and the executed evidence.

The command-line Git client had no write credentials. Publication used the connected GitHub app's Git-object API, checking every new blob and complete tree against local Git hashes before creating the new branch. API commit metadata gives these published commits different IDs from the local validation commits; their source trees and ordered source parents are preserved. Commit messages identify ChatGPT as the preparer and co-author. No existing branch ref is moved by this publication.

## Integration decisions

A source overlay would discard current target fixes. Picking only the visible recording commits would omit their renderer/stage/authority dependencies. A three-way merge preserves both histories and exposes the small textual conflicts while allowing targeted behavioral corrections.

| Area | Decision |
| --- | --- |
| `main.py` | Preserve current intercom, avatar, provider and runtime wiring; add donor renderer/stage/Program recorder lifecycle and shared emergency finalization. Both lifespan paths reconnect/stop the performer link in the correct order. Existing performers are rebound to the fresh streamer in `avatar_performer.py`. |
| `modules/capture.py` | Keep target 50 ms progress, bounded pre-spawn content clock, crash-safe live muxing, child-process ownership and pause/join behavior; add native profile/take feed selection, key redaction/refresh and renderer accounting. Validate all input commands before any encoder starts. |
| `modules/recording.py` | Preserve the centralized start gate and session safety; check native availability and actual on-air room at request, countdown activation and resume. The requested microphone reaches admission before reserving the session. |
| `modules/studio_camera_preflight.py` | Preserve machine/storage/tool/health reporting; reconcile native readiness, on-air privacy and actual sound outputs. No phantom native/virtual sound stems; a requested microphone still counts in data-only/main-camera modes. Use the capture tool resolvers. Gate disk using actual capacity before display rounding. |
| `modules/production_routes.py` | PANIC/shutdown also stop the separate Native Program recorder, including a pending start, and report stop failures. Validate resume before reopening media. Share strict microphone parsing between preflight and start. |
| `modules/rust_program_recorder.py` | Preserve video-only Program output and per-frame privacy filtering. Add the shared machine gate, configured FFmpeg, non-overwrite output, child ownership, crash-safe muxing and bounded known-PNG probing so early frames reach the live file. |
| `modules/rust_camera_runtime.py` | Preserve canonical Program/Preview authority and acknowledgments. Mark room changes uncertain before awaiting them; refuse overlapping changes. Complete resource teardown after recorder failure/cancellation while preserving its exception. |
| Existing renderer attachment | The protocol has no read-only room query. An attachment without a known scene stays unconfirmed and refuses recording; it does not clear the existing scene. A fresh owned renderer establishes its initial blank scene. Known-stage restore becomes trusted only after acknowledgment; stop invalidates trust. |
| Renderer source and binaries | Retain donor Rust source and packaged binaries. Source compilation and binary runtime tests are separate claims. |
| Manual | Preserve both branches' signed entries and append this integration's scoped verification. |
| Workflow | Preserve donor `rust-receiver-authority-gate.yml` in `saved-workflows-inactive/`; no active workflow is introduced. |

Rust source and both packaged binaries are byte-for-byte identical to the donor. The canonical tracked Alex vessel remains blob `96fa66a728d07d5ff43b0d3d7fc17a466765cec1`. No original asset edit, data migration or private runtime database is included. Tests used disposable data and assets.

## Executed verification

Commands, environment, JUnit, original failure logs and media hashes are in [the evidence directory](evidence/recording-reconciliation-2026-12-09/README.md). Subset counts overlap the combined run and must not be added together.

| Run | Actual result | Scope |
| --- | --- | --- |
| Exact initial-target baseline, seven files | **39 passed, 0 skipped**, 19.01 s | Capture clock/crash safety, start gate, preflight, native route/authority and cleanup. Initial missing-Jinja2 setup failures were resolved by installing repository requirements into an isolated environment before this successful rerun. |
| Combined integration suite, 24 files | **265 passed, 1 failed, 0 skipped**, 185.57 s | Includes all new reconciliation cases, actual renderer/FFmpeg, full authenticated host, and recording browser tests. The failure is described below. |
| New reconciliation file, included above | **28 passed** | Gate, microphone budget, capture command/clock integration, privacy, activation/resume and PANIC/shutdown orchestration, with simulated tool/disk/process/recorder inputs where documented. |
| Native Program recorder file, included above | **7 passed, 0 skipped** | Actual cuts/gaps, renderer failure, token refusal, shutdown, and early decodable media after encoder kill; also storage refusal. Encoder-kill input is synthetic. |
| Room/stage file, included above | **34 passed, 0 skipped** | Includes real room pixels and attachment to an existing private scene, plus policy/concurrency/cleanup cases. |
| New authenticated full-host tests, included above | **2 passed, 0 skipped** | Real FastAPI lifespans, login and unsigned refusal, packaged renderer, FFmpeg, PANIC, two-camera files, full decode/nonflat pixels, cleanup, and repeat-lifespan performer delivery. |
| Existing recording browser tests, included above | **3 passed, 0 skipped** | Chromium MediaRecorder/IndexedDB short stop, immediate stop interrupting ordinary stop, and immediate encoder stop despite delayed timers. |
| Node contracts, five files | **12 passed, 0 skipped** | Native confidence-frame routing, capture storage/recovery, recording controls and session ownership; logic tests, not browser acceptance. |
| Concurrent target commit's new browser test | **1 passed, 0 skipped**, 14.01 s | PubPartner import/reload appearance and invalid partial-layout refusal, after preserving the new target commit. |
| Separate host fault suite | **0 passed, 6 skipped** | Loopback multicast prerequisite unavailable. These skips provide no fault-injection acceptance. |

All hashed code/test files remained unchanged during the combined run and after the concurrent merge. That merge touched only the two unrelated PubPartner files, then checked by their new browser test. All tests ran locally; no GitHub Actions test run was requested.

### Real native media and reproduced defects

The combined full-host test wrote and fully decoded a 640×360 VP8 Program WebM and two 640×360 H.264 camera MP4s. Retained independent probes count **33, 75 and 78 frames**, with durations **1.1, 2.5 and 2.6 seconds**. The Program summary records 31 received frames, two repeated frames, zero black frames, completed state and no audio. Tests check actual nonflat pixels and process cleanup, not only successful HTTP responses. The two camera durations differ; this host test alone does not establish frame-exact synchronization. Separate native-feed tests exercise encoded-picture timing under their small synthetic workloads.

Before correction, red regressions exposed phantom sound budgets, private/unknown-room readiness, an earlier encoder orphaned by an invalid later native input, missing Native Program PANIC/shutdown, disk rounding, activation/resume on an uncertain room, teardown skipped after recorder failure/cancellation, uncertain existing-renderer attachment, and microphone admission. A real lifespan reentry test failed with the performer manager stopped/disconnected and the existing performer holding a closed streamer. The same test passed after reconnection/rebinding. Selected original failures are retained with the final results.

## Known failing check — retained, not hidden

`test_capture_engine_safety.py::test_a_paused_stretch_is_not_in_a_live_cameras_file` failed in the combined run: joined media was **12.928 s**, while `recorded_seconds` reported **15.24 s**, exceeding its existing 1.5-second tolerance. An isolated unchanged integration rerun reached the later no-warning assertion and failed on a **0.95×** warning.

The exact unchanged test on untouched `3205654` also failed, at the no-warning assertion: media **13.94 s**, `recorded_seconds` **15.25 s**, warning **0.89×**. That baseline file fully decoded without errors. This establishes a baseline failure in this environment; it does not establish identical failures or prove every timing discrepancy has one cause.

The report sums spawn-to-stop windows for `recorded_seconds`; measured media duration and content-clock placement are separate fields. The test supplies an unknown `udp` transport fallback, which misses bounded probing for supported network transports. Its logs show initial H.264 parameter/keyframe acquisition trouble. The relevant clock, pause, join and report implementations and this test are unchanged from the target. Assertions that the file stopped growing while paused, joined successfully and excluded the pause passed before the later failure.

No tolerance was widened, warning suppressed, test skipped or reporting semantics redefined to obtain a pass. This transport/startup/reporting check remains unresolved and is not counted as verified.

## Explicit verification boundary

No full repository suite, Windows/macOS execution, physical camera/microphone/phone, hardware GPU performance, multi-computer test, 30-minute production soak, sustained 4K/high-rate throughput, network-loss acceptance or DaVinci Resolve import is claimed. Rust source was not rebuilt; successful native tests used the donor's packaged Linux binary. The Windows binary is preserved but unexecuted.

The browser tests verify genuine nonempty blobs, journals and encoder state, not independent blob decode or playback after reload. Their readiness screenshot is setup evidence, not manual whole-app acceptance. The microphone budget cases simulate tool/disk state and do not capture a physical microphone. The standalone Native Program recorder remains video-only. Small synthetic-performer tests prove their stated path only.

## Review and rollback

Review against current `main-assembly` and inspect the merge parents. Recheck source tips before any later merge. This proposal adds code, documentation and scoped evidence, with tests using disposable data. No data migration or deployment is included. Leaving the target unchanged discards the proposal without changing existing takes or assets.

Three preexisting workflow files remain. Their branch filters do not match this integration branch and none has a pull-request trigger. A later push to `main-assembly` could trigger its existing camera gate; that is separate from this review. The donor workflow was moved to the inactive directory before any publication, preserving its bytes.

*Signed: ChatGPT (OpenAI), December 9, 2026.*
