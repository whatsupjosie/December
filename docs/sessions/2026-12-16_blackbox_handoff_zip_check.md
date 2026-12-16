# Checking the November 9 Blackbox handoff zip against December (2026-12-16)

Claude (AI, Anthropic), December 16, 2026. Josie uploaded `PubCast_Source_Conversation_Handoff_2026-11-09.zip` with no instructions. Claude checked what it was and whether December was missing anything from it. Josie then asked what else should come over besides the Blackbox plan, and said "Go ahead" to the two files below.

## What the zip is
- A ChatGPT package dated 2026-11-09: the full program at commit `45fde90` of `whatsupjosie/Beyond-October`, branch `gpt/live-studio-setup-2026-11-09` (Blackbox recording work and live studio setup), plus 12 patches showing how that commit was reached, the ChatGPT conversation, and `Suggested_Additions_Fixes_and_Iterations.md` (plan and agreed decisions).
- VERIFIED: all 2,269 files listed in its PACKAGE_MANIFEST.json are present and match their SHA-256.

## What was compared (VERIFIED, read on 2026-12-16)
December tips used: main-assembly `5c33ab5`, blackbox `e5fd750`, archive `8ff772b`.
- All 2,251 program files in the zip were compared by Git blob hash with those three branches.
- 1,263 are byte-identical in main-assembly. This includes every Blackbox module (`modules/blackbox_*.py`, `blackbox_recorder/`, `blackbox_decoder/`, `blackbox_event_language/`) and the seven `docs/testing/BLACKBOX_*_2026-11-09.md` reports.
- 634 paths are not in main-assembly. All but four have the same content somewhere in December (moved or archived). Of the four, `QUALITY_STANDARDS.md` is now `START_HERE/QUALITY_STANDARDS.md`, `data/bots/jeremy.json` is now `data/users/bot-jeremy.json`, and `modules/character_engine.py` and `modules/evo/camera_manager.py` are in archive. The archived copies are newer than the zip's (archive note `MAIN_ASSEMBLY_CHARACTER_ENGINE_PIECE16_2026-12-11.md`).
- 354 paths differ. In 306 of them the zip's version is nowhere in December. A feature-level check looked for functions, classes, routes and page element IDs present in the zip and absent from all of main-assembly. It found eight, and each was replaced on purpose:
  - `waiting_room.html` loadHostLine → the shared `PubcastWaitingRoomHost` component
  - `analytics.html` Moderation Log → "Governance activity" (`/api/governance/audit`)
  - `pubcast_lighting_explorer.html` getCurrentState → `previewState`
  - `manuscript_intelligence.py` → rewritten with one store per writer
  - two tests pinned to the old model picks (Ministral 3B, Gemma 3 1B) → superseded by the Gemma 4 E2B decision of 2026-12-08
  - the bad-emotion-input test → December's is stricter (refuses NaN/inf/None/text outright, bounds finite values, also tests -inf)
  - the control-page test helper that ignored the WSHub page error → December's test allows no page error
- The two files where December is smaller were reduced on purpose: `runtime/spine/performers/animation_authority.py` now imports the single implementation in `modules/animation_authority.py`, and `modules/voxel_studio_integration.py` now reports that its preflight hooks are not connected instead of claiming they were registered.
- Conclusion: December already has all of the zip's program code, in newer versions. No code was brought over.

## What was added (this session)
1. Branch `blackbox`: `docs/2026-11-09_BLACKBOX_Suggested_Additions_Fixes_and_Iterations.md`. This is the zip's `Suggested_Additions_Fixes_and_Iterations.md`, byte for byte. It is the only place the 12 agreed Blackbox design decisions and the five-step plan were written down: a search of main-assembly on 2026-12-16 found neither.
2. Branch `main-assembly`: `handoffs/transcripts/2026-11-09_PUBCAST_BLACKBOX_CONVERSATION_GPT.md`. This is the zip's `PubCast_Conversation_Available_Verbatim_2026-11-09.md`, byte for byte. Its own opening notice says it is a best-effort copy and not a full export. It was scanned for keys, tokens and passwords, and none were found.
3. This record.

Not added: the 12 Recent_Iterations patches (history only; their result is already in December) and the zip's manifests and START_HERE.

## Blackbox status (VERIFIED by reading main-assembly)
Owner settings for archive allowance and retention exist (`modules/blackbox_retention_policy.py`), but `automatic_cleanup_enabled` is False. Compression and date signing exist only as experiments in `tools/experiments/`. None of the five steps in the plan is built: the archive catalog and readers, safe compression, the Blackbox vault with Never Delete, retention and expiry as one lifecycle, and signing/search/backup.

## Next step
Build the Blackbox plan in the order the file gives, on `blackbox` and wired into main-assembly, checking each step against the 12 decisions in that file.
