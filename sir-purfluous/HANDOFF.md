# Installed again: Sir Purfluous (2026-11-29)

**Status: installed in main-assembly (commit baaf8e7 on `claude/parts-tuneup-2026-11-29`) and tested. Copied to Parts-Live-Archive as `sir-purfluous/`. One commit, so it can be taken back out in one step.**

## Why now, in her words

On Nov 25: "Superfluous right now goes into parts assembly." He was taken out although his tests passed (see `PURFLUOUS_INSTALLED_2026-11-25.md` and `PURFLUOUS_MORE_CARDS_INSTALLED_2026-11-25.md`).

On Nov 29: "Please fix everything and use your best judgment and integrate whatever is left after. You give everything a little bit of attention, a tune-up, and a fix. So long as they're not broken, dangerous, stubborn, and unusual."

He is none of those four, so he went back in. This reverses her Nov 25 call on the strength of her Nov 29 words. If she meant him to stay out, revert baaf8e7.

## What went in

parts-assembly `patches/sir-purfluous/`, exactly what his two Nov 25 installs changed:

1. `0001-salvage-ai-wiring-canon-cue-cards.patch`, from pre-dec `claude/purfluous-cue-cards-2026-11-24` f762b3e. It holds:
   - his character material salvaged from the old scene-director file;
   - the owner canon decisions of Nov 24;
   - the AI Purfluous wired to his whole canon, with paced interruptions;
   - one cue-card deck for offline lines and online cues.
2. `0002-more-cards-diagnostics-fixes.patch`, from pre-dec `claude/purfluous-more-cards-2026-11-24` a959a35. It holds:
   - 160 more cue cards;
   - `tools/purfluous_diagnostics.py` and its fixes.

Files: `modules/sir_purfluous_runtime.py`, `modules/purfluous_cue_cards.py` (new), `modules/sir_purfluous_character_profile.py`, `modules/bots.py`, `modules/character_engine.py`, `modules/character_profiles.py`, `modules/llm_orchestrator.py`, `data/bots/sir_purfluous.json`, `data/characters/sir_purfluous.json`, `data/character_proposals/sir_purfluous_salvage_proposals_2026-11-24.json` (new), `tests/test_purfluous_ai_wiring.py` and `tests/test_purfluous_cue_cards.py` (new), `tools/purfluous_diagnostics.py` (new), `handoffs/PURFLUOUS_DIAGNOSTICS_2026-11-24.md` and `handoffs/PURFLUOUS_DIAGNOSTICS_2026-11-29.md` (new, from today's run).

## How it was applied to today's main-assembly

- **Patch 1:** one conflict, in `companion_support/eq_disambiguation_engine.py` (Alex's EQ file). Main-assembly's side was kept. Since the EQ install earlier the same day (5bce15a), that file already holds both win-phrase lists and EQ's longer loss list, which is what the Pre-Dec merge plan (Nov 24) says to keep ("keep both lists", "take EQ's"). This install does not change that file.
- **Patch 2:** one hunk in `modules/sir_purfluous_runtime.py` missed, because main-assembly added his delivery coaching (`slow`, `underplay`, `stress`, `_quoted_delivery`) after the patch was exported. That hunk (`_Verbatim`, `_KEEP_INTENT`, and splitting `respond` into `respond` and `_respond`) was put in by hand.
- **Check against the source:** every Purfluous file now equals pre-dec a959a35 except the runtime. The runtime differs only by main-assembly's delivery-coaching lines.

## How it was proven (Nov 29, Linux cloud computer, Python 3.13)

- Purfluous, bots, character, EQ, Alex, companion and waiting-room tests together: 441 passed.
- `tools/purfluous_diagnostics.py`, run again (report: `handoffs/PURFLUOUS_DIAGNOSTICS_2026-11-29.md`):
  - soak of 20 simulated users for 50 turns: 1000 replies, 0 errors, 0 slot leaks;
  - 58 hostile or odd inputs: 0 errors, 0 slow, 0 empty;
  - routing: 37 of 37.
- The EQ "everyday wins" level (in `EQ_INSTALLED_2026-11-29.md`) is what lets his celebration cards answer a plain win. Without it, 4 of these tests fail.

## Not tested

Windows, a live model, and a real waiting room with people in it.

## Whole test suite

One whole-suite run covers every install on this branch: see "Whole test suite" in `handoffs/PARTS_TUNEUP_2026-11-29.md`.
