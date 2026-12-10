# Live voice on the walking page (December 9, 2026)

Written by Claude Opus 5.5 (Anthropic). Branch `claude/walker-voice-2026-12-09`, built on main-assembly `c9de0135`. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk

## Josie's words (quoted exactly)

- On how people talk, 2026-12-09: "either over the mic, either live chat over the mic using their audio, or the chat box, you know, in the corner".
- Asked "Should I build live voice chat between people in Pub World next?", she answered: "Yes"
- Her mute rule, 2026-12-08: "If any user wants to mute somebody except the host, they're allowed. But them muting somebody on their computer does not mute them for everyone else. It's that simple. However, if the user, if the host, if the owner does it, or someone the owner is given authority to, that may, if they so decide, mute that individual for everyone."

## What was decided without her (she said "Yes" without picking)

My question had named two open choices: who hears whom, and whether it is recorded.

- **Who hears whom:** everyone placed in the same room hears everyone else at full volume. This is the same set of people who hear a typed line (`main._bridge_hearers`): same room, door open to them, and not muted by the listener. Rooms already carry her door, knock and guest-list design, so voice follows them. Volume by distance inside a room is not built.
- **Recording:** voice is not recorded. The host forwards frames and keeps nothing, and the walking page has no recorder.
- **Muting:**
  - A personal mute (`/api/speech/mutes`) stops only that listener's copy.
  - A mute or chat ban from the owner or staff (`hub.chat_refusal`) stops the voice for everyone, and the speaker is told. This is the same rule the chat and the say box follow.
  - "Except the host" is still her open question. The code lets anyone personally mute anyone, as the chat already did.

## How it is built, and why

- **Relay through the host**, as PubCast already does for guests' microphones (`modules/participant_audio.py`). Three ways were weighed:
  - **Browser-to-browser (WebRTC):** needs outside STUN/TURN servers, and PubCast is offline-first. The host also could not enforce a mute on it.
  - **The participant-audio desk itself:** one-way to a director, with a half-second buffer for recording quality. Too slow for conversation.
  - **A new two-way relay (chosen):** about 0.1 s of buffer, and only people in the same room.
- **Format:** 16 kHz mu-law, 20 ms frames, sent only while the person talks. That is 128 kbit/s while talking and nothing in silence. It was chosen over Opus so every browser can encode and decode it with no codec support. Each frame names its codec, so Opus can be added later.
- **Files:**
  - `modules/walker_voice.py`: the relay. It checks sign-in, bans (again every 2 s while talking), rooms and mutes. It limits the rate, so audio can't run faster than real time. Each listener gets a bounded queue, so a slow listener loses its own oldest audio and nobody else waits. A second window replaces the first.
  - `main.py`: the `/pubworld/voice` socket (same-origin only) and the wiring to rooms, mutes and bans.
  - `static/walker_voice_worklet.js`: the audio-thread halves.
    - Capture: low-pass, resample to 16 kHz, a voice gate that follows the room's noise floor, push-to-talk, and mu-law encoding.
    - Playback: a per-speaker jitter buffer of about 0.1 s that skips ahead if it falls half a second behind, then resampling and mixing with a soft knee.
  - `static/walker_voice_worker.js`: the socket, off the main thread. The page draws WebGL avatars on its main thread.
  - `static/walker_voice.js`: `window.PubCastVoice`, the page's controller. It includes a level meter, which the test uses.
  - `static/world_walk.html`:
    - The **Voice** and **Hold to talk** buttons in the chat corner.
    - Under **Voice** in the side panel: push-to-talk, the volume, and how many people can hear you.
    - **T** is push-to-talk, except while typing or sitting at a station that owns the keys.
    - The speaking glow is driven by voice too.

## Checked

Linux, real PubCast, Chromium:

- **`tests/test_walker_voice_live.py`** (three pages):
  - Hearing each other, and the glow.
  - Silent microphones sending nothing.
  - What the listener's page actually played, turned back into words by PubCast's speech-to-text with the tiny.en model: "this is josie talking. hello geek. can you hear me? this is josie talking." ("geek" is the small model mishearing "Vee".)
  - A personal mute, an owner mute and unmute, leaving the room, and push-to-talk.
- **`tests/test_walker_voice.py`**: the relay alone (rooms, personal mute, owner mute, sign-in, ban, unknown format, out-of-order frames, a flood being cut off, a second window).
- **Related suites** (speaking and name tags, bridge, two-player, walker, host integration, positions, participant audio, speech limits, integrity): 134 passed, 2 skipped.

## Not checked

- Windows.
- A real microphone or speakers, so echo is unknown.
- Phones.
- People on different networks.
- More than three people.
- The delay, which was not measured.

## Not built

- Volume by distance inside a room.
- AIs hearing voices. AIs work in text; the **Mic** button turns speech into text for them.
- Opus.

## Next step

Ask Josie whether same-room, full-volume voice is what she wants, or volume by distance inside a room, and her answer on "except the host".
