# Modules moved out of main-assembly, pieces 2 and 3 (2026-12-11)

Written by Claude (Opus 5.5), 2026-12-11, thread "Clear the non-build pile out of main-assembly into archive". Ledger: `handoffs/INTEGRATION_RUN_2026-12-09.md` on `parts-assembly` (Phase C).

Each file below is here byte for byte at the path it had in `main-assembly` (`2ca74041a00981849a7303e6e00da72310308f8f`); every blob ID was checked after writing. Each one lost a better-version comparison against code the running program already uses, or tests only such a file. What the winner is, and whether anything was carried over, is on each line.

## Piece 2 (Alex/EQ and conversation)

- `modules/affect_wiring.py` `cf1c7db475dfcb7297003831770f838b4a8ee444`: superseded: its own header says DEPRECATED; alex_core.py does evaluate (line ~840), legacy battery (~856), meet_them_at -> operating_note (~897), affect state save/load (~740-775). Wiring it would double-evaluate each turn.
- `modules/split_llm.py` `3b03238c42a072f35f64606ec2cc7180db037065`: superseded: compatibility shim over llm_orchestrator.py (route/status); nothing in the build calls split_llm.
- `modules/orchestrator_raw.py` `2af42ee9e4930d808580e2661e7a1b8dfe64c12b`: superseded and cannot run: needs modules/agents (AgentRegistry, AgentRuntime), which exists in no branch of December; live conversation runs through bots.py, room_conductor.py and modules/orchestrator.py.
- `modules/event_agency.py` `24555c5093d666b9057e10f2197262f9115fd35d`: superseded by live ledgers: every nudge and turn request is already kept by modules/turn_requests.py (state per request) and written append-only to the Blackbox witness ('partner.turn_request', 'partner.generation'). Its one addition, a priority and confidence on each event, has no reader; nothing was carried.
- `modules/agency_observation.py` `c09b9ad5c9d325a199cac815e2a31e11b5e059ff`: salience scoring for event_agency events; its own docstring says it feeds 'future attention, intention, and permission layers', none of which exist. Goes with event_agency.
- `tests/horizon_ref_event_agency_v1.py` `424f50e8d2bfe7d146a90c3c33c10c5eb9b51dac`: reference test for event_agency (not collected: pytest.ini python_files = test_*.py); its nudge-signature check already fails on 2ca7404 because BotManager.nudge gained bot_id.
- `tests/pubpartner_vessel/test_agency_observation.py` `fc88fda94e1a962fcce0de66e6730eeee14b7420`: tests only the archived event_agency/agency_observation; goes with them (3 tests).
- `tests/horizon_ref_agency_observation.py` `fc88fda94e1a962fcce0de66e6730eeee14b7420`: reference test for agency_observation (not collected); goes with it.

## Piece 3 (cameras)

- `modules/evo/camera_manager.py` `f5458a9669c079c923d7e6212209f1a9cf0ce7a4`: second copy of AdvancedCameraManager. It made a gradient test pattern instead of capturing frames, and returned connected for NDI (no SDK) and for the voxel engine without connecting. The copy that stays, `modules/cameras_advanced.py`, captures through FFmpeg, reports NDI unavailable, and does a real TCP HELLO/ACK with the voxel engine. The evo copy's only extra function was `_generate_test_frame`, the fake; nothing was carried. main-assembly commit 820be17.
