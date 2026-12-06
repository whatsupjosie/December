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
function draw(pkg, shotId, extra) {
  const trace = [], world = recorder("world", trace), out = recorder("out", trace);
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
  test(`at ${k}x only the scale and the camera crop change`, () => {
    for (const [pkg, shot] of cases) {
      const base = draw(pkg, shot, {pixelScale: k}), big = draw(pkg, shot, {renderScale: k, pixelScale: k});
      assert.equal(big.length, base.length, pkg.id + " " + shot);
      const changed = [];
      big.forEach((call, i) => { if (JSON.stringify(call) !== JSON.stringify(base[i])) changed.push([base[i], call]); });
      // world and out each get one setTransform to the scale; out's drawImage takes its crop from the bigger world
      assert.equal(changed.length, 3, pkg.id + " " + shot + " " + JSON.stringify(changed));
      const [worldT, outT, crop] = changed;
      assert.deepEqual(worldT[1], ["world", "setTransform", k, 0, 0, k, 0, 0]);
      assert.deepEqual(outT[1], ["out", "setTransform", k, 0, 0, k, 0, 0]);
      const [, , img, sx, sy, sw, sh, dx, dy, dw, dh] = crop[1], was = crop[0];
      assert.equal(img, "world");
      assert.deepEqual([sx, sy, sw, sh], [was[3] * k, was[4] * k, was[5] * k, was[6] * k]);
      assert.deepEqual([dx, dy, dw, dh], [0, 0, R.W, R.H]);            // drawn over the whole picture, in its units
      const v = R.viewport(C.shot(pkg, shot));
      assert.ok(sx + sw <= R.W * k + 1e-9 && sy + sh <= R.H * k + 1e-9, "crop stays inside the bigger world");
      assert.deepEqual([was[3], was[4], was[5], was[6]], [v.x, v.y, v.w, v.h]);
    }
  });
}

test("actors are drawn at the picture's pixel scale", () => {
  const [pkg, shot] = cases[0];
  const actors = draw(pkg, shot, {renderScale: 2, pixelScale: 2}).filter(c => c[0] === "actor");
  assert.ok(actors.length >= 2);
  for (const a of actors) assert.equal(a[5], 2);
});
