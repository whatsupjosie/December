# PubCast Reach — Step 2 Handoff (2026-10-03): debugging, reader accuracy, conversation posture

Base: PubCast_Reach_CAUSE_STABILITY_LIVE_PATH_2026-10-02 (the latest of three sequential uploads:
WIRING_PASS_CONTINUED -> AFFECT_FOUNDATION_WIRED -> CAUSE_STABILITY_LIVE_PATH).
Previous step (same session) added modules/explicit_language.py + the safety floor (see below).
Result: 997 passed, 3 skipped (same 3 hardware/flag skips). Full run, 97 s, run here. Their last
handoff said a full run timed out; it completes.

## Owner's goal
Nail the conversation approach and EQ measuring: identify emotions accurately; respond so the person is
met where they are (not necessarily mirrored) and given what they actually need; over time, be their friend.
NOT diagnostic, NOT treatment. Own words = significant, not definitive, evidence.

## Step 1 (earlier this session) — kept
- explicit_language.py: negation-aware reading of what people say (replaces the old extractor that scored
  every "I can't ..." as severe self-failure at 0.95, ignored negation, and had no safety handling).
- Safety floor: explicit/possible self-harm language -> presence-first guidance + raised care on message 1,
  independent of baseline maturity and adjudication. Never carries matched text; ids are labels.

## Step 2 — this pass
### A. Debugging (verified bugs, now fixed + guarded by a test)
1. Recording controls 404: launch.html (activate, stop) and basebar.js (marker) called
   /api/recording/sessions/{id}/... ; backend serves /api/recording/{id}/... -> pages fixed.
2. Bots page "Delete" called DELETE /api/bots/{id}, which was never served -> route added (mod role;
   404 for unknown bot). BotManager.delete_config already existed.
3. New tests/test_frontend_route_contract.py: every /api/... URL used by static pages must be served.
   Proven to fail on the original bug and pass after the fix. Known gap kept visible, not hidden:
   /api/rooms/{room}/modlog is called by analytics.html and has NO backend (UI says "No mod log available").
   KNOWN_UNSERVED may only shrink.

### B. Reader accuracy (honest numbers)
- 115 hand-labeled sentences in tests/data/explicit_language_labeled.json (valence + risk tier).
- Fresh batches were scored ONCE before fixing: round 1 = 17/21 (81%), round 2 = 14/25 (56%).
  All misses were then fixed and folded in, so the set is now a REGRESSION guard (115/115), not an
  accuracy estimate. Realistic fresh-sentence accuracy is roughly 55-80%. Treat the reader as a helpful
  first pass. Next person: write a NEW unseen batch, score before touching code, record it here.
- Fixed: negation window, reported speech ("he said I'm useless"), ambiguous words (lost/down/mad/spent/
  empty need a feel-frame), "tired of this font" (not exhaustion) vs "tired of everything" (is),
  admissions ("I'm not feeling great", "I don't feel like myself"), intensified admissions, "I've been
  feeling ...", past-tense feelings weaker, mixed feelings ("exhausted but proud"), more everyday
  phrasings (gutted, devastated, hate myself, nobody listens, feel better), and passive-ideation phrasing
  at the "possible" tier ("everyone would be happier if I was gone", "no one would notice if I disappeared",
  "just not exist", "I'm a burden", took the whole bottle of pills).
- Round-2 risk misses were all indirect/passive ideation. A lexical floor will keep missing some. See
  "Safety" below.

### C. Conversation approach (modules/alex_jeremy_bridge.py)
- `system_alex_guidance.posture` (advisory, derived from System Alex's adjudicated judgment — no second
  emotional authority): reflect (restate what they SAID in plain words; never name inferred feelings,
  or only as a correctable question), order (acknowledge first, then help if wanted), length (shorter
  than theirs when hard), mirror policy (match pace/warmth/plain words; do NOT match agitation,
  self-criticism, hopeless framing, urgency; for good news match energy and warmth).
- New need `celebrate_with` when they share something good (good news used to produce no guidance).
- jeremy_whisper() now renders one compact "Empathy:" line (hedged "may need" because needs stay
  tentative), plus friend principles; omitted when LIMITED data hides details.
- Needs stay tentative on purpose (existing tests + owner's rule). Certainty only attaches to the fact
  that they said something, which lives in posture.reflect.
- Bug found and fixed while testing: "heard" fires for any stated feeling, so stated good news was being
  treated as distress; the distress rule no longer keys on "heard" alone.

## Files
New: modules/explicit_language.py, tests/test_explicit_language.py, tests/test_explicit_language_labeled.py,
tests/data/explicit_language_labeled.json, tests/test_conversation_posture.py,
tests/test_frontend_route_contract.py, this handoff.
Changed: modules/affect_context_engine.py (extractor delegates), modules/alex_jeremy_bridge.py (safety
floor, posture, whisper line), main.py (DELETE /api/bots/{bot_id}), static/launch.html, static/basebar.js.
NEW_AND_CHANGED_FILES zip holds exactly these relative to the latest upload.

## Decisions only the owner can make
1. Safety vs Limited Exposure: when content is LIMITED, safety guidance stays opaque to shared consumers
   (current rule), so a responder reading only the shared packet will not see the SAFETY instruction.
2. Safety floor review by someone qualified before real users. Recommended additional backstop: give the
   live LLM a short STANDING instruction to watch for any sign of risk in context (it reads whole
   conversations and will catch what lexical rules miss). Not added: it changes the prompt for every turn.
3. Whether the "possible" tier should always trigger a direct gentle question (currently yes).

## Not done (priority order)
1. Fresh-batch accuracy rounds for explicit_language (see B); consider a model-assisted second opinion.
2. Per-person self-report reliability from history (bounded, slow, advisory, Limited-handled).
3. Sourced population norms + bias tests (second-language, terse, neurodivergent writers).
   population_prior.py exists only in my EARLIER (superseded) EMPATHY_PASS zip and was NOT ported.
4. Relationship memory ("being their friend"): what they care about, in their words, used naturally.
5. Voice/face/typing-cadence signals are not part of this reading (text only).
6. TTS honesty: /api/audio/tts and /api/inference/tts return HTTP 200 with no audio when the engine is
   missing (misleading); STT/TTS engines not installed (503 on the real endpoints).
7. Route authentication: 194 of 206 simple GETs answer without credentials; default bind 0.0.0.0.
8. Pete engine degraded; Rust renderer unproven on Windows; duplicate module lineages; /modlog backend.

## Not tested here
Real hardware, audio/voice, Windows, GPU, browser rendering, the live LLM provider path end to end.

## Test-isolation note (found by verifying the zip from a fresh extract)
The affect engine keeps per-user baselines in-process, shared across AlexJeremyBridge instances. My first
bridge tests reused user "u", so an earlier test's distress message coloured a later "ordinary message"
test, which passed in the full-suite order and failed when run alone/in another order. Fixed: every bridge
test now uses a unique user id (tests verified in both file orders). Future bridge tests must do the same.

## Sandbox notes
apt-get install -y cargo rustc works (rustup blocked). cargo build --release --bin ws_renderer ~3 min; 23 Rust
unit tests passed. TestClient only mounts many routes inside `with TestClient(app):` (lifespan).
Superseded: my EMPATHY_PASS zip (built on the older wiring-pass base) — use this build instead.
