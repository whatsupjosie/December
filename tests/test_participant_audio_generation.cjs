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
  audio.request = async path => path.endsWith('/startup') ? {granted:true} : { room: 'r', peer: 'p', key: 'k', sample_rate: 48000 };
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

test('direct input keeps original mono samples across device blocks and releases every frame', async () => {
  const packets=[],messages=[];
  const scope=vm.createContext({WebSocket:{OPEN:1},postMessage:e=>messages.push(e),performance,
    clearInterval(){},setInterval(){},ReadableStream,DataView,Int16Array,Uint8Array,Float32Array});
  vm.runInContext(readFileSync(path.join(__dirname, '../static/participant_audio_worker.js'), 'utf8'),scope);
  scope.collect=packet=>packets.push(packet);
  vm.runInContext('rate=44100;socket={readyState:1,bufferedAmount:0,send:collect,close(){}};',scope);
  const input=new Float32Array(8192);
  for(let i=0;i<input.length;i++)input[i]=(i%101-50)/64;
  let closed=0;
  scope.stream=new ReadableStream({start(c){
    for(let i=0;i<input.length;i+=441){
      const part=input.subarray(i,i+441);
      c.enqueue({sampleRate:44100,numberOfChannels:2,numberOfFrames:part.length,
        copyTo(out,opts){assert.equal(opts.planeIndex,0);assert.equal(opts.format,'f32-planar');out.set(part);},
        close(){closed++;}});
    }
    c.close();
  }});
  await vm.runInContext('sendTrack(stream)',scope);
  assert.equal(packets.length,2);
  assert.equal(closed,Math.ceil(input.length/441));
  assert.equal(messages[0].path,'track');
  assert.equal(messages.at(-1).type,'error'); // unexpected end must be reported
  for(let i=0;i<2;i++){
    assert.equal(new DataView(packets[i].buffer).getUint32(0,true),i);
    const pcm=new Int16Array(packets[i].buffer,4);
    assert.equal(pcm.length,4096);
    for(let j=0;j<4096;j++)assert.equal(pcm[j],Math.round(input[4096*i+j]*32767)||0);
  }
});
