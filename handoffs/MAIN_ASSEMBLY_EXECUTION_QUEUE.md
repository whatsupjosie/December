# PubCast Main Assembly — finite continuous engineering queue

User instruction, December 5, 2026 (Pacific): Treat the Main Assembly review as a sequential to-do list; continue one task at a time, starting with the Rust renderer. This is an execution queue, not another repository harvest. Preserve all existing working systems. Do not promote main automatically.

## Ordered queue

| ID | Work package | State | Acceptance |
|---|---|---|---|
| 01 | Existing Rust renderer: continuous native Program video and recording | ACTIVE | Actual continuous rendered frames with canonical Program/Preview and timestamps; bounded buffering, measurable frame delivery, playable recording, source/build compatibility and graceful failure. Preserve PNG confidence route. |
| 02 | Recording and synchronization | [IN PROGRESS](../docs/sessions/2026-12-28_studio_sync.md) | Complete 30-minute run: guest audio, camera cuts, supported recording modes, playable A/V, synchronized timestamps and no silent loss; preserve original media. |
| 03 | Vision Camera Bot | QUEUED | Correct rotation/projection, actual occlusion and visibility proof; distinguish estimates from rendered evidence. |
| 04 | Take Editor | QUEUED | Correct EDL intervals/timecodes and confirm edits resolve actual recorded media. |
| 05 | Blackbox | QUEUED | Owner settings interface, read-only archive catalog, retention protections and revision-safe changes. |
| 06 | Camera Engine v2 / parallel Camera Cadet | PARTIAL, REVISIT | Existing merged integration and audit are not complete. Finish real performer tracking, director authorization, stationary/ground/aerial operation, shared spatial constraints and rendered footage. Preserve human operators, canonical camera registry, switcher and recording. |
| 07 | Layered performer choreography | QUEUED | Connect existing sequencer to canonical performer animation authority; multi-performer sequence and cleanup proof. |
| 08 | Live skeleton binding and motion feedback | QUEUED | Bind incoming mocap to selected rig, retargeting and authorized scoped motion feedback; actual rendered motion. |
| 09 | Native Voxel Studio synchronization | QUEUED | Canonical selected scene, native asset synchronization, preflight and render acknowledgement/pixels. |
| 10 | 2i Chat Archive workspace | QUEUED | Recover actual conversation collection, export and Writer's Room reader; preserve owner/private permissions. |

## Current cursor
Task 01 remains ACTIVE. Substep 01a (host-side canonical Program/Preview reconciliation and frame identity guard) implemented, Python compiled and 17 focused tests passed against exact source and simulated v1 receiver. See handoffs/RUST_PROGRAM_AUTHORITY_2026-12-05.md. No Rust binary or full-rate output claimed. Next substep 01b: receiver-side atomic role authority/unknown stale-slot handling, bounded/coalesced control and continuous-frame scheduling, and a real Rust build/verification path. Preserve installed PNG confidence and recording infrastructure. Then prove continuous rendered Program video, timestamps, playable recording and failure recovery. Read live tips before writing; do not redo 01a.

## Execution protocol
- Work on exactly one active package; split it into finite concrete substeps and resume at the exact saved cursor, not the beginning of the audit. Do not silently skip blocked gates. If blocked, document the precise blocker and a non-duplicative next action; attempt alternative routes, then report user action needed rather than spinning.
- Compare live branch and overlapping harvest changes; use isolated branches when needed and merge only into main-assembly, preserving concurrent changes; never force push or promote main. Existing hourly repository sweep is a separate harvest workflow; avoid duplicate porting. Use canonical modules, services and authority rather than replacement systems.
- Inspect actual application wiring, test failure paths and existing regressions, compile/build, perform real host/media verification where possible, audit own work for weak code; record what was and was not executed. Keep incomplete activation opt-in and do not label it installed merely because source exists. If environment blocks full proof, save concrete code and evidence and keep acceptance status BLOCKED/PARTIAL.
- Each run writes a durable append-only progress entry and updates the active cursor, with actual commit IDs, commands, test output, observed media and remaining risks. Preserve exact changes and progress events in Markdown backup (full changed source and patches), separate backup branch if appropriate; give user a pinned download link. No invented test results or unverifiable sandbox links.
- Advance only after the current package's acceptance is established, or explicitly record a hard external blocker and stop for user action. Never run the entire queue as a single broad rewrite. When all ten packages are accepted, stop the recurring task and report completion.

## Progress log
- Queue created. Existing Camera Cadet merge and second-pass audit are partial; do not repeat their integration. Start with native renderer.

- 2026-12-05: Task 01a carried out in chat. Host-side role and frame identity corrections 5120bb06e56c524b298fe724f4953556ca39167d, 8195386b4afe5996224ed5de3ac8c4fd110aee93; exact tests e14433947fbb1a125bfe726d06c9332ce240dbfc; CI e31be5092910108033cd52c257e672a3ad226069. Exact-source local Python compile and 17/17 focused tests passed. Real GPU/binary/recording acceptance remains outstanding; next 01b. Handoff 93a5d561a009dd5ec93a0c79568a2a62cd3d230a.
- 2026-12-05: Substep 01b/01c on branch claude/renderer-continuous-2026-12-05 (Claude): real Rust build and tests, depth and wrong-camera fixes, continuous Program stream, WebM recording verified on Linux through the live server. Not merged; Windows and real GPU unverified; task 01 stays ACTIVE. See handoffs/RUST_CONTINUOUS_PROGRAM_2026-12-05.md.
