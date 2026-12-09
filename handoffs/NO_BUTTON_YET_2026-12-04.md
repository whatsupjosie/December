# Server actions with no button found (rough check, 2026-12-04)

Method: every POST, PUT, PATCH or DELETE route under /api on the running app (85), compared as text against the pages in static, 2i and templates. A match by text can be wrong both ways, and some of these may be meant for programs, not people. **None of these were checked by hand and no button was added for them.**

- POST /api/alex-jeremy/signal
- POST /api/bots/{bot_id}/request-turn
- POST /api/bots/{bot_id}/speak
- POST /api/bridge/connect
- POST /api/conversations/exports/all/raw
- POST /api/dressing-room/resolve
- POST /api/dressing-room/security/code
- POST /api/dressing-room/security/enter
- POST /api/foresight/files/convert
- POST /api/foresight/workspace/check-python
- POST /api/inference/generate
- POST /api/inference/tts
- POST /api/lighting/apply
- POST /api/memory/events
- POST /api/projects/{slug}/autosaves
- POST /api/projects/{slug}/savefile/preview
- POST /api/pub-partner-chat/message
- POST /api/pubworld/prototypes
- POST /api/pubworld/recognize
- POST /api/session/register
- POST /api/session/{session_id}/role
- POST /api/switchblade/route-preview

Also seen by hand: freeze and unfreeze (/api/governance/freeze, /unfreeze) have no button and nothing on screen obeys them, so a button would do nothing.
