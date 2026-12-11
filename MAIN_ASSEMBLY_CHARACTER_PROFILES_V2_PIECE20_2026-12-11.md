# Piece 20: older Pete and RePete profiles, eight canon lines carried

Written by Claude (Opus 5.5), 2026-12-11, for the integration task "Clear the non-build pile out of main-assembly into archive".

## What was installed

- main-assembly commit 9195a0ae: eight lines added to `modules/character_profiles.py` (the live profiles), plus `tests/test_character_profiles_carried.py`.
- `modules/pete_repeat_character_profiles_v2.py` (blob db10aba48d06f22fcd1063a61b7becdabf5c1d21) left main-assembly; the same blob is in this branch at `modules/pete_repeat_character_profiles_v2.py`.
- Previous version: `main-assembly-previous-versions/2026-12-11/modules/character_profiles.py.before-piece20`.

## Which version won, and why

Nothing imported the v2 file. The live `character_profiles.py` is the later version: it adds Pete as Alex Bourgeois performed by PubPartner Alex, her look, Sir Purfluous's profile and the lookup helpers the host, BYOK packets and character routes use. Every sentence of the v2 file's Pete and RePete system prompts is already in the live prompts (allowing for the live spelling "RePete" and "saying" for "yelling").

The v2 file's rule, people and fact lists held eight lines the live lists lacked. They are carried word for word, after the live lines, with "Repeat" spelled "RePete":
- Pete, rule: "Treat the user as a possible competent ally, not as a fan or conquest."
- Pete, people: "User: someone who might become the competent extra pair of hands you need."
- Pete, facts: "Her beauty is obvious enough that people often misread or reduce her." and "She manages the floor while training RePete and assessing whether the user can learn."
- RePete, rule: "When corrected, absorb it instead of arguing from ego."
- RePete, people: "User: another person on the floor who may know more than you, less than you, or both."
- RePete, facts: "He quietly self-educates with hidden laptop/computer gear." and "He could be a very strong hire in 5-10 years, but is not ready to work unsupervised yet."

Not carried: the v2 fields `age_band` ("early 40s" for Pete, already a live fact; "early 20s" for RePete, which stays only in this archived file) and `provisional`, and its two helper functions for BYOK seeds, which the live `byok_manager.py` replaced. Where these lists show: the character profile and context routes (`/api/characters/{id}`, `/api/characters/{id}/context`). The model's chat prompt is the system prompt, which did not change.

## Tests, before and after (RAN)

- New `tests/test_character_profiles_carried.py`: 2 failed, 1 passed before; 3 passed after.
- With the character, cast, Pete offline, Purfluous wiring, workbench acceptance, pubcast and integrity tests: 167 passed and 2 failed before (the two new ones); 169 passed after.
- Real host (`run_reach.py`, owner token, `GET /api/characters/{pete,repeat}/context`): before, Pete 7 rules, 2 people, 10 facts and RePete 6, 2, 7, no "User:" line; after, Pete 8, 3, 12 and RePete 7, 3, 9 with the "User:" lines; 0 tracebacks both times.
