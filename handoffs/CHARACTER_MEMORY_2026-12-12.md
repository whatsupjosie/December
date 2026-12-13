# Character memory: every character remembers, and people are never characters (December 12, 2026)

Written by Claude Opus 5.5 (AI, Anthropic) on December 12, 2026, Pacific time. The work is on main-assembly, in the
commit that adds this file; its parent is 2891149c. RAN means run and seen. READ means read in the code but not run.

## What Josie asked, in her words

- At 14:29 she pasted a prompt written for GPT. It asked to rebuild the room conductor's working memory at startup,
  keep each character's memories private and keep heart data out. At 14:31 she said: "Oh, I was going to ask you to
  take care of this. I didn't realize you were working on something that could interfere. I don't want you to stop."
- At 14:38 Claude asked "Do you want me to make both fixes now?" and she answered "Okay." At 14:48 she said "Do what
  you think is best with your remaining time." At 15:05: "Please continue and please go until the limits stop you."
- **Still open for her:** who may read characters' memories. Claude asked whether any signed-in person could, or only
  the owner and staff. She didn't choose, so Claude used **owner and staff** (roles mod, admin and owner). To change
  it, edit `_STAFF_ROLE` and `_require_read_access` in `modules/memory_routes.py`.

## What was wrong

1. **The GPT prompt's premise was wrong (RAN, 14:34).** The conductor's memory already saves to
   `memory\pubcast_memory.db` in the data folder, and reloads at startup. But it reloaded only the five built-in
   characters (pete, repeat, sir_purfluous, jeremy, default). Any other character lost its memories at every
   restart, though they stayed on disk.
2. **People were getting character memory banks (READ; the leak RAN on the old code at 15:44).**
   - `MemoryIngestor.ingest` route C put every block that had an author into a Universal Memory bank, using
     `get_or_create_bank(author_id)`.
   - The personal AI memory route, POST `/api/personal-memory/write` (`modules/personal_ai_memory_api.py`, mounted in
     main.py), ingests a person's memories under that person's own user id.
   - The room conductor treats every bank as a character. It saves that id's room lines (`modules/room_conductor.py`
     536-545) and registers the id at startup (871-873).
   - On the real host, with the old code, Bob read Ann's personal memory at `/api/memory/ann/recent` with status 200.
3. **The character memory routes were open (RAN).**
   - GET `/api/memory/{id}/recent` and `/search` needed no sign-in.
   - Any signed-in person could POST `/api/memory/store` under any id, which also made that id a "character".
   - Reads created an empty bank for any id they were asked about.
4. **The reload took rows that weren't the character's memories (READ, then tested).**
   - `load_from_db` loaded every `memory_events` row under the character's id. That included Pub World hotspot
     clicks (client_id comes from the request body), events from POST `/api/memory/events`, and the ingestor's log.

## What changed

- `modules/memory_engine.py`: two new readers, `character_memory_ids()` and `recent_character_memories()`.
  - Both return only the rows a character's own bank saved: session `persistent`, project `pubcast`, room
    `character_` plus the id.
  - An id that holds any personal-AI rows (feature_id `personal_ai`) is a person, so it is never listed as a
    character, and personal-AI rows never load.
- `modules/universal_memory_system.py`:
  - `load_from_db` reloads every character that has saved bank rows, not only the five, and loads only those rows.
  - `get_recent` and `search` never create a bank.
- `modules/memory_ingestor.py`:
  - Route C writes to a bank only for an author that already has one (`_author_has_bank`).
  - Route D now also keeps code blocks that no bank took, so a person's code memory isn't lost.
  - People's memories stay in the event log under their own id. That log is read through
    `/api/personal-memory/recent`, scoped to the signed-in person.
- `modules/memory_routes.py`:
  - The two GET routes require sign-in. Owner and staff can read any id; anyone else can read only their own.
  - POST `/store` is owner and staff only (`require_role("mod")`).
  - When sign-in is not enforced (local single-user mode), the checks pass, like `require_role` everywhere else.
- `tests/test_character_memory_privacy.py`: eight new tests. All eight fail on the old code and pass on the new (RAN).
- `tools/probe_character_memory.py`: the real-host proof (below).
- `USER_MANUAL.md`: new entry, "Character memory: what characters remember, and who can read it".
- `START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md` section 13 and
  `docs/sessions/2026-12-12_heart_mind_blueprint_session.md` record that this is built.

## Proof (all RAN in Claude's Linux workspace)

- **Real host.** `python tools/probe_character_memory.py .` starts `uvicorn main:app` twice on one temporary data
  folder, with sign-in enforced.
  - New code: **16 of 16 checks passed.** That includes:
    - a new character's memory coming back after the restart;
    - Ann's personal memory never making her a character, before or after the restart;
    - Ann reading her own personal memory while Bob can't;
    - 401 with no token, and 403 for signed-in non-staff;
    - the conductor registering the new character at startup and not Ann.
  - Old code (e9809b47), same script: **8 of 16.** It failed on these: non-staff could add memories (200), no token
    was answered (200), Bob read under Ann's id (200), Ann had a character bank, the new character's memory was lost
    after the restart, and the conductor didn't register the new character.
- **Targeted tests.** The new file plus `tests/test_memory_foundation_codex.py`,
  `tests/test_module_router_parity_guards.py` and `tests/test_input_contract_guards.py`: 33 passed.
- **Full test folder before the change**, at e9809b47 (code identical to 2891149c): 10 failed, 4509 passed,
  106 skipped, 15 errors, in 55:43. None of them touch memory:
  - 15 errors in `tests/test_reconstruction_e2e.py`;
  - `test_2i_format_matrix` m4a, mov and mp4;
  - `conversation_ownership/test_twoi_chat_exports::test_2i_archive_download_save_and_share_preparation`;
  - `test_blackbox_hardening::test_pcm_is_never_acknowledged_without_its_durable_witness_receipt`;
  - `test_camera_fixes_2026_11_21`, two tests;
  - `test_mini_console_browser::test_the_arrow_keys_move_a_virtual_camera_and_the_up_button_lifts_it`;
  - `test_pubpartner_menus_browser::test_workspace_import_restores_appearance_and_rejects_partial_layout`;
  - `test_pubworld_doors::test_other_players_learn_only_the_public_part_of_a_walker`.
- **Full test folder after the change**, same machine: 8 failed, 4519 passed, 106 skipped, 15 errors, in 54:57.
  - **No new failures.** Every failure after the change also failed before it. The 4519 passed include the eight new tests.
  - Two tests that failed before passed after:
    `test_blackbox_hardening::test_pcm_is_never_acknowledged_without_its_durable_witness_receipt` and
    `test_mini_console_browser::test_the_arrow_keys_move_a_virtual_camera_and_the_up_button_lifts_it`.
    Neither touches memory, so they are flaky (timing), not fixed by this change.
- **The PubPartner Alex vessel is unchanged:** blob 96fa66a728d07d5ff43b0d3d7fc17a466765cec1.

## Not done, and known limits

- **Old rows stay on disk.** Personal-AI rows saved before this fix stay in `memory\pubcast_memory.db` under the
  person's own id. Nothing was deleted. They never load as a character, and the person can still read them at
  `/api/personal-memory/recent`.
- **One edge case remains (READ).** Suppose someone used POST `/api/memory/store` before this fix to file memories
  under a person's id. Those rows look exactly like a character's, so that id comes back as a character. The rows
  can't tell the two apart. The host log lists every character at startup ("RoomConductor registered character: ...").
- **The conductor still registers every bank as a character.** It isn't changed. After this fix, only characters, or
  ids the owner or staff store under, get banks.
- **Not checked:** a Windows laptop, a real model, or a browser page. No page uses these routes yet.

## Next step

If Josie decides who else may read characters' memories:

1. Change `modules/memory_routes.py`.
2. Update `tests/test_character_memory_privacy.py`.
3. Run the tests and the probe again, before and after.
