# Independent ready-patch review — 2026-12-09

**Follow-up status:** root subsequently authorized and the reviewer implemented the two mode ownership corrections. See `MODE_OWNERSHIP_FIX.md` for 15 failing regressions before the change, passing checks after it, final source hashes, and remaining media-validation limits. The findings below preserve the original review state.

Reviewer: `/root/capture_day_audit`. This continuation was read-only with respect to both Git checkouts. Controlled process doubles below are explicitly not media acceptance evidence.

## Scope and snapshots

The audit checkout was reviewed through base commit `996dd5f4ac4f0fe2938e00c60bf2b01247da1ecb` plus the then-uncommitted capture-report and failed-stop changes in `modules/recording.py` and `modules/production_routes.py`. The selective Ready worktree was reviewed as work in progress on `efe62550e2690b1971c1d60beab3332f0418a490`. These are review snapshots, not final publication tips; the parent owns final verification.

Reviewed the tracked whole-mode start change (`21298db`), capture timing sidecar implementation, portable import/export paths, stop/shutdown/PANIC callers, microphone/countdown bookkeeping, and selective Ready diffs in capture, production routes, recording, preflight, main lifespan and performer sender. Related lifecycle and sidecar tests were read. No encoders, renderer, browser or GPU workload was started during this independent review.

## Corrections incorporated by the parent during review

- `attach_data_file` now uses `_commit_metadata`, which writes the proposed metadata before changing the live object. A metadata-write failure no longer claims a data attachment in memory that never reached disk.
- `finish_all_captures` now returns on finalization failure instead of marking the take stopped. The initial controlled reproduction (`review-stop-failure.json`) demonstrated a stopped session while a camcorder process boundary still reported active. New parent tests cover encoder and timing-save failures plus a successful retry.
- Both direct Stop and the studio action are being changed to use saved report fallback, instead of only the direct Stop response.

## Sidecar assessment

`write_capture_report` preserves actual engine reports in schema `pubcast-capture-report/1`, uses the existing durable atomic JSON writer, validates an occupied filename before replacing it, refuses symlinks, and avoids the session metadata name when the take ID is `capture_report`. The sidecar is attached before media registration; a report-write failure retains the already stopped media in the pending queue for a later Stop.

Successful attachment survives the existing session store, restart and export/import. Export copies the data bytes with a manifest digest. Imported physical media names are prefixed; report `output_file` maps to the unchanged artifact name, not the imported physical filename. This data preserves measured timing and native piece accounting; it does not restore missing early frames or make whole joined clips automatically align from one initial offset.

The independent store suite run found **9 passes and one failure** while the new studio-action regression was being written. The failing test supplied `confirmed=True`; the existing API requires `confirm=True`. This was communicated immediately and left for the parent to correct. Evidence: `review-sidecar-before.txt`, `review-sidecar.xml`. This result is not represented as a successful final suite.

Limit: if the host exits after the sidecar file write but before its metadata attachment, existing recovery does not discover the unattached file or unregistered media. Successful attachment and in-process failed-stop retry are supported by the reviewed design. Automatic repair across a crash in that intermediate state is not implemented or verified.

## Selective Ready review

No additional regression was found in the inspected generic capture cleanup, retained output ownership, all-command prevalidation, report filename mapping, microphone-aware readiness budget, current room-permission checks, or performer sender/reconnect shutdown changes. Ready retained the original `rust://` media refusal and did not contain donor native video/runtime promotion at this snapshot. The parent's sidecar and failed-stop fix had not yet been ported when the initial Ready diff was read; the Ready owner confirmed they would be included before final freeze.

## Two confirmed pre-existing mode error ownership defects

These defects are in `recording_modes.py`, which the reviewed Ready changes did not alter. They do not invalidate the narrower request-cancellation fix, but prevent a claim that every mode failure has reliable cleanup/retry.

1. **A sibling source can finish starting after Stop.** The ordinary `gather` in `_start_sound` and `ModeTake.begin` returns early on a source exception. `RecordingModeController.begin` catches it and returns, while a sibling continues. In the controlled reproduction one source raised `OSError`, the sibling waited, and the router then stopped the take without any engine stop call. Releasing the sibling afterward created active key `source_failure~sound~late` while the session was already stopped. Router shutdown did not stop it. Evidence: `review-mode-start-failure.json`; executable reproduction `review_mode_start_failure.py`. No real process or media was involved.

2. **A failed mode stop loses retry ownership.** `ModeTake.end` removes each sound key before awaiting `engine.stop`, while the controller removes the take before finalization and catches the error into an empty result. In the controlled reproduction the sound stop raised `RuntimeError`; the router returned with a stopped session and an active sound key. Another Stop and router shutdown did not issue a second engine stop. Evidence: `review-mode-stop-failure.json`. No real process or media was involved.

These findings were sent to the parent with a recommendation for a narrow settlement/ownership correction and targeted regressions, or an explicit remaining limitation if kept outside this integration. No production edits were made by this reviewer after the read-only review assignment.

## Reporting boundaries

The earlier media/capture/multicamera evidence remains in `CAPTURE_AUDIT.md`. In particular, native coordinated start/resume readiness remains a Parts acceptance issue: an actual delayed feed produced a 12-frame count difference while the original limit remains six. This review adds no evidence resolving that result. Raw initial fault logs contain a fixture credential and must not be published; use the existing sanitized `shareable` copies and redaction manifest.
