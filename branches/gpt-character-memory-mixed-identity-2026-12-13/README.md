# Branch `gpt/character-memory-mixed-identity-2026-12-13` (archived; integrated into main-assembly with one correction)

What it was: three commits by GPT (author name `whatsupjosie`, made 2026-12-13 16:05 Pacific, no commit bodies; the AI is not named in the commits) that stop a person from being treated as a character by the memory system. A person is anyone who has personal-AI memory under their id. Their id must not be listed as a character, their rows must not be read back as a character's memory, and the room conductor must not register them at startup.

- Base: `fbffd54e` ("Only the owner is unbannable; the owner stays unmutable with no window open"). Tip: `a5538fd5`.
- Its commits: `45da406d` (memory_engine.py: exclude mixed identities in all scopes), `e418b2a4` (tests), `a5538fd5` (probe seeds a legacy row between host boots).
- `patches/0001-0003` are those commits as `git format-patch` files; `patches/0004` is the correction below.

What went into main-assembly (2026-12-16, Claude): the three commits, author kept (cherry-picked: `ccea38e3`, `5f7fc1dd`, `4bcf6950`), then `a5808a4e`, the correction, then `faff53eb` (signed manual line under "Character memory" and the session record). Pushed by fast-forward.

Why a correction was needed (RAN): GPT's own probe `tools/probe_character_memory.py` failed 4 of 19 checks with only GPT's three commits (`evidence/probe_with_GPT_commits_only.txt`): a person with one misfiled character-room row was still listed as a character, read back, and registered by the conductor after a restart. The filter recognised a person by `feature_id = 'personal_ai'`; the real personal-AI writer (`modules/memory_ingestor.py`) leaves `feature_id` empty and stores the source in `payload_json`. GPT's unit tests inserted `feature_id='personal_ai'` by hand, so they passed. The correction also checks `payload_json.source` (with `json_valid` so one malformed payload cannot raise). After it: 19 of 19 (`evidence/probe_with_real_writer_correction.txt`), and a new test that writes the person through the real `MemoryIngestor`, which fails on GPT's commits alone.

Known consequence, written in the manual: a character that shares a handle with a person who uses personal AI stops showing its memories (kept on disk).

The branch name is still on GitHub. It is on the "names to remove" list and comes off only with Josie's yes.

Written by Claude, 2026-12-16, session https://claude.ai/code/session_013UWB24bN3cMNv2nLXNRd8B.
