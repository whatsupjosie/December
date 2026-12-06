/* The 2.5D renderer's renderScale: a bigger picture drawn with the same instructions, and the live studio unchanged.
 * Run: node --test tests/test_production25d_render_scale.cjs
 * Records every drawing call and setting on stand-in canvases. It checks instructions, not pixels: no browser here.
 */
"use strict";
const test = require("node:test"), assert = require("node:assert/strict");
const C = require("../static/production25d_core.js");
const R = require("../static/production25d_renderer.js");

function recorder(name, trace) {
  const ctx = new Proxy({}, {
    get(_t, key) {
      if (key === "createLinearGradient") return (...a) => { trace.push([name, "gradient", ...a]); return {label: "gradient", addColorStop: (...b) => trace.push([name, "stop", ...b])}; };
      if (key === "measureText") return s => ({width: String(s).length * 10});
      return (...args) => trace.push([name, String(key), ...args.map(v => v && v.label ? v.label : v)]);
    },
    set(_t, key, value) { trace.push([name, "set " + String(key), value && value.label ? value.label : value]); return true; },
  });
  return {label: name, width: 0, height: 0, getContext: () => ctx, ctx};
}
function fakeGLB(trace) {
  return {has: () => true, draw: (c, id, x, y, h, m) => trace.push(["actor", id, x, y, h, m.pxScale])};
}
function draw(pkg, shotId, extra, k = 1) {
  const trace = [], world = recorder("world", trace), out = recorder("out", trace);
  world.width = out.width = R.W * k; world.height = out.height = R.H * k;
  const state = {performers: pkg.performers.map(p => ({id: p.id, position: p.position})), lowerThird: true,
    lowerText: "SCALE CHECK", scores: [3, 4], assets: {}, avatarBridge: fakeGLB(trace), ...extra};
  R.renderCamera(out.ctx, pkg, C.shot(pkg, shotId), state, world, 1 / 30);
  return trace;
}
const cases = [];
for (const pkg of Object.values(C.PACKAGES)) for (const cam of pkg.cameras) cases.push([pkg, cam.id]);

test("left out or 1, the drawing calls are exactly the same", () => {
  for (const [pkg, shot] of cases) {
    assert.deepEqual(draw(pkg, shot, {renderScale: 1}), draw(pkg, shot, {}), pkg.id + " " + shot);
    assert.deepEqual(draw(pkg, shot, {renderScale: "not a number"}), draw(pkg, shot, {}), pkg.id + " " + shot);
  }
});

for (const k of [1.5, 2, 3]) {
  test(`at ${k}x each camera is drawn straight at its crop, landing where the live studio puts it`, () => {
    for (const [pkg, shot] of cases) {
      const base = draw(pkg, shot, {pixelScale: k}), big = draw(pkg, shot, {renderScale: k, pixelScale: k}, k);
      const v = R.viewport(C.shot(pkg, shot)), zoom = R.W / v.w, s = k * zoom;
      // The world canvas is first wiped whole, in its own pixels.
      assert.deepEqual(big.slice(0, 2), [["world", "setTransform", 1, 0, 0, 1, 0, 0], ["world", "clearRect", 0, 0, R.W * k, R.H * k]]);
      const rest = big.slice(2);
      assert.equal(rest.length, base.length, pkg.id + " " + shot);
      const changed = [];
      rest.forEach((call, i) => { if (JSON.stringify(call) !== JSON.stringify(base[i])) changed.push([base[i], call]); });
      // Only these differ: the world's transform, each actor's pixel scale, out's transform and out's copy of the world.
      // (a whole-picture camera already rendered its actors at the picture's scale, so theirs stay the same)
      const actors = Math.abs(zoom - 1) > 1e-12 ? base.filter(c => c[0] === "actor").length : 0;
      assert.equal(changed.length, 3 + actors, pkg.id + " " + shot + " " + JSON.stringify(changed));
      const worldT = changed.find(c => c[1][0] === "world" && c[1][1] === "setTransform")[1];
      assert.deepEqual(worldT, ["world", "setTransform", s, 0, 0, s, 0 - v.x * s, 0 - v.y * s]);
      for (const [was, now] of changed.filter(c => c[1][0] === "actor")) {
        assert.deepEqual(now.slice(0, 5), was.slice(0, 5));            // same actor, same place, same height
        assert.ok(Math.abs(now[5] - k * zoom) < 1e-9, "actor rendered at the pixels it covers: " + now[5]);
      }
      assert.deepEqual(changed.find(c => c[1][0] === "out" && c[1][1] === "setTransform")[1], ["out", "setTransform", k, 0, 0, k, 0, 0]);
      const copy = changed.find(c => c[1][0] === "out" && c[1][1] === "drawImage");
      assert.deepEqual(copy[1], ["out", "drawImage", "world", 0, 0, R.W * k, R.H * k, 0, 0, R.W, R.H]);
      assert.deepEqual(copy[0].slice(3), [v.x, v.y, v.w, v.h, 0, 0, R.W, R.H]);
      // Where a world point lands in the output's pixels: the live way (crop, then stretch) and this way agree.
      for (const [px, py] of [[v.x, v.y], [v.x + v.w, v.y + v.h], [v.x + v.w * 0.37, v.y + v.h * 0.81]]) {
        const live = [(px - v.x) * (R.W / v.w) * k, (py - v.y) * (R.H / v.h) * k];
        const here = [(px - v.x) * s, (py - v.y) * s];
        assert.ok(Math.abs(live[0] - here[0]) < 1e-6 && Math.abs(live[1] - here[1]) < 1e-6, JSON.stringify([live, here]));
      }
      // The crop fills the output exactly: no stretch, no gap.
      assert.ok(Math.abs(v.w * s - R.W * k) < 1e-6 && Math.abs(v.h * s - R.H * k) < 1e-6);
    }
  });
}

test("a close-up at 1080p is rendered with the detail of the 1080p picture, not enlarged from it", () => {
  const pkg = Object.values(C.PACKAGES).find(p => p.cameras.some(c => c.zoom > 1.5));
  const cam = pkg.cameras.reduce((a, b) => (b.zoom > a.zoom ? b : a));
  const trace = draw(pkg, cam.id, {renderScale: 1.5, pixelScale: 1.5}, 1.5);
  const zoom = R.W / R.viewport(C.shot(pkg, cam.id)).w;
  const actors = trace.filter(c => c[0] === "actor");
  assert.ok(actors.length >= 1);
  for (const a of actors) assert.ok(Math.abs(a[5] - 1.5 * zoom) < 1e-9 && a[5] > 1.5, String(a[5]));
});
