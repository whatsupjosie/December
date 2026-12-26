# Tests a person runs

Josie, December 13, 2026, on the Cricket Cadet checks no AI could run: "That's fine. Just put it on the list of
tests", the ones she or another person has to run.

This is that list: checks that need a person, a real screen, real microphones or Josie's laptop, which no AI session
could do itself. Any AI or person who leaves such a check adds it here, signed and dated, with where it came from. When
a check has been run, write the date, who ran it and what happened under it; don't delete it.

Each check says what to do and what you should see. If you see something else, that's a problem to report, with what
you saw.

---

## e-Pete when the renderer is not running (added December 15, 2026, from handoffs/EPETE_RENDERER_RESTART_LOOP_2026-12-15.md)

Signed: Claude (AI, Anthropic), December 15, 2026. No AI could run these: they need Windows and your laptop.

1. **It stays quiet on your laptop with the renderer off.** In PowerShell type `$env:PUBCAST_ENABLE_RUST_CAMERA_CONTROL = "0"`,
   then start PubCast from that same window. The black window should show two red e-PETE lines, the second saying the renderer is
   turned off and that it stopped trying, and then no more red e-PETE lines. Task Manager should show PubCast's Python
   using little CPU once it has started.
2. **Jeremy hears once.** As the owner, open **Jeremy → Cases**. There should be one "twin engine health" item from
   E-Pete, not one per minute.
3. **With the renderer on, nothing changes.** Close PubCast, open a new PowerShell window and start PubCast the usual
   way. If the renderer draws on your laptop, there should be no "twin engine emergency" line at all.

---

## The recording rebuild draws a real take on your laptop (added December 15, 2026, from handoffs/RECORDING_REBUILD_BROWSER_2026-12-15.md)

No AI could run this: the cloud machines have no browser, so the rebuild has not drawn a picture since December 7.

1. **It finds Edge.** In PowerShell, in the PubCast folder, run:
   `python -c "from modules.reconstruction import find_browser; print(find_browser())"`
   You should see `'available': True` and `'source': 'Microsoft Edge (installed with Windows)'`. If it says
   `'available': False`, copy the line to Claude.
2. **It draws a take.** In the same folder run the whole automatic test (several minutes; it needs FFmpeg, pytest and
   Playwright): `python -m pytest -q tests\test_reconstruction_e2e.py`. You should see `15 passed`. If it says
   `skipped`, the line after it says why (for example, Windows may not allow its network test sound); copy it to Claude.
3. **A main-camera take lands its cuts on time on your laptop.** Record a main-camera take with two cameras, cut
   between them a few times, and stop it. Play `program.webm` from the take's folder: each camera should come on at
   the moment you cut to it, not about a second later. On a cloud machine this held every time, except when the
   computer was made very busy on purpose (eight busy programs on four processor cores); then one camera's stretch
   came on about a second late. PubCast and the studio running at once on your laptop is the real test of that.

---

## Backup restore, sign-in and playback; PubPartner's connection screen (added December 15, 2026, from handoffs/BACKUP_PUBWORLD_PUBPARTNER_CHECKS_2026-12-15.md)

These need a real browser. The cloud machine that checked them on December 15 had none, so everything before the
browser step was checked there and these were not.

1. **A restored PubCast signs in and plays a recording in the browser.** Make a backup and restore it into a new folder
   as **Backing up and restoring PubCast's data** in USER_MANUAL.md says, start PubCast on the restored folder, and sign
   in on the sign-in page with your usual password. Your 2i manuscripts should be on the shelf and open as they were.
   Open **Gallery**, click a recording you made before the backup, and press play. It should play with picture and
   sound. The automatic version of this check is `python -m pytest tests/test_data_checkpoint_host_recovery.py -q`.
2. **PubPartner's connection screen.** In PubPartner, open **AI connections**. Pick a provider whose key you already
   saved: its model should fill in by itself and the key box should stay hidden; press **Use connection** and PubPartner
   should use it. With Ollama running and a model in it, pick **Local AI**: the detected model and its address should fill
   in without typing. The automatic version is `python -m pytest tests/test_pubpartner_connections.py -q`; all of it
   should pass, including the four browser tests (connection screen and saved key, cancelled sign-in keeps the retry
   button, choosing a local model, late ChatGPT sign-in doesn't take you away after switching provider).

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*

---

## Jeremy's protocols and the Cases control (added December 15, 2026, from handoffs/JEREMY_PROTOCOLS_AND_CASES_PAGE_2026-12-15.md)

1. **His protocols are there on Windows.** Start PubCast from your usual start file. The black window should show
   "Jeremy's protocols: 8 added, 0 already there" the first time (or "0 added, 8 already there" on a later start), and
   the starting library line should say "Jeremy's protocols": 8, not 0.
2. **They say what the program does.** Read **Jeremy's protocols: the rules he holds** in USER_MANUAL.md and the eight
   protocols in modules/jeremy_protocols.py. Tell Claude any rule that is wrong, missing, or that you would word your
   own way.
3. **Show me finds the Cases.** As the owner, ask your Cricket how to see "Jeremy's intake" and press **Show me** on the
   walking page. With the Jeremy panel closed, the **Jeremy** button should light up; open it, and **Cases** should.
4. **Automatic security points to the right place.** Ask your Cricket about automatic security. Its answer should say
   the cases are on the walking page or the host line, not on the Positions page.
5. **Jeremy answers a rule question.** As a guest who is inside, press **Ask for Jeremy** and write "How long does a day
   ban last?". The answer should come from Jeremy and end with the rule word for word ("It ends by itself after 24
   hours."), with no model running. Write back "that doesn't help". As the owner, **Jeremy → Cases** should now show it.
6. **An appeal still goes to you.** As the guest, press **Help me** and write "I want to appeal my ban". It should go to
   the owner, with no rule answer.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. Added steps 5 and 6, for Jeremy answering rule questions from his protocols.*

---

## Jeremy is not a chat bot (added December 15, 2026, from handoffs/JEREMY_NOT_A_CHAT_BOT_2026-12-15.md)

1. **Jeremy never talks in a room.** On Windows, start PubCast from your usual start file and say "hey Jeremy, are you
   there?" in the studio. Nobody should answer as Jeremy, by text or voice. Pete, RePete and Sir Purfluous should behave
   as they always have.
2. **The start-up lines.** The black window should show "Jeremy's identity is in his vessel (… characters)" and
   "[15b] RoomConductor (Jeremy Cricket) ready". If you still have an old `data\bots\jeremy.json`, it should also show
   "Not loaded as a chat bot: jeremy (jeremy.json)", and the file should still be there afterwards.
3. **Ask for Jeremy still reaches him.** As a guest who is inside, press **Ask for Jeremy** and write "the characters
   keep forgetting what I told them". As the owner, **For Jeremy** should show it as "Asked for Jeremy; Jeremy Cricket's
   reading: …".
4. **No Jeremy in the partner chat page.** Open the partner chat page. Jeremy should not be in its direct-message list.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*

---

## The Cricket and Jeremy working guide in the manual (added December 15, 2026, from handoffs/CRICKET_JEREMY_MANUAL_GUIDE_2026-12-15.md)

1. **The guide reads right to you.** Open USER_MANUAL.md and read **Crickets, the Cricket network and Jeremy: a working
   guide** at the end. Every entry it names in bold should exist, and nothing in it should contradict what you see in
   PubCast. Tell Claude any line that is wrong or unclear.
2. **The start-up lines on Windows.** Start PubCast from your usual start file. The black window should show the five
   lines listed under "Checking that it is all running". Write down any that are missing and what the window says
   instead.
3. **Ask for Jeremy.** As a guest who is inside, press **Ask for Jeremy** and write "the characters keep forgetting what
   I told them". The line under the button should say "Jeremy Cricket passed it to Jeremy." As the owner, **For Jeremy**
   should show it as "Asked for Jeremy; Jeremy Cricket's reading: …", with Jeremy's name capitalised.
4. **Jeremy without Ollama.** Start PubCast with START_GEMMA_WINDOWS.bat and no Ollama running, and say something to
   Jeremy in the studio. The guide says he answers with a canned offline line, because his voice goes to Ollama only.
   Say whether that is what happens.

   *December 15, 2026, Claude Opus 5.5 (AI, Anthropic): this check no longer applies. Jeremy is not a chat bot and has
   no voice, so he should say nothing in the studio at all. Run check 1 of “Jeremy is not a chat bot” instead.*

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*

---

## Jeremy's reasoning chapter (added December 15, 2026, from handoffs/JEREMY_REASONING_CHAPTER_2026-12-15.md)

1. **For Jeremy in a real browser.** Signed in as the owner, have a guest write "the whole studio crashed" in their
   Cricket. Open For Jeremy: the item should end with a line saying what to do now (with nothing known yet, that it is
   passed up to you). Type "muted the guest", press **Didn't work**. The try should say "Undo it first" only if it was
   recorded with a Pub Manager action (the page cannot name one yet, so through the page it won't). Then record a second
   try: it should be accepted.
2. **The undo button.** Through the API, record a failed try with `"action": "mute_user"` on an item, then open For
   Jeremy in a browser. The try should say "Undo it first: unmute_user." with an **It was undone** button. Press it: the
   try should then say "Undone".
3. **Asking which entry.** As a guest, ask your Cricket "How do I open the log?". It should ask whether you mean “The
   Positions and security log page” or “The security log”. Answer "the second one": it should answer from the security
   log entry.
4. **Not offered again.** As a guest, ask "How do I freeze someone?", then write back "that didn't help". Ask the same
   again a little later: your Cricket should not give you "Freezing someone" again. As another guest, ask the same: they
   should get it.
5. **On Windows.** Start PubCast from the Windows launcher and check the start-up log for "Jeremy's starting library"
   and "Each person's case record is kept in Jeremy's vessel".

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*

---

## Jeremy's conductor offers and identity (added December 14, 2026, from handoffs/JEREMY_CONDUCTOR_WIRING_2026-12-14.md)

1. **Jeremy on your real Ollama.** With the Gemma 1B model (`google_gemma-3-1b-it-Q4_K_L:latest`) served, set
   `OLLAMA_HOST` to its address (for example `http://127.0.0.1:11435`) and start PubCast. In the start-up log you should
   see Jeremy's identity vessel loaded. Say something to Jeremy in the studio: he should answer from the local model,
   not with a canned offline line, and sound like his wardrobe (a context broker who asks rather than assumes).
2. **A character invited to share a reflection.** Move one character to Ollama (provider `ollama` and a model you have
   in `data/bots/<name>.json`), restart, and in the studio write a line of more than ten words. Within a minute or so,
   `/api/internal/room-conductor/status` should show a decision about offering that character its reflection, and the
   character should either speak in its own words or decline. If every answer is "failed", the model can't give the
   yes/not yet/no answer the invitation needs: say which model.
3. **A conversation starter.** With that character's memory holding something recent (a worry or a success works
   best), let the studio go quiet for a few minutes. The status page should list a starter offered to it, with the
   reason, and the character's answer.
4. **In a browser, on Windows.** Repeat check 2 with PubCast started from the Windows launcher and the studio open in a
   browser.

*Added by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly, from the Jeremy conductor wiring
(handoffs/JEREMY_CONDUCTOR_WIRING_2026-12-14.md).*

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

---

## The 2i Windows app with the shared sign-in (added December 16, 2026, from handoffs/2I_DESKTOP_APP_SHARED_SIGN_IN_2026-12-16.md)

1. **Build and install it on Windows.** In PowerShell 5, in `tools\desktop-2i`: `npm install`, then `npm run dist`.
   Run `dist\2i-Setup-<version>.exe`. It should install without asking and open 2i.
2. **On its own.** With PubCast closed, open 2i. The window should say "2i" and ask you to sign in (or make your
   account). Use your PubCast name and password. Type a line, save, close the window, open 2i again: the line is
   there.
3. **Inside PubCast.** Start PubCast, then open 2i from the Start menu. The window should say "2i (inside PubCast)"
   and show PubCast's sign-in page. Sign in: you should come back to 2i with the same manuscript, not a blank page.
4. **Offline.** Rename your PubCast folder for a moment and open 2i. It should say "2i (offline, no sign-in)" and
   why. Then, in PowerShell, `Set-Content -Path "$env:APPDATA\2i\pubcast-folder.txt" -Value "<the renamed folder>"`
   and open 2i again: it should be back on its own with sign-in. Put the folder's name back afterwards.
5. **Saving a copy.** In the app, use Save a copy: the Windows Save dialog should open, and the file it writes
   should open again in 2i.
6. **The browser tests on your laptop.** In PowerShell 5, in the PubCast folder: `py -m playwright install chromium`,
   then `py -3 -m pytest tests/test_2i_adversarial_saves.py tests/test_2i_save_freshness_browser.py
   tests/test_2i_format_matrix.py tests/conversation_ownership/test_twoi_chat_exports.py`. They need a browser that
   Claude's cloud machine can't download.
7. **The app check on Windows.** In PowerShell 5, in the PubCast folder, after step 1's `npm install`:
   `py -3 tools\twoi_checks\desktop_app_probe.py`. It should end with 30 passed.

*Added by Claude Opus 5.5 (AI, Anthropic) on December 16, 2026, on main-assembly. Run on Linux only so far.*

---

## Jeremy learns from matters alike to this one (added December 16, 2026, from handoffs/JEREMY_ANALOGY_2026-12-16.md)

1. **See it on the Cases page in a real browser.** Start PubCast on your laptop and sign in as the owner. Open
   **Jeremy → Cases**. If E-Pete has put "twin engine health" there, its **What worked before** line should say where
   its courses came from (the same kind of matter, or similar matters), and a course learned from a similar matter
   should end "learned from ..., NN% alike (...)". It should read cleanly, with nothing cut off.
2. **Speed on your laptop.** In PowerShell 5, in the PubCast folder:
   `py -3 -m pytest tests/test_jeremy_analogy.py tests/test_jeremy_analogy_live.py`. Both should pass. If the live one
   says it was skipped, E-Pete found your twin engine healthy, which is fine.

*Added by Claude Opus 5.5 (AI, Anthropic) on December 16, 2026, on main-assembly. Run on Linux only so far.*

## Local speech and performer connections · 2026-12-26

On the computer that will record the production, install the pinned speech assets into the actual PubCast data folder using `tools/speech_setup.py` as described in `docs/SPEECH_SYSTEM.md`. After running the tool with `--verify`, open 2i from the signed-in host. Dictate an ordinary full sentence with a negation through a physical microphone, review the text, and insert it. Select a local voice, record its output through Program audio and listen to the saved result after restart. Record the platform, input and output devices, and whether the transcript, audio and saved voice choice matched. The Linux test used generated speech and a Chromium microphone fixture.

On the owner’s renderer, repeat the Camera Cadet and Stage checks already listed here with a real performer and the renderer connected. Use the physical test to verify rendered motion and actual live audiovisual receipt. This session checked Stage Visual Patch preview, approval and storage in Chromium, while connecting live motion feedback remains an assembly task.

*Codex, 2026-12-26.*
