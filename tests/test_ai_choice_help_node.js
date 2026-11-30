// AI choice help (static/ai_choice_help.js): every choice in the three programs' AI menus has a
// plain-language description, and every description says what it means for the person.
const { test } = require("node:test");
const a = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const ROOT = path.join(__dirname, "..");
const help = require(path.join(ROOT, "static/ai_choice_help.js"));

// The AI menus in each program, by page and <select> id.
const MENUS = [
  ["2i/writers-room-v22.html", "llmProvider"],
  ["2i/writers-room-v22.html", "reachProvider"],
  ["static/pubpartner.html", "connectProvider"],
  ["static/pubpartner.html", "provider"],
  ["static/byok.html", "reg-provider"],
];

function optionValues(file, id) {
  const html = fs.readFileSync(path.join(ROOT, file), "utf8");
  const start = html.indexOf(`<select id="${id}"`);
  a.ok(start >= 0, `${file} has no <select id="${id}">`);
  const end = html.indexOf("</select>", start);
  return [...html.slice(start, end).matchAll(/<option value="([^"]*)"/g)].map((m) => m[1]);
}

test("every choice in every AI menu has a description", () => {
  for (const [file, id] of MENUS) {
    const values = optionValues(file, id);
    a.ok(values.length > 1, `${file} #${id} lists its choices`);
    for (const value of values) a.ok(help.lookup(value), `${file} #${id}: no description for "${value}"`);
  }
});

test("every description says what it is, what it does and what it means", () => {
  for (const [key, info] of Object.entries(help.CHOICES)) {
    for (const field of ["name", "what", "does"]) a.ok(info[field] && info[field].trim(), `${key}.${field}`);
    a.ok(Array.isArray(info.means) && info.means.length, `${key}.means`);
    a.ok(help.BILLING_LABEL[info.billing], `${key}.billing "${info.billing}" has a label`);
    a.ok([true, false, null].includes(info.offline), `${key}.offline`);
    a.ok(Array.isArray(info.steps) && Array.isArray(info.links), `${key} steps and links are lists`);
    for (const [url, label] of info.links) {
      a.match(url, /^https:\/\//, `${key} link is https`);
      a.ok(label.trim(), `${key} link has a label`);
    }
  }
});

test("anything that needs an account or a key comes with step-by-step setup", () => {
  for (const [key, info] of Object.entries(help.CHOICES)) {
    if (info.billing === "api" || info.billing === "subscription") a.ok(info.steps.length >= 2, `${key} has setup steps`);
  }
});

test("pay-per-use and plan choices say who gets your words and that they need the internet", () => {
  for (const [key, info] of Object.entries(help.CHOICES)) {
    if (info.billing !== "api" && info.billing !== "subscription") continue;
    const text = info.means.join(" ");
    a.match(text, /internet/i, `${key} says it needs the internet`);
    a.equal(info.offline, false, `${key} is not offline`);
  }
});

test("aliases point at real descriptions", () => {
  for (const [alias, target] of Object.entries(help.ALIASES)) a.ok(help.CHOICES[target], `${alias} -> ${target}`);
});

test("the 2i offline launcher serves the help script", () => {
  const launcher = fs.readFileSync(path.join(ROOT, "2i/open_2i.py"), "utf8");
  a.match(launcher, /"ai_choice_help\.js"/);
});
