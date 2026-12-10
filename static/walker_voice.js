/* Live voice on the walking page (2026-12-09): the page's side. window.PubCastVoice.
 *
 * Josie, 2026-12-09: people talk "either over the mic, either live chat over the mic using their audio, or the chat
 * box ... in the corner". This is the live voice: people standing in the same room hear each other, through the host
 * (modules/walker_voice.py). Nothing is stored and nothing on the walking page records.
 *
 *   const v = new PubCastVoice({ token, onSpeaking(key), onSending(), onState(kind, detail) });
 *   await v.start();          // asks for the microphone; without one, you still hear (listen only)
 *   v.setMode('open'|'ptt'); v.setTalking(true|false); v.setGain(0..2); await v.stop();
 *
 * Built by Claude Opus 5.5 (Anthropic), 2026-12-09.
 */
(function (global) {
  'use strict';
  class PubCastVoice {
    constructor({ token, onSpeaking = () => {}, onSending = () => {}, onState = () => {} } = {}) {
      this.token = token; this.onSpeaking = onSpeaking; this.onSending = onSending; this.onState = onState;
      this.on = false; this.listenOnly = false; this.mode = 'open'; this.listeners = null; this.refused = '';
      this.heardFrom = new Map(); this.sent = 0;            // how often each speaker was heard, and our own sends (checks)
    }
    async start() {
      if (this.on) return;
      const token = typeof this.token === 'function' ? this.token() : this.token;
      if (!token) throw Error('Sign in to use voice');
      this.on = true;
      try {
        const ctx = this.ctx = new AudioContext();
        await ctx.resume();
        await ctx.audioWorklet.addModule('/static/walker_voice_worklet.js');
        this.out = new AudioWorkletNode(ctx, 'walker-voice-out', { numberOfInputs: 0, numberOfOutputs: 1, outputChannelCount: [1] });
        this.out.connect(ctx.destination);
        this.meter = ctx.createAnalyser(); this.meter.fftSize = 2048; this.out.connect(this.meter);
        const fromHost = new MessageChannel();
        this.out.port.postMessage({ type: 'wire', port: fromHost.port1 }, [fromHost.port1]);
        let toHost = null;
        try {
          this.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }, video: false });
          this.source = ctx.createMediaStreamSource(this.stream);
          this.in = new AudioWorkletNode(ctx, 'walker-voice-in', { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [1] });
          this.source.connect(this.in); this.in.connect(ctx.destination);         // silent; keeps the node running
          toHost = new MessageChannel();
          this.in.port.postMessage({ type: 'wire', port: toHost.port1 }, [toHost.port1]);
          this.in.port.postMessage({ type: 'mode', mode: this.mode });
          this.stream.getAudioTracks().forEach(t => t.addEventListener('ended', () => this.onState('mic-lost'), { once: true }));
        } catch (err) {
          this.listenOnly = true;                       // no microphone (refused, none, in use): hear others anyway
          this.onState('listen-only', String(err && err.name || err));
        }
        const url = new URL('/pubworld/voice', location.href);
        url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        const worker = this.worker = new Worker('/static/walker_voice_worker.js');
        worker.onmessage = e => this.event(e.data || {});
        worker.onerror = () => this.onState('error', 'The voice worker stopped');
        const transfer = [fromHost.port2]; if (toHost) transfer.push(toHost.port2);
        worker.postMessage({ type: 'open', url: url.href, token, out: fromHost.port2, mic: toHost ? toHost.port2 : null }, transfer);
      } catch (err) {
        await this.stop();
        throw err;
      }
    }
    event(m) {
      if (m.type === 'speaking') { this.heardFrom.set(m.key, (this.heardFrom.get(m.key) || 0) + 1); this.onSpeaking(m.key); }
      else if (m.type === 'sending') { this.sent++; this.onSending(); }
      else if (m.type === 'voice_ok') this.onState('on', this.listenOnly ? 'listen-only' : this.mode);
      else if (m.type === 'voice_listeners') { this.listeners = m.count; this.onState('listeners', m.count); }
      else if (m.type === 'voice_refused') { this.refused = m.reason || 'muted'; this.onState('refused', this.refused); }
      else if (m.type === 'voice_allowed') { this.refused = ''; this.onState('allowed'); }
      else if (m.type === 'closed') { const was = this.on; this.stop(); if (was) this.onState('closed', m.reason || ''); }
    }
    /* How loud the voices coming out are right now (0..1, RMS over the last ~40 ms). */
    outputLevel() {
      if (!this.meter) return 0;
      const a = new Float32Array(this.meter.fftSize); this.meter.getFloatTimeDomainData(a);
      let sum = 0; for (const x of a) sum += x * x; return Math.sqrt(sum / a.length);
    }
    setMode(mode) { this.mode = mode === 'ptt' ? 'ptt' : 'open'; if (this.in) this.in.port.postMessage({ type: 'mode', mode: this.mode }); }
    setTalking(on) { if (this.in) this.in.port.postMessage({ type: 'talking', on: !!on }); }
    setMicEnabled(on) { if (this.in) this.in.port.postMessage({ type: 'enabled', on: !!on }); }
    setGain(g) { if (this.out) this.out.port.postMessage({ type: 'gain', gain: g }); }
    async stop() {
      if (!this.on) return;
      this.on = false; this.listeners = null; this.refused = '';
      if (this.worker) { this.worker.onmessage = null; this.worker.postMessage({ type: 'close' }); const w = this.worker; setTimeout(() => w.terminate(), 1000); this.worker = null; }
      if (this.in) { this.in.port.postMessage({ type: 'stop' }); this.in.disconnect(); this.in = null; }
      if (this.out) { this.out.port.postMessage({ type: 'stop' }); this.out.disconnect(); this.out = null; this.meter = null; }
      if (this.source) { this.source.disconnect(); this.source = null; }
      if (this.stream) { this.stream.getTracks().forEach(t => t.stop()); this.stream = null; }
      const ctx = this.ctx; this.ctx = null; this.listenOnly = false;
      if (ctx && ctx.state !== 'closed') await ctx.close().catch(() => {});
    }
  }
  global.PubCastVoice = PubCastVoice;
})(window);
