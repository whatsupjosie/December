# PubPartner cartridge characters in every turn (Nov 29, 2026)

Her words (Nov 29): "If it doesn't have that, then you should add it, but the missing piece from December, it actually talks to the character."

Source: pre-dec `feat/pubpartner-cartridge-context-2026-11-22` at 7b8c7ea, harvested in parts-assembly `patches/pubpartner-cartridge-context/` (PARTS item 14). Reconciled into December's PubPartner by Claude; the donor core and app were not copied over December's.

## What was missing

December could already make a cartridge (File > New cartridge) and give its creator the cartridge's memories. But the character itself only reached the model as a copy taken when the cartridge was made: its name, summary and cadence. Its values, boundaries, tendencies, verbal tics, formality and appearance never reached the model, and an edit to the cartridge's files never reached it either.

## What changed

- `modules/pubpartner_cartridge_context.py` (new, adapted from donor blob fdf5d30): reads the cartridge's `character.yaml`, `voice_profile.yaml` and `appearance.yaml` fresh on each turn, validated with the cartridge format's own classes, size-limited, refusing symlinks and any friend whose registration does not point at its own cartridge folder. It never opens `memories.db`, so reading a character never writes to the cartridge.
- `modules/pubpartner_core.py`: each turn with a cartridge friend carries a `cartridge` block in FCP1 (and a `cartridge=` line in the text the model reads), and the friend profile gains the cartridge's values, tendencies, boundaries and voice without losing anything the profile already says. The turn reports `cartridge_context` (`ok`, `not_cartridge`, or `error` with the reason). A broken cartridge never loses the user's words.
- `modules/pubpartner_provider.py`: the voice contract tells the model to use the cartridge as part of who it is; the starter-model prompt carries it too.
- `modules/smollm_prompt.py` (local chat models): adds the character, its voice and its appearance, in both the full and compact profiles, and the friend's self-concept for friends other than Alex (Alex's comes from her vessel as before).

## What was kept from December, not the donor

Cartridge memories still come only from `_owned_cartridge_memories`: to the cartridge's creator, on a private turn, after checking the creator in both the friend profile and `appearance.yaml`. The donor had a second memory path that checked only the profile; it was left out so there is one rule in one place. The cartridge routes were already mounted in both hosts.

## Proven (Linux cloud computer, Python 3.13)

`tests/test_pubpartner_cartridge_context.py`, 10 passed. The cartridge is made through the signed-in cartridge route, turns run through the real spine, and the model is reached over HTTP at a local server that speaks Ollama's API and records what it was sent.

- Two turns in a row each carry the name, summary, values, boundaries, voice (cadence, vocabulary, tics, formality) and appearance to the model; the creator's private turn also carries her memory.
- An edit to `character.yaml` reaches the very next turn, with no restart.
- Another user, and the creator in a shared room, get the character but not its memories. Changing only the friend profile's creator does not unlock them.
- Local chat models get the character in both prompt profiles.
- A broken cartridge is reported, and the message is still saved and restorable.
- `run_pubpartner.py` launched as a real program with sign-in on: unsigned turns are refused, a new cartridge is made and talked to, the program is quit and started again, and the next turn carries the same character.

With the bridge switched off, all 9 spine checks fail, so the tests do detect its absence.

## Not tested

A browser (Chromium cannot be downloaded on this machine), Windows, and a real model's reply.
