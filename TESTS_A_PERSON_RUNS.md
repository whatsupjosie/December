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
