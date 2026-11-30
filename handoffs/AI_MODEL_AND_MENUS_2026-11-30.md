# AI model and AI menus: decisions, state and next steps (2026-11-30)

Written for whoever picks this up cold. "Verified" means run or read on 2026-11-30; "not verified" means it was not.

## Decisions the owner made (in her words where quoted)

1. **Local model: Gemma 4 E2B at Q4.** "Okay, E2B Q4 it is. Until we find something better." It is the on-device model for Alex's reader and for offline use. It must stay swappable: "make sure that we have the option to switch out the model when we want to, when we're ready, in all cases."
2. **One model on the phone serves both Alex and Jeremy.** Her phone has about 3 to 6 GB of RAM, which fits one 2.8 GB model, not two. Alex reads the intention behind the words and Jeremy handles logic and workflow, so they get different instructions over the same loaded model.
3. **An uncensored version is wanted if it holds up**, and ideally a model trained on conversation and empathy. "Conversation is what it needs to do. It needs to be smart, it needs to be a bit creative, and it needs to be able to talk to you. And of course, it needs to be able to read from the memories and apply them to the conversation. So it feels like your partner."
4. **King of the Mountain seating.** The AI seat is wired in and the models are plug and play: the best reachable model takes the seat. Online, the owner wants Claude, GPT and the like; offline ("on the train or whatever"), E2B "needs to just slide right in."
5. **Each program (2i, PubPartner, PubCast) has its own AI menu**, because each must work alone. There are three ways to run them:
   - **alone;**
   - **side by side:** separate data and AIs, but able to talk to each other;
   - **as one program:** AI settings and data synced.
6. **The company does not pay for or embed cloud AI.** "We just need to be able to welcome them into function here when somebody else brings their own subscription or key." Each AI menu offers:
   - the ChatGPT account sign-in (uses the person's own ChatGPT plan);
   - Claude, through the person's own Claude account;
   - pasting a key;
   - the free on-device model.
7. **Every choice in every AI menu has an (i) button** that explains what it is, what it does and what it means for you, with step-by-step setup. The difference between a subscription and pay-per-use has to be stated bluntly, because "that's confusing as fuck."
8. **Learning.** The owner wants the model to learn from her and her work: "we're its education, we just have to run it a lot." She plans to export her Claude and ChatGPT histories as training data. Her own messages are hers to use. Before the AI side of those chats is used, check each company's terms on using outputs to train other models. The training set and the add-on trained from it stay with her Alex only: never Alex Core, never a repo.

## Done and verified (branch `claude/lock-in-2026-11-30`, fast-forwarded into main-assembly)

### Gemma 4 in the model registry (`modules/model_registry.py`)

Each registered file's sha256 equals the value Hugging Face publishes.

| Alias | Build | Checked against the downloaded file |
|---|---|---|
| `gemma4-e2b` | Q4_0 | Yes |
| `gemma4-e2b-q6` | Q6_K | Yes |
| `gemma4-e4b` | Q4_0 | Yes |
| `gemma4-e4b-q2` | QAT UD-Q2_K_XL | Yes |
| `gemma4-e2b-uncensored` | huihui abliterated Q4_K | Yes |
| `gemma4-e4b-uncensored` | huihui abliterated Q4_K | **No.** Never downloaded. |

### Swapping models (verified by test)

- **Alex's reader** (affect v2, `modules/affect_form_filler.py`) now defaults to `gemma4-e2b`. To swap it, set `PUBCAST_AFFECT_MODEL` to any registered alias; `llama3.2-3b` is the previous reader.
- **Affect v2 itself** is still off unless `PUBCAST_AFFECT_V2=1` is set. Without it, Alex Core runs the shipped affect engine unchanged.
- **The local chat model** is meant to be whatever `run_smollm.py --model <alias>` starts. **Not verified.** `docs/handoff/HANDOFF_FORESIGHT_AND_PROGRAM_ASSEMBLY_2026-10-13.md` says the launcher was only ever tested with stand-in models and no real model was run through it. SmolLM2 itself failed as Alex's reader on Nov 29 (`tools/alex_eq_testkit/LOCAL_MODEL_RESULTS_2026-11-29.txt` on branch `claude/eq-small-model-test-2026-11-29`). Gemma was tested only through llama-cpp-python in the lab, not through the launcher. A real end-to-end chat through the launcher is still to do.

### AI menu help (`static/ai_choice_help.js`)

- **Where it is:** wired into 2i's AI menu, PubPartner's AI connections and Friend Setup, and PubCast's key page.
- **Every choice is covered:**
  - ChatGPT account;
  - OpenAI, Claude, Gemini, Groq, Mistral, Grok and OpenCode Zen APIs;
  - Claude on web;
  - Claude Desktop;
  - local on-device;
  - Ollama;
  - compatible servers;
  - PubPartner;
  - the diagnostic modes.
- **Each card shows:** cost and offline tags, step-by-step setup, the subscription-versus-pay-per-use explainer, and links to each company's own key and help pages.

### Tests

- `tests/test_ai_choice_help_node.js`
- `tests/test_ai_choice_help_browser.py` (the real 2i page in Chromium)
- `tests/test_affect_v2.py`, which adds a default-and-swap test
- Regression: 708 related tests pass. `tests/test_2i_polish_browser.py::test_the_spiral_is_redrawn_when_the_page_changes_size` is flaky with and without these changes.

### Lab results for the reader

Same 24 developer cases, same rules (S3 + grounding). Gemma's prompt was **not** tuned for it.

| Measure | Gemma E2B Q4 | Llama 3.2 3B (after three tuning rounds) |
|---|---|---|
| Reading right | 14/24 | 17/24 |
| Missed (of 15 loaded cases) | 10 | 2 |
| False alarms (of 9 unloaded cases) | 0 | 5 |
| Moves that fit | 20/24 | 16/24 |
| Clear misses | 1 | 2 |
| Seconds per message (2-core test machine) | about 5 | about 14 |

Gemma is calm and careful but under-reads people. The logs are in `tools/alex_eq_testkit/lab_logs_2026-11-30/g_gemma4-e2b_*.log`.

## Installing the model on a computer

`tools/install_local_model.ps1` (PowerShell 5.1 or 7) downloads a registered model into `models\`, resumes after a dropped connection, and only keeps the file if its SHA-256 matches the registry (`tests/test_install_local_model.py` ties the two together). Default `gemma4-e2b`; `-List` shows the others. Tested here in PowerShell 7 on Linux: list, unknown name, already-installed check, and a download cut off at 731 MB that resumed and verified. Not run in Windows PowerShell 5.1.

Where the model is kept: it downloads from its published Hugging Face page (`ggml-org/gemma-4-E2B-it-GGUF`), pinned by checksum. Creating a GitHub release is refused from this session and a 2.8 GB file is over GitHub's limits, so the owner's own copy needs a Hugging Face write token for her account (whatsupjosie).

**The phone.** `run_smollm.py` refuses anything but an x64 Windows or Linux computer ("Bundled runtimes require an x64 Windows/Linux computer, not Android or ARM"). Running the model on an Android phone needs a separate phone runtime; none exists in the repo yet.

## Not done (in the order agreed)

1. **One prompt-tuning round for Gemma**, aimed at the 10 missed loaded cases, then one held-out run.
2. **Test the uncensored E2B in the lab.** Two runs were interrupted; it has no results.
3. **Check that the owner's own llama-server runtime supports Gemma 4.** It loads in llama-cpp-python 0.3.38 here, but the runtime the launcher uses on her laptop was not tested.
4. **ChatGPT account sign-in in 2i and PubCast.**
   - Today it exists only in PubPartner (`modules/pubpartner_chatgpt_link.py`, routes in `modules/pubpartner_routes.py`). Its callback is fixed to `/pubpartner`.
   - Plan: move it into a shared AI-connections piece with one callback that returns to the program that started it.
   - Standalone 2i (`2i/open_2i.py`, port 28742) is a plain file server, so it needs a small callback handler.
   - None of this works until the program is registered with OpenAI as a participating app. Registration is not done; the env vars are `PUBPARTNER_OPENAI_CLIENT_ID` and `PUBPARTNER_OPENAI_CALLBACK`.
5. **The King of the Mountain ladder:** a ranked list of any length with a health check before each turn, retaking the seat on the next turn, and an indicator showing who has it. Today `modules/pubpartner_provider.py` has only a main profile plus one fallback.
6. **AI menu sync across the three run modes** (alone, side by side, as one).
7. **Memory-use test cases:** a remembered detail should change the reply.
8. **Training pipeline:** sort the exported chats into good reactions, corrections, brainstorms and breakdowns; the owner reviews the breakdowns; train a LoRA on a free GPU; test it against the previous version before swapping it in.

## Facts checked on 2026-11-30 (sources)

- **ChatGPT.** "Sign in with ChatGPT" lets Go, Plus and Pro subscribers use their plan in participating apps, with no API key. Usage limits per app are set in ChatGPT under Settings > Usage. Source: https://help.openai.com/en/articles/20001542
- **Claude subscriptions.** Pro, Max and other subscriptions cannot be linked to outside apps. There is a beta "link your Claude Console account" with per-use billing; the app never gets the key. Source: https://support.claude.com/en/articles/18467148-use-your-claude-platform-account-in-a-third-party-app
- **Anthropic policy.** It changed several times during 2026. Re-check before shipping.

## Main

The owner said to "strongly consider committing main assembly to main" once the AI is in place across the field. Items 3 to 5 above are what "in place across the field" still needs. Main changes only on the owner's explicit go.
