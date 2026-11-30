# Installed: the EQ half of item 24 (2026-11-29)

**Status: installed in main-assembly (commit 5bce15a on `claude/parts-tuneup-2026-11-29`) and tested. The engines are in; PEQ, CRE-EQ and the EQ observation layer are installed and tested but NOT switched on in the host (see below). Copied to Parts-Live-Archive as `eq/`.**

Her go (Nov 29): "Please fix everything and use your best judgment and integrate whatever is left after." Earlier the same day her go had covered PubPartner only, so the EQ half had waited.

## What it is

Alex's EQ side, prepared on Nov 27 for integration (`handoffs/EQ_PUBPARTNER_PREP_2026-11-27.md` in parts-assembly):

- the hardened EQ engines: disambiguation, conversation pacing, situation reading and the emotional orchestrator;
- PEQ, CRE-EQ, the PEQ broker and integration;
- the EQ observation layer.

Her words on the split: "Persistent memory stays with pub partner. The EQ stuff stays with Alex."

## Where it came from

December `claude/eq-prep-2026-11-27` at 41ccde7, made from the `alex` branch at 769645a. The engine files themselves come from pre-dec `claude/integrate-strongest-parts-2026-11-24` d727f09.

## What went in, by path

- **Changed:**
  - `companion_support/conversation_pacing.py`
  - `companion_support/eq_disambiguation_engine.py`
  - `modules/emotional_orchestrator.py`
  - `modules/situation_reading.py`
  - `tests/test_emotional_orchestrator.py`
  - `tests/alex_little_one/test_public_baby_role.py` (its test-client lifecycle fix)
- **New:**
  - `modules/cre_eq/`, `modules/eq_observation/` and `modules/peq/`
  - `modules/peq_broker.py`, `modules/peq_integration.py`
  - `handoffs/EQ_FOUNDATIONS_2026-11-23.md`
  - `tests/test_eq_broker_and_presence.py`, `tests/test_eq_disambiguation_fixes.py`, `tests/test_eq_observation.py`, `tests/test_eq_reader_card_matching.py`
- **Main-assembly's newer side kept:** `.gitignore`, and `tests/test_alex_memory_reach.py`, which has the stepping-stones case.
- **Not copied:** the branch's own tooling for running the alex branch alone: `BRANCH.md`, `STANDALONE.md`, `STANDALONE_DEPS.json`, `tools/standalone/` and `tests/test_eq_engines_standalone.py`.

## Two changes of mine on top, both found by running it

1. **Everyday wins (0.4).** The EQ reader scored a plain win ("I got the part!", "we nailed it", "I hit the target") at 0.05, below the celebration cards' 0.2 to 0.6 band, so a win drew the fallback listening card and 4 tests failed. This was her decision in the Pre-Dec merge plan (Nov 24), whose words on the 0.4 level are "then every EQ and Purfluous test passed". She said to use my judgment, so it is in `_estimate_intensity` with the plan's phrases. Wins are checked after grief, harm, burnout and frustration, so "I won but my dog died" still reads as grief. 4 failed, then 0.
2. **Her crisis rule, "unless the person asks".** The rule as the file quotes it (Nov 23) is "unless the person asks, no referring to services". During ACUTE, `MomentGuard.check` blocked any reply naming a service, even when the person had asked for one. It now takes `asked_for_resources` (default False). A service the person asked for passes; a safety-check question ("are you safe", "is anyone with you") is still always blocked, by her other rule: "Don't ask them that. It makes it worse." `situation_reading` already worked this way (`reading["asked_for_resources"]`). One new test.

## How it was proven (Nov 29, Linux cloud computer, Python 3.13)

- EQ tests, with the orchestrator, situation reading, companion recovery and Alex Little One: 339 passed, 3 skipped. Two of the skips need `ALEX_ENGINE_DIR`; one needs `ENABLE_ALEX_LITTLE_ONE`.
- Every test file named for Alex, EQ, companions, cards, emotion or affect: 338 passed, including `tests/test_alex_vessel_canonical.py`. Her vessel keeps blob 96fa66a728d07d5ff43b0d3d7fc17a466765cec1.
- The Purfluous tests that need the everyday-wins level pass with him installed (`SIR_PURFLUOUS_INSTALLED_2026-11-29.md`).

## Not switched on

PEQ, CRE-EQ and the EQ observation layer are installed and their tests pass, but the host does not start the PEQ broker: `init_peq_broker` is not called from `main.py`. That is the same as on the alex branch. Switching it on is a design step for her: it decides where clinical-hypothesis evidence enters a live conversation.

## Noticed, not changed

The older wired cards (`modules/wired/eq_card_selector.py`, `modules/wired/eq_integration_layer.py`) still contain "Are you safe right now?" and 988 lines. Her Nov 23 rules would not use them. They were not part of this prep and the words are card text, so they were left for her.

## Not tested

Windows and PowerShell 5, a live model's reply, and the eight unbuilt EQ designs, which wait for her go.

## Whole test suite

One whole-suite run covers every install on this branch: see "Whole test suite" in `handoffs/PARTS_TUNEUP_2026-11-29.md`.
