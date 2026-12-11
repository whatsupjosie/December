# Records moved out of main-assembly, piece 1 (2026-12-11)

Written by Claude (Opus 5.5), 2026-12-11, thread "Clear the non-build pile out of main-assembly into archive". The run's ledger is `handoffs/INTEGRATION_RUN_2026-12-09.md` on `parts-assembly` (Phase C).

## What this is

123 files that sat at the top level of `main-assembly` (`2ca74041a00981849a7303e6e00da72310308f8f`) and are not part of the running program: old handoffs, reports, audits, manifests, import records, test and compile logs, two delivery patches, one one-off patch script, and three GitHub workflow files. Each file is here byte for byte, at the same path it had in `main-assembly`, except the three workflow files (see below).

## Why each one counts as integrated

- **Records (handoffs, reports, manifests, logs):** checked by script against the build at `2ca74041`. Every code path a record names (`modules/...`, `static/...`, `tests/...` and so on) exists in the build, except names of backup copies (`*.bak`, `*.pre_codex_*`), runtime data and `__pycache__` files, a class name written like a path (`modules/jeremy_cricket.CricketKeeper`), `modules/main.py` (the host is `main.py`), `modules/care_profile.py` (the record itself says it was removed; the live one is `modules/alex_little_one/care_profile.py`) and `rust_crate/README.md`. Records that describe work which is NOT in the build were left in `main-assembly` for the owner instead (listed in the ledger).
- **`changes-from-audited-update.patch`, `changes-from-file-workspace-update.patch`:** delivery patches from October. Every file they create exists in the build (15 and 3 files). They no longer apply in either direction because the build kept working on those files.
- **`codex_add_pubblocks.py`:** a one-off script with a hard-coded Windows path that added `PUB_BLOCK_INCHES` to `modules/voxel_set_contract.py`. That constant is in the build.
- **The three workflow files:** the owner does not want GitHub Actions (rule 5 of the ledger). They are stored under `main-assembly-workflows-inactive/` instead of `.github/workflows/`, so that GitHub can never run them from this branch either.

## How it was checked

- Each file was written from the `main-assembly` blob and then hashed again here: all 123 blob IDs match (column 3 below).
- Nothing in the build refers to any of them: searched every tracked text file outside `handoffs/`, `evidence/` and `recovery/` for each name. The only hits were other records in this same move, an October inventory file under `docs/missions/.../evidence/`, and `README.md`, whose patch paragraph `main-assembly` now points here.

## The files (path in main-assembly, path here, blob)

- `2I_INTEGRATION_TEST_REPORT_2026-10-09.md` `c974e81372abf1fabd8c6ff388ea28be4c80c916`
- `2I_V22_FINAL_VERIFICATION.md` `fe404de3d143681f64c95fec7fca01254b8a2b44`
- `2I_V22_INTEGRATION_STATUS.md` `1b2c1e50461cdb6178e1a552cb6a206951f0ff6c`
- `ADAPTER_AUDIT_2026-10-10.md` `6ec3344dc26ee3fc9d6978a8d472ae004a127329`
- `AFFECT_DYNAMICS_IMPLEMENTATION_2026-10-02.md` `e21fb89defaa48f924b38ddb1dcc1ed741f23ccd`
- `AGENT_RUN_HANDOFF_2026-10-14.md` `73904aec1af114991c98c91a4ca72aa432480c21`
- `AGENT_RUN_HANDOFF_2026-10-14_CONTINUED.md` `525cb6667539511da78f9fbd0aa3bdb6d96c4c68`
- `AGENT_RUN_HANDOFF_2026-10-14_FOLLOWUP.md` `4c3c25d5315275459057b26ac783f8f504afd7ab`
- `AGENT_RUN_HANDOFF_2I_WIRING_2026-10-14.md` `634ade2e8935d911a875444c569c3d9b5bf48e44`
- `ALEX_MEMORY_PERSONALITY_SHA256_MANIFEST.json` `0a9c6cf353cc7fc527e6743dfcfc1cc80a6fef9d`
- `ALEX_MEMORY_REACH_HANDOFF_2026-10-08.md` `123a3c2ab03fdf2c21e90d104b21a52dced6f5f5`
- `AUDITED_FILE_MANIFEST_SHA256.json` `7dfc01fcaead2ca26070503c4ba1a9547967549c`
- `AUDITED_START_HERE_2026-10-09.md` `ba7ff5e509bc8c8efd9bfb80fffd1fe7a0886e9b`
- `BRANCH_PROVENANCE.md` `0b26a3ef33577bc6bf3f463e1f33f9fde8be250c`
- `CAMERA_RECOVERY_ASSESSMENT_2026-08-23.md` `d6b7fc99ec03cf18638e00ab5650ffcd45f7ba80`
- `CODEX_8_ROUND_HARDENING_REPORT.md` `9346b741d221c2419800698f91bbca76e642675e`
- `CODEX_AI_CONVERSATION_SLOT_WIRING_HANDOFF.md` `c606d87189aaebaba8f4bcdf8425021719bfcb66`
- `CODEX_BACKEND_FRONTEND_VOXEL_PREVIEW_WIRING_HANDOFF_20260617.md` `9db881c0d8dd1434e840faf3d3a7dd3224496ed9`
- `CODEX_BEEFUP_HANDOFF.md` `ecb7fd3389f38dc20adb7e4a6b86a42707a88736`
- `CODEX_BEEFUP_ZIP_CREATED.txt` `bc1ead3f4e5d7ac160fed827ae8f030f496a392a`
- `CODEX_BLACKBOX_CAMERA_RECORDING_WIRING_HANDOFF_20260618.md` `9adc1ea12284da7b062c73d895fe6f582e656071`
- `CODEX_CONSOLE_IMAGE_HOTSPOT_HANDOFF_20260618.md` `708ca8adaf557978860936051f2dfd9114a4394a`
- `CODEX_CONSTRUCTION_HANDOFF.md` `ed79c6b11a23eb85ff2ec55614cd3f3a63aad07b`
- `CODEX_CONSTRUCTION_STATE.md` `2b0cb058578a0e3b118effaf2a6ddccef1564cbe`
- `CODEX_FIRST_PRIME_SNAPSHOT_NOTE_20260618.md` `4f97732f3956958ffded39e93c660584f2c1eccd`
- `CODEX_FOUNDATION_WIRING_STATUS_20260614.md` `3accb2c60eb74a798ac51e4fcc6a1272f80fcb49`
- `CODEX_FRONTEND_CHECK_AND_VISUAL_PATCH_ROUTE_TEST_HANDOFF_20260617.md` `f2bad0bdff792b2afddf1c4d786e09b2cb6fa730`
- `CODEX_FULL_WIRING_REBUILD_DEBUG_WRITEUP_20260615.md` `3dd7ed0d8b97116c997a5d0a683899e3b5287e9f`
- `CODEX_PUBBLOCK_VOXEL_KIT_HANDOFF.md` `7f06fb0a797621a0869e1786d75fbfd1dc033ac0`
- `CODEX_READY_WIRING_HANDOFF_20260615.md` `fff93130f77ea4e905c9101a0fd0e13f753edbf8`
- `CODEX_RECORDING_SAVE_IMPORT_EXPORT_STATUS_20260618.md` `807c05e619d1ce158f2e9559c15f7b5de7afe472`
- `CODEX_RESUME_VOXEL_ENGINE_2026-05-02.md` `6205f763ee317eaa215f246a602737d836749a0e`
- `CODEX_SPINE_CHAT_RUNTIME_HANDOFF_20260615.md` `b0395f7afbe6f2e8cb91602390662343f31c4559`
- `CODEX_STUDIO_CAMERA_AUDIO_CONSOLE_ACTIONS_HANDOFF_20260618.md` `cce800b0a1bbe524d7eda0be6d82e4a69a3330f1`
- `CODEX_STUDIO_CONFIRM_FRONTEND_POLISH_HANDOFF_20260618.md` `9e551f329cc3244ed30bc083a84751daf41f3a80`
- `CODEX_SWITCHBLADE_EVOLUTION_HANDOFF_20260615.md` `744f9bdf13cda0d0a7b72036708b075396b00ff9`
- `CODEX_VOXEL_BLOCK_KIT_STATUS_WIRING_HANDOFF_20260617.md` `0061ae80badff399aa649b6c3d56cee5f5a30800`
- `CODEX_WIRED_PREVIOUS_ITERATION_REVIEW.md` `0e9f6f7fc27c7c50db03c61395a208cc6b1727d0`
- `CODEX_ZIP_CREATED.txt` `3c12d732933edcda44391d79ed1098641ca800fd`
- `COMMUNICATIONS_IMPLEMENTATION_2026-10-20.md` `b6d3611b455303a4983a5123ef008f5828951cfd`
- `COMMUNICATIONS_SOURCE_CHANGES_2026-10-20.json` `236c05ab7306b058663f40b1971f25bbe731399c`
- `CONTINUOUS_RUN_CHECKPOINT_2026-10-14.md` `037902ab00503ee8862fd6b02428f74adfdb54bb`
- `CORNER_CUT_AUDIT_2026-08-23.md` `5eb02faef68bb55c2340aeb8d2aee92b6fa0670a`
- `DEEP_RUN_HANDOFF_2026-08-24.md` `f54312b936e6d02109c0683b945f0a6cb240baae`
- `EMOTIONAL_SYSTEMS_WIRING_2026-10-02.md` `1d0a47a013e5c568b34283a3da26d26ba697553f`
- `ENGINEERING_CHECKPOINT_2026-10-24.md` `36e53a0e7098afd09529dbe99a8cd6675f8a5b94`
- `FINAL_FOCUSED_TEST_REPORT.txt` `ce0e19cadb5cca2ab6e6e154c76e1f4213df747b`
- `FINAL_INTEGRATION_HANDOFF_2026-10-01.md` `42506d1c7f9c55f0407cd0f3b5c017c49bf1364d`
- `FINAL_SEAL_DELTA_MANIFEST.json` `7d1b5ce1fb3a41b78116af4acad009def3fb5601`
- `FIRST_PRIME_COPY_MANIFEST.txt` `8e86493925af6f783548049a6d8083cbf6d46c33`
- `FIXES_APPLIED_2026-08-24.md` `cde8daf789af19740e48a4ec69edff1db2be3e92`
- `FORESIGHT_ALEX_MEMORY_PERSONALITY_HANDOFF_2026-10-09.md` `87303ebef0382f53c05a2975bc56cc9e450b3f5e`
- `FORESIGHT_BUILD_MERGE_MANIFEST_2026-10-22.json` `887a5cf5a6f6c70364f37ef54646aef4d5e67ca2`
- `FORESIGHT_COHESIVE_HANDOFF_2026-10-09.md` `c1398112b34cff54862a78b32e457fb195e2a77f`
- `FORESIGHT_COMMISSIONING_AUDIT_2026-10-09.md` `84ac4b26d6996a2c515999734718ad309574cfa6`
- `FORESIGHT_FILE_MANIFEST_SHA256.json` `886905849d67f8408e9b4fa6c82fd4bad038c453`
- `FORESIGHT_NEIGHBOR_INTEGRATION_PASS2_MANIFEST.json` `306ba9bd66f71f64aa7b67a92b644e51a45975c7`
- `FORESIGHT_PORTAL_WINDOWS_HANDOFF_2026-09-15.md` `0531bbe95c9183bb050595e34a225441a01e631c`
- `FORESIGHT_SOURCE_MANIFEST.json` `0dfbd835ba4073f872c9a611154c8b94f05d4e8c`
- `FOUR_ROUND_FILE_MANIFEST_SHA256.json` `777d9b8261e1fcf2f5774d89f6be7ddac9ad6929`
- `FOUR_ROUND_TROUBLESHOOTING_2026-10-09.md` `1ee535245ac81bbd99c7b284ee6c508775c45dec`
- `HANDOFF.md` `9fd7e6788123b2d1b70934658861a2eb348ecac4`
- `HANDOFF_2026-06-10.md` `ccb884e71b3e43bf2a2878610c43f60bea2c51f4`
- `HANDOFF_VISUAL_PATCH_APPROVAL_BRIDGE_20260611.md` `08f9755b556ec0e8c8999a741b4cbba7722531c2`
- `LARGE_FILE_INVENTORY_2026-11-20.md` `8061c056d9a200a9f5c41060e7fbf725b03589f6`
- `LIMITED_EXPOSURE_2026-10-02.md` `b93caed908b0e633c95211ced47a970f7aaaf4b6`
- `MERGE_FILE_MANIFEST_SHA256.json` `7c35d318173b75af419f32205f042c7c819887d3`
- `MERGE_REPORT_2026-11-20.md` `262cc2e82ae2b4d5a2ae5691a76aeeb08b777b98`
- `POST_BASELINE_CHANGED_SHA256.txt` `8b6ffca85b30b573aa8431f4f69a59f2ca73b4fb`
- `PUBCAST_MAIN_EVENT_HANDOFF_09-15-2026.md` `fad7bb39bc86d2dfa47690d6d6c5ee8922628a2a`
- `PUBCAST_MAIN_EVENT_HANDOFF_CHECKPOINT_02_09-15-2026.md` `70401fae37ceec410c1f226e1d0e7312eabbb51c`
- `PUBCAST_REACH_BUILD_HANDOFF.md` `dc0687d3a0aaca0284c6db4c457a1f03d37b891c`
- `REACH_COMPILE_AFTER_IMPORT_001.txt` `e69de29bb2d1d6434b8b29ae775ad8c2e48c5391`
- `REACH_COMPILE_AFTER_IMPORT_002.txt` `e69de29bb2d1d6434b8b29ae775ad8c2e48c5391`
- `REACH_COMPILE_BASELINE.txt` `e69de29bb2d1d6434b8b29ae775ad8c2e48c5391`
- `REACH_IMPORT_001_BREAKING_DAWN_ADD_ONLY.json` `64ffcab31f5823291aa57b2dedd9206833846397`
- `REACH_IMPORT_002_HANDOFF_VERIFIED_LIVE.json` `6b101ac3aece34568432c5a074ebe06f83767a58`
- `REACH_IMPORT_003_PACKAGING.json` `ecf422c6929300d51a7b5dfddb2cfb936f49219b`
- `REACH_IMPORT_004_PUBPARTNER_2I.json` `91cd9e7ba65e39db7892d087c5b69d0eba92bd0e`
- `REACH_IMPORT_005_CONSOLIDATION_WINNERS.json` `c2041689079fd79bc3fa1aa877edda7191948f88`
- `REACH_IMPORT_006_ITERATION_WALLET.json` `b66530410d758eb0588e4398ae748c8597ea8b05`
- `REACH_IMPORT_007_PUBPARTNER_VESSEL.json` `5623d34fe419360d8657e92c2b43e46fe1521be1`
- `REACH_IMPORT_008_HORIZON_MISSING_MODULES.json` `88ba1a0da7f03b4ee49e0b64cb48f5db22fd7836`
- `REACH_IMPORT_009_ALEX_JEREMY_AUTHORITY_SUPERSET.json` `8b8b16b954d626711e4791ec013b8d3157840a3c`
- `REACH_IMPORT_010_AUTHORITY_CONTRACT_MERGE.json` `f4f6f0b0e57cb01b0b1680e26bfaea346167493c`
- `REACH_IMPORT_011_PROVIDER_AND_RELEASE_TOOLING.json` `072207a3e7a95fb55733647e5f9a9e70bb37f14c`
- `REACH_IMPORT_012_BYOK_AND_PUBPARTNER_UI.json` `3cfe7a2d7a5af4b33056fbbcbadfeb42c6e0a49f`
- `REACH_IMPORT_013_AUTH_PERSISTENCE_AND_LAUNCHERS.json` `a409986e9a52077f47193f3bbac16e9570b4d8b9`
- `REACH_IMPORT_014_SECURITY_DATA_INTEGRITY.json` `69bcf4ea4d1a9e3550152db43f58c38867056e2c`
- `REACH_PYTEST_AFTER_IMPORT_001.txt` `ee2290aa9e0da24ee1b291dd86052d2d3c7032b7`
- `REACH_PYTEST_IMPORT002_CHUNK1.txt` `807820aa080fba09198792204eb3e66b7b64fef2`
- `REACH_PYTEST_NOWCURTSEY_BASELINE.txt` `f41cfd3e7de729f4c749ffc5c256891e05a1e2a4`
- `REACH_PYTEST_PUBPARTNER_COMBINED.txt` `20da635c1113432762ba85637bdd744484167eb6`
- `REACH_PYTEST_PUBPARTNER_CORE.txt` `ce04e2b92591fe236d155ec4d2ed74326ac1eb3f`
- `REACH_PYTEST_PUBPARTNER_FEDERATION.txt` `9a24cd7d1889ee69c33e7ef0ec610806e073def3`
- `README_MODEL_EFFORT_GUIDE.md` `d4384beed0ba4c0315e2a503576fc553b881365c`
- `RUN10_COMPREHENSIVE_HANDOFF_2026-08-23.md` `03b83a6c25441c5d24813e980eae504093ca0e11`
- `RUN1_HANDOFF_2026-08-23.md` `759d6064dfd0936bb73dc17e6c3a945659de425f`
- `RUN2_HANDOFF_2026-08-23.md` `e58ef18d7454f535338e69fb672ecacbfa8def1e`
- `RUN3_HANDOFF_2026-08-23.md` `e91f77c66218ee9f1b5f869a8ae1cf47acf41395`
- `RUN4_HANDOFF_2026-08-23.md` `d44936a968a2d7f52d84368ecf6f41ab484fe2f0`
- `RUN5_HANDOFF_2026-08-23.md` `34e48718f5a5bde13d6dc12233aeebd32fb3e82c`
- `RUN6_HANDOFF_2026-08-23.md` `b6989a471634d446dea5c441ea894ada1e98a246`
- `RUN9_HANDOFF_2026-08-23.md` `7ae5c9dbf1aa0d3bd018971a9a627d6f9e01ab62`
- `SECURITY_FOUNDATION_2026-10-02.md` `c8fe3b975974e7f546c3023d2a64ba00c437cdfa`
- `SEGMENTED_CAPTURE_AND_RANGE_PRESERVATION_HANDOFF_2026-10-20.md` `898249db09b82792173cf6893e8274816c1855ad`
- `UNIFIED_INTEGRATION_HANDOFF_2026-10-09.md` `fbc92f13360ccdbee128c66020a5f0cc173a0116`
- `UPSTREAM_BASELINE.json` `e3580a9d1b760707fb4f021eb3b6835934483175`
- `VALIDATION.json` `b744c3088f8f5ec14571a72d560343ea348e33ca`
- `WIRING_PASS_2026-10-02.md` `bafaafbc7e489011549d1a062b7aef7d8f722cad`
- `WIRING_PASS_AGENT_2026-10-02.md` `60de344cff307ddb69b34954b837125a24f01064`
- `WIRING_PASS_AGENT_CONTINUED_2026-10-02.md` `a72e7832f73b3ae2dfc8fe94bdce919269dbc182`
- `WORKBENCH_AGENT_CHECKPOINT_2026-10-14.md` `6da1eeb2dc6272cdfd22a7b029ae19c86d83c4c2`
- `WORKBENCH_READINESS_2026-10-14.md` `89fb7a9e3419d8a78d3cf2d09312055d5ac62c40`
- `WORK_SESSION_HANDOFF_2026-10-14_NEXT.md` `04013b21d141a9adbd1e88e0908218104ee3ae5f`
- `WORLD_CHAT_2I_INTEGRATION_REPORT_2026-09-23.md` `6836c3f81d16919d5f75a3058c062b4e2e26421c`
- `WRITERS_ROOM_HANDOFF.md` `b6df0e0a68a7e0c8cc6410a293386a34087f6179`
- `changes-from-audited-update.patch` `6748e0148ed36a36f0b22e40ebd76d86d0051713`
- `changes-from-file-workspace-update.patch` `77251918525a415a9c9d3685dbdebd81a7fc37fa`
- `codex_add_pubblocks.py` `dcdb6fe609de77d6d97024ef8d6bea57784beac6`
- `.github/workflows/2i-beta-acceptance.yml` → `main-assembly-workflows-inactive/2i-beta-acceptance.yml` `225032cf6e3af1e7a53c8873c6b7c40f37a8a6fa`
- `.github/workflows/2i-chromium-smoke.yml` → `main-assembly-workflows-inactive/2i-chromium-smoke.yml` `24d6258e887f222d1211018120e3ca21c24b1b6d`
- `.github/workflows/camera-cadet-integration-gate.yml` → `main-assembly-workflows-inactive/camera-cadet-integration-gate.yml` `75d7ae0708e8ceeeab84a9b2ec100144d771c045`
