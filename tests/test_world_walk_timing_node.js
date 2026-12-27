// Exercise the actual page's geometry and movement code without a display clock.
// These are deterministic movement tests, not a browser/renderer acceptance test.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const page = fs.readFileSync(path.join(__dirname, '..', 'static', 'world_walk.html'), 'utf8');

function section(start, end) {
  const a = page.indexOf(start);
  const b = page.indexOf(end, a);
  assert.ok(a >= 0 && b > a, `page section exists: ${start}`);
  return page.slice(a, b);
}

const constants = ['WALK_IN_PER_S', 'ARRIVE_PX'].map(name => {
  const found = page.match(new RegExp(`^const ${name} = [^;]+;`, 'm'));
  assert.ok(found, `${name} is defined in the page`);
  return found[0];
}).join('\n');
const geometry = section('function pointOnSegment(', '/* ------------------------------ state');
const sizing = section('function sizingOf(', 'function heightIn(');
const movement = section('function walkSpeedPx(', 'function frame(');

function load(ppi = 0.1) {
  const S = {
    view: {
      zones: [{kind: 'floor', z_in: 0, points: [[0, 0], [2000, 0], [2000, 200], [0, 200]]}],
      occluders: [], blockers: [], camera: null, scale: [{y: 0, ppi}],
    },
    pos: [10, 100], target: [1000, 100], path: [], vel: [0, 1], moving: false,
    pendingDoor: null, stall: null, tune: {}, key: 'test/main',
  };
  const context = vm.createContext({S, window: {}});
  vm.runInContext(`${constants}\n${geometry}\n${sizing}\n${movement}\n`
    + 'globalThis.walk = {stepKeys, stepTowards, HELD, walkable, walkSpeedPx};', context);
  return {S, ...context.walk};
}

function near(actual, expected, message) {
  assert.ok(Math.abs(actual - expected) < 1e-8, `${message}: got ${actual}, expected ${expected}`);
}

for (const mode of ['stepKeys', 'stepTowards']) {
  test(`${mode}: elapsed time determines distance at 30/60/144/240 Hz`, () => {
    for (const ppi of [0.0037, 0.1, 1, 4]) {
      for (const hz of [30, 60, 144, 240]) {
        const w = load(ppi);
        w.HELD.add('ArrowRight');
        for (let frame = 0; frame < hz; frame++) w[mode](1 / hz);
        near(w.S.pos[0] - 10, 54 * ppi, `${mode}, ${ppi} px/in, ${hz} Hz`);
        near(w.S.pos[1], 100, 'sideways movement stays on its row');
      }
    }
  });

  test(`${mode}: zero or invalid time leaves movement state untouched`, () => {
    for (const dt of [0, -0.1, NaN, Infinity, -Infinity, undefined]) {
      for (const targetX of [1000, 11]) { // also inside the existing arrival tolerance
        const w = load();
        w.S.target = [targetX, 100];
        w.S.moving = true;
        w.S.pendingDoor = {id: 'keep_pending'};
        w.HELD.add('ArrowRight');
        const before = JSON.stringify(w.S);
        assert.equal(w[mode](dt), false, 'no movement work without positive finite time');
        assert.equal(JSON.stringify(w.S), before, 'pause does not move, arrive, or cancel a target');
      }
    }
  });

  test(`${mode}: a fractional pixel step keeps its actual distance`, () => {
    const w = load(0.1);
    w.HELD.add('ArrowRight');
    w[mode](0.01);
    near(w.S.pos[0] - 10, 0.054, '54 inches/sec at 0.1 pixels/inch for 0.01 sec');
  });

  test(`${mode}: a blocked step remains inside the walkable area`, () => {
    const w = load(0.1);
    w.S.pos = [100, 100];
    w.S.target = [140, 100];
    w.S.view.blockers = [{footprint: [[100.05, 0], [300, 0], [300, 200], [100.05, 200]]}];
    w.HELD.add('ArrowRight');
    for (let frame = 0; frame < 240; frame++) {
      w[mode](1 / 240);
      assert.equal(w.walkable(w.S.view, w.S.pos), true);
      assert.ok(w.S.pos[0] < 100.05, 'creeping does not enter the blocker');
    }
  });

  test(`${mode}: a fully enclosed walker stops without changing position`, () => {
    const w = load(0.1);
    w.S.view.zones[0].points = [[9.999, 99.999], [10.001, 99.999], [10.001, 100.001], [9.999, 100.001]];
    w.HELD.add('ArrowRight');
    w[mode](1 / 60);
    near(w.S.pos[0], 10, 'blocked x');
    near(w.S.pos[1], 100, 'blocked y');
    assert.equal(w.S.moving, false);
  });
}

test('walking to a destination never overshoots it', () => {
  const w = load(4);
  w.S.target = [14, 100];
  w.stepTowards(0.1);
  near(w.S.pos[0], 14, 'step is limited to remaining distance');
  w.stepTowards(0.1);
  near(w.S.pos[0], 14, 'arrival stays at destination');
  assert.equal(w.S.target, null);
  assert.equal(w.S.moving, false);
});

test('a nearby destination uses the elapsed-time budget instead of snapping three pixels', () => {
  for (const hz of [30, 60, 144, 240]) {
    const w = load(0.0037);
    w.S.target = [12.9, 100];
    w.stepTowards(1 / hz);
    near(w.S.pos[0] - 10, 54 * 0.0037 / hz, `nearby target at ${hz} Hz`);
    assert.notEqual(w.S.target, null);
  }
});

test('the final approach arrives without an extra speed boost at different refresh rates', () => {
  for (const hz of [30, 60, 144, 240]) {
    const w = load(0.1);
    w.S.target = [12.9, 100];
    for (let frame = 0; frame < hz && w.S.target; frame++) {
      const before = w.S.pos[0];
      w.stepTowards(1 / hz);
      assert.ok(w.S.pos[0] - before <= 54 * 0.1 / hz + 1e-10, 'arrival stays within the speed budget');
    }
    near(w.S.pos[0], 12.9, 'reached the exact authored destination');
    assert.equal(w.S.target, null);
  }
});

test('slow subpixel progress does not trigger the stuck-walker timeout', () => {
  const w = load(0.0037);
  for (let frame = 0; frame < 6 * 240; frame++) w.stepTowards(1 / 240);
  near(w.S.pos[0] - 10, 54 * 0.0037 * 6, 'six seconds of slow progress');
  assert.notEqual(w.S.target, null, 'a walker making forward progress keeps its destination');
});

test('the existing timeout still stops a walker that makes no forward progress', () => {
  const w = load();
  w.S.stall = {wp: w.S.target, best: 500, t: 2.99};
  w.stepTowards(0.02);
  near(w.S.pos[0], 10, 'timed-out walker stays in place');
  assert.equal(w.S.target, null);
  assert.equal(w.S.moving, false);
});

test('keyboard running keeps its existing multiplier at every refresh rate', () => {
  for (const hz of [30, 60, 144, 240]) {
    const w = load(0.1);
    w.HELD.add('ArrowRight');
    w.HELD.add('Shift');
    for (let frame = 0; frame < hz; frame++) w.stepKeys(1 / hz);
    near(w.S.pos[0] - 10, 54 * 0.1 * 1.8, `running at ${hz} Hz`);
  }
});

test('depth movement preserves the existing projection factor', () => {
  for (const hz of [30, 60, 144, 240]) {
    const w = load(0.1);
    w.HELD.add('ArrowDown');
    for (let frame = 0; frame < hz; frame++) w.stepKeys(1 / hz);
    near(w.S.pos[0], 10, 'depth movement stays in its column');
    near(w.S.pos[1] - 100, 54 * 0.1 * 0.62, `depth movement at ${hz} Hz`);
  }
});
