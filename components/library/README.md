# Rearview Foresight reusable component library

Read [START_HERE/QUALITY_STANDARDS.md](../../START_HERE/QUALITY_STANDARDS.md) before each build and again before reporting completion. This is a maintained integration catalog, not a claim that all components are ready. Reuse proven implementations before writing duplicates. Keep code, configuration, version, test evidence, licenses, integration instructions, rollback and status together. Extend through configuration rather than fork-and-forget copies. Keep offline operation and one source of truth.

| Component | Status | Reference |
|---|---|---|
| Character Art learning | Integrated lesson and pre-build checklist; runtime acceptance pending | [Skill](../../skills/character-art/SKILL.md), [local lesson](../../static/character_art/lesson.html) |
| Storage and recovery | Standard specified; shared engine not yet installed | [Contract](STORAGE_RECOVERY.md) |
| Foundry generator, AI services, speech, menus, asset management, diagnostics | Candidates: inspect existing working code before packaging | Application sources and tests |

Applies to PubPartner, PubCast Studio, 2i Writer's Room, Code Collector, Conversation Collector, Pleading Paper, Avatar Foundry, Primp and future editable applications. Do not migrate their persistence or replace working components without independent tests and authorized integration.
