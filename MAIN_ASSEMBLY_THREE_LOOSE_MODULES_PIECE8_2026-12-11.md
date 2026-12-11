# Piece 8: three modules with no caller, checked and moved (2026-12-11)

From handoffs/AUDIT_WHAT_THE_HOST_LOADS_2026-12-01.md, "should be live in chat and have
NO code caller". Each was checked against what main-assembly runs; none is wired in,
for the reasons below. Blobs here are the b386c3a ones.

## modules/cc_memory_store.py (Code Collector memory)
- Owner rule (2024-11-24): "Code collector does not go in main assembly at this point."
- The same blob (4dcca2c046551a75880ca1b0c2c875ab821e09c5) is already on the
  code-collector program branch at modules/cc_memory_store.py.
- tests/test_memory_systems.py imported it at module level, so the Alex and Jeremy memory
  tests depended on it. Its test_cc_memory function left with it (the whole test file as
  it was is in main-assembly-previous-versions/2026-12-11/tests/); the Alex, Jeremy and
  bridge tests stay in main-assembly.
- Before: 4 passed. After: 3 passed (test_cc_memory left).

## modules/secure_secrets.py
- Direct check: sanitize_dict redacts "author", "archive_path", "keyframe" and "monkey"
  (substring match on "auth", "hash", "key"); sanitize_log leaves the second and third parts
  of a JWT in "token=abc.def-ghi"; SecureSecret zeroes its own copy while the caller's str
  still holds the value, so the "no secrets in memory" claim does not hold in Python.
- What it set out to stop is already handled in the live host: query-string WebSocket
  tokens are refused when auth is on (modules/chat_rooms.py), callback parameters are cut
  from access logs (modules/pubpartner_chatgpt_link.py CallbackAccessFilter), provider
  keys are listed redacted (modules/pubpartner_routes.py), and comparisons use
  hmac/secrets.compare_digest (modules/auth.py and others).
- Nothing carried. Winner: the live handling above.

## modules/unified_bridge.py
- The live modules/bridge_bulletproof.py (VoxelBridge, imported by main.py) already
  contains the same V3 "PUBC" shared-memory ring buffer, offset for offset and with the
  same push logic, plus the circuit breaker, TCP and file fallbacks and IRM.
- Winner: bridge_bulletproof.py. Nothing carried as code.
- Finding for the owner list: unified_bridge names the V3 command ids as SET_CAMERA 1,
  UPDATE_ENTITY 2, SET_VOXEL 3, TRIGGER_RIPPLE 4, SHUTDOWN 99, while VoxelBridge writes
  its own CommandType values into that ring (SHUTDOWN 1, PTZ 13, AVATAR_UPDATE 41). If the
  C++ engine reads unified_bridge's ids, VoxelBridge's SHUTDOWN would read as SET_CAMERA.
  The engine's bridge.h is not in the December repo, so this can't be settled here.

## Checks after the move (main-assembly working tree on b386c3a plus this piece)
- tests/test_memory_systems.py, round9 provider and telemetry contracts, every bridge and
  twin test: 47 passed, 2 skipped, 1 failed (test_packaged_renderer_bridge camera focus,
  failing on the 2ca7404 baseline too).
- Real launcher on port 8155: health 200, 0 tracebacks, no import errors.
