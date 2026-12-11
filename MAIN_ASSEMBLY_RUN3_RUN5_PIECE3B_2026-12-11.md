# Camera bridge copies moved out of main-assembly, piece 3b (2026-12-11)

Written by Claude (Opus 5.5), 2026-12-11, thread "Clear the non-build pile out of main-assembly into archive". Ledger: `handoffs/INTEGRATION_RUN_2026-12-09.md` on `parts-assembly` (Phase C).

Each file is here byte for byte at the path it had in `main-assembly` (`2ca74041a00981849a7303e6e00da72310308f8f`); blob IDs checked after writing. All of `run3_bridge/` and one file of `run5_pubworld_camera/` lost a better-version check against copies the running program already uses. What was carried into main-assembly is named below.

- `run3_bridge/unified_bridge.py` `f9cd680a27b0662d2a635f5aec4c24141442a221`: same bytes as `modules/unified_bridge.py`.
- `run3_bridge/bridge_bulletproof.py` `2d310ed538f44bd74dac25fb05a843671a9e516e`: older copy. `modules/bridge_bulletproof.py` feeds its health sensor from the engine's own reported frame time and fps; this copy used the wall-clock gap between metric calls. Nothing carried.
- `run3_bridge/pubcast_twin_engine_service.py` `c1ed6938fccf4148db4a854db6eac69b7954aa9e`: older copy of `modules/twin_engine_service.py`, which adds syncing with the canonical camera manager. Nothing carried from the code.
- `run3_bridge/test_pubcast_twin_engine_service.py` `b717a79afcfe0589670c74b5f83f049c17cd9b91`: CARRIED. Its three tests now run against the live service as `tests/test_twin_engine_service_contract.py` (3 passed).
- `run3_bridge/pubcast_twin_engine_demo.py` `55ed8a335ec9d4703bb5887ca5a31a3bdb5ed4a8` and `run3_bridge/pubcast_twin_engine_bundle_v2.zip` `ef78f7ca59ba4a9a3c2b90c5bbeceb448bc4b208`: the April bundle these came from (same service, test and demo, plus its HANDOFF, MANIFEST and a main.py patch example).
- `run3_bridge/Cargo.toml` `f28213f66c9d2c4c516765aac467d4c6b7182d4a`: older manifest of `rust_crate/`. CARRIED: its `[features] full-animation = []`. `rust_crate/src/lib.rs` gates four animation modules on that feature, but `rust_crate/Cargo.toml` never declared it, so cargo warned 8 times and the feature could not be turned on.
- `run5_pubworld_camera/distributed_engine.py` `6b20ccc27aef0064a3836053e27247f828227253`: imports `.irm`, `.circuit_breaker` and `.bridge`, which do not exist beside it. `modules/evo/distributed_engine.py` is the fixed copy on `bridge_raw`'s typed message API. Nothing carried.

Left in main-assembly on purpose: `run5_pubworld_camera/pubworld.py` (scene editing, timeline and camera marks; no page calls those yet), `marching_cubes.py` (a smooth look, where the live bake keeps the block look), `PubWorld.jsx` and the two notes.
