# Alex live test, 2026-12-02

Owner's request: "I want you to run some tests on Alex to make sure everything is working."

What was done: Alex was turned on in the real program with a real AI behind her (Gemma 4 E2B Q4_0, the
model chosen 2026-11-30) and talked to through the real PubPartner page in Chrome, then every part
underneath was checked. The existing Alex/EQ/cartridge/PubPartner test suites were also run.

Branches involved (nothing pushed to main or main-assembly; nothing deleted):
- claude/alex-live-test-2026-12-02 (this note, the test tools and the transcript; based on main-assembly 1f4bf47)
- claude/ai-choice-2026-12-02 (two fixes added today: 47977c3)
- claude/peq-pubpartner-page-2026-12-02 (new today: 820c817; based on claude/peq-symptoms-2026-12-01)
The live test ran on a local, unpushed merge of main-assembly 1f4bf47 + peq-symptoms + ai-choice + the PEQ fix.

## How it was run (sandbox, all verified)

- Model: gemma-4-E2B-it-Q4_0.gguf from ggml-org/gemma-4-E2B-it-GGUF. SHA-256 checked: matches
  modules/model_registry.py exactly (8e30dff3...6a52).
- Server: the sandbox was not allowed to build llama.cpp's llama-server from source, and GitHub release
  downloads are blocked, so the model ran under llama-cpp-python 0.3.38 (from PyPI). That server lacks
  llama-server's /apply-template and /tokenize, which PubCast's local provider uses to check each prompt
  against the model's exact template. tools/alex_live_test_2026-12-02/llama_server_endpoints_shim.py
  answers those two from the same .gguf's own template and tokenizer. TEST HARNESS ONLY. On the owner's
  laptop run_smollm.py uses the real llama-server and none of this applies.
- Host: run_reach.py (full PubCast host, main.py) with sign-in enforced, on a copy of the data folder.
- Conversation: tools/alex_live_test_2026-12-02/talk_to_alex.js drives the real page in Chrome:
  sign in, the "Choose an AI" card, OK, then nine lines. transcript.json has every line, every reply,
  timing, what System Alex read, and what PEQ noted.

## Results

Working:
- Alex answered all nine lines through the real page on real Gemma 4 E2B: 12-17 seconds per reply on
  2 CPU cores, about 1,600 prompt tokens of an 8,192 context. No page errors.
- She kept "teal" within the conversation ("Your favorite color is teal.").
- Cartridge/vessel: verified at startup, backed up, receipts written for every turn (9 verified).
- AI choice: with nothing chosen the card appears; OK picked "Local AI on this device (gemma4-e2b)" and
  said why (after today's fix, below).
- PEQ (after today's fix, below) read every line on the page: worn-out wording, high energy, good-news
  wording, the sarcasm ("good-sounding words used in a way that usually means the opposite"), the
  brush-offs, lines getting shorter, the laugh. It asked itself whether the sarcasm was meant straight and
  the next line answered it ("a later line kept the same edge"). Notes hold labels only, no chat text.
- Test suites (69 files, Alex/EQ/PEQ/cartridge/PubPartner/AI choice): 719 passed at first. 7 failed:
  5 were caused by the ai-choice branch (fixed, now pass); 2 also fail on plain main-assembly (below).

Problems found and FIXED today:
1. The "Choose an AI" notice was a pop-up that blocked every other click, including the menus used to
   choose an AI yourself. Now a card in the conversation panel. (ai-choice, c2ed995)
2. OK said "No AI is available right now" while the launcher's Gemma was running: it only looked for
   Ollama. It now checks the launcher's own model. (ai-choice, 47977c3)
3. PEQ never saw the PubPartner page. It watched the room logs and the Alex/Jeremy route; the page saves
   to pubpartner/sessions/<user>/<session>_turns.jsonl. Claude's 2026-12-01 report that PEQ observes the
   chat was true only for those two routes. Fixed: PEQ reads the page's turn log, takes the exact words from
   the verbatim vault only when their SHA-256 matches, and reads a line once when two routes save it.
   (peq-pubpartner-page, 820c817)

Problems found and NOT fixed (owner's decision needed):
A. PEQ's reading does not reach Alex. modules/pubpartner_core.py has no reference to PEQ. Alex's reply is
   steered only by System Alex (alex_bridge). Result in the test: to "oh great, another error. love that
   for me" Alex said "I'm glad you think so!" while PEQ had flagged sarcasm.
B. System Alex is nearly blind in a first conversation and then gets stuck. Its reader (Affect Context
   Engine) needs a baseline, so on a new person it reports zero confidence on most lines, including zero
   energy on "OH MY GOD it finally worked!!!". The only line it had any confidence in was
   "ugh. fine. whatever"; modules/emotional_orchestrator.py adjudicate() keeps the most credible reading
   for up to 180 seconds, so that one reading was reused (slowly fading, 0.12 to 0.08) for the next five
   lines, through "haha ok you're right, I feel a bit better now". On the sarcastic line Alex was told the
   person's battery was "charged" and to be "warm, friendly, casual". Valence was 0 on every line.
   Owner's note of 2026-11-10/30 says the crude keyword layer is for people Alex doesn't know yet; in
   System Alex nothing fills that gap today. PEQ's signs do read a first conversation.
C. Alex does not sound like Alex. The prompt carries her friend card (warm, direct, slightly cheeky) but
   the vessel has 0 claims and 0 events, and cartridge_context is "not_cartridge". The cartridge with her
   real voice and memories is not in this repo. Owner said 2026-12-01: "We haven't activated the
   cartridge yet." Expected, not a bug. Gemma 4 E2B's replies were short and generic.
D. The PubPartner core files ordinary lines as code or lyrics even when the page sends them as
   "message": "let me think about it", "from now on I quit", "class was rough today" -> code;
   "that chorus is stuck in my head" -> lyrics. (_detect_exact_kind in modules/pubpartner_core.py; "message"
   is not in _EXACT_TEXT_KINDS, so the guess overrides it.) Already on main-assembly. Not changed because the
   lyrics detection may exist to keep the owner's song lyrics exact; her call.
E. Two old tests fail on plain main-assembly: horizon_ref_pubpartner_repair4_continuity.py and
   horizon_ref_pubpartner_spine.py look for sessions/<user>_<session>_turns.jsonl; since 2026-11-30 the log
   is sessions/<user>/<session>_turns.jsonl. The tests are stale; the code is as designed.

## Not tested

- The owner's phone or laptop; the real llama-server; any hosted AI (no keys in the sandbox); a switch
  between two real AIs; voice, typing telemetry, face; Jeremy as a separate chat; 2i with an AI.
- tests/test_pubpartner_connections.py (sandbox lacks the jwt package; not installed).

## Suggested next steps (owner decides)

1. Decide how PEQ's reading reaches Alex (A), and what System Alex should use before it knows someone (B).
2. Decide whether ordinary messages should keep their "message" label (D).
3. Activate the real Alex cartridge (C) and repeat this test with it.
4. Re-run on the laptop: run_smollm.py, then tools/alex_live_test_2026-12-02/talk_to_alex.js against it.
