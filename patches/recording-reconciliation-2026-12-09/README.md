# Native multicamera recording — held for integration

Prepared and signed by ChatGPT (OpenAI), December 9, 2026.

**Disposition: the entire native recording integration is held in Parts.** The generic
capture/lifecycle/admission/browser/timing repairs are selected separately for
main-assembly. This is the follow-up audit of draft
[PR #5](https://github.com/whatsupjosie/December/pull/5), not an installation of native
recording into assembly. Never merge the whole parts-assembly branch into main-assembly.

## The concrete remaining failure

The real renderer/two-camera movement test passes normally with 186 and 184 encoded frames.
It fails the unchanged six-frame bound when the second camera actually resumes 0.35 seconds
late: 195 and 183 frames, with an eleven-frame difference between resumed first-slot origins.
Correct per-piece native clocks align the observed movements but cannot recover the missing
early resumed footage. A single initial offset for a joined file is insufficient after
pause/resume. The audit adds no fake padding, invented clock or widened threshold.

The full native source, dependency chain, lifecycle fixes and regression tests are preserved
here for engineering work. The short Linux Program/camera tests, real process-fault tests,
Rust source build/tests and browser image decode/cuts provide useful evidence. They do not
close this coordinated startup/resume acceptance failure.

## Contents and exact provenance

- `unaccepted-code.patch`: reviewable text delta from the selected ready code tree to the
  audited native candidate. Exact base/after blobs and file actions are in the manifest.
  It is an unaccepted candidate patch, not a command to install it on assembly.
- `source/`: exact candidate copies of changed runtime/source/test files, preserving their
  repository-relative paths and executable modes. This includes the packaged Linux renderer.
  Deleted/replaced candidate paths are explicitly listed in the manifest instead of being
  silently inferred from the snapshot.
- `manifest.json`: immutable base/candidate pins, SHA-256 and Git blob IDs, proposed path
  actions and the result of applying the text patch to an isolated Git index. Full historical
  documentation/evidence remains on the audited review branch and in the audit handoff.
- `windows/bin/ws_renderer.exe`: the exact donor Windows artifact, preserved but unexecuted.
- [Full audit handoff](https://github.com/whatsupjosie/December/blob/main-assembly/handoffs/RECORDING_DAY_AUDIT_2026-12-09.md).
- [Audited candidate](https://github.com/whatsupjosie/December/tree/chatgpt/day-audit-2026-12-09).

The original donor remains
`claude/studio-multicam-recording-2026-12-06` at
`02f13b7ecf3e95c36ddd259dae51dad46f200459`. The original review branch remains at
`fa7bd631d5c086887440c1743d28307366721ab7`. The selected assembly preserves concurrent
release sanitation, shared-memory status reporting, measured capture duration and the
independently installed typewriter CSS fix. This package is additive alongside the earlier
[concurrent replay package](../recording-reconciliation-dec9/README.md); it does not replace
that evidence or any other unfinished part.

## Pinned code trees and replay

The selected generic code is GitHub commit
[8b38946742d50b98cfef612b6b06ce39beedee15](https://github.com/whatsupjosie/December/commit/8b38946742d50b98cfef612b6b06ce39beedee15),
code tree `b4edffaa762b244a7a743e66a8de62ed3e16699e`. The full held candidate code is
[30e944592f8bc85b795e3012bb03b5a2da62329b](https://github.com/whatsupjosie/December/commit/30e944592f8bc85b795e3012bb03b5a2da62329b),
code tree `88ea5752bf15d654eeb54c1a9b52f46ae613874a`. Later documentation commits do not
change these code blobs. The final handoff/receipt identifies published branch tips.

The package has forty-five proposed path changes: forty-four text changes and one Linux
binary replacement. Applying its text delta to an isolated Git index and substituting the
listed binary blob exactly reproduced every declared code/test scope of the candidate.
No runtime checkout or shared branch was overwritten by that replay check.

Two Ready-only test files are proposed removals in the exact candidate delta: the old
pose-renderer-only performer host test and the generic assembly test file containing native
media refusal. The candidate has native host/reconciliation suites for the changed capability.
These deletions are explicit in the manifest and patch; they are not deletions made to live
assembly or Parts. A future integrator must retain the applicable generic regression coverage
when accepting the new native capability.

## Existing live-cut latency also remains open

The unchanged main-camera test exceeded its existing on-air-plus-3.5-second source overlap
allowance in both the candidate and the untouched efe6255 target. The target recorded red
for 7.433 seconds against 3.7915 seconds logically on air plus 3.5 allowed. Actual Program
clock/color checks passed before that later assertion. This is a proved pre-existing latency
limit, not a new default/profile change or a repaired behavior. It remains included in final
assembly verification; the safety fixes do not promise to eliminate this source-readiness
latency. Preserve the failure and improve the actual readiness contract without widening
the bound or silently changing encoder quality.

## Preserved renderer artifacts

| Artifact | Original Git blob | SHA-256 | State |
| --- | --- | --- | --- |
| Linux `source/bin/ws_renderer` | e41f0a930aac3d0b01378c92c8adf760d1187af0 | a91e6130fd486705213b862fbf8ee2ffd213494d0538151ae2e4b62779ef2fed | Actually executed on Linux; retained in Parts with native source. |
| Windows `windows/bin/ws_renderer.exe` | 562c295af0d08582671ac7baf6ef1588240dca5d | 451d4700fb20d7e285949d17e032740829501a55ac1aec0b29adbf67c7b37ac1 | Preserved exact 8,339,577 bytes; never executed on Windows here. |

The separately built optimized Linux executable has SHA-256
`e46c92132ba6f4b5d4ad35870614e3c30b72db58d5d94a4248cad9ab380fb389`. Its source-built
continuity and full-host checks passed. It was not substituted for either packaged artifact.
Ready assembly retains its original target Linux executable, SHA-256
`3809cc88fe66195d5a04a7d66cdaab44129f163c2242b970217c59f83cbe1235`.

## Completion gates before native promotion

| Work still open | Required observable acceptance |
| --- | --- |
| Coordinated multicamera start/resume | Reproduce normal and controlled delayed/failed feed scenarios with actual renderer output. Establish the common start/resume or explicit missing-coverage contract, preserve per-piece native clocks, locate independent before/after movement in decoded files, and meet the existing acceptance bound without fabricating media. |
| Portable alignment and intermediate-crash recovery | Preserve exact measured piece mappings through Stop, reload and export/import. Define and verify joined-file/interchange mapping. Crash after sidecar write but before metadata attachment and prove automatic discovery of retained timing/media; current success and in-process retry evidence does not cover that crash interval. |
| Windows native renderer and process ownership | In a disposable current integration checkout on Windows, use the exact verified executable; run the real authenticated host, Program/Preview/cuts, two camera files, pause/resume, PANIC, Stop and restart. Decode outputs independently and prove child cleanup including host termination. |
| Offline source packaging | Repair the incomplete locked vendor package with reviewed licenses/checksums, then build with networking unavailable. The observed offline check fails on base64. The successful source build fetched unchanged locked dependencies online. |
| Sustained intended throughput | Test the intended camera count, resolution, frame rate and take duration. Keep actual media, first-slot clocks, repeated/black/dropped-frame accounting and drift. Short software-rendered 640x360 checks are insufficient for 1080p/4K production. |
| Physical sound and camera devices | Run chosen real inputs, shared microphone admission, pause/resume and reconnect. Independently inspect audiovisual timing and retained recovery media. The standalone native Program recorder remains video-only. |
| Storage pressure and finishing | Execute actual full-filesystem behavior, long-take interruption and recovery, and open exports/interchange in the selected external editor. The Linux tmpfs exhaustion fixture was skipped because mounting was denied. No external-editor acceptance is claimed. |

These are remaining engineering acceptance requirements. They are not instructions for the
owner to repeat checks already performed on her devices. Future integration must compare
fresh tips, preserve concurrent work and remain on an isolated review branch until those
outcomes are proved. The patch's successful isolated-index replay establishes its contents
and applicability at the pinned base, not native readiness.

## How a future reviewer should use this package

Read manifest.json and the full handoff first. Check out the pinned ready base in a new
worktree; verify the listed before blobs before considering any write. Inspect the text
delta and the proposed replacement Linux binary separately. Apply only in that review
worktree, then compare resulting blobs with the manifest. Do not overwrite a current
assembly file because a snapshot here has the same name. If assembly has advanced,
reconcile its changes and rerun the applicable tests. Do not treat the Parts namespace or
old donor STATUS/manual text as a second live authority.

Signed: ChatGPT (OpenAI), December 9, 2026.
