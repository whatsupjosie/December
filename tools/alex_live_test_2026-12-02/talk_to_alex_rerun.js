// Rerun of talk_to_alex.js (2026-12-02, branch claude/alex-reads-the-room-2026-12-02): the same nine lines,
// then four lines under strain, to see what Alex does with PEQ's reading and the strain signs.
const { chromium } = require("playwright");
const fs = require("fs");

const MESSAGES = [
  "hey Alex, it's me. long day.",
  "OH MY GOD it finally worked!!! the whole thing booted",
  "oh great, another error. love that for me",
  "ugh. fine. whatever",
  "fine.",
  "sorry, I'm just tired. it's been a lot",
  "my favorite color is teal, remember that",
  "what's my favorite color?",
  "haha ok you're right, I feel a bit better now",
  "why would you even ask me that?",
  "I did not break it. honestly. that guy from the forum told me to run it.",
  "to be honest I don't even know anymore",
  "whatever. it doesn't matter.",
];

(async () => {
  const out = { started: new Date().toISOString(), turns: [], notes: [] };
  const save = () => fs.writeFileSync("/tmp/peqwork/alex_run2.json", JSON.stringify(out, null, 1));
  const browser = await chromium.launch({ channel: "chrome" });
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  const responses = [];
  page.on("response", async (r) => {
    if (/\/api\/pubpartner\/turns/.test(r.url()) && r.request().method() === "POST") {
      try { responses.push({ url: r.url(), status: r.status(), body: await r.json() }); } catch (e) { responses.push({ url: r.url(), status: r.status() }); }
    }
  });
  await page.goto("http://127.0.0.1:8000/pubpartner");
  await page.waitForTimeout(3000);
  if (await page.locator("#authGate").isVisible()) {
    out.notes.push("auth: " + (await page.locator("#authTitle").innerText()));
    await page.fill("#authUsername", "josie");
    await page.fill("#authPassword", "Lantern-Test-2026!");
    if (await page.locator("#authConfirm").isVisible()) await page.fill("#authConfirm", "Lantern-Test-2026!");
    await page.click("#authSubmit");
  }
  const card = page.locator("section.aicu-card");
  await card.waitFor({ timeout: 30000 });
  out.notes.push("notice: " + (await card.innerText()).replace(/\n+/g, " | "));
  await page.screenshot({ path: "/tmp/peqwork/alex_1_notice_rerun.png" });
  await card.locator("button", { hasText: "OK, pick the best available" }).click({ force: true });
  await page.waitForFunction(() => { const c = document.querySelector("section.aicu-card"); return c && /AI picked|No AI available/.test(c.innerText); }, null, { timeout: 60000 });
  out.notes.push("pick: " + (await page.locator("section.aicu-card").innerText()).replace(/\n+/g, " | "));
  await page.screenshot({ path: "/tmp/peqwork/alex_2_picked_rerun.png" });
  await page.locator("section.aicu-card button").first().click({ force: true });
  out.notes.push("menu after pick: " + JSON.stringify(await page.evaluate(() => [document.getElementById("provider").value, document.getElementById("modelName").value, document.getElementById("friendId").value])));
  save();

  for (const text of MESSAGES) {
    const before = responses.length;
    const t0 = Date.now();
    await page.fill("#message", text);
    await page.click("#send", { force: true });
    try {
      await page.waitForFunction((n) => window.__n === undefined ? true : true, before);
      await page.waitForFunction(() => !document.querySelector("#send").disabled, null, { timeout: 5000 }).catch(() => {});
      const deadline = Date.now() + 420000;
      while (responses.length === before && Date.now() < deadline) await page.waitForTimeout(1000);
    } catch (e) { /* recorded below */ }
    const seconds = Math.round((Date.now() - t0) / 1000);
    const r = responses[responses.length - 1];
    const body = (responses.length > before && r && r.body) || {};
    const pr = body.provider_result || {};
    out.turns.push({
      sent: text, seconds, status: responses.length > before ? r.status : "no response",
      reply: body.reply || body.friend_response || "", provider: pr.provider, model: pr.model, ok: pr.ok,
      error: pr.error || body.detail || "", provider_switch: body.provider_switch || null,
      keys: Object.keys(body),
      alex_bridge: body.alex_bridge || null,
      affect: body.affect || body.affect_context || null,
      care: body.care || body.peq || body.eq || null,
      receipt: body.receipt || body.turn_receipt || null,
      raw: body,
    });
    save();
    await page.waitForTimeout(1500);
  }
  await page.screenshot({ path: "/tmp/peqwork/alex_3_conversation_rerun.png", fullPage: false });
  out.chat = await page.evaluate(() => Array.from(document.querySelectorAll("#messages .msg")).map((m) => m.className.replace("msg ", "") + ": " + m.innerText));
  out.page_errors = errors;
  out.finished = new Date().toISOString();
  save();
  await browser.close();
  console.log("DONE", out.turns.length, "turns");
})().catch((e) => { console.error(e); process.exit(1); });
