# Whole-program commissioning and debugging run — 2026-12-01

**Scope:** current December main-assembly, pinned to 7ae8a02898224b59b291a7cd29827e605773e420 at design time. This is a commissioning branch, not a deployment or a claim that PubCast is ready. Read ABOUT.md, QUALITY_STANDARDS.md, AGENTS.md and engineering lesson first. No GitHub Actions, no testing against the user's real data, no deleting archived code on a filename guess.

## Execution order and stopping rules

1. Inventory the exact Git commit and clean, disposable checkout. Record OS, Python, Node, browser, FFmpeg/ffprobe, CPU/RAM/disk, device types and provider/fallback state. Install test prerequisites explicitly in the isolated environment if needed; do not download dependencies on application startup. Use a clean dedicated OS user/container and disconnect external accounts/network for offline scenarios. Test infrastructure is not a product feature.
2. Run the targeted smoke profile sequentially, keeping per-stage logs, JUnit, screenshots, media and hashes. A skip, timeout, missing browser, missing device or absent prerequisite is not a pass. If boot/authority is broken, fix it first before interpreting downstream failures. Never loosen a test to hide a defect.
3. Reproduce failures alone on the identical baseline and candidate. Classify product defect, environment defect, test defect, timing/intermittent, or not exercised; record exact observed evidence. Fix root causes on small branches, rerun the original reproduction, neighboring tests and the relevant stage. Reconcile new commits before merging. No simultaneous test jobs sharing host or timing-sensitive CPU.
4. Run the full Python suite plus independent JavaScript tests, acceptance extras and Code Collector/extractor tests. Historical horizon_ref files and other suites outside pytest discovery require explicit classification, not blind execution. Establish actual line/branch and route coverage (use locally available coverage tooling) and manual UI action/feature inventory. A test file name is not proof of exercise.
5. Run both 30-minute gates (single Program and independently admitted two-peer mixed capture) on an idle machine. Keep encoded artifacts and per-minute evidence; check decoded video packet span, actual audio energy and continuity, separate stems, clocks/slate, reload, reopen, export and source provenance. Repeat with each recording mode (Normal Camcorder, Data Only, Program-only) using a dedicated mode-aware run; the existing long-take harness does not prove all three modes.
6. Run the physical-device and promotional rehearsal gates below. Only then nominate a release candidate. Freeze exact SHA, build from scratch, verify license, release manifest, clean portable install, startup and offline operation. Do not sign or publish automatically.

## Test matrix

| Gate | Execute / observable acceptance |
|---|---|
| Boot/authority | Real host starts and stops; route inventory; role boundaries, auth cookies and websocket identity; no secret leaks; correct launch path. Repeat clean boot and restart. |
| Avatar/World | Select both Walking Girl variants, idle/walk/run/gesture, actual rendering on desktop and touch, save selection and reload; independent avatar identity where implemented; world doors, two users, pet; check facial deformation and motion visually. |
| Control Room | One Program/Preview truth, camera registry, shared switcher/mixer, camera cues, transitions, source loss, reconnect, audio controls, director dock and real output rather than green indicators. |
| Capture/archive | Start, pause, resume, stop, separate stems, synchronized clacker, long take, crash recovery, portable export with verified media/manifest; reconstruct unused angles for Data Only; verify source and program recordings according to mode. |
| 2i | New/edit/save/reopen, menus, three views, formatting/undo, file identity and save-as, autosave isolation, conflicting saves, export and studio handoff; test with network off. |
| PubPartner/AI/EQ | Identity and memory isolation, explicit approvals, conversation restore, fallback with unavailable provider, speech and emotional transitions, offline local answering, no unexpected remote calls. |
| Primp | Real browser mirror, import/edit/save/reopen, texture correctness and mobile controls. Missing pytest-playwright page fixture is environment blocker, not fourteen acceptable errors. |
| Code/Conversation Collector | Capture code and conversation from authorized fixture, preserve ordering, export and reopen, duplicate handling, malformed inputs, actual Electron/extension on target platform; inspect archive package integrity. Jest/extractor tests are supporting evidence only. |
| Iteration Wallet / Pleading Paper / other programs | Establish actual entry point, state owner, save/export and runtime tests; verify each launched program separately. Missing entry point or no real test is an explicit gap, never a pass. |
| Recovery | Crash during edit, recording, import and save; restart from official and recover separate draft; failed write/disk-full/permission/concurrency; no silent data loss. Shared 5-minute recovery standard is a requirement, not assumed installed. |

## Known baselines to remeasure
From the November 29 long-take handoff: 2-minute Program path passed; 30-minute run was not reported there. Previous full suite had guest audio/source-track failures, timing-sensitive capture/clacker/GIF failures, missing Primp browser fixture and possible speech dependency failure. These are historical reports, not current results. Current checkout also contains Dec 1 avatar animation work; do not revert it based on the old 10-clip model. Check current files and rerun. Prioritize guest audio continuity and source recording, then data safety and runtime blockers.

## Archival/code legitimacy ledger — every path accounted for, not every path presumed live

The runner emits source-inventory.csv from git ls-files, with provisional classification. For each runtime candidate inspect actual launcher/import/route, dynamic dispatch, JS asset/worker references, Rust/native entry points and exercised tests; use coverage/traces where available. For each archive/evidence candidate identify source revision, retention purpose, whether a live tool reads it, whether it duplicates an installed version, licensing, and whether to retain, harvest, quarantine or propose retirement. Do not remove anything as a side effect of this run. Record file path, origin, SHA, entry point/caller, test/observed evidence, owner, role, decision and reason. A missing static reference does not prove dead code. Trace duplicate state owners and competing versions as findings, not automatic rewrites.

## Promotional composition / show rehearsal

Interpretation of dictated request: exercise PubCast as a complete production system by creating a small promotional show, not publishing one. Use synthetic content and consenting performers only. Create an original 60–90-second show in 2i with opening slate, introduction, interview or demo and closing. Transfer script/cues to Studio; select avatar/camera set; prepare guest and audio; capture Program and source-level assets; perform live switching, a controlled guest disconnect/rejoin, clacker and a real recording. Reopen and review from archive; export portable package, inspect decoded media and sync, use the available reconstruction/export boundary for finishing. Compare intended cue list to observed timeline. Collect stills, media, manifests, actual errors and timings. No promotional quality claim without real output and owner approval. If promotion meant code promotion instead, the preceding release gates are the applicable promotion plan.

## Execution (PowerShell 5 compatible)
From your existing repository, create a separate worktree using the commissioning branch. Choose a new location outside the source checkout and outside real data. Inspect worktree and requirements; use an isolated Python environment with pytest, pytest-asyncio, pytest-playwright, Playwright Chromium, required app dependencies, Node packages, FFmpeg and ffprobe. On Windows use the existing supported launchers, not Linux-only fixtures. No automatic installations or downloads in the runner.

    git fetch origin debug-whole-program-2026-12-01
    git worktree add --detach ..\PubCast-commissioning origin/debug-whole-program-2026-12-01
    Set-Location ..\PubCast-commissioning
    python tools/acceptance/whole_program_debug.py --profile release --plan-only --out ..\PubCast-plan-2026-12-01

Run a new output location each time, only in the clean disposable environment:
    
    python tools/acceptance/whole_program_debug.py --profile smoke --confirm-disposable-checkout --out ..\PubCast-smoke-2026-12-01
    python tools/acceptance/whole_program_debug.py --profile full --confirm-disposable-checkout --out ..\PubCast-full-2026-12-01
    python tools/acceptance/whole_program_debug.py --profile release --confirm-disposable-checkout --out ..\PubCast-release-2026-12-01

The release profile repeats the full suites by design. Use --suite avatar-world (or another listed suite) with smoke to focus a diagnosis; smoke still includes two short recording stages. Individual stage logs and JUnit carry failures and skips; the evidence manifest records hashes. The runner's clean checkout check does not prove isolation from global home/credentials. Use disposable OS user/container and network policy before confirming. Do not run real production/customer data, publish, deploy, or use GitHub Actions.

## Acceptance decision
No regressions; no unclassified failure, skip or missing capability; no data loss; expected A/V streams decoded, synchronized, reopenable and exportable; actual live host and browser evidence; required platform and manual gates satisfied. Track resource growth and set hardware-specific budgets from measured baselines rather than inventing a universal threshold. Retain the complete evidence and commit SHA. Mark incomplete gates as UNKNOWN/BLOCKED, not fixed.

This plan and runner are newly authored; their presence alone proves no product test has passed. The runner's explicit stage list is a starting coverage map, not a complete runtime reachability audit. The operator must review the generated inventory and manual gates.
