# Audit: what the running host actually loads (2026-12-01)

Base: origin/main-assembly cacba21 plus the PEQ watcher branch. Scripts are in tools/audit_2026-12-01/. Why this was done: the owner found that systems she designed were described as built and wired when they were not doing their job (PEQ was the case). "Built", "wired in" and "running" had been treated as one word.

## How it was measured (trust the second one)

1. Static import walk from main.py (reachable_from_main.py): 268 of 319 top-level modules. This OVER-counts, because it follows imports inside functions that may never run.
2. In-process boot of the real host (loaded_at_boot.py): 248 modules actually loaded. 49 of the 51 the static walk missed are still not loaded after boot; media_intake and media_intake_routes turned out to load.

## The 49 that do not load at boot, sorted by what the repo shows (VERIFIED by name search over code, tools, tests and docs)

Launched on purpose, a launcher or tool script references them (fine not to load at boot):
filler_cream, filler_cream_fixture (tools/filler_cream_view.py), pubcast_world, pubcast_world_placement (tools/build_world_json.py, static/world_walk.html), data_checkpoint (tools/pubcast_checkpoint.py), bridge_raw (tools/probe_camera_compute.py), foresight_sidecar (run_reach.py), voxel_studio, mocap_precision, range_preservation, clip_analysis.

Avatar tools the owner says start only when she makes an avatar (her statement, 2026-12-01): universal_avatar_builder_v1, avatar_motion, glb_motion_retargeter, pete_avatar. Note: universal_avatar_builder_v1 and pete_avatar are mentioned only in docs and manifests; no launcher or route for them was found.

Integrated nowhere, only an "incubating" component folder references them: deformation_math, scene_contract, streaming_chain_resolver (bubble stack); contradiction_engine, evidence_layer, theory_graph (truth-testing family); agency_observation, event_agency.

Should be live in chat and have NO code caller (only docs, manifests or tests mention them): cc_memory_store, prompt_context_builder, response_execution_layer, mode_resolver, unified_bridge, split_llm, littlemode_protocol, pubpartner_rephrase, runtime_compat_bootstrap, security_authority, secure_secrets, integrity_checker, linux_enforcer.

Named inside modules/bots.py but not loaded at boot, status UNKNOWN (may load when that character first speaks; NOT tested): sir_purfluous_runtime, pete_character_runtime, repete_runtime, offline_brain, character_engine, pete_repeat_character_profiles_v2.

Not classified: affect_wiring (only a test script mentions it), orchestrator_raw, vault_engine, documents, engine, lighting, vision (generic names, the name search is not meaningful for these).

## Limits of this audit

- Loaded is not the same as used. PEQ was loaded and wired and still missed most of its design. This list is a floor.
- Only main.py was booted. Anything started by another launcher, a script, or the browser side is not seen as "loaded" here.
- Memory side, checked separately: memory items A, B, C are in main-assembly (commit 17602b7, 2026-11-30) and their modules load at boot. Item D (recall defect) was NOT confirmed in the commit list. The Nov 29 chat said the PEQ memory store was not started; the per-person store in modules/peq_observer.py (data/peq/people/<hash>/) is the first version of it and is only on this branch until merged.

## Next steps (not done)

1. Check the character runtimes by making a character speak in a booted host.
2. Take the 13 "should be live, no caller" modules one at a time and decide with the owner which are meant to run.
3. Confirm memory item D.
