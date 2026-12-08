/* AI choice help: a small (i) button beside every AI menu, shared by PubPartner, 2i and PubCast.
 *
 * Each choice says, in plain words, what it is, what it does here, what it means for you
 * (cost, privacy, offline) and, where setup is involved, how to set it up step by step.
 *
 * Use: AIChoiceHelp.attach(selectElement, { program: "2i" | "pubpartner" | "pubcast" }).
 * The (i) beside the menu explains the current choice; "Compare all choices" lists every
 * choice in that menu, each with its own (i).
 *
 * The text is static and ships with the program: it works offline and sends nothing anywhere.
 */
(function (root) {
  "use strict";

  var PLAN_VS_API =
    "Two different things, two different bills. A subscription (ChatGPT Plus, Claude Pro) is a monthly fee " +
    "for that company's own app. Pay-per-use (an API key) is a separate account that programs like this one " +
    "use, billed by how much you use it. One does not pay for the other, except where a company offers a " +
    "sign-in that lets you use your plan in other apps (ChatGPT does; Claude subscriptions do not).";

  var KEY_SAFETY =
    "Treat a key like a password: don't share it or post it. You can delete it on the company's site at any " +
    "time, and a deleted key stops working everywhere.";

  var CHOICES = {
    chatgpt_plan: {
      name: "ChatGPT account (your ChatGPT plan)",
      what: "Sign in with the ChatGPT account you already have. No key to copy.",
      does: "Replies come from ChatGPT models, and the usage counts against your ChatGPT plan.",
      means: [
        "Cost: included in a ChatGPT Go, Plus or Pro plan. A free ChatGPT account can sign in but cannot use its plan here.",
        "Your messages go to OpenAI to be answered.",
        "Needs the internet.",
        "You can cap how much of your plan this program may use: in ChatGPT, Settings > Usage."
      ],
      billing: "subscription",
      offline: false,
      steps: [
        "Choose ChatGPT account, then press Continue with ChatGPT.",
        "A ChatGPT sign-in page opens. Sign in to the account you want to use.",
        "When asked, allow this program to use your ChatGPT plan. If you skip that, you are signed in but replies will not run on your plan.",
        "You come back here automatically. Pick a model from the list and save.",
        "If there is no Continue with ChatGPT button, this copy of the program is not registered with OpenAI yet, so this choice cannot work here."
      ],
      links: [["https://help.openai.com/en/articles/20001542", "OpenAI: using your ChatGPT plan in other apps"]]
    },
    openai: {
      name: "OpenAI API (pay per use)",
      what: "OpenAI's developer service, reached with an API key.",
      does: "Replies come from the OpenAI model you name, billed to your OpenAI developer account.",
      means: [
        "Cost: pay per use, on a separate account from ChatGPT. A ChatGPT Plus plan does not cover it.",
        "Your messages go to OpenAI to be answered.",
        "Needs the internet."
      ],
      billing: "api",
      offline: false,
      steps: [
        "Go to platform.openai.com and sign in (or create an account; it can use the same email as ChatGPT).",
        "Add a payment method under Billing. Setting a monthly limit there is a good idea.",
        "Open API keys, press Create new secret key, and copy it. It is shown only once.",
        "Paste it into the key box here and save."
      ],
      links: [["https://platform.openai.com/api-keys", "OpenAI API keys"]]
    },
    anthropic: {
      name: "Claude API (pay per use)",
      what: "Anthropic's developer service for Claude, reached with an API key.",
      does: "Replies come from the Claude model you name, billed to your Claude Console account.",
      means: [
        "Cost: pay per use. A Claude Pro or Max subscription does not cover it.",
        "Your messages go to Anthropic to be answered.",
        "Needs the internet."
      ],
      billing: "api",
      offline: false,
      steps: [
        "Go to console.anthropic.com and sign in (or create an account).",
        "Add credit or a payment method under Billing, and set a spend limit if you want one.",
        "Open API keys, press Create Key, and copy it. It is shown only once.",
        "Paste it into the key box here and save."
      ],
      links: [["https://console.anthropic.com/settings/keys", "Claude Console API keys"]]
    },
    claude_web: {
      name: "Claude on phone or web (no API key)",
      what: "Use the Claude app you already have, with your own Claude plan.",
      does: "This program prepares your companion's cartridge as text. You paste it into Claude and talk there. Replies stay in Claude; they do not come back here on their own.",
      means: [
        "Cost: whatever your Claude plan already costs. No key, no extra bill.",
        "Only what you paste goes to Anthropic.",
        "Needs the internet."
      ],
      billing: "subscription",
      offline: false,
      steps: [
        "Press Prepare cartridge for Claude.",
        "Read the text it shows, then press Copy cartridge text.",
        "Press Open Claude and paste, and paste it as your first message.",
        "Keep talking in Claude."
      ],
      links: []
    },
    claude_desktop: {
      name: "Claude Desktop (no API key)",
      what: "Connect the Claude Desktop app on this computer to your companion.",
      does: "Claude Desktop can read your companion's cartridge through a local connection. You chat in Claude Desktop, on your own Claude plan.",
      means: [
        "Cost: whatever your Claude plan already costs. No key.",
        "What Claude reads from the cartridge goes to Anthropic.",
        "Needs the internet, and Claude Desktop installed on this computer."
      ],
      billing: "subscription",
      offline: false,
      steps: [
        "Install Claude Desktop from claude.ai/download if you don't have it.",
        "Press Set up Claude Desktop here.",
        "Restart Claude Desktop so it picks up the connection.",
        "Start a chat in Claude Desktop."
      ],
      links: [["https://claude.ai/download", "Get Claude Desktop"]]
    },
    local: {
      name: "Local AI on this device",
      what: "A model that runs on your own device: the built-in on-device model (Gemma 4 E2B by default), or one served by Ollama or LM Studio.",
      does: "Replies are made on this device. Nothing leaves it.",
      means: [
        "Cost: free.",
        "Private: your words stay on this device.",
        "Works offline once the model file is on the device.",
        "Slower and less capable than the big online models. The default needs about 3 GB of free memory (RAM) and 3 GB of storage."
      ],
      billing: "free",
      offline: true,
      steps: [
        "Built-in model, on a Windows or Linux computer: run tools\\install_local_model.ps1 once (about 2.8 GB; it resumes if the connection drops and checks the file), then start PubCast with START_GEMMA_WINDOWS.bat (start_gemma.sh on Linux). It is never downloaded without you asking.",
        "To swap models later, start run_smollm.py with a different name from the model list, for example --model llama3.2-3b. The menu picks up whichever one is running.",
        "Or, with Ollama or LM Studio: install it, download a model there, and pick that model here.",
        "Press Check again if the menu does not see it yet."
      ],
      links: [["https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF", "Gemma 4 E2B model files"], ["https://ollama.com/download", "Get Ollama"]]
    },
    ollama: {
      name: "Local AI on this computer (Ollama)",
      what: "A model that runs on your own computer through the free Ollama app.",
      does: "Replies are made on this computer. Nothing leaves it.",
      means: [
        "Cost: free.",
        "Private: your words stay on this computer.",
        "Works offline once the model is downloaded.",
        "Slower and less capable than the big online models; how good it is depends on the model and the computer."
      ],
      billing: "free",
      offline: true,
      steps: [
        "Install Ollama from ollama.com/download and start it.",
        "Download a model (the program can fetch a small starter model for you, or use one you already have).",
        "Pick the model in the menu here and save."
      ],
      links: [["https://ollama.com/download", "Get Ollama"]]
    },
    openai_compatible: {
      name: "Other compatible server (advanced)",
      what: "Any AI server that speaks the same language as OpenAI's: LM Studio, llama.cpp, a gateway or a hosted service.",
      does: "Replies come from whatever that server runs.",
      means: [
        "Cost and privacy depend on the server. On your own computer it is free and private; a hosted service has its own bill and terms.",
        "Offline only if the server is on your own computer."
      ],
      billing: "depends",
      offline: null,
      steps: [
        "Start the server and note its address, usually ending in /v1 (for LM Studio, http://localhost:1234/v1).",
        "Paste the address into the base URL box.",
        "Type the model name the server uses.",
        "Add a key only if the server asks for one."
      ],
      links: []
    },
    gemini: {
      name: "Google Gemini (pay per use)",
      what: "Google's developer service for Gemini, reached with an API key.",
      does: "Replies come from the Gemini model you name, billed to your Google account.",
      means: [
        "Cost: Google's pay-per-use pricing; some models have had a free allowance. A Gemini app subscription is a different thing.",
        "Your messages go to Google to be answered. Check Google's terms for how free-tier data is used.",
        "Needs the internet."
      ],
      billing: "api",
      offline: false,
      steps: [
        "Go to aistudio.google.com and sign in with a Google account.",
        "Press Get API key, then Create API key, and copy it.",
        "Paste it into the key box here and save."
      ],
      links: [["https://aistudio.google.com/apikey", "Google AI Studio API keys"]]
    },
    groq: {
      name: "Groq (pay per use)",
      what: "Groq's service, which runs open models very fast.",
      does: "Replies come from the model you pick, on Groq's servers.",
      means: [
        "Cost: Groq's pricing, which has had a free allowance. Check their site.",
        "Your messages go to Groq to be answered.",
        "Needs the internet."
      ],
      billing: "api",
      offline: false,
      steps: [
        "Go to console.groq.com and sign in.",
        "Open API Keys, create a key and copy it.",
        "Paste it into the key box here and save."
      ],
      links: [["https://console.groq.com/keys", "Groq API keys"]]
    },
    mistral: {
      name: "Mistral (pay per use)",
      what: "Mistral's developer service.",
      does: "Replies come from the Mistral model you pick.",
      means: [
        "Cost: Mistral's pay-per-use pricing.",
        "Your messages go to Mistral to be answered.",
        "Needs the internet."
      ],
      billing: "api",
      offline: false,
      steps: [
        "Go to console.mistral.ai and sign in.",
        "Set up billing, open API Keys, create a key and copy it.",
        "Paste it into the key box here and save."
      ],
      links: [["https://console.mistral.ai/api-keys", "Mistral API keys"]]
    },
    xai: {
      name: "Grok (xAI, pay per use)",
      what: "xAI's developer service for Grok.",
      does: "Replies come from the Grok model you pick.",
      means: [
        "Cost: xAI's pay-per-use pricing. An X Premium subscription is a different thing.",
        "Your messages go to xAI to be answered.",
        "Needs the internet."
      ],
      billing: "api",
      offline: false,
      steps: [
        "Go to console.x.ai and sign in.",
        "Add credit, open API Keys, create a key and copy it.",
        "Paste it into the key box here and save."
      ],
      links: [["https://console.x.ai", "xAI console"]]
    },
    opencode_zen: {
      name: "OpenCode Zen (pay per use)",
      what: "A hosted gateway that offers several models behind one key.",
      does: "Replies come from the model you pick, through that gateway.",
      means: [
        "Cost: the gateway's own pricing.",
        "Your messages go to the gateway and the model company behind it.",
        "Needs the internet."
      ],
      billing: "api",
      offline: false,
      steps: [
        "Sign in to OpenCode Zen and create an API key.",
        "Paste it into the key box here, type the model name, and save."
      ],
      links: []
    },
    pubpartner: {
      name: "PubPartner (your companion's host)",
      what: "Send writing requests through PubPartner on this computer.",
      does: "PubPartner answers with whatever AI it is set to use, and your companion's cartridge and memory come along.",
      means: [
        "Cost, privacy and offline depend on the AI chosen in PubPartner's own AI menu.",
        "PubPartner has to be running."
      ],
      billing: "depends",
      offline: null,
      steps: [
        "Start PubPartner (or the full PubCast program).",
        "Leave the address empty to use the program you are in, or paste PubPartner's address.",
        "Add the access token only if your PubPartner asks for one."
      ],
      links: []
    },
    mock: {
      name: "Mock test (diagnostics only)",
      what: "A stand-in for testing the program.",
      does: "Returns a fixed test reply. It is not an AI.",
      means: ["Free and offline, but there is no real conversation. Use it only to check the program works."],
      billing: "free",
      offline: true,
      steps: [],
      links: []
    },
    offline: {
      name: "Offline rules (diagnostics only)",
      what: "Built-in rules that run without any AI.",
      does: "Gives simple rule-based replies so the program keeps working. It is not an AI.",
      means: ["Free and offline, but the replies are basic. Use it to check the program, not to talk."],
      billing: "free",
      offline: true,
      steps: [],
      links: []
    },
    echo: {
      name: "Echo test (diagnostics only)",
      what: "Repeats back what you send.",
      does: "Checks that messages travel through the program. It is not an AI.",
      means: ["Free and offline. For testing only."],
      billing: "free",
      offline: true,
      steps: [],
      links: []
    }
  };

  // Menus in the three programs use a few different names for the same choice.
  var ALIASES = { claude: "anthropic" };

  var BILLING_LABEL = {
    subscription: "Uses a plan you already pay for",
    api: "Pay per use (separate bill)",
    free: "Free",
    depends: "Depends on what it connects to"
  };

  function lookup(value) {
    var key = String(value || "");
    key = Object.prototype.hasOwnProperty.call(ALIASES, key) ? ALIASES[key] : key;
    return Object.prototype.hasOwnProperty.call(CHOICES, key) ? CHOICES[key] : null;
  }

  var api = { CHOICES: CHOICES, ALIASES: ALIASES, PLAN_VS_API: PLAN_VS_API, KEY_SAFETY: KEY_SAFETY,
              BILLING_LABEL: BILLING_LABEL, lookup: lookup };

  if (typeof module === "object" && module.exports) { module.exports = api; }
  if (typeof document === "undefined") { return; }

  // ── browser part ────────────────────────────────────────────────────────────────────────
  var STYLE_ID = "ai-choice-help-style";
  var CSS =
    ".aich-btn{display:inline-flex;align-items:center;justify-content:center;width:1.6em;height:1.6em;margin-left:.35em;" +
    "padding:0;border-radius:50%;border:1px solid currentColor;background:transparent;color:inherit;font:600 .85em/1 Georgia,serif;" +
    "cursor:pointer;vertical-align:middle;opacity:.85}" +
    ".aich-btn:hover,.aich-btn:focus-visible{opacity:1;outline:2px solid currentColor;outline-offset:1px}" +
    ".aich-card{margin:.5em 0;padding:.75em .9em;border:1px solid rgba(200,170,110,.55);border-radius:8px;" +
    "background:rgba(20,16,10,.92);color:#efe6d2;font:14px/1.45 system-ui,sans-serif;max-width:34em;text-align:left}" +
    ".aich-card h4{margin:0 0 .35em;font-size:1em;color:#e8c77c}" +
    ".aich-card p{margin:.3em 0}.aich-card ul,.aich-card ol{margin:.3em 0 .3em 1.2em;padding:0}" +
    ".aich-card li{margin:.15em 0}.aich-card a{color:#f0d48a}" +
    ".aich-tags{display:flex;flex-wrap:wrap;gap:.35em;margin:.35em 0}" +
    ".aich-tag{padding:.1em .5em;border-radius:999px;border:1px solid rgba(232,199,124,.5);font-size:.85em}" +
    ".aich-note{font-size:.9em;opacity:.85}" +
    ".aich-row{display:flex;align-items:center;justify-content:space-between;gap:.5em;padding:.2em 0;" +
    "border-top:1px solid rgba(232,199,124,.18)}" +
    ".aich-close{float:right;background:none;border:0;color:inherit;font-size:1.1em;cursor:pointer}";

  function ensureStyle(doc) {
    if (doc.getElementById(STYLE_ID)) { return; }
    var style = doc.createElement("style");
    style.id = STYLE_ID;
    style.textContent = CSS;
    (doc.head || doc.documentElement).appendChild(style);
  }

  function el(doc, tag, cls, text) {
    var node = doc.createElement(tag);
    if (cls) { node.className = cls; }
    if (text != null) { node.textContent = text; }
    return node;
  }

  function list(doc, tag, items) {
    var node = el(doc, tag);
    items.forEach(function (item) { node.appendChild(el(doc, "li", "", item)); });
    return node;
  }

  function choiceBody(doc, info, label) {
    var body = el(doc, "div", "aich-body");
    body.appendChild(el(doc, "h4", "", info ? info.name : label));
    if (!info) {
      body.appendChild(el(doc, "p", "", "No description has been written for this choice yet."));
      return body;
    }
    var tags = el(doc, "div", "aich-tags");
    tags.appendChild(el(doc, "span", "aich-tag", BILLING_LABEL[info.billing] || info.billing));
    tags.appendChild(el(doc, "span", "aich-tag",
      info.offline === true ? "Works offline" : info.offline === false ? "Needs the internet" : "Offline depends on setup"));
    body.appendChild(tags);
    body.appendChild(el(doc, "p", "", "What it is: " + info.what));
    body.appendChild(el(doc, "p", "", "What it does here: " + info.does));
    body.appendChild(el(doc, "p", "", "What it means for you:"));
    body.appendChild(list(doc, "ul", info.means));
    if (info.steps.length) {
      var steps = el(doc, "details");
      steps.appendChild(el(doc, "summary", "", "How to set it up, step by step"));
      steps.appendChild(list(doc, "ol", info.steps));
      body.appendChild(steps);
    }
    if (info.billing === "api" || info.billing === "subscription") {
      var why = el(doc, "details");
      why.appendChild(el(doc, "summary", "", "Subscription or pay-per-use? What's the difference?"));
      why.appendChild(el(doc, "p", "aich-note", PLAN_VS_API));
      if (info.billing === "api") { why.appendChild(el(doc, "p", "aich-note", KEY_SAFETY)); }
      body.appendChild(why);
    }
    info.links.forEach(function (pair) {
      var p = el(doc, "p");
      var a = el(doc, "a", "", pair[1]);
      a.href = pair[0];
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      p.appendChild(a);
      body.appendChild(p);
    });
    return body;
  }

  function infoButton(doc, labelText) {
    var btn = el(doc, "button", "aich-btn", "i");
    btn.type = "button";
    btn.setAttribute("aria-label", "About " + labelText);
    btn.setAttribute("aria-expanded", "false");
    btn.title = "What is this?";
    return btn;
  }

  function attach(select, options) {
    if (!select || select.dataset.aiChoiceHelp === "on") { return null; }
    var doc = select.ownerDocument;
    ensureStyle(doc);
    select.dataset.aiChoiceHelp = "on";
    var program = (options && options.program) || "";

    var btn = infoButton(doc, "the selected AI choice");
    btn.dataset.aiChoiceFor = select.id || "";
    var card = el(doc, "div", "aich-card");
    card.hidden = true;
    card.setAttribute("role", "region");
    card.setAttribute("aria-label", "About this AI choice");
    if (program) { card.dataset.program = program; }
    if (select.id) { card.id = select.id + "-help"; btn.setAttribute("aria-controls", card.id); }

    function selectedOption() { return select.options[select.selectedIndex] || null; }

    function render() {
      card.textContent = "";
      var close = el(doc, "button", "aich-close", "×");
      close.type = "button";
      close.setAttribute("aria-label", "Close");
      close.addEventListener("click", function () { hide(true); });
      card.appendChild(close);
      var opt = selectedOption();
      card.appendChild(choiceBody(doc, opt ? lookup(opt.value) : null, opt ? opt.textContent : "This choice"));

      var all = el(doc, "details", "aich-all");
      all.appendChild(el(doc, "summary", "", "Compare all choices in this menu"));
      Array.prototype.forEach.call(select.options, function (o) {
        var row = el(doc, "div", "aich-row");
        row.appendChild(el(doc, "span", "", o.textContent));
        var rowBtn = infoButton(doc, o.textContent);
        var rowCard = el(doc, "div", "aich-card");
        rowCard.hidden = true;
        rowBtn.addEventListener("click", function () {
          rowCard.hidden = !rowCard.hidden;
          rowBtn.setAttribute("aria-expanded", String(!rowCard.hidden));
          if (!rowCard.hidden && !rowCard.firstChild) {
            rowCard.appendChild(choiceBody(doc, lookup(o.value), o.textContent));
          }
        });
        row.appendChild(rowBtn);
        all.appendChild(row);
        all.appendChild(rowCard);
      });
      card.appendChild(all);
    }

    function show() { render(); card.hidden = false; btn.setAttribute("aria-expanded", "true"); }
    function hide(returnFocus) {
      card.hidden = true;
      btn.setAttribute("aria-expanded", "false");
      if (returnFocus) { btn.focus(); }
    }

    btn.addEventListener("click", function () { if (card.hidden) { show(); } else { hide(false); } });
    card.addEventListener("keydown", function (event) {
      if (event.key === "Escape") { event.stopPropagation(); hide(true); }
    });
    select.addEventListener("change", function () { if (!card.hidden) { render(); } });

    // Beside the menu: after the <select>, or after its <label> when the select sits inside one,
    // so the label's text and the menu stay together.
    var anchor = select.parentElement && select.parentElement.tagName === "LABEL" ? select.parentElement : select;
    anchor.insertAdjacentElement("afterend", card);
    select.insertAdjacentElement("afterend", btn);
    return { button: btn, card: card, show: show, hide: hide };
  }

  function attachAll(ids, options, doc) {
    doc = doc || document;
    return ids.map(function (id) { return attach(doc.getElementById(id), options); }).filter(Boolean);
  }

  api.attach = attach;
  api.attachAll = attachAll;
  root.AIChoiceHelp = api;
})(typeof window !== "undefined" ? window : globalThis);
