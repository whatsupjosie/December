/* Guests can't record unless the host lets everyone (Josie, 2026-12-13). The real static/record_permission.js and the
 * real recording code of the stage pages run here against browser doubles: a fake server answer, a fake MediaRecorder.
 * This is not a browser. modules/positions.py decides; tests/test_record_permission_live.py checks the real server.
 */
const assert = require('assert'), fs = require('fs'), vm = require('vm');

function server(answers) {           // answers: a list of [status, body] (the last one repeats), or 'down'
  const asked = [];
  const fetch = async url => {
    asked.push(url);
    const next = answers.length > 1 ? answers.shift() : answers[0];
    if (next === 'down') throw new TypeError('Failed to fetch');
    return { status: next[0], ok: next[0] >= 200 && next[0] < 300, json: async () => next[1] };
  };
  return { fetch, asked };
}
function timers() {
  const queue = [];
  return { setTimeout: (fn) => { queue.push(fn); return queue.length; }, clearTimeout: (id) => { queue[id - 1] = null; },
           async run() { const fn = queue.shift(); if (fn) await fn(); await new Promise(r => setImmediate(r)); }, queue };
}
function permissionModule(srv, clock) {
  const window = { fetch: srv.fetch };
  vm.runInNewContext(fs.readFileSync('static/record_permission.js', 'utf8'),
                     { window, setTimeout: clock.setTimeout, clearTimeout: clock.clearTimeout, encodeURIComponent });
  return window;
}
const YES = [200, { ok: true, allowed: true, reason: '' }];
const NO = [200, { ok: true, allowed: false, reason: "Guests can't record here. The host can let everyone record." }];

(async () => {
  // ---- the module itself -----------------------------------------------------------------------------------------
  {
    const srv = server([NO]); const w = permissionModule(srv, timers());
    const r = await w.PubCastRecordPermission.check('studio');
    assert.equal(r.allowed, false); assert.match(r.reason, /Guests can't record here/);
    assert.equal(srv.asked[0], '/api/positions/recording?room=studio');
  }
  {
    const w = permissionModule(server([YES]), timers());
    assert.equal((await w.PubCastRecordPermission.check('studio')).allowed, true);
  }
  {
    const w = permissionModule(server([[403, { detail: 'Sign in first.' }]]), timers());
    const r = await w.PubCastRecordPermission.check('studio');
    assert.equal(r.allowed, false); assert.equal(r.reason, 'Sign in to record.');
  }
  {
    const w = permissionModule(server(['down']), timers());
    const r = await w.PubCastRecordPermission.check('studio');
    assert.equal(r.allowed, false); assert.match(r.reason, /recording stays off/);
  }
  {
    // an older server without the route answers 404: that is not a yes
    const w = permissionModule(server([[404, { detail: 'Not Found' }]]), timers());
    assert.equal((await w.PubCastRecordPermission.check('studio')).allowed, false);
  }
  {
    // the watch: a server that can't be reached for a moment does not end a take; a clear no does, once
    const clock = timers(), w = permissionModule(server([YES, 'down', NO]), clock), stops = [];
    w.PubCastRecordPermission.watch('studio', reason => stops.push(reason));
    await clock.run(); assert.equal(stops.length, 0);
    await clock.run(); assert.equal(stops.length, 0);
    await clock.run(); assert.equal(stops.length, 1); assert.match(stops[0], /Guests can't record/);
    assert.equal(clock.queue.filter(Boolean).length, 0);
  }
  {
    const clock = timers(), w = permissionModule(server([NO]), clock), stops = [];
    const end = w.PubCastRecordPermission.watch('studio', reason => stops.push(reason));
    end(); await clock.run(); assert.equal(stops.length, 0);
  }

  // ---- stage.html: the tab recorder --------------------------------------------------------------------------------
  const stageSource = fs.readFileSync('static/stage.html', 'utf8');
  assert(stageSource.indexOf('/static/record_permission.js') > 0 &&
         stageSource.indexOf('/static/record_permission.js') < stageSource.indexOf('window.toggleRecord'));
  const s0 = stageSource.indexOf('// DOM stages need actual tab capture;'), s1 = stageSource.indexOf('// ═══ WEBSOCKET', s0);
  function stage(answers) {
    const clock = timers(), srv = server(answers), win = permissionModule(srv, clock);
    const elements = {}; let picked = 0, downloads = 0;
    const video = { getSettings: () => ({ displaySurface: 'browser' }), getCaptureHandle: () => ({ origin: 'http://localhost', handle: 'pubcast-stage' }), stop() {} };
    const stream = { getVideoTracks: () => [video], getAudioTracks: () => [{}], getTracks: () => [video] };
    class Recorder { static isTypeSupported() { return true; } constructor() { this.state = 'inactive'; }
      start() { this.state = 'recording'; } stop() { this.state = 'inactive'; this.ondataavailable({ data: new Blob(['take']) }); this.onstop(); } }
    win.MediaRecorder = Recorder;
    vm.runInNewContext(stageSource.slice(s0, s1), { window: win, MediaRecorder: Recorder, Blob, ROOM: 'studio',
      URL: { createObjectURL: () => 'blob:t', revokeObjectURL() {} }, setTimeout: () => {}, location: { origin: 'http://localhost' },
      document: { getElementById: id => elements[id] || (elements[id] = { classList: { toggle() {} }, textContent: '' }),
                  createElement: () => ({ click: () => downloads++ }) },
      navigator: { mediaDevices: { getDisplayMedia: async () => { picked++; return stream; }, setCaptureHandleConfig() {} } } });
    return { win, elements, clock, picked: () => picked, downloads: () => downloads };
  }
  {
    const guest = stage([NO]);
    await guest.win.toggleRecord();
    assert.equal(guest.picked(), 0, 'a guest is never even asked to pick a tab');
    assert.match(guest.elements.recText.textContent, /Guests can't record here/);
    assert.equal(guest.downloads(), 0);
  }
  {
    const lifted = stage([YES, YES, NO]);      // allowed at the start and at the first look, then the host puts the ban back
    await lifted.win.toggleRecord();
    assert.equal(lifted.picked(), 1); assert.equal(lifted.elements.recText.textContent, 'RECORDING VIDEO + TAB AUDIO');
    await lifted.clock.run();
    assert.equal(lifted.elements.recText.textContent, 'RECORDING VIDEO + TAB AUDIO');
    await lifted.clock.run();
    assert.equal(lifted.downloads(), 1, 'what was recorded while it was allowed is kept');
    assert.match(lifted.elements.recText.textContent, /^STOPPED: Guests can't record here/);
  }

  // ---- stage_3d.html: the canvas recorder --------------------------------------------------------------------------
  const s3d = fs.readFileSync('static/stage_3d.html', 'utf8');
  assert(s3d.indexOf('/static/record_permission.js') > 0 && s3d.indexOf('/static/record_permission.js') < s3d.indexOf('window.toggleRecord'));
  const t0 = s3d.indexOf('// ═══ RECORDING'), t1 = s3d.indexOf('// ═══ WEBSOCKET', t0);
  function stage3d(answers) {
    const clock = timers(), win = permissionModule(server(answers), clock), elements = {};
    let made = 0, downloads = 0;
    class Recorder { constructor() { made++; this.state = 'inactive'; } start() { this.state = 'recording'; }
      stop() { this.state = 'inactive'; this.ondataavailable({ data: new Blob(['take']) }); this.onstop(); } }
    vm.runInNewContext(s3d.slice(t0, t1), { window: win, MediaRecorder: Recorder, Blob, ROOM: 'studio', alert() {},
      canvas: { captureStream: () => ({}) }, URL: { createObjectURL: () => 'blob:t', revokeObjectURL() {} },
      document: { getElementById: id => elements[id] || (elements[id] = { classList: { add() {}, remove() {} }, textContent: '' }),
                  createElement: () => ({ click: () => downloads++ }) } });
    return { win, elements, clock, made: () => made, downloads: () => downloads };
  }
  {
    const guest = stage3d([NO]);
    await guest.win.toggleRecord();
    assert.equal(guest.made(), 0); assert.match(guest.elements.recText.textContent, /Guests can't record here/);
  }
  {
    const lifted = stage3d([YES, NO]);
    await lifted.win.toggleRecord();
    assert.equal(lifted.made(), 1); assert.equal(lifted.elements.recText.textContent, '● RECORDING');
    await lifted.clock.run();
    assert.equal(lifted.downloads(), 1); assert.match(lifted.elements.recText.textContent, /^STOPPED: Guests can't record/);
    assert.equal(lifted.elements.recBtn.textContent, '● REC');
  }

  // ---- the pages too big to run here: the question comes before any recorder is made ---------------------------
  for (const [page, script, fn] of [['static/production25d.html', 'static/production25d_app.js', 'async function startRecording(){'],
                                     ['static/camera_connect.html', 'static/camera_connect.js', '$("record").onclick = async () => {']]) {
    const html = fs.readFileSync(page, 'utf8'), js = fs.readFileSync(script, 'utf8');
    assert(html.indexOf('record_permission.js') > 0 && html.indexOf('record_permission.js') < html.indexOf(script.split('/')[1]), page);
    const body = js.slice(js.indexOf(fn));
    const asks = body.indexOf('PubCastRecordPermission.check('), refuses = body.indexOf('permission.allowed'),
          watch = body.indexOf('PubCastRecordPermission.watch(');
    assert(asks > 0 && refuses > asks && watch > refuses, script);
    const records = script.endsWith('production25d_app.js') ? body.indexOf('new MediaRecorder(') : body.indexOf('startRecording();');
    assert(records > refuses, script + ': the recorder is made only after the answer');
  }
  {
    const pano = fs.readFileSync('static/stage_panoramic.html', 'utf8');
    const fn = pano.slice(pano.indexOf('window.toggleRecord'));
    assert(fn.indexOf('PubCastRecordPermission.check(') > 0 && fn.indexOf('PubCastRecordPermission.check(') < fn.indexOf('alert('));
  }
  console.log('PASS: permission module (yes, no, sign in, unreachable, older server, watch); stage tab and 3D recorders refuse guests and stop when the ban comes back; 2.5D studio, phone camera and panoramic ask first');
})().catch(error => { console.error(error); process.exitCode = 1; });
