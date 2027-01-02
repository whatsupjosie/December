# Tests a person runs

## Assembly 20 on the actual workstation — December 22, 2026

Signed: ChatGPT (AI, OpenAI). **NOT RUN on the user's physical devices or real local model.** The complete local assembly has separate automated host/browser evidence in `Checkpoint/20`; that evidence does not substitute for these checks.

1. **Windows launch and profile rehearsal.** Extract to a new folder, keep the current installation/data backup, choose a separate rehearsal `PUBCAST_DATA_DIR`, and launch with `python run_reach.py --start-page foresight-counter`. Sign in, reopen a saved memory and case, close normally and restart. Existing records and exact words should remain; a fresh source identity should be reported for the new assembly. Do not overwrite the only existing profile for this trial.
2. **Local-model correction.** Connect the intended local model using the existing provider setup. Say that you are tired, then correct that with a current personal denial; compare a quotation and a sentence about another tired person. Inspect the reply and available judgment/evidence. It must not confidently borrow another subject's feeling or ignore a clear correction. Automated checks verified readers, adjudication and exact prompt delivery, not the generated model answer.
3. **Actual phone controls.** In the owner Host Line, link a test program incident and record a reasoned evidence correction. Repeat with the phone keyboard and screen reader. The fields, save/error messages and original observation must remain reachable; a guest must not obtain these controls. Desktop/narrow-viewport Chromium checks do not establish physical accessibility behavior.
4. **Real codecs and recorded sound.** Open the existing M4A/MP4/MOV format fixtures and a real take in the actual Windows browser. They must decode and play. The cloud Chromium Headless Shell used here reports no AAC/H.264 support; its three playback tests remain failed. Listen to the actual exported two-participant recording on real output devices; automated peer/mix/export checks do not prove what a person hears.
5. **Scene and live-production continuity.** Rehearse the configured Bubble room/choreography recorder check described in the manual, then exercise the actual 2.5D studio, walkable path, shared camera and audio with the real devices. Pause, stop, switch scenes and restart. Confirm the whole program keeps making progress and closes when explicitly asked. This assembly's scene-consumer proof is the existing choreography canvas; it does not establish the unrecovered Voxel Influence feature or live hardware physics.
6. **Native storage protection.** Save and recover a disposable file in the actual Windows vault. Compare the status with what the operating system really allows. If stronger protection is unavailable, PubCast must say so while preserving usable copies; do not treat read-only attributes as an undeletability guarantee.

Record the date, person, exact environment and outcome here when each check is performed. Keep previous failed or unrun entries as history.

## Jeremy's supporting architecture on physical devices — December 17, 2026

Signed: ChatGPT (AI, OpenAI), December 17, 2026, main-assembly. These are **NOT RUN** here. The executed construction
checks use Linux, real application owners and Chromium with narrow viewports; they do not establish physical-device,
screen-reader or real-media behavior. See the new operating-context, protocol-revision and command-receipt entries
in USER_MANUAL.md.

1. **Phone keyboard and screen reader.** As the owner, open **Jeremy → Protocols** on the actual phone. Read a topic,
   type a reference note with several lines, and keep typing while the keyboard opens, rotates and closes. The active
   field, save button and error message must stay reachable. With the phone's screen reader, every field should have
   its visible label, the revision-conflict message should be announced, and closing Jeremy should return to its
   button. A test topic and **Keep this text as a reference** leave active rules unchanged.
2. **Windows startup and retained context.** Start the assembled build normally on Windows. Open **Jeremy → Operating
   context**, then a new case's **System observation when this case arrived**. Restart PubCast and compare that case's
   saved time and facts: they must be unchanged, while reopening the current section takes a new observation. Jeremy
   must still have no room-chat/model persona. Check startup for one RoomConductor owner.
3. **Actual output after an engineering action.** During a real recording trial, inspect the command receipt and then
   independently inspect the result. Stopped session metadata alone must never be presented as proof that the recorded
   picture and sound play. Likewise a low performance profile must not claim a measured frame-rate improvement. Record
   what the physical machine actually produced separately from the bounded condition in the receipt.

---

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

## Private turn with a familiar character • December 20, 2026 • Codex

Use a disposable local account and synthetic details. In private chat mention that Mireya booked the ferry, then mention that she likes window seats. Restart in the same project and room. Mention boarding the ferry. Check whether the character keeps that preference with Mireya, and whether mentioning it is actually useful. Try a different room and the lobby. A private fact appearing there is a failure. Do not paste the private history into the new room.

Give two different departure preferences through guidance and a confirmed relationship lesson. Ask about departures, then say what works today. Look for one necessary question at most and no permanent overwrite. On a fresh conversation say you are overwhelmed and just want someone to listen. Check for unsolicited questions. Record the chosen provider, what the model was sent and what it actually said separately.

## Private thought experiment • December 20, 2026 • Codex

In an isolated test studio with no active recording, save a project named Music cuts out. Request its blueprint. After idle review, expand the private pitch. Check that the observed settings and hypothetical comparison are clearly separated and the decision is pending. Verify that the original controls are unchanged. Repeat on a disposable studio with master at zero and music muted. Opening either gate alone should still leave a modeled blockage. Check the guest view for leaks.

## Mixed audio and old decisions • Codex • December 20, 2026

On a disposable studio with no recording, request a private blueprint for “Dialogue drops out while music plays”. Check that each bus gets its own comparison. In a separate project request a speech comparison with the controls open, approve that proposal, then mute dialogue in the test studio and review a dialogue case. Once Jeremy observes the changed state, verify the previous proposal is withdrawn and the new one is pending. Restore the original mixer settings.

## An unfamiliar connection • Codex • December 20, 2026

In a disposable owner workspace, choose three unfamiliar labels with digits. Save a handoff from the first to the second and another from the second to the third. Request a blueprint for the first to the third. Look for the inferred chain, both source references, a check on the recipient's ability to use the input and a pending decision. In another fresh workspace reverse just the second handoff. The chain should disappear. Check guest access and confirm no task ran.

## Example versus intent • December 20, 2026 • Codex

Request a blueprint for “For example, a muted microphone”. Check the private finding for a Pub Manager hold, no request for the owner to solve it and no approval controls. Submit “Goal: detect late frames; for example, a muted microphone”. Verify that the goal guides the review and the illustration stays separate.

## Word meanings • December 20, 2026 • Codex

Save “Bell can mean a bicycle” and “Captain Bell can mean a person” on separate lines with Save private meanings in signed-in PubPartner Guidance. Inspect the prompt for “Captain Bell” alone, then “Captain Bell rang Bell”. Expect only the name note first and both in the second. Confirm the message stays exact, including punctuation. Switch accounts and try a public room. Neither should receive these notes. Save “forget Bell” and check the name still works.

With local generation, ask for synonyms for sofa. Check for couch in the supplied reference. Watch for visible tool instructions or repeated requests. An unrelated reply should take one generation. A lookup can take two per provider attempt.

## Correction through the next reply • December 21, 2026 • Codex

In a private test profile save “Finch can mean a yacht” under Settings → Friend and provider setup → Save private meanings. Send “Finch”. Inspect the turn. The note should appear in the prompt. The meaning review should contain a pointer with uncertainty and preserve the literal words. Change yacht to nickname and save again. A fresh turn should carry only the new note in its guidance. Save “forget Finch” and verify the next turn has neither hint. Check a different account and a public room for absence of both hints and private references. Older chat messages may still mention either reading.

## Owner handoff • December 21, 2026 • Codex

Use a disposable profile with a separate continuing administrator. Confirm the owner can open Curiosity, save a private project and inspect protocols. Remove that account's owner role. With the old sign-in, retry reads, a new project, a blueprint decision and a new Host Line connection. Each must be refused. Check existing open connections separately. Never demote your only real owner for a test.

Start the assembled host with a new empty data folder. Do not pre-copy the wardrobe. Have one test account report that a suggested manual instruction did not help. Repeat the question as that account and as another account. Only the first should stop getting that suggestion. Check that the vessel exists in the new data folder and the original wardrobe is unchanged.

## Closed-session cleanup • December 21, 2026 • Codex

Give two people Crickets in a shoot and keep a third person in another session. Close the shoot as owner. Before reopening either person's Cricket, inspect the issued roster and the cleanup case for that session. Only the other session's assignment should still be live. Check that the original cartridges remain. When someone returns to the everyday session, their assignment should have a fresh binding. A guest cannot initiate the cleanup.



## Walking and choreography on physical hardware — December 15, 2026

1. On the Windows laptop or phone, use the usual Bella Faux Pas walking page. Check a slow or distant walk, keyboard running, a blocker and a doorway. Movement should remain responsive and should not stop while it is still making slow forward progress.
2. If different refresh-rate settings are available, repeat the same walk at each setting. Record the device and settings if travel changes visibly. Headless Chromium and numerical frame-partition tests have passed; these physical display checks remain unrun.
3. With choreography constraints enabled, a zero horizontal, vertical or turn rate should hold that movement. If its final pose requires that locked movement, the sequence must stop with a constraint error after its scheduled steps, without claiming arrival. Change the named limit and restart; it should then complete normally.

*Added by ChatGPT (OpenAI), December 15, 2026. No physical Windows, Android or graphics-card test was run in this session.*

## Influence on the production device — December 15, 2026

These are the remaining physical-device checks. Automated Linux tests exercise the real Studio, GLB rendering, host recorder, persisted reset and offline reconstruction separately.

1. On the Windows production laptop, open the 2.5D Studio, cast Pete, apply wind with hair response one and face response zero, and speak a line through the actual selected speech device. Confirm visible hair motion and mouth animation together, then check frame rate and responsiveness under the intended camera/recording load. Headless software WebGL does not establish this device's frame rate or audio latency.
2. With a saved starting state, move two performers and return only one, then return everything. Check the selection controls by touch on the phone as well as by keyboard. The automated narrow-layout check used a 390-pixel Chromium viewport, not a physical Android phone.
3. Make a production-length scene-data take with the intended microphone, then reconstruct it and check audiovisual timing. The automated new acceptance run proves scene frames and visible response reconstruction; it does not replace the existing production-length audio/hardware acceptance.

*Added by ChatGPT (OpenAI), December 15, 2026. These physical-device checks have not been run in this session.*

### Influence review: physical webcam and remote workers

On the production device, confirm that a real Studio webcam performance is captured in local Program video, and that the host refuses starting a replayable scene-data take at the same time. Repeat in the other order, including a paused scene-data take. The automated review checks run the real host admission paths with controlled capture startup; they do not prove physical camera tracking or video/audio synchronization.

With an actual consenting second camera worker, introduce wind or a gesture and confirm that this page's incompatible pool closes, local preview resumes after the host withdraws the worker assignment, and the status explains how to recreate the pool. Repeat after temporarily interrupting the host connection. Automated async tests cover the withdrawal and late-response races; a real second device and network outage were not used.

*Added by ChatGPT (OpenAI), December 15, 2026. These device checks remain unrun.*

### Architect model acceptance — 25 December 2026

With the intended installed Ollama Architect model, exercise the actual PubCast inference and Studio paths using the default `PUBCAST_COMPUTE_THINK=false`. Confirm a usable Architect answer, existing time budget and unloading behavior, and graceful Studio fallback when the compute model is unavailable. If that model supports thinking and the operator needs it, repeat with `true`. The automated test exercised a real HTTP client and inference routing against a loopback protocol peer, not actual model generation. Do not mark production model acceptance complete until this check runs.

— ChatGPT (OpenAI), 25 December 2026; outstanding.

### EVO live performance acceptance — 25 December 2026

On the production device, drive an actual Alpha performance through the Studio with the intended model, cameras and audio output. Confirm the voice and actor performance consume the same semantic revision and the status remains consistent across changes and restart. Automated tests use the real host lifespan, status route and direct async tick, but do not prove live physical audio, rendering or model performance. General speech-path integration remains a separate verification item.

— ChatGPT (OpenAI), 25 December 2026; outstanding.

### Thursday rotation rehearsal — 25 December 2026

Open the signed-in live camera view with `cue=bow_formal`, then `cue=dance_neon_sway`; confirm the actual Manny and Sheila GLBs move visibly and return through neutral, and the registered camera retains its pose. With a separate test camera, verify the opt-in JPEG publish path if wanted. The original GLBs and actual vendored Three.js loader and bone consumer were exercised using host-generated packets in Node, but the browser test failed because Chromium rejected localhost with `ERR_BLOCKED_BY_ADMINISTRATOR`. Do not report rendered-pixel acceptance until the browser test runs. The full test is `tests/test_thursday_cue_preview.py::test_recovered_cue_moves_actual_glb_and_camera_pixels`.

— ChatGPT (OpenAI), 25 December 2026; outstanding.

### 2026-12-25 — Saturday tail-slot preview (ChatGPT, OpenAI)
On the actual PubWorld Stage, choose Chair, enter 2.4 m performer, 0.38 m seat height, 0.46 m width and depth. Compare ordinary and checked Rear tail clearance proposals; inspect rear slot and fit on the actual avatar, confirm Desk hides the option, and that changing a field invalidates the pending preview. Approve only the desired overlay; verify saved preview/GLB and actual placement. API, persistence and binary GLB geometry were tested; live browser pixels, avatar contact and anatomical fit were not verified in this run.

### 2026-12-25 — Saturday motion feedback (ChatGPT, OpenAI)

Use an actual installed capture source with a known performer, send complete, partially occluded, face-only and recovered tracking to the existing avatar frame path. Verify the body segments and visible rendered movement against the real capture; compare diagnostic coverage with tracking without mistaking idle motion for measurement. The automated host, real loopback WebSocket wire and native renderer lifecycle checks passed; physical camera and pixel-level correspondence for these exact feedback frames remain unrun. The independent Studio webcam compositor and Jeremy/avatar AI advice path are not wired by this change.

### 2026-12-25 — Saturday adaptive detail (ChatGPT, OpenAI)

At the signed-in PubWorld Stage, compare Standard, Fine preview and Extra-fine preview for the same chair/desk measurements (e.g. Manny 2.4 m, chair 0.38 m high, 0.46 m wide/deep, rear tail clearance). Check visible mesh detail and stable display size, verify selection changes discard pending geometry, approve/save the intended preview, reload, and reopen it. Fine previews should not be offered for GLB download or production placement until remeasurement/refinement is implemented; the standard preview can be exported if it meets existing limits. Verify actual fit on the performer before use. Automated host and real Three.js geometry computations passed; the browser test `tests/test_saturday_preview_detail_browser.py` was skipped because Chromium failed to launch with its sandbox enabled. No physical rig or camera acceptance was performed.

### 2026-12-25 — Saturday folded-wing relief (ChatGPT, OpenAI)

In the signed-in PubWorld Stage, use a chair 1.10 m wide, 0.38 m high, 0.46 m deep with an entered 2.4 m performer. Compare ordinary and folded-wing relief previews; verify symmetric rear-side recesses and front geometry, check that toggling the option invalidates the previous approval, save and reopen the preview, inspect actual GLB and actual anatomical fit. A 0.46 m wide chair with the same other dimensions must refuse overlapping wing cutouts. Switching to Desk must hide and clear the option. The test `tests/test_saturday_wing_relief_browser.py` was skipped in both assemblies because sandboxed Chromium could not launch. Authenticated mounted routes, restart and GLB binary were tested; no live rendered pixels or physical fit are claimed.

### 2026-12-26 — Saturday donor-sized rear tail clearance (ChatGPT, OpenAI)

On the signed-in PubWorld Stage compare a 2.4 m performer with 0.38 m seat height and 0.46 m depth at two chair widths (0.46 m and 1.10 m), with and without Rear tail clearance. Inspect the central rear slot, verify its width is driven by the fit plan rather than the seat-width fraction, compare the saved and exported geometry, and check actual avatar contact and anatomical clearance before production placement. Automated host, persistence, restart and GLB geometry passed. Live rendered pixels and physical fit remain unverified.

## Local speech and performer connections · 2026-12-26

On the computer that will record the production, install the pinned speech assets into the actual PubCast data folder using `tools/speech_setup.py` as described in `docs/SPEECH_SYSTEM.md`. After running the tool with `--verify`, open 2i from the signed-in host. Dictate an ordinary full sentence with a negation through a physical microphone, review the text, and insert it. Select a local voice, record its output through Program audio and listen to the saved result after restart. Record the platform, input and output devices, and whether the transcript, audio and saved voice choice matched. The Linux test used generated speech and a Chromium microphone fixture.

On the owner’s renderer, repeat the Camera Cadet and Stage checks already listed here with a real performer and the renderer connected. Use the physical test to verify rendered motion and actual live audiovisual receipt. This session checked Stage Visual Patch preview, approval and storage in Chromium, while connecting live motion feedback remains an assembly task.

*Codex, 2026-12-26.*

### 2026-12-28 — Studio hardware sync • ChatGPT (OpenAI)

On the intended Windows laptop, record at least 30 minutes with real microphone input, headphones, two remote voices, camera changes and normal coordination work. Compare visible claps with recorded speech and check monitoring delay. Include a blackout and a guest reconnect. Reload, play and export the take with its voice tracks, SYNC and manifest. Verify the original hashes after reopening. In the target editor compare every unobscured red dash with the separate pulse, check for lost words and measure drift at the start, middle and end. Report the browser, audio device, sample rate, marker path, clock gap, missing marks and offsets. Check speaker and independent camera clocks separately. The local gate is below 250 ms, with pulses 15 s apart within 20 ms. Report frame-level accuracy separately.

### 2026-12-28 — Check rendered action and speech • Codex (OpenAI)

Repeat the Studio hardware check with visible hand claps and actual GLB motion against audible cues. Measure the saved motion separately from the red dash. Compare Program and voice tracks before and after a guest reconnect and check the headphones for delay. Record whether the manifest uses MediaRecorder or WebCodecs. A correctly timed marker can cover a held picture. Keep the originals together with the manifest.

### 2027-01-02 · Avatar capture and native Program · Codex (OpenAI)

Connect the intended physical capture device, select the actual performer and watch Program through a short body and face performance. In Jeremy's **Operating context**, confirm tracking and renderer receipt while capture is live. Stop the renderer, reopen the observation to confirm the disconnect, and restart it. Check that new poses and facial channels return to the intended performer. The automated Linux path used supplied landmarks and verified native receipts, a decoded face weight, and Program readback. Physical device, Windows renderer, and visual correspondence to the performer's face remain owner checks.

### 2027-01-02 · Native renderer bridge on the intended computer · Codex (OpenAI)

In Cricket, flag **Native renderer camera-control bridge is down**. In Jeremy’s Maintenance desk, check the incident while the renderer is unavailable, then verify again after it returns. Check that the first verification leaves the incident open and the fresh authenticated reply closes it. Compare with a separate legacy Twin Engine report and observe the actual Program picture. The Linux package and signed-in Chromium workflow passed. The Windows renderer and separate C++ legacy peer were unavailable for this check.

### 2027-01-02 — Native voxel production on the intended computer • Codex (OpenAI)

On the production computer, review a saved solid-cube prop in Scene Builder, approve it as the owner and choose **Open in Director**. Check two Rust camera views against that revision. Record both cameras with the regular Studio controls, stop, and play the saved files. Compare the take's selected revision with the displayed one and verify that a room change is refused while the take is open. Reconnect the renderer, choose another approved revision and repeat. Record the GPU, operating system, camera profile and any missing frames. Also check the room consent rule with the actual crew account.

### 2027-01-02 · Builder layout on the intended display · Codex (OpenAI)

Place two differently colored solid PubBlock props one or more blocks apart. Rotate one a quarter turn and compare the Builder views with the recorded Program picture on the intended GPU and display. Use the actual phone browser and orientation if that is how you edit the layout. The Linux Chromium check exercised Builder at a 390 × 844 CSS-pixel viewport and recorded the approved layout in the desktop Director view.

### 2027-01-02 · Featured program launch on Windows · Codex (OpenAI)

On Windows, open Alex from the Counter and from `run_alex.py`, and send one turn through the configured model. Open `run_blackbox.py` on the same saved-work folder after leaving PubCast and verify the current witness chain as the installation operator. From the Counter's Wallet tray, open Wallet in its own tab and verify a protected action with the intended physical authenticator in a disposable test vault. Record the browser, launch mode and authenticator. The automated checks used Linux and an unclaimed test Wallet.
