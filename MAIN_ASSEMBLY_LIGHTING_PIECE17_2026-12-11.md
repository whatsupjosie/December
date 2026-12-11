# Piece 17: lighting apply route and timed preset changes reach the live engine (2026-12-11)

main-assembly commit: see the ledger on parts-assembly (piece 17).

## What was wrong
- POST /api/lighting/apply (mod and up) called `lighting_engine.apply_preset()`. LightingEngine
  (modules/lighting_engine.py) has `set_preset()`, not `apply_preset()`, so every request answered
  400 "'LightingEngine' object has no attribute 'apply_preset'". Its default preset name "normal"
  isn't a preset either.
- Nothing in the host calls `LightingEngine.update()`, the only place a transition moves. A preset
  set with a transition never arrived. The WebSocket path (`lighting_set_preset`, crew and up)
  uses a 0.5 s transition by default, so it never changed the lighting either.

## What changed
- main.py `apply_lighting_preset`: calls `set_preset(preset, layer, transition_seconds)`; refuses
  an unknown preset or layer with 400 (the resolver would otherwise fall back to STUDIO_NEUTRAL
  while the route said it applied the named one); keeps the hub null guard (REG-002) and
  broadcasts the layer and transition too.
- lighting_engine.py: the transition step moved into `_advance_transitions()`; `update()`,
  `get_state()` and `serialize()` call it. No preset values changed.

## Tests, before and after
- Real launcher, owner token, before (main-assembly 9b8df0c): NOIR, standard_night and bogus all
  400 "no attribute 'apply_preset'"; WebSocket `lighting_set_preset` CANDLELIGHT on the avatar
  layer: still STUDIO_NEUTRAL 0.2 s and 1.2 s later.
- After: NOIR 200 and all five layers read NOIR; GOLDEN_HOUR on the background with a 1.5 s
  transition reads GOLDEN_HOUR 2 s later while the other layers stay; bogus 400 "Unknown lighting
  preset"; guest 401; WebSocket CANDLELIGHT reads STUDIO_NEUTRAL at 0.2 s and CANDLELIGHT at 1.2 s;
  0 tracebacks.
- New tests/test_lighting_apply_route.py: 3 failed, 1 passed before; 4 passed after. With
  test_06_regression, test_03_health and test_02_routing: 135 passed before, 139 after.

## Not changed (owner list)
- No page loads static/pubcast_lighting_engine.js, the browser side that draws this lighting.
- modules/lighting.py holds her own presets ("Standard Full Moon", Purkinje effect, designed by
  Josie; also Bright Day, Golden Hour, Van Gogh, Cyberpunk, Broadcast). Nothing loads it and the
  live engine's 36 presets don't include them. Its three-light-plus-sky design doesn't fit the live
  engine's key/fill/rim fields one to one, so it stays in main-assembly as she wrote it until she
  says how it should appear.

## Previous versions
main-assembly-previous-versions/2026-12-11/main.py.before-piece17 and
modules/lighting_engine.py.before-piece17.
