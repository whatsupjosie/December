# PubCast recording: December 9 audit, disposition and handoff

Prepared and signed by ChatGPT (OpenAI), December 9, 2026.

## Decision and scope

The independently verified recording safety fixes are selected for **main-assembly**.
The **entire native multicamera integration remains in parts-assembly**. A controlled
real-media delayed-resume experiment violates the existing six-frame bound; saving the
correct timing evidence does not recover video that a delayed source never supplied.
This decision supersedes the original proposal to merge all of draft PR #5.
The existing generic live-camera overlap criterion also fails on the untouched target;
the promoted safety changes do not claim to repair that latency limit.

The owner authorized troubleshooting today's work, a full handoff, promotion of ready
work to main-assembly, and preservation of unfinished work in parts-assembly. This audit
covers this conversation's recording reconciliation and its dependencies, plus relevant
concurrent target changes. It does not claim to debug every unrelated December 9 change
from other sessions or every feature in PubCast.

The original temporary checkout was pruned. The audit recovered the exact published
Git tree of [PR #5](https://github.com/whatsupjosie/December/pull/5), not reconstructed
code from a summary. The original review branch and donor are preserved. The main branch
is never a publication destination. All execution uses disposable application data.

**Ready acceptance completed:** the exact selected code passed 155 Python cases, with
one unavailable tmpfs test skipped, plus all five Node contract scripts. The code and test
hashes were unchanged during the 501.32-second Python run. The full native candidate stays
in Parts; its earlier combined audit and subsequent focused checks are reported separately.
Publication commit/tree identities and readback are recorded below and in the receipt.

| Destination | What it contains |
| --- | --- |
| main-assembly | Generic capture command validation and interrupted-start ownership; existing capture clocks and crash-safe files; microphone/storage/tool admission; privacy recheck at activation/resume; performer sender/host lifecycle; mode startup/finalization ownership; browser final-event ordering; durable measured capture reports; retryable failed finalization. |
| parts-assembly package | Complete native source/test delta relative to the selected ready tree; preserved packaged Linux renderer and exact unexecuted Windows renderer; native lifecycle/finalization fixes; real-media timing diagnostic; audit evidence and concrete acceptance gates. |
| Audited review branch | Full reconciled candidate including held native work, with today's fixes, measured failures and evidence. It is a review surface, not the assembly runtime. |
| Original PR #5 and donor | Original published history retained. Their earlier readiness statements are qualified by this audit. |

## Source pins and concurrent work

| Reference | Observed SHA |
| --- | --- |
| main, protected by task scope | d4c9c30fb3c6e5ac083bd255a210d9b5e6f14063 |
| main-assembly at follow-up recovery | a5f8d21434a821d918a559ad08638f467c8bc9c5 |
| main-assembly selected-port base | efe62550e2690b1971c1d60beab3332f0418a490 |
| parts-assembly initially observed | 964eeea5d4a42f60277c0ffe730f409e048a039f |
| parts-assembly later replay/handoff update | 2c3de10a042b9e3a4fbb69aed592fa14d5282bf7 |
| parts-assembly subsequent articulation note | 479ec806c2530bb2cc783e553ad17b074ea503c3 |
| parts-assembly concurrent webcam-framing package | 66b8c82c16a8ed4aeb8d7b36af844496291744dc |
| Original PR #5 head | fa7bd631d5c086887440c1743d28307366721ab7 |
| Native donor | 02f13b7ecf3e95c36ddd259dae51dad46f200459 |

The December 8 count of fourteen ahead and twenty-nine behind is historical. At the
verified efe6255 target and 02f13b7 donor, Git reports fourteen donor-only and thirty-eight
target-only commits. The stale count is not used as today's merge decision. The original reconciliation pinned and compared the
then-current tips; this follow-up repeatedly checks current refs before publication.

The main-assembly target added release-copy sanitation (43dd20b), a distinction between
installed shared-memory support and the transport actually used by e-Pete (96ea0fd),
measured media versus active capture-window reporting (a5f8d21), and the exact donor
Foresight typewriter CSS correction with a signed manual entry (efe6255). All remain in
the ready base. The full audit keeps both distinct signed manual entries and removes only
an exactly identical duplicated entry introduced by the merge.

Concurrent Parts evidence is preserved at its existing paths, including the other
session's 298-pass/four-failure combined run, isolated retries, exact replay patch and
Walking Girl articulation note. Those observations are historical evidence, not replaced
with this audit's later results. The subsequent webcam desk-framing package and its appended Parts index entry are also
retained from 66b8c82. No existing Parts runtime component is overwritten.

## Defects reproduced and repaired

### Capture ownership and clocks

Every source command is validated before opening the first encoder. Previously a later
invalid source or interrupted spawn could leave an earlier process outside the ownership
map. Interrupted start now retains every known process and its partial output, finishes
known processes through the existing cleanup, and lets normal Stop register retained media.
Repeated cancellation does not interrupt that cleanup; a cleanup error retains ownership
for retry. Both camera and explicit microphone startup use this boundary.

A later registration Stop no longer extends the recorded active window of an encoder that
already ended. The existing capture clock probe, measured piece timing, crash-safe output
arguments and join/piece recovery are preserved. Reports add the actual reserved
`output_file`, so timing remains associated with its media even when a filename collision
requires another basename. The target's distinction between measured `media_seconds` and
legacy active-window `recorded_seconds` is retained; no warning or tolerance is weakened.

### Admission and privacy

Storage admission uses unrounded capacity, preventing 1.96 minutes from becoming a passing
two-minute minimum after display rounding. Readiness resolves configured FFmpeg/ffprobe
paths through the same existing tool resolvers as capture. A virtual data-only take does
not invent a sound encoder; a requested microphone is included in the tool/disk budget
before a take directory is reserved. Microphone parsing is shared by preflight and start.
Room permission is checked again when countdown becomes active and when a paused take
resumes, before reopening media. Ready retains the existing refusal to record raw native
`rust://` output; native media support is held in Parts.

### Performer sender and host lifespan

Two coroutines could drain the same buffered frame across an awaited WebSocket send,
duplicate the frame and both remove it, raising IndexError. One async lock now owns the
buffer drain and new-frame send. Closing the sender cancels its reconnect task; a late
handshake closes the newly arrived socket instead of reviving a closed sender. A closed
sender does not buffer or reconnect. Re-entering host lifespan retains the performer
objects and rebinds them to the new sender. Shutdown ends the sender before its renderer.
The manager uses the same configured renderer control URL as the existing runtime.

Ready excludes the donor's retargeting/adapter changes. Its existing MocapRetargeter,
Rust runtime/routes, renderer source and packaged executable remain byte-identical to
the selected target. Separate full-host reentry execution validates the promoted lifecycle
against that target renderer; native full-host tests belong to the held candidate.

### Mode recording ownership

The route now owns and shields the whole picture/sound startup task, rather than only the
camcorder path. Stop/PANIC waits for it before finalizing. Validated microphone and mode
options are captured before yielding, so cancellation of the initiating HTTP request does
not erase the choices needed by the still-owned startup.

Independent review also reproduced two older mode defects: ordinary gather returned while
a sibling start continued after the take had stopped; and a failed encoder stop lost its
source/take key, so subsequent Stop could not retry. Narrow fixes settle all starts and
retain source, take and completed-media ownership until finalization and registration
succeed. A mode finalization error propagates through CaptureNotFinished to an explicit
409 or PANIC error while the take remains pending. The accompanying controlled regression
results and actual media runs are listed separately below.

### Browser final data event

PANIC makes MediaRecorder.state inactive synchronously; final dataavailable and stop events
arrive later. Ordinary Stop previously invoked the onstop callback manually when it saw
inactive, sometimes committing an empty or truncated journal before the browser delivered
its final bytes. An observation trace showed the premature finalizer before a genuine
31,924-byte event. Existing broad tests could pass because unrelated audio shutdown delayed
journal commit long enough to mask this ordering defect.

A deterministic real-browser event-order regression failed on the old code. The minimal
repair asks an active recorder to stop and leaves an already inactive recorder's native
stop event to own finalization. It does not call the handler early. The five-case browser
suite passed afterward, including immediate PANIC, the scheduled ordinary-Stop race,
short takes, a real decoded saved clip, and explicit empty-journal refusal/recovery
retention. The synchronous PANIC stop requirement is unchanged.

### Durable measured timing and honest failed-stop state

The capture report previously lived only in engine memory and the Stop reply. It is now an
atomic, registered `pubcast-capture-report/1` sidecar carried by the existing portable-take
data-file mechanism. Successful Stop persists measured per-piece clocks and feed accounting
before registering queued media. Reload and portable export/import retain the report and
its hash; both Stop endpoints restore it when no in-memory report remains.

The filename cannot replace session metadata when the take itself is named capture_report.
Existing unrelated files and symlinks are refused without changing their contents. A failed
metadata commit no longer falsely attaches a data file in memory. Failed timing writes
retain queued original media for an in-process retry. PANIC/shutdown no longer declares a
take stopped when collection/finalization failed; the same owned work remains retryable.

This is evidence preservation, not an additional capture clock or an alignment algorithm.
After import, the physical media filename is prefixed by the existing importer; its retained
artifact name is the mapping to output_file. A host crash between sidecar write and metadata
attachment does not automatically discover the unattached sidecar or unregistered media
on restart. Files are retained, but automatic recovery across that intermediate failure
remains an explicit Parts acceptance gap.

### Native lifecycle repairs retained in Parts

The full candidate cleans up an owned renderer when startup fails or is cancelled during
connection retry, rechecks room permission after the awaited stream handshake, and preserves
the original startup error if cleanup also fails. Stop shields its owned finalizer through
caller cancellation. Input drain, EOF completion, terminate and kill/reap phases have bounds.
An unreaped encoder remains owned and visible as recording/finalization_pending, blocks a
new start and private-room changes, and can be retried. A failed take does not become success
because a later retry finally reaped its child.

Real FFmpeg fault tests complement controlled lifecycle tests. A cancelled stop produced a
fully decoded VP8 file with thirty-four frames; the stalled-pipe/SIGSTOP test required kill,
retained sixty-two decoded frames and reported failure. Eighty-nine frames handed to that
encoder are not misrepresented as eighty-nine frames surviving in the file.

## Why native multicamera remains in Parts

The instrumented test encodes actual renderer output, changes the performer pose before and
after pause, decodes the files, and locates the movement in both cameras. The normal run
produced 186 and 184 frames. Correct per-piece native first-slot clocks placed both observed
movements at the same timestamps. Using only the joined file's initial origin left the
second movement about two frames apart.

With an actual controlled 0.35-second delay in the second camera's resume, files contained
195 and 183 frames. The unchanged six-frame bound failed. Resumed first slots differed by
0.3666665 seconds, or eleven frames. Per-piece clocks still accurately placed the movement,
but those clocks cannot recreate the early resumed footage omitted by the delayed source.
Generic FFmpeg progress probes also began roughly two-and-a-half to three frames after the
native first slot, so native first-slot accounting must not be discarded.

No threshold was widened, no fake padding was inserted and no synchronization claim is
made from successful file decoding. Coordinated start/resume, explicit missing-coverage
handling and an accepted interchange mapping need to be proved together before promotion.
The entire dependency chain stays together in the Parts package instead of selectively
activating an incomplete native recorder on assembly.

## RAN: verification and evidence

Evidence is in `handoffs/evidence/recording-day-audit-2026-12-09/`. Command manifests identify
selected tests, source hashes, environment and timestamps. Overlapping runs below are not
additive totals. Controlled socket/process boundaries are labeled and do not substitute for
real browser, host or encoded-file evidence.

| Executed scope | Actual result | Meaning and limits |
| --- | --- | --- |
| Final selected assembly, local b8d0203 / published code 8b38946 | **155 passed, 1 skipped, 0 failures/errors** | Nineteen Python files / 156 collected cases; 501.32 seconds. Actual existing renderer, live files, mode/fault recovery, browser5 and host reentry. Only tmpfs disk-full test skipped. All pinned source/test hashes unchanged. |
| Final selected-assembly Node contracts | **All five scripts exited 0** | Separate sequential script execution; do not add these to Python counts or infer unreported TAP counts. |
| Performer/camera/mocap focused group | 72 passed, no skips | New controlled queue/late-connect tests were red first; additional donor mocap tests are not all promoted. |
| Capture lifecycle/safety/clock/crash group | 27 passed, no skips | Includes real interrupted-start sound output and independent full decode. Final lifecycle assertions were also rerun separately. |
| Capture final lifecycle checks | 6 passed | Cancellation, retained outputs, timestamps and output filename mapping; controlled process boundaries. |
| Mode startup real-media regression | 3 passed | Includes an actual FFmpeg sound source retained and decoded after the initiating request was cancelled. |
| Timing/portable take/PANIC regression group | 57 passed | Eight timing cases plus existing portable/mode/reconciliation tests at that checkpoint. |
| Controlled mode error ownership, after collision correction | 17 passed | Seventeen controlled process/storage cases; the original fifteen were all red before the ownership fix. A further reserved-name case was red before its path correction. |
| First expanded full-candidate run at 72476dd | 337 passed, 7 failed, 1 skipped | All 62 pinned files unchanged during the run; Node contracts separately 12 passed. This is a retained failing combined run, not final acceptance. |
| Corrected release-hygiene environment | 3 passed | Same production and test bytes; temporary directory moved outside all Git ancestors. |
| Final timing endpoint suite | 10 passed | Real storage/export/import with a controlled completed capture boundary. Initial new action fixture used confirmed instead of the API's confirm; that setup error is retained and corrected. |
| Native finalization audit | 13 passed, no skips | Includes two real FFmpeg fault cases; remaining cases control async/process boundaries. Held in Parts. |
| Loopback mode fault suite | 5 passed, 1 skipped | Killed encoders in three modes, next-take recovery, killed-host/no-orphan/restart; tmpfs mount for actual disk exhaustion was denied. |
| Browser repair initial five-case run | 5 passed, no skips | Final-event ownership and journal behavior; a 32,071-byte saved clip independently decoded at 1280x720. |
| Final browser file with actual-start fixture precondition | 5 passed, no skips | No observation plugin, 51.18 seconds; trusted 34,873-byte final data, exactly one native finalizer, independently decoded 1280x720 saved clip. Existing stop limits unchanged. |
| Faults after established-media fixture correction | 3 passed, no skips | All three killed-encoder modes; actual first-media waits 3.761/2.536/1.992 seconds. Full decode assertions unchanged. |
| Pause test after admission-based scheduling | 1 passed | Actual pause 4.038 seconds within unchanged 3.5–4.5 bounds; Program/color/sound checks passed. Paired cut-overlap case still failed. |
| Same overlap test on untouched efe6255 | 1 failed | Red file 7.433 seconds for 3.7915 seconds logically on air plus existing 3.5-second allowance. Only explicit-loopback fixture URLs differ; production bytes are unchanged. |
| Additional browser paths | 3 passed | Two existing embedded typewriter cases and one native Director image decode/camera cut; native case held in Parts. |
| Locked Rust source tests | 59 passed, none failed/ignored | 28 library and 31 renderer; Linux source copy with exact tracked fixture and online locked dependencies. |
| Optimized source continuity | 1 passed | 113 fresh frames against unchanged minimum ninety; 152 output frames include thirty black and eleven repeats. Full decode succeeded. |
| Optimized source full-host integration | 2 passed | Real authenticated host, Program and two camera files, PANIC, persisted timing, repeated lifespan and fresh performer delivery. Full decodes succeeded for 31/78/77 frames. |
| Native two-jump normal diagnostic | 1 passed | Piece-clock movement alignment; whole-file initial-origin-only mapping still differs after resume. |
| Native delayed-resume diagnostic | 1 failed | Deliberately injected real resume delay exposes twelve-frame total-count difference and eleven-frame resumed origin difference. This is an open acceptance failure, not a skipped test. |
| Checked-in offline Rust dependency resolution | Failed, exit 101 | Current vendor source lacks locked base64. An online build does not satisfy offline acceptance. |

The complete current native candidate was not rerun as another full combined selection.
Its retained combined result is 337/7/1 at 72476dd; focused follow-ups above identify the
subsequent corrections. The exact final selected assembly was independently executed in
full as the 156-case selection and passed 155 with one explicit skip. Its original target
renderer remained in use. The existing overlap test passed in this run; its earlier
candidate and untouched-target failures remain open evidence, not a claimed latency fix.

### First combined-run failures and their exact scope

The expanded 36-selection candidate run at local code commit 72476dd took 391.07 seconds:
337 passed, seven failed, one skipped. Node's twelve contracts passed. The source hashes
were unchanged; later corrections must be distinguished from that original tested snapshot.

- Two release sanitation tests correctly refused a temporary directory under a Git ancestor.
  Both tests were rerun unchanged with the full three-case hygiene file under /tmp: three
  passed. The sanitizer was not changed or bypassed.
- The camcorder mode test asserted the old exact two-item data-file list. The intentional
  new timing sidecar made that assertion stale. It now requires all three data files and
  verifies the saved capture report against the actual Stop response and artifact names.
- An early-PANIC browser test received no encoded media. A separate observational run
  proved five real Program input frames but a trusted native final data event of zero bytes,
  followed by one trusted native stop/finalizer. There was no premature manual finalizer.
  A fixed elapsed wait or observed input frames does not guarantee encoded output; truly
  empty media must remain an explicit refusal with recovery retained. The measured native
  start event arrived 1.523 and 0.847 seconds after start() in the two PANIC cases. The
  fixture now waits for that real start event before the unchanged half-second sequence,
  still requiring zero earlier delivered chunks and the same one-second Stop limit. The
  final uninstrumented five-case run passed; production JS did not change for this setup fix.
- One live-camera case produced 7.266 seconds of the first red source for a 3.6645-second
  logical on-air interval, exceeding the existing additional 3.5-second allowance by about
  0.1015 seconds. Its old source stopped only after the new source delivered picture. This
  observed cut-readiness latency is kept visible; no timing tolerance is widened. An
  isolated candidate rerun also failed (blue 7.733 seconds versus 3.685 seconds plus 3.5).
  Untouched efe6255 reproduced the same criterion failure (red 7.433 seconds versus 3.7915
  plus 3.5). Actual Program duration and camera/color checks preceding the assertion passed.
  The first-frame, cut, worker, pause, input/output arguments and capture-clock methods are
  unchanged from the target. This establishes a pre-existing latency limit, not a repair
  or an exemption. It remains included in final selected-assembly acceptance.
- The pause case failed on recorded paused_seconds=3.455, not on Program duration. The
  fixture scheduled resume at an absolute take time after Pause had waited behind a cut.
  The Program itself measured 11.208 seconds against 11.2 seconds of recorded active time.
  The fixture now schedules its promised four-second pause from actual admission; the
  rerun recorded 4.038 seconds and passed the original 3.5–4.5-second bounds and media
  assertions. Pause-admission scheduling and the cut-latency criterion are distinct issues.
- The killed camcorder fixture killed red while its encoder still reported frame=0. Its
  retained file was a 674-byte WebM header that did not decode; the failure report named
  that exact file with return code -9 and no measured media duration. A fixed sleep had
  not established the fixture's claimed mid-take precondition. The fixture now waits,
  with a thirty-second failure deadline, for independently decoded media before retaining
  the original three-second established-media interval and injecting the kill. All three
  modes then passed unchanged decode/retention/timing assertions. Recovery after committed
  media and interruption before the first media frame are separate behaviors.

Independent final review also caught a new recovery filename collision: a failed startup's
segment could retain an existing predicted filename while the engine and artifact used the
actual reserved -2 name. The original file was untouched, but replay could select the wrong
picture. The segment now takes its actual returned output path; the regression checks the
original, partial file, registered artifact, capture report and saved mode record together.
It failed before this narrow correction and passed afterward.

Raw failing output contained a disposable test password in the fixture representation.
Shareable evidence redacts that value, preserves the exact assertions and all JUnit cases,
and records hashes of both original and redacted files. Runtime credentials and traces are
excluded from the repository evidence package.

### Earlier failures and setup corrections kept visible

The original reconciliation's pause assertion failed; the concurrent target corrected the
measurement contract and its test. The audit preserves and reruns that target correction.
Multicast tests initially skipped because FFmpeg selected an unavailable default interface;
the local rig now explicitly uses loopback. The first killed-encoder duration assertion
ignored the measured Program origin; independent decode and clock evidence established the
correct stop-minus-origin comparison, without changing the existing tolerance. The test
also now verifies the black recovery tail.

The first isolated Rust test copy omitted the test-relative WalkingGirl fixture: five
renderer tests failed until the exact tracked fixture was copied. No source repair is
claimed for that setup correction. The debug renderer's fresh-frame throughput case failed
at seventy-three versus ninety; the unchanged case passed using both the packaged binary
and an optimized source build. Neither result establishes sustained hardware throughput.
The controlled browser race and mode ownership regressions preserve their genuine failing
runs before the corresponding fixes.

Python used 3.12.16, FFmpeg/ffprobe 7.1.6, Node 24.22.3 and official Chromium 151.0.7922.34.
Playwright 1.62.0 matches the earlier executed environment but differs from the repository's
1.56.0 development pin; this audit does not claim to test the pinned combination. Dependency
consistency passed. Task-local Rust/Cargo 1.100.1 built unchanged locked source in an isolated
copy; incomplete checked-in vendor configuration was not used for that online source build.
Compiler warnings about full-animation configuration and unused fields remain visible.

## NOT VERIFIED and remaining Parts acceptance

1. The existing generic live-camera cut overlap budget. It failed on both the full candidate
   and untouched target; the actual Program kept its expected clock and decoded correctly.
   Resolve source-readiness latency without hiding it behind a larger allowance or silently
   trading encoding quality. The safety integration preserves that code and profile.
2. Coordinated native multicamera start/resume with delayed or failed feeds, correct piece
   alignment and explicit missing-coverage semantics. Preserve the failing diagnostic and
   original six-frame bound. Resolve the actual coordination/coverage contract before merge.
3. Windows/DX12 and the preserved Windows executable. No Windows process was run here.
4. Truly offline locked Rust build using the repository's vendor source. Complete and review
   missing dependency/license/checksum packaging, then build with networking unavailable.
5. Physical camera/microphone devices, real sound/video synchronization, sustained intended
   camera count/resolution/rate, long recordings, reconnect and high disk pressure.
6. A source killed before any encoded frame can leave a retained, explicitly failed header-only
   file. The observed 674-byte WebM did not decode. Mid-take fault recovery applies only once
   actual media has been committed; no guarantee that every failed partial file is playable.
7. Actual filesystem exhaustion (tmpfs mount blocked here), automatic discovery after a crash
   between sidecar write and metadata attachment, and external-editor interchange acceptance.
8. Every unrelated application feature, arbitrary character assets and every browser/platform
   version. Short synthetic Linux tests do not establish these broader behaviors.

The exact packaged Linux renderer remains SHA-256
`a91e6130fd486705213b862fbf8ee2ffd213494d0538151ae2e4b62779ef2fed`.
The separately built optimized binary is
`e46c92132ba6f4b5d4ad35870614e3c30b72db58d5d94a4248cad9ab380fb389` and was not substituted
for it. The unexecuted Windows artifact is preserved unchanged as Git blob
`562c295af0d08582671ac7baf6ef1588240dca5d`, SHA-256
`451d4700fb20d7e285949d17e032740829501a55ac1aec0b29adbf67c7b37ac1` (8,339,577 bytes).
The original donor and PR retain their original artifacts.

## Publication, preservation and rollback

The published generic code object is
[8b38946742d50b98cfef612b6b06ce39beedee15](https://github.com/whatsupjosie/December/commit/8b38946742d50b98cfef612b6b06ce39beedee15),
with exact tested code tree `b4edffaa762b244a7a743e66a8de62ed3e16699e`.
It contains twenty production/test file changes relative to efe6255, with no native binary,
Rust source, original asset or active-workflow change. The corresponding local acceptance
commit was b8d0203378b998ce2f743a1fbd6f045d84344e4e. GitHub API commit metadata differs;
exact tree equality, not an invented identical commit ID, connects local execution to publication.

The full held candidate code object is
[30e944592f8bc85b795e3012bb03b5a2da62329b](https://github.com/whatsupjosie/December/commit/30e944592f8bc85b795e3012bb03b5a2da62329b),
code tree `88ea5752bf15d654eeb54c1a9b52f46ae613874a`, matching local 7a38d65414e6e63b0cea1c2a50144e34fc3721bb.
Its parents retain the generic code and original fa7bd631 proposal, thereby retaining both
source histories. Subsequent publication commits add this handoff, signed manual and evidence;
they do not modify the accepted code/test blobs.

The [Parts package](https://github.com/whatsupjosie/December/tree/parts-assembly/patches/recording-reconciliation-2026-12-09)
contains the exact forty-five-path unaccepted code delta, snapshots, renderer objects and
manifest. Its text patch plus declared binary exactly reproduces the candidate's code scopes
from the ready base in an isolated Git-index replay. The test replacements/deletions proposed
by that future candidate are explicit; no such deletion is applied to assembly now.

Final branch readback, workflow observations and code-tree preservation are recorded in
[the publication receipt](https://github.com/whatsupjosie/December/blob/main-assembly/handoffs/evidence/recording-day-audit-2026-12-09/publication-verification.json).

Publication uses expected-head checks and fast-forward-only ref updates. A moved destination
must be fetched and reconciled, never force pushed. Existing active workflow files remain
unchanged; publication commit messages carry [skip ci]. The final receipt records actual
push/PR workflow queries, destination commits/trees and the unchanged main/donor/PR refs.
No workflow dispatch, launch or deployment is authorized or performed by this audit.

The canonical Alex asset remains Git blob 96fa66a728d07d5ff43b0d3d7fc17a466765cec1.
Ready retains the target renderer and native refusal. No original owner assets, original
writing or unrelated concurrent changes are replaced. Parts contains a scoped package and
reviewable delta; never merge the whole parts-assembly branch into main-assembly.

If a promoted fix must be undone, use an ordinary reviewed revert of the published safety
commit(s) on the then-current main-assembly, preserving subsequent work. Do not reset a
shared branch or copy the older candidate wholesale over current assembly. The native
package's base/tree/blob manifest makes its intended future application reviewable without
mistaking it for accepted runtime behavior.

*Signed: ChatGPT (OpenAI), December 9, 2026.*
