/* Live voice on the walking page (2026-12-09): the two audio-thread halves. See modules/walker_voice.py for the design.
 *
 * walker-voice-in : the microphone at the context's rate -> low-pass -> 16 kHz -> 20 ms mu-law frames, sent only while
 *                   the person is talking (a voice gate that follows the room's noise floor) or holding push-to-talk.
 * walker-voice-out: every other speaker's 16 kHz mu-law frames -> a short per-speaker jitter buffer (about 0.1 s) ->
 *                   the context's rate -> mixed. Latency is kept bounded: a speaker who falls far behind skips ahead.
 *
 * Frames travel on a MessagePort wired by the page ("wire"), so the socket worker and these processors talk directly
 * and the busy main thread (WebGL avatars) never sits between a microphone and a speaker.
 * Built by Claude Opus 5.5 (Anthropic), 2026-12-09.
 */
'use strict';
const VOICE_RATE = 16000, FRAME = 320;                  // 20 ms at 16 kHz

/* G.711 mu-law, the standard tables' arithmetic. */
function muEncode(x) {
  let s = Math.max(-1, Math.min(1, x)) * 32767 | 0;
  const sign = s < 0 ? 0x80 : 0; if (s < 0) s = -s;
  s = Math.min(s + 132, 32635);
  let exponent = 7;
  for (let mask = 0x4000; (s & mask) === 0 && exponent > 0; mask >>= 1) exponent--;
  const mantissa = (s >> (exponent + 3)) & 0x0f;
  return ~(sign | (exponent << 4) | mantissa) & 0xff;
}
const MU_DECODE = new Float32Array(256);
for (let i = 0; i < 256; i++) {
  const u = ~i & 0xff, sign = u & 0x80, exponent = (u >> 4) & 7, mantissa = u & 0x0f;
  const magnitude = (((mantissa << 3) + 132) << exponent) - 132;
  MU_DECODE[i] = (sign ? -magnitude : magnitude) / 32768;
}

/* A biquad low-pass (RBJ cookbook), used before dropping to 16 kHz so nothing above 8 kHz folds back as hiss. */
function lowpass(cutoff, rate) {
  const w = 2 * Math.PI * cutoff / rate, a = Math.sin(w) / (2 * Math.SQRT1_2), c = Math.cos(w), a0 = 1 + a;
  return { b0: (1 - c) / 2 / a0, b1: (1 - c) / a0, b2: (1 - c) / 2 / a0, a1: -2 * c / a0, a2: (1 - a) / a0, x1: 0, x2: 0, y1: 0, y2: 0 };
}
function filter(f, x) {
  const y = f.b0 * x + f.b1 * f.x1 + f.b2 * f.x2 - f.a1 * f.y1 - f.a2 * f.y2;
  f.x2 = f.x1; f.x1 = x; f.y2 = f.y1; f.y1 = y; return y;
}

class VoiceIn extends AudioWorkletProcessor {
  constructor() {
    super();
    this.f1 = lowpass(7200, sampleRate); this.f2 = lowpass(7200, sampleRate);
    this.step = sampleRate / VOICE_RATE; this.phase = 0; this.prev = 0;
    this.frame = new Float32Array(FRAME); this.fill = 0; this.last = null;
    this.mode = 'open'; this.talking = false; this.enabled = true;
    this.floor = 0.01; this.hang = 0;
    this.out = null;
    this.port.onmessage = e => {
      const m = e.data || {};
      if (m.type === 'wire') this.out = m.port;
      else if (m.type === 'mode') this.mode = m.mode === 'ptt' ? 'ptt' : 'open';
      else if (m.type === 'talking') this.talking = !!m.on;
      else if (m.type === 'enabled') this.enabled = !!m.on;
      else if (m.type === 'stop') this.done = true;
    };
  }
  push(sample) {
    this.frame[this.fill++] = sample;
    if (this.fill < FRAME) return;
    this.fill = 0;
    let sum = 0; for (let i = 0; i < FRAME; i++) sum += this.frame[i] * this.frame[i];
    const rms = Math.sqrt(sum / FRAME);
    // the voice gate: follow the room's quiet level down fast and up slowly; open above about three times it
    if (rms < this.floor) this.floor = Math.max(0.0005, rms); else this.floor += (rms - this.floor) * 0.002;
    const loud = rms > Math.max(0.008, this.floor * 2.8);
    if (loud) this.hang = 20;                         // keep sending 0.4 s past the last loud frame (word endings)
    const send = this.enabled && (this.mode === 'ptt' ? this.talking : (loud || this.hang > 0));
    if (this.hang > 0) this.hang--;
    const bytes = new Uint8Array(FRAME);
    for (let i = 0; i < FRAME; i++) bytes[i] = muEncode(this.frame[i]);
    if (send && this.out) {
      if (this.last && !this.wasSending) this.out.postMessage(this.last, [this.last]);   // the frame just before: the start of the word
      this.out.postMessage(bytes.buffer, [bytes.buffer]);
      this.last = null;
    } else {
      this.last = bytes.buffer;
    }
    this.wasSending = send;
  }
  process(inputs, outputs) {
    if (this.done) return false;
    const input = inputs[0] && inputs[0][0];
    if (input) {
      for (let i = 0; i < input.length; i++) {
        const x = filter(this.f2, filter(this.f1, input[i]));
        // linear interpolation at the 16 kHz sample times that fall inside this input step
        while (this.phase <= 1) { this.push(this.prev + (x - this.prev) * this.phase); this.phase += this.step; }
        this.phase -= 1; this.prev = x;
      }
    }
    const out = outputs[0] && outputs[0][0]; if (out) out.fill(0);    // silent: the node only listens
    return true;
  }
}
registerProcessor('walker-voice-in', VoiceIn);

const START = 0.10 * VOICE_RATE, RESTART = 0.06 * VOICE_RATE, TOO_FAR = 0.5 * VOICE_RATE, CATCH_UP = 0.15 * VOICE_RATE;
class VoiceOut extends AudioWorkletProcessor {
  constructor() {
    super();
    this.speakers = new Map(); this.step = VOICE_RATE / sampleRate; this.gain = 1;
    this.port.onmessage = e => {
      const m = e.data || {};
      if (m.type === 'wire') m.port.onmessage = ev => this.take(ev.data);
      else if (m.type === 'gain') this.gain = Math.max(0, Math.min(2, +m.gain || 0));
      else if (m.type === 'forget') this.speakers.delete(m.key);
      else if (m.type === 'stop') this.done = true;
    };
  }
  take(m) {
    if (!m || typeof m.key !== 'string' || !(m.data instanceof ArrayBuffer)) return;
    let s = this.speakers.get(m.key);
    if (!s) { s = { ring: new Float32Array(VOICE_RATE), read: 0, write: 0, count: 0, playing: false, pos: 0, heardAt: currentTime }; this.speakers.set(m.key, s); }
    const bytes = new Uint8Array(m.data);
    for (let i = 0; i < bytes.length; i++) {
      if (s.count >= s.ring.length) { s.read = (s.read + 1) % s.ring.length; s.count--; }
      s.ring[s.write] = MU_DECODE[bytes[i]]; s.write = (s.write + 1) % s.ring.length; s.count++;
    }
    if (s.count > TOO_FAR) { const skip = s.count - CATCH_UP; s.read = (s.read + skip) % s.ring.length; s.count -= skip; }   // fell behind: jump to now
    s.heardAt = currentTime;
  }
  process(inputs, outputs) {
    if (this.done) return false;
    const out = outputs[0] && outputs[0][0]; if (!out) return true;
    out.fill(0);
    for (const [key, s] of this.speakers) {
      if (!s.playing) { if (s.count >= (s.started ? RESTART : START)) { s.playing = true; s.started = true; } else { if (currentTime - s.heardAt > 10) this.speakers.delete(key); continue; } }
      for (let i = 0; i < out.length; i++) {
        if (s.count < 2) { s.playing = false; break; }                // ran dry (they stopped talking, or a network gap)
        const a = s.ring[s.read], b = s.ring[(s.read + 1) % s.ring.length];
        out[i] += (a + (b - a) * s.pos) * this.gain;
        s.pos += this.step;
        while (s.pos >= 1) { s.pos -= 1; s.read = (s.read + 1) % s.ring.length; s.count--; }
      }
    }
    // several people at once: a soft knee above 0.9 instead of hard clipping
    for (let i = 0; i < out.length; i++) { const x = out[i], m = Math.abs(x); if (m > 0.9) out[i] = Math.sign(x) * (0.9 + 0.1 * Math.tanh((m - 0.9) / 0.1)); }
    return true;
  }
}
registerProcessor('walker-voice-out', VoiceOut);
