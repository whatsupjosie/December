/* Which AI answers: the on-screen part, shared by PubPartner, 2i and PubCast.
 *
 * Owner's design: you choose which AI to use. If none is chosen, the program says an AI is ideal or
 * required for certain processes; pressing OK picks the best available one and says which one it
 * picked. If the chosen AI hits a usage limit, another one answers and the program says so.
 * The server side is modules/ai_choice.py; this file only shows it.
 *
 * Use:
 *   const choice = AIChoiceUI.create({
 *     api: (url, options) => Promise<json>,   // the page's own authenticated fetch
 *     userId: () => "...",                     // the signed-in user
 *     apply: async (config) => {},             // put a chosen provider into the page's own menus
 *     say: (text) => {},                       // show a line in the conversation
 *     chooseYourself: () => {},                // open the page's own AI menu
 *   });
 *   await choice.check();                      // on start: shows the notice when nothing is chosen
 *   choice.saveUserChoice(config);             // when the person picks an AI in the page's menu
 *   choice.noteTurn(response);                 // after each turn: shows a switch message, if any
 */
(function (root) {
  "use strict";

  var BASE = "/api/pubpartner/ai-choice";

  function switchMessage(response) {
    var report = response && response.provider_switch;
    return report && typeof report.message === "string" && report.message ? report.message : "";
  }

  function pickMessage(report) {
    if (!report) { return ""; }
    if (typeof report.message === "string" && report.message) { return report.message; }
    return report.label ? "Picked " + report.label + "." : "No AI is available right now.";
  }

  var api = { switchMessage: switchMessage, pickMessage: pickMessage, BASE: BASE };
  if (typeof module === "object" && module.exports) { module.exports = api; }
  if (typeof document === "undefined") { return; }

  // ── browser part ──────────────────────────────────────────────────────────────────────────
  var STYLE_ID = "ai-choice-ui-style";
  var CSS =
    ".aicu-dialog{max-width:min(92vw,30em);padding:1em 1.1em;border:1px solid rgba(200,170,110,.6);border-radius:10px;" +
    "background:#17120b;color:#efe6d2;font:15px/1.5 system-ui,sans-serif}" +
    ".aicu-dialog::backdrop{background:rgba(0,0,0,.55)}" +
    ".aicu-dialog h3{margin:0 0 .4em;font-size:1.05em;color:#e8c77c}" +
    ".aicu-dialog p{margin:.4em 0}" +
    ".aicu-actions{display:flex;flex-wrap:wrap;gap:.5em;margin-top:.8em}" +
    ".aicu-actions button{padding:.45em .9em;border-radius:7px;border:1px solid rgba(232,199,124,.6);" +
    "background:transparent;color:inherit;font:inherit;cursor:pointer}" +
    ".aicu-actions button.aicu-primary{background:#e8c77c;color:#1b140a;border-color:#e8c77c;font-weight:600}" +
    ".aicu-actions button:focus-visible{outline:2px solid #f0d48a;outline-offset:2px}";

  function ensureStyle(doc) {
    if (doc.getElementById(STYLE_ID)) { return; }
    var style = doc.createElement("style");
    style.id = STYLE_ID;
    style.textContent = CSS;
    (doc.head || doc.documentElement).appendChild(style);
  }

  function dialog(doc, title, lines, buttons) {
    ensureStyle(doc);
    var box = doc.createElement("dialog");
    box.className = "aicu-dialog";
    box.setAttribute("aria-labelledby", "aicu-title");
    var heading = doc.createElement("h3");
    heading.id = "aicu-title";
    heading.textContent = title;
    box.appendChild(heading);
    lines.forEach(function (line) {
      if (!line) { return; }
      var p = doc.createElement("p");
      p.textContent = line;
      box.appendChild(p);
    });
    var row = doc.createElement("div");
    row.className = "aicu-actions";
    buttons.forEach(function (spec, index) {
      var button = doc.createElement("button");
      button.type = "button";
      button.textContent = spec.text;
      if (index === 0) { button.className = "aicu-primary"; }
      button.addEventListener("click", function () {
        box.close();
        box.remove();
        if (spec.run) { spec.run(); }
      });
      row.appendChild(button);
    });
    box.appendChild(row);
    box.addEventListener("cancel", function () { box.remove(); });
    doc.body.appendChild(box);
    if (typeof box.showModal === "function") { box.showModal(); } else { box.setAttribute("open", ""); }
    var first = box.querySelector("button");
    if (first) { first.focus(); }
    return box;
  }

  function create(options) {
    var doc = (options && options.document) || document;
    var call = options.api;
    var userId = options.userId || function () { return ""; };
    var apply = options.apply || function () {};
    var say = options.say || function () {};
    var chooseYourself = options.chooseYourself || function () {};
    var noticeShown = false;
    var saveTimer = null;

    function query() {
      var id = userId();
      return id ? "?user_id=" + encodeURIComponent(id) : "";
    }

    function showNotice(text) {
      if (noticeShown) { return; }
      noticeShown = true;
      dialog(doc, "Choose an AI", [text], [
        { text: "OK, pick the best available", run: pickBest },
        { text: "I'll choose myself", run: chooseYourself }
      ]);
    }

    async function pickBest() {
      var report;
      try {
        report = await call(BASE + "/best", { method: "POST", body: JSON.stringify({ user_id: userId() }) });
      } catch (error) {
        say("Couldn't pick an AI: " + (error && error.message ? error.message : error));
        return null;
      }
      if (report.picked) { await apply(report.picked); }
      var message = pickMessage(report);
      say(message);
      dialog(doc, report.picked ? "AI picked" : "No AI available", [message],
        report.picked ? [{ text: "OK" }, { text: "Choose a different one", run: chooseYourself }]
                      : [{ text: "Open AI settings", run: chooseYourself }, { text: "Close" }]);
      return report;
    }

    async function check() {
      var state;
      try { state = await call(BASE + query()); } catch (error) { return null; }
      if (state.needs_choice) { showNotice(state.notice); }
      else if (state.choice) { await apply(state.choice); }
      return state;
    }

    function saveUserChoice(config) {
      if (!config || !config.provider) { return; }
      clearTimeout(saveTimer);
      // A menu change fires several events (provider, then model, then key); save the settled result.
      saveTimer = setTimeout(function () {
        call(BASE, { method: "POST", body: JSON.stringify({ user_id: userId(), provider: config }) })
          .catch(function () {});
      }, 700);
    }

    function noteTurn(response) {
      var message = switchMessage(response);
      if (message) { say(message); }
      if (response && response.ai_choice && response.ai_choice.needs_choice) { showNotice(response.ai_choice.notice); }
      return message;
    }

    return { check: check, pickBest: pickBest, saveUserChoice: saveUserChoice, noteTurn: noteTurn,
             showNotice: showNotice };
  }

  api.create = create;
  root.AIChoiceUI = api;
})(typeof window !== "undefined" ? window : globalThis);
