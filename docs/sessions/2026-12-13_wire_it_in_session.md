# Wire it in (2026-12-13, Claude Sonnet 5.5)

The owner: "I want everything in the repo, especially in main assembly, that was intended to be merged, but is not merged, integrated, built in, wired, installed." Then: "Just start with what's there. Is it done? Or at least done enough to integrate it? Does it have a proper place in there? Will it do the job that we need it to do? Is it the best we have to do that job? And then put it in."

Done: the eased Studio redraw while saving (f218062a); Alex's rewrite pass for outside AI replies (34e54d3d).
Looked at, not wired: modules/clip_analysis.py is finished but needs a button, and where it goes is a layout choice. The dialogue runtimes that look unused are loaded by name from modules/bots.py and are already wired.
Not checked: real models, a browser, Windows. Eight PubPartner browser tests fail in this workspace both before and after.
Next: the other unhooked pieces, in handoffs/INTEGRATION_RUN_2026-12-09.md (Owner decisions) on parts-assembly, using her four questions above.

## Clip buttons (same day)

The owner: "Yes and also can we have like a preview button that will upload you know maybe only the first minute of something or the first 30 seconds just a sample of it just so you can upload a tiny bit to make sure you have the right file."

Done: **Preview first 30 s** and **Check this clip** beside the video import in the Control Room video editor, which wires modules/clip_analysis.py into the program (modules/clip_check_routes.py, static/clip_check.js). The preview sends the start of the file plus, for MP4/MOV, the index from its end. Without FFmpeg the preview plays from the device and the check sends nothing.
Checked: tests/test_clip_check_buttons.py; both buttons pressed in Chrome on the running program. Not checked: Windows, a phone, a real camera file.
Seen on the way: running the launcher with --port 8765 leaves it dropping requests, probably because the program's camera-control address also defaults to 8765. The default port 8000 is not affected by this. Not fixed.

## Pages nothing led to (same day)

Method: every static page, checked for any link or Counter entry leading to it, then opened on the running program.
Wired into the Counter's list (static/foresight_programs.js): Invite an AI (/bridge), Scene Builder (/builder), Avatar Controls, Pete Director, Connect a camera.
Left out, with the reason: dressing_foundry.html (older; its 3D library fails to load, and avatar_foundry.html does the job and is linked); avatar_studio_demo.html (a demo with a script syntax error); camera_try.html (a try-out bench for camera control modes); index.html (old lobby); world_chat.html (the Counter's World Chat is /2i/chat). participant_audio.html and production25d.html are already reached from other pages.
Connect a camera cannot be used from a phone yet: no launcher serves https.

## Buttons that went nowhere (same day)

Method: run the program, request every read address signed in, and compare every address the pages call with the addresses the server has.
Found and fixed:
- ws.js sent server events as "pubcast:server-event"; the base bar, console and editor listen for "pubcast:ws". All three heard nothing.
- The base bar and Launch page listened for "recording_start"/"recording_stop"; the server sends "recording_started"/"recording_stopped".
- MARK called /api/recording/sessions/{id}/marker (does not exist) and reported success.
- ON AIR (/launch) called POST /api/recording/sessions (not allowed), then .../activate and .../stop (do not exist), asked for a profile "1080p30" that does not exist, read camera and session fields under the wrong names, and showed LIVE regardless.
- The co-host Delete button had no route. Added DELETE /api/bots/{bot_id} (moderator), and an "are you sure" in the page.
- GET /api/agents crashed (BotConfig has no display_name). Nothing on screen uses it today: the picker conference.js fills is not on the page.
- GET /api/story/beats was always empty: the host read STORY_BEATS; the story bible calls it STORY_ARC (18 beats).

Correction: I had said the story, character, Pete and personal-memory route groups were not hooked up. They are (main.py step 7h). My search was faulty.

Seen, not changed:
- /api/story/* answers without sign-in. The normal launcher listens only on the same computer. Owner's call.
- The recording pipeline keeps a second marker and event list that nothing feeds, so its summary/EDL show no markers. The take's own record does hold them.
- thinking_context is registered but never starts; main.py says RoomConductor drives rooms now.

Not tested: Windows, a real camera, a phone.

## Lighting (December 14)

Before: the server could apply a lighting preset, but no page sent one; the 3D stage and Launch log listened for "lighting_update", which nothing sends; a timeline lighting cue changed the server's state and told no page.
Wired: Apply to studio on the Lighting Explorer (preset, mix, hand-changed settings); the 3D stage reads /api/lighting/active and relights; timeline cues are broadcast.
Engine fixes found on the way: whole numbers (Kelvin, angles) snapped instead of blending; a fade still running overwrote an instant preset.
Not wired: static/pubcast_lighting_engine.js. It is a second, browser-side copy of the engine with shaders for a layered sprite renderer that no page has, and modules/lighting_engine.py already does the job it duplicates. Kept as it is.
Seen, not changed: stage.html receives lighting_preset and marks the page, but no style uses the mark. modules/unity_bridge.py still expects "lighting_update".

## Typewriter store and unheard messages (December 14)

modules/documents.py (Drafts/Scripts/Notes/Inbox/Sent store): not wired. No screen uses it, 2i saves writing as its own .2i files, and typewriter_console.html is a sound and hotspot demo with no text entry. A second store would be a duplicate.
Compared every message name the pages wait for with what is sent.
- control_room.html waited for "director_cut"; the server sends "camera_cut" and "camera_switch". Fixed. (The page also polls, so it was catching up a moment later.)
Left, each with no working place today: mood_change on the stage pages (they expect warm/tense/cool moods; the server's avatar moods are different words, so joining them would only force "neutral"); surface_created/deleted in editor_ui.js (the #surface-list it fills is on no page); performance_profile_changed (only an internal executor changes the profile); static/avatar_glow.js (no page loads it).
