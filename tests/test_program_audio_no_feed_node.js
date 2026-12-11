// 2026-12-11: on a host with no Program command feed (2i on its own answers 404),
// the program audio runtime stops asking instead of polling every second forever.
// Where the feed answers (PubCast), it keeps polling.
const assert = require('assert');
const path = require('path');
const vm = require('vm');
const fs = require('fs');
const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'program_audio_runtime.js'), 'utf8');

function load(status) {
  const calls = [];
  const timers = [];
  const listeners = {};
  const win = {
    location: {protocol: 'http:', pathname: '/2i', search: ''},
    document: {readyState: 'complete'},
    setTimeout: (fn) => { timers.push(fn); return timers.length; },
    addEventListener: (type, fn) => { listeners[type] = fn; },
    fetch: async (url) => {
      calls.push(url);
      return {status, ok: status === 200,
              json: async () => ({sequence: calls.length, events: [], gap: false})};
    },
  };
  win.window = win;
  vm.runInNewContext(source, {window: win, globalThis: win, console, Promise, Error, Map, Set, Date, URLSearchParams, Math, Number, Object, Array, JSON, Event: class {}});
  return {calls, timers};
}

(async () => {
  const settle = () => new Promise(r => setImmediate(r));
  const alone = load(404);
  await settle();
  for (const fn of alone.timers.splice(0)) fn();
  await settle();
  assert.equal(alone.calls.length, 1, 'a 404 feed is asked once, then left alone');
  assert.equal(alone.timers.length, 0, 'no further poll is scheduled after a 404');

  const pubcast = load(200);
  await settle();
  for (let i = 0; i < 3; i++) { for (const fn of pubcast.timers.splice(0)) fn(); await settle(); }
  assert.equal(pubcast.calls.length, 4, 'a live feed keeps being polled');
  console.log('PASS: no feed on this host stops polling; a live feed keeps polling');
})().catch(e => { console.error(e); process.exitCode = 1; });
