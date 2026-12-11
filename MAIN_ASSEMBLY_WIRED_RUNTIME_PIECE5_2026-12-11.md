# Piece 5: the old wired runtime stack, moved out of main-assembly (2026-12-11)

Byte for byte from main-assembly 76bb121. Each blob was checked against that commit.

## Winner: the live boot in main.py

main.py's 12-step boot is the running program. It has BotManager, ThinkingContext
(Jeremy) through PubCastContextAdapter, the Alex/Jeremy bridge, the PubPartner spine
with CompanionAdvisor (companion_support), PEQ care levels (peq_integration), the
hub's input checks and SlidingWindowLimiter, and timeouts and circuit breakers on
every model call (bots.py, llm_orchestrator.py). Sign-in, per-user privacy
boundaries and "no second memory store" are enforced there.

## Losers and why

- `wired_orchestrator.py`: main.py imported it and never used it. Its agent call
  wraps a streaming generator in `asyncio.wait_for`, which raises TypeError on
  Python 3.13, so it could never return a reply (checked directly).
- `orchestrator_wired.py`, `wired_server.py`, `wired_system.py`,
  `unified_runtime_boot.py`, `NUDGE_MINIMAL.py`: earlier separate servers and boot
  scripts for the same program. None is started by run_reach.py or main.py.
- `pubcast_runtime.py`, `companion_core.py`, `companion_runner.py`,
  `conversation_state.py`, `director.py`, `response_composer.py`: the earlier
  companion turn chain. It keeps its own conversation store (the live spine forbids
  a second store), emits canned crisis text (the live advisor removed that on
  purpose), and its autonomous mode calls a paid API directly.
- `eq_adaptor.py`, `gpt_adapter.py`: early care-escalation middleware. The live
  successor is PEQ (peq_broker, peq_observer, peq_integration) with care levels.
- `eq_integration_layer.py`: glue joining the disambiguator and card selector to
  the old orchestrator. The live cue cards and CompanionAdvisor use those two
  engines directly.
- `pubcast_adapter.py`: imported by main.py, never used. The live adapter is
  PubCastContextAdapter.
- `hardened_websocket.py`, `orchestrator_hardening.py`, `test_hardening.py`,
  `rate_limiter.py`: hardening for the old server. Carried into the live hub as
  piece 4 (per-sender chat limit, 76bb121). The live host already had input
  validation, timeouts and circuit breakers.

## What was carried into the winner

- The engines (observation, novelty, contradictions, pacing, acceptance,
  anti-parroting, agency) already live in `companion_support/`, reached through
  the four compatibility files that stay in `modules/wired/`.
- Director's best idea, "no challenge in 8+ turns, may be too agreeable", already
  lives in `companion_support/anti_parroting.py`.
- The per-sender chat limit from rate_limiter (piece 4).

## Tests that left with them

- `tests/test_orchestrator_streaming.py` (only exercised orchestrator_wired).
- `tests/test_eq_transitions.py` (only exercised eq_adaptor).
- `tests/test_companion_recovery.py` is copied here as it stood. In main-assembly
  it keeps its other 11 test functions, which test the live advisor and engines; the import test of the
  removed modules and the legacy runtime test came here with them.

## Stays in main-assembly, listed for the owner

- `modules/wired/meaning_maker.py`: end-of-session meaning. No live equivalent.
  It works on keyword rules ("i have" counts as gain), which is below her
  standard; a model-backed version is her call.
