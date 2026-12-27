# Wednesday EVO semantic publication repair — 25 December 2026

Engineer: ChatGPT (OpenAI). Cumulative local assembly 22 → 23; scoped repair, not a whole-product or entire-donor-repository acceptance claim.

## Inputs and provenance

- Re-established latest cumulative source from the Library's recent listing: `PubCast_Integration_22_Tuesday_Compute_2026-12-25.zip` (23:27 UTC), with accompanying checkpoint. Dec 25 Academy/offline-language files are separate proposals/handoffs, not newer cumulative source. The live `December/main-assembly` tip remains `e124a7116541d075fd79839c185e217ca355e7e6`; recent default-branch commits were also checked. Do not replace the newer local assembly with this older remote tip.
- Read START_HERE owner rules, quality standards, workflow, session rules and the relevant Heart and Mind and VDI decision records. In particular, the owner's Dec 1 decision is “Well, wire in VDI, Jesus. We have it, let's make it useful. Or at least test it enough practically to find out if it's not useful.” Existing decisions on VDI weights and speech controls were not changed.
- Existing `PubCast_Weekday_Recovery_Audit_2026-10-23.md` selected `whatsupjosie/Wednesday-`, branch `evo-semantic-runtime`, pinned commit `a4b193b24c760520cfcf9eb067c68dea100b24d3`. The semantic primitives and prosody path were already integrated in the current cumulative assembly, including later improvements; no duplicate port. Four primitive files were unchanged from the donor and four had subsequent improvements. All eight exact primitive originals were recovered and independently matched against the pinned donor Git blob IDs. The separate local archive `PubCast_December_Archive_Wednesday_Semantic_2026-12-25.zip` contains the eight exact originals and manifest; this is not the entire branch or a published December archive ref.
- The October milestones and current source identify an integrated VDI→semantic→prosody pipeline. The later Alpha Foundry actor performance route in `modules/avatar_imports.py` actually calls the host EVO object's tick; the older Dec 1 comment that nothing calls tick is no longer universally true. General speech route integration and live cameras/audio remain distinct and unverified.

## Implementation

Recovered runtime had a real transaction defect: when a synchronous semantic subscriber exhausted the event bus's bounded recursion depth, `SemanticRuntime.apply` committed the nested state first and then raised during publication. Observers saw revision 1 while the store had silently moved to revision 2, which had no event. This also affected the actual `EVOOrchestrator.tick` path. The donor's original `semantic_runtime.py` had the same order and was byte-identical to the cumulative implementation before repair.

Factored the existing thread-local depth check into `EventBus.ensure_dispatch_capacity`; the coordinator preflights capacity after confirming a semantic change and before committing. The existing publication check remains. No-op batches still work even at the limit. The preflight is synchronous and no subscriber runs before the actual publish. A blocked nested change now leaves the last announced revision intact, returns the existing observable subscriber failure to the outer caller, and permits later legitimate commits. Within-budget recursive notifications, optimistic concurrency, immutability, sync-handler restrictions, provider schemas and newer actor/host integration remain unchanged. This does not guarantee globally ordered event delivery between separate threads, or durability across process crashes.

Changed only `modules/evo/event_bus.py` and `modules/evo/semantic_runtime.py` in the production source; added `tests/test_wednesday_semantic_dispatch.py` and handoff/evidence. No new setting or operator action.

## Executed verification

- Clean isolated parts baseline: 2 failed, 1 passed, reproducing the unannounced revision in the actual coordinator and actual async tick. Both failures are preserved. New tests were not edited between red and green runs.
- Parts-assembly: 108 passed in 13.57s, zero skips reported.
- Local main-assembly after copying the two changed production files and unchanged tests: 108 passed in 14.29s, zero skips reported.
- Command (both green runs): `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q tests/test_wednesday_semantic_dispatch.py tests/test_evo_event_bus.py tests/test_evo_sync_event_contract.py tests/test_evo_semantic_runtime.py tests/test_evo_semantic_runtime_coordinator.py tests/test_evo_orchestrator_semantic_wiring.py tests/test_evo_semantic_prosody_tick.py tests/test_evo_october_integration.py tests/test_evo_alpha_actor_performance.py tests/test_evo_alpha_continuity.py tests/test_full_host_evo_activation.py tests/test_vdi_semantic_adapter.py tests/test_prosody_semantic_adapter.py tests/test_evo_protocol.py tests/test_round9_evo_irm_bridge_contract.py`.
- Full-host tests exercise real FastAPI lifespan and `/api/evo/status`; direct tick regressions run the actual semantic/prosody code and SSML builder. Physical voice output, browser-driven performance, microphones, cameras, model acceptance and production-load behavior were not executed. No test thresholds or existing assertions changed.
- Evidence at `docs/sessions/evidence/2026-12-25-wednesday-semantic/`.

## Remote and continuation

Direct Git fails DNS resolution for GitHub. Authorized connector successfully reads live repository and donor metadata/source, but cannot specify the AI author for a Git commit, and the remote assembly is older than the cumulative local tree. Do not use an owner-attributed commit or force a stale remote overwrite. Preserve full tested local cumulative ZIP and exact local archive ZIP in Library. Remote fast-forward reconciliation and archive branch publication remain outstanding. No remote refs modified.

Next run: do not repeat Tuesday compute or Wednesday semantic recovery. The old Friday companion recovery record `handoffs/COMPANION_RECOVERY_VERIFIED_2026-10-25.md` and current `companion_support` modules already exist; do not re-create those helpers blindly. Review the already-audited remaining Thursday avatar motion/cue and Saturday visual-patch producers against current actual consumers, choose a missing compatible capability and implement/test it. Wednesday Dinner alternate authority remains held pending reconciliation with newer owner-defined Pub Manager/Jeremy/Jeeves architecture. Full installed-model and hardware acceptance remain outstanding.
