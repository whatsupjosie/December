# Installed record: character memory, mixed identities (2026-12-16)

**Tested before it went in (RAN, Linux, Python 3.13, software rendering):** GPT's three commits on top of main-assembly `8dc1ae69`: `tests/test_character_memory_privacy.py` 14 passed; wider memory suites 48 passed; real-host probe 15 of 19 (4 failed, see README).
**Correction written and tested (RAN):** new test through the real writer fails without the correction and passes with it; probe 19 of 19.
**Tested again after it was integrated (RAN):** on main-assembly tip, 90 tests passed (character memory privacy and authority, memory access incl. live, memory foundation, system memory conductor wiring, Jeremy cases and vessel, PubPartner memory ABC, per-account, tune-up, Jeremy library live, Cricket line live) and the probe 19 of 19.
**Wired:** `modules/memory_engine.character_memory_ids()` and `recent_character_memories()`, which the host calls at startup (`UniversalMemorySystem.load_from_db`) and from the memory routes; proven through the real host in the probe ("conductor did NOT register Ann as a character").
**Not tested:** Windows; a real personal-AI client beyond the `/api/personal-memory/write` route; a very large `memory_events` table (the new query uses `idx_memory_user` for the per-id lookup; no timing was measured); a character and a person sharing one handle in a real show.
**Manual:** signed line under "Character memory: what characters remember, and who can read it", USER_MANUAL.md.
