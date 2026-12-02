# Handoff: which AI answers (choice, OK picks the best, switch on a usage limit) — 2026-12-02

Branch: claude/ai-choice-2026-12-02, based on main-assembly at cacba21. Nothing was pushed to main or
main-assembly and nothing was deleted.

## What the owner asked for, in her words

- 2026-12-01: "You should be able to choose which AI you want to use it. And if no AI is selected, then
  Hubcast [PubCast] or whichever program should let you know. that an AI is ideal if not required, for
  certain processes, and if you click OK, it will select the best available option. and then tell you
  what the best available option was."
- On what "best" means: "It depends on whether or not there's internet, and it depends whether or not
  there's an active ... subscription." For basic chat: "It's probably better to default to probably
  ChatGPT, or maybe even Gemini, just for basic conversation."
- "if the usage limit pops up, then we need to have it automatically switch to another provider, which
  obviously is going to be GPT, Gemini, or Claude."
- Earlier the same day: "the pub partner EQ system and the pub task EQ system, and even the AI for 2i,
  they should all have everything Alex knows ... There shouldn't be a discrepancy anywhere." and on the
  model: Gemma 4 E2B at Q4, chosen 2026-11-30, should be what's plugged in, "or yesterday or the day
  before when I asked."
- Then: "Switch to it." Read as go-ahead for this build.

## What was built

1. One place that names the default model: modules/default_model.py (Gemma 4 E2B at Q4, registry alias
   gemma4-e2b; one environment variable, PUBCAST_DEFAULT_MODEL, changes it). The local launcher
   (run_smollm.py) now starts it when no --model is given; SmolLM2 stays available with --model smollm2.
   If the model file is missing, the launcher says how to get it (tools\install_local_model.ps1); it
   never downloads anything by itself.
2. The AI choice service: modules/ai_choice.py.
   - Saves the person's choice per user in data/pubpartner/ai_choice/<hash>.json. Only provider name,
     model, the opaque id of a saved key, and a local address are saved. Keys and tokens are never
     written there (tested).
   - No choice: the notice text (NOTICE in the module) says an AI is needed for conversation and ideal
     for 2i writing help and manuscript review, and offers OK.
   - OK ("pick_best"): lists what is reachable right now and picks the first:
       with internet: linked ChatGPT plan, then Gemini, then OpenAI, then Claude, then Mistral, Groq,
       Grok, OpenCode Zen (saved keys first, host-wide keys after), then the local launcher model
       (Gemma), then local Ollama models (Gemma first);
       without internet: the local launcher model, then local Ollama models.
     It saves the pick and reports in plain words which one it picked, why, and what is next in line.
     If nothing is reachable it says so and picks nothing.
   - Switching: when the chosen AI fails with a usage limit (HTTP 429, quota, rate limit), a missing or
     bad key, no internet, or no response, the next available AI answers and the result carries a
     message like "ChatGPT account (gpt-5) hit its usage limit, so Google Gemini (gemini-flash) answered
     instead." The limited AI is paused (10 minutes, doubling on repeats up to 6 hours; 2 minutes for no
     internet or no response; 1 hour for a key problem) and is tried first again when the pause ends.
     A refusal or malformed reply is reported as it is, not hidden by switching. A provider diagnostic
     never switches. The person can turn switching off (auto_switch).
   - Internet check: resolves api.openai.com's address within two seconds; no request is sent.
3. Wiring:
   - pubpartner_core.run_turn uses the service when the host turned it on (spine.ai_choice), and adds
     provider_switch to the turn result. Receipts and provenance name the AI that actually answered.
   - pubpartner_routes: GET /api/pubpartner/ai-choice, GET /api/pubpartner/ai-choice/options,
     POST /api/pubpartner/ai-choice (save a choice or auto_switch), POST /api/pubpartner/ai-choice/best.
     A turn with no provider uses the saved choice, else the launcher default as before; a live turn
     with no saved choice carries the notice.
   - configure_pubpartner_spine(ai_choice=True) turns switching on; main.py and pubpartner_app.py pass
     it. Other callers (tests, scripts) keep the old behaviour.
   - 2i (/api/writers-room/config) and the manuscript continuation use the same saved choice.
   - The Alex and Jeremy slots in modules/pub_partner_chat.py use the saved choice, else the launcher.
   - Mistral, Groq and OpenCode Zen adapters used to drop the HTTP error code. They now keep it
     (adapter.last_error) and the error text includes it, so a 429 from them is recognised as a limit.
4. On screen: static/ai_choice_ui.js (shared; PubPartner loads it).
   - On start, with no saved choice: a "Choose an AI" dialog with "OK, pick the best available" and
     "I'll choose myself". OK shows what was picked and why, and puts it into Friend Setup's menus.
   - Choosing in Friend Setup or Connections saves the choice.
   - A switch message appears in the conversation. If no AI could answer, the failure line says why in
     plain words.

## Verified (actually run, 2026-12-02, sandbox)

- tests/test_ai_choice.py: 37 tests pass (failure kinds, no secrets saved, notice, OK ordering with and
  without internet, nothing available, paused key not offered, switch on limit with message, pause and
  retry after the pause, longer pause on repeats, refusals not hidden, nothing-else message, switching
  off, choosing again clears a pause, labels, spine integration, diagnostics never switch, routes,
  saved choice used by turns, notice carried by turns, 2i config, Ollama address, adapters keep 429).
- tests/test_default_model.py: 10 pass.
- tests/test_ai_choice_ui_node.js: real Chrome, 6 checks pass (notice, OK applies and names the pick,
  report closes, switch message shown, notice once per page, saved choice applied, menu saves once).
- Every test file that imports a changed module (52 files): 683 passed, 0 failed, 42 skipped.
  tests/test_pubpartner_connections.py could not be collected because this sandbox lacks the jwt
  package; it was not run. The 17 Foresight file-workspace browser tests needed the sandbox's Playwright
  pointed at the installed Chrome; after that they passed.
- End to end on the real standalone host (pubpartner_app.py, fresh scratch data folder, sign-in
  enforced, real Chrome): sign-in, then the notice appeared; OK reported "No AI is available right
  now..." (nothing was set up in the sandbox); picking OpenAI in Friend Setup saved it; sending
  "hello" showed "Turn failed: OpenAI (gpt-4o-mini) needs its key or sign-in fixed, and no other AI
  could answer."; after a reload the menus showed OpenAI again and no notice. No page errors.

## Not verified

- No real hosted AI was called: no keys, no linked ChatGPT account and no local model exist in the
  sandbox. A real switch from one working AI to another has only been tested with a stand-in
  dispatcher, not with real providers. The first real proof is on the owner's own setup.
- Real usage-limit error texts from each provider were not observed; classification is by the HTTP
  code and common words (429, quota, rate limit, resource exhausted).
- 2i's own page does not show the notice dialog yet. Its config now carries ai_choice.needs_choice and
  the notice, and it uses the same choice; the 2i page itself was not changed.
- Gemma 4 E2B itself was not run here (no model file in the sandbox).

## Open decisions for the owner (not decided by Claude)

- Privacy: Gemini's free tier is listed by Google as used to improve their products. The switch can
  send Alex's private conversation to any AI the person has set up. Nothing restricts that today; if
  she wants "private chats only to marked AIs", that is a small addition.
- Order after ChatGPT and Gemini (OpenAI key, then Claude, then the rest) is Claude's proposal; she
  named "GPT, Gemini, or Claude" without an order beyond ChatGPT then Gemini.
- Pause lengths (10 minutes doubling to 6 hours for limits) are Claude's numbers.
- background_math still uses its own profile (Gemma 4 compute Q5); Alex and Jeremy use the one shared
  AI. Whether background work should also use the chosen AI is hers to say.
- Copilot: not added. Microsoft's Copilot Chat API needs a Microsoft 365 Copilot business licence.

## Next steps

1. Owner runs it on her laptop with one real key or her ChatGPT link, and the local Gemma, and tries
   OK; then forces a limit (or removes a key) to see the switch message.
2. Add the same notice dialog to the 2i page (static/ai_choice_ui.js is ready to load there).
3. Her calls on the open decisions above.
