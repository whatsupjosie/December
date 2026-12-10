/* Live voice on the walking page (2026-12-09): the socket, off the main thread. See modules/walker_voice.py.
 * Microphone frames come straight from the capture processor (walker-voice-in) on one port and go to the host;
 * everyone else's frames come from the host and go straight to the playback processor (walker-voice-out) on another.
 * The page hears only what it shows: who is speaking (for the glow), how many hear you, and the host's answers.
 * Built by Claude Opus 5.5 (Anthropic), 2026-12-09.
 */
'use strict';
let socket = null, outPort = null, sequence = 1, ping = 0, closed = false;
const lastSpeaking = new Map();
let lastSending = 0;
const SPEAKING_EVERY_MS = 150;

function frameFromMic(buffer) {
  if (!socket || socket.readyState !== WebSocket.OPEN || !(buffer instanceof ArrayBuffer)) return;
  if (socket.bufferedAmount > 16000) return;           // the upload is a second behind: skip this frame, stay live
  const packet = new Uint8Array(5 + buffer.byteLength);
  new DataView(packet.buffer).setUint32(0, sequence++, true);
  packet[4] = 1;                                       // codec 1: mu-law, 16 kHz
  packet.set(new Uint8Array(buffer), 5);
  socket.send(packet);
  const now = performance.now();
  if (now - lastSending > SPEAKING_EVERY_MS) { lastSending = now; postMessage({ type: 'sending' }); }
}

function frameFromHost(data) {
  const bytes = new Uint8Array(data);
  const n = bytes[0];
  if (bytes.length < 1 + n + 5 + 80 || bytes[1 + n + 4] !== 1) return;
  const key = new TextDecoder().decode(bytes.subarray(1, 1 + n)).toLowerCase();
  const audio = data.slice(1 + n + 5);
  if (outPort) outPort.postMessage({ key, data: audio }, [audio]);
  const now = performance.now();
  if (now - (lastSpeaking.get(key) || 0) > SPEAKING_EVERY_MS) { lastSpeaking.set(key, now); postMessage({ type: 'speaking', key }); }
}

onmessage = e => {
  const m = e.data || {};
  if (m.type === 'open') {
    outPort = m.out;
    if (m.mic) m.mic.onmessage = ev => frameFromMic(ev.data);
    socket = new WebSocket(m.url);
    socket.binaryType = 'arraybuffer';
    socket.onopen = () => socket.send(JSON.stringify({ type: 'auth', token: m.token, codec: 'mulaw16k' }));
    socket.onmessage = ev => {
      if (typeof ev.data !== 'string') { frameFromHost(ev.data); return; }
      try { postMessage(JSON.parse(ev.data)); } catch (_) { /* not ours */ }
    };
    socket.onclose = ev => { clearInterval(ping); if (!closed) postMessage({ type: 'closed', code: ev.code, reason: ev.reason }); };
    ping = setInterval(() => { if (socket && socket.readyState === WebSocket.OPEN) socket.send('ping'); }, 5000);
  } else if (m.type === 'close') {
    closed = true; clearInterval(ping);
    if (socket) socket.close(1000);
    close();
  }
};
