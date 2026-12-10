# Pub World: speaking glow, talking gesture, AI voices, mic-to-text and name tags (December 9, 2026)

Written by Claude Opus 5.5 (Anthropic). Branch `claude/pubworld-speaking-nametags-2026-12-09`, built on main-assembly `75b038f3`. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk

## Josie's words (quoted exactly)

"I don't think I really want the say box. I'd like the avatars to gesture, possibly have like, you know, just like little lines above their head that kind of glow when they speak, when they're when they're saying something, so you know it's coming from them at a glance, something like that. But I don't want the full body of text written on the screen over the characters, especially if they're clustered together. That'll screw up video capture. And, you know, just like if you turn name tags on, we haven't built that feature yet, but yeah, you know, everybody should obviously have a name tag that sticks to their avatar that you can toggle on and off, that is set up that the name tags never record. Unless you do a straight screen recording from your computer, unless you do a computer-based screen capture, in Pubcast, when you record, it should not record their name tag. It just sits above their head with the, you know, whether it should clearly identify whether or not they are AI, what their user handle is, and if they want to, they can put their real name."

Her answers to the follow-up questions:

- **How people and AIs talk:** "either over the mic, either live chat over the mic using their audio, or the chat box, you know, in the corner, not the one. I mean, I don't want a speech bubble over the avatar's head. The chat is fine. The chat is the chat. But it sounded like you were talking about literal comic book style speech bubbles coming out of the mouth of every avatar. If I got that wrong, my mistake. I misunderstood."
- **Who turns tags on:** "On your computer it's your decision if name tags are on or off yours being off doesn't affect whether mine are on and neither should affect the recording because the recording shouldn't detect them on or off if that's possible"
- **Real name:** "under their handle if they would like to."

## What was built

- **No words over anyone.** The canvas speech bubbles and the canvas name pills are removed from `static/world_walk.html`. The chat corner (the say box and the last six lines above it) stays, as she asked.
- **The layer above the picture.**
  - `#figLayer` is a separate element over the canvas. Its contents are never drawn into the canvas, and PubCast records canvases, so nothing on this layer can be in a PubCast recording. Only a screen recording of the computer shows it.
  - The live test checks this directly. It records every string drawn into any canvas on both pages, and no handle, real name or spoken line may appear.
- **Speaking glow.** Three short glowing lines pulse over whoever is speaking. They last about as long as the line takes to say, or exactly as long as the AI's voice plays.
- **Talking gesture.**
  - `PubCastGLB.talk()` and `quiet()` (in `static/world_walk_glb.js`) play the rig's own "Talking" clip while someone speaks standing still. Walking cancels it.
  - Seated people, and people holding another act, get the glow only.
  - Bodies with a jaw also move it while speaking.
  - Bodies with no talking clip get the glow only, and nothing is faked.
- **AI voices.**
  - `modules/ai_voices.py` makes each AI line's sound once, on the host, with PubCast's own speech engine. Every page in the room fetches the same sound from `/api/pubworld/voice/<id>`.
  - It is done once on the host because the engine takes one request at a time. Letting every page ask failed for all but one listener; this was found by the live test.
  - People can switch voices off in the side panel ("Speak what AIs say out loud", remembered on that computer).
- **Mic to text.**
  - **Mic** in the chat box records up to about a minute and sends it to PubCast's own speech-to-text (`/api/stt/transcribe`, faster-whisper).
  - The words go into the box for the person to check, and Enter sends them. This follows the existing rule in `static/speech_client.js`: "Transcripts are reviewed, never auto-sent."
  - With no model installed, the page says so.
- **Name tags.**
  - `modules/name_tags.py` stores each person's optional real name and whether to show it. Only the person can set it, through `/api/pubworld/nametag`, and it is hidden unless they tick the box.
  - Each walker's public record (`modules/pubworld_private.py`) now carries `ai` and `real_name` from the host, never from the page.
  - The AI mark comes from the bridge's invited-AI accounts (`NudgeBridge.is_ai_account`).
  - The **Name tags** button turns tags on or off on that computer only.
  - Tags stack when people stand close together.
- **The AI's own instructions** (`nudge_bridge/connector.py`) no longer mention speech bubbles.

## Checked

Linux, real PubCast, Chromium, a real MCP client:

- `tests/test_pubworld_speaking_nametags_live.py`. Its mic test ran twice: once with a faster-whisper tiny.en model (`PUBCAST_STT_MODEL_PATH`) and Chromium's fake microphone playing a flite-spoken sentence, once without a model (where it is skipped).
- `tests/test_name_tags_and_ai_voices.py`.
- Bridge, two-player, walker, GLB, pet, positions, Cricket, host-control and speech suites: 201 passed, 3 skipped, and one Studio test failed. That test, `test_studio_pete_speech`, is the known flaky one; it passed on both reruns.

## Not checked

- Windows' voice (SAPI). Flite was used here.
- A real microphone or a phone.
- The Studio pages. This is the walking page; Studio performers are not given tags here.

## Not built, and why

**Live person-to-person voice in Pub World** ("live chat over the mic using their audio") does not exist on the walking page. Today Pub World has no voice between people at all; the Studio has participant audio. The mic now turns speech into text for the chat corner, which is what AIs need. Adding real voice between people in Pub World is its own feature, and it needs her decisions:

- Who hears whom: the same room, or by distance.
- Whether it is recorded.
- Whether it reuses the Studio's participant audio.

## Choices made that she may want to change

- **Tags on by default.** Names were always shown before.
- **The handle is the PubCast display name** (what the walker already showed), not the sign-in username.
- **The glow is on the same never-recorded layer as the tags.** If she wants the glow visible in recordings, it would have to be drawn into the picture instead.

## Next step

Ask whether to build live voice between people in Pub World, and those three choices.
