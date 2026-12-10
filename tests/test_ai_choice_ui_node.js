// Real-browser check of the AI choice notice (static/ai_choice_ui.js): no AI chosen -> notice ->
// OK -> the server's pick is applied and named; a turn that switched AIs shows the switch message.
// Run: node tests/test_ai_choice_ui_node.js   (needs Playwright and a local Chrome or Chromium)
const assert = require("assert");
const path = require("path");
const { chromium } = require("playwright");

(async () => {
  let browser;
  try {
    browser = await chromium.launch({ channel: "chrome" });
  } catch (error) {
    browser = await chromium.launch();
  }
  const page = await browser.newPage();
  await page.setContent("<!doctype html><html><body><div id='log'></div></body></html>");
  await page.addScriptTag({ path: path.join(__dirname, "..", "static", "ai_choice_ui.js") });
  await page.evaluate(() => {
    window.calls = [];
    window.applied = [];
    window.lines = [];
    window.state = { needs_choice: true, notice: "No AI is selected. Press OK and the program will pick the best AI available right now and tell you which one it picked." };
    const fakeApi = async (url, options) => {
      window.calls.push([url, options && options.method || "GET", options && options.body || ""]);
      if (url.indexOf("/best") >= 0) {
        return { picked: { provider: "chatgpt_plan", model: "gpt-5" }, label: "ChatGPT account (gpt-5)",
                 message: "Picked ChatGPT account (gpt-5). There's internet and your ChatGPT plan is linked." };
      }
      if ((options && options.method) === "POST") { return { ok: true }; }
      return window.state;
    };
    window.choice = AIChoiceUI.create({
      api: fakeApi, userId: () => "owner1",
      apply: async (config) => { window.applied.push(config); },
      say: (text) => window.lines.push(text),
      chooseYourself: () => window.lines.push("[menu opened]"),
    });
  });

  // 1. Nothing chosen: the notice appears with OK first.
  await page.evaluate(() => window.choice.check());
  const notice = page.locator("section.aicu-card");
  await notice.waitFor();
  assert.match(await notice.innerText(), /No AI is selected/);
  const buttons = await notice.locator("button").allInnerTexts();
  assert.deepStrictEqual(buttons, ["OK, pick the best available", "I'll choose myself"]);
  // It is a card in the page, not a pop-up: the rest of the page stays clickable.
  assert.strictEqual(await page.locator("dialog").count(), 0);
  await page.evaluate(() => { const b = document.createElement("button"); b.id = "behind"; b.textContent = "behind";
    b.onclick = () => { window.behindClicked = true; }; document.body.prepend(b); });
  await page.click("#behind", { timeout: 3000 });
  assert.strictEqual(await page.evaluate(() => window.behindClicked), true);

  // 2. OK: the server's pick is applied to the page and named, in the dialog and the conversation.
  await notice.locator("button", { hasText: "OK, pick the best available" }).click();
  const report = page.locator("section.aicu-card");
  await page.waitForFunction(() => window.applied.length === 1);
  await report.waitFor();
  assert.match(await report.innerText(), /Picked ChatGPT account \(gpt-5\)/);
  assert.deepStrictEqual(await page.evaluate(() => window.applied[0]), { provider: "chatgpt_plan", model: "gpt-5" });
  assert.ok((await page.evaluate(() => window.lines)).some((line) => line.startsWith("Picked ChatGPT account")));
  const best = await page.evaluate(() => window.calls.find((c) => c[0].indexOf("/best") >= 0));
  assert.strictEqual(best[1], "POST");
  await report.locator("button", { hasText: "OK" }).first().click();
  assert.strictEqual(await page.locator("section.aicu-card").count(), 0, "the report card closes");

  // 3. A turn that switched AIs: its message appears in the conversation.
  const shown = await page.evaluate(() => window.choice.noteTurn({ provider_switch: {
    message: "ChatGPT account (gpt-5) hit its usage limit, so Google Gemini (gemini-flash) answered instead." } }));
  assert.match(shown, /hit its usage limit, so Google Gemini/);
  assert.ok((await page.evaluate(() => window.lines)).includes(shown));

  // 4. The notice shows once per page, not on every turn.
  await page.evaluate(() => window.choice.noteTurn({ ai_choice: { needs_choice: true, notice: "again" } }));
  assert.strictEqual(await page.locator("section.aicu-card").count(), 0);

  // 5. A saved choice is put into the page's menus on start, with no notice.
  await page.evaluate(() => {
    window.state = { needs_choice: false, choice: { provider: "gemini", model: "gemini-flash", credential_model_id: "g1" } };
    window.applied = [];
    window.choice2 = AIChoiceUI.create({ api: async () => window.state, userId: () => "owner1",
      apply: async (config) => window.applied.push(config), say: () => {} });
  });
  await page.evaluate(() => window.choice2.check());
  assert.deepStrictEqual(await page.evaluate(() => window.applied), [{ provider: "gemini", model: "gemini-flash", credential_model_id: "g1" }]);
  assert.strictEqual(await page.locator("section.aicu-card").count(), 0);

  // 6. A pick in the page's own menu is saved once, after the menu settles.
  await page.evaluate(() => {
    window.calls = [];
    window.choice.saveUserChoice({ provider: "gemini" });
    window.choice.saveUserChoice({ provider: "gemini", model: "gemini-flash" });
  });
  await page.waitForTimeout(900);
  const saves = await page.evaluate(() => window.calls.filter((c) => c[1] === "POST"));
  assert.strictEqual(saves.length, 1);
  assert.deepStrictEqual(JSON.parse(saves[0][2]), { user_id: "owner1", provider: { provider: "gemini", model: "gemini-flash" } });

  await browser.close();
  console.log("AI choice UI browser test: 6 checks passed");
})().catch(async (error) => {
  console.error(error);
  process.exit(1);
});
