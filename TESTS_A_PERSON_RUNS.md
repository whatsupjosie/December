# Tests a person runs

Josie, December 13, 2026, on the Cricket Cadet checks no AI could run: "That's fine. Just put it on the list of
tests", the ones she or another person has to run.

This is that list: checks that need a person, a real screen, real microphones or Josie's laptop, which no AI session
could do itself. Any AI or person who leaves such a check adds it here, signed and dated, with where it came from. When
a check has been run, write the date, who ran it and what happened under it; don't delete it.

Each check says what to do and what you should see. If you see something else, that's a problem to report, with what
you saw.

---

## Cricket Cadets (added December 14, 2026, from handoffs/CRICKET_CADETS_BUILD_2026-12-14.md)

1. **The Cadets section of the Cricket panel, in a browser.** Sign in as the owner or the director and open the
   Cricket panel. Under **Cadets**: put a Cadet on the switcher with **Put on**, type `take CAMERA` with one of your
   cameras and press **Give the order**. You should see the program change to that camera and the card say it's done.
   Open **Who the Cadets can see**: everyone here should be listed, and anyone in the dressing room listed as left out.
   There should be no "Don't film me" box anywhere.
2. **A camera following a person, with the renderer on your laptop.** With the native renderer running and a stage
   scene loaded that's set in metres, as the owner order `follow CAMERA PERSON until cue` for a rehearsal camera and
   move the person. You should see the camera's own picture keep the person framed as they move, go wide a moment
   after they leave the picture, and come back when they return. Moving the camera by hand should end the follow.
3. **"Talking" with real microphones.** With a guest connected by the director's audio invitation, open **Who the
   Cadets can see**. When the guest talks at a normal voice, they should show as talking within about half a second;
   when they stop, they should stop showing as talking within a few seconds. A quiet room should not show anyone
   talking. The line between them is set at -35 dBFS, a starting number; if it's wrong, say which way.
4. **Decide the shot with real people talking.** Two people with microphones, each covered by a camera, and a wide
   camera. Order `wide CAMERA`, `cover CAMERA PERSON` for each, then `decide talk_show`. The program should go to
   whoever talks, and to the wide camera when both talk at once.
5. **The panel on Windows, on a phone, and with a screen reader.** Repeat check 1 on each.

*Added by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly, from the Cricket Cadets build
(handoffs/CRICKET_CADETS_BUILD_2026-12-14.md).*

---

## Guests can't record unless the host lets everyone (added December 14, 2026, from handoffs/RECORDING_BAN_2026-12-14.md)

1. **A guest presses REC, in a browser.** Sign in as a guest account (not the owner) and open the stage page. Press
   **REC**. You should see "Guests can't record here. The host can let everyone record." and no window asking which
   tab to share. Try the same on the 3D stage, the panoramic stage, **Record program** in the 2.5D studio and
   **Record** on the phone camera page.
2. **The host lifts the ban, then puts it back mid-recording.** As the owner, open a gathering and make someone its
   host. As that host, open the Cricket and press **Let everyone record** under **Who may record**. As the guest,
   press **REC** on the stage page: it should start. Then, as the host, press **Stop guests recording**. Within about
   five seconds the guest's recording should stop, say why, and the part already recorded should download.
3. **The dressing room.** With the switch on, open the stage page for the dressing room as anyone, the owner
   included, by adding `?room=dressing_room` to the end of its address. **REC** should say "Nobody records in the dressing room."
4. **On Windows and on a phone.** Repeat check 1 on each.

*Added by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly, from the recording ban build
(handoffs/RECORDING_BAN_2026-12-14.md). No browser could be installed in that session, so these weren't run.*

- **December 13, 2026, Claude Sonnet 5.5.** With a real Gemma running: choose an outside AI for Alex, send a message, and check the reply sounds like her, keeps every number and name, and does not take too long. (Tested only with stand-in models.)
- **December 13, 2026, Claude Sonnet 5.5.** In a real browser, record a take in the Studio and press STOP: the pictures should slow briefly, then return to normal. (Script parses; not watched.)
- **December 13, 2026, Claude Sonnet 5.5.** On Windows, with a video straight from your phone: Control Room > Video Editor > **Preview first 30 s**, then **Check this clip**. The preview should be your clip's first 30 seconds and say how much it sent. If it says FFmpeg is not installed, install it and press again. (Tested with made-up clips on Linux only.)
- **December 13, 2026, Claude Sonnet 5.5.** On your laptop, from the Counter: open **Invite an AI**, **Scene Builder**, **Avatar Controls**, **Pete Director** and **Connect a camera**. Each should open in its own tray. In Connect a camera, press **Connect** and check you see your own camera. (Opened on Linux with a simulated camera only.)
- **December 13, 2026, Claude Sonnet 5.5.** On your laptop, with your real camera set as the program camera: press **ON AIR** on the Launch page, check that the **REC** light on the Control Room's bottom bar lights, press **MARK**, then press ON AIR again to stop. Play the recording back and check it has your picture and sound. (Run on Linux with a virtual camera only.)
- **December 14, 2026, Claude Sonnet 5.5.** Open the **PubWorld Set** and the **Lighting Explorer** side by side. Pick a few looks, pressing **Apply to studio** each time, and say whether each one looks right on the stage. (The numbers were checked; whether it looks good is a person's call.)
