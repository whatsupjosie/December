'use strict';
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');

test('retired microphone ended event cannot close a replacement connection', async () => {
  const ended = [];
  const makeStream = () => {
    const track = {
      readyState: 'live', stop() {},
      addEventListener(name, fn) {
        assert.equal(name, 'ended');
        ended.push(fn);
      }
    };
    return { getTracks: () => [track], getAudioTracks: () => [track] };
  };
  class Context {
    constructor() {
      this.sampleRate = 48000;
      this.state = 'running';
      this.audioWorklet = { addModule: async () => {} };
      this.destination = {};
    }
    async resume() {}
    createMediaStreamSource() { return { connect() {}, disconnect() {} }; }
    async close() { this.state = 'closed'; }
  }
  class Worklet {
    constructor() { this.port = {}; }
    connect() {}
    disconnect() {}
  }
  const window = { addEventListener() {} };
  vm.runInNewContext(readFileSync(path.join(__dirname, '../static/participant_audio.js'), 'utf8'), {
    window, location: { pathname: '/studio' },
    AudioContext: Context, AudioWorkletNode: Worklet,
    setTimeout: fn => fn()
  });
  const audio = new window.PubCastParticipantAudio({ mixer: { inputSessionStops: new Set() } });
  audio.request = async () => ({ room: 'r', peer: 'p', key: 'k', sample_rate: 48000 });
  audio.socket = async () => { audio.worker = { postMessage() {}, terminate() {} }; };
  await audio.join('r', { consent: true, stream: makeStream() });
  await audio.close();
  const replacement = makeStream();
  await audio.join('r', { consent: true, stream: replacement });
  try {
    ended[0]();
    assert.equal(audio.closed, false);
    assert.equal(audio.stream, replacement);
    ended[1]();
    assert.equal(audio.closed, true);
  } finally {
    await audio.close();
  }
});
