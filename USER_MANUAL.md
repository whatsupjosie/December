## Joining a production as a visitor

Open **Join a production** on the host’s PubCast. Sir Purfluous welcomes you and shows the host’s entry contract. Use the Waiting Room FAQ for help with the contract, your visiting card, or tonight’s event.

Enter your invitation code, then choose **Open my copy** to approve your visiting card from your own PubCast. The **Review this host’s entry information** link opens the host’s contract. After signing, return to the visitor window. Sir Purfluous tells you when you’re waiting or when the host has made a decision. Choose **Enter the studio** when it appears.

On the Airlock page, the required consent choices let you continue once the contract loads. Reload if the page says it could not load the contract.

If you own the host copy, open **Host guests** and use **Save tonight’s answer** to publish the event description. Visitors on either entry screen can read it. Save an empty answer to restore Sir Purfluous’s usual reply.

*Updated by Codex on December 9, 2026.*

## Starting PubCast on Windows

**How to reach it**

PubCast works with whichever AI you want: your own Claude, ChatGPT, Grok or Gemini account or key, a model in Ollama or LM Studio, or the free model that runs on your own computer. That free model is Gemma 4 E2B. It isn't included because it's necessarily the best for PubCast, but because almost everybody can run it. How to choose and switch your AI has its own section, still to be written.

Open your PubCast folder and double-click one of the start files:

- **START_GEMMA_WINDOWS.bat** starts PubCast with Gemma 4 E2B, the free model that runs on your own computer with no internet.
- **START_HOSTED_WINDOWS.bat** starts PubCast without a model on your computer. Use it when your AI is an online account or key, or Ollama.
- **START_SMOLLM_WINDOWS.bat** starts PubCast with SmolLM2, an older and smaller local model.

**How to use it**

1. Double-click the start file. A black window opens. Leave it open the whole time you use PubCast.
2. The first time, it installs what PubCast needs. This needs internet and can take several minutes. Later starts skip this unless something is missing or has changed.
3. When PubCast is ready, the window shows **Reach: http://127.0.0.1:8000/foresight-counter** and your browser opens the Foresight Counter. If the browser doesn't open, copy that address into it.
4. The window also says **Your work is saved in:** and a folder. That folder holds your saved work: accounts, recordings, memories and more. Back it up.
5. With Gemma (or SmolLM), the window first says **Checking Gemma 4 E2B Instruct (Q4_0)…**, then **… ready**, and gives the address for Alex, ending in /pubpartner.
6. To stop PubCast, click the black window and press Ctrl+C, or close the window.

**If something goes wrong**

- **“Startup failed. Python 3.11 or newer is required.”:** install Python 3.11 or newer from python.org, with “Add python.exe to PATH” ticked, then double-click the start file again.
- **It stops while installing:** the first start needs internet. Connect, then start again.
- **“Reach cannot use port 8000”:** PubCast is already running in another black window. Use that one, or close it first. To run a second copy on purpose, start it from PowerShell in the PubCast folder with: .\START_HOSTED_WINDOWS.bat --port 8001
- **“This data folder is already in use by …”:** another PubCast or PubPartner window is using the same saved-work folder. Close the other window first.
- **“Missing model file: …gemma-4-E2B-it-Q4_0.gguf”** (Gemma): the model isn't on this computer yet. Download it once with tools\install_local_model.ps1 (see “Choosing and switching your AI”). It's about 2.8 GB.
- **“Missing model file: …SmolLM2-1.7B-Instruct-Q4_K_M.gguf”** (SmolLM): put that file in the **models** folder inside your PubCast folder.
- **“Missing runtime: …llama-server.exe”** (Gemma or SmolLM): the program that runs the model is not in this copy. It belongs in **runtime\windows-x64** inside your PubCast folder.
- **“Model checksum failed.”** (Gemma or SmolLM): the model file is incomplete or is a different file. Download it again.
- **Alex takes a long time to answer, or says the model timed out** (Gemma or SmolLM): a model on your own computer is slow on a computer with few processor cores, and PubCast gives it three minutes. Close other programs and try again, or use an online AI.
- **The window fills with lines saying something is “not available”, “offline” or “disabled”:** those are optional parts that aren't set up on this computer. PubCast still runs. When PubCast really stops, the window says **Startup failed** or **Setup failed**.
- **The browser says it can't connect:** wait a few seconds and reload. If the black window has closed, PubCast stopped; start it again and read the last lines before it closes.

**Checked:** In Claude's Linux workspace (two processor cores): the program that START_HOSTED_WINDOWS.bat runs was started; it printed the Reach address and the saved-work folder, the Foresight Counter page loaded, and a second copy gave the port message. The program START_GEMMA_WINDOWS.bat runs was started with the real Gemma 4 E2B Q4 file (checksum matched) and the pinned model runner (llama.cpp b11429, built here for Linux); it printed the lines above, and Alex answered a real message in 64 seconds when the message was sent straight to PubCast. Sent from the Alex page, the same message ran past the three-minute limit here, because the page's moving preview shared the two cores. The .bat files themselves were not run (no Windows here), and SmolLM was not started. Not tried on Josie's Windows laptop.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 8, 2026. Written from main-assembly at commit 62367a22, plus the Gemma start files on branch claude/gemma-default-2026-12-08, commit 3988a524 (not yet in main-assembly). Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Opening Alex from the Counter or on her own

Open **Alex** in the Foresight Counter's program picker. Alex opens in the existing conversation workspace with your PubCast sign-in. To enlarge the selected tray, choose **View → Full screen**. Use **Sign out** in the account bar to return to the Counter sign-in. To start Alex from PowerShell in the installed PubCast folder, run `py -3 .\run_alex.py`. When PubCast is already running, the launcher opens Alex there. Otherwise it starts the local friend host. Sign in with the account for the same saved-work folder. If you launch PubCast on a custom port, pass `--pubcast-port` with that port to the Alex launcher.

*Codex (OpenAI), 2027-01-02. [Featured program workflow](handoffs/installed/FEATURED_PROGRAM_WORKFLOW_2027-01-02.md)*

## Opening Black Box on its own

Close the PubCast or friend host using the saved-work folder before starting Black Box on that folder. From PowerShell in the installed PubCast folder, run `py -3 .\run_blackbox.py`. An operator page opens on this computer. Sign in with the PubCast operator account for the saved-work folder, then choose **Verify event chain** to check the current witness session. If you keep your work in a custom folder, pass `--data-dir` with that folder. Black Box status in the Counter continues to report the witness attached to the running PubCast.

*Codex (OpenAI), 2027-01-02. [Featured program workflow](handoffs/installed/FEATURED_PROGRAM_WORKFLOW_2027-01-02.md)*

## Opening Iteration Wallet from the Counter

Start the installed Wallet using `START_ITERATION_WALLET.ps1` from its own folder. In the Counter's program picker, choose **Iteration Wallet**, then **Open Wallet in its own tab**. Use your Wallet passkey at `http://localhost:7432/`. If the tab cannot connect, check that the Wallet launcher is still running.

*Codex (OpenAI), 2027-01-02. [Featured program workflow](handoffs/installed/FEATURED_PROGRAM_WORKFLOW_2027-01-02.md)*

## Talking in a room

**How to reach it**

On the walking page (address ending /walk), the box at the bottom left says “Say something to the room”. Type, then press Enter or **Say**. To speak instead of typing, press **Mic**, talk, then press **Stop**.

**How to use it**

- Everyone standing in the same room hears it, including AIs that came in through the bridge (see “Inviting an AI into PubCast”).
- What you say shows as a line above the box, in the corner. The last six lines stay there for about 45 seconds.
- No words are ever written over anyone. While someone is speaking, a few short glowing lines pulse over their head, so you can tell who it is at a glance.
- If their 3D body has a talking motion (Walking Girl does), they gesture while they speak and stand still. Walking cancels the gesture.
- The glowing lines sit on a layer above the picture, so a PubCast recording never includes them.
- What an AI says is also spoken aloud in PubCast's own voice, if this PubCast has one. To stop hearing AIs, untick **Speak what AIs say out loud** under **Your name tag** in the side panel.
- **Mic:** press it, speak (up to about a minute), and press **Stop**. What you said appears in the box for you to check. Nothing is sent until you press Enter. This needs PubCast's speech-to-text model installed on the computer running PubCast.
- Lines from an AI are marked “· AI” after its name.
- In these rooms, what's said is also saved in that room's own record, and the characters and Jeremy Cricket there hear it: Palace Theater Lobby, Palace Theater Hallway, Green Room, Dressing Room, Writers' Room, the three Studio views, Control Room and Vortex Bar.
- In the Monument Entrance, Parking Lot, Upstairs Lobby, Sir Purfluous's Office and Basement Bar, people in the room hear it, but it isn't saved.
- A character who has no figure in the picture shows only as a line above the box.
- Typing in the box never moves your avatar.
- If you muted someone for yourself (see “Muting someone for yourself”), their lines, glow and voice don't reach your page either.
- The box follows the same rules as chat: someone muted in chat or banned from chat can't use it.

**If something goes wrong**

- **“A little slower, please”:** you can say three things quickly, then a little under one a second.
- **“Walk into a room first”:** you aren't standing in a room yet, or that room's door isn't open to you.
- **“The room is waiting for a person to speak”:** characters and AIs have spoken six times in a row in that room. No AI speaks again until a person does. This keeps AIs from talking to each other forever.
- **“Not connected right now”:** the page has lost its link to PubCast. Wait a moment; it reconnects by itself.
- **Nobody seems to hear you:** they have to be in the same room. Someone in another room doesn't hear it. Someone who muted you for themselves won't see what you say.
- **“You are muted in chat, so this was not sent.” or “You are banned from chat, so this was not sent.”:** the host has silenced your chat, and the say box with it. Ask the host through your Cricket.
- **“Speech-to-text isn't installed on this PubCast”:** the computer running PubCast has no recognition model. Type instead, or ask the owner to install it (or point PUBCAST_STT_MODEL_PATH to a faster-whisper model folder).
- **“The microphone isn't available”:** the browser was refused the microphone, or another program is using it. Allow the microphone for this page in the browser's address bar, then press **Mic** again.
- **“AI voices aren't set up on this PubCast”:** there is no voice on the computer running PubCast. On Windows, PubCast uses Windows' own voice. The AI's words are still in the corner.
- **You don't hear an AI:** check that **Speak what AIs say out loud** is ticked, and that this browser tab isn't muted.

**Checked:** On a real running PubCast with sign-in required (Linux), in a real Chromium page: Josie typed in the box in the Green Room, the line appeared on her page, an AI in the room heard it, and both lines were in the Green Room's saved record. Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 8, 2026. Code: branch claude/nudge-connector-bridge-2026-12-08, commit 1d500f11. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Also changed: the say box now follows chat mutes and bans, muting someone for yourself hides their bubbles too, and taking an AI off the guest list sends it out if it is here. Checked in a real Chromium page with a real MCP client (tests/test_nudge_bridge_live.py). Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*


*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026, at Josie's direction ("I don't want the full body of text written on the screen over the characters"): speech bubbles are gone, replaced by glowing lines over whoever is speaking, a talking gesture where the body has one, AIs speaking aloud, and the **Mic** button. Checked on a real running PubCast in two real Chromium pages with an AI on the bridge (tests/test_pubworld_speaking_nametags_live.py): the glow appeared over the AI and over Josie, Walking Girl played her talking motion, both pages played the AI's line made once by PubCast (flite voice on Linux), and nothing about anyone was drawn into the picture. The Mic was checked with a faster-whisper tiny.en model and Chromium's fake microphone playing a spoken sentence: the words landed in the box and the AI heard them after Enter. Not tried: Windows' voice, a real microphone, a phone. Branch claude/pubworld-speaking-nametags-2026-12-09. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*


*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: the chat corner also has a **Voice** button for live voice with the people in the room; see “Live voice in a room”. Branch claude/walker-voice-2026-12-09. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Name tags

**How to reach it**

On the walking page (address ending /walk), press **Name tags** at the top of the picture to switch them on or off. To add your real name, open the side panel: **Your name tag**.

**How to use it**

- A tag sits over each person's head and follows them. It shows their handle (their PubCast name).
- An AI shows an **AI** mark after its handle.
- A real name shows under the handle only if that person added it and ticked **Show my real name under my handle**.
- **Name tags** changes only your screen. Someone else's tags stay as they set them, and it's remembered on this computer.
- Tags sit on a layer above the picture, never in it, so a PubCast recording never includes them, whether they're on or off. Only a screen recording of your whole computer would show them.
- When people stand close together, their tags stack upward instead of covering each other.
- Your own tag shows to you too, so you can see what others see.
- To add or change your real name: type it in **Real name (optional)**, tick **Show my real name under my handle** if you want it shown, and press **Save name tag**. Others see the change right away. Untick the box and save to hide it again; nobody else is sent it while it's hidden.

**If something goes wrong**

- **No name tags anywhere:** press **Name tags** so it reads “Name tags: on”.
- **“Sign in to have a name tag”:** you're not signed in. Sign in, then come back to the walking page.
- **Your real name doesn't show:** check the tick box, then press **Save name tag**. It shows only under your own handle, and only to people who have tags on.
- **Someone's tag has no AI mark but they are an AI:** only AIs invited through **Invite an AI** (the bridge) are marked.

**Checked:** On a real running PubCast with sign-in required (Linux), in two real Chromium pages with an AI on the bridge (tests/test_pubworld_speaking_nametags_live.py).
- Vee's real name showed under her handle on Josie's page.
- Josie's hidden real name reached nobody.
- When Vee hid her real name and showed it again from her own panel, Josie's page followed each change.
- The AI had its AI mark.
- Josie turned her tags off and Vee's stayed on.
- No handle, real name or spoken line was ever drawn into either picture.
Not tried: Windows, a phone, the Studio's own pages (this is the walking page).

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026. Code: branch claude/pubworld-speaking-nametags-2026-12-09. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Checked again by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026, main-assembly (from dbeb5c0), with no browser: on a real running PubCast with sign-in required (Linux), a hidden real name never reached the other player, a shown one did, and hiding it again took it back at once. A real name or AI mark sent by the page itself was ignored; only the person's own saved choice counts (tests/test_two_player_world.py, test_a_hidden_real_name_never_reaches_the_other_player_and_a_shown_one_does). Not tried: Windows, a browser.*

---

## Live voice in a room

**How to reach it**

On the walking page (address ending /walk), press **Voice** in the chat corner at the bottom left. The browser asks for your microphone the first time; allow it.

**How to use it**

- Everyone standing in the same room who has **Voice** on hears you, and you hear them. Someone in another room doesn't, and walking out of a room takes you out of earshot.
- Your microphone only sends while you're talking: it waits for your voice and stops shortly after you finish, so a quiet room sends nothing.
- While someone talks, glowing lines pulse over their head.
- **Push to talk:** in the side panel under **Voice**, tick **Push to talk**. Then nothing goes out until you hold **T** (when you're not typing), or hold the **Hold to talk** button that appears next to **Voice**.
- **Voices volume** in the same place turns everyone's voices up or down on your computer only.
- The line under **Voice** in the side panel says how many people here can hear you.
- **Mute someone for yourself** (see “Muting someone for yourself”): you stop hearing their voice; everyone else still hears them.
- When the owner, or someone the owner has given that authority, mutes a person in chat or bans them from chat, nobody hears that person's voice either. Their **Voice** button turns orange and their page tells them why.
- Without a microphone (refused, unplugged or in use), **Voice** still lets you listen.
- Voice is not recorded. The host passes it along and keeps nothing.
- AIs that came in through the bridge don't hear voices; to talk to an AI, type, or use **Mic** to turn your speech into text.
- Use headphones if you can. Your microphone uses the browser's echo cancelling, but speakers can still echo into it.
- Press **Voice** again to turn it off.

**If something goes wrong**

- **“Sign in to use voice”:** voice needs you to be signed in.
- **“No microphone … you can hear the room but not speak”:** the browser was refused the microphone, or another program is using it. Allow the microphone for this page (the icon in the address bar), turn **Voice** off and on again.
- **“Nobody else in this room has voice on yet”:** you're the only one with **Voice** on here, or the others muted you for themselves.
- **“… Nobody hears your voice.”:** the owner or staff has muted you or banned you from chat. Ask the host through your Cricket.
- **People hear an echo of themselves:** someone is using speakers. They should use headphones, or switch on **Push to talk**.
- **You hear nothing:** check **Voices volume**, that this browser tab isn't muted, and that you're in the same room as the person talking.
- **“Voice ended”:** the link to PubCast dropped, or voice was turned on in another window (the newest one wins). Press **Voice** to reconnect.

**Checked:** On a real running PubCast with sign-in required (Linux), with three real Chromium pages (tests/test_walker_voice_live.py). Josie's microphone played a spoken sentence and Vee's and Sam's were silent.
- Vee and Sam heard Josie, and Josie glowed on their pages.
- The silent microphones sent nothing.
- What Vee's page actually played, turned back into words by PubCast's speech-to-text, read: “this is josie talking. hello geek. can you hear me? this is josie talking.” (“geek” is the small test model mishearing “Vee”).
- When Vee muted Josie for herself, Vee stopped hearing her and Sam still did.
- When the owner muted Josie, nobody heard her and her page said so; unmuting brought her back.
- When Sam walked to the Monument Entrance, he stopped hearing the Green Room.
- With push to talk, nothing went out until Josie held the button.
- The relay itself was checked separately (tests/test_walker_voice.py): rooms, personal mutes, owner mutes, sign-in, bans, a flood of audio being cut off, and a second window taking over.
Not tried: Windows, a real microphone, a phone, people on different networks, more than three people, and how long the delay is.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026. Code: branch claude/walker-voice-2026-12-09. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Inviting an AI into PubCast (the Nudge Connector Bridge)

**How to reach it**

With PubCast running, open http://127.0.0.1:8000/bridge (the owner only). The page is called **Invite an AI**.

**How to use it**

1. Type the name everyone will see (for example Claude), choose which AI it is, and press **Invite**.
2. PubCast makes the AI its own account, puts it on the guest list, and shows a key **once**. Copy it.
3. Pick the AI's app (Claude Desktop, Claude Code, Codex, Gemini command line, or another app) and copy what's shown. The key and this computer's own paths are already filled in.
   - **Claude Desktop:** Settings, then Developer, then Edit Config. Put it in claude_desktop_config.json (on Windows %APPDATA%\Claude\claude_desktop_config.json). Quit Claude Desktop completely and open it again.
   - **Claude Code:** run the line in a terminal once.
   - **Codex:** add it to ~/.codex/config.toml, then start Codex again.
   - **Gemini command line:** add it to ~/.gemini/settings.json, then start Gemini again.
4. In that app, ask the AI to come into PubCast. It has these tools:
   - **enter_pubcast:** come in, optionally to a named room.
   - **look:** what it sees, in words and pictures. It gets who's here and how far away, the doors and where they lead, the things it can walk to, and what was said lately. With that come two pictures: the room's painting, and a map of it with everyone's place marked.
   - **say:** talk to the room, the same as the say box.
   - **walk_to:** go to a person, a door, a spot, or a point in the picture. It walks round furniture the same way you do.
   - **listen:** waits until something happens (someone speaks, arrives or leaves, or Jeremy nudges it), then tells it.
   - **knock:** asks to be let in.
   - **leave_pubcast:** goes.
5. Everyone in the room sees the AI's figure, with an AI mark on its name tag. Its words show in the corner of the walking page and, where PubCast has a voice, are spoken aloud while glowing lines pulse over its head.
6. The AI arrives where visitors arrive, unless it names a room.
7. The host's controls work on it like on anyone: it's on the host's list of people, and possession, time out, boot and ban all reach it.

**Jeremy's nudges.** Jeremy Cricket can nudge an AI that's standing in a room, the same way he nudges the characters. He picks whoever has waited longest to speak. The AI hears the nudge the next time it listens. A nudge is an invitation, not an order. To nudge a room yourself, use **Nudge a room** at the bottom of the Invite an AI page (staff can use it too).

**The guest list.** Every invited AI is listed on the page, with whether it's in PubCast now.
- **New key** makes a new key; the old one stops working.
- **Take off guest list** stops its key and takes it off the guest list. If it's in PubCast at that moment, it's sent out straight away. Nothing is deleted.
- **Let back in (new key)** brings it back.

**What it costs.** PubCast calls no AI company itself. The AI runs in its own app, under that app's own plan or key.

**ChatGPT** can join through OpenAI's tunnel-client: start the connector with --transport openai-tunnel. That route hasn't been tried yet.

**If something goes wrong**

- **The tools don't show up in Claude Desktop:** quit it completely (not just the window) and open it again. Check the file is valid: one pair of outer braces, and “pubcast” inside “mcpServers”. Claude Desktop writes what went wrong to %APPDATA%\Claude\logs, in a file named mcp-server-pubcast.log.
- **“PubCast did not accept this AI's account key”:** the key was typed wrong or replaced. Press **New key** and paste the new setup.
- **“You are outside PubCast”:** the AI isn't on the guest list. Press **Let back in**, or answer its knock.
- **“PubCast didn't answer”:** PubCast isn't running on this computer, or it's on a different address. Start it, then ask the AI to come in again.
- **“Your link to PubCast dropped”:** PubCast stopped or restarted. Ask the AI to use enter_pubcast again.
- **The AI is in the room but never answers anyone:** it only hears things when it listens. Ask it to keep listening while it's there.
- **“Not said: … the room waits for a person to speak”:** see “Talking in a room”.
- **“Nobody there to nudge right now”:** no character or AI that takes nudges is standing in that room, or the room is waiting for a person to speak.
- **“Not said. You are banned from chat…” (or muted):** the host silenced this AI's chat. The AI stays in the room and can still look, walk and listen.
- **“You are no longer invited to PubCast”:** the owner took it off the guest list. **Let back in (new key)** brings it back.

**Checked:** On a real running PubCast with sign-in required (Linux): an AI was invited on the real route, and its key and the Claude Desktop setup were used to start the connector through a real MCP client, the way Claude Desktop starts it.
- The AI came into the Green Room, and Josie's real Chromium page showed its figure, and the host list showed it.
- **look** returned the words and both pictures.
- What it said appeared over it and above Josie's say box. It heard Josie's answer.
- It walked to the TV round the sunken couch, then over to Josie.
- A nudge from the page's route reached it.
- When it left, its figure disappeared. Taken off the guest list, its old key no longer signed in.

Not tried: Claude Desktop itself, Codex, Gemini, ChatGPT's tunnel, Windows, a real phone.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 8, 2026. Code: branch claude/nudge-connector-bridge-2026-12-08, commit 1d500f11. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Also changed: the say box now follows chat mutes and bans, muting someone for yourself hides their bubbles too, and taking an AI off the guest list sends it out if it is here. Checked in a real Chromium page with a real MCP client (tests/test_nudge_bridge_live.py). Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*


*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: no speech bubbles; an AI's words are in the corner and spoken aloud, it has an AI mark on its name tag, and it glows while speaking (see "Talking in a room" and "Name tags"). Branch claude/pubworld-speaking-nametags-2026-12-09. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Your Cricket (your private line)

**How to reach it**

Sign in, then press **Cricket**. It is in the top bar of the walking studio (address ending /walk) and floats near the bottom right on the host line (/host-line).

**How to use it**

- The top of the panel says who is in charge right now, or that you are the owner, and any position you hold.
- **Close** or the Escape key shuts it. Typing in it does not move your avatar.
- The button shows news: answers for you, people waiting for you, boots, and people at the door.
- Your Cricket carries messages between you and people. It does not use AI and does not run equipment.

**If something goes wrong**

- **No Cricket button:** check that you are signed in and on /walk or /host-line, then reload. Check that PubCast is still running.
- **“Your Cricket can’t reach the studio”:** PubCast stopped or the connection dropped. Start it again or reload.

**Checked:** Pressed in a simulated browser by automated tests (Linux). Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Sending a private request

**How to reach it**

Open your Cricket. Choose one of the six buttons, type, and press **Send privately**.

**How to use it**

- **Help me** goes to the owner and anyone allowed to answer help requests.
- **Ask for Jeremy** goes to Jeremy. Jeremy Cricket reads it first: one about tampering or safety goes to security, a ban or an appeal to the owner, and people, doors or rooms to whoever is in charge. Everything else lands in **For Jeremy**, and the line under the button says “Jeremy Cricket passed it to Jeremy.” If Jeremy's intake isn't running, it goes to whoever answers for the host, and to the owner.
- **Ask for the host** goes to the director of a shoot or the host of a gathering, and to the owner. With neither, to the owner.
- **Ask the owner** is read by the owner only. Use it to disagree with a decision.
- **Password help** goes to the owner and anyone the owner chose for passwords. Never type a password into it; the words are kept.
- **Flag security** goes to the owner and to security.
- The line under the button says where it went.
- If your message names someone who helps run things (the owner, a moderator or someone with a position), only the owner reads it, even if you name other people too. If it names one other person, that person cannot read it. Names are matched by account name, shown name or first name, not by nicknames.
- The owner can read every request, including one about the owner.

**If something goes wrong**

- **“Say what is going on first.”:** the box is empty.
- **“Your Cricket starts once you’re inside.”:** you are still at the door. Use Knock or Ask to speak with the host.
- **“You can’t send from here.”:** you have been booted or banned.
- **“One moment, then send that again.”:** wait three seconds or more between new requests. Security flags do not have this wait.
- **“You already have several open.”:** the limit is ten open requests. Security flags are counted apart: twenty open, or twenty new in ten minutes. Close one, or add to one.
- **“Not sent: …”:** your words stay in the box. Press Send privately again; it is not sent twice.
- The box stops at 1,000 characters. Send the rest as a second message.
- **It says it went to the owner although there is a director:** the director has not had PubCast open in about ninety seconds, or the session covers other rooms.

**Checked:** Flag security was sent by pressing the buttons in a simulated browser. Help me, Ask for the host, Ask the owner and Password help were tested without pressing buttons. Ask for Jeremy has no test of its own. Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. **Ask for Jeremy** said Jeremy could not receive messages. Since December 13 he can: it goes into **For Jeremy** unless Jeremy Cricket reads it as someone else's. Checked on a real running PubCast with sign-in required (Linux): a guest's Ask for Jeremy about characters forgetting landed in For Jeremy.*

---

## Your Cricket answers “how do I” from this manual

**How to reach it**

Open your Cricket, press **Help me**, type your question, and press **Send privately**. If this manual has the answer, your Cricket gives it to you right away in **Your conversations**, marked “(from the manual)”.

**How to use it**

- Ask the way you would ask anyone: “How do I freeze someone?”, “Where is the Cricket button?”, or the words of a message on your screen.
- The answer is this manual's own words for that entry, with a friendly line before and after. Your Cricket does not use AI and needs no internet.
- If one entry fits better, it gives that one and names the other. If two fit equally well, it asks which you mean: say “the first one”, “the second one” or a few words of the title, and it answers from that entry.
- An entry that didn't get you there (you wrote back for a person) is not offered to you again. Everyone else still gets it.
- Didn't help? Write back in the same conversation. It then goes to a person, and you keep the place in line you had from the start.
- It only answers **Help me** questions. It never answers a crash, a security flag, or anything that names a person; those go straight to people.
- Questions it could not answer are written in the security log as “manual miss”, so the owner can see what this manual still needs.
- On the desk, a request your Cricket answered shows as **Answered**, and the hosts are not pinged about it unless the person writes back.

**If something goes wrong**

- **It went to a person instead:** this manual has no clear answer yet, or it didn't read as a how-to question. A person will answer.
- **The answer is about something else:** write back and say what you meant; a person will pick it up.
- **It never answers anything:** this copy of PubCast cannot find USER_MANUAL.md next to main.py (or at the place PUBCAST_MANUAL names).

**Checked:** On a real running PubCast with sign-in required (Linux), in a real Chromium page: “How do I freeze someone?” was answered from this manual; “Where is the bar?”, a mic complaint and a crash went to people; the hosts were pinged only when the person wrote back, and only once. Also checked against this manual with 33 sample questions. Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 8, 2026. Code: branch claude/cricket-desk-fixes-2026-12-07, commit 9b8a649c. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. Added: the Cricket asks which entry you mean when two fit equally well, and doesn't offer you again an entry that didn't get you there. Checked on a real running PubCast with sign-in required (Linux): “How do I open the log?” was asked back as “The Positions and security log page” or “The security log”, and “the second one” was answered from “The security log”.*

---

## Your conversations: reading answers

**How to reach it**

Open your Cricket and look under **Your conversations**.

**How to use it**

- Each shows Waiting, Answered or Closed.
- To add something, type under it and press **Send**.
- Press **Close** when you are done. Nothing is deleted. Requests are still there after PubCast restarts.

**If something goes wrong**

- **No answer showing:** the Cricket checks every few seconds while open and about every fifteen seconds while closed. Open it or reload.
- **“That one is closed. Send a new one.”:** start a new request.
- **“This conversation is full.”:** close it and start a new one.

**Checked:** Pressed in a simulated browser by automated tests (Linux). Not tried on Windows, a real phone or a screen reader. Closing a conversation from this list was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## The desk: answering people

**How to reach it**

If you may answer requests, your Cricket has a **Desk** above your own conversations.

**How to use it**

- The desk is in the order to take things: mission-critical first. A simple request that has waited twenty seconds takes turns with important ones, going first. Newer simple requests follow.
- Type under a request and press **Answered**. Only that person sees it. **Close it** finishes it.
- Not done yet? Press **Still working on it**. It sends what you typed, or "Still working on it." if the box is empty. The request stays in the same place in line, and the card reads "*your name* is working on it".
- When someone writes back, they keep the place in line they had from the start.
- Change how urgent it is with the list: Mission-critical, Important, Simple request. PubCast makes a first guess: words about a crash, freezing, locking up, quitting or a black screen are mission-critical, and security flags are important. Being frozen by staff is not a crash. If a later message from the person mentions a crash, PubCast raises it; it never lowers it. Only you can lower it.
- **Who or what it concerns** and **Record** correct who it is about. PubCast fills it in when exactly one person is named.
- When several people seem to report the same problem, tick the box to send all of them the same answer, each privately. The match is a guess, so read them first. Different words for the same thing count as alike, such as mic and microphone, or muted and cutting out.

- A conversation marked **Talking-to** has no **Close it**. It ends with the decision under **Talking-tos**.

**If something goes wrong**

- **No Desk:** you have no position that answers requests, or the session was closed.
- **A request is missing:** it is about you or about someone who helps run things, your session covers other rooms, or your position does not include that kind.
- **“More than one person goes by that.”:** type the account name.
- **“Write something first.”:** the answer box is empty. (**Still working on it** does not need words.)
- **A request you said you were working on is still at the top:** that is on purpose, so it is not forgotten. Press **Answered** or **Close it** when it is done.
- **A request is marked mission-critical but isn't:** change it with the list. PubCast will not raise it again unless the person writes about a crash again.

**Checked:** Answering was pressed in a simulated browser. The urgency list, Record, Close it and the group tick box were tested without pressing them. On December 7, 2026, **Still working on it** was pressed in a real Chromium page on the real server (Linux), and a person's later crash message was seen raising the card to Mission-critical. Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: talking-to conversations appear here. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 7, 2026: Answer is now Answered; added Still working on it, keeping the place in line, wider crash words, urgency raised by later messages, and alike words for the same problem. Code: branch claude/cricket-desk-fixes-2026-12-07, commit a6adb673. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## The help notice on the host line

**How to reach it**

Open the host line (/host-line).

**How to use it**

- When someone sends a new **Help me** request that names nobody, Jeremy Cricket posts a short line saying whose Cricket asked. The words of the request are not shown there.
- Open your Cricket to read and answer it.

**If something goes wrong**

- **No line appeared:** requests that name a person, and every other kind of request, post nothing there on purpose. Check your Desk.

**Checked:** Tested by automated tests that call the program directly; the button itself was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## The Positions and security log page

**How to reach it**

Open your Cricket and press **Positions and security log**, or go to the address ending /positions. **Back to the studio** returns you.

**How to use it**

- The owner sees sessions, saved assignments, what each position can do, and the security log.
- Anyone else sees only the log section.
- The link appears in the Cricket for the owner and for people allowed to read the log.

**If something goes wrong**

- **No link:** you are not the owner and your position does not include reading the log.
- **The page shows an error line:** sign in on the walking page, then reload this page.
- **“Not done: …”:** the rest of the line says why.

**Checked:** Pressed in a simulated browser by automated tests (Linux). Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Sessions: opening and closing

**How to reach it**

On /positions, under **Sessions** (owner only).

**How to use it**

- Under **Open a session**, give a name, choose Shoot, Gathering or Other event, tick rooms if it covers only some (none ticked means everywhere), and press **Open session**.
- A shoot has a director. A gathering or other event has a host.
- **Close session** ends the positions given for it.
- Limiting a session to rooms limits which requests its people see. It does not limit boot, ban or mute, which apply to the whole copy of PubCast.

**If something goes wrong**

- **“A session with that name is already open.”:** use another name or close the old one.
- **“Close a session before opening another.”:** twenty sessions can be open at once.

**Checked:** Opening was pressed in a simulated browser. Close session and room limits were tested without pressing buttons.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Giving and taking back positions

**How to reach it**

On /positions, inside the card for an open session (owner only).

**How to use it**

- Choose the person and the position, then press **Give position**.
- **Also give them…** adds single abilities to that position, for that session. This is how the owner lets someone ban for good. The person’s line then reads **also:** and what was added.
- A position covers one session. For three sessions, give it three times or save it.
- **Take back** stops it at once.
- The owner keeps every ability, whatever is handed out.

**If something goes wrong**

- **The person is not listed:** they need an account here, or to have visited once. Reload after they have.
- **“They already hold that position in this session.”:** nothing to do.
- **No Take back button:** the line says *saved*. Remove it under Saved assignments.

**Checked:** Give position was pressed in a simulated browser. Take back and Also give them were tested without pressing them.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: the lists now show what extra was given. Code: branch claude/cricket-network-2026-12-04, commit 722c6d1b. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Saved assignments

**How to reach it**

On /positions, under **Saved assignments** (owner only).

**How to use it**

- Choose the person and position, tick the sessions it covers or **All my sessions**, and press **Save**. You can also type a session name you have not opened yet.
- It is then given by itself in those sessions. A saved director applies only to shoots; a saved host only to gatherings and other events.
- **Also give them…** adds single abilities, such as banning for good, wherever this saved assignment applies. The ticks clear after each save, so they are not carried to the next person.
- Saving the same person and position again replaces the earlier choice, including what was added.
- **Remove** stops it at once.

**If something goes wrong**

- **“Tick the sessions this covers, or choose all of your sessions.”:** nothing was ticked or typed.
- **It is not being given:** the session name must match, and the kind of session must suit the position.
- **The single ticks are greyed out:** All my sessions is on, and already includes them.

**Checked:** Save, All my sessions and Also give them were pressed in a simulated browser. Remove was tested without pressing it.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added Also give them to saved assignments. Code: branch claude/cricket-network-2026-12-04, commit 722c6d1b. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## What each position can do

**How to reach it**

On /positions, under **What each position can do** (owner only). This list is a first draft for the owner to correct.

**How to use it**

- **Director:** boot, let back in, mute, open a production, answer help requests, answer requests for whoever is in charge.
- **Host:** the same as the director, except opening a production.
- **Security manager:** boot, let back in, mute, answer security flags, read the log.
- **Moderator:** boot, mute, answer help requests.
- An account already set up as a moderator counts as a moderator here and keeps the older moderator controls on the host panel.
- **All four** can also send the two system warnings and freeze or unfreeze someone.
- **All four** can also send someone to the waiting room and bring them back, and ban for a day once the warnings allow it.
- **Holding a talking-to** is for the owner, a host or a director, and anyone one of them appoints. A moderator or security manager can send someone, but holds the talk only if appointed.
- **Mute** now covers chat and the microphone.
- **Ban someone from chat** belongs to no position, like banning for good. Only the owner has it, until the owner gives it with **Also give them…**.
- **Ban someone for good** belongs to no position. Only the owner has it, until the owner gives it to someone with **Also give them…**. A moderator or admin account does not get it automatically.
- Password requests belong to no position. The owner can add them with **Also give them…**.

**If something goes wrong**

- **Someone cannot do something:** check their position above, that the session is still open, or add the single ability.

**Checked:** Tested by automated tests that call the program directly; the button itself was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: banning for good was taken out of every preset. Code: branch claude/cricket-network-2026-12-04, commit 722c6d1b. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added the waiting room and the day ban to all four positions. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added who holds a talking-to. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: all four positions can warn and freeze. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: mute covers the microphone, and the chat ban is the owner's to give. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Opening a production with a position

**How to reach it**

Someone holding a director position (or given **Open a production slate**) sees an **Open production slate** button on PubCast pages.

**How to use it**

- Pressing it opens a new production straight away, if none is running, and makes you its director.
- If one is already running, the button reads **Production slate** and shows it.

**If something goes wrong**

- **No button:** the position was not given or was taken back.
- **“Director privileges required to open a production”:** your position does not include it.
- **“The current director must end the active production first”:** wait for them to end it.

**Checked:** Tested by automated tests that call the program directly; the button itself was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Muting someone’s chat

**How to reach it**

Open your Cricket, then **People here**. You see it if you may mute, boot or ban.

**How to use it**

- Turn on the **Muted** switch. Their studio chat messages are refused, and their microphone is not passed on to the production mix, until you turn it off.
- A muted person can still use their private Cricket.
- If the owner muted them, the switch reads **Muted by the owner**. You cannot turn it off, and you cannot mute them again over it.

**If something goes wrong**

- **The muted person sees “You are muted in chat, so this was not sent.”:** that is expected.
- **The person is not listed:** only people with the walking studio open are shown.
- **They can chat again after a restart:** mutes are not kept when PubCast restarts. Mute again.
- **The switch reads Muted by the owner and will not change:** only the owner can lift it. Use **Ask the owner** in your Cricket.
- **Their voice is not on the recording:** that is the mute. It stops what reaches the production mix; turning the switch off lets it through again from the next moment.

**Checked:** On a real running PubCast with sign-in required: a muted person's chat was refused and their microphone frames were read but not passed to the mixer, and passed again after unmuting; staff could not lift or replace the owner's mute; the switch was pressed in a real browser (Chromium). Not tried on Windows, a real phone, or a real microphone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: the switch is now called Muted and also silences the microphone; the owner's mute is the owner's to lift. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Booting and banning

**How to reach it**

Open your Cricket, then **People here**.

**How to use it**

- **Warnings come first.** In the Cricket, Boot stays greyed out until the person has had both warnings today; on the host panel, Boot answers “Not yet”. See **Warnings from the system**. The owner, and anyone given **Ban someone for good**, need none.
- Type a reason if you like. It is kept in the security log, and the person removed sees it. The rest of the room is not told it.
- **Boot** puts them out until the host lets them back in (press **Let back in**). Restarting PubCast does not end it. **Ban** puts them out for good, until someone lets them back in.
- **Only the owner can ban for good**, unless the owner has given that to someone. Everyone else is not shown **Ban**. The host panel’s **Ban for good** button follows the same rule.
- Each needs a second press within four seconds.
- Both remove the person from this whole copy of PubCast, not from one session.
- On the walking studio the person sees “Removed from the server.”

**If something goes wrong**

- **No Boot or Ban button:** your position does not include it. No position includes Ban; ask the owner.
- **“Only the owner can ban someone for good, unless the owner has given you that.”:** you tried a ban with no end, or longer than 24 hours.
- **A ban for a day:** see **Banning for a day** below. Boot is different: it can last longer than a day if PubCast stays running.
- **Where the host panel is:** the owner and moderator accounts also have the host panel on the walking page.
- **“Not yet. They need both system warnings today…”:** send the warnings, and make sure both reached them.
- **“Only the owner can do that to this person.”:** they are the owner, or you act through a position and they are a moderator or hold a position.
- **“mod role or a position that allows this is required”:** your position was taken back or never included it.

**Checked:** Boot was pressed in a simulated browser. Ban was tested without pressing its button. Who is refused a lasting ban was tested by automated tests. The host panel’s Ban for good was checked as shown or hidden in a simulated browser, not pressed.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: banning for good is the owner’s unless the owner gives it to someone. Code: branch claude/cricket-network-2026-12-04, commit 722c6d1b. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: pointed to the new day ban. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: Boot now needs both system warnings first. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Boot notices and undoing a boot

**How to reach it**

Open your Cricket. Notices are at the top. The owner, directors, hosts and security managers receive them.

**How to use it**

- Each says who was put out, by whom, why and when. Sending someone to the waiting room makes a notice too, with **Undo: bring them back**.
- **Undo: let them back in** reverses it, if you are allowed to let people back in.
- **Got it** clears the notice. It does not let them back in.

- A notice that someone was put in the waiting room for a talking-to has no Undo. It ends with the decision under **Talking-tos**.
- Someone let go from a talking-to shows as let go for 24 hours (one let go before December 13, 2026 shows as let go for the rest of the day).

**If something goes wrong**

- **No Undo button:** your position cannot let people back in. Ask the owner.
- **“The owner made that decision. Only the owner can undo it.”:** ask the owner.

**Checked:** Pressed in a simulated browser by automated tests (Linux). Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: notices now include the waiting room. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: talking-to notices have no Undo. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_TALKING_TO_24H_2026-12-13.md`: a let-go from a talking-to now lasts 24 hours, so the list calls it "let go for 24 hours". The user chose this: "24 hours". Checked in an automated test on a real server; the label was not looked at in a browser.*

## Letting someone back in later

**How to reach it**

Open your Cricket, then **Out right now**. You see it if you may let people back in.

**How to use it**

- Press **Let back in**. The person then reloads their page.

**If something goes wrong**

- **They still see the removed screen:** they need to reload.
- **“The owner’s decision. Only the owner can undo it.”:** ask the owner.
- **They are not listed:** they were already let back in. A boot does not end by itself, not even when PubCast restarts. Boots made before December 13, 2026, under the old rule, were closed when PubCast first started with the new one.

**Checked:** Pressed in a simulated browser by automated tests (Linux). Not tried on Windows, a real phone or a screen reader.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds handoffs/CRICKET_NETWORK_STEP3_2026-12-13.md: a boot now lasts until the host lets the person back in, and a restart no longer ends it (the user's decision that day: "Boot will take as long as it takes. It'll last until the host lets them go or decides it."). Checked by tests on a real running PubCast that was stopped and started again. Not tried on Windows.*

---

## Letting people in from the waiting room

**How to reach it**

This is the line to get in. Sending someone already inside to the waiting room is a different thing: see **The waiting room for someone already inside**.

People ask to come in on the waiting room page (address ending /airlock). The owner and moderator accounts open their Cricket, then **Waiting to be let in**.

**How to use it**

- Press **Let in** or **Turn away**. The Cricket button reads “at the door” while someone waits.

**If something goes wrong**

- **No such section:** your account is not the owner or a moderator, or nobody is waiting. Positions do not include this.
- **Someone knocking on a studio door is not listed:** knocks are separate and keep their own answer buttons.

**Checked:** Let in was pressed in a simulated browser, with the request made directly rather than through the waiting room page. Turn away was not pressed.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: told apart from the new waiting-room controls. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Who is protected

**How to reach it**

This applies everywhere; there is no button.

**How to use it**

- Only the owner can act against the owner.
- Someone acting only through a position cannot boot, ban or mute a moderator or another position holder.
- Only the owner can undo the owner’s own boot or ban. When the owner undoes someone else’s, the log records it.
- The same goes for the owner’s mute and the owner’s ban from chat. Staff cannot lift them, or mute again over them.
- The same two rules cover the waiting room: staff cannot send the owner, and cannot undo or replace the owner’s own send.
- Someone who has been booted cannot use a position they hold.

**If something goes wrong**

- **A refusal mentions the owner:** use **Ask the owner** in your Cricket.

**Checked:** Tested by automated tests that call the program directly; the button itself was not pressed in a test.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added the waiting room. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: added the owner's mute and chat ban. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## The security log

**How to reach it**

On /positions, under **Security log**, press **Show the log**.

**How to use it**

- It records requests and questions sent through a Cricket, boots, bans, mutes, positions and sessions, with who did it and, separately, who or what it concerns. The words of a request are not copied into it.
- **Related** on an entry shows what belongs with it: linked, the same person, sent from the same connection, within fifteen minutes, or the same type. **Show all** goes back.
- The owner sees everything. Someone allowed to read it sees everything except reports about themselves. Others see only their own entries.
- Each entry made from December 13, 2026 on says which connection it came from (**Sent from address …**). Only the owner and people allowed to read the log see the address; others see their own entries without it. An address shows where a message came from. On its own it doesn't prove who sent it.
- Looking at the log is itself recorded.

**If something goes wrong**

- **“The log is not available: …”:** sign in and reload.
- **“WARNING: the log was altered at entry …”:** something changed the log outside PubCast. Stop PubCast, keep a copy of its data folder unchanged, and find out who could reach that computer.
- Opening a log made by an older copy of PubCast has not been tested.
- **No “Sent from address” line:** the entry is from before December 13, 2026, or was made by PubCast itself rather than by someone's request.

**Checked:** Show the log and Related were pressed in a simulated browser.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP3_2026-12-13.md`: added the connection address, who sees it, and the “same connection” link. Checked on a real running PubCast with sign-in required (Linux), on a temporary data folder, and after stopping and starting it again: a guest's request was logged with its address; a security reader saw the address and the guest did not; Related showed the same connection; the log still checked out unaltered, including after the restart. Not pressed in a browser (none can be installed in this workspace). Not checked on Windows.*

---

## Not built yet

**How to reach it**

These have no button because they do not exist yet.

**How to use it**

- Resetting a forgotten password.
- Including studio door knocks, the line to get in, taking control in a position.
- Muting or banning from chat, from the Cricket, someone who is only in studio chat and not on the walking page. The owner can lift a chat ban for them under **Banned from chat**, but cannot yet start one.
- Silencing chat or microphones for someone in the waiting room or frozen.
- Warnings read out loud, or delivered to someone who is only in studio chat.
- Freezing anywhere other than the walking page.
- Talking by voice, or walking into the waiting room, during a talking-to. It is typed only.
- A timed ban of another length, such as six hours, as a button.
- Warning or booting across several separate copies of PubCast at once.
- Automatic security that acts by itself. *(Update, December 13, 2026, Claude Opus 5.5: now built for trouble with the system, with warnings drafted for the host; see "Automatic security: what it does by itself, and what it drafts for the host".)*

**If something goes wrong**

- If you need one of these, **Ask the owner** in your Cricket.

**Checked:** Not applicable.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit 76a70c8a. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: the waiting room is now part of positions; listed what is still missing. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: listed what the talking-to does not do yet. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: freezing is now part of positions; listed what it does not do. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: muting for yourself, the room-wide mute and the chat ban now exist; listed what is still missing. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP3_2026-12-13.md`: took off two items that are built now: Crickets answering “how do I” questions from this manual (see **Your own Cricket for each session**) and delivering a message to Jeremy (see **For Jeremy: Jeremy's intake**).*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## The waiting room for someone already inside

**How to reach it**

Open your Cricket, then **People here**. The owner and moderator accounts also have it on the host panel of the walking page, under **Control**.

**How to use it**

- **Warnings come first** for a time-out or a talking-to: both system warnings, the same day. A tune-up needs none. The owner, and anyone given **Ban someone for good**, need none.
- Choose **Why**:
  - **Time-out:** for a set time (**How long**). Type the **Warning** they will see.
  - **Talking-to:** no timer. They wait until someone has talked with them. See **Holding a talking-to**.
  - **Tune-up:** for an avatar problem. No timer. They sort it out and bring themselves back. See **Tune-up**.
- Press **Send to waiting room**.
- A time-out with a typed warning counts as a warning. A time-out with nothing typed does not, and neither does a tune-up. A talking-to counts only if it ends in a last warning.
- For a warned time-out of five minutes or more, their screen adds: “This is a warning. If it happens again today, after this cool-down, you can be banned for a day.”
- **Bring back** (press twice in the Cricket) or **End waiting room** on the host panel ends a time-out or a tune-up early. Neither ends a talking-to.
- Directors, hosts, security managers, moderators and the owner can send. The owner and whoever is in charge are told.

**If something goes wrong**

- **“Not yet. They need both system warnings today…”:** see **Warnings from the system**.
- **The person was frozen:** sending them here ends the freeze.
- **The person is not under People here:** they are not on the walking page, and cannot be sent from the Cricket.
- **“Only the owner can do that to this person.” or “The owner made that decision.”:** ask the owner.
- **“You can’t use the waiting room from here.”:** your position was taken back.
- **“They are waiting for a talking-to. Let them in or let them go first.”:** that talk has to be decided before anything else.
- **They can still be heard:** the waiting room does not silence chat or microphones yet. Use **Muted** for chat and the microphone.
- **PubCast was restarted:** time-outs and tune-ups end, and a time-out cut short that way does not count as sat out. A talking-to is still waiting.

**Checked:** Send and Bring back in the Cricket were pressed in a simulated browser, and the host panel’s Send to waiting room by older automated tests (Linux). Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: tune-up and talking-to now work differently from a time-out. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: a time-out or talking-to now needs both system warnings first. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: the mute switch is now called Muted. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## If you are sent to the waiting room

**How to reach it**

It appears by itself on the walking page, covering the studio.

**How to use it**

- **Time-out:** read what it says. It shows how long is left. You return when the time is up, or sooner if someone brings you back.
- **Talking-to:** there is no timer. Press **Write back (your Cricket)**; your talking-to is under **Your conversations**. Someone will talk with you, then let you in or let you go. Let go means you are banned for 24 hours, not permanently.
- **Let in with a last warning:** you see “This is your last warning. If this continues, you're going to be permanently banned.” Press **I understand**. It stays in your conversations.
- **Tune-up:** see **Tune-up: sorting out your avatar**.

**If something goes wrong**

- **No Write back button:** your Cricket did not load. Reload the page; the waiting room comes back.
- **Nobody answers:** a talking-to stays until someone decides it. You can also use **Ask the owner** in your Cricket.

**Checked:** Write back was pressed in a simulated browser and a message sent from it reached the host. Reloading during a stay was tested by older automated tests.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: added the talking-to and the last warning. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_TALKING_TO_24H_2026-12-13.md`: let go now means banned for 24 hours instead of until midnight. The user chose this: "24 hours".*

## Banning for a day

**How to reach it**

Open your Cricket, then **People here**, then the person. The owner and moderator accounts also have **Ban for a day** on the host panel.

**How to use it**

- It opens only after all three, on the same day: a warning, a cool-down in the waiting room that they sat out (five minutes or more, not cut short), and then another warning.
- The line under the person says where they stand, such as **Waiting-room warnings today: 1. Cool-down sat out.**
- These are not the two system warnings. Those come first, before the person can be sent to the waiting room at all.
- Press **Ban for a day**, then press again. It ends by itself after 24 hours.
- The owner, and anyone given **Ban someone for good**, need no warnings first.
- “The same day” means the calendar day on the computer running PubCast.

**If something goes wrong**

- **The button is greyed out, or “Not yet. A day ban needs a warning…”:** one of the three is missing.
- **A warning did not count:** nothing was typed, it was a tune-up, their walking page never received it, or it was a talking-to that did not end in a last warning.
- **Let them back sooner:** use **Let back in** under **Out right now**, if your position allows it, or ask the owner.

**Checked:** The Cricket button was pressed in a simulated browser, and the rule tested by automated tests. The five-minute cool-down was simulated, not waited out. The host panel’s Ban for a day was not pressed.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit f107245d. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: a talking-to counts only when it ends in a last warning. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026: renamed the count to Waiting-room warnings today. The ban stays 24 hours. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Tune-up: sorting out your avatar

**How to reach it**

Someone on staff sends you, for example when something on your avatar is causing a technical problem. A **Tune-up** box appears at the top of the walking page.

**How to use it**

- The picture stays, with the avatar controls beside it: **Walk as**, **Your dog**, **3D avatar** and your saved avatars.
- You can walk around in that picture to try your avatar. Doors and the room list are off.
- Nobody can see you, and you don't see them.
- Press **I'm sorted: take me back** when you are ready. There is no timer.
- **Write to staff (your Cricket)** opens your Cricket.
- A tune-up is never a warning.

**If something goes wrong**

- **“Not reached. Try again.”:** check your connection and press again.
- **The box is gone after PubCast restarted:** the tune-up ended with it.
- **Import a new avatar** opens in a new tab.

**Checked:** Sending, loading the test mannequin, walking, the blocked door, not being seen, reloading and coming back were done in a simulated browser by automated tests (Linux). The import page was not opened during a tune-up. Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Holding a talking-to

**How to reach it**

Open your Cricket. **Talking-tos** is near the top, for the owner, a host or a director, and anyone one of them appoints.

**How to use it**

- Talk with them in the **Desk**, under the conversation marked **Talking-to**. Either side can write first.
- To hand it to someone else, choose them and press **Appoint them to talk**. The list shows who is on the walking page now.
- Then choose, pressing twice:
  - **Let in: it was a glitch.** Nothing counts against them.
  - **Let in: last warning.** They see “This is your last warning. If this continues, you're going to be permanently banned.” It counts as a warning for today.
  - **Let go for 24 hours.** They are banned for 24 hours from the press, not permanently. A ban already standing on them is never shortened.
- Afterwards their card shows **Had a last warning on** and the date. Banning someone for good is still the owner’s decision, unless the owner has given it to you. PubCast never does it by itself.
- If the owner sent them, only the owner, or someone the owner appoints, can hold the talk.

**If something goes wrong**

- **No Talking-tos:** you are not the owner, a host or a director, and have not been appointed.
- **“They can't act on that person. The owner can.”:** the person you appointed may not act on them, for example when they are staff.
- **It is still there after a restart:** that is intended.

**Checked:** Writing, appointing and **Let in: last warning** were pressed in a simulated browser. The other two choices, the owner-sent case and the restart were tested by automated tests, without pressing their buttons. Crossing midnight was not tested. Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit bcaae483. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_TALKING_TO_24H_2026-12-13.md`: the button is now **Let go for 24 hours** and the ban lasts 24 hours from the press, not until midnight; before, someone let go at 11:59 PM was banned for one minute. The user chose this: "24 hours". The live test (`tests/test_positions_live.py::test_a_talking_to_waits_for_the_talk_and_ends_in_let_in_or_let_go`) failed on the code before the change and passes after it, on a real server, signed in. The button was not pressed in a browser (no Chromium in this workspace).*

## Warnings from the system

**How to reach it**

Open your Cricket, then **People here**, then the person. The owner and moderator accounts also have it on the host panel of the walking page, under **Control**.

**How to use it**

- Press **Send first warning**. On their walking page they see **A message from the system**: “You are misbehaving.”
- If it goes on, press **Send second warning**. They see “This can't continue.”
- They press **OK** to close each one.
- The line under the person counts them, such as **Warnings from the system today: 1 of 2.**
- A warning counts only once their walking page has received it. If they are away, they get it when they come back.
- Only after both can staff freeze them, send them to the waiting room for a time-out or a talking-to, or boot them. If it persists after that, see **Banning for a day**.
- The owner, and anyone given **Ban someone for good**, can act without them. A tune-up never needs them.
- The count starts again each day, by the clock of the computer running PubCast.

**If something goes wrong**

- **“The last warning hasn't reached them yet.”:** they are not connected. Wait until they return.
- **Both warnings sent is greyed out:** there is no third. Freeze them or use the waiting room.
- **The button is briefly greyed out:** it waits three seconds so a double press is not both warnings.
- **“You can't warn yourself.” or “Only the owner can do that to this person.”:** ask the owner.

**Checked:** Both warnings were sent from the Cricket in a simulated browser and seen on the other person's page; the first was also sent from the host panel. Delivery to someone away was tested by automated tests. Crossing midnight, Windows and real phones were not tested.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Freezing someone

**How to reach it**

Open your Cricket, then **People here**: the **Frozen** switch. The owner and moderator accounts also have **Freeze** and **Unfreeze** on the host panel, under **Control**.

**How to use it**

- Turn **Frozen** on after both warnings. The person sees **You are frozen**.
- They can still see and hear. They cannot walk or use doors, and others see them where they stood.
- Turn it off to let them move. There is no timer.
- Sending them to the waiting room ends the freeze.
- Chat is not silenced. Use **Muted** for that.
- If the owner froze them, only the owner can undo it.

**If something goes wrong**

- **The switch is greyed out:** they have not had both warnings today.
- **“The host is controlling their avatar…”:** release them first.
- **“You can't unfreeze yourself.”:** ask someone else on staff.
- **They are free after a restart:** a freeze is not kept when PubCast restarts. Freeze them again.
- **They are not frozen elsewhere:** the freeze is on the walking page only.

**Checked:** The switch was used in a simulated browser: walking and doors were blocked, reloading kept the freeze, and turning it off let them walk. The host panel's Freeze and Unfreeze were pressed too. Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026. Code: branch claude/cricket-network-2026-12-04, commit e1994fb9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026: the mute switch is now called Muted. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Pausing a take

**How to reach it**

Two places, once a take is recording:

- **Control Room:** open the **RECORDING** station. **PAUSE** sits next to **STOP**.
- **Director Switcher:** **PAUSE** is in the row with **REC**, **CUT** and **MARK**.

**How to use it**

- Press **PAUSE**. Each camera closes the file it was writing, and the button turns to **RESUME**. The Control Room's badge shows **PAUSED**.
- Press **RESUME** to carry on. Each camera starts a new piece of the same take.
- Press **STOP** when you're done. The pieces are joined into one file per camera, with the paused time left out.
- The pieces are deleted only after the joined file has been checked. If PubCast can't check it, every piece is kept with the take.
- Pausing or resuming now tells every open studio screen at once. The Control Room page that holds the take changes straight away instead of at its next check.
- Only the page that started a take can pause it. Another page, or another tab, does not hold that take.

**If something goes wrong**

- **PAUSE is greyed out:** this page didn't start the take, the take isn't confirmed yet, or another step is still working. Wait a moment, or use **CHECK TAKE STATUS**.
- **“The take could not be paused” or “could not be resumed”:** the message says why. PubCast tries to put the cameras back the way they were, so the take should still be recording, or still paused. Press **CHECK TAKE STATUS** to see which.
- **A camera is named after you resume:** it did not come back. That camera is not recording. Stop the take and start again.
- **Extra pieces are left with the take:** the joined file couldn't be checked, so nothing was deleted.

**Checked:** Automated tests paused and resumed a take through the server and saw the Control Room's live connection told both times. They also checked that a paused take leaves the pause out of its files. The buttons were not pressed in a real browser, because none could be run here. Not tried on Windows.

*Submitted by Claude (AI, Anthropic) on December 6, 2026. Code: branch claude/pause-button-2026-12-05, commit 1cd28a4. Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK*

*Updated by Claude (AI, Anthropic) on December 7, 2026: with FFmpeg 7 and 8, **PAUSE** and **STOP** now take effect within about a twentieth of a second. Before, those versions could take up to half a second to act on it, so a little more was recorded after the button was pressed. Measured in a Linux cloud sandbox with FFmpeg 8.1: a live camera paused and stopped by the same test kept 15.7 to 16.0 seconds with this change and 16.1 seconds without it. FFmpeg 6.1 already stopped promptly. The recording tests pass with FFmpeg 8.1 and 7.1. Still not pressed in a real browser; not tried on Windows. Branch claude/reconstruction-resolution-2026-12-06, commit 5753797. Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK*

*Updated by Codex (AI, OpenAI) on December 9, 2026, in `harvest/capture-report-2026-12-09`: if a short resumed take is flagged in the recording station, check how long the camera took to reconnect as well as encoder speed. The stop response lists measured footage under `media_seconds` and keeps the active capture window under `recorded_seconds` for paused sources. An unavailable file measurement is reported as null. Checked on Linux with Reach and FFmpeg. Windows and physical cameras were not tested.*

---

## Muting someone for yourself

**How to reach it**

Two places. On the **World Chat** page (and the host line), each line from another person has a small **Mute** button. In your Cricket, **People you have muted** lists everyone you muted, each with **Unmute**. Anyone signed in has both; no position is needed.

**How to use it**

- Press **Mute** beside someone’s line. Their lines disappear for you, including the ones already there, and you are not sent new ones.
- Nobody else is told, and nobody else is affected. The person cannot tell.
- You can mute anyone except the owner, whose program hosts the session. All guests can be muted, including a guest holding the Host position. Staff can be muted. Lines from the system (Jeremy) cannot be muted.
- To hear them again, open your Cricket, then **People you have muted**, then **Unmute**.
- Your list is kept when PubCast restarts. It holds up to two hundred people.

**If something goes wrong**

- **“You can't mute yourself.”:** that is expected.
- **“You can't mute the host.”:** that is expected too: it means the owner. If there is a problem, use your Cricket.
- **The Mute button is missing:** it shows only on other people’s lines, not your own and not the system’s.
- **Their lines are still there:** refresh the page; if it persists, tell the owner.
- **This does not mute their microphone:** it hides their chat for you only. Microphones in a production are the production’s, and staff mute those.

*Added by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly: the owner (the account this copy is registered to) now can't be muted even with no PubCast window open. Before, they could be. Checked on a running PubCast on Linux, temporary data.*

**Checked:** On a real running PubCast with sign-in required, with three signed-in people on real chat connections: the person who muted heard nothing from the muted one, in new lines or in reloaded history, while everyone else and the muted person were unaffected. The Mute and Unmute buttons were pressed in a real browser (Chromium). Keeping the list through a restart was tested at the program's own level, not by restarting the whole host. Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*


*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP3_2026-12-13.md`: the host can't be muted (the user's decision that day: “You can't mute the host.”). Checked on a real running PubCast with sign-in required (Linux), on a temporary data folder: muting the person given the host position, and the owner, was refused with “You can't mute the host.”; muting anyone else still worked. The same check failed on the code before this change. The Mute button was not pressed in a browser this time. Not checked on Windows.*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly: only the owner can't be muted. The user: “All guests can be muted. The one person who is not a guest can't be muted.” So the entry above by Claude Opus 5.5 no longer applies to the Host position. Checked on a running PubCast with sign-in required (Linux), temporary data. Not checked in a browser or on real Windows.*

---

## Banning someone from chat

**How to reach it**

Open your Cricket, then **People here**, then the person: the **Banned from chat** switch. Everyone currently banned is listed under **Banned from chat** in the same Cricket. You see them only if you are the owner or the owner gave you **Ban someone from chat** with **Also give them…**.

**How to use it**

- Turn the switch on. Type a reason first if you like; it goes in the security log.
- They can no longer send chat. Their microphone is not touched.
- It does not end when PubCast restarts. It lasts until someone lifts it.
- To lift it, turn the switch off, or press **Let back into chat** under **Banned from chat**.
- If the owner banned them, only the owner can lift it.
- It is in the security log as **Banned from chat** and **Let back into chat**.

**If something goes wrong**

- **The switch is missing:** you do not have the ability. Ask the owner.
- **“The owner made that decision. Only the owner can undo it.”:** use **Ask the owner**.
- **“They're already banned from chat.”:** it is already on.
- **The person is not listed:** only people with the walking studio open appear in **People here**. Someone only in studio chat cannot be banned from here yet.
- **The banned person sees “You are banned from chat, so this was not sent.”:** that is expected.

**Checked:** On a real running PubCast with sign-in required: the ban refused chat sent either way (the page and the older socket), left the microphone working, was not lifted by a moderator for a ban the owner made, and was lifted by the owner. Someone given the ability by name could ban and lift their own bans. Both switches were pressed in a real browser (Chromium). Surviving a restart was tested at the program’s own level, not by restarting the whole host. Not tried on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/cricket-network-2026-12-04, commit 473d3200. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this is now in main-assembly, merged through branch claude/integration-2026-12-09; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

---

## Rendering a data-only take at a chosen size

**How to reach it**

There is no screen for this yet. A take recorded with show data can be turned into video after it has stopped, by asking the server at `/api/recording/<take id>/reconstruct` while signed in as a moderator or above. `/api/reconstruction/capabilities` lists the choices.

**How to use it**

- Add `"size"` to the request: `"720p"` (1280 by 720), `"1080p"` (1920 by 1080), `"1440p"` (2560 by 1440, often called 2K) or `"2160p"` (3840 by 2160, 4K).
- Left out, the size is 720p, as before.
- Every size is the same studio picture drawn at more pixels, not a small picture stretched. The sets, the lines, the lettering and the performers are all drawn at the chosen size.
- The file is named for its size, for example `reconstruct_program_1080p_001.mp4`. A 720p file keeps the old name, `reconstruct_program_001.mp4`. A label you give replaces the name.
- The size goes with the other choices: camera, frame rate (24, 25 or 30), quality (standard or master) and sound.

**If something goes wrong**

- **“size must be one of …”:** use one of the four sizes above, written exactly as shown.
- **“picture is …, expected …”:** the drawing came back at the wrong size. Nothing was added to the take.
- **It takes much longer than 720p:** expected. 1080p has about twice the pixels of 720p, 1440p four times and 2160p nine times. How long each one takes has not been measured.
- **A close shot looks soft:** at 1080p and above, a close camera is drawn straight at its own framing, so it is as sharp as a wide shot. At 720p it is drawn exactly as the live studio draws it, which enlarges part of the picture, so 720p close shots are softer. At 2160p (4K), the performers in the closest shots are drawn at up to 1100 pixels tall and then enlarged, so they are a little softer than the set around them; at 1080p and 1440p they are not.
- **Colors look different in another player:** files made from December 6 on are written as HD video and say so inside the file, so players show the colors as they were drawn. Files made before that were not, and most players showed greens and reds a little off.
- **The sound after a pause is a little out of step with the picture (up to about a fifth of a second):** this happened with FFmpeg 7 and 8 before December 7, 2026. Two things caused it: the moment each piece of sound began was recorded too late, and sound captured just before the take or during a pause pushed its piece later instead of being cut off. Both are fixed for takes recorded from December 7 on. A take recorded before then keeps its old timing record, so its sound after a pause may still be off by that much. With FFmpeg 6.1 the sound tested in step before the fix too.
- **The studio felt slow while a long take finished:** from December 6 on, the final read-back of the file runs beside the server, so the studio keeps answering. If reading the file back takes longer than an hour, or four times the take's length if that is longer, the file is refused and set aside with the reason, not added to the take.
- **The rebuild says "No browser for rendering was found on this computer":** the rebuild draws every frame in a browser that runs out of sight, and none was found. On Windows it uses Microsoft Edge, which comes with Windows; this message there means Edge is not in its usual folder (Program Files, Program Files (x86) or your own AppData). Elsewhere it uses Playwright's own Chromium, or a Google Chrome or Chromium installed the ordinary way. The message names the folder it looked in. To fix it, run `python -m playwright install chromium-headless-shell` from the PubCast folder, or set `PUBCAST_RENDER_BROWSER` to the full path of a Chrome, Chromium or Edge program. `/api/reconstruction/capabilities` shows which browser the rebuild will use, under "browser". Before December 15, 2026, a computer with Playwright but no browser was told one was there, so the rebuild started and then ended "failed" with "The rendering browser could not start".

**Checked:** Automated tests encoded a file at each of the four sizes through the real reconstruction and FFmpeg and checked its size, and checked that a wrong size is refused. Drawing checks confirmed that the live studio draws exactly as before and that a bigger size changes only the scale. On December 7, 2026 the full browser test ran in a Linux cloud sandbox (headless Chromium) with FFmpeg 8.1, 7.1 and 6.1: a real take was recorded, paused and resumed, and turned into video at 720p, 1080p, 1440p and 2160p. All 15 checks passed on each version, including the sound staying in step after the pause. Stills from the 1440p and 2160p files of an earlier run of the same test were looked at: the lettering, lines and performers are drawn sharp, not stretched. Not tried on Windows or with Microsoft Edge. How long each size takes was not measured.

*Submitted by Claude (AI, Anthropic) on December 6, 2026. Code: branch claude/reconstruction-resolution-2026-12-06, commit e4cf6c9. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK*

*Updated by Claude (AI, Anthropic) on December 6, 2026, after a second review: close shots at 1080p and above drawn at their own framing; colors written as HD video; the file read-back moved off the server. Checked: each of these by automated tests that fail without the change and pass with it, and the live studio's drawing compared call for call with the renderer before this work (126 camera cases, identical). Still not run: the real drawing in a browser, and Windows. Branch claude/reconstruction-resolution-2026-12-06. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK*

*Updated by Claude (AI, Anthropic) on December 7, 2026, after a third review and the first real browser test: the sound after a pause is now placed where it was recorded (FFmpeg 7 and 8 had it up to 0.22 s late); the browser test ran on FFmpeg 8.1, 7.1 and 6.1 and passed 15 of 15 on each; the recording tests pass on the branch with 8.1 and 7.1. Still not run: Windows and Microsoft Edge. Branch claude/reconstruction-resolution-2026-12-06, commits 5753797 and d169d45. Session: https://claude.ai/code/session_013UWB21bMDekieT3A15MoRK*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 9, 2026: this has been in main-assembly since merge 62367a22; the "not yet in main-assembly" notes above describe when they were written. Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk*

*Updated by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026: the rebuild now finds its browser only where one really is, and says plainly when none is there, instead of starting a job that ends "failed". Checked: 13 new automated tests (tests/test_reconstruction_find_browser.py) that build each case in a throwaway folder (11 failed before the change, 13 pass after); a real start of PubCast on Linux, where /api/reconstruction/capabilities now reports no browser with the reason. Not checked: a real rebuild in a browser (this cloud machine has none, and its download is blocked), Windows, or Microsoft Edge. Commit 109f4b0 on main-assembly. Handoff: handoffs/RECORDING_REBUILD_BROWSER_2026-12-15.md*

---

## Opening and using the Avatar Foundry

In Bella Faux Pas Studio, go to the Dressing Room and select the wooden stage in front of the full-length mirror. Choose **Avatar Foundry**. You can also use **Open Avatar Foundry** on the Dressing page, or use the Avatar Foundry hotspot in classic PubWorld.

Choose an entry under **3D Avatars** and select **Wear in Pub World** to return to the walker with that rigged body. To save the preview settings, choose a form and adjust your avatar profile, then select **Save Avatar**. Wait for **Avatar settings saved** before leaving. If the save fails, keep the page open and try again. If the settings fail to load, reload the page and check your Reach sign-in.

**Checked:** Linux, Chromium 158. Clicked the Dressing Room stage, opened the real avatar library and wore the bundled husky in PubWorld. Saved a preset profile, reloaded its settings and checked the message shown when the save was refused. The profile save verifies stored settings. The rigged body is selected separately through the 3D avatar library.

*Submitted by Codex on December 8, 2026, for the pre-dec Humphrey harvest into `main-assembly`.*

---

## Building a voxel prop from a prompt

Open **PubWorld Set** from Foresight's **File → Open** picker. In **Voxel Library**, describe a shape such as “small arch” and select **Build Prompt Set** or press Enter. The result uses PubCast's local shape rules, appears in the library for this view and assembles in the stage viewport. When it finishes, the status identifies the local build and gives the voxel count and saved prop ID.

If the build fails, check that PubCast is running and that you are signed in with permission to create props. If the description returns a single block, try naming a supported shape such as an arch, chair, ladder, platform or pyramid.

**Checked:** Opened the set from a signed-in Foresight Counter session in Chromium 158 on Linux, built an arch and verified the rendered mesh and the prop's presence in the server catalog.

*Submitted by Codex on December 8, 2026, for the pre-dec Builder harvest into `main-assembly`.*

---

## Importing a seated Rigify recording

Open **Avatar from a picture**, then build or reopen an avatar draft. Under **Or your own recording**, choose the humanoid Rigify GLB and select **Retarget my recording**. Pick the new clip in the animation list to preview it. The import measures hip height from the source rig's standing position, so a clip that begins seated keeps its seated height. The clip is saved with the new draft version.

*Submitted by Codex on December 8, 2026, for the pre-dec bone-converter harvest into `main-assembly`.*

## Switching manuscripts in a single-file 2i editor

If you open `writers-room-v22.html` by itself, opening or restoring another manuscript stops the previous reading. A chat reply or draft request still in flight belongs to the manuscript that started it and is discarded when you switch. Save the old manuscript before opening another file if you want to keep its edits.

*Submitted by Codex (OpenAI), December 8, 2026. Source behavior from pre-dec's archived 2i v10 editor. Checked in Chromium on Linux.*

## Choosing PubPartner’s data folder

Start standalone PubPartner with `python run_pubpartner.py --data-dir PATH` to choose the folder for that launch. Preflight, the account database, and Alex’s vessel use that folder together. Point it at the folder you already use to reopen that installation. Choosing a new folder starts a separate local installation.

*Submitted by Codex (OpenAI), December 8, 2026. Checked with the standalone launcher on Linux.*

## Checking a running PubPartner installation

Choose **Tools → Run preflight** in PubPartner to check the running installation. Open the debug drawer to see the report and the port serving the app. Before starting standalone PubPartner, use `python run_pubpartner.py --preflight --port PORT` to check whether your chosen port is available.

*Submitted by Codex (OpenAI), December 8, 2026. Checked through the PubCast launcher in Chromium and the standalone preflight command on Linux.*

## Reading e-Pete renderer diagnostics

In e-Pete's internal status, the Rust motion probe counts responses from the renderer. Acknowledged motion can show the renderer is reachable while Streaming reports zero FPS and zero streamed frames. For the production picture, use the Studio or Director Program monitor.

*Submitted by Codex (OpenAI), December 8, 2026. Checked against the packaged renderer and the mounted e-Pete status and streaming metrics routes on Linux.*

## e-Pete when the camera renderer is not running

**What it is**

e-Pete checks the twin engine every 2 seconds. When no renderer is alive, that is an emergency. e-Pete then tries to bring the renderer back a few times, tells Jeremy once if it can't, and after that only looks for it. Nothing to turn on: it works by itself whenever PubCast runs.

**What it does**

- It asks the camera runtime, which owns the renderer, to start it again. e-Pete never starts a second copy beside it.
- It tries 6 times, waiting 2, 4, 8, 16, 32 and then 60 seconds between tries: about 2 minutes in all.
- If none of the tries works, it stops trying and puts one item in front of Jeremy, saying it gave up and why.
- After that it looks once a minute whether a renderer is answering, and starts nothing. When one answers, e-Pete picks it up by itself.
- When the renderer comes back, the emergency is over. If the renderer goes away again later, e-Pete gets 6 fresh tries.
- If the renderer is turned off (`$env:PUBCAST_ENABLE_RUST_CAMERA_CONTROL = "0"`) or there is no renderer file for this computer, e-Pete doesn't try at all. It tells Jeremy why once and only looks.

**Where to see it**

- **Jeremy → Cases** (owner, on the walking page or the host line): one "twin engine health" item from E-Pete, marked critical. After the last try, its text begins "I tried to start the camera renderer 6 times" and gives the last reason. It is counted 2 there: once for the emergency, once for giving up.
- **The black PubCast window:** one red line when the emergency starts, one line per try with the wait before the next, and one red line when e-Pete stops trying. Then it stays quiet.
- **e-Pete's status:** "restart_count" under the Rust engine is the number of real tries.

**If something goes wrong**

- **The renderer never comes up:** read the last reason in Jeremy's item. "no native GPU or standards-compliant software adapter is available" means the renderer found no graphics card it can use. See **The camera renderer: the program that draws Program camera frames**, and read `logs\ws_renderer.log` in PubCast's data folder.
- **You fixed the renderer and want it back now:** wait up to a minute, and e-Pete picks it up once it answers. Restarting PubCast also works.
- **The black window still shows a red line every 2 seconds:** this is an older PubCast. Get the current main-assembly.
- **Jeremy's item stays after the renderer is back:** it stays until you settle it in **Jeremy → Cases**. Mark it **Worked** once the renderer is drawing again.

**Checked:** (December 15, 2026, on Linux, on a cloud computer with no graphics card, where the renderer can't start) Real starts with `run_reach.py`: before the change, e-Pete wrote 47 red lines in 100 seconds and ran its emergency steps every 2 seconds; after it, 6 tries over about 2 minutes, 2 red lines in 5½ minutes, and one Jeremy item. A stand-in that answers like the renderer, started after e-Pete gave up, was picked up 4 seconds later and the emergency ended; when it stopped, a new emergency began with fresh tries. Automated tests: tests/test_epete_renderer_recovery.py. Not checked on Windows, on your laptop, with a real graphics card, or in a browser.

*Submitted by Claude (AI, Anthropic) on December 15, 2026. main-assembly. Session: e-Pete restart loop.*

## Rehearsal timing in Choreography Studio

Choreography steps run on elapsed rehearsal time. An adjustment to the computer's clock does not pause or rewind the rehearsal. The timeline and recorded rehearsal frames show time since Play.

*Submitted by Codex (OpenAI), December 8, 2026. Verified with the running PubCast rehearsal route and Hub frame events on Linux.*

Open **Choreography Studio** from Foresight’s Production Tools. With motion limits enabled, a short move or turn can keep settling after its cue ends. **Sequence complete** appears after the performer reaches the final allowed position and turn. Use **Record** to save the rehearsal frames.

*Updated by Codex (OpenAI), December 9, 2026, from pre-dec Studio Integration. Verified with the signed-in Reach launcher in Chromium and the final recorded rehearsal frame.*

## Preparing a PubPartner release copy

Use a disposable copy outside your Git checkout. From the project folder, run `python scripts/sanitize_release.py "C:\path\to\release copy"` before building and verifying its release manifest. Replace the sample folder with your release copy. The sanitizer requires an explicit path and refuses directories inside a Git checkout.

The sanitizer clears local PubPartner runtime data from that copy, including conversations, exact-source files, working cartridges and memory backups. It keeps the bundled sample cartridge and preserves Alex’s bundled vessel only when it exactly matches the protected seed. A package without that seed creates a fresh default vessel at first launch. The app also recreates its default friend and provider profiles. On refusal, check that you supplied a disposable folder outside the checkout and that its data folder has no symlinks.

Codex · 2026-12-09 · pre-dec Horizon release hygiene. Verified the sanitizer, manifest builder and verifier on disposable Linux copies.

---

## The typewriter in 2i (typing on the machine)

**What it is**

A blue and brass typewriter you can type on. Each key you press goes into the manuscript you are editing, through the same save path as typing in the page itself. The machine is a picture with live keys; the words always belong to the manuscript.

**How to reach it**

In a file opened in a Foresight tray: use the **View** menu at the top of the tray and choose **Typewriter** (the other choices are Document and Notebook). The machine appears under the manuscript.

This entry covers the file tray. The typewriter in a studio seat uses the same machine, but its controls were not checked for this entry.

**How to use it**

- Click or tap a key, or type on your own keyboard. Either way the letter goes into the manuscript.
- **Shift** lasts for one key, like a real typewriter. Tap it again to cancel it.
- **Expand keys** (top right of the machine) fills the screen with the keys. **Collapse keys** or Escape brings it back.
- **Key clicks** and **Line-end bell** (top left of the machine) are off until you tick them. Your choice is remembered in this browser.
- Your edit is saved with the file's own save (for example Control+S). The original file is kept as it was.

**If something goes wrong**

- **"Finish opening this Foresight file before using the typewriter."** The file is still loading. Wait a moment and press the key again.
- **"Finish the active edit or request before using the typewriter keys."** A line edit or an AI request is still open. Finish or close it first.
- **"Typewriter input is unavailable; write in the manuscript instead."** The typing part of the page did not load. Reload the tray.
- **Keys on the bottom rows did nothing.** Fixed December 5, 2026 (see below). If it happens again, use Expand keys, where nothing covers the keys.

**Fixed:** In the normal (not expanded) view, the caption strip along the bottom of the machine ("Typewriter view · keys edit this manuscript") lay over the lowest keys, including the A row, and caught the press. The caption now lets presses through to the keys underneath. It still shows, and still covers part of those keys visually; whether to move it is left to the owner.

**Checked:** In headless Chromium on Linux, through the real Counter: open a text file in a tray, switch the View to Typewriter, click the machine's A key. Before the fix the letter arrived in 1 of 6 runs; after, in 8 of 8, with the original test unchanged (tests/test_foresight_tray_typewriter_browser.py). All 351 2i, typewriter and tray tests and the five 2i typewriter wiring checks pass. Not tested on Windows, on a touch screen, or in the studio seat.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 5, 2026. Code: branch claude/camera-cadet-live-2026-12-05 (2i/2i-assets/studio-desk.css). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21WSHtb6cAk7zfoDew*

*Integration note, Codex (OpenAI), December 9, 2026. The December assembly takes the exact caption stylesheet independently of the native recording work. The current Chromium regression verifies typing through the tray and preserving the original on reload.*


---

## Recording Stop, PANIC and retained timing — December 9 audit

Stop keeps ownership of a take until its encoders and files have finished. If Stop reports
that media or timing could not be saved, the original files remain and the take stays
pending. Press Stop again to retry after the reported problem is resolved. PANIC still
requests immediate recording interruption; a finalization error is shown instead of
claiming that an unfinished take stopped successfully.

The browser waits for the recorder's genuine final data and stop events before committing
its saved recording. An empty recording remains an explicit error with recovery data kept.
The fix also covers PANIC arriving while an ordinary Stop is already waiting.

Completed server camera takes retain their measured capture report with the take and its
portable export. Measured file duration and the active capture window are different
quantities: opening or reconnecting a source can consume active time before usable media
arrives. The report preserves piece timing, warnings and the filename that connects each
report to its source media. A timing report does not fill missing frames or by itself make
a joined multicamera take synchronized.

Readiness includes a microphone when one is requested, checks the configured encoder tools,
and uses actual free-space capacity before rounding its display. Room permission is checked
again when countdown ends and when a paused take resumes. A virtual data-only take without
sound does not require an invented audio encoder.

This assembly update includes the generic recording safety changes. The newer native
multicamera recorder is held in parts-assembly: a real delayed-resume test still exceeds
its existing synchronization bound. Do not infer native recording readiness from an older
candidate manual entry or from a picture appearing in a monitor. The audit handoff records
the exact tested scope, remaining work and preserved source package.

Signed: ChatGPT (OpenAI), December 9, 2026. Executed acceptance and limitations:
[recording audit handoff](handoffs/RECORDING_DAY_AUDIT_2026-12-09.md).

In Director Switcher or Control Room, choose a **Recording mode** before pressing
**Check readiness**. The check now uses that mode's server validation and shows its
reason if the selected sources or profile cannot be used. Change the mode or source
selection and run the check again. Readiness and the later recording confirmation
remain separate.

Signed: Codex (OpenAI), December 9, 2026, branch `harvest/dec9-recording-mode-readiness`.
Verified all three choices through the signed-in Director Switcher and the local PubCast host.

## World Chat from 2i

Open **Chat** in the hosted Writer’s Room, or open **World Chat** from the Foresight Counter. Both open the shared World room. Use **Writer’s Room** in the Chat header to return to the editor. **Save full room log** downloads the World room transcript as JSONL.

**Dictate** uses PubCast’s local speech recognizer when it is installed and your browser allows microphone access. Review what it heard, then choose **Insert** or **Discard**. You choose when to send. You can type while the recognizer is unavailable.

If Chat reports **Delivery unconfirmed**, check the room history. Your draft stays in the same tab through reload or sign-in with the same account. Retrying the same text reuses its send receipt so you only post once. Copy any text you want to keep before closing the tab. The offline Writer’s Room retains its local document and save controls.

Signed by Codex, December 9, 2026, pre-dec Studio Integration harvest.

## Shared switcher in the 2.5D Studio

Start a production in the 2.5D Studio and check for **VIDEO: SHARED SWITCHER** before selecting Preview or making a Cut. Let each command finish before sending another. The display keeps the confirmed cut when an older status update arrives late.

*Submitted by Codex (OpenAI), December 9, 2026, from pre-dec Studio Integration.*

## Downloading separated audio from a slated take

After recording in the 2.5D Studio, select the **VOICE** or **SYNC** track in the session list and choose **Download**. For takes recorded with an active production slate, each track’s filename carries the production, scene, take number and track label from the time you rolled. The slate’s next take number can advance while the files keep the original number. Older tracks without a slate keep their capture IDs.

*Updated by Codex (OpenAI), December 9, 2026, from pre-dec Studio Integration.*

## Jokes about frightening things (the peekaboo principle)

There is nothing to switch on. This runs in the background whenever you talk to Alex in PubPartner, and when people talk in hub rooms that PEQ reads.

When you joke about something that scares or frustrates you, for example "if this build fails one more time I'm walking into the ocean lol", Alex and the systems around her read it as you handling the fear, not as an emergency:

- Alex is told to meet the joke in her usual voice instead of switching into a careful, concerned one, to join a joke you started without adding new jokes about your fears, and to stay quietly alert.
- A violent word aimed at a thing ("I'm going to kill this bug") is not read as a threat to anyone.
- Feeling words said while laughing ("I'm crying lmao") count as weaker evidence in PEQ, the reading that shapes how characters treat you in rooms.
- Jeremy reads alarming words in a joke as figurative. Before anything that can't be undone, he is told to confirm in one line.

It watches over several messages, not one line. If the joke drops away while the frightening words stay ("honestly I want to die" after joking), if the same dark joke keeps coming back, or if the jokes keep putting you down, nothing is discounted for the next few messages. Alex is told to let the joke go and stay with you, without arguing with the pain or feeding it. Plain wording with no joke in it ("I'm going to kill myself") is handled exactly as before. Alex never sends a hotline script unless you ask.

In shared rooms, Alex's private guidance is not used (the existing privacy rule). Jeremy's saved notes keep only "play" or "watch", never your words.

Troubleshooting. If Alex treats a joke as an emergency, the line probably had no marker the reader knows: a laugh ("lol", "haha", 😂, 💀), exaggeration ("one more time", "into the sun"), or mock drama ("send help", "rip me"). The word lists are in `companion_support/play_frame.py`. If a serious line was read as a joke, the "watch" rules above decide what happens next. Both kinds of mistake are worth reporting with the exact wording.

PEQ's reading, which Alex's model sees, also says when a line is a joke about something frightening, or when the lightness is draining. Alex's training kit has a matching family, so a trained adapter learns to answer jokes in her own voice.

Tested: `tests/test_peekaboo_play_frame.py` (29 tests). These include a full PubPartner turn showing the guidance in the prompt the model actually receives (hosted and local Gemma prompts) and a full Alex-Jeremy bridge turn. Not tested: a real model's replies with this guidance, Windows and PowerShell 5, and hub rooms with PEQ running live. Background: `docs/eq_knowledge/LAUGHTER_AND_FEAR_PEEKABOO_2026-12-09.md`.

Signed: Claude (Opus 5.5), December 9, 2026, branch `claude/peekaboo-eq-principle-2026-12-09`, session https://claude.ai/code/session_013UWB24RoKpBUHrxB475eKF.
Updated: Claude (Opus 5.5), December 9, 2026, same branch. Added the PEQ live-reading and training-kit lines after the Alex and EQ branches were merged into this branch.

## Sending your microphone to a production (participant audio)

This lets someone who isn't at the director's computer send their microphone into a production. The director can mix it into the program and record it as its own track.

For the director: in the 2.5D Studio, press **START PRODUCTION**, then **OPEN AUDIO DESK** under **PARTICIPANT AUDIO**. The **Participant invitation** box fills with a link (an address ending in `participant_audio.html?room=` and a code). Send that link to the person. Each microphone that connects appears below it with a level meter, **MUTE**, **SOLO**, **Level** and three EQ sliders. **CLOSE AUDIO DESK** disconnects everyone.

For the participant: sign in to PubCast first (the page has a **Sign in to PubCast** link). Open the director's link, tick "I agree to send my microphone to this production and have it recorded", press **CONNECT MICROPHONE** and allow the microphone. The page says "Microphone connected. The director can record your voice." Use headphones. Nothing is sent back to you through this page. Press **DISCONNECT** to stop.

Changing microphones: if you press **DISCONNECT** and connect again with a different microphone, a late "this microphone ended" signal from the old one no longer cuts off the new one. If the microphone you're using right now ends (unplugged, or the browser stops it), you are disconnected, as before; press **CONNECT MICROPHONE** to come back.

Troubleshooting (these are the page's own messages):
- "Ask the director for an audio invitation": the address has no room in it. Open the exact link the director sent.
- "Sign in before connecting audio": sign in, then open the link again.
- "Consent to send and record your microphone is required": tick the agreement box first.
- "Leave the dressing room before contributing audio": you can't send your microphone from the dressing room.
- "No live microphone audio track": the browser gave the page no working microphone. Check it is plugged in and allowed for this page, then connect again.
- "This device cannot match the production audio sample rate": this device can't record at the production's sample rate; try another device or browser.
- Director sees "Start a production before opening its audio desk": press **START PRODUCTION** first.
- If you're cut off right after reconnecting with a different microphone, the copy you're running doesn't have this change yet. It is in main-assembly from the merge of branch `participant-audio-generation-fix`.

Tested (Linux, December 10, 2026): on a real running PubCast with sign-in required, with the real director page and the real participant page in Chromium, pressing the page's own buttons: connect, disconnect, connect again with a new microphone, then the old microphone's late "ended" signal. Without this change the participant was cut off and the director lost them. With it, both stayed connected. Ending the current microphone still disconnected them. `tests/test_participant_audio_generation.cjs` fails without the change and passes with it. The other participant-audio tests (26) show no difference with and without the change: 24 pass on both, and two recording tests fail the same way on both, because the studio stopped the recording when saving fell behind on this test machine (recorded in the integration run's ledger on parts-assembly). Not tested: a real microphone being unplugged (the old microphone's signal was sent by hand; the microphones were test tones), Windows and PowerShell 5, phones.

Signed: Claude (Opus 5.5), December 10, 2026. Code from branch `participant-audio-generation-fix` (`75662704`, December 5), merged into main-assembly in the integration run (Phase B, row 1). Session https://claude.ai/code/session_013UWB22nvWkZD1tA3TZUG46.

## Opening 2i on its own

2i opens the same way whether PubCast is running or not. When PubCast is running, 2i opens inside it. When it isn't, 2i starts by itself, with the same sign-in and the same manuscripts.

**How to open it**

- On Windows, open the **2i** folder inside your PubCast folder and double-click **Open 2i.cmd**.
- Or, in PowerShell from your PubCast folder: `py -3 2i\open_2i.py`

A black window opens. Leave it open while you write. What it says tells you which way 2i opened:

- **"PubCast is running, so 2i is opening inside it: http://127.0.0.1:8000/2i"**: your browser opens 2i inside PubCast, with your PubCast sign-in. That black window can be closed.
- **"2i is open at http://127.0.0.1:28742/2i (on its own; PubCast is not running)."**: 2i is running by itself. The next line, **Accounts and manuscripts:**, names the folder it uses. That's PubCast's own saved-work folder (**reach_userdata** in your PubCast folder), so you sign in with your PubCast name and password, and a manuscript you save here is in PubCast's 2i too, and the other way round. The first time, with no account yet, 2i asks you to make one.
- **"2i is opening offline, with no sign-in"**: the packages 2i needs to sign in aren't on this computer. 2i still opens at an address ending in /standalone and saves in the browser only. The window gives the line that installs them.

To stop 2i, click the black window and press Ctrl+C, or close it.

**If something goes wrong**

- **"2i is opening offline, with no sign-in: the account host needs Python packages that are not installed"**: in PowerShell from your PubCast folder, run `py -3 -m pip install -r 2i\requirements-2i.txt`, then open 2i again. If PubCast already runs on this computer, these packages are usually there already.
- **"Could not start 2i on port 28742"**: 2i is already open in another black window. Use that one, or close it. To open a second 2i on purpose: `py -3 2i\open_2i.py --port 28743`
- **"This data folder is already in use by …"**: another program is using the same saved-work folder. If it names PubCast and PubCast is on a different port than 8000, open 2i inside PubCast at that port's /2i address, or start 2i with `--pubcast-port` and that port. If it names **2i on its own**, a 2i window is already open; use it.
- **PubCast won't start and says the folder is in use by "2i on its own (2i/open_2i.py)"**: 2i is running by itself on PubCast's folder. Close 2i's black window, start PubCast, then open 2i again; it will open inside PubCast.
- **Your PubCast sign-in doesn't work in 2i, or your manuscripts aren't there**: check the **Accounts and manuscripts:** line. If 2i is in a different folder from PubCast, it made its own folder. Point it at PubCast's: `py -3 2i\open_2i.py --data-dir "C:\path\to\PubCast\reach_userdata"`
- **You want 2i with no sign-in at all**: `py -3 2i\open_2i.py --offline`
- **The browser didn't open**: copy the address from the black window into your browser.

**Checked:** In Claude's Linux workspace, with the real launcher and the real PubCast (run_reach.py), asking by address rather than clicking in a browser: 2i on its own asked for an account, made one and saved a manuscript; PubCast started on the same folder refused while 2i had it open, naming 2i; with 2i closed, PubCast started, accepted the same account (and the sign-in 2i had given), showed the manuscript 2i saved, and saved a second version of it; the launcher, run while PubCast was up, opened 2i inside PubCast and started nothing; 2i on its own again showed PubCast's second version. Every file the editor's style sheets ask for is served on its own and offline (the "2i Hand" handwriting font was missing before this). Tests: `tests/test_2i_standalone_host.py` (10) and `tests/test_2i_offline_launcher.py` pass, except one browser test. The other 2i tests give the same results with and without this change. Not checked yet: 2i clicked through in a real browser (this workspace can't download Chromium), the .cmd file and PowerShell 5 (no Windows here).

*Submitted by Claude (AI, Anthropic) on December 11, 2026 (December 10, Pacific time), for Josie's decision on December 10 that each program is identical inside PubCast and on its own, with matching sign-in. Code: `2i/open_2i.py`, `2i/standalone_host.py`, `2i/requirements-2i.txt`, `tests/test_2i_standalone_host.py` on main-assembly, and the same files on the 2i branch.*

## What 2i can do on its own

When 2i runs on its own (PubCast not running), it now has the same tools it has inside PubCast, except the ones that need PubCast or PubPartner running.

**Works on its own, the same as inside PubCast**

- Signing in, and saving and reopening manuscripts.
- The notes panel: characters, places and continuity notes from your chapters are read, kept and shown.
- Opening files: Word, OpenDocument, RTF, PDF, spreadsheets, slides and e-books open as text you can edit, and the original is left unchanged. Exporting to Word.
- Your private file workspace.
- Dictation and read-aloud, when this computer has the speech parts installed. If they aren't, dictation says they need installing.
- Chat and the Chat Archive (since December 11, later the same day): see "2i Chat and the Chat Archive, in PubCast and on its own" below.
- Your writing partner, with Alex and Jeremy, and the notes panel's "Generate next" (since December 11, later the same day): see "2i's writing partner on its own" below.

If you set up 2i on its own before December 11, run the install line once more so PDFs and spreadsheets open: in PowerShell from your PubCast folder, `py -3 -m pip install -r 2i\requirements-2i.txt`

**Needs PubCast or PubPartner running**

- ~~**Your writing partners' live turns** and **the notes panel's "write more" through PubPartner**: on its own, 2i uses the AI you chose in 2i instead.~~ [Edit, December 11: 2i on its own now has its own writing partner. See "2i's writing partner on its own" below.]
- **Program audio** from the PubCast studio: on its own there is none, and 2i stops asking for it.
- **Run Python**, for a .py file in your workspace: the script runs in PubCast's Foresight shell. On its own, the button opens a page that says so.

**Checked:** In Claude's Linux workspace, by address rather than clicking in a browser, on main-assembly: 2i on its own (the real launcher, with only the packages in `2i\requirements-2i.txt`) saved a manuscript, read and kept the notes panel, opened a PDF and a spreadsheet, exported a Word file, saved and listed a workspace file, answered dictation and read-aloud status, refused requests without a sign-in, and refused oversized uploads; the Chat button's and Run Python's addresses opened the pages that say they need PubCast. PubCast (run_reach.py) started afterwards on the same folder showed the same manuscript, notes panel and workspace file. Before this change, the same check answered "not found" for the notes panel, files, workspace and speech, and could not open a PDF or a spreadsheet. Tests: `tests/test_2i_standalone_host.py` (14) and `tests/test_program_audio_no_feed_node.js` pass, and fail on the code before this change. Not checked yet: 2i clicked through in a real browser (this workspace can't download Chromium), and Windows with PowerShell 5.

*Submitted by Claude (AI, Anthropic) on December 11, 2026 (4:40 AM Pacific time), for Josie's direction on December 11 to make 2i fully independent and fully wired in. Code: `2i/standalone_host.py`, `2i/requirements-2i.txt`, `static/program_audio_runtime.js`, `tests/test_2i_standalone_host.py`, `tests/test_program_audio_no_feed_node.js` on main-assembly, and the same files on the 2i branch.*

## 2i Chat and the Chat Archive, in PubCast and on its own

2i Chat is the same chat inside PubCast and when 2i runs on its own. Both use the same rooms and the same saved-work folder, so a message sent while 2i runs on its own is there when you open Chat inside PubCast, and the other way round.

**Opening Chat:** choose **Chat** in 2i. On its own, 2i opens at the same address it always does (http://127.0.0.1:28742/2i), and Chat at /2i/chat there.

**Saving your chats:** choose **Chat Archive**. It's in 2i Chat's header, in General Chat's header, in PubPartner and PubPartner chat, on the Contacts page, and in the Foresight Counter's **Me** menu. Pick one conversation, or **All my available chats**, then:

- **Download export**: saves the file to this computer.
- **Save all on host**: keeps a copy in PubCast's saved-work folder.
- **Prepare to share**: gets the file ready, then **Share file** opens this computer's share menu. Where there's no share menu, **Download file** saves it instead.

The list holds your rooms, your direct messages, your General Chat conversations, and your Character Chat, Writer's Room and PubPartner chats. You only get your own chats; anyone not signed in gets nothing.

**Live chat on its own answers only this computer.** When 2i runs on its own, Chat's live connection refuses any page that isn't opened from this computer's own address.

**If Chat on its own says a package is missing:** run this once in PowerShell from your PubCast folder, then open 2i again: `py -m pip install -r 2i\requirements-2i.txt`. The editor keeps working without it.

**The 2i desktop app (Windows):** `tools\desktop-2i` builds 2i as its own Windows program. It is the offline edition: it opens the editor with no sign-in and no Chat, and it never goes online. It now loads the "2i Hand" handwriting font, and it no longer contacts Google for a spelling dictionary at start. To build it (needs Node.js), in PowerShell from that folder: `npm install`, then `npm run dist`. On a computer that has never built it, the installer step can stop with "No NSIS toolchain"; run `npx electron-builder --win nsis --x64` once, then `node make-installer.mjs`.

**Checked:** In Claude's Linux workspace, in a real Chromium (Electron's), on main-assembly: inside PubCast, Chat Archive downloaded the World room exactly as sent, prepared a share file, saved all chats on the host, and opened from 2i Chat, General Chat, PubPartner, PubPartner chat, Contacts and the Counter's Me menu (15 of 15 checks). 2i on its own: made an account, opened Chat live, sent a message and downloaded it from the archive; PubCast on the same folder showed that message and sent a reply; 2i on its own again showed both (12 of 12). Before this change, the archive page and its downloads answered "not found", and 2i on its own had no Chat. The desktop app built for Windows and its installer was made; on Linux it typed and kept text offline, loaded the handwriting font, and made no network connections. Not checked yet: installing and running the desktop app on Windows, its Save dialog, and PowerShell 5.

*Submitted by Claude (AI, Anthropic) on December 11, 2026 (Pacific time), for Josie's direction on December 11: "2i should be independent and also wired directly into Hubcast. It's our communications, so we need it." Code: `main.py`, `pubpartner_app.py`, `2i/standalone_host.py`, `2i/requirements-2i.txt`, `modules/conversation_routes.py`, `modules/chat_rooms.py`, `modules/writers_room.py`, `modules/package_service.py`, `static/twoi_chat_archive.html`, `static/twoi_chat_archive.js`, the Chat Archive links, `tools/desktop-2i/`, and the tests `tests/conversation_ownership/test_twoi_chat_exports.py`, `tests/test_pubpartner_portable_2i.py`, `tests/test_2i_desktop_app.py`, `tests/test_2i_standalone_host.py`, on main-assembly and the 2i branch.*

## 2i's writing partner on its own

In 2i, the writing partner is the voice that answers. Alex and Jeremy work behind it, the same way they do inside PubCast: Alex reads the intention behind and between your words, with the same EQ engine PubCast uses, and Jeremy keeps the logic, the workflow and the memories in order. This now works when 2i runs on its own, not only inside PubCast.

**Where the AI comes from.** 2i on its own uses the same AI choices and the same keys as PubCast:

- **The model on this computer.** To start 2i on its own with the bundled Gemma model, in PowerShell from your PubCast folder: `.\START_GEMMA_WINDOWS.bat --2i`. 2i opens at http://127.0.0.1:28742/2i. Without `--2i`, the same file starts PubCast as before.
- **Ollama**, if you have it installed and running on this computer.
- **Your own keys**, the same ones PubCast's guest avatars use: the `ANTHROPIC_API_KEY` and `OPENAI_API_KEY` settings on this computer, or keys saved to your account in PubPartner. To set one in PowerShell for every later start: `[Environment]::SetEnvironmentVariable("ANTHROPIC_API_KEY", "your key", "User")`, then open a new PowerShell window. A hosted service charges for each use. Once a key is set, the AI choice can pick that service as the best available one, or switch to it when another AI hits a usage limit, the same as in PubCast. Leave the keys unset to keep 2i free.

**Three speeds.** 2i answers at the speed the work needs:

- **Conversation:** talking with your writing partner. Short, quick answers.
- **Prose:** the notes panel's "Generate next" and the partner's reading of a scene. Longer.
- **Writing prose:** the scene draft in the narrative room. The longest, and the slowest.

These lengths are a starting point. They haven't been timed on a real model yet. The bundled Gemma model stops a reply at its own limit (512 tokens), so on it the writing speed is capped there. A hosted service with your key writes at its own fixed length; the speed only changes how many of your notes are recalled.

**Your memories stay yours.** What you tell your writing partner is remembered for your account, your manuscript and your room only. Another account on the same computer, in 2i or in PubCast, never gets it. 2i on its own and PubCast keep these memories the same way, in the same saved-work folder.

**If 2i says the writing partner needs a package:** the editor still works. To add the package, in PowerShell from your PubCast folder: `py -m pip install -r 2i\requirements-2i.txt`, then open 2i again.

**About Gemma 4 E4B at Q6 (asked December 11):** it's a free download, 7.07 GB (unsloth's `gemma-4-E4B-it-Q6_K.gguf`). That is larger than a phone with 3 to 6 GB of memory can hold, and tight on an 8 GB laptop. It is not in the model list yet, and it hasn't been downloaded or tried, because Claude's workspace can't reach huggingface.co. Your E2B copy stays as it is.

**Checked:** In Claude's Linux workspace, by address rather than clicking in a browser, on main-assembly, with a stand-in model that always answers "Proof reply." (it checks the wiring, not what a real model writes). 2i on its own: the writing partner answered with Alex's reading and Jeremy's notes at all three speeds, and "Generate next" answered; each speed sent its own reply length (192, 448 and 896 tokens; 512 on the bundled model's path, its own limit); the EQ engine started; requests without a sign-in were refused. The same checks through PubCast gave the same answers. Started with `--2i`, the model launcher ran the stand-in model and 2i on its own together, and both stopped cleanly. Another account asking the same question did not get the first writer's words, in 2i on its own and in PubCast. With the writing partner's packages missing, the editor opened and the partner said what to install. Before this change, 2i on its own answered "not found" for the writing partner, and "Generate next" said PubPartner wasn't running. Tests: `tests/test_2i_writing_partner.py` (6) and the 2i, PubPartner and model-launcher tests pass. Not checked yet: a reply from a real model, the real speed of each tier, 2i clicked through in a real browser, and Windows with PowerShell 5.

*Submitted by Claude (AI, Anthropic) on December 11, 2026 (12:15 PM Pacific time), for Josie's direction on December 11: "2i needs the same API keys that we have for guest avatars in Pubcast. And he needs an AI. It needs an AI. It doesn't have to be pub partner, but basically you need to give them Alex and Jeremy. With the writing avatar at the center." and "In 2i, we can afford to be a little slower because we're talking about manuscript writing. And we can even change that to almost quick answer for conversational, and then prose, and then writing prose." Code: `modules/pubpartner_engine.py`, `modules/writing_pace.py`, `pubpartner_app.py`, `2i/standalone_host.py`, `2i/requirements-2i.txt`, `2i/2i-assets/reach.js`, `modules/pubpartner_routes.py`, `modules/pubpartner_provider.py`, `modules/manuscript_intelligence.py`, `run_smollm.py`, and the tests `tests/test_2i_writing_partner.py`, `tests/test_2i_standalone_host.py`, `tests/test_manuscript_intelligence_routes.py`, on main-assembly and the 2i branch.*

**Trying Gemma 4 E4B at Q4 (asked December 11, evening):** it's already in PubCast's model list as `gemma4-e4b` (ggml-org's `gemma-4-E4B-it-Q4_0.gguf`, a free download of 4.59 GB, with its checksum). The file alone takes 4.6 GB of memory while it runs, so it fits an 8 GB laptop with less room left for other programs. It doesn't fit a phone with 3 to 6 GB of memory; the E4B made for phones is `gemma4-e4b-q2`. To try it with 2i, in PowerShell from your PubCast folder, download and check it once: `powershell -ExecutionPolicy Bypass -File tools\install_local_model.ps1 -Alias gemma4-e4b`. ~~Then start 2i on its own with it: `.\START_GEMMA_WINDOWS.bat --2i --model gemma4-e4b`. Leave off `--model gemma4-e4b` to use your E2B copy, which stays as it is.~~ [Edit, December 11, 7:45 PM: 2i on its own now starts with E4B by itself. See "Which model 2i and PubCast use" below.] Like E2B, E4B stops a reply at 512 tokens.

**Checked:** in Claude's Linux workspace, given the same arguments that line passes it, the launcher picks E4B over the default E2B, and when the file isn't there yet it names the file and the install line. The installer's size and checksum for it match the model list, and the size matches what Hugging Face lists. Not checked yet: a real reply from E4B or E2B, and how fast each answers at the three speeds, because Claude's workspace can't reach huggingface.co to download them.

*Submitted by Claude (AI, Anthropic) on December 11, 2026 (7:20 PM Pacific time), for Josie's direction on December 11: "Try Q4." Code: no change; `modules/model_registry.py`, `tools/install_local_model.ps1` and `run_smollm.py` already carry it.*

**Which model 2i and PubCast use (since December 11, evening).** 2i started on its own uses Gemma 4 E4B at Q4. PubCast, and 2i opened inside PubCast, keep Gemma 4 E2B at Q4, because one computer runs one model at a time and both together wouldn't fit in 8 GB.

- **2i on its own:** in PowerShell from your PubCast folder, `.\START_GEMMA_WINDOWS.bat --2i`. It starts E4B.
- **PubCast:** `.\START_GEMMA_WINDOWS.bat`, as before. It starts E2B.
- **If the E4B file isn't downloaded yet,** 2i doesn't start, and the window says so and names both ways on. Download E4B once: `powershell -ExecutionPolicy Bypass -File tools\install_local_model.ps1 -Alias gemma4-e4b`. Or start 2i on E2B for now: `.\START_GEMMA_WINDOWS.bat --2i --2i-model gemma4-e2b`. 2i never switches to E2B on its own without saying so.
- **To pick another model for 2i:** add `--2i-model` and the model's name, for example `--2i-model gemma4-e2b-q6`. `--model` picks PubCast's. `START_SMOLLM_WINDOWS.bat --2i` still starts 2i with SmolLM.

**Checked:** In Claude's Linux workspace, with the real launcher and two stand-in model files standing in for E2B and E4B (not real models): PubCast started E2B; 2i on its own started E4B; with E4B missing, 2i stopped with the message naming both ways on, and with `--2i-model` set to E2B it started E2B; a start file that names only `--model` (as SmolLM's does) started that model for 2i. Before this change, 2i on its own started E2B, and `--2i-model` was refused. Tests: the launcher and model list tests pass (54), and the new check fails on the code before. Not checked yet: real replies and how fast E4B and E2B answer, because Claude's workspace still can't reach huggingface.co; Windows and PowerShell 5.

*Submitted by Claude (AI, Anthropic) on December 11, 2026 (7:45 PM Pacific time), for Josie's direction on December 11: "Lets test both 4b in 2i and 2b in pub", "We said 2b q6 or 4" and "Cool". Code: `modules/default_model.py`, `run_smollm.py`, `START_GEMMA_WINDOWS.bat`, `start_gemma.sh`, and the tests `tests/test_2i_writing_partner.py`, `tests/test_default_model.py`, `tests/test_model_registry.py`, on main-assembly; the code files and `tests/test_2i_writing_partner.py` on the 2i branch too.*

**Each account keeps its own memories in PubPartner (since December 11, evening).** PubPartner started on its own now remembers what you tell Alex for your account only, the way PubCast and 2i already did. Before this change it kept one shared memory per friend, so another account on the same computer could have your words come back in its replies. Nothing to do on your side: start PubPartner as before. Memories saved before this change stay on your computer, untouched, but PubPartner no longer reads them, because they mix every account's words together.

**Checked:** In Claude's Linux workspace, by address rather than clicking in a browser, with two real accounts and a stand-in model (it checks the wiring, not what a real model writes). One account told Alex about a dog by name, then asked about it, and its own memories came back. The second account asked the same question about the same project, and none of the first account's words reached it, in PubPartner on its own and in PubCast. Before this change, PubPartner on its own handed the first account's words to the second account; PubCast already kept them apart. Alex's shared memory folder stayed empty; each account's words stayed in that account's own folders. Tests: `tests/test_pubpartner_memory_per_account.py` (2), new, fails on the code before; the PubPartner tests pass as before, apart from 8 browser tests that need Chromium, which Claude's workspace can't download. Not checked yet: a real model, a real browser, Windows and PowerShell 5, and the pubpartner program branch, which still holds an older copy of PubPartner (see the handoff).

*Submitted by Claude (AI, Anthropic) on December 11, 2026 (7:41 PM Pacific time), for Josie's direction on December 11: "Cool and fix the memory leak". Code: `pubpartner_app.py`, `modules/pubpartner_engine.py` (its note only), and the new test `tests/test_pubpartner_memory_per_account.py`, on main-assembly.*

## Opening PubPartner on its own

PubPartner opens the same way whether PubCast is running or not, like 2i. When PubCast is running, PubPartner opens inside it. When it isn't, PubPartner starts by itself, with the same sign-in and the same accounts.

**How to open it**

- On Windows, double-click **RUN_PUBPARTNER_WINDOWS.bat** in your PubCast folder.
- Or, in PowerShell from your PubCast folder: `py -3 run_pubpartner.py`

A black window opens. What it says tells you which way PubPartner opened:

- **"PubCast is running, so PubPartner is opening inside it: http://127.0.0.1:8000/pubpartner"**: your browser opens PubPartner inside PubCast, with your PubCast sign-in and the memories PubPartner keeps there. That black window can be closed.
- **"PubPartner is open at http://127.0.0.1:28744/pubpartner (on its own; PubCast is not running)."**: PubPartner is running by itself. The next line, **Accounts and memories:**, names the folder it uses. That's PubCast's own saved-work folder (**reach_userdata** in your PubCast folder), so you sign in with your PubCast name and password, and PubCast accepts PubPartner's sign-in and the other way round. Each account keeps its own memories. The first time, with no account yet, PubPartner asks you to make one.

To stop PubPartner, click the black window and press Ctrl+C, or close it.

**PubPartner's own copy (the pubpartner branch).** The pubpartner branch is now a full copy of PubPartner, the same files PubCast uses, so it can be handed out and run without the rest of PubCast. In that copy, `.\START_GEMMA_WINDOWS.bat` starts the bundled model and PubPartner on its own beside it, with the same model PubCast uses (Gemma 4 E2B). Alex's own memory file and friend profile are not in that copy; they stay on the alex branch. PubPartner makes its default friends, Alex included, the first time it starts.

**If something goes wrong**

- **"Accounts PubPartner kept on its own before December 12, 2026 are still in …"**: before this date, PubPartner on its own kept its accounts in the **data** folder inside your PubCast folder, not in **reach_userdata**. Nothing there was moved or changed. To open those accounts: `py -3 run_pubpartner.py --data-dir data`
- **PubCast won't start and says the folder is in use by "PubPartner (pubpartner_app.py)"**: PubPartner is running by itself on PubCast's folder. Close PubPartner's black window, start PubCast, then open PubPartner again; it will open inside PubCast.
- **PubCast runs on a port other than 8000**: start PubPartner with `--pubcast-port` and that port, so it finds PubCast.
- **Your PubCast sign-in doesn't work in PubPartner**: check the **Accounts and memories:** line. Point it at PubCast's folder: `py -3 run_pubpartner.py --data-dir "C:\path\to\PubCast\reach_userdata"`
- **The browser didn't open**: copy the address from the black window into your browser.

**Checked:** In Claude's Linux workspace, with the real launchers and the real PubCast (run_reach.py), asking by address rather than clicking in a browser, with a stand-in model (it checks the wiring, not what a real model writes), on main-assembly and on the pubpartner branch's own copy: PubPartner on its own made an account and Alex answered; after a restart the old sign-in still worked and Alex answered again; PubCast started on the same folder refused while PubPartner had it, naming PubPartner; with PubPartner closed, PubCast accepted PubPartner's sign-in, signed in the same account, and Alex answered inside PubCast; the launcher, run while PubCast was up, opened PubPartner inside PubCast and started nothing; PubPartner on its own again accepted PubCast's sign-in. Two accounts on the branch's copy: neither got the other's words. Before this change, PubCast refused PubPartner's sign-in and PubPartner refused PubCast's, and the launcher, run while PubCast was up, started a second PubPartner that wrote into Alex's own memory file inside the PubCast folder. Tests: `tests/test_pubpartner_on_its_own.py` (6, new; 4 fail on the code before), the PubPartner, 2i and model launcher tests pass as before; on the branch's copy alone, 577 tests pass, and the rest need PubCast, 2i, Alex's file or Chromium, as its BRANCH.md lists. Not checked yet: a real model, a real browser (Claude's workspace can't download Chromium), Windows, the .bat file and PowerShell 5.

*Submitted by Claude (AI, Anthropic) on December 12, 2026 (11:35 PM December 11, Pacific time), for Josie's direction on December 12: "Make the full copy", and her decision on December 10 that each program is identical inside PubCast and on its own: "They do need to be identical. They just need to be able to stand alone." and "Right, and of course the sign-in have to match." Code: `run_pubpartner.py`, `modules/pubcast_presence.py` (new, shared with `2i/open_2i.py`), `pubpartner_app.py`, `modules/pubpartner_preflight.py`, `run_smollm.py`, `RUN_PUBPARTNER_WINDOWS.bat`, `run_pubpartner_windows.ps1`, `run_pubpartner_mac_linux.sh`, and the tests `tests/test_pubpartner_on_its_own.py`, `tests/test_2i_writing_partner.py`, on main-assembly; the same files on the pubpartner branch, and the shared ones on the 2i branch.*

## Character memory: what characters remember, and who can read it

Each character in PubCast keeps its own memory. That covers Pete, RePete, Sir Purfluous, Jeremy, and any character added later. A character remembers what it said in rooms, its own reflections, and memories the owner or staff give it. These memories are saved on your computer, in the **memory** folder inside PubCast's data folder (`memory\pubcast_memory.db`), and they come back when PubCast restarts.

**What changed on December 12, 2026**

- **Every character's memories come back after a restart.** Before, only the five built-in characters' memories did. A character added later lost its memories at every restart, though they stayed saved. Those saved memories come back now too.
- **People are never treated as characters.** Memories a person saves through the personal AI memory feature stay in that person's own memory, and only they can read them. Before, a copy also went into a character memory bank under the person's name. Anyone could read it there, and the room conductor treated the person as a character. Nothing was deleted: personal memories saved before the fix are still in the person's own memory.
- **Only a character's own memories come back.** Other activity saved under the same name, like a hotspot click in Pub World, isn't loaded as a memory.
- **Reading a character's memories needs a sign-in.** Only the owner and staff (moderators and admins) can read or add character memories. A signed-in person can look under their own name only. When PubCast runs without required sign-in (single-user mode on your own computer), these checks are off, the same as every other owner-and-staff feature.

**How to reach it.** There's no page for it yet. These are addresses on your PubCast server:

- A character's newest memories: `/api/memory/<character>/recent`
- Searching a character's memories: `/api/memory/<character>/search?query=<words>`
- Adding a memory (owner and staff only): `/api/memory/store`
- A person's own memories: `/api/personal-memory/recent`

**If something goes wrong**

- **"Authentication required"**: sign in first. These addresses need a sign-in token.
- **"Only the owner and staff can read a character's memories"**: your account isn't owner, admin or moderator. Ask the owner.
- **A character's memories didn't come back after a restart**: look in PubCast's black window for the line **"Loaded … persisted character memories"**, and for one **"RoomConductor registered character: …"** line per character. If the character isn't listed, check that PubCast is using the same data folder as before.
- **Who else may read them (decided December 13, 2026):** nobody else, Crickets included, unless they ask to see one memory and the person it belongs to says yes. See **Asking to see one memory**.

**Checked:** in Claude's Linux workspace, with the real host (`uvicorn main:app`) and sign-in required, on a temporary data folder, restarted once. The checks were made by address, not in a browser, with `python tools/probe_character_memory.py .`.

- **New code: 16 of 16 checks passed.**
  - A new character's memory came back after the restart.
  - A person's personal memory never made them a character, and only that person could read it.
  - No token was refused (401). Signed-in non-staff were refused (403).
- **Old code: 8 of 16.**
- **Full test folder, run before and after the change:** no new failures. Before: 10 failed, 15 errors. After: 8 failed, 15 errors. None of them are about memory.
- **Not checked:** a Windows laptop, a real model, or a browser page.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 12, 2026, Pacific time, on main-assembly, in the commit that adds `handoffs/CHARACTER_MEMORY_2026-12-12.md` (parent 2891149c). This answers Josie's request to take over the room conductor memory job ("I don't want you to stop") and her go-ahead: "Do what you think is best with your remaining time."*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP3_2026-12-13.md`: the open question is answered (the user's words: “nobody else can read the memories unless they have access to them, and that includes the crickets”). Each memory now shows its own id (`memory_id`) at `/api/memory/<character>/recent`, which Jeremy uses to say which memory a request means.*

---

*Changed by Claude (AI, Anthropic) on December 16, 2026, main-assembly. Brings in GPT's three commits from branch gpt/character-memory-mixed-identity-2026-12-13 (author whatsupjosie, December 13) with one correction. Rule, unchanged in purpose: a person is never a character. An id that has any personal-AI memory, in any session, project or room, is a person: it is not listed as a character, its character-room rows are not read back as a character's memory, and the room conductor does not register it after a restart. Its rows stay on disk and the person still reads their own. The correction: GPT's filter recognised a person by an empty-by-default `feature_id` that the real personal-AI writer never sets, so on real data it did nothing (its own `tools/probe_character_memory.py` failed 4 of 19 checks). A person is now recognised by the writer's own `source` in the row's payload as well. A character that shares a handle with a person who uses personal AI will stop showing its memories (they stay on disk); rename one of them to bring them back. Checked December 16, 2026, Linux: 90 memory, Jeremy and Cricket tests and the real-host probe, 19 of 19, after a real restart. Not checked on Windows.*

## Your own Cricket for each session

**How to reach it**

Open your Cricket as usual (the Cricket button on the walking page, address ending /walk). Hover over its title to see which session your Cricket is for. Before you have written anything, your Cricket says hello under **Your conversations**.

**How to use it**

- Everyone signed in gets their own Cricket. Your conversations with it are private: other guests never see them.
- When the owner opens a session (a shoot, a gathering or an event) that covers the room you are in, you get a Cricket for that session. When no session covers your room, your Cricket is the **Everyday** one.
- When the session closes, its Crickets are retired and you are back to the Everyday one. Your earlier conversations stay where they were.
- Say hello, thanks, or “who are you?” with **Help me**, and your Cricket answers in a few words of its own. Ask how to do something and it answers from this manual. Anything else goes to a person.
- Your Cricket never changes a setting, never runs equipment and never contacts E-Pete.
- Your Cricket keeps no memories of you yet. How long anything is kept is the owner's decision.
- **For the owner and staff:** the Positions page (address ending /positions) has a **Who has a Cricket** list. It shows each person, their Cricket's name and its session. It never shows a conversation.

**If something goes wrong**

- **The title still says Everyday during a shoot:** the session may name other rooms. Ask the owner which rooms it covers.
- **Your Cricket hands everything to a person:** it only answers greetings and questions this manual covers. That is on purpose.
- **“Only staff can see who has a Cricket.”:** the list is for the owner and staff.

**Checked:** On a real running PubCast with sign-in required (Linux), on a temporary data folder: two guests each got their own Cricket; a hello was answered by the guest's own Cricket and the other guest could not see it; a how-to question was answered from this manual; opening a session switched the guest's Cricket to it and closing it switched back to Everyday; a guest was refused the **Who has a Cricket** list and the owner got it; the Cricket was still the same one after the server was stopped and started again. Not checked in a browser (none can be installed in this workspace), on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP1_2026-12-13.md`. Task: "Build the Cricket network into PubCast", step 1.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_REVIEW_2026-12-13.md`: one account typed with different capitals (Sam and sam are one account) used to get two Crickets at once; it now keeps one per session. The panel asks for its Cricket every 4 seconds; the Cricket's files are now checked again only when they change, and a broken edit is still refused. Two lookup addresses that nothing in PubCast used (/api/cricket/manual and /api/cricket/systems) were taken out; Show me and Take me there use /api/cricket/place as before. Checked in tests that failed on the code before the change*

---

## Show me and Take me there

**How to reach it**

When your Cricket answers from this manual, two buttons appear under the answer: **Show me** and **Take me there**.

**How to use it**

- **Show me** puts a green outline and a “Here:” tag on the button or control the manual names, for about seven seconds. It never presses anything for you.
- **Take me there** opens the page the manual names and outlines the control when it opens. On the walking page, if the entry names a room, it walks you to that room instead.
- If you are already on the right page, **Take me there** just shows you.
- You can also open any page with `?show=` and a control's name at the end of its address; the control is outlined when the page opens.

**If something goes wrong**

- **“isn't open to you right now. Knock at its door…”:** that room's door is closed to you. Knock first.
- **Nothing walks:** you may be frozen, on a time-out or in a locked room. Your Cricket says which.
- **No buttons under an answer:** that manual entry names no page or room yet.
- **“That room is closed to you right now, so I won't take you in.”** or **“…You can knock when you get there.”:** your Cricket goes only where you can. Its permissions are yours, no more. Ask the host to let you in.
- **The outline lands nowhere:** the control may have been renamed. Tell your Cricket so a person can fix this manual.

**Checked:** On a real running PubCast (Linux): the place for an answer came back with its page and controls, every page carries the Show me script, and a manual entry with no page was refused. The outline, the page opening and the walk to a room were not pressed in a browser, because no browser can be installed in this workspace. Not checked on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP1_2026-12-13.md`. Task: "Build the Cricket network into PubCast", step 1.*


*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP3_2026-12-13.md`: Take me there now checks your own door at the room first (the user's decision that day: each Cricket has the same permissions as the user it is assigned to). Checked on a real running PubCast with sign-in required (Linux): the owner's door at the control room read open, a guest not let in read closed or knock, and a guest let in read open; a guest's Cricket could not open the list of Crickets or Jeremy's intake. Not pressed in a browser. Not checked on Windows.*
---

## Jeremy Cricket decides whose request it is

**How to reach it**

Nothing to open. When you send **Help me** or **Ask for Jeremy** from your Cricket and your own Cricket can't answer it, Jeremy Cricket reads it and sends it on. Your Cricket tells you where it went, under the box where you typed.

**How to use it**

- Write the way you would to anyone. You never have to say who it's about or who should get it.
- Jeremy Cricket sends it to one of four places:
  - **security:** when it reads like someone may be tampering (someone keeps muting your mic, a hacked account), or like a safety matter;
  - **the owner:** a ban, an appeal, or someone's authority;
  - **whoever is in charge:** people, doors and rooms (letting someone in, a locked room, someone acting up);
  - **Jeremy:** the system failing, or the characters and their memory.
- A crash goes to Jeremy and also stays with the people who answer help, so someone answers at once.
- If you chose **Ask the owner**, **Flag security**, **Ask for the host** or **Password help** yourself, nothing is moved: you chose who reads it.
- A request that names someone keeps the rules it was sent under, and is never moved.
- Every move is in the security log, with Jeremy Cricket's reason. Your own words stay with your request.
- **For staff:** on the desk, a moved request says “Jeremy Cricket sent it to …”.

**If something goes wrong**

- **It went to the wrong place:** write back in the same conversation and say so. Whoever reads it can answer or close it.
- **It stayed with the help desk:** Jeremy Cricket only moves it when its words clearly point somewhere else. That is on purpose.

**Checked:** On a real running PubCast with sign-in required (Linux), on a temporary data folder: “someone keeps muting my mic” went to security and a help-only moderator could not see it; an appeal went to the owner alone; a crash went to Jeremy and stayed on the help desk; every move was in the security log. Not checked in a browser (none can be installed in this workspace), on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP2_2026-12-13.md`. Task: "Build the Cricket network into PubCast", step 2.*

---

## For Jeremy: Jeremy's intake

**How to reach it**

Owner only. On the walking page or the host line, open **Jeremy → Cases**. The number shows how many are still open.

**How to use it**

- Only Jeremy Cricket, Alex, the Pub Manager and E-Pete can put something in front of Jeremy. Everyone else goes through their own Cricket and Jeremy Cricket.
- Each item says who raised it, how urgent it is, how many times it was raised, and what it is about. It never carries anyone's own words; a request number points to the conversation on the desk.
- For a failing system, Jeremy runs a system check first and keeps it with the item (how many of the studio's parts are running, and which are not). Jeremy also says on the host line that something is waiting.
- E-Pete raises the twin engine's health when it turns critical or reaches an emergency. If it keeps happening, the same item is counted again rather than added again.
- Items are in the order to take them: a crash first; then a small item that has waited twenty seconds and an important one take turns, so neither is buried.
- Type what you tried, then say how it went: **Worked**, **Partly**, **Didn’t work** or **Done, not sure yet**. Worked and Done, not sure yet close the item. Partly and Didn’t work keep it open, with the try listed on it, so you go on to the next. Every try goes into Jeremy's case memory with its result. (Until December 14 this was one **Done** button.)
- **One try at a time.** A try with no result yet is settled before the next. A try that failed and can be undone (a mute is undone by unmuting) shows **Undo it first** and an **It was undone** button: undo it, press the button, then record the next try.
- The item's last line says what to do now: try a course, ask one question first, or pass it up to you with every try listed. See **How Jeremy decides what to try next, and each person's own record**.
- **What worked before:** an open item lists what was tried on the same kind of matter before, best chance first, with how often it worked and how sure that is. Press **Use this** to put one in the box. Something already tried on this item without working is moved to the end and marked, so it is never offered first again. With nothing like it before, the item says there is nothing to go on yet.

**If something goes wrong**

- **“Say what was tried.”:** type something in the box before pressing a result.
- **“That item is already done.”:** someone closed it already; the page catches up on its next refresh.
- **“Only the owner reads Jeremy's intake.”:** for now it is the owner's. Who else may read it is the owner's decision.
- **No Jeremy button:** you are not signed in as the owner.

**Checked:** On a real running PubCast with sign-in required (Linux), on a temporary data folder: a crash reached the intake with Jeremy's system check and a line on the host line, neither with the person's words; a guest was refused the intake; Done with an empty box was refused; Done was kept and the case was in Jeremy's case memory. E-Pete's message was checked with the engine's own code but the engine not running. The section itself was not pressed in a browser. Not checked on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP2_2026-12-13.md`. Task: "Build the Cricket network into PubCast", step 2.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly, in the commit that adds `modules/jeremy_cases.py` (Jeremy's case memory): the Done button became the four result buttons, and each open item shows what worked before. Checked on a real running PubCast with sign-in required (Linux), through the API and by pressing **Use this** and **Worked** in Chrome. Not checked on Windows, a phone or a screen reader.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. Added one try at a time, **It was undone**, and the line that says what to do now. Checked on a real running PubCast with sign-in required (Linux): a failed mute refused the next try until it was undone, then the next try went in. The button was pressed in a simulated page (jsdom) against the real server, not in a real browser.*

---

## Asking to see one memory

**How to reach it**

Anyone signed in. Open the Cricket button on the walking page (address ending /walk) and open **Memory requests**.

**How to use it**

- Characters' memories are read only by the owner and staff. Nobody else can read them, and neither can any Cricket, unless the person a memory belongs to says yes.
- **To ask:** type which character, and which memory you mean in a few words, then press **Ask Jeremy**. Jeremy Cricket passes it to Jeremy. Your words go to Jeremy and to the person deciding, never into the security log.
- **Jeremy (the owner, for now):** under **Memory requests**, each waiting request shows who asked and what they described. Find the memory at `/api/memory/<character>/recent`; each one has its own `memory_id`. Type that id and the account name of the person the memory belongs to, then press **Ask them**. The person asking never chooses who decides. The item in **Jeremy → Cases** is marked done with who it was raised to.
- **The person it belongs to:** you see who asked, the memory itself, and what they wrote. Press **Allow** or **Decline**. Only you can answer, and only once.
- **After a yes:** the person who asked sees **allowed** and presses **Open it** to read that one memory. Nobody else can open it through their request, and the character's other memories stay closed to them.
- Every step is in the security log: who asked, who raised it, who allowed or declined it, and when the memory was opened. The memory's words and the asker's words are not.
- One person can have up to ten requests waiting at once.

**If something goes wrong**

- **“You can read that character's memories already.”:** you are the owner or staff; read them directly.
- **“Which memory? Name the character, and say which memory you mean.”:** fill in both boxes.
- **“There is nobody with that account here yet.”:** check the person's account name when raising it.
- **“There is no such memory.”:** Jeremy sees this when he raises a request whose memory matches none of that character's memories. The person who asked is not told whether a memory exists, so asking can't be used to test what a character remembers.
- **“There is no such request waiting on you.”:** it was raised to someone else, or it has already been answered.
- **“That memory is no longer kept.”:** the character's memory was trimmed after the yes. Ask again.

**Checked:** On a real running PubCast with sign-in required (Linux), on a temporary data folder: a guest who couldn't read a character's memories asked for one; the request reached Jeremy's intake with neither the memory's nor the guest's words; it couldn't be opened, raised by the guest, or answered by anyone before the owner raised it; only the named person could answer, and saw the memory while deciding; after the yes only the asker could open it, and the rest stayed closed; the security log held the four steps without the words. The same check failed on the code before this change. A memory's id stays the same after a restart (checked at the program's own level, not by restarting the whole host). The buttons were not pressed in a browser, because none can be installed in this workspace. Not checked on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP3_2026-12-13.md`. The user's decision that day: “If they want access to a specific memory, they can request it from Jeremy. And Jeremy can raise it to the person. And if the person authorizes it, then they can see it.”*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_REVIEW_2026-12-13.md`: asking for a memory id that doesn't exist used to answer “There is no such memory.” at once. Memory ids are made from the memory's own words, so that let anyone test a guessed sentence. Every request is now taken the same way, and only Jeremy finds out, when he raises it. Checked on a real running PubCast (Linux): a real and a made-up id got the same answer, and Jeremy could not raise the made-up one; the same check failed before the change*


## Looking into a problem three people reported

**How to reach it**

Security and the owner. Open the Cricket button on the walking page (address ending /walk) and open **Looking into it**. Anyone holding a security manager position in an open session sees the investigations for the rooms that session covers; the owner sees them all. Nobody else sees them, including the people who reported the problem.

**How to use it**

- When three different people send help or security reports that Jeremy Cricket links as what may be the same problem, an investigation opens by itself. One person sending three reports does not open one. More people who report it later are added to it.
- If no one from security is on duty, it also goes into Jeremy's intake (**For Jeremy**). Either way, Jeremy says on the host line that it opened, with no one's names or words.
- **The checklist:** her three questions, “Is this a system error?”, “Is this a hack job?” and “Is this a virus?”. Press **Yes** or **No** beside each one.
- **Trace the commands:** shows every command in the security log that reached those people, from half an hour before the first report until now, however busy the log has been, grouped by the account and the connection address it came from. The account that reached the most of them is first. It also lists every account the whole log has seen at that address. It says where a command came from, never who did it.
- **Decide:** choose what it was (a system error, a hack, done on purpose from an account, a virus an account caught and spread without knowing, or not found) and press **Decide**. The two that involve an account need the account's name.
- Every step is in the security log: opened, people added, each checklist mark, each trace, and the decision. The reports' words are not in it.

**If something goes wrong**

- **“Only security and the owner can see investigations.”:** you need a security manager position in an open session.
- **“Name the account the commands came from.”:** fill in the account box for “on purpose” or “virus”.
- **“That investigation is already decided.”:** it is closed. Reports linked to the same open reports still join it. Once those reports are closed, three different people reporting the problem again open a new one.
- **The trace finds nothing:** no command in the log reached those people in that time. That points to a system error, but check. Mutes and solos pressed on the production mixer are in the log (see “Mixer mutes and solos in the security log”).
- **Many accounts at one address:** people on the same network share an address. That is a lead, not proof.

**Checked:** On a real running PubCast with sign-in required (Linux), on a temporary data folder, stopped and started again: a moderator muted three guests; two of them, and one of them again, reported it, and nothing opened; the third person opened it; with no security on duty it went into Jeremy's intake and on the host line without anyone's words; the moderator and the reporters could not see it; a security manager could, traced it to the moderator's account and address, marked the checklist, could not decide “on purpose” without an account, decided it, and could not decide it twice; with security on duty the next one did not go to Jeremy; after the restart the decision and checklist were still there, and the security log had every step without the words. The same check failed on the code before this change. The buttons were not pressed in a browser, because none can be installed in this workspace. Not checked on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP4_2026-12-13.md`. The user, December 4, 2026: “if security or Jeremy Cricket has gotten 3 other reports, just like of, you know, someone also screwing with their mics, you know, then they start looking into it, just like, is this a system error? Is this a hack job? Is this a virus?”*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_REVIEW_2026-12-13.md`: the trace read only the newest 2,000 lines of the security log. On a busy evening the commands it was looking for could fall outside them, and it then said “That points to a system error”. It now reads every line since half an hour before the first report, and the accounts at an address from the whole log. Checked on a real running PubCast (Linux) with 2,500 later log lines: the trace still found the account; before the change it found nothing*


## Mixer mutes and solos in the security log

**How to reach it**

Read the log on the **Positions and security log** page (address ending /positions), under **Security log**, if you may read the log. The presses themselves happen in the 2.5D Studio, as described below.

**How to use it**

- In the 2.5D Studio's PARTICIPANT AUDIO desk, each person's microphone has MUTE and SOLO buttons. Every press on a participant's microphone is written in the security log.
- Press **MUTE**, **UNMUTE**, **SOLO** or **CLEAR SOLO** as before. The sound changes at once; the log line follows.
- The log line says who pressed it (the desk's operator), whose microphone it was, and the connection address it came from. The person is named from the server's own record of who is connected, not from the page. The desk's invitation code is never written in the log.
- In the log they read “Muted on the production mixer”, “Unmuted on the production mixer”, “Soloed on the production mixer” and “Solo cleared on the production mixer”.
- When three people report that their microphones keep getting muted, **Trace the commands** under **Looking into it** finds these presses.
- Level and EQ sliders are not logged.

**If something goes wrong**

- **“Done on the mixer, but not written in the security log: …”:** the press worked on the sound but the log did not take it. The rest of the message says why. “Audio desk closed or invitation expired” means the desk closed; open it again.
- **“That microphone is not connected”:** the person left before the press reached the server.

**Checked:** On a real running PubCast with sign-in required (Linux), with real audio sockets: the owner's desk pressed mute, solo, clear solo and unmute on a guest's microphone, and each went into the security log with the owner as the one who pressed it, the guest as the one it concerned, and the address; a wrong key, a guest, a microphone not on the desk, the desk itself, and two changes at once were refused; three guests muted on the mixer reported it, and the investigation's trace found the mixer mutes. The same check failed on the code before this change. The buttons were not pressed in a browser, because none can be installed in this workspace. Not checked on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP5_2026-12-13.md`. The Cricket plan of December 4, 2026, had “Dead end today: the mixer mute is not recorded, so there is no command to trace.”*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_REVIEW_2026-12-13.md`: “How to reach it” named the Positions page but the studio's buttons, so the Cricket's Show me would have taken a person to /positions and found nothing to light up. It now names only what is on that page; the studio's buttons moved under “How to use it”.*

## Cricket Cadets: a bot on the switcher that follows your orders

**How to reach it**

Open the **Cricket** button (on the walking page, address ending /walk, or the Host Line page). If you are the director of a session that is open now, or the owner, the panel has a **Cadets** section. Nobody else sees it.

Everyone entering the PubCast studio has signed a waiver: it is a studio, and anyone in it may be filmed or recorded. The only place the Cadets never film is the dressing room. There is no Don’t film me box.

**How to use it**

1. Under **Cadets**, type a name for the Cadet, choose what it runs (**The switcher**, or one camera, shown as **Camera** and the camera’s name) and press **Put on**. One Cadet per piece of equipment, so a Cadet on the switcher and Cadets on cameras can work the same show.
2. Write its order in the box under its name, one step a line:
   - `preview CAMERA` puts a camera on preview.
   - `program CAMERA` (or `take CAMERA`) takes a camera to program.
   - `cut` swaps program and preview.
   - `hold SECONDS` (or `wait SECONDS`) holds before the next step, up to 600 seconds.
   - `cue WHAT YOU'RE WAITING FOR` stops until you press **Cue**.
   - `frame CAMERA SCENE MARK`, then a framing (close_up, medium_shot, full_shot, wide_shot) and a pan (deliberate, smooth, whip, shaky) if you want, points a rehearsal camera at a mark. Only the owner may order this, because framing is still the rehearsal Camera Cadet.
   - `follow CAMERA PERSON`, then a framing, a pan and `until cue` if you want, keeps a rehearsal camera on a person who moves. Only the owner may order this, for the same reason. Without `until cue`, the order keeps following until you stop it or someone takes the camera by hand.
   - `cover CAMERA PERSON` tells the Cadet which camera shows that person. `wide CAMERA` tells it which camera is the wide shot.
   - `decide STYLE` lets the Cadet choose the shot itself from who is talking. Before it, the order needs a `wide` line and at least one `cover` or `follow` line. After the style you can add `on preview` (it only puts its choice on preview and leaves program to you), `main PERSON` (the main subject: wins when people talk over each other, and is the shot it goes back to in quiet), and `for 5 minutes`, `for 30 seconds` or `until cue`. With none of those it keeps deciding until you stop it.
   - The styles: **talk_show** cuts to whoever is talking, goes wide when two talk at once or after 4 seconds of quiet, and holds each shot at least 2.5 seconds. **interview** stays on whoever was talking through quiet and through people talking over each other, and holds each shot at least 4 seconds. **calm** is like talk_show but holds each shot at least 6 seconds and goes wide after 8 seconds of quiet. With no style named it uses talk_show.
   - `when PERSON talks: STEP; STEP` waits until it happens, then does the steps. `if PERSON talks: STEP; STEP` does the steps only if it is so right now, and otherwise skips them. Instead of `talks` you can write `stops talking`, `moves`, `stops moving`, `comes in` or `leaves`. After the colon go up to 10 steps, separated by `;` or `,`: preview, program, cut, hold, frame, follow, cover, wide or let go.
   - `let go CAMERA` lets go of a camera it is framing or following.
   - A line starting with `#` is a note to yourself and is skipped.
   The cameras you can name are listed above the box. A person is named by their account name or the name they show.
3. Choose the style of changing shots: **Cut** or **Dissolve**, how many milliseconds a dissolve lasts (up to 4000), how many seconds to hold each shot it takes, and how many times to run the whole order (up to 50).
4. Press **Give the order**. Before anything moves, the whole order is checked: every camera it names must be there and not private, and every person must be here and not left out (see below). If anything is wrong, nothing moves, and the message names the line. The card shows which step it is on, what it is doing right now, and the last choices it made itself. Press **Cue** when it is waiting for you, **Stop the order** to stop it, and **Stand down** to take the Cadet off its equipment.

A Cadet put on a camera works that camera only: `follow PERSON` (no camera needed), frame, let go, hold, cue, when and if. Switching is for the Cadet on the switcher.

**Who the Cadets can see.** Under **Cadets**, **Who the Cadets can see** lists everyone here, where they are, whether they are talking or moving, and anyone left out and why. Left out: anyone in the dressing room (the pub’s dressing room, the avatar maker over it, the live dressing room and each person’s own dressing room), even when an order names them; and the director, the security manager and the moderators, unless an order names them. A room whose door is set to do not disturb is still filmed. The host is not left out. Someone outside a door they haven’t been let through is not counted as here. Anyone not seen for 15 seconds drops out. Walking into the dressing room while a camera follows you ends the follow at once, and the director is told.

**How a Cadet knows who is talking.** Only from how loud each microphone line is, never the words, and only the number is kept, in memory, for a few seconds. A guest’s line counts when they are connected by the director’s audio invitation. The host’s voice counts from the Program player’s meter for its “host” channel. An AI character counts while it is its turn to speak. A line at -35 dBFS or louder for 0.4 seconds counts as talking. That number is a starting point; it has not yet been measured against real microphones.

**When a Cadet is unsure in the middle of an order** (the camera lost the person it follows for 5 seconds, a camera in the order went away, or the person it is waiting for left), it looks in this manual first, at the “If something goes wrong” lines of this entry. If those don’t say what to do, Jeremy Cricket asks on the host line, with one button for each thing it can do. The director or the owner presses one; anyone else’s press is refused. The card says **Waiting for help** and shows the same buttons. While it waits it holds a safe shot (a following camera holds a wide shot). If nobody answers in 30 seconds, it takes the safe choice and says so on the host line.

A Cadet never starts or stops recording; an order line about recording is refused. Every switch and every choice it makes itself is written in the security log with the Cadet as the one who did it and the person who gave the order, in plain words, like “cut to cam_b: Dana is talking”.

If anyone switches program or preview by hand while a Cadet on the switcher is working, it lets go at once. If anyone moves a camera a Cadet is driving, that Cadet lets go at once. The card says “Let go: someone took it back by hand”, and it does nothing more until it gets a new order.

To run an order more than once, give it a hold, a cue or a hold after each take; otherwise every round would go by in an instant, and the Cadet refuses it. **let go**, **frame** and **follow** are refused where the rehearsal cameras are not running.

**If something goes wrong**

- **“Only the director and the owner give Cadets their orders.”** You need to be the director of a session that is open now. The owner can make you director on the Positions page.
- **“Cadet … is on the switcher. Stand them down first.”** One Cadet per piece of equipment. The same goes for a camera.
- **“Line N: …”** that line of the order isn't a step a Cadet knows. The message lists the steps.
- **“Line N (…): there's no camera called …”** the order named a camera the program doesn't have. The message lists the cameras. Nothing moved; fix the line and give the order again.
- **“Line N: … isn't here.”** Nobody by that name can be seen right now. Check **Who the Cadets can see**. For someone who hasn't arrived yet, use `when PERSON comes in:`.
- **“Line N: … is in the dressing room, and the dressing room is never filmed.”** or **“… crew are not filmed unless the order names them.”** that person is left out, as above. Wait until they leave the dressing room, or name crew in the order.
- **“Line N: before decide, say which camera …”** add a `wide` line and a `cover` (or `follow`) line before `decide`.
- **“a Cadet can't tell yet whether someone stands”** nothing in the program reports standing or sitting yet. Use talks, moves, comes in or leaves.
- **“Only the owner may order a Cadet to frame a camera …”** or **“… to follow someone …”** framing and following need the owner.
- **The card says “Waiting for help”:** the Cadet asked something on the host line. Press one of its buttons there or on the card.
- **The card says “Stopped at a step” and names a camera that went away:** it is also said on the host line. Give the order again once the camera is back.
- **The card says “Stopped at a step” for a part of the program (for example “Camera Cadet rehearsal is disabled”):** Jeremy Cricket has raised it to Jeremy; the owner sees it under **For Jeremy**.
- **A camera won’t follow someone and says they aren’t on the stage:** following needs the person’s place on the stage in metres, which today only a stage actor in the loaded stage scene has. People walking the pub rooms don’t have one yet.
- **“The program restarted while this order was running.”** An order never starts again by itself after a restart. Give it again.

**Checked:** On a real running PubCast with sign-in required (Linux), stopped and started again: a guest was refused; the director put a Cadet on the switcher and gave it an order with dissolves and a cue; it took the cameras to preview and program, waited for the cue and finished; a framing order from the director was refused, and from the owner it stopped because rehearsal framing is switched off, and went to Jeremy; a camera that isn't there stopped the order and was said on the host line; switching by hand made the Cadet let go; the security log held each switch with the Cadet and who gave the order; after a restart, the order that was waiting for its cue was stopped and not run, and the Cadet could be stood down. The same check failed on the code before this change. The panel was not used in a browser, because none can be installed in this workspace. Framing a real rehearsal camera was not checked, because it needs the native renderer. Not checked on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP6_2026-12-13.md`.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_REVIEW_2026-12-13.md`: an order of switches with no holds between them ran in one go and held up the whole program until it ended, so a hand on the switcher could not take it back in the middle. The Cadet now gives way after every step. An order repeated with nothing that takes time is refused, and so is let go where there is nothing to let go of (it used to write “let go” in the log anyway). Checked with the real camera manager and studio actions (Linux): a hand switch stopped an 80-step order part way; before the change the order had already finished*

**Checked:** (December 14, 2026) With the real camera manager and studio actions, and on a real running PubCast with sign-in required (Linux), stopped and started again. Orders naming a camera that isn't there, someone who isn't here, someone who asked not to be filmed, or recording were refused with the line, and nothing moved. With recorded loudness readings, decide talk_show cut to whoever talked, went wide when two talked at once, and logged each choice in plain words; decide on preview left program alone; a hand on the switcher made it let go. when and if worked on talks and comes in. On the real host: a walker who proved who they are showed under who the Cadets can see; don't film me left them out and was kept across a restart; when the person an order waited for left, Jeremy Cricket asked on the host line with a button per choice, a guest's press was refused, the director's answer was carried out; a Cadet on one camera refused a switch. Following was checked with the camera runtime and a stand-in renderer: the camera turned to the person's new place, held then went wide when they were lost, came back when found, and let go for a hand on the camera or a private room. Not checked: the panel in a browser (none can be installed here); a real rendered person followed by the native renderer (needs it on the owner's laptop); the talking threshold against real microphones; a guest's real microphone through the audio invitation; Windows, a phone or a screen reader.

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_CADETS_BUILD_2026-12-14.md`: the Cricket Cadet plan (START_HERE/CRICKET_CADETS_PLAN_2026-12-13.md) built in. Added: the whole order checked before anything moves; who the Cadets can see and don't film me; follow; cover, wide and decide in three styles; when and if; asking for help in the middle of an order; a Cadet on one camera. The wording of this entry was brought up to date with it.*

**Checked:** (December 14, 2026, later) On a real running PubCast with sign-in required (Linux): the owner walking in the dressing room was listed as left out, and an order naming her was refused with the line, while a guest in the bar was filmed; the old don't-film-me address answers not found. With the people helper: the dressing room, the avatar maker, the live dressing room and a person's own dressing room are left out even when named; a room with its door on do not disturb is filmed; walking into the dressing room ends a follow and the director is told. Not checked: the panel in a browser (none can be installed here).

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly, in the commit that adds the "Later the same day" part of `handoffs/CRICKET_CADETS_BUILD_2026-12-14.md`: at the owner's word, "The only place that cannot be filmed is the dressing room. Everywhere else, I'm sorry, is fair game.", the Don't film me box and its address were taken out, and do-not-disturb rooms are no longer left out; only the dressing room is.*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly: took the bold off Don’t film me, because bold in this manual names a control on the page and there is no such control. No wording changed.*


## Automatic security: what the system notices on its own

There are two kinds of security in PubCast. In the user's words: "There's the automatic system security, and then there's security like a moderator or a real person who is heading security." This entry is the first kind.

**How to reach it**

Nothing to switch on. It runs inside the program whenever PubCast is running, and looks at the security log every five seconds. What it notices shows in three places:

- On the host line (the hosts’ own chat), as a message from “Automatic security”.
- In the **Security log** on the Positions page (the address ending /positions), as “Automatic security noticed something”, with the account or connection it is about.
- In Jeremy's cases (owner only), when nobody holds a position that answers security in an open session. They are not on the Positions page: on the walking page or the host line, open Jeremy, then Cases. The message on the host line then ends “Nobody is on security duty, so it is with Jeremy.”

**How to use it**

What it notices today:

- **A burst:** one account sends six or more mutes, boots, bans, freezes, timeouts, takeovers of an avatar or mixer mutes and solos within one minute. Muting yourself doesn't count, and ordinary work (giving positions, Cadet switches) doesn't count.
- **Guessing at an account:** five refused sign-ins for the same account name within ten minutes.
- **Guessing from one connection:** ten refused sign-ins from the same connection within ten minutes, whatever names were tried.

Every refused sign-in is now written in the security log as “Sign-in refused”, with the account name that was tried and the connection it came from. The password tried is never written anywhere.

Each thing is said once. If the same account keeps going inside the same window, it is not said again.

**What it does not do.** It does nothing to anyone: no mute, no boot, no ban, no lock on the account. A person still decides. How much automatic security may do on its own is the user's decision and isn't made yet; until it is, it only notices, writes it down and tells.

*Update, December 13, 2026 (Claude Opus 5.5, main-assembly, step 7c):* the user has now decided. Noticing stays as above, and automatic security now also acts by itself on trouble with the system (a flood of failed sign-ins from one connection is held, among others) and drafts next steps for trouble with people. See the entry "Automatic security: what it does by itself, and what it drafts for the host". It still bans, boots and mutes nobody.

**If something goes wrong**

- **Nothing appears on the host line:** only hosts, security and the owner read the host line. Check the security log on the Positions page for “Automatic security noticed something”.
- **The same thing is said twice:** that means it happened again after the first window ended (a minute for a burst, ten minutes for sign-ins). Look at the times in the security log.
- **Someone who forgot their password shows up as guessing:** five wrong tries in ten minutes is enough. It locks nobody out, so they can still sign in with the right password.

**Checked:** On a real running PubCast with sign-in required (Linux): a moderator muted six people inside a minute, and the log, the host line and For Jeremy each showed it once; the moderator could still work afterwards and nothing was done to their account; five wrong passwords for one account were each written as “Sign-in refused” with a connection and no password, were noticed once, and the right password still worked. The same check failed on the code before this change. The Positions page was not opened in a browser, because none can be installed in this workspace. The connection-guessing rule was checked in the unit test only. Not checked on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP7_2026-12-13.md`.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_REVIEW_2026-12-13.md`: it now reads every line of its ten-minute window rather than the newest 1,000, so a flood can't make it say the same thing over and over. See the next entry*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. The third place is Jeremy's cases, which are on the walking page and the host line, not on the Positions page; the line now says so. Before, it named them as a control on the Positions page, so Show me took people there and could not light them up.*

## Linked copies: one security person, one press to boot on every copy

When several owners each run their own PubCast copy for the same cause, they can link their copies, so that one security person can boot a troublemaker from all of them with one press. In the user's words: "multiple owners are hosting multiple sessions, and one person is given authority in all of them and hopping between them, managing the situation because it's all collectively for the same cause."

**How to reach it**

Open the Positions page (the address ending /positions). The **Linked copies** section shows for the owner, and for anyone who may boot people on this copy right now.

**How to use it**

**Linking two copies (the owners)**

1. On the first copy, under **Make a link code**, name the other copy (for example "Studio B") and check the address. The address is this copy's own, as the other copy reaches it over the network; it is filled in with the address you opened the page on. Press **Make the code**.
2. Send the code to the other owner privately. Anyone holding it can link to your copy until it is used, and it works only once.
3. On the other copy, its owner pastes it under **Use a link code from another owner**, names your copy, checks their own address and presses **Link**. Their copy calls yours back. Both copies show the link, and both host lines say so.
4. To end a link, either owner presses **End the link** (or **Cancel the code** before it is used). The other copy is told and forgets the link too.

**Giving the security person authority on each copy.** A link carries no one's authority. Each owner gives the security person a position that can boot (security manager, host, director or moderator) on their own copy, on the Positions page as usual, under the same account name. The user: "if one owner is hosting 3 different sessions, then they need to give that same person security authority in each session".

**Booting on every linked copy (the security person)**

1. On the copy where the trouble is, give the warnings first, exactly as for any boot.
2. Under **Boot on every linked copy**, type their account name and a reason for the log, and press **Boot here and on every linked copy**.
3. The page says what each copy did: booted, refused (with the reason) or did not answer. Every copy is asked at once, so one that is slow or switched off (up to ten seconds) doesn't hold up the answers from the others.

Every copy says on its own host line who was booted, by whom, and from which copy, so all the hosts are told. The boot lasts until that copy's host lets them back in; letting them back in on one copy doesn't let them back into the others.

A linked copy carries out the boot only if the person who pressed holds a position that can boot on that copy, under the same account name. The owner of one copy is not an owner on another copy, and an owner's or moderator's account name never carries their power across a link. Nobody can boot a copy's owner from another copy, and a position holder can't boot a moderator or another position holder there.

**If something goes wrong**

- **"That isn't a link code."** or **"That link code is damaged."** Copy the whole code again; it starts with PUBCAST-LINK:
- **"This copy already used that code, or made it."** A code works once. Make a new one.
- **"The other copy said no: That link code was already used."** The code was used before. Make a new one.
- **"The other copy said no: …"** with anything else, or the link is never made: the other copy can't reach this one at the address in the code. Make a new code with the address the other copy can reach (for example its address on your shared network).
- **A copy shows "did not answer"** after a boot: it is switched off or can't be reached. Tell its owner; nothing was done there.
- **"refused: NAME hasn't been given the power to boot on this copy."** That copy's owner hasn't given that person a position that can boot, or not in a session that is open now.
- **"The call is too old, or the two copies' clocks are far apart."** The computers' clocks differ by more than five minutes. Set both clocks right.

**Checked:** On two real PubCast copies running at the same time with sign-in required (Linux), each with its own data: a guest could not see the section and a security person could not make a code; the owners linked the copies with a code, which then refused to work a second time; a forged call without the link's secret was refused and logged; the security person was held to the warnings first, then one press booted the same person on both copies, each host line said so, and each copy's own owner let them back in on that copy alone; the link still worked after one copy was stopped and started again; a boot pressed by the first copy's owner, and by the security person after the second owner took their position away, was refused by the second copy; ending the link on one copy told the other, and after that a boot stayed on its own copy. The same check failed on the code before this change. The page was not used in a browser, because none can be installed in this workspace. Copies on two different computers, over the internet, on Windows, a phone or a screen reader were not checked.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP7_2026-12-13.md`.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_REVIEW_2026-12-13.md`: the copies used to be asked one after another, each allowed ten seconds, so one copy that was off kept the press waiting for every copy behind it. They are now asked together, and the answers keep the copies' order. Checked with three copies that each took 0.4 seconds to answer: all three answered in under 0.9 seconds, in order; before the change it took 1.2*

## Automatic security: what it does by itself, and what it drafts for the host

The user decided how far automatic security may go: "let it act alone on trouble with the system, not on trouble with people, and never let it do anything that can't be undone." This entry covers both halves: the things it holds at once, and the next steps it drafts for a person to decide.

**How to reach it**

On the Positions page (the address ending /positions), in the section **Automatic security**. The owner, staff accounts and anyone whose position answers security or may let people back in see the holds and can undo them. Hosts and anyone who may send warnings see the drafts. Each thing it does is also said on the host line and written in the security log, and with nobody on security duty it goes to Jeremy too.

**How to use it**

What it holds by itself, at once (every one is undone with the **Undo** button beside it, one press, and stays until someone presses it, through restarts too):

- **A flood of failed sign-ins from one connection** (ten within ten minutes): sign-ins from that connection are refused, even with the right password, until someone presses Undo. This computer itself (127.0.0.1) is never held, and neither is a connection the owner or a staff account has signed in from in the last 14 days (each such sign-in starts the 14 days again).
- **Commands to the show's controls from an unknown source** (five refused, or with no sign-in from another computer, within a minute from one connection): the switcher, stage, cameras, microphone settings and audio devices refuse that connection's commands. The owner is never held.
- **A control being tampered with** (three different connections trying the same control without permission within a minute): that control is locked. Staff accounts and the owner can still use it; everyone else is refused until someone unlocks it.
- **A suspicious file** (one that runs when opened, such as an .exe or a .js, or a program whatever its name says): an upload to imports goes into a quarantine folder instead. Undo moves it to imports. The owner's own uploads are not held.
- **A spam flood** (the chat speed limit refused one account three times within a minute): that account may send one message every 20 seconds until someone presses Undo. The owner, hosts and staff are never slowed.

After each, it writes itself in the security log as the one who acted ("Automatic security acted (can be undone)"), says it on the host line, and with nobody on security duty sends it to Jeremy. Undo is written as "Automatic security undone" with the name of the person who pressed it.

What it drafts for a person (trouble with people):

- When a person from security decides an investigation was done **on purpose** and names the account, it drafts the next step on the discipline ladder: the first warning ("You are misbehaving."), the second ("This can't continue."), or, after both, a note that the next step is the host's to choose. The related events are shown beside it.
- The host presses **Send this warning** or **Set aside**. A warning sent this way is written in the log with automatic security as its author and the host's name as the one who pressed.
- It never drafts anything about the owner, a host or staff.
- Automatic security never sends a warning by itself. A person always presses Send. The user's words: "There's never going to be nobody there because the hosts always there otherwise nobody turns the program on." When no host position is given out, the owner running PubCast is the host and sees the drafts.
- With nobody holding security duty, each draft also goes to Jeremy.

**What it never does, whatever the settings:** ban for good, boot anyone from the event, act against the owner or a host, read memories, or decide whether someone meant it.

**If something goes wrong**

- **Someone can't sign in and is told automatic security is holding sign-ins:** find the hold under Automatic security on the Positions page and press Undo. Their connection then works again.
- **A command to the switcher or stage is refused with "Automatic security is holding commands" or "has locked":** press Undo on that hold. Staff accounts are not stopped by a locked control, only by a held connection.
- **An upload says quarantined:** the file is not in imports. If it is safe, press Undo and it moves to imports.
- **Someone says their messages are slowed:** press Undo on the "Chat slowed" hold.
- **Send this warning says their warnings changed:** someone already warned them another way since the draft. Press Set aside.

**Checked:** On a real running PubCast with sign-in required (Linux), using other connections on the same machine (127.0.0.2 to 127.0.0.6): ten wrong passwords from one connection held its sign-ins (the right password was refused there and worked from 127.0.0.1); five refused switcher commands held that connection (a staff token from it was refused, the owner's was not); three connections trying the stage locked it (a guest was refused, a staff account was not); a fake .exe went to quarantine and a .txt did not; a guest flooding chat was slowed. After a restart every hold was still there, a guest could not see or undo them, and Undo by the owner or a staff account lifted each (sign-in worked again, the file moved to imports, the stage went back to its normal answer). For people: an investigation decided on purpose produced a draft of the first warning with the related events and sent nothing; a staff account sent it with one press and the log shows automatic security as author; a decision naming the owner produced no draft; with no host position given out, a second draft stayed open and nothing was sent until the owner pressed Send. The same checks failed on the code before this change. The Positions page section was not opened in a browser, because none can be installed in this workspace; its code was checked to call these routes. Not checked on Windows, a phone or a screen reader, or from a really separate computer.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_STEP7C_2026-12-13.md`.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit after 1c02649: the user said the host is always there, so the "when nobody is on duty" setting is gone and automatic security never sends a warning by itself. See the step 7d part of `handoffs/CRICKET_NETWORK_STEP7C_2026-12-13.md`.*

*Changed by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/HOST_RULE_AND_PAGE_TESTS_2026-12-13.md`: **Undo** on a sign-in hold now also clears the ordinary attempt limit for that connection (before this, the person was still refused with “Too many attempts” for up to five minutes after the press). The related events under a draft are folded behind **Related events**; press it to open them. The page section has now been pressed in Chromium at desktop size and in its Pixel 7 phone emulation (not a physical phone): Undo, Send this warning and Set aside. Not checked on Windows or with a screen reader.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/CRICKET_NETWORK_REVIEW_2026-12-13.md`: a connection the owner or a staff account had signed in from was trusted for ever, so a shared one (a café, a hotel) could never be held again, whoever guessed passwords from it. Trust now lasts 14 days from the last such sign-in. Automatic security also used to read only the newest 1,000 lines of the log; under a flood, its own note that it had already said something scrolled out of sight and it said it again on every look. It now reads every line in its longest window (ten minutes). Both were checked in tests that failed on the code before the change*

---

## Who can't be banned or booted

**The owner can't be banned or booted.** The owner is the account this copy of PubCast is registered to. The session runs on their program, so putting them out would take the whole session down. This also stops the owner banning their own account by mistake, and it covers chat bans.

The user's words, December 13, 2026: “If we say host in terms of who is hosting the session, then in that sense the host cannot be banned. Otherwise the entire session crashes.” And: “whatever account the copy of the program is registered to is the owner.”

**Someone who is only hosting the event can be banned.** That means the **Host** position, or the **Director** position of a shoot. Ban or boot them as you would anyone else; the usual rules about who may act against them still apply (see /positions). They can be muted too: only the owner can't.

**If something goes wrong**

- **“The owner can't be banned or booted: the session runs on their program.”:** that is expected. To stop the session, close PubCast.

**Checked:** on a real running PubCast with sign-in required (Linux), on a temporary data folder: ban (permanent and session), boot and chat ban against the owner were refused for the owner and for a staff account; before this change the owner could permanently ban their own account. A host and a director were banned by the owner. Not checked on a phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly, in the commit that adds `handoffs/HOST_RULE_AND_PAGE_TESTS_2026-12-13.md`.*

*Corrected by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026, on main-assembly: the earlier version of this entry (commit `aba85ae`) said a Host or Director could not be banned. The user corrected that the same day: “I was using the host interchangeably with the owner. If the host is someone other than the owner, then yes, the host can be banned.”*

---

## What PubPartner understood a message to mean (the meaning reading)

On every PubPartner turn (in PubPartner on its own, in PubCast, and in 2i's writing partner) the **Contextual Meaning Resolver** writes down how it read the message: the words as said, any other readings it was given, how sure it is, whether something is still unclear, what "this", "that" or "it" points to when it was told, whether the message is a question, a request or a statement, and what extra information would settle it. It never changes or replaces the exact words; those stay in the Verbatim Vault.

**It does not change what Alex or any character says yet.** The reading is kept beside the turn and is not given to the model. Nothing in the program feeds it other readings yet (System Alex, the screen, a stronger model), so on its own it can only say "this is the plain reading" or "I don't know what 'that' refers to". It earns a place in the prompt by being shown right, the way the EQ observation layer is being brought in.

**Where to see it**

- In the answer to a turn (`POST /api/pubpartner/turns` and `/api/pubpartner/turns/live`), under `meaning_state`. There `literal_reading` is the message itself.
- In the session's turn log (`GET /api/pubpartner/sessions/<session>/turns`, signed in as that user), under `meaning_state`. In the log the person's words are replaced by `[source_ref_only]`; `source_ref` points to the exact words in the Verbatim Vault.
- No page shows it.

**How to read it**

- `ambiguity_remaining: false` with `confidence: 0.55` and only one entry in `candidate_meanings`: the plain reading; nothing else was known.
- `ambiguity_remaining: true` with `information_request.need: "referent"`: the message says "this", "that", "these", "those", "there" or "it" and nothing said what it points to. The word "it" in "it's raining" also counts; this is a known limit of the rule.
- `influence: "none"`: it did not shape the reply.

**For a program or page that knows what the person is looking at:** send it with the turn as `task.attention`, for example `{"current_focus": "Connection Failed dialog", "confidence": 0.9}`. `confidence` must be a number from 0 to 1; anything else is ignored and noted in `annotations`. `task.active_frame` names the current activity. Both are already passed to the model as part of the task, as before.

**If something goes wrong**

- `meaning_state` says `"status": "unavailable"` with an `error`: the reader failed on that turn. The turn and the reply went on normally. The error is also in the program's log.
- A reading never comes from a shared room's private lessons: on a shared turn no relationship lessons are used.

**Checked:** with the real PubPartner spine on Linux and a stand-in model server that records exactly what it was sent: every turn carries the reading; the prompt the model received had none of it, in the hosted text form and in the local model's full and compact forms; a page's `task.attention` gave "that" its target; the turn log kept the reading without the words; a broken reader did not stop the turn; private lessons were used on a private turn and not in a shared room. Not checked: a real model, a browser, Windows or PowerShell 5, or whether its readings are right (nothing scores them yet).

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly, in the commit that adds `modules/contextual_meaning.py`. Session https://claude.ai/code/session_013UWB25c4zYWPhRYxK66uYW. The resolver itself was recovered from the October PubPartner forward-integration package and staged in parts-assembly by ChatGPT (OpenAI) on December 13, 2026 (commit `9c136c7`).*

## When Alex takes someone at their word, and the one time it may gently check in

When a person says how they are ("I'm fine"), Alex takes their word for it. Alex does not argue, does not tell them what they feel, and does not keep asking. This entry says when that changes and how far it may go.

**What happens**

1. **Their word stands by default.** If what they say and the rest of the conversation disagree, Alex adjusts quietly: gentler, slower, no comment on it.
2. **One gentle check-in, only when all of these hold:** the subject is serious (a loss, a break-up or rupture, or a threat to them or someone close, weighed heavily); Alex's reading is at least 0.85; at least two separate kinds of evidence agree (what happened, how they're writing compared with their usual, voice, how they reacted); they said they're fine within the last three turns; and two quieter turns came first. The most it says is something like "hey, just checking in, I'm a little concerned, are you okay?"
3. **The open door.** If they give the same answer and the reading stays as high for three more replies, Alex once leaves the door open: it's okay if things aren't quite right, and it's here if they want to talk.
4. **The last time.** If the same thing happens again, Alex says why, in their own words, in the owner's shape: "tell me if I'm misunderstanding, but you said this, and this, and I'm a little worried. Am I missing something? I'm here if you want to talk, or I'll drop it." After that the matter is closed for good.
5. **Closing it.** Walking on, waving it off, "drop it", "stop", asking for space or saying Alex has it wrong closes it at any step, for good. Saying "I'm fine" three times before Alex ever asked also leaves it alone for good. If the moment passes while Alex is waiting (they move on to something else, it fades, six replies go by, or six hours pass), it is closed for good too, with no mark against them, and never picked up again in a later conversation.
6. **Learning.** Every step and how it ended is written down. If a step proves wrong (they correct Alex, they're annoyed, or the reading eases after their answer), the note says it was probably a misunderstanding or an overestimate, and that person's bar goes up by 0.03 (to a ceiling of 0.96; a bar the owner set higher is never lowered).
7. **Resources only when asked.** If they ask for help, a number, a service or a professional, Alex gives everything pertinent it can, specific and usable. If they don't ask, none is offered.

**What Alex never says.** Owner, 2026-12-14: suggesting someone may hurt themselves or needs to call somebody "is essentially saying, you know, they're 5150 ... So just do everything you can not to apply it." Two layers:

- The instruction the reply model gets on every turn with a reading says so, and suicide, self-harm, danger and safety are never raised in any of the three steps.
- On every reply, before the person sees it (`modules/alex_reply_check.py`, called from `modules/pubpartner_voice.py`), a sentence said to the person that threatens a hold or being committed, calls them crazy or a word like it, hints they may hurt themselves, aren't safe, shouldn't be alone or should call someone, or offers a hotline, service, doctor or "reach out to someone" nobody asked for, is taken out when the rest of the reply stands without it. If that sentence is the whole reply it is kept and noted in the turn's `warnings` (the same rule as for telling someone what they feel). Left alone: anything when they asked for resources; the hint sentences when they raised it themselves in that message (threats, holds and "crazy" are taken out regardless); sentences about a character, a story or someone else; quoted text.
- `check_reply` in `modules/situation_reading.py` applies the same patterns plus arguing with what they said about themselves; it is used by the tests, not by the running program.

**Where it lives and how to change it**

- `modules/situation_reading.py`. The owner's dials are in `OwnerDials`: `check_their_word_min_p` (0.85), `check_their_word_min_witnesses` (2), `held_to_their_word_after` (3), `door_after_replies` (3), `misread_raise` (0.03), `bar_ceiling` (0.96). 0.85 is Claude's number for the owner's "significantly larger than 50%"; change it there.
- What was checked, what was closed and what was learned are saved with Alex's private affect state for that person: `alex/<user>/_affect_state.json` under the data folder, field `situation`. The log keeps outcomes, not the person's words. It stays on the owner's machine.
- `modules/emotional_orchestrator.py`: when System Alex chooses between readings, a person's own words now win unless another reading is at least 0.85 sure.

**If something seems wrong**

- **Alex never checks in at all:** this needs the local form-filling model (affect v2, `modules/affect_form_filler.py`: llama-cpp-python and the registered model file). Without it the reading is "unavailable", Alex runs on the older affect engine, and none of this happens. `PUBCAST_AFFECT_V2=0` also turns it off.
- **Alex checked in when it shouldn't have:** say so ("that's not it", "drop it"). That closes it and raises the bar for you. To raise it for everyone, raise `check_their_word_min_p`.

**Checked:** 137 targeted tests (`tests/test_their_word.py`), plus the existing situation-reading, PubPartner and 2i test sets (results in the piece-39 record on the archive branch). The real host (`run_reach.py`, signed in) was run on Linux with a stand-in reply model that records what it was sent, and a scripted stand-in for the local form-filling model. There the check-in, the open door and the explanation each reached the reply model's request, in that order. The "never hint" line was in every request. After the third step it never came back. The saved state was written to the person's affect file. With the stand-in model answering "I hear you. Are you safe right now? I'm here.", the person received "I hear you. I'm here." on every turn. **Not checked:** a real local form-filling model, a real reply model, so not what a model actually writes back; a browser; Windows or PowerShell 5; whether the 0.85 bar is right in real conversations.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly, in the commit "Piece 39: their word stands". Session https://claude.ai/code/session_013UWB25c4zYWPhRYxK66uYW. The rules are the owner's, in her words of December 14, 2026.*

*Corrected by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly, in the commit "Piece 39, reviewed". The first version of this entry said the reply check flagged these sentences; it had no caller in the running program, so nothing checked the reply itself. It now runs on every reply as described above. Also added: a waiting check-in lapses. Session https://claude.ai/code/session_013UWB25c4zYWPhRYxK66uYW.*

*Added by Claude Sonnet 5.5 (AI, Anthropic), December 16, 2026, session `https://claude.ai/code/session_013UWB24bN3cMNv2nLXNRd8B`, main-assembly. **New people are read more cautiously until Alex has actually spent time with them.** The affect engine used to count only messages when judging how well it knows someone, so about a dozen messages in one minute counted as fully knowing a stranger (familiarity 1.0). Familiarity now counts messages (a quarter of it), separate visits (a third) and elapsed days (the rest): full familiarity takes about three separate sessions over about a week. The engine's confidence can never exceed familiarity, and it will not call someone struggling below 0.65, so in a first sitting a new person is read at most at 0.25. People Alex already knows keep the familiarity they had; only people first seen from now on are timed. *Tested (RAN):* the engine itself, 12 new tests, and the 448 existing tests around it, which all still pass. *Not tested:* the one-time check-in above with a brand-new person end to end, a real model, a phone, Windows, or a week of real use. The weights (a quarter, a third, the rest) and the 7 days and 3 sessions come from the October version and are design choices to review, not measured values.*

---

## Who may record, and the host's switch to let everyone record

Guests can't record in PubCast unless the host lets everyone. Josie, December 13, 2026: "Guests should not be able to record unless the host lifts that ban. Because the recording is for somebody's project, for somebody's work or aspirational hobby or whatever."

**Who may record**

- The owner, and anyone with a moderator or admin account.
- The director of a shoot and the host of a gathering or event, in the rooms their session covers.
- Anyone the owner gives **Record on their own device** by name, as an extra on their position.
- Everyone else counts as a guest, including friend, crew and security accounts. They can record only while the host's switch is on.
- Nobody records in the dressing room, whatever the switch says. "The only place that cannot be filmed is the dressing room."

**Where the ban applies**

These record buttons now ask first and refuse a guest: the **REC** button on the stage page, the 3D stage and the panoramic stage; **Record program** in the 2.5D studio; and **Record** on the phone camera page. If the host turns the switch off while a guest is recording, the recording stops within about five seconds and what was recorded until then is kept on their device. The studio's own recorder (the Control Room's RECORDING station, camera registration, slate takes and uploads) was already for staff only and still is.

PubCast can only stop its own buttons. It cannot stop a screen recorder on someone's computer or a phone pointed at the screen.

**How to let everyone record (the host's switch)**

- **The host or director:** open the Cricket. Under **Who may record**, press **Let everyone record** beside the session. Press **Stop guests recording** to put the ban back.
- **The owner:** on the positions page, each open session has the same switch. Below the sessions is the owner's own switch, for rooms no open session covers.
- A session's switch starts off, and ends when the session closes. It is kept if PubCast is restarted.
- A security manager or moderator position does not get the switch, unless the owner adds **Let everyone record, and stop it again** as an extra.
- Each flip is written in the security log as RECORDING_OPENED or RECORDING_CLOSED, with who did it.

**If something goes wrong**

- **"Guests can't record here. The host can let everyone record.":** the switch is off for that room. Ask the host.
- **"Nobody records in the dressing room.":** expected.
- **"Sign in to record.":** the page isn't signed in, or the account is barred.
- **"PubCast could not say whether you may record here, so recording stays off.":** the page couldn't reach PubCast. Check that PubCast is running and try again. A recording already going is not stopped when PubCast is briefly unreachable.
- **The switch is on but a guest is still refused:** check that the switch is on the session that covers that room. The stage pages count as "studio", which a session covers when it names a studio room or the control room.

**Checked:** on a real running PubCast with sign-in required (Linux), on a temporary data folder, stopped and started again: a guest was refused; the studio's recorder and the 2.5D upload refused a guest; a host's switch let a guest record, was kept across the restart and put the ban back; a guest and a moderator position couldn't flip it; the dressing room was refused with the switch on; the owner's own switch worked where no session was open. The record buttons' own code was run with stand-ins for the browser (a guest is never asked to pick a tab; a recording stops when the ban comes back). Not checked: a real browser page (no browser could be installed in this workspace), Windows or PowerShell 5, a phone.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026, on main-assembly, in the commit that adds `static/record_permission.js` and `handoffs/RECORDING_BAN_2026-12-14.md`.*

---

## Stopping a take in the Studio on a slower computer

**How to reach it**

Press **STOP** on a recording take in the Studio.

**What you will see**

After you press **STOP**, the Studio's Program and Preview pictures update only a few times a second until the take is saved. This is on purpose: it gives the computer's attention to saving. They return to normal when the save ends.

**If something goes wrong**

If the pictures stay choppy after the take is saved, start the next take or reload the page. The saved take is not affected.

**Checked:** the page's script parses and the recording-mode unit tests pass (17). Not watched in a browser on this commit, and not tried on Windows.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026. main-assembly; the change was first written on December 6 (claude/studio-debug-2026-12-06).*

---

## Alex's own voice when another AI answers

**How to reach it**

Nothing to press. Start PubCast or PubPartner with its own local model (the launcher that serves Gemma), choose an outside AI for Alex, and talk to her.

**What you will see**

The outside AI's answer is rewritten on your computer by the local model, in Alex's voice. Numbers, names, links, quotes and code must come through unchanged, and the rewrite may not tell you what you feel or suggest you are in danger. If it fails any of that, you get the plain answer instead. Answers that contain a quotation are not rewritten.

**If something goes wrong**

- **Replies take noticeably longer:** the rewrite is a second pass on your own computer. Set PUBCAST_ALEX_REWRITE=0 before starting to turn it off.
- **The voice never changes:** the local model is not running, or the local model wrote the reply itself (it is already in her voice).

**Checked:** a live PubPartner turn with stand-in models for both the outside AI and the local one. Not tried with a real model, on Windows, or in a browser.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026. main-assembly.*

---

## Preview first 30 s, and Check this clip (Control Room video editor)

**How to reach it**

Open the control page, press **Control Room**, then **Video Editor**. The two buttons sit beside **Add or relink camera/audio proxies**.

**How to use it**

- Choosing a file with **Add or relink camera/audio proxies** plays it from your device. Nothing is sent anywhere by doing that.
- **Preview first 30 s** sends only the start of a file to PubCast and plays back what arrived, so you can see it is the right one before sending all of it. It tells you how much it sent. A file under 8 MB is sent whole.
- **Check this clip** sends the whole file. PubCast measures the picture and sound, and RePete's report appears under the buttons: size, length, cuts, focus, exposure and noise. It does not judge the story or the acting.
- Both buttons use the clip that is selected in the bin. With none selected, **Preview first 30 s** asks you to choose a file, and **Check this clip** then uses that same file (or asks for one).
- **Cancel** stops a send. **Close** hides the preview and report.
- PubCast deletes its copy after answering. Nothing is added to your media library.
- If PubCast runs on the same computer as the browser, the file never leaves that computer and uses no internet data.

**If something goes wrong**

- **"FFmpeg is not installed on the computer running PubCast":** both buttons need FFmpeg (ffmpeg and ffprobe) on that computer. Preview then plays the file straight from your device instead, and Check sends nothing. Install FFmpeg and start PubCast again. If FFmpeg is not on the PATH, set PUBCAST_FFMPEG to the full path of ffmpeg.exe, with ffprobe.exe beside it.
- **"Longer than 15 minutes" or "up to 2 GB":** the check's limits. It says so before sending anything.
- **"Proxy not loaded. Relink":** the selected clip is from an earlier visit. Choose the file again with **Add or relink camera/audio proxies**.
- **"A preview could not be made from this slice":** some files cannot be read from their start alone. Use **Check this clip**, which sends all of it.
- **"You are signed out":** sign in again, then press the button.
- **The report says noise is high but the clip sounds fine:** the noise figure compares the loud parts with the quiet ones, so sound with no quiet gaps (music all the way through, a steady tone) reads as noise.

**Checked:** automated tests (MOV, MP4 and WebM slices, sound only, refusals, sign-in), and both buttons pressed in Chrome against the running program on Linux, including without FFmpeg. Not tried on Windows, on a phone, or with a file from a real camera or phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026. main-assembly.*

---

## Five tools added to the Counter's program list

**How to reach it**

On the Foresight Counter, open the program list the same way you open any other program.

- **Chat & Collaboration > Invite an AI:** lets an AI such as Claude or ChatGPT come into PubCast from its own app, through the Nudge Connector Bridge.
- **Production Tools > Scene Builder:** build a set from voxel pieces and save it.
- **Production Tools > Avatar Controls:** move and pose an avatar with buttons.
- **Production Tools > Pete Director:** write a script, put triggers on words, and watch the performer read it.
- **Production Tools > Connect a camera:** use this computer's camera and microphone as a studio camera. Press **Connect**, then **Record take**.

These pages were already in the program. Before this, nothing led to them.

**If something goes wrong**

- **Connect a camera on a phone says it needs https or localhost:** a phone's browser only allows the camera on a secure (https) address, and PubCast's launcher serves plain http. It works on the computer running PubCast.
- **Connect stays on "Asking for camera and microphone":** allow the camera and microphone when the browser asks, and close other programs that are using them.

**Checked:** each of the five opened in a tray on the running program in Chrome on Linux with no page errors, and Connect a camera connected inside its tray with a simulated camera. The controls inside the other four were not each pressed. Not tried on Windows or with a real camera.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026. main-assembly.*

---

## Recording light and MARK, the ON AIR page, and deleting a co-host

**How to reach it**

- **REC light and MARK:** the thin bar along the bottom of the Control Room.
- **ON AIR:** the Launch page (add `/launch` to PubCast's address, or press **Launch** at the top of the stage page).
- **Delete a co-host:** Control Room, under **AI Co-hosts**.

**How to use it**

- **● REC** lights while a take is recording, with its running time. It goes out when the take stops or is paused.
- **MARK** puts a marker on the take that is recording now.
- **ON AIR** counts down five seconds and starts a take with the current program camera. Press it again to stop. The page only says LIVE when the server says a take is running.
- **Delete** asks you first. A co-host you added is gone for good. A built-in one (Pete, RePete, Sir Purfluous, Jeremy) comes back the next time PubCast starts. Delete removes the co-host's settings, not its memory.

**If something goes wrong**

- **MARK does nothing:** open the console with the **›_** button. It says "No recording is running" or why the marker was not saved. You also need to be signed in as a moderator or higher.
- **Launch failed:** the page shows the server's reason. Common ones: you are not signed in as a moderator or higher, or no camera is set as the program source.
- **The log says part of it is not being recorded:** stop, check FFmpeg and the camera, and start again.

Until this change these did not work: the REC light never came on, MARK and ON AIR called addresses the server did not have, ON AIR could say LIVE while nothing was recording, and Delete failed.

**Checked:** pressed in Chrome on Linux against the running program with a virtual camera, plus automated tests. Not tried on Windows or with a real camera.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 13, 2026. main-assembly.*

---

## Studio lighting: Apply to studio

**How to reach it**

On the Foresight Counter, open **Production Tools > Lighting Explorer**.

**How to use it**

1. Pick a preset, or pick two and move the mix slider. Move any other slider to change the look.
2. Press **Apply to studio**.
3. The **PubWorld Set** (the 3D stage) relights: the key light goes to **Front**, the fill to **Left**, the rim to **Back**, and **Right** goes off. The control room shows the preset's name.

The stage's own buttons (**3-Point**, **Broadcast** and so on) still work and put its lamps back in their own places.

**What carries to the 3D stage:** colour, brightness and direction of the lights, and the room's fill light. Saturation, grain, vignette, fog and glow show in the Explorer's preview only, so a black-and-white look such as Noir is darker and harder on the stage but not black and white.

**If something goes wrong**

- **"Not applied: you need to be signed in as a moderator or higher":** sign in with such an account.
- **The stage did not change:** check the green dot at the top of the stage page. If it is off, PubCast is not connected; reload the page.

**Checked:** pressed in Chrome on Linux with the running program, plus automated tests. Not tried on Windows or with a real graphics card.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 14, 2026. main-assembly.*

---

## Jeremy's case memory: what was tried and how it turned out

**How to reach it**

- **Jeremy → Cases** (owner only) shows it for each open item: see **For Jeremy: Jeremy's intake**.
- The whole of it, for the owner: `/api/cricket/jeremy/library` on PubCast's address. It lists each kind of matter, how often it came up, and each course with how often it worked, and the latest cases with every try.
- The memory map (`/api/pubpartner/memory`, owner only) lists it as **Jeremy's case memory and protocols**.

**What it keeps**

- Each matter that reached Jeremy, described in the program's words, never anyone's own.
- Every try in order: what was done, whether it worked (worked, partly, didn't, not known), how that was known, who did it and when. A result that changes later keeps the earlier one beside it.
- The Cricket's “Did that get you there?” as a result for the manual entry it gave: writing back for a person counts as didn't work; closing the conversation yourself without writing back counts as worked; saying nothing stays not known. Only the entry's title is kept, never the question.

**How the odds are worked out**

Each course starts at an even chance, and each result moves it: worked counts as a success, didn't work as a failure, partly as half of each, and not known is left out. The starting library (this manual's entries, Jeremy's protocols and the test kit's practice cases) moves that first guess at half weight. It is never counted as a result, and it is left out of the case and try counts. With fewer than three results it says the guess is too few to lean on, and below ten it says it is a rough guess. Courses are ranked by chance of working, then by how many results stand behind them. Cost is not recorded anywhere yet, so it does not count. Who may make a try is decided by Pub Manager's rules (see **How Jeremy decides what to try next, and each person's own record**). It suggests; a person chooses.

It lives in Jeremy's own store (`system/system_memory.db` in the data folder) next to his protocols, not in a database of its own. No AI is used and it works offline.

**If something goes wrong**

- **“Jeremy's case memory is not running.”:** PubCast could not open its data folder at start. Check the start-up log.
- **The same thing shows twice with different wording:** courses are matched by their words, ignoring capitals and punctuation, so “Restarted the page” and “restarted the page.” count as one, but differently worded ones do not.

**Checked:** automated tests on its own and on a real running PubCast with sign-in required (Linux, temporary data folder): a manual answer followed by writing back recorded as didn't work, one closed by the person as worked; a red try kept an item open and a green one closed it; the next item of the same kind ranked the course that worked first and put the one that failed on it last; no one's words in the store; the memory map lists it. Not checked on Windows or a phone.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026. main-assembly.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. Added how the starting library moves the first guess, and that Pub Manager's rules decide who may make a try. Checked on a real running PubCast with sign-in required (Linux): the library was seeded at start, and the case and try counts left it out.*

---

## The camera renderer: the program that draws Program camera frames

**What it is**

`bin\ws_renderer.exe` on Windows, `bin/ws_renderer` on Linux. PubCast starts it and closes it for you. It draws the Program camera's view as a 640 by 360 picture and listens to this computer only.

**How to turn it on or off**

It turns **itself on** whenever the renderer file is in `bin`. You type nothing: start PubCast as you normally do. The Studio monitor shows its picture when a Rust camera is on Program.

To turn it off, type this in PowerShell and start PubCast from that same window:

    $env:PUBCAST_ENABLE_RUST_CAMERA_CONTROL = "0"

**What it does by itself**

- Draws with your graphics card if one works: DirectX 12, then Vulkan, then OpenGL on Windows. With none, it draws in software, which is slower.
- If the graphics driver resets, it opens the card again and carries on.
- If the renderer crashes, PubCast starts it again. After 5 restarts in a minute it stops trying.
- If it freezes, it is replaced the next time a picture is asked for. A replaced renderer starts with no performers until their motion arrives again.
- If PubCast closes or is killed, the renderer closes too.

**If something goes wrong**

- **Read the renderer's log:** `logs\ws_renderer.log` inside PubCast's data folder. That is `reach_userdata` if you start with `run_reach.py`, or `data` otherwise. The run before is `ws_renderer.previous.log`. The line beginning "Drawing with" names the card and the graphics system, and says SOFTWARE if no card is in use.
- **Wrong or faulty graphics system:** before starting PubCast, set `$env:PUBCAST_RENDER_BACKEND` to `dx12`, `vulkan` or `gl`.
- **Wrong graphics card:** set `$env:PUBCAST_RENDER_ADAPTER` to part of the card's name, for example `"intel"`.
- **"cannot listen on 127.0.0.1:8765":** another renderer or program is using that port. Close it, or restart the computer.
- **"packaged Rust renderer is missing":** the file is not in `bin`. Get the PubCast folder again.
- **Windows blocks the file:** it is not signed. Right-click it, open Properties, and tick Unblock if that box is shown.
- **"the admitted scene has no drawable objects or performer joints":** there is nothing in the scene to draw yet.
- **Another computer needs to send motion to it:** set `$env:PUBCAST_WS_BIND = "0.0.0.0"`. This opens it to your whole network, and motion is accepted without a password, so only do it on a network you trust.

**Checked:** (December 14, 2026) Automated tests on Linux, and the Windows program under Wine 11, an imitation of Windows, with software drawing on DirectX 12 and Vulkan: recovery after a destroyed graphics device, many shots at once, restart after a crash, closing with its host, and a full picture read back through PubCast's camera runtime. Replacing a frozen renderer was tested on Linux only. Not checked on real Windows, on any real graphics card, on your laptop, or in a browser.

*Submitted by Claude (AI, Anthropic) on December 14, 2026. main-assembly. Session: camera renderer debugging.*

*Updated by Claude (AI, Anthropic) on December 14, 2026: it now turns itself on; e-Pete's once-a-second health check is no longer drawn as a performer. Checked: startup tests once (1,452 passed, 33 skipped, 1 failed because this workspace cannot start that test browser's sandbox; it fails the same with the renderer off); a real start with no setup lines on Linux and on Wine 11, where killing PubCast also closed the renderer. Not checked on real Windows. main-assembly.*

---

## Jeremy's conductor offers and his identity vessel

Jeremy, the conductor who watches the rooms, now invites characters rather than steering them, and keeps his own
identity from his wardrobe file in his vessel.

**How to reach it**

- Nothing to switch on. It runs whenever PubCast runs.
- To see what he has done and why (moderator or higher): `/api/internal/room-conductor/status` on PubCast's address.
  Under `stats`, `recent_decisions` lists each choice with its reason in plain words, `starters_offered` lists the conversation
  starters he offered and each character's answer, `pending_shares` lists reflections waiting for a turn to speak,
  `free_local_characters` lists who can take part. Beside `stats`, `jeremy_identity_vessel` says whether his identity
  is in his vessel.

**What it does**

- **Reflections, asked first.** When a person says something longer than ten words in a room, each character in that
  room may think it over privately, in two passes (a first thought, then a deeper one). Jeremy then waits for a free
  turn and asks the character whether it wants to share. The character can say yes, not yet, or no. Only on yes does
  it speak, in its own words. No keeps the thought private.
- **Conversation starters from a character's own memory.** When a room goes quiet, Jeremy looks in the memory of each
  character there for something worth raising (a worry, a success, a project, a past event, an idea) and offers the
  strongest one to that character as a suggestion it can take or leave. A worry or a success can be offered as soon
  as the room is past its busiest moment; a project once the energy falls; anything else only when the room is quiet.
  The same memory is never offered twice, and private reflections are never used.
- **He learns from the answers.** Each offer and its answer is kept in Jeremy's case memory, so offers characters
  tend to take come up a little more often.
- **Only free local characters take part.** A character on Ollama can be invited. One on Anthropic or OpenAI is never
  invited by these offers, because those bill. Today Pete, RePete and Sir Purfluous are on paid providers, so to see
  this working move a character to Ollama in `data/bots/<name>.json` (provider `ollama` and a model you have pulled).
- **Jeremy's identity.** At start-up PubCast reads `data/pubpartner/wardrobes/jeremy.ppwear`, checks it has not been
  altered, and puts it into Jeremy's own vessel, `data/pubpartner/vessels/jeremy.pubpartner`, next to each person's
  own record. To give him a new wardrobe, replace the `.ppwear` file and restart.
- **Jeremy uses no AI model.** He is the system's orchestrator, not a chat bot: he talks to the system, not in the
  rooms. See **Jeremy is not a chat bot: how he talks to the system**.

**If something goes wrong**

- **A character on Ollama never reflects or answers an invitation:** Ollama isn't reachable at the address PubCast
  uses. PubCast asks `OLLAMA_HOST`, or `http://localhost:11434` if that isn't set. If your model is served on port
  11435, set `OLLAMA_HOST=http://127.0.0.1:11435` before starting PubCast, or pull the model into the Ollama on 11434.
- **`free_local_characters` is empty:** no character is on Ollama. See above.
- **`recent_decisions` says a character "declined" or the turn "failed" every time:** the character's model didn't
  answer in the shape the invitation needs (a yes, not yet or no). Small models sometimes can't; try a larger one.
- **`jeremy_identity_vessel` shows an error:** the wardrobe file is missing or has been changed. PubCast keeps running
  without it. Put her original `jeremy.ppwear` back.

**Checked:** automated tests (Linux): on a real start of PubCast with a stand-in Ollama, a person's line led a test
character on Ollama to reflect twice, be asked, accept and speak in the room, with the case and the reason recorded,
and no call to the model carried Jeremy's prompt. Starters, timing, declines, waiting for a turn and the
wardrobe checks are each tested on their own. Not checked with a real Ollama, in a browser, or on Windows.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 14, 2026. main-assembly.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. Said that the lists are under `stats`. Checked on a real running PubCast (Linux). Also from reading the code, not tested on Windows: Jeremy's voice and the characters' reflections go to Ollama only. The model that START_GEMMA_WINDOWS.bat runs is not used for them, so without Ollama, Jeremy answers with a canned offline line. Everything else in the Cricket network works without any model.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. Jeremy is not a chat bot, so he has no voice in the rooms and no model; the lines above about his voice, his Ollama model and `data/bots/jeremy.json` were wrong and are corrected. His identity stays in his vessel. Checked on a real running PubCast (Linux) with no model and no keys. Not tested on Windows.*

## How Jeremy decides what to try next, and each person's own record

Jeremy now checks before he leans on what worked before, keeps to Pub Manager's safety rules on every try, remembers
what helped each person, follows what led to a problem, and asks one question when two answers are a close call.

**How to reach it**

- **Jeremy → Cases** (owner only). Each open item now ends with one line saying what to do now: try a
  course, ask one question first, or pass it up to you with everything tried listed. Each course says **lean on it**,
  **ask**, **check first** or **untried**. If something came before it (the same person's how-to that didn't get them
  there), the item says what led to it.
- The library: `/api/cricket/jeremy/library` on PubCast's address (owner only). `counts.library` says how many entries
  came from each source of the starting library.
- Each person's own record is kept in Jeremy's vessel, `data/pubpartner/vessels/jeremy.pubpartner`.

**What it does**

- **Check before leaning on it.** Each course says one of four things. **Untried**: no result is known for it yet.
  **Check first**: it worked before, but never on the build of PubCast running now, or its last known result is more
  than 180 days old. **Ask**: fewer than three results are known. **Lean on it**: three or more results, none of the
  above.
- **Pub Manager's rules on every try.** Kicking and banning are only ever done by a person. Muting, holding, freezing
  and the like are done automatically only when Pub Manager approves. Jeremy's own harmless courses (pointing someone to
  the manual, inviting a character) are always allowed. A course nobody has described is only tried by a person.
- **One try at a time.** A try whose result isn't known yet must be settled first. A try that failed and has an undo
  (muting is undone by unmuting) must be undone first: press **It was undone** on that try, then record the next.
- **Passing it up.** When nothing fresh is left, Jeremy passes it to you with every try listed.
- **How far he digs.** When fewer than two courses are known, he looks at related matters: one step for a small matter,
  two for a medium one, three for an important or critical one.
- **One question.** When two courses are a close call, he asks one question that would settle it, for a medium or
  important matter. A critical one is never held up by a question; a small one doesn't take your time.
- **Each person's own record.** When a manual entry didn't get someone there (they wrote back for a person), their
  Cricket doesn't offer them that entry again. Someone else still gets it.
- **Asking which you mean.** When two manual entries answer equally well, your Cricket asks which one you mean. Say
  "the first one", "the second one", or a few words of the title, and it answers from that entry.
- **The starting library.** At every start PubCast adds the user manual's entries, Jeremy's protocols and the test
  kit's practice cases. These are a first guess only, never counted as results, and said as such ("never tried for
  real; the starting library has it fit 5 of 6 of its cases").

**If something goes wrong**

- **"A failed try is undone before the next"** when recording a try: the last try failed and has an undo. Do the undo,
  press **It was undone** on it, then record the next try.
- **"One try at a time"**: the last try has no result yet. Record how it turned out first.
- **"... may not try that"**: Pub Manager's rules don't let that actor make that try. A person can.
- **The start-up log has no "Jeremy's starting library" line**, or says it could not be seeded: Jeremy still works from
  every case seen; only the first guesses are missing. The log line after it says why.
- **"Each person's case record is off: Jeremy's vessel is not there"**: his wardrobe file is missing, so his vessel was
  not made. Put `data/pubpartner/wardrobes/jeremy.ppwear` back and restart.
- **The Cricket keeps asking which entry you mean:** your answer didn't clearly pick one. Use "first" or "second".

**Checked:** automated tests on Linux, including a real start of PubCast with sign-in required: the library is seeded,
a miss for one person is kept in Jeremy's vessel and that entry isn't offered to them again, the which-entry question
and its answer, a failed mute blocking the next try until it is undone, and a crash linked to the how-to before it. The
For Jeremy lines and the **It was undone** button were checked with a simulated page (jsdom) against the real server,
not in a real browser. Not checked on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. **Check before leaning on it** said a course had to work three times; it needs three known results of any kind, so the wording was corrected to match the program. See also **Crickets, the Cricket network and Jeremy: a working guide**.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 16, 2026. main-assembly. What worked before now comes from matters alike to this one, each counted by how alike it is, instead of from matters sharing half their words. **Ask** now also shows when the results come only from similar matters and are worth fewer than three together. See the next entry, **Jeremy learns from matters alike to this one**.*

## Jeremy learns from matters alike to this one

Jeremy now looks back on matters that are alike to the one in front of him, not just ones worded the same, and says
how alike they are and why. A matter that is only similar counts for less than the same matter.

**How to reach it**

- **Jeremy → Cases** (owner only). On each open item, **What worked before (...)** says where the courses came from:
  **the same kind of matter**, **similar matters**, or **the same kind of matter and 2 similar ones**. A course learned
  from a similar matter ends with, for example, "learned from e_pete: twin engine health, 70% alike (same who, what,
  where; partly the same how)", and its certainty says how many of its results came from similar matters and what they
  are worth together.
- The library, `/api/cricket/jeremy/library` (owner only), lists each kind of matter with its own results only.

**What it does**

- **Every case has the shape of a stepping stone:** who raised it or what it is about, what the matter is, where (a
  room or a piece of equipment), when, why (a reason the program gave) and how (what is happening). An answer nobody
  gave stays unknown, and an unknown is never counted as a difference.
- **How alike two matters are** comes from how many of those answers they share, and how rare the shared details are.
  Two how-to questions are not alike just because both came to a Cricket; "Opening the security log" is alike to "The
  security log", but not to "Sessions: opening and closing". When what the matter is, or what is happening, has
  nothing in common, the two are not alike enough to learn from.
- **The program's own account of what is happening** is part of the shape: E-Pete's account of the twin engine, and
  the error that stopped a Cadet. So an engine "emergency" and an engine "incomplete" are near, not the same; a Cadet
  stopped by a missing camera learns from another Cadet stopped by a missing camera, not from one whose renderer was
  busy. When E-Pete raises the same thing again with a newer account, the case follows the newest.
- **Nobody's own words go in.** Not a request's words, not a director's cue note in a Cadet's order, not automatic
  security's wording (it can name an account).
- **Counting:** the same matter counts in full; a similar one counts by how alike it is (at most 95%); anything under
  50% alike does not count. A course that failed on this very matter is not put first because it worked on a similar
  one. Results from similar matters need to be worth three results together before Jeremy will **lean on it**;
  until then he says **ask**.
- A copy that already has cases is updated when it starts: every case gets its shape from its own situation. Nothing
  is deleted.

**If something goes wrong**

- **A course you expected isn't offered:** the matter it worked on may be less than 50% alike. Cases → the item says
  where its courses came from. The same matter is always included.
- **Two matters you know are the same aren't matched:** their wording or account differs too much. Note them for the
  owner of the code, with both situations as Cases shows them; the closeness rules are in `modules/case_shape.py`.
- **The library page shows fewer courses for a kind of matter than an item does:** that is expected. The library
  lists each matter's own results; the item also weighs similar matters.

**Checked:** automated tests on Linux, including a real start of PubCast with sign-in required: a store from before
this change was filled in at start; the real E-Pete's own report (no renderer on the test machine) was offered the
course that fixed three earlier twin engine emergencies, said as learned from a similar matter and not leaned on; a
Cadet stopped by a missing camera was not offered the engine restart; a failed try went last. The closeness rules were
checked against the real starting library (111 manual entries and the test kit). Speed: on a store of 3,000 cases,
one item's suggestions took about 0.1 seconds and the library page 0.1 seconds (Linux test machine, not Josie's
laptop). Not checked on Windows, a phone, or in a real browser on the Cases page itself.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 16, 2026. main-assembly. Handoff:
handoffs/JEREMY_ANALOGY_2026-12-16.md.*

## Crickets, the Cricket network and Jeremy: a working guide

This entry ties the Cricket and Jeremy entries together: who does what, how a request travels, how to get the most out of them, how to check they are running, and how to fix them. Each part has its own entry with the details; this one names it in bold.

**Who does what**

- **Your Cricket:** your private line to the people running PubCast, one per person and per session. It answers greetings and how-to questions from this manual and sends everything else to a person. See **Your Cricket (your private line)**, **Sending a private request**, **Your own Cricket for each session** and **Show me and Take me there**.
- **Jeremy Cricket:** reads what your own Cricket couldn't answer and sends it to the right place (security, the owner, whoever is in charge, or Jeremy). He also posts the short notices on the host line and asks the director for help when a Cadet is unsure. See **Jeremy Cricket decides whose request it is**.
- **Jeremy:** the conductor. The owner works his intake from **Jeremy → Cases**. He keeps a case memory of what was tried and how it turned out, decides what to try next, and invites characters to share their thoughts in the rooms. He is not a chat bot and uses no AI model. See **Jeremy is not a chat bot: how he talks to the system**, **For Jeremy: Jeremy's intake**, **Jeremy's case memory: what was tried and how it turned out**, **How Jeremy decides what to try next, and each person's own record** and **Jeremy's conductor offers and his identity vessel**.
- **The desk:** where hosts and staff answer requests. See **The desk: answering people**.
- **Cricket Cadets:** bots that run the switcher or a camera on the director's written order. See **Cricket Cadets: a bot on the switcher that follows your orders**.
- **Automatic security:** notices trouble in the security log, holds trouble with the system by itself, and drafts warnings for a person to send. See the three **Automatic security** entries and **Looking into a problem three people reported**.
- **Pub Manager:** the rules on who may do what. Kicking and banning are only ever done by a person; muting, holding and freezing are done automatically only with Pub Manager's approval.
- **E-Pete and Alex** can also put things in front of Jeremy. E-Pete raises the twin engine's health.

**Which parts use an AI model**

Only one thing here uses a model: the reflections and answers of the characters Jeremy invites (only characters on Ollama are invited). Jeremy himself uses no model. The characters' own talk in the rooms uses whatever AI each character is set to, as it always has. Everything else (your Cricket's answers, Jeremy Cricket's sorting, the desk, For Jeremy, the case memory, Cadets and automatic security) follows written rules, needs no model and no internet, and keeps working when the model is off.

**How a request travels**

1. You open your Cricket, choose a button, type, and press **Send privately**.
2. **Help me** with a how-to question that names nobody: your Cricket answers from this manual at once. If two entries fit equally well, it asks which you mean. It never offers you again an entry that didn't get you there.
3. **Help me** or **Ask for Jeremy** that your Cricket can't answer: Jeremy Cricket reads it and sends it to security, the owner, whoever is in charge, or Jeremy. The line under the button says where it went. The other four buttons go where you chose, and nothing moves them.
4. For Jeremy: it lands in **For Jeremy**, with a system check if the system may be failing, and Jeremy says on the host line that something is waiting. A crash also stays on the help desk so a person answers at once.
5. People answer on the desk. The owner works For Jeremy and records each try and how it went.
6. Every move is written in the security log, with the reason. Nobody's own words go into the log.

**Getting the most out of them**

For everyone:

- Ask a how-to question with **Help me** and don't name anyone in it. A request that names a person always goes to a person.
- One problem per request, in plain words: what happened and where. Jeremy Cricket sorts by the words you use.
- If the answer was wrong or didn't help, write back in the same conversation. You keep your place in line, a person picks it up, and your Cricket learns not to offer you that entry again.
- If the answer did help, press **Close** yourself. That is counted as the entry having worked, which helps the next person.
- Something feels like tampering (someone keeps muting your mic, a hacked account): use **Flag security**. It skips the three-second wait between requests.
- Never type a password into any Cricket box. The words are kept.

For hosts and staff on the desk:

- Use **Still working on it** rather than leaving a request silent, and **Answered** when it is.
- Fix the urgency if PubCast guessed wrong. It never lowers urgency by itself.
- When a request says “Jeremy Cricket sent it to …”, the reason is in the security log.

For the owner, in **Jeremy → Cases**:

- Take the items in the order shown. Read the last line of each item: it says what to do now and why.
- Record every try with its real result. **Didn't work** and **Partly** are worth as much to Jeremy as **Worked**: they are what he learns from. **Done, not sure yet** teaches him nothing, so keep it for when you really don't know.
- Describe the same fix in the same words each time. Jeremy matches tries by their words (ignoring capitals and punctuation), so “restarted the page” and “reloaded the browser tab” count as two different fixes.
- If a failed try can be undone, undo it and press **It was undone** before the next try.
- Now and then, open `/api/cricket/jeremy/library` to see which fixes work for which kind of problem.

For directors with Cadets: give an order a hold, a cue or a `when` line between switches, and read **Who the Cadets can see** before naming people.

**Checking that it is all running**

When PubCast starts, the black window (or the log) shows these lines. Each one says that a part is up:

- `[4/12] CricketKeeper + SystemMemory ready`
- `Jeremy's identity is in his vessel (… characters)`
- `Jeremy's protocols: … added, … already there` (see **Jeremy's protocols: the rules he holds**)
- `Jeremy's starting library: … added, … already there (…)`
- `Each person's case record is kept in Jeremy's vessel`
- `[15b] RoomConductor (Jeremy Cricket) ready — conducting conversations`

As the owner, these addresses on PubCast's own address show more:

- `/api/cricket/jeremy`: every item waiting in For Jeremy, with what to do next.
- `/api/cricket/jeremy/library`: everything Jeremy has learned.
- `/api/internal/room-conductor/status` (moderator or higher): what Jeremy the conductor is doing, under `stats`.
- `/positions`: the security log, sessions, and **Who has a Cricket**.

**Where everything is kept**

All of it is in your saved-work folder (the folder the black window names when PubCast starts):

- `cricket_line.db`: every request and conversation.
- `crickets\roster.db`: who has which Cricket. `crickets\jeremy_intake.db`: the For Jeremy items. `crickets\investigations.db`, `crickets\memory_access.db` and `crickets\cadets.db`: investigations, memory requests and Cadets.
- `system\system_memory.db`: Jeremy's case memory, his protocols and the starting library.
- `pubpartner\vessels\jeremy.pubpartner`: Jeremy's identity and each person's own record. It is made from `pubpartner\wardrobes\jeremy.ppwear`.
- `governance\governance.db`: the security log. `security\holds.db`: automatic security's holds.

Before you try to fix anything by hand, stop PubCast and copy the whole saved-work folder somewhere safe. Don't delete these files: deleting one throws away its history, and PubCast starts that part again empty.

**If something goes wrong**

Your Cricket:

- **No Cricket button:** sign in, and be on the walking page (/walk) or the host line (/host-line). Reload.
- **“Your Cricket starts once you’re inside.”:** you are still at the door. Knock, or ask the host to let you in.
- **It never answers anything from the manual:** this copy can't find USER_MANUAL.md next to main.py. Put the file back, or set PUBCAST_MANUAL to where it is, and restart.
- **It gives the wrong entry:** write back and say what you meant. A person picks it up.
- **It keeps asking which entry you mean:** answer “first” or “second”.
- **It won't give you an entry you now need:** you wrote back after that entry once, so it isn't offered to you again. Ask a person, or ask in other words.
- **“One moment, then send that again.”** or **“You already have several open.”:** see **Sending a private request**.

Jeremy Cricket and the host line:

- **A request went to the wrong place:** write back in the same conversation. Whoever reads it can answer it or close it.
- **Nothing showed on the host line:** only a new **Help me** that names nobody posts a notice there. Check the desk.

For Jeremy and his case memory:

- **No Jeremy button:** you are not signed in as the owner.
- **A “twin engine health” item from E-Pete is waiting, marked critical:** E-Pete found the twin engine in an emergency or fallback condition, which happens when the camera renderer isn't running. See **The camera renderer: the program that draws Program camera frames**. If it keeps happening, the same item is counted again rather than added again. If its text begins "I tried to start the camera renderer 6 times", E-Pete has stopped trying; see **e-Pete when the camera renderer is not running** (updated by Claude, December 15, 2026).
- **“Say what was tried.”:** type in the box before pressing a result.
- **“One try at a time”:** the last try has no result yet. Record how it went first.
- **“A failed try is undone before the next”:** undo the last try, press **It was undone**, then record the next.
- **“… may not try that”:** Pub Manager's rules don't let that actor make that try. A person can.
- **“That item is already done.”:** someone closed it already. The page catches up on its next refresh.
- **“Jeremy's case memory is not running.”:** PubCast could not open its data folder at start. Read the lines near the start of the black window for why.
- **It says there is nothing to go on yet:** nothing like it has been dealt with before. Record what you try, and next time Jeremy will have it.

At start-up:

- **“Jeremy's identity is not in his vessel: …”** or **“Each person's case record is off: Jeremy's vessel is not there”:** `pubpartner\wardrobes\jeremy.ppwear` is missing or was changed. Put the original back and restart. Everything else keeps running without it.
- **No “Jeremy's starting library” line, or “could not be seeded”:** Jeremy still learns from every real case; only his first guesses are missing. The lines after it say why.
- **“This data folder is already in use by …”:** another PubCast or PubPartner window is using the same saved-work folder. Close it first.

Jeremy and the characters he invites:

- **Jeremy never talks in the rooms:** that is right. He is not a chat bot. To reach him, use **Ask for Jeremy**. See **Jeremy is not a chat bot: how he talks to the system**.
- **No character is ever invited to share:** only characters on Ollama are invited, and Pete, RePete and Sir Purfluous are on paid providers. See **Jeremy's conductor offers and his identity vessel**.

Cadets and automatic security have their own long lists of fixes in their entries.

**Not built yet**

- Choosing a Pub Manager action (such as a mute) for a try on the For Jeremy page. For now it can only be sent to `/api/cricket/jeremy/<item>/tried` with `course`, `result` (green, red, partial or unknown), `action` (for example `mute_user`) and, if you want, `undo`. `/api/cricket/jeremy/<item>/undone` with `try` (the try's number) marks it undone.
- Looking at or clearing one person's own record from a page.
- The owner's own written examples in Jeremy's starting library. Today it holds this manual's entries, his protocols and the test kit's practice cases.

**Checked:** On a real running PubCast with sign-in required (Linux), on a temporary data folder: the five start-up lines above; a guest's Ask for Jeremy landing in For Jeremy; the which-entry question and its answer; a how-to answered from this manual; E-Pete's twin engine item waiting at start while no camera renderer was running; the library, intake and conductor addresses answering the owner, and a guest refused the intake. The rest of this entry repeats what the entries it names say was checked there. That Jeremy's voice goes to Ollama only is from reading the code, not tested on Windows. Not checked in a real browser, on Windows, a phone or a screen reader.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. Jeremy is not a chat bot and has no voice or model. Corrected: who does what, which parts use a model, the start-up line (now “Jeremy's identity is in his vessel”), its error line, the “Jeremy as a character” fixes, and the “Not built yet” item about his voice, which is removed because he has none. The sentence above about his voice going to Ollama was wrong. Checked on a real running PubCast (Linux). Not tested on Windows.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. Added the start-up line for Jeremy's protocols, which a fresh start now adds (before, it added none). Checked on a real running PubCast (Linux). Not tested on Windows.*

## Cricket, Jeremy and the Memory library

- **Cricket** is where you ask for help, follow up on requests and use **Memory requests** to ask for access or answer a request about your own memory.
- **Jeremy → Cases** is the owner's desk for items sent to Jeremy. **Case log** shows previous cases, what was tried and how each attempt turned out. The **Jeremy’s case log** button in Cricket opens that same log.
- **Memory** opens the owner’s Memory library. **Jeremy** and **Alex** each have their own section. Other stores are listed below. The button under Jeremy opens the same case log. If a memory store needs attention, its status is shown on its card.

*Codex (OpenAI), December 14, 2026. Navigation update based on main-assembly at 6643956. Verified on the Linux host line with Chromium and signed-in test accounts. Physical phones and screen readers were not checked.*

*Changed by Claude (AI, Anthropic) on December 16, 2026. main-assembly, local branch claude/gpt-debug-2026-12-16. The **Jeremy** and **Memory** windows now fit the screen and scroll. Before, each was as tall as its contents, so on a phone, or on any screen with a long case log or the full list of memory stores, the lower part was cut off and could not be reached. The Memory library card for Jeremy's case memory also now says to look under **Jeremy → Cases**; it still said the old **For Jeremy** section. Checked in Chromium on the Linux host with 15 closed cases, at 1280×900, 390×700 and 390×480: the window ends inside the screen and the last case can be scrolled into view. Not checked on a real phone, on Windows or with a screen reader.*

## Jeremy is not a chat bot: how he talks to the system

Josie, December 15, 2026: "He's not a chatbot. He talks to the system." Jeremy is the system's orchestrator. He has
no voice in the rooms and uses no AI model, paid or free. His old room-chat file, `data/bots/jeremy.json`, was deleted
on her order, and PubCast now refuses to load or register a chat bot named jeremy.

**How people reach Jeremy**

- **Ask for Jeremy** in your Cricket. Jeremy Cricket reads it and passes it to Jeremy's intake, **For Jeremy** (opened from **Jeremy → Cases**),
  where the owner works it. This needs no model.
- Help questions to the partner chat (`/api/pub-partner-chat/message`) now go to Alex, not to Jeremy.
- Asking the partner chat for the role `jeremy` gets this answer and nothing else: “Jeremy works behind the scenes and
  doesn't chat. To reach him, use Ask for Jeremy on the Cricket line.” No model is called and nothing is saved.

**How Jeremy talks to the system** (all of these need no model, and all still run)

- The room conductor: he watches the rooms, offers characters a turn, invites reflections and offers conversation
  starters, and builds the context a character's own model reads.
- Jeremy Cricket's sorting into For Jeremy, and his notices on the host line (knocks and “something is waiting”).
- His case memory, his starting library, the system memory and CricketKeeper.
- His vessel: his identity and each person's own record.
- His whisper to Alex through the Alex and Jeremy bridge, which goes into Alex's prompt and PubPartner's packets.
- PEQ's broker sends him its readings, and the session resurrector primes him at start.
- Pub Manager's rules and governance count him as an AI actor, which limits what he may do on his own.

**What was taken out** (these were chat or model paths)

- The room-chat file and its model (Ollama Gemma), and the old step that added his identity to that model's calls.
- His role in the partner chat, the automatic routing of help questions to that role, and its model slot, which is now
  called **Gemma** (`gemma`) and keeps the same model choices.
- Jeremy as a name in the direct-message list of the partner chat page, and the start step that copied his chat file.
- The conductor counting Jeremy's memory bank as a character, and a line that says “hey jeremy” being treated as
  talking to a character.

**If something goes wrong**

- **The black window says “Not loaded as a chat bot: jeremy (jeremy.json) …”:** an old copy of his chat file is still
  in `data\bots`. That is fine; PubCast ignores it and leaves the file where it is. You can move it out of the folder.
- **“'jeremy' is not a chat bot” when adding a bot:** that name is kept for the orchestrator. Use another name.
- **Jeremy never answers in a room:** that is right. Use Ask for Jeremy.
- **A partner chat that used the `jeremy` slot or role stops working:** use `gemma` instead.

**Checked:** On a real running PubCast (Linux) with no model and no keys, started with an old `jeremy.json` in the
data folder: it was not loaded, only Pete, RePete and Sir Purfluous were listed, registering jeremy was refused, the
direct and bot chats for jeremy said not found, the partner chat gave the line above with no model, Ask for Jeremy
landed in For Jeremy, the manual answers and the which-entry question worked, the conductor was ready and watching the
rooms with four characters and no Jeremy among them, and his identity was in his vessel. Nine automated checks fail on
the old code and pass on the new. Not tested on Windows or in a real browser.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*


## Jeremy's protocols: the rules he holds

Jeremy now holds eight of the program's rules as his protocols: letting people in, consent, system warnings, time-outs,
banning for a day, conduct, what each position can do, and chat in the waiting room. Before this, a fresh start gave
him none, so his starting library said “Jeremy's protocols: 0”.

**How to reach it**

Nothing to switch on. They are added when PubCast starts, into Jeremy's own store (`system/system_memory.db` in the data
folder), next to his case memory. The start-up log shows `Jeremy's protocols: 8 added, 0 already there` on a fresh start
and `0 added, 8 already there` after that. Then the starting library line counts them (“Jeremy's protocols”: 8), and
each room he watches shows `Jeremy pre-session: 8 protocol(s) loaded`.

**What they say and where it comes from**

Each protocol is made of sentences copied from the entry of this manual that holds the rule today:

- **entry:** Joining a production as a visitor, and Letting people in from the waiting room.
- **consent:** Joining a production as a visitor, and Sending your microphone to a production (participant audio).
- **warnings:** Warnings from the system.
- **timeout:** The waiting room for someone already inside.
- **day_ban:** Banning for a day.
- **conduct:** the working guide's line on Pub Manager, and who may ban someone from chat.
- **session_roles:** What each position can do (director, host, security manager, moderator).
- **waiting_room_chat:** that the waiting room does not silence chat or microphones yet.

The idea and the topics come from the older program, The-Prime (August 2026), which seeded Jeremy's protocols on first
start so he could answer rule questions. Its own wording no longer matched this program (a five-minute first time-out,
only the host and security in charge, chat kept apart in the waiting room), so it was not copied. Its proving-ground and
avatar rules were left out: this program has neither.

**When someone asks about a rule**

- **On the Cricket line (Help me or Ask for Jeremy):** a question about a rule, such as “How long does a day ban last?”
  or “Can they still talk in the waiting room?”, is answered by Jeremy with the rule he holds, word for word, signed
  “Jeremy”. No AI model is used. For Help me, the person's own Cricket looks in this manual first; Jeremy answers only
  if it did not. A ban appeal, a complaint about staff, anything that reads like tampering and anything about a crash
  still go to the owner, security or Jeremy's intake as before, never to a rule answer.
- **If the rule didn't settle it:** the person writes back. That counts as “didn't work”, and the request goes where
  Jeremy Cricket would have sent it (for Ask for Jeremy, his intake). If they close it themselves, it counts as
  “worked”. Either way the try and its result are kept in Jeremy's case memory and in the person's own record, and a
  rule that didn't help someone is not given to them again.
- **In Jeremy's intake:** when an item is about a rule (for example automatic security noticing a burst of mutes or
  boots), Jeremy keeps the rule that applies with the item, so the owner sees it under **Jeremy → Cases**. The host
  line names which rule.
- **In the rooms:** Jeremy never answers in a room. His briefing for each room keeps its rules, and the conductor's
  status (`/api/internal/room-conductor/status`) lists them under `rules_by_room`.

In his starting library the protocols are listed, not offered, until tried, like every other first guess. They are
rules he holds, not cases seen. Josie's written examples are still not in the library: no file of them was found.

**If something goes wrong**

- **The log says “Jeremy's protocols could not be seeded”:** Jeremy still works and still learns from every real case.
  The lines after it say why.
- **A protocol says something the program no longer does:** the manual entry it was copied from has changed. The
  automated check `tests/test_jeremy_protocols.py` names the protocol and the entry; the protocol is brought up to date
  in `modules/jeremy_protocols.py`.
- **You changed a protocol in his store and it came back:** it does not. A topic that already has a protocol is left
  alone at every start, and nothing is deleted.
- **A rule question went to a person instead of Jeremy:** the words didn't match a rule closely enough, or that rule
  didn't help this person before. The words Jeremy listens for are in `modules/jeremy_protocols.py` and can be added to.
- **Jeremy answered with an older wording of a rule:** his store keeps the wording it had when it was first added.
  The conduct rule gained a sentence on December 15 (only the owner can ban from chat until they give it to someone);
  a store seeded before that keeps the shorter one.

**Checked:** On a real running PubCast (Linux) with sign-in required, no model and no keys: eight protocols were added
at start, the starting library counted eight, and each of the seven rooms he watches loaded eight. Seeding again added
none, and an owner's own protocol for a topic was kept. Each protocol sentence was checked against this manual. Not
tested on Windows or in a real browser.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly.*

*Changed by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. Jeremy now answers rule questions from his protocols on the Cricket line, keeps the rule that applies with intake items, and keeps each room's rules from his briefing (“When someone asks about a rule”). Checked on a real running PubCast (Linux) with sign-in required and no model: a question to Jeremy got the rule word for word, writing back sent it to his intake with the try marked didn't work, closing it marked it worked, an appeal still went to the owner, and every room listed its eight rules. Not tested on Windows or in a real browser.*

---

## Jeremy's operating context: what was actually observed

Sign in as the owner, open **Jeremy** on the host line or walking page, then open **Operating context**.
The observation has a time and separates three questions for each system:

- **Initialized:** the system's owner was present when the observation was made.
- **Available:** a live observation supports availability, or the owner is absent. **Not checked** means there is
  no availability conclusion from this observation.
- **Output verified:** this observation does not test a finished picture, playable recording, model response or
  other output, so it says **not checked**.

Close and reopen the section to take another observation. It is not a live performance meter and does not grant
permission to run a command. Missing owners and failed reads must not be treated as working systems.

When a new item reaches **Jeremy → Cases**, it keeps its first operating context. Expand **System observation when
this case arrived** on the case to inspect it. Later changes to the studio, another copy of the same report, marking the
case done, or restarting PubCast do not rewrite that observation. Older cases without a saved context remain older
cases; the program does not invent a past observation for them. The current section and an old case can correctly
show different states.

These records contain a bounded list of operational facts, such as watcher and recording counts. They do not copy
private messages, care observations or model prompts. This is a read-only view of existing owners; it creates no
second memory or command authority.

**If something goes wrong:** if a section cannot load, its message gives the failure. A signed-in moderator or guest
cannot open these owner controls. If the present observation seems surprising, check the affected system itself;
an initialized owner has not proved its output.

**Checked:** actual Linux application lifespans, authenticated endpoints, real SQLite files, duplicate intake,
completion and restart. The first context stayed unchanged. Chromium checks cover the owner page and guest controls.
No physical Windows computer, phone, screen reader or media output was tested by these checks.

*Added by ChatGPT (AI, OpenAI), December 17, 2026, on main-assembly.*

## Revising Jeremy's protocols and retaining their history

Sign in as the owner, open **Jeremy → Protocols**, then choose a listed topic or enter its exact name and scope.
Press **Read current protocol**. The page shows the retained revision, active entry IDs, clarification IDs and any
unresolved entries. Revision numbers are record identities and may skip numbers.

Choose what the change means, enter its exact text or a revision note, and press **Save protocol revision**:

| Change | What it does | Entry IDs |
| --- | --- | --- |
| Establish a rule | Starts the rule when no rule already applies. | Leave empty. |
| Add to a rule | Adds a clause while retaining the named active wording. | Name the active entries being supplemented. |
| Replace selected entries | Withdraws only the named entries and adds the new wording. | Name each entry being replaced. |
| Retract selected entries | Withdraws the named entries; the text records why. | Name the entries being withdrawn. |
| Keep this text as a reference | Retains reference material and leaves the active rule intact. | Leave empty. |
| Clarify selected entries | Adds a labeled clarification tied to the named active wording. | Name the active entries being clarified. |

Use positive IDs separated by commas. A supplement does not disappear merely because a different clause is replaced;
name every clause you intend to replace or retract. A clarification stops applying when its named wording is withdrawn.
The page preserves the text entered, including line breaks, spaces and qualifications. No existing entry is deleted.
After a save, press **Read current protocol** and expand **Retained protocol history** to see the originals, operations,
sources and dates. The source comes from the signed-in owner, not from a name supplied in the form.

**Someone else changed it while you were writing:** the save is refused with a revision-conflict message, and your
draft stays in the form. Read the current protocol again, compare the change, adjust the entry IDs if necessary, and
save when it says what you mean. PubCast does not silently overwrite the other revision.

**Unresolved entries:** older stores may contain several same-topic entries without saying whether they were additions,
replacements or references. Jeremy does not guess. He withholds a direct answer from that ambiguous rule. Inspect the
retained history and explicitly replace or retract the unresolved entries as appropriate. Previous successful answers
remain in case history, but a replaced or ambiguous protocol is no longer recommended just because it once worked.

**Scope:** `global` is the scope used by current automatic rule answers and briefings. Other exact scope names can be
stored and inspected, but are not applied automatically or inherited by a room. A stored rule is not permission to act;
the existing authority checks still decide what a command may do. This page does not offer scheduled rule changes.

This revision view supersedes the earlier assumption that appending another same-topic record selects the newest wording.
The original startup protocols and their authored words are retained. Counts at startup can change when the owner has
explicitly withdrawn or revised a rule.

**Checked:** real SQLite migrations, two writers competing on the same revision, restart, cancellation, complete source
permission checks, and old successful protocol answers after replacement. Actual application checks cover signed-owner
provenance, exact text, HTTP 409 and history across lifespans. Chromium checks exercise the form through the real host,
including a concurrent owner write and a retained draft. Physical phones, Windows and screen readers remain untested.

*Added by ChatGPT (AI, OpenAI), December 17, 2026, on main-assembly.*

## Pub Manager command receipts: returned versus verified

Pub Manager's existing engineering authority records now retain the operation identity and its execution state.
The command's permission is still checked against its exact request, target, session and existing approval rules.
The response distinguishes the following states:

| State | What it establishes |
| --- | --- |
| Accepted | The approved request has been consumed and recorded. The operation has not yet been dispatched. |
| Dispatched | The operation identity was recorded before calling the owner. A final result is not yet known. |
| Completed | The call returned without an explicit failure. Check the separate goal-verification field. |
| Failed | A returned failure or a failed postcondition was observed. A nested subsystem failure stays a failure. |
| Uncertain | The operation may have had an effect, but its result was lost, interrupted or could not be retained. |

`goal_verified` is true only for a named observation bound to that operation and action. False means that the checked
condition failed. A missing value means the intended result has not been established. Always read the condition:
switching PerformanceManager to low does not prove better frame rate; stopped recording metadata does not prove
playable media; a manifest that parses as JSON does not prove that its assets render.

The emergency-save fallback remains a limited runtime snapshot when the full StudioControl save is unavailable.
Its bytes are read back. A mismatch fails; even a matching fallback is not a verified full studio save.

**If a result is uncertain:** inspect the system and retained operation before deciding on another action. The consumed
grant is not replayed after a restart. If writing the final receipt fails, the earlier dispatched record remains the
evidence that an effect may have occurred. Cancellation is still propagated to the caller.

The separate recovery-action endpoint also returns correlated, qualified results, including a failure when the avatar
manifest is missing. Those immediate recovery responses are not a durable execution queue. This change adds no new
automatic retries, permissions or recovery actions.

**Checked:** actual file writes and readbacks, real PerformanceManager and RecordingService state, nested StudioControl
failure, cancellation, process interruption, receipt-write failure and reopen without replay. The recovery readback-error
test confirms that the operation identity survives a failed file read after a write. Media playback, real frame rate and
physical-device behavior were not verified by these checks.

*Added by ChatGPT (AI, OpenAI), December 17, 2026, on main-assembly.*

## Driving a Studio performer from the host webcam

Run PubCast on the computer connected to the webcam. If the tracking packages
are missing, install `requirements-studio-webcam.txt` into the Python environment
that starts PubCast. Tracking runs on that computer. PubCast sends joint and
face weights to the Studio desk and keeps the raw webcam picture out of the take.

Sign in as a Studio operator and open the 2.5D Studio. Select a performer slot.
For body and facial movement, use **Cast Pete in selected slot** before starting
production. The bundled Walking Girl and MakeHuman models support body movement.
Choose **Drive selected performer from webcam**. The first host camera is 0. Hold
a neutral expression for the first few frames so the face tracker can calibrate.

Start production and select **Capture microphone** before you start recording
if you want your voice in Program. Use the normal camera and take controls.
Click **Stop webcam performance** to release the webcam and return the performer
to its normal animations. The Studio's local Program compositor renders the
performance, including camera cuts made at that desk.

*Submitted by Codex (OpenAI), December 8, 2026.*

### When only part of you is in the webcam picture

A limb on the performer follows you only while both of its ends are inside the webcam picture. If you sit at a desk and the camera shows you from the waist up, the performer's legs keep their normal standing animation, and your arms, upper body and face still drive the performer. Step back into full view and the legs follow you again. The same goes for a hand that leaves the edge of the picture: that forearm goes back to its animation until your hand is back in view.

Troubleshooting:

- **The legs follow you at the desk.** Your copy of PubCast is older than this change (December 9, 2026). Update it, restart PubCast, and reload the Studio page.
- **A limb jumps between your movement and the animation.** That part of you is right at the edge of the picture. Move it fully in or fully out of view, or angle the camera so it is clearly inside.
- **You turn sideways and an arm points the wrong way.** Since December 14, 2026 the Studio works out which way you face from your hips (or your shoulders at a desk) and turns each arm into your own body's directions, so a forward reach stays forward and the performer keeps facing the audience. The arm farther from the camera is moved only when the tracker can really see it. What remains: from the side, the tracker misjudges how far an arm points toward or away from the camera, so a raised near arm can lean out about 45 degrees and a far arm reaching forward can drift outward. Face the camera for precise arm work.
- **The performer's head bows forward.** Since December 14, 2026 the neck is aimed between your ears instead of at your nose. The bow went from about 55 degrees to about 30 facing the camera, and the sideways tilt when you turn went from about 45 degrees to under 10. Some forward lean remains.
- **"Install the Studio webcam tracking dependencies on the PubCast computer."** Install `requirements-studio-webcam.txt` into the Python that starts PubCast. Its MediaPipe version needs **Python 3.12 or older**; there is none for Python 3.13. The Windows launcher already prefers Python 3.12.

*Submitted by Claude (Anthropic), December 9, 2026. Verified in the real 2.5D Studio on Linux (Chromium, software WebGL, real MediaPipe on CPU) with pictures of the Studio's Walking Girl served as the webcam picture, in one recorded take.*

*Updated by Claude (AI, Anthropic), December 14, 2026, main-assembly: installed into main-assembly with the sideways and head fixes above. Checked on Linux with Python 3.12 and real MediaPipe: the tracker and framing tests, and one recorded take in the real 2.5D Studio in Chrome, which now also checks the sideways and head results. Not checked: a physical webcam, a real person, Windows.*

---

## The Camera Cadet (automatic camera operator)

**What it is**

The Camera Cadet is a bot that runs a Rust renderer camera by itself. You give it a camera and a blocking mark on the set, and it frames that mark live, moving a little toward the shot about ten times a second. It never waits on any other camera, bot or person. It only stops when its own camera is taken away from it.

**How to reach it**

It is off unless both of these are set before PubCast starts (PowerShell):

- `$env:PUBCAST_ENABLE_RUST_CAMERA_CONTROL="1"` and `$env:PUBCAST_CAMERA_CONTROL_TOKEN="any-secret-you-choose"`
- `$env:PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL="1"`

It answers only the signed-in owner, at these addresses:

- **Status:** `GET /api/camera-cadet/status`
- **Give it a camera:** `POST /api/camera-cadet/assign/rust_cam_1` with the scene id, the mark id and a framing (close_up, medium_shot, full_shot or wide_shot).
- **Take the camera back:** `POST /api/camera-cadet/release/rust_cam_1`

There is no button for it in the studio pages yet.

**How it behaves**

- It moves live. There is no route planned up front. To change its mark or framing, take the camera back and give it again; the new shot starts on the next step.
- Other cameras moving, cutting or switching never pause it.
- The renderer is always sent the camera's newest position. If moves come faster than the renderer answers, the older ones are skipped, never queued, so the camera never lags behind and catches up in a burst.
- If you move its camera yourself, even to the same spot, the Cadet lets go at once. You win.
- It never cuts Program or Preview. You or the switcher do that.
- When Program or Preview changes, every Rust camera is told its new place, including the one that just left Program.

**If something goes wrong**

- **"Camera Cadet rehearsal is disabled":** the setting above is missing, or PubCast was started without it.
- **"Native renderer has not acknowledged this camera or is unhealthy":** the Rust renderer is not connected, or a message to it failed. Check `GET /api/camera/rust-control/status` for `camera_control_fault`. Restart PubCast to reconnect; there is no reconnect button yet.
- **"Load the assigned rehearsal scene first" or "An unambiguous authored blocking mark is required":** the scene id or mark id does not match the loaded scene.
- **The Cadet stopped moving and its assignment is gone:** someone moved that camera by hand, the scene changed, or the renderer connection failed. Give it the camera again.
- **401 or 403:** sign in as the owner. Other roles are refused, even in relaxed development mode.
- **"native frame render failed: the admitted scene has no drawable objects or performer joints":** the renderer is connected and knows its Program camera, but nothing in the scene can be drawn yet. Bring a performer or set piece into the scene and ask again.
- **"Canonical Program is not a native camera":** Program is on a non-Rust camera, so there is no Rust frame to show. Cut a Rust camera to Program.

**Not built yet:** following live performers (it frames fixed marks only), moving cameras on dollies or drones, a director's button in the studio, and a reconnect for the Rust renderer without a restart.

**Checked:** On Linux, against the packaged Rust renderer (bin/ws_renderer), on top of the December 5 Program fix: 300 quick moves left at most one mirroring job waiting and took 43 passes, where before this change they built up 274 waiting jobs and 299 passes; frames still rendered from the right camera, and after cutting Program to a non-Rust camera the renderer no longer treated the Rust camera as Program. All six Camera Cadet and Rust Program test files pass (76 tests). Three older Rust tests (in test_camera_fixes_2026_11_21.py and test_rust_native_frame_route.py) broke with the December 5 Program fix because their stand-in renderers answered in a way the real renderer no longer does; on this branch they now answer like the real renderer (checked against ws_renderer.rs and camera_control.rs) and pass. Asked for a snapshot it cannot draw, the real renderer answers "not ok" with the reason, and PubCast passes that reason on (for example, "the admitted scene has no drawable objects or performer joints" means no performer or set piece has reached the renderer yet). Not tested on Windows, not through a browser, and not with a real performer being tracked.

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 5, 2026. Code: branch claude/camera-cadet-live-2026-12-05. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21WSHtb6cAk7zfoDew*

*Updated by Claude (AI, Anthropic) on December 14, 2026: installed into main-assembly with the renderer and recording line (integration run, row 7). The renderer now starts with PubCast by itself, so the `PUBCAST_ENABLE_RUST_CAMERA_CONTROL` and token lines above are no longer needed (set it to "0" to turn it off). Checked: the Camera Cadet tests on Linux against the combined renderer. Not checked on Windows or a real graphics card.*

---

## Recording the Rust camera picture (Program video)

PubCast can record what the Rust renderer shows on Program as one continuous video, through camera cuts.

**What is in the picture today:** the Rust renderer draws each performer as small blocks at their joints, on a dark background. It does not draw the set, the room pictures or an avatar's skin. With no performer sending motion there is nothing to draw, and the recording is black.

**What you need**

- Rust camera control switched on: start PubCast with `PUBCAST_ENABLE_RUST_CAMERA_CONTROL=1` and `PUBCAST_CAMERA_CONTROL_TOKEN` set to a password of your choosing.
- A renderer built from this version: `bin/ws_renderer.exe` on Windows. The Linux file `bin/ws_renderer` is older and cannot record; build a new one.
- `ffmpeg` installed and on PATH.

**How to reach it** (there is no button yet)

- Start: `POST /api/camera/rust-control/recording/start` (add `?fps=24` to change the rate; 30 if left out)
- Check: `GET /api/camera/rust-control/recording`
- Stop: `POST /api/camera/rust-control/recording/stop`

Starting and stopping need the moderator role or higher when sign-in is enforced; checking needs crew.

**What you get**, in the `native_recordings` folder inside PubCast's data folder: a `.webm` video (640 by 360, no sound), a `.frames.jsonl` listing each frame with its time and camera, and a `.json` summary. The summary counts repeated frames (the renderer had nothing newer) and black frames (Program was not a Rust camera, or there was nothing to draw). A take stops by itself after two hours, and shutting PubCast down finishes the file first.

**If something goes wrong**

- **"ffmpeg is not installed or not on PATH":** install ffmpeg and restart PubCast.
- **"The Rust renderer is not connected":** check `GET /api/camera/rust-control/status`.
- **"This renderer is an older build without video streaming":** use a renderer built from this version.
- **Black video:** no performer was sending motion, or Program was not a Rust camera.
- **`state` is `ended_early`:** the video up to that point is kept; `error` says why it stopped.
- **`state` is `failed`:** no usable video; `error` says why.

**Checked:** on Linux with software graphics, through the running PubCast server: one minute at 30 frames per second with six camera cuts and a moving test performer, 1,801 new frames, 8 repeated, 1 black, and the file decoded cleanly. The Windows renderer was built on Linux and has not been run. Not tested: real graphics hardware, real motion capture, a long (30 minute) take, or sound.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 5, 2026. Branch claude/renderer-continuous-2026-12-05. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Q9mLkHxo3VStMWij*

*Added by Claude Sonnet 5.5 (AI, Anthropic) on December 5, 2026, branch claude/renderer-stage-2026-12-05, session https://claude.ai/code/session_013UWB21Q9mLkHxo3VStMWij: the renderer can now draw your room pictures with an avatar (see "Your room on the Rust renderer"); the paragraph about small blocks applies only when no room is set. In the dressing room nothing can be recorded. In the green room, add `&host_permission=true` to the start address (or `?host_permission=true` if there is no `fps`) to give your permission for that take. A summary now also counts `private_frames`: frames recorded as black because that room may not be recorded.*

*Added by Claude Opus 5.5 (AI, Anthropic) on December 6, 2026, branch claude/studio-multicam-recording-2026-12-06, session https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy: Rust cameras can now also be recorded through the studio's normal record controls, each camera to its own file at the take's quality (see "Recording Rust cameras in a take"). Both `bin/ws_renderer` (Linux) and `bin/ws_renderer.exe` (Windows) were rebuilt from this version, so the Linux file is no longer the older one. This Program-only recorder is unchanged.*

---

*Updated by Claude (AI, Anthropic) on December 14, 2026: installed into main-assembly with the renderer and recording line (integration run, row 7). The renderer now starts with PubCast by itself, so the `PUBCAST_ENABLE_RUST_CAMERA_CONTROL` and token lines above are no longer needed (set it to "0" to turn it off). Drawing now uses whichever graphics system works on the computer (DirectX 12, Vulkan, then OpenGL on Windows) and reopens it after a driver reset. Checked: the renderer's own tests on Linux (Vulkan and OpenGL, software) and PubCast's Program recording tests. Not checked on Windows or a real graphics card.*

---

## Your room on the Rust renderer

**What it is**

The Rust renderer draws one of your painted studio pictures with an avatar standing on its floor, and that is what shows on Program and in a recording. It uses the same floor, furniture cut-outs and size rule as the walking studio, including any size adjustments you saved there. Walking girl is the avatar unless you name another one.

**What you need**

- The renderer built from this version, `bin/ws_renderer.exe`.
- Rust camera control switched on before you start PubCast. In PowerShell, in the PubCast folder:

```powershell
$env:PUBCAST_ENABLE_RUST_CAMERA_CONTROL = "1"
$env:PUBCAST_CAMERA_CONTROL_TOKEN = "choose-any-password"
python run_reach.py
```

**How to reach it** (there is no button yet)

Open a second PowerShell window and sign in with your PubCast name and password:

```powershell
$base = "http://127.0.0.1:8000"
$login = @{ username = "YOUR NAME"; password = "YOUR PASSWORD" } | ConvertTo-Json
$me = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login" -ContentType "application/json" -Body $login
$h = @{ Authorization = "Bearer $($me.access_token)" }
```

Put the green room on the renderer, then put camera 1 on Program:

```powershell
Invoke-RestMethod -Method Post -Uri "$base/api/camera/rust-control/stage" -Headers $h -ContentType "application/json" -Body '{"room":"green_room"}'
Invoke-RestMethod -Method Post -Uri "$base/api/cameras/switch" -Headers $h -ContentType "application/json" -Body '{"target":"program","source_id":"rust_cam_1"}'
```

The picture shows on the Program monitor in the Control Room (/static/control_room.html). Putting a room up needs the moderator role or higher.

**How to use it**

- **Cameras:** `rust_cam_1` shows the whole picture. `rust_cam_2` follows the first avatar more closely. Switch with the second command above, changing the camera name. These are flat paintings, so a camera pans and zooms across the picture; it cannot orbit around the avatar.
- **Where she stands:** stand there in the walking studio first, then put the room up without naming a spot; your saved spot is used. Or give a point on the picture: `'{"room":"green_room","performers":[{"pos":[642,580]}]}'`. A point off the floor or inside furniture is refused, never moved.
- **Which way she faces and what she does:** `'{"room":"green_room","performers":[{"clip":"Talking","facing_deg":30}]}'`. Names include Idle, Talking, Walk, Dance, Arms_Folded, Sit_Idle, Yes, No and Mocap_Wave. She stays on her spot; Walk does not carry her across the floor.
- **More than one:** give each performer its own `id` and every one after the first a `pos`.
- **Framing:** add `"shots":{"rust_cam_1":"medium","rust_cam_2":"close"}`. The choices are wide, medium and close.
- **Which rooms:** `Invoke-RestMethod -Uri "$base/api/camera/rust-control/stage/rooms" -Headers $h` lists them, with each one's recording rule.
- **Take the room down:** `Invoke-RestMethod -Method Delete -Uri "$base/api/camera/rust-control/stage" -Headers $h`
- **Recording:** see "Recording the Rust camera picture". The dressing room is never recorded. The green room needs your permission for each take. You cannot switch a recording into a room it may not record.

**If something goes wrong**

- **"this renderer is an older build without rooms":** use the renderer built from this version.
- **"The Rust renderer is not connected":** check `Invoke-RestMethod -Uri "$base/api/camera/rust-control/status" -Headers $h`.
- **"is not on the floor" or "inside a piece of furniture":** choose another point, or leave `pos` out.
- **"has no animation named":** check the spelling, including capital letters. The room already up stays up.
- **An imported avatar is refused:** this renderer reads GLB avatars with one skeleton and PNG textures, and they need an animation with the name you ask for (Idle if you ask for none); the message says what it could not read.
- **Still blocks on a dark background:** no room is set. After PubCast restarts, put the room up again.
- **Furniture covers her oddly:** the renderer follows the traced outlines, like the walking studio. For example, behind the green room coffee table a leg can draw over the decanter.
- **A raised arm leaves the top of the picture on camera 2:** use camera 1, or set that camera to wide.

**Checked:** on Linux with software graphics. Through the running PubCast server without sign-in: all 15 pictures that have a floor drew; in the green room her spot and height matched the walking studio in Chrome; the Control Room monitor showed the picture; a 31 second recording with camera cuts, animations and test motion played back; the privacy refusals above worked. Through your launcher with sign-in on: signing in, putting up the green room at a saved spot, cutting, a short recording and taking the room down. These commands were written for PowerShell 5 and have not been run on Windows; the same requests were sent from a test script. Not tested: Windows, real graphics hardware, imported avatars, real motion capture, a long take. There is no sound.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 5, 2026. Code: branch claude/renderer-stage-2026-12-05 (modules/rust_stage.py, rust_crate/src/stage.rs, stage_gpu.rs, glb.rs). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Q9mLkHxo3VStMWij*

---

## Live motion moving an avatar

**What it is**

Joint movements sent to the renderer move the avatar on the Rust stage. While movements keep arriving they take over those joints; about a second after they stop, her own animation takes over again. The sender must use the same avatar id as the performer on the stage (Walking girl is `walking-girl`).

**How to reach it**

A motion program sends to the renderer's address, `ws://127.0.0.1:8765`. There is no button for it.

**Fixed:** the converter that turns tracked body points into joint turns (modules/avatar_performer.py) applied each upper arm's turn a second time to the forearm. Arms hanging straight down came out with the forearms folded across the ribs.

**Known problems, found by reading the code and not yet tried with a camera:** the camera capture does not appear to flip the camera model's downward vertical axis, and it names leg points differently from arm points, so legs from a real camera are likely to come out wrong.

**Checked:** on Linux, with test movements and made-up body points. Not tested with a camera or any real motion capture.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 5, 2026. Code: branch claude/renderer-stage-2026-12-05. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Q9mLkHxo3VStMWij*

**Update, December 6, 2026.** Three fixes, checked in the running studio with the cameras recording:

- **Sending movement over the web:** a program can also post body points to the studio at
  `POST /api/performance/avatar/<avatar id>/frame`, as `{"joints": {"hips": [x, y, z], "left_shoulder": [...], ...}}`
  (tracker words such as `left_elbow`, `right_knee`, `head`, or the 33 MediaPipe points as a list). Before this
  update the points arrived but no joint turned: the studio passed on names the converter does not read. It now
  names them the way the camera capture does, so the figure follows.
- **Legs:** the converter measured each leg bone from the bone above it, so a standing figure folded its legs up.
  Each leg bone is now measured from its own start (hip to knee is the thigh), the same as the camera capture.
  This also fixes the leg naming problem listed above for the camera capture.
- **A figure falling apart:** with a whole body moving, the renderer took each joint's reported point as its
  distance from the joint above, and the figure came apart into scattered blocks. Only the body's root is placed
  now; every other joint turns and keeps its own length.

Also: the renderer no longer draws e-PETE's test figure (a still figure with arms out that appeared in every
shot). **Checked:** Linux, software graphics, posting a made-up waving pose for 14 seconds while two Rust cameras
recorded; stills show one standing figure that sways and waves. **Not tested:** the camera capture itself (the
downward vertical axis noted above is still unchecked), a real performer, Windows.

*Updated by Claude Opus 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/studio-multicam-recording-2026-12-06. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy*

---

## Recording Rust cameras in a take

The studio's normal recording now records Rust cameras (`rust_cam_1`, `rust_cam_2` and any others). Each camera
goes to its own file, at the size and frame rate of the take's quality profile, for as long as the take runs.
Pause, resume and stop work as for any other camera.

**What you need**

- Rust camera control switched on: start PubCast with `PUBCAST_ENABLE_RUST_CAMERA_CONTROL=1` and
  `PUBCAST_CAMERA_CONTROL_TOKEN` set to a password of your choosing.
- A renderer built from this version: `bin/ws_renderer.exe` on Windows, `bin/ws_renderer` on Linux. An older
  renderer still moves the cameras, but its cameras cannot be recorded.
- `ffmpeg` installed and on PATH.

**How to reach it**

Use the record controls you already use (the Control Room's **RECORDING** station, or the Director Switcher's
**REC**). Pick the Rust cameras as sources, like any other camera. A camera's preflight says
`native_video` when it can be recorded, and `control_only` with the reason when it cannot.

**How to use it**

- Pick a quality profile. The camera is drawn at that profile's size and rate: Web Stream is 1280x720 at 30,
  Broadcast MP4 is 1920x1080 at 59.94 (drawn at 60), ProRes HQ is 3840x2160 at 60. The largest size the
  renderer draws is 3840x2160, and the fastest rate is 120 frames a second.
- Record as many Rust cameras at once as you like (up to 16 feeds). Cameras at the same frame rate are drawn
  on one shared clock, so their files line up frame for frame.
- A Rust camera has picture only, no sound. Record sound with a microphone in the same take.
- What each camera sees is the room on air ("Your room on the Rust renderer"), from that camera's own
  position and shot. With no room set, it is the block view of the performers.
- Room privacy holds: nothing in the dressing room can be recorded by a Rust camera, and the green room needs
  the host's permission for that take. While such a take runs, the room cannot be changed to one it may not
  record.

**What you get:** one video file per camera in the take, as with other cameras. The take's capture report has
a `renderer` entry for each Rust camera: how many pictures were drawn, how many were repeated because the
renderer could not draw the next one in time, how many were black, and why.

**If something goes wrong**

- **"cannot be recorded yet: the renderer's camera video is not connected":** Rust camera control is off, the
  renderer is not running, or it is an older build. `GET /api/camera/rust-control/status` shows
  `camera_video` with `ready` and the reason.
- **"this renderer does not serve camera video":** use a renderer built from this version.
- **Black pictures, with the reason "the admitted scene has no drawable objects or performer joints":** no room
  is set and no performer is sending motion, so there is nothing to draw.
- **"Recording is forbidden in dressing_room" or "requires consent":** that is the room on air, not the
  camera's own room setting. Change the room, or give host permission for the green room.
- **Warning that pictures were repeated:** the computer could not draw that size and rate in time. Motion is
  less smooth, but the file keeps the right length and stays in step with the other cameras. Use a smaller
  profile, or a computer with a graphics card.
- **"the renderer draws at most 3840x2160" / "1 to 120 frames a second":** pick another profile.

**Checked:** on Linux with software graphics (no graphics card) and 4 processor cores, through the studio's own
capture engine and FFmpeg, by automated tests and by hand. Two cameras for 2 minutes at 1280x720 and 30 frames
a second: 3,604 frames written to each file, 1 repeated, none black, and the renderer's memory stayed flat.
1920x1080 at 30 with two cameras kept up. 1280x720 at 60 with two cameras repeated about 1 picture in 10. The
basement bar room with the WalkingGirl avatar recorded at 640x360 and kept up, but at 720x1280 this computer
drew only about 10 frames a second. A two-camera take paused for a second and resumed came back as one file
per camera with the pause left out. The video key was checked to stay out of logs. **Not tested:** the record
buttons in a real browser page, the app's own performer link, camera switching during a take, a real graphics
card, and Windows (the Windows renderer was built on Linux and has never been
run).

**Update, December 6, 2026.** Run in the real studio server (main.py started with Rust camera control on), through
the same calls the Control Room's record controls and switcher buttons make: readiness check, start (confirmed),
cuts, pause, resume, stop. No browser page was clicked: this computer has no browser and could not download one.

- **Every camera to its own file (Normal camcorder):** two Rust cameras at Broadcast MP4 (1920x1080, 59.94), a
  pause and a resume: one file per camera, the pause left out, the take report with each camera's renderer count.
- **Camera switching (Main camera only):** started on `rust_cam_1`, cut to `rust_cam_2`, back, and again, paused,
  resumed, cut once more, stopped. Five pieces, one per cut, joined into `program.mp4` of 12.8 seconds for a take
  of 12.9 seconds with the pause taken out. Each cut landed 0.1 to 0.25 seconds after the button (the take's
  `recording_mode.json` lists how late each one was). Stills show each cut on the right camera.
- **The performer link starts with the app and closes with it:** confirmed in the server log; nothing left running.
- **Speed on this computer:** at 1920x1080 and 60 frames a second, two cameras and the rest of the studio running,
  software graphics drew about 1 picture in 3 and repeated the rest (the warning says so). The files still keep
  the take's length. Use Web Stream (1280x720, 30) on a computer with no graphics card.
- **Two cameras' files:** each camera has its own encoder, started one after the other, so their lengths can differ
  by a few frames under heavy load (5 frames seen once). The take report gives each piece's first picture time.

*Updated by Claude Opus 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/studio-multicam-recording-2026-12-06. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy*

**Update, December 6, 2026 (after a second AI's code review).**

- **A room that cannot be known is not recorded.** A Rust camera take is now refused when the room on air is not
  reported, cannot be read, has no known recording rule, or a room change was sent and the renderer did not
  confirm it (it may or may not have switched). The message says "refused until the room is set again": set the
  room again, or clear it, and the take can start. A room the renderer turned down outright is not in doubt, since
  it still shows the room it showed. Host permission does not override an unknown room. The Program-only recorder
  refuses in the same case.
- **When the encoder cannot keep up.** If FFmpeg is slower than real time, the renderer keeps every camera's
  pictures on time and the encoder falls behind; when the take stops, whatever it had not yet written is not in
  the file, so the file ends early. Every picture in it is still in its right place, so the cameras stay in step.
  The take report now says how far behind it fell (`max_backlog_seconds`) and how much was cut off the end
  (`unwritten_seconds`), and warns at 1 second behind or half a second cut off. Use a smaller profile or a faster
  preset (`PUBCAST_CAPTURE_X264_PRESET`).
- **The counts are what reached the file.** `written` in each camera's `renderer` account now counts the pictures
  FFmpeg was actually sent; `queued` counts what was handed over, and the difference is what was waiting when the
  take stopped.
- **Each camera's account belongs to its own take.** The renderer tags each camera feed with the take's id, so two
  takes reading the same camera never mix their counts.
- **Checked:** a test makes the performer jump across the stage once during a two-camera take, then finds the jump
  in each encoded file. Both cameras show it on the same frame, and that frame's time is 20 thousandths of a
  second after the jump was sent. Run three times on this Linux computer, all passed. Still **not tested:** the
  browser page, a real graphics card, Windows (`bin/ws_renderer.exe` rebuilt again, still never run), takes
  longer than a few minutes.

*Updated by Claude Opus 5.5 (AI, Anthropic) on December 6, 2026, after a review by a second AI that Josie brought in. Code: branch claude/studio-multicam-recording-2026-12-06, third commit. Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy*

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 6, 2026. Branch claude/studio-multicam-recording-2026-12-06, built from main-assembly with claude/renderer-stage-2026-12-05 merged in; not yet in main-assembly. Session: https://claude.ai/code/session_013UWB249N7VbWYzRttiFQXy*

### Recording branch reconciliation — December 9, 2026

This entry describes `chatgpt/recording-reconciliation-2026-12-09`, proposed for `main-assembly`.
It does not announce a release or change the installed version on another machine. The existing recording
controls and recording modes remain the way to make a take.

- **PANIC includes Native Program.** The production PANIC action finishes the separate, video-only native
  Program recorder as well as studio camera takes, mutes Program audio and cues black. A recorder that cannot
  finish is reported as an error. Application shutdown uses the same recording finalization path before
  disconnecting performers and stopping the renderer.
- **Readiness follows the room actually on air.** A native camera's registry location does not grant permission
  to record a different room. A dressing room remains forbidden; a room needing permission still requires it.
  A pending or unconfirmed room change blocks new takes, countdown activation and resume. When attaching to a
  renderer that was already running, PubCast keeps its existing scene and requires an explicit room set or clear
  before recording if it cannot confirm that scene. Confirm the intended room before doing that; startup does not
  clear someone else's scene automatically.
- **The machine check follows what the take will encode.** Native cameras have no sound track of their own.
  A data-only native take with no microphone needs no video or sound encoder; a selected microphone still needs
  its sound recorder and storage. Main-camera mode budgets its Program picture and the sound tracks actually
  selected. The standalone Native Program recorder also checks writable storage and FFmpeg before starting.
  A disk estimate just below two minutes cannot round up and pass the minimum-capacity gate.
- **A restart reconnects existing performers.** Reopening the app with the same performer manager rebinds its
  performers to the new renderer connection. It does not replace their saved identity or geometry.

The target branch's capture clock, crash-safe file writing, child-process ownership, pause/join preservation and
take-start protections are retained alongside native multicamera capture. The separate Native Program output
is still video-only. Executed checks, reproduction results and untested behavior are recorded together in
`handoffs/RECORDING_BRANCH_RECONCILIATION_2026-12-09.md`; they are scoped engineering evidence, not a declaration
that every production or hardware configuration has been accepted.

*Written by ChatGPT (OpenAI), December 9, 2026. Integration branch: chatgpt/recording-reconciliation-2026-12-09.*

*Updated by Claude (AI, Anthropic) on December 14, 2026: installed into main-assembly with the renderer and recording line (integration run, row 7). The renderer now starts with PubCast by itself, so the `PUBCAST_ENABLE_RUST_CAMERA_CONTROL` and token lines above are no longer needed (set it to "0" to turn it off).

**What changed for recording Rust cameras (December 14):** every start and resume now begins all of a take's Rust cameras on one shared frame, and every pause and stop ends them on one, so their files have the same number of frames and line up frame for frame, including after pauses. If one camera's encoder opens late (a slow computer), its file begins with black for the frames it missed, so it still lines up; the take's report says how many seconds were missed and calls it missing coverage, not footage. The earlier notes above about files differing "by a few frames" no longer apply. This was the problem that held this work back on December 9 (a camera resuming 0.35 s late came out 12 frames off); that exact case is now a test and passes, on Linux. Not checked: Windows, a real graphics card, long takes, many cameras at once.*

---

## Primp and your PubCast avatars

**How to reach it:** open Primp from the Foresight Counter tray, the Primp card in the Avatar Foundry, the side button on the Foundry, or an "Open in Primp" link on the Import Avatar page (in its library and on its "Saved" report). `/static/primp.html?avatar=<id>` opens one avatar straight away.

**How to use it:**
- **Open a PubCast avatar:** the picker in Primp's header lists every avatar saved in PubCast, with its height. Choose one and it opens in the mirror.
- **Send to PubCast:** paints are exported and saved as a **new** avatar; the original is never replaced or changed. An avatar from PubCast keeps its height and character. One from a file or a prepared base starts with the height it actually stands, which you can change; Primp never resizes it, and PubCast refuses a height that does not match, with its reason.
- A saved `.primp` look remembers which avatar it came from, so sending it later still uses the right height and character.

**If something goes wrong:**
- "Sign in to PubCast to open or send PubCast avatars": you are not signed in. Primp does not jump to the sign-in page, so your unsaved paint stays.
- A refused send shows PubCast's reason (usually the height).

**Checked:** (December 14 and 15, 2026, Linux, Chrome) Primp's 41 node tests and 31 browser tests against a real PubCast host, including opening by link, opening from the picker and sending. **Not checked:** Windows, a phone, a real pen, the world drawing a Primp-sent avatar in a room.

*Submitted by Claude (AI, Anthropic), December 15, 2026. main-assembly, integration run row 10 (branch `claude/primp-to-main-assembly-2026-11-27`, written by Claude on November 27 and 28).*

---

## The Boudoir and Mirror-and-Stage side button

**How to reach it:** the labeled button on the side of the Avatar Foundry ("Boudoir", with your brush picture) and of Primp ("Mirror and Stage", with your dress-form picture).

**How to use it:** press it to go between Primp (makeup) and the Foundry. Leaving the Foundry keeps your unsaved choices in this browser tab and puts them back when you return; it does not save them to PubCast, which Save Avatar still does.

**If something goes wrong:** if the browser cannot keep the choices, the Foundry asks before you leave without them.

**Checked:** the side-button browser tests (December 15, 2026, Linux, Chrome). **Not checked:** Windows, a phone.

*Submitted by Claude (AI, Anthropic), December 15, 2026. main-assembly, integration run row 10.*

---

## The Energy Sphere avatar in the Avatar Foundry

**How to reach it:** Avatar Foundry, the "Energy Sphere" card among the forms. Choosing it opens a live stage above the forms.

**How to use it:**
- **Stage:** drag to turn the head. Mood buttons (calm, happy, laughing, excited, surprised, neutral, sad, angry, mischief) change the face; the mood you pick is saved with your avatar. "Test talking" shows the mouth moving.
- **Hologram mode:** energy (woven light), ghost (fainter and more see-through), or solid. From behind you see the face faintly through the sphere, mirrored; not at all in solid mode.
- **Colours:** the glow colour and the core colour both save.
- **Save Avatar** saves the form, name, energy (0 to 2), hologram mode, visibility, colours and mood. It says "Avatar settings saved." only when PubCast confirms it, and otherwise "Avatar settings could not be saved. Try again." followed by the reason (for example sign in, or a value outside its range).

**If something goes wrong:** a blank stage usually means the browser has WebGL turned off; the rest of the Foundry still works.

**Checked:** the Energy Sphere browser tests (4) and the Foundry save test with a refused save (December 15, 2026, Linux, Chrome with software WebGL); the profile API tests (14). **Not checked:** Windows, a phone, a real graphics card. Still to build, from your words on November 28: accessories (lashes, beards, beauty marks, hair, hats and the rest) and hands.

*Submitted by Claude (AI, Anthropic), December 15, 2026. main-assembly, integration run row 10. The Foundry page combines this branch's live stage with main-assembly's later Character Art card, 3D avatar library and save checks.*

---

## Alpha: forging a real 3D energy-sphere avatar (Avatar Foundry)

**How to reach it:** Avatar Foundry, the "Avatar Foundry · Alpha" section below the forms.

**How to use it:**
- **Look:** name, energy colour, rear ring colour (or "Auto complementary ring color"), energy pattern, eyes, mouth, accessory, expression, energy intensity, float speed, travel speed, diameter (12 to 36 inches) and hover height (20 to 60 inches). Each change makes a new preview of the actual model, shortly after you stop changing things. "Regenerate preview" makes one at once.
- **Preview:** the "Turn" slider shows every side. "Movement preview", "Play expression" and "Gesture" (wave, point, clap) play the model's own animation clips.
- **Forge & save avatar** builds the real GLB, saves it to your avatar library and says "Saved to your avatar library: <name> · <size> KB". Then "Download real GLB" downloads the file, and "Wear in Bella Faux Pas Studio" opens Pub World with this avatar on the character you walk as.
- Changing any setting after saving hides those two links and says "Settings changed. Forge to save this new look."

**If something goes wrong:** "Forge failed: <reason>" means nothing was saved. "Model saved; preview could not load" means the avatar is in your library, but this browser could not show it. Without WebGL the model is still made and saved, with no preview.

**Checked:** December 15, 2026, Linux, Chrome with software WebGL. Forging in the real page, then wearing it in Pub World (tests/primp_chromium/test_alpha_avatar_pages.py). The Alpha model and route tests (45) and the GLB motion test. **Not checked:** Windows, a phone, a real GPU.

**Note for the owner:** this is a second build of the same gold-sphere design as the Energy Sphere card above it. The Energy Sphere is a live picture in the browser. Alpha is a real 3D file that the Studio and Pub World can wear, with gestures, mouth movement, speech and the rear ring. Both are on the page, unchanged. Combining them into one is waiting on your decision.

*Submitted by Claude (AI, Anthropic), December 15, 2026. main-assembly, integration run row 11 (from gpt/fix-avatar-foundry-alpha-glb, tip 57c12a46).*

*Updated by Claude (AI, Anthropic), December 15, 2026, at the owner's direction ("No pupil, brighter, more electric and neon. Keep the black background." "filled in dots, well, ovals." "The surface of them has to flow and move." "The halo needs to be a little more glowy, and it has to rotate around them ... clockwise from us"):
- The eyes are solid neon ovals with no pupil, and thin energy filaments stream across them all the time. They squint, widen and droop with each expression.
- The sphere's energy, flowing strands, mouth and halo are brighter, and the densest energy burns toward white.
- The halo has a soft glow under its strokes and turns clockwise as you face Alpha, about 37 degrees a second when calm.
- These apply to every newly forged Alpha. An Alpha forged before this keeps its old file until it is forged again.

Checked on Linux with Chrome and software graphics: the Alpha tests (26), the Alpha browser test, the Pub World 3D tests (9), and a clip recorded on the page's own clock. The halo's direction was measured from that clip. Not checked: a real graphics card, a phone.*

*Updated by Claude (AI, Anthropic), December 15, 2026, at the owner's direction (the rear ring "should be fainter ... I think of it as an aura"): the halo is now a faint, soft aura. One smooth glow starts at the sphere's edge, is strongest a little way out and fades to nothing at the outer edge. The halo's strokes are faint wisps inside it. It still turns clockwise as you face Alpha; the turning code is unchanged. Checked on Linux with Chrome and software graphics: the Alpha and Pub World 3D tests (35). Not checked: a real graphics card, a phone.*

---

## Alpha in Pub World: direction, speech and gestures

**How to reach it:** Pub World (/walk) while the character you walk as wears an Alpha. The "EVO actor direction" panel appears only then.

**How to use it:**
- Pick an emotion and intensity, a vocal intent (silent, speak, whisper, shout, scream, cry, laugh, gasp), a gesture (none, wave, point, clap, handshake offer) and type a line. Then press "Apply EVO / speak line". The sphere's face, glow and ring follow the direction. The line is spoken through the program audio with the mouth moving to the actual sound.
- "Stop speech" stops the line. Speech also stops when you change rooms, switch characters, load another avatar or leave the page.
- An Alpha floats at its hover height and is sized by its diameter. Its gestures play over walking, so it can wave while it moves.
- Main-assembly's webcam live pose stays available on other avatars. On an Alpha, the live pose applies only if the model has a body rig for it.

**If something goes wrong:** "EVO HTTP 403" means your account doesn't have the role this needs (moderator or above). "Avatar rejected the performance packet" means the direction came back in a form the avatar refuses (for example, emotion weights adding up to more than one), so nothing changed. If no sound plays, the browser has not allowed audio yet; press the button again after tapping the page.

**Checked:** December 15, 2026, Linux, Chrome with software WebGL, in the real page. The Alpha is worn, a valid direction is accepted, an invalid one is refused, clearing works and the live-pose controls are still there (test_alpha_avatar_pages.py). The Pub World and renderer browser tests still pass. **Not checked:** the spoken line with real speakers, a phone, Windows, a real GPU.

*Submitted by Claude (AI, Anthropic), December 15, 2026. main-assembly, integration run row 11 (from gpt/fix-avatar-foundry-alpha-glb, tip 57c12a46).*

---


## Learning the person as they change — shared EQ foundation

On branches containing this update, ordinary PubPartner conversations and the studio's generated character replies receive the same foundation for understanding people. It applies to all roles, with particular attention from Alex. Each character keeps its own voice and responsibilities.

The foundation asks the system to learn through the person's permitted interactions and to keep that understanding open to revision. A long-standing preference does not settle what someone wants today. New circumstances, corrections, mixed feelings, and changes in taste matter. Humor can help understand an interaction without making laughter a fixed emotional label or an obligation to joke.

Continue using normal chat; there is no new mode to enable. **What We've Learned** shows the existing relationship lessons. State what you want in the current interaction, and use the existing review mechanisms for lasting lesson changes. This update does not assume that a single reaction permanently changes a preference.

Stored lessons now reach the small starter model alongside manual guidance. A lesson's exceptions, revision information, and full text within its existing storage limit travel together, so a qualification is not silently dropped. Private lessons stay within their existing person, friend, and room boundaries.

If an old preference no longer fits, correct it explicitly. If a provider reports insufficient context, shorten the supplied material or use a model with enough context; keeping a preference while discarding its qualifications is not the intended fallback. Fixed authored offline replies remain limited scripted dialogue.

Validation covers prompt delivery, stored lessons, scoped retrieval, corrections, reconstruction from saved data, and host startup. Actual model responses still need the written behavioral evaluation; prompt delivery alone does not establish emotional understanding. See the [integration handoff](handoffs/SHARED_EQ_HUMAN_CONTEXT_2026-12-09.md) and [foundation and scenarios](docs/eq/HUMAN_CONTEXT_FOUNDATION.md).

*Submitted by ChatGPT (OpenAI), December 9, 2026, branch `chatgpt/shared-eq-human-context-2026-12-09`. This entry describes that feature branch; it is not a claim of deployment or integration into main-assembly.*

*Added to main-assembly by Claude (AI, Anthropic), December 15, 2026, integration run row 3 (commit e9f56692). Now in main-assembly. The branch's edits to the old wired stack (modules/wired/gpt_adapter.py, wired_orchestrator.py, companion_runner.py, response_composer.py) did not come in, because that stack was archived from main-assembly in piece 5; nothing in the build uses it. The integration handoff named above is on the archive branch at branches/chatgpt-shared-eq-human-context-2026-12-09/; the foundation document is in main-assembly at docs/eq/HUMAN_CONTEXT_FOUNDATION.md. Checked December 15, 2026, Linux: the branch's prompt-delivery tests (85) and 1,129 regression tests of the modules it touches. Not checked: an actual model's replies, which the entry above also says.*

---

## Opening documents in the Counter (the converter)

**How to reach it**

In the Foresight Counter, open a Word (.docx), OpenDocument (.odt, .ods, .odp), PowerPoint (.pptx), Excel (.xlsx), PDF, RTF or EPUB file. PubCast makes an editable text copy and leaves your original alone. Anyone signed in can do this.

**How to use it**

- The file can be up to twenty-four megabytes. A spreadsheet can have up to two hundred thousand cells, a PDF up to five hundred pages, and the text copy up to five megabytes.
- Locked (encrypted) files must be unlocked first.
- A hand-made file that claims impossible repeats (a row repeated a billion times, or a repeat of zero or less) is refused. Repeat counts below one are treated as one.

**If something goes wrong**

- **“Extracted text exceeds 5 MB editor limit”:** the file would make a text copy bigger than the editor accepts. Split it.
- **“Spreadsheet exceeds 200,000-cell conversion limit”:** save a smaller range or sheet.
- **“This document could not be converted…”:** the file is damaged, locked or not what its name says. The original is untouched.

**Checked:** On a real running PubCast with sign-in required: a spreadsheet of a few hundred bytes with a row repeated a billion times used to make the host run out of memory and be shut down by the operating system; it is now refused at once with the message above and the host keeps running. The tests that build such files run the converter with a memory ceiling. Ordinary files passed the existing format tests: every one in Google Chrome, and in the plain test browser every one except three audio and video playback tests, which that browser cannot decode (they pass in Chrome). Not tried with files saved by a real Word or LibreOffice on this change, not on Windows or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read; details in handoffs/DEBUG_ALL_SYSTEMS_2026-12-06.md). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

---

## Saving files in your workspace

**How to reach it**

In the Foresight Counter, **Save** a file to your workspace (a private folder on the PubCast computer; every signed-in person has their own).

**How to use it**

- Use a relative name such as **Scripts/example.py**. Folders are made for you. A file can be up to thirty-two megabytes.
- Saving over a file that exists needs the revision you opened, so a change made elsewhere is never replaced without your knowing.

**If something goes wrong**

- **“'Notes' is a file, so nothing can be saved inside it.”:** you tried to save **Notes/draft.txt** while a file named **Notes** exists. Choose another name or another folder. (This used to be a server error.)
- **“File changed or already exists…”:** open the file again, or choose another name.
- **“Workspace path or file name is too long”:** a name part over two hundred bytes, or a whole path over 1,024 characters.

**Checked:** On a real running PubCast with sign-in required: saving **Notes** and then **Notes/draft.txt** and **Notes/deeper/draft.txt** each answer with the message above, the original file is untouched, and an ordinary nested save (**Scripts/a/b.py**) still works. A twenty-megabyte save worked; thirty-three was refused. Not tried on Windows (where some names are also refused for portability) or a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Added to main-assembly by Claude (AI, Anthropic), December 15, 2026, integration run row 13 (commit 4d0c5969). Now in main-assembly. Checked December 15, 2026, Linux: this branch's tests (157) on the combined build.*

---

## Choosing a model server for PubPartner

**How to reach it**

In PubPartner's provider settings (and the **test** button next to them), a provider can name a server address (**host** or **base_url**).

**How to use it**

- The owner may point at any address, including this computer and other machines on the local network.
- Everyone else may use the model this PubCast computer is already set up with, or a public internet address (http or https, no user name or password in it).
- Addresses of this computer, of the local network, or of a name that points there are refused for everyone but the owner. This stops a signed-in guest from using the PubCast computer to knock on other machines.

**If something goes wrong**

- **“Only the host owner may point a provider at host '…'.”:** you are not the owner and the address is private. Use the model the computer is set up with (leave the address empty) or a public address.
- **A public address is refused:** a name that has no dot (such as **intranet-box**), or one that ends in **.local**, **.internal**, **.lan** or **.home**, counts as private.
- **Known limit:** a public-looking name that is changed to point at a private address *after* it is checked is not caught. If that worries you, the owner can keep custom addresses to themselves.

**Checked:** On a real running PubCast with sign-in required, with a listener on this computer's loopback: a guest's provider test, turn, status and living-state requests naming that listener, 10.0.0.5, 169.254.169.254, [::1], a name with a password, a file address and a one-word name were all refused and the listener received nothing. The owner's request reached the listener. The configured model and the default Ollama address still worked for a guest. Not tried against a real Ollama or OpenAI-compatible server.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Added to main-assembly by Claude (AI, Anthropic), December 15, 2026, integration run row 13 (commit 4d0c5969). Now in main-assembly. Also checked now: saving an AI choice (POST /api/pubpartner/ai-choice, newer than this entry) gets the same address check, because a saved choice is used for later turns. Checked December 15, 2026, Linux: this branch's tests (157) on the combined build.*

---

## Staff-only uploads, recording exports and microphone controls

**How to reach it**

- **Uploading a media file** to the host (the media intake).
- **Recording exports:** the edit list (EDL), the Final Cut file (FCPXML), the session summary and the session events.
- **Microphone desk:** the cough switch and the microphone profiles.

**How to use it**

You need to be a moderator or above for each of these. They used to be open to any signed-in guest. Uploaded media files are kept in the PubCast data folder you configured (PUBCAST_DATA_DIR), under **media_intake**; before this they were saved in a **data** folder next to the program even when you had set another.

**If something goes wrong**

- **“mod role required” (403):** you are not a moderator. Ask the owner.
- **A profile name is refused (400):** a microphone profile name is letters, digits, underscore and hyphen, up to sixty-four.
- **A banned person's microphone is not heard:** that is expected. Their microphone connection is refused.

**Checked:** On a real running PubCast with sign-in required: a guest was refused (403) on each route and a moderator was let through; a profile name made to escape its folder was refused; a banned person's microphone connection was refused. Not tried with a real microphone or on a real phone.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Added to main-assembly by Claude (AI, Anthropic), December 15, 2026, integration run row 13 (commit 4d0c5969). Now in main-assembly. Correction: in main-assembly, uploading a media file needs the crew role or above (not moderator); that was main-assembly's later choice and it stays. Uploads are kept under media_intake in the host's own data folder (the --data-dir the host was started with). The recording exports and microphone desk need moderator or above, as written. Checked December 15, 2026, Linux: this branch's tests (157) on the combined build.*

---

## Autosaved project copies, and what Alex remembers

**How to reach it**

- **Autosaves:** a project's list of autosaved copies (**/api/projects/{name}/autosaves**).
- **Character memory:** reading, searching and storing a character's memories (**/api/memory/…**).

**How to use it**

- The autosave list needs a sign-in. It shows each copy's place **inside the data folder**, not the full path on the PubCast computer.
- A project name is letters, digits, dots, dashes and underscores, up to eighty characters, and starts with a letter or digit.
- Character memory is for administrators and the owner only. Nothing on the pages uses it directly. What Alex remembers about a person is not shown to the public or to guests.

**If something goes wrong**

- **“A project name is letters, digits, dots, dashes and underscores…” (400):** rename the project.
- **“admin role required” (403) on character memory:** expected unless you are an administrator or the owner.

**Checked:** On a real running PubCast with sign-in required: the list refused an anonymous caller, showed relative paths to a signed-in one, and refused names such as **..** or three thousand characters. Character memory refused anonymous and guest callers on read, search and store. Not tried on Windows.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Added to main-assembly by Claude (AI, Anthropic), December 15, 2026, integration run row 13 (commit 4d0c5969). Now in main-assembly. Correction: in main-assembly, character memory is for the owner and staff (moderator and up), and a signed-in person may read the bank under their own id. That is main-assembly's rule of December 12, 2026 (see the entry "Character memory"), and it stays. A guest is refused (403), and so is anyone not signed in (401). Checked December 15, 2026, Linux: this branch's tests (157) on the combined build.*

---

## Voxel preview and recognizing a prop

**How to reach it**

- **Voxel preview:** the block-kit preview (a read-only picture of what a stage floor, wall, backdrop, grid, doorway or box would be made of). It needs no sign-in and saves nothing.
- **Recognize a prop:** Pub World's matching of placed blocks against saved prototypes. It needs a sign-in.

**How to use it**

- A preview may be up to twenty thousand blocks. A request that would be far larger is refused before anything is built.
- A hollow box may be up to about two hundred thousand steps through its volume (a fifty-seven-block cube is fine).

**If something goes wrong**

- **“preview exceeds 20000 blocks” (400):** make the object smaller or use a coarser subdivision.
- **Recognize answers 401:** sign in.

**Checked:** On a real running PubCast: a floor five thousand blocks on a side, a box of a hundred thousand per side and a wall of a hundred million were each refused in under a second with no memory growth; ordinary previews still built (one hundred by one hundred floor, forty-block hollow cube). The size tests run in a child process with a memory ceiling. Not tried on real graphics hardware.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Added to main-assembly by Claude (AI, Anthropic), December 15, 2026, integration run row 13 (commit 4d0c5969). Now in main-assembly. Checked December 15, 2026, Linux: this branch's tests (157) on the combined build.*

---

## “Malformed JSON body”: what PubCast refuses at the door

**How to reach it**

Every request that sends JSON (pages, scripts and tools that talk to PubCast) goes through one check before any route sees it.

**How to use it**

PubCast refuses with a plain 400 **“Malformed JSON body”** when the body:

- is not valid JSON;
- contains **NaN**, **Infinity** or **-Infinity** (not real JSON; browsers never send them);
- contains a number so large it reads as infinity (for example **1e999**);
- is nested more than one hundred levels deep.

Pages built for PubCast never do these, so you will only meet it from your own scripts.

**If something goes wrong**

- **A script of yours gets 400:** send **null** instead of NaN, and keep numbers finite and nesting shallow.
- **Why:** a document saved with NaN could never be read back (the host cannot write NaN out as JSON), and very deep or infinite bodies used to crash routes with a server error.

**Checked:** On a real running PubCast with sign-in required: all 1,368 requests of deeply nested, NaN, Infinity and 1e999 bodies, sent to every write route, answered without a server error (44 routes did before). A document with NaN is refused on save, and an ordinary document with fifty levels of nesting still saves and reads back. Not tried with real third-party tools.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 6, 2026. Code: branch claude/debug-all-systems-2026-12-06 (its latest commit when this entry is read). Not yet in main-assembly. Session: https://claude.ai/code/session_013UWB21Jc9fSnmLTaLUWNDY*

*Added to main-assembly by Claude (AI, Anthropic), December 15, 2026, integration run row 13 (commit 4d0c5969). Now in main-assembly. Checked December 15, 2026, Linux: this branch's tests (157) on the combined build.*

---

## Studio webcam: dim rooms, faces and the optional face model

**How to reach it:** the Studio's webcam performer (the same "webcam" control as before). Nothing new to switch on for the first three points below.

**What changed:**
- **Dim rooms:** the tracker brightens and evens out a dark picture before it reads your body and face. Only the tracker's copy is brightened; anything recorded is your real picture.
- **Face and body are separate:** if the camera sees your face but not your body (or the other way round), the part it sees still moves the avatar. One-sided expressions, such as a one-sided smile, stay one-sided instead of being evened out. If the face is lost for a moment, it holds very briefly, then eases back to neutral. It never pretends it saw something.
- **Face and hand data reach the avatar whole:** face shapes and hand data now pass from the tracker to the avatar without being dropped.
- **Optional learned face model:** set `PUBCAST_FACE_MODEL` to the path of a MediaPipe Face Landmarker file (`face_landmarker.task`) on this computer, then start PubCast. The webcam then reads your face shapes (smile, brows, jaw, eyes) with that model. Without it, the face is read from landmark geometry, as before. Nothing is downloaded for you. In PowerShell 5: `$env:PUBCAST_FACE_MODEL = "C:\models\face_landmarker.task"` and then start PubCast from that same window.

**If something goes wrong:**
- If the setting names a file that isn't there, PubCast notes it in its log and uses the geometric reading.
- If the model file won't load, the log says "Detailed face model unavailable; using geometric tracker", and the geometric reading carries on.
- On a close-up portrait (head and shoulders), the geometric reading may find no face shapes at all. The learned model did, in the check below.

**Checked:** December 15, 2026, Linux:
- The branch's capture tests (9) and the mocap, webcam and performance regression tests (127).
- The setting test (3).
- By hand, with the real Face Landmarker file and a real portrait through the real capture code. With the setting, it reported the "landmarker" face reader and 51 face shapes (a smile at 0.95 on a smiling picture). Without it, the "geometric" reader and no face shapes, the same as before this change.

**Not checked:** a physical webcam, a dim real room, Windows.

**Not reachable yet:** the branch also adds Alex's advisory review of a performance, beat by beat (modules/performance/alex_review.py: intent, capture, retarget, delivery, review). It is in the build and tested, but no page or route calls it yet, so you can't use it from PubCast. Hooking it up to the Studio is waiting on the owner's decision.

*Submitted by Claude (AI, Anthropic), December 15, 2026. main-assembly, integration run row 4 (from capture/performance-fidelity-2026-12-06, commits 8172f3c4 to 4b3df0a9). The PUBCAST_FACE_MODEL setting is Claude's wiring, added so the branch's face model can actually be used.*

---

## Backing up and restoring PubCast's data (checkpoint)

**How to reach it**

From the PubCast folder, in PowerShell or a terminal: `python tools/pubcast_checkpoint.py`. It has three commands: **create**, **verify** and **restore**. If you start PubCast with `run_reach.py` and no `--data-dir`, your data is in the folder `reach_userdata` inside the PubCast folder.

**How to use it**

1. Close PubCast first. A checkpoint is taken only of stopped data.
2. Make the backup: `python tools/pubcast_checkpoint.py create --data-dir reach_userdata --output D:\Backups\pubcast-checkpoint.zip --offline`. Use a new file name outside the data folder. It prints a receipt with the file's SHA-256; keep that receipt.
3. Check a backup: `python tools/pubcast_checkpoint.py verify --archive D:\Backups\pubcast-checkpoint.zip --expected-sha256 <the SHA-256 from the receipt>`.
4. Restore: `python tools/pubcast_checkpoint.py restore --archive D:\Backups\pubcast-checkpoint.zip --destination D:\PubCastRestored --expected-sha256 <the SHA-256>`. The destination must be a new folder; your data goes in its `data` folder. Start PubCast on it with `python run_reach.py --data-dir D:\PubCastRestored\data`.
5. Sign in with your usual name and password. Your 2i manuscripts, conversations, Foresight files, PubPartner sessions, Counter layout, studio progress, saved keys and recordings come back as they were.

**If something goes wrong**

- **It refuses to create:** the output file already exists, or is inside the data folder. Pick a new name somewhere else.
- **“Stop every PubCast writer, then explicitly pass --offline”:** close PubCast, then run create again with `--offline`.
- **Verify or restore says the SHA-256 doesn't match:** the backup file was changed or damaged. Use another copy.
- **Restore refuses the destination:** it must be a folder that doesn't exist yet.
- **Wrong password after restoring:** the restored copy keeps the password you had when the backup was made.

**Checked:** December 15, 2026, Linux, on the real launcher (`run_reach.py`), with no browser. The original data folder was moved away before restoring. After restoring, the restored PubCast signed in with the real password, an old sign-in still worked, a wrong password was refused, and every saved item and the recording's exact bytes came back, listed in the Gallery's own list (tests/test_data_checkpoint_host_recovery.py up to its browser step, plus the same sign-in and Gallery calls the pages make). Not tried here: signing in and playing the recording in a real browser, Windows (both are on TESTS_A_PERSON_RUNS.md).

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 15, 2026. main-assembly. Handoff: handoffs/BACKUP_PUBWORLD_PUBPARTNER_CHECKS_2026-12-15.md.*

---

## The 2i Windows app: inside PubCast, on its own, or offline

**How to reach it**

Install it from `2i-Setup-<version>.exe` (built with `npm install`, then `npm run dist`, in `tools\desktop-2i`), then open **2i** from the Start menu or the Desktop. Without installing: `npm start` in `tools\desktop-2i`.

**What it does when it opens**

It makes the same choice as `2i\Open 2i.cmd`, every time:

1. **PubCast is running:** 2i opens inside PubCast. Sign in on PubCast's own sign-in page; 2i comes back with your manuscript. The window says "2i (inside PubCast)".
2. **PubCast is not running:** the app starts 2i on its own from your PubCast folder, with PubCast's sign-in and data folder, and opens it. Sign in in 2i's account box with the same name and password as PubCast. Your manuscripts are the same ones either way. The window says "2i". Closing the window closes 2i, and PubCast can then open on the same folder.
3. **Neither can run:** the app opens its own offline copy, with no sign-in, and says why. The window says "2i (offline, no sign-in)".

The window only reaches 2i itself. It refuses the internet and every other program on this computer.

**If something goes wrong**

- **It opens offline, saying it can't find the PubCast folder** (for example after you moved it): tell it where the folder is. In PowerShell: `Set-Content -Path "$env:APPDATA\2i\pubcast-folder.txt" -Value "C:\path\to\December"`, then open 2i again. Or set `PUBCAST_HOME` to the folder.
- **It opens offline, saying Python or 2i's packages are missing:** in PowerShell, in the PubCast folder: `py -3 -m pip install -r 2i\requirements-2i.txt`, then open 2i again.
- **PubCast won't start, saying the data folder is in use by 2i on its own:** close the 2i window first, then start PubCast.

**Checked:** December 16, 2026, Linux, in the app's own window: on its own (new account, typing, saving, 2i Chat, the Chat Archive, closing and reopening), inside PubCast on the same data folder (PubCast's sign-in returns to 2i, the same account and manuscript, an edit kept), on its own again (the edit is there), and offline (refuses the network, says why). 30 of 30 steps in `tools\twoi_checks\desktop_app_probe.py`. Two fixes in 2i came out of it: after PubCast's sign-in, 2i no longer opens an empty manuscript, and the first time a browser opens 2i for an account, it shows the account's latest saved manuscript instead of a blank page. **Not checked:** Windows, the installer, PowerShell 5 (on TESTS_A_PERSON_RUNS.md).

*Submitted by Claude Opus 5.5 (AI, Anthropic) on December 16, 2026, for Josie's request that day: "I want you to complete the 2i standalone right now", and her design of December 10: "Right, and of course the sign-in have to match." main-assembly and the 2i branch. Handoff: handoffs/2I_DESKTOP_APP_SHARED_SIGN_IN_2026-12-16.md.*

### Ask Jeremy and Alex for dialogue (2026-12-18, ChatGPT/OpenAI)

As the owner, open Cricket, choose **Ask for Jeremy**, and start the request with
`Dialogue consult:` followed by your fictional scene question. The prefix opts
in to a private, local-model consult; ordinary Jeremy requests do not take this
route. Jeremy and Alex use separate response cards and draft independently.
Jeremy returns the selected line and its reason in the private request. The scene
is assessed separately from the writer. If the local model cannot answer, both roles can use authored dialogue cards.
Use `Dialogue cards:` instead to request cue cards without a model draft. The
request labels this as a cue-card response, not a model reply. The dialogue
consult stays between the owner and the internal assistants; a fictional door or
threat does not turn it into an operational report. Model weights install
separately using the existing local launcher.

### Jeremy: pending outcomes (2026-12-19 — ChatGPT, OpenAI)
In For Jeremy, **Not sure yet** records the attempt and leaves the item open.
When its outcome becomes known, use Worked, Didn’t work or Partly worked beside
that attempt. This updates the existing attempt rather than recording a second
execution. A failed attempt requiring undo must still be undone before the next
attempt. Worked closes the item. Explicit owner closure remains separate.

### December 19, 2026 — recovering interrupted Jeremy intake completion
If a successful result was saved but intake completion was interrupted, refreshing Jeremy's intake or repeating the matching successful report recovers the closure from the original case. A different attempt against a closed case is refused. This does not repeat the physical repair. — ChatGPT (OpenAI), December 19, 2026.

## Jeremy’s Cases desk and repair reversals

December 19, 2026 · ChatGPT (OpenAI)

The owner can record what was tried, or settle an attempt whose outcome was previously unknown. A result only closes the incident revision it addressed. If the observation changes while you work, refresh the Cases desk before recording another attempt. Earlier results stay in the case history. Use **Record reversal** after a repair that had closed the item is actually reversed. The action records what happened and restores the applicable case to the queue. A later open occurrence stays in charge of the active work. The host retries interrupted case notes on startup and during normal operation without requiring the desk to be open.

## Current evidence in Jeremy’s repair options

December 19, 2026 · ChatGPT (OpenAI)

Jeremy preserves older trials in the case log. Before recommending that you lean on a result, he checks for recent observations from the running build. Repeated tries contribute the latest known result from each case. An outcome that has been reversed stays in the history and no longer qualifies as current support. Use **check first** when the running build or applicable outcome is unknown. PubPartner also preserves each saved lesson exception in full within its existing length and count limits. Use the lesson’s edit control to change exceptions. A conflicting or oversized save leaves the existing lesson as it was.

## Jeremy’s Curiosity archives

As owner, open **Jeremy → Curiosity** on the host line. Select **Refresh** to see the latest review and due time. Each case links to one schedule. Moving it changes when Jeremy looks again and leaves the case history intact.

- **Active** schedules the next review in five minutes. New cases start here. Open cases stay active until moved or closed. Closing a case schedules one more active check. Reopening a case or reversing an attempt makes it due immediately.
- **Passive** schedules the next review in three days. Reviewed closed cases go here. Type a project name and select **Add to passive** to remember shelved work. Repeating a title preserves its existing schedule. Move it to active for one earlier check.

Every 30 seconds while the host is running, Jeremy can review one due entry. Reviews wait during active recording or countdown, when the recording state is unavailable, or when CPU use reaches 65% or memory use reaches 80%. Every tenth review gives overdue passive work first priority. Heavy use and backlogs can delay a reminder. Due times survive a restart.

### Private findings on the Host Line

Sign in as owner and open **Host Line**. Leave the Jeremy panel closed if you like. Jeremy’s newest 20 findings appear in the conversation with the time and an **Owner only** label. Moderators can read ordinary host messages. Private findings stay out of the shared log, its download and the room broadcast. Your own replies in the Host Line composer still go to the other hosts. Use **Cricket → Ask for Jeremy** for a private request.

When a subject points to a supported check, Jeremy reads the program master volume, the dialogue or music bus, the recording drive’s free space or E-Pete’s twin engine status. He reports relevant warnings and changes back to normal. A muted bus might be intentional. A changed control cannot prove anyone actually hears the audio. A failed reading never counts as recovery.

He also looks for reversed successes, later open cases with the same description and possible leads for open cases or shelved projects. He compares up to 64 recent intake closures for at least two shared keywords covering half the topic. A lead requires a newer, unreversed success with a recorded incident revision, completed synchronization and a matching known build within 180 days. This ZIP includes PUBCAST_SOURCE.json. At startup Jeremy checks the listed source files before matching results to this build. If the inventory is missing or changed files do not match it, he skips those suggestions. Other checks still work. An explicit PUBCAST_BUILD or Git checkout continues to use its existing build identity. A lead is a reason to compare cases. Jeremy does not apply fixes, read arbitrary project files or send details to an external model.

*Codex, December 19, 2026.*

### When a case result loses its reply

If the owner panel says **Delivery unconfirmed**, check the case before starting another attempt. In the same signed-in tab you can retry the unchanged entry with the same result. The host returns its existing receipt if the first submission arrived, even after an automatic panel refresh. Changing the entry, changing the result, or reloading the whole page can start a new request. Review the recorded attempts first.

*Codex, December 19, 2026.*

### When Jeremy defers a review or withdraws a lead

Jeremy postpones a review if recording is requested, counting down, active, paused or in an unknown state. If he detects a new recording or shutdown during a check, the entry stays due. A help topic by itself cannot trigger a mixer warning.

A lead in the owner feed is tied to the exact successful attempt. On refresh, Jeremy withdraws the suggestion if that evidence no longer qualifies, including after a reversal or a build change. Older suggestions without that link are unverified. Separate warnings in a newly recorded finding can remain visible after withdrawal.

If **Private findings unavailable** appears, the shared room can still refresh. Jeremy’s saved messages can return on the next successful refresh. Signing out clears the displayed findings. **Send to hosts** shares your message with the room.

*Codex, December 20, 2026.*

### How Jeremy chooses a comparison and when he waits

A pending request in Jeremy’s inbox or an active Cricket Cadet order postpones optional reviews. This includes small requests. E-Pete’s standing twin engine diagnostic alone can stay open without stopping reviews. An emergency escalation or linked assignment blocks them. When work clears, the same due item can be reviewed on a later idle tick.

The previous two-keyword rule now has a second route. Jeremy can also connect equivalent descriptions of a component and symptom, such as speech cutting out and intermittent silence in dialogue. He excludes common filler, pronouns and names from the local owner account and display profile when comparing topics. The original title stays in the owner’s records. A phrase such as “not muted” can rule out a comparison.

Jeremy screens up to 64 recent intake closures and examines five distinct candidates first. If fewer than five qualify, he widens the comparison in groups of five through a maximum of 20 candidates. He keeps up to five options for that review. Curiosity shows how many qualified then. Only the strongest new lead goes to the private Host Line. Treat the suggestion as a hypothesis. Nothing is built, installed or repaired by this check.

*Codex, December 20, 2026.*

### Private blueprints from Jeremy

Sign in with the local owner account. In **Host Line → Jeremy → Curiosity**, add a shelved project and choose **Request blueprint** on its card. Close the Jeremy panel to read the pitch in Host Line. It waits for a free review slot, normally checked every 30 seconds. Pending work or recording can postpone it. New relevant case leads and changes to warning conditions can also produce pitches automatically.

Select **Blueprint** under the owner-only message. Review the evidence, open questions, workflow, alternative, risks, test conditions and rollback. Plans cover recording space, signal checks and picture comparisons. Other topics get a project review plan. The checks in a plan are proposed tests, not results from building the idea. **Private blueprint history** lets you revisit older pitches. **Send to hosts** remains shared. Typing approval in that box grants no permission.

**Approve prototype** requires confirmation. It records permission for one isolated prototype of that revision only. It starts no work and grants no deployment permission. A specialist would still need a separate assignment. Use **Decline** to reject a pending proposal or **Revoke permission** to withdraw an approval. A replacement revision needs its own decision. An unrecognized build cannot receive approval. A withdrawn plan has no current permission.

*Codex, December 20, 2026.*

## Private conversation and memory • December 20, 2026 • Codex

In a private PubPartner conversation, a character can use a related memory to decide what might help. For example, someone mentioned in a travel plan might have shared a seating preference earlier. Check who the preference belongs to. The model can make mistakes.

When two saved preferences differ, say what applies today. A temporary choice leaves the saved history intact. Alex can recommend leaving optional questions for later when someone needs space. None of this authorizes an order, build, message or other external action.

On the scoped host, private diary recall follows the account, character, project, room and audience. Older diary notes missing that information stay out of automatic private recall. Account-wide instructions still have their own scope. If an old access request referred to several identical memories, ask for the specific occurrence again.

## Jeremy’s thought experiments • December 20, 2026 • Codex

In Curiosity, use Request blueprint on a saved project and open the private Host Line pitch after an idle review. The thought experiment is a hypothetical comparison. The evidence section records what Jeremy actually observed. For a dialogue or music project with complete readings, Jeremy can compare master and bus settings on a neutral simulated channel. A possible signal path does not prove anyone heard audio. The live mix stays untouched. No blueprint executes work.

## Mixed audio reviews • Codex • December 20, 2026

When a project mentions dialogue and music together, Jeremy compares both paths separately in one audio proposal. The title alone cannot tell him which one failed. A later conflicting reading during review withdraws the affected new proposal, even after approval. Check the date of the readings. There is no continuous monitoring or automatic repair. Ask for a fresh plan if the settings change.

## Comparing handoffs in Curiosity • Codex • December 20, 2026

A private project name can describe a handoff. For example, save “Kiln feeds Glaze” and “Glaze hands off to Exhibit”. Then save “Kiln feeds Exhibit” and request that last project's blueprint. During idle review Jeremy can suggest Kiln → Glaze → Exhibit and ask what would show that Exhibit could actually use Glaze’s output. No work starts.

Use one direction per project, written with feeds, sends to, hands off to, -> or →. Keep each label short and unambiguous. Labels must match apart from case and spaces. Jeremy compares up to 64 recent other owner project entries across the two archives. Only use these labels for relationships you want compared within that owner archive. He shows up to five paths of two or three handoffs, shorter first. He may miss paraphrases and mistakes in direction. Confirm identity, compatibility and authority separately. An absent path says nothing about feasibility. A fresh review uses the current bookmarks.

## Examples and intended outcomes • December 20, 2026 • Codex

Private Curiosity sends marked illustrations to Pub Manager for a policy decision. An example alone stays on hold. A separate explicit goal can be reviewed. A proposed connection based on synonyms remains a comparison. None of these decisions authorizes construction.

## Checking a meaning • December 20, 2026 • Codex

In PubPartner, sign in and paste one entry per line in Guidance. Choose **Save private meanings**. Try “blue bell can mean my bicycle” or “ding is an example of a sound effect”. The longer phrase wins where two entries overlap. Separate occurrences can have separate readings. The match is a possibility. Your words stay intact.

The button applies across friends and projects on this account in private PubPartner messages. A new entry for the same phrase replaces its active hint. “forget blue bell” withdraws the hint for future turns. The saved history and past conversations remain. Up to 12 lines and 1,000 characters per save, with up to three different matching notes per message.

Ask “What does sofa mean?” or “Synonyms for sofa”. Ordinary speaking turns can also request a lookup. The English dictionary and thesaurus use local 2i data. A lookup requested by the model can add one generation per attempt. The selected model may be remote and can receive matched notes and definitions. Choose a local provider if these must stay on your device. Missing definitions leave the question open. Current context still matters.

## Revising a personal meaning • December 21, 2026 • Codex

In PubPartner, open Settings and choose Friend and provider setup. Enter your note in Guidance and choose Save private meanings. To correct it, save a new entry beginning with the same phrase. To withdraw it, save “forget” followed by the phrase. A correction in ordinary conversation can guide the current reply. Changing the stored entry requires the save button.

A matching personal note gives the speaker a possibility to consider. The separate meaning review records a reference to the entry and leaves the interpretation open. It cannot approve work or change your transcript. Older replies and records remain as they were.

## Owner changes • December 21, 2026 • Codex

After a role change, sign in again. The assembled host checks owner status against its account database on requests using the shared identity dependency and on new chat and shared-authorizer socket connections. An old owner session can be refused even before its token expires. A busy or unavailable account database can also cause refusal. Close existing connections when changing access. Known accounts must have the owner role. For an unregistered identity, the existing signed owner path is available only while no local owner is configured.

## Jeremy on a fresh profile • December 21, 2026 • Codex

On first start in a new data folder, PubCast uses the packaged Jeremy wardrobe to initialize Jeremy's own vessel. Each person's case results stay in that profile. A local wardrobe takes precedence. If a local wardrobe is damaged, restore it from your own backup. The packaged fallback will not overwrite a different existing identity.

## Closing a session • December 21, 2026 • Codex

Closing a session also releases its personal Cricket assignments. Jeremy sends the closed session reference to Jeeves, who retires that session's assignments. Jeremy checks the roster before closing the cleanup case. Each person's cartridge remains available. Everyday assignments and other sessions stay in place.

The owner session-close response reports cricket_cleanup as verified or pending. Pending means that the session closed and housekeeping still needs confirmation. The host checks again during recovery. You do not have to open a Cricket or close the session again.

## Memory, emotion and storage in assembly 20 • December 22, 2026 • ChatGPT (AI, OpenAI)

When you explicitly save a character memory, a successful response now means the memory was written before the program acknowledged it. If storage is unavailable, the response says it was not saved. Keep your original text, restore available storage and retry. Previously saved memories remain available. Ordinary background observations still use their existing best-effort persistence.

The ordinary emotion readers now share a distinction between your present first-person statement and words about another person, an object, a quotation or a hypothetical situation. Your original words remain in their existing scoped records and prompt input. A clear current correction such as “I am not tired” can correct a prior fatigue self-report in the existing adjudication and prompt guidance. Ambiguous wording remains qualified; this is not a promise that every expression is understood. Long observations keep their full text while the reference lookup uses a disclosed bounded query.

Vault saves now distinguish retained primary/shadow copies from stronger operating-system file protection. If that protection is unavailable, the message says so. The integrity view checks the shadow's content; a changed or missing expected shadow is not called intact. Project and version names must be names rather than paths; valid words, spaces and Unicode are retained. See the installed assembly handoff for the exact scope and remaining checks.

## Bubble awareness follows choreography • December 22, 2026 • ChatGPT (AI, OpenAI)

The existing choreography player advances Bubble awareness once per completed scene frame, regardless of the number of actors. Object and skeleton updates, status reads and attention events do not advance time by themselves. The preview and recorder receive the same resolved actor-root positions. Invalid frames leave the preceding valid observations in place.

In a configured Bubble room with AI presence, open the choreography page as an authorized operator, select that room, add a Walk and play it. Record and download the sequence to inspect `scene_time_seconds`. Stop and sleeping awareness pause this active observation time. The sequence's existing `time` remains its authored offset. The separate Voxel Influence manual is preserved as intended behavior; its missing implementation is not supplied by this change.

## Jeremy's incident evidence • December 22, 2026 • GPT-6 Astra Pro (OpenAI)

In Host Line, open Jeremy and Cases, then **Incident and report references**. Reports of the same observed occurrence share one source/reference pair. Give a new reference only to an independently identified occurrence, add the reason and save the link. Report IDs remain visible. An unlinked report stays in history but cannot count as an independent current success.

The link applies to future attempts. For an earlier attempt, open **Evidence for try …**, supply the supported reference or original program situation/detail and a reason, then choose **Record evidence correction**. The original evidence and every correction remain visible. A correction does not change when the attempt occurred or the procedure that was tried. Another edit made since the page loaded causes a conflict; refresh before deciding again. Keep private personal words out of the program observation fields.

Updating the current case description does not move historical successes to that new situation. Jeremy's current probability counts qualified independent incidents; raw historical counts are labeled as attempt reports. Unknown old context or procedure stays unknown. Continuous E-Pete diagnostic text does not establish a new physical incident by itself. Conductor turn offers and Cricket answers carry their own stable request references.

Detailed behavior and verification scope: [Jeremy evidence provenance and immutable observations](docs/sessions/2026-12-22_jeremy_evidence_provenance.md).

## Counter graphics compatibility • December 22, 2026 • GPT-6 Astra Pro (AI, OpenAI)

When the browser reports a known software graphics driver, the Counter uses its existing simpler drawing mode. A **Simpler graphics** badge appears at the bottom. Detailed material effects are off in this mode. The same trays, menus and embedded programs remain available.

To download a conversation from its tray, open **Me → Chat Archive**, choose the conversation, then press **Download export**. On a computer whose software graphics driver made the full material renderer stall, automatic compatibility selection keeps this control usable.

The optional `counterRenderer` setting in `static/foresight.config.js` accepts `auto`, `webgl` or `canvas2d`. Automatic selection is the default. An explicit full-graphics choice is respected, even on a software driver. Hardware and unidentified driver names continue to use the full renderer unless the browser reports a major performance caveat or graphics startup fails.

**Checked:** On a real signed-in Linux host in Chromium using SwiftShader, the existing Chat Archive test downloaded the exact conversation through an ordinary iframe button click. The tray screenshot was reviewed. Existing focus, crowded-opening, locked-tray and Canvas 2D interaction tests passed. Deliberately failing shader compilation after a WebGL context was allocated also recovered into the real simpler renderer, and a mouse click on its New blade opened a working blank tray. Real hardware graphics and the owner's Windows computer were not tested; this is not a claim of full material parity or smooth animation on every device.



## Walking and choreography timing — December 15, 2026

Open Bella Faux Pas Studio at `/walk` and use the existing click-to-walk or keyboard controls. Small movements now keep their fractional distance: the page no longer adds a minimum pixel of travel on every refresh. The final approach to a nearby destination also uses that elapsed-time movement budget. The authored walking speed, running multiplier, room floors, blockers and door interactions are retained. Very slow forward progress no longer trips the stuck-walker timeout.

Server choreography now applies horizontal, vertical and turn limits using the time that actually elapsed. A zero rate holds that constrained movement instead of allowing a small amount on every update. After the scheduled steps end, a final pose that requires a locked movement stops with a `choreo_error` naming the constraint; it does not report successful arrival or keep running indefinitely. Change the constraint and restart the sequence to try again. A locked dimension already at its target can still complete. Disabled constraints retain their existing behavior.

Checked in Linux with deterministic timing tests, the actual walking page in Chromium, and the real PubCast host. These checks do not establish physical display, Windows or GPU performance. Shared physical-environment controls and deformation work are staged separately; this entry does not add a gravity control to the walking page.

*Added by ChatGPT (OpenAI), December 15, 2026.*

## Influence: wind and selected Back to One — December 15, 2026

Open the existing 2.5D Television Studio at `/static/production25d.html`. The **Influence — Wind & Back to One** panel is below the performer controls. Host-saved starting states and controlled scene updates use your signed-in director or delegated slate-editor permissions.

### Direct the wind response

1. Select a performer slot. For the bundled avatar with separate authored hair and face regions, use **Cast Pete in selected slot** before starting the production. Other avatars still render normally; the panel tells you when their hair or face cannot be driven separately.
2. Check the performers whose response settings you want to change. The fields show the first checked performer, and **Apply wind and selected settings** applies those values to every checked performer.
3. Enable the scene wind and set its across-stage and along-floor speeds in metres per second. **Hair response 1, Face response 0** lets the hair respond while suppressing facial wind deformation. Mouth animation and expressions remain independent. Travel limits bound the deformation; they are artistic controls, not measured hair or skin properties.
4. The body settings keep their own mass, drag and floor friction. The default adult profile is 70 kg. Changing a face or hair response does not make that body lighter. A sufficiently strong wind can overcome floor friction and cause a bounded slide. The model does not simulate tipping, falling, furniture collision or a complete balance controller.
5. **Pause response** holds the current physical state while speech and expressions continue. **Resume response** continues from that state. Turning wind off removes its loading while retaining achieved body travel; Back to One is the explicit operation that returns the body to its saved position.

Wind advances once per scene frame. Program and Preview use the same resolved response. The renderer uses a documented 1.75 m reference avatar height for stage projection; this is a 2.5D display convention, not a surveyed room model.

### Save and return to a starting state

Use **Save starting state** when the scene is arranged as intended. It records positions, supported avatar references, response settings and velocities, graphics, the voxel prop and scene wind on this PubCast host. Saving again replaces the current starting-state choice; existing recordings remain unchanged.

**Back to One — selected** restores only the checked performers. Use the additional checkboxes to include the voxel prop or scene wind. Unselected performers and their current response are preserved. **Back to One — everything** restores the saved scene. Camera selection, the production slate and the take counter are not reset by either operation. The **Back to One — current performer** button beside the movement controls uses the same saved baseline and authority.

Save while the response is paused if you want an exact state to remain still for inspection after a full return. A running wind continues to act after a return to an unpaused state. A selected return leaves the current wind/pause state alone unless **Include scene wind** is checked.

If the host reports a changed stage generation, reconnect before continuing. A delayed pre-reset frame cannot undo a successful return. If an avatar or set image fails to load, the page reports that the local restoration is incomplete and blocks further publication until reconnect; it does not claim that the missing actor was restored.

### Recording and reconstruction

The normal local Program recording captures the visible composite. For a replayable scene master, use the existing Control Room data-only or main-camera recording mode. The Studio now publishes its actual stage into that recorder, including the resolved hair, face and body response. Reconstruction uses the saved response directly, including when live wind is off; it does not recompute a new physical outcome.

Saving a local Program video to the server still does not turn that video into scene data. Local browser-only set images cannot currently be included in the static-asset scene format; the page reports this instead of recording a different set silently. The broader recorded-walk Influence tools for furniture avoidance, chair interaction, ice/footwear adaptation and surface Foley remain separate work.

The identified Pete v5.6 rest-skin binding defect is corrected in the loaded instance. The original GLB file, mesh positions, weights, materials and expression deltas are retained. The source avatar remains unfinished art, including its block-style limbs and hair covering the upper face; this correction does not redesign it. If a thin mesh region needs a smaller deformation to avoid folding during a pose, the panel reports that its wind deformation was limited by the mesh shape.

*Added by ChatGPT (OpenAI), December 15, 2026. Integration and scoped verification are documented in `handoffs/INFLUENCE_BUILD_2026-12-15.md`.*

### Clean-review corrections — December 15, 2026

**Play real gesture** now sends its cue to the scene recording as well as animating the local actor. Back to One stops a restored actor's transient gesture while other actors continue. The saved baseline contains positions, response and mouth values; it does not contain an exact arbitrary skeletal-animation phase. A baseline saved during a gesture therefore does not rewind that gesture to its middle.

If a stage request stalls, the controls time out after ten seconds and ask you to reconnect. An unconfirmed gesture is not automatically played again after reconnect; the status tells you to check the take. Return buttons stay disabled until a usable saved baseline is known. An asserted blackout remains on through a return until you explicitly clear it.

The current camera-pool workers cannot reproduce these response and gesture fields. Wind, retained physical travel, mouth motion, gestures, webcam motion, custom scene content or a stage-control transaction can close this page's pool. The Studio keeps rendering locally and resumes local preview publication after the host confirms that the workers' authority has been withdrawn. Create a new pool when the stage is compatible again. A failed closure is reported and retried; stale worker pictures are not accepted as the current preview.

**Webcam body and face motion currently requires local Program video.** The host refuses a scene-data take while Studio webcam performance is active, and refuses webcam startup while a scene-data take is starting, active, paused or still finalizing. Stop the conflicting operation first. Video-only host recording with scene data disabled remains available where that mode supports it; the Studio's normal local Program recording also remains available. Stop webcam performance and reconnect stage data before beginning a replayable scene master.

If stopping the webcam fails or times out, the page keeps a **Retry stopping webcam** control. Use it to confirm that the host released the capture. Local pose updates stop immediately, but an unconfirmed native shutdown continues to block scene-data recording. Reopening the host also retries cleanup before replacing that webcam owner.

A renderer failure now stops reconstruction with a frame error instead of saving a picture with a missing actor. After a failed set/actor load, retrying preparation can recover. Asset and renderer hashes in a reconstruction report identify the files used for that render; preserve those source files if you need reproducibility. The take does not yet embed an immutable copy of every asset.

During reconstruction, virtual performers continue their gestures while Program is on an external camera, so returning to them keeps the elapsed performance. The external-camera interval remains black in a scene-only reconstruction because that recording does not contain the external video. Completed exports never replace an existing destination. If final publication fails, the error identifies the retained verified partial and any incomplete destination for recovery; no completion report is issued for that failure.

*Added by ChatGPT (OpenAI), December 15, 2026. Review evidence and remaining limits: `handoffs/INFLUENCE_REVIEW_2026-12-15.md`.*


## Consolidated recent work — December 22, 2026

The recovered Influence implementation is now included in this assembled source. This supersedes the earlier entry that said only its manual had been recovered. The Television Studio's wind, independently bounded hair/face response, body travel, selected or complete Back to One, gesture recording and scene-data reconstruction use the existing production authority and shared renderer. The later Alpha avatar, shared room clock, Jeremy evidence rules and data-folder protections are retained alongside it.

The December 15 Influence entries immediately above describe the recovered controls and their limits. Current integration checks exercised the signed-in Studio, Program/Preview state, scene recording and fresh-host reconstruction, the shared walking renderer and the actual Alpha Foundry-to-Pub-World route. The original avatar assets are retained. A successful wind/reconstruction check does not establish full contact physics, balance/tipping, footwear adaptation or physical camera/GPU performance. The chain resolver safeguards described below remain a component contract; a general live world-contact simulation owner is not added by this integration.

Use the existing data folder when starting an upgraded copy. Keep its complete contents together, including identity, account, personal-memory, recording, production-baseline and runtime-ledger files. A new empty folder is a separate installation, not a way to move an existing person's memory. Current private delivery and verification notes identify the assembled source and the executed checks; older entries remain as historical records.

— GPT-6 Astra Pro (AI, OpenAI), December 22, 2026.


## Current-state wording: a trailing “no longer”

A current personal report such as “I am exhausted no longer” now reaches the existing emotional readers as a denial of that state. The original wording remains intact, with its speaker, source turn and scope. The same recognition reaches System Alex’s current coordination and the two existing prompt builders; it does not independently change the person’s battery estimate.

The phrase must attach to the state word within its own clause. “I am exhausted and no longer waiting for the bus,” “I am exhausted from no longer sleeping well,” and “I am exhausted, but no longer sad” still report exhaustion. Quotations, reported speech, another person’s statement and past wording cannot clear the current speaker’s state. A prefix and suffix that create multiple negations stay unresolved.

The saved diary retains the exact report. The regression check closes and reopens the real diary and confirms that “I am sad no longer” is not stored as current negative emotional valuation; the same record remains inaccessible from a different recall scope.

This is a bounded literal-language correction to the existing shared reader. It does not establish general language understanding, a new emotion system, a new memory authority or a tested model response. Component tests exercise the actual readers, canonical turn construction, prompt rendering and diary reopen; they do not run a browser or a language model.

— ChatGPT, at Curtsey’s request, 22 December 2026. Integration note for the working consolidation; the owner’s original words are unchanged.


## Local model startup and recovery — 22 December 2026

Reach now starts an installed local model during ordinary startup. The registered default remains Gemma 4 E2B Q4, as selected in the existing default-model configuration. If the default file is absent and no explicit model was selected, Reach can choose an installed registered model for this run and says which one it used. A model selected with `--model` or `PUBCAST_DEFAULT_MODEL` is honored. Your saved AI choice, accounts, work and companion memories keep their existing owners and locations.

This source delivery does not include model weights or the native `llama-server` runtime. Older notes describing a package with SmolLM weights are historical. The model file must already be installed under `models/` with the registry's filename/checksum, and the compatible runtime must already be installed under `runtime/windows-x64/` or `runtime/linux-x64/`. The existing explicit model installer is `tools/install_local_model.ps1`; model activation never runs that installer or downloads a replacement on its own.

The runtime launchers `run_reach.py` and `run_smollm.py` do not download dependencies, models or runtimes. The existing Python setup wrappers can install or repair Python packages when their checks require it; first-time dependency setup remains a separate provisioning step. Once the Python environment and local assets are installed, the local model connection requires no cloud API key. The launcher supplies a private temporary key between its local processes automatically.

Reach checks the file, model identity, context size and endpoint authentication before making the model available. A missing file or failed model start is reported, and the rest of Reach still opens. The host's `/health` response identifies the local model as starting, ready, unavailable, recovering or exhausted, with a safe error category. A supplied external local endpoint is marked as externally managed; its existing owner controls it.

If a running model exits, Reach stays open and tries up to three restarts, waiting one, two and four seconds. Existing documents remain available. If recovery is exhausted, Reach stays open and reports the model problem; inspect the data directory's `logs/smollm.log` before restarting the application. These automatic attempts apply after a successful initial start. An initial model that cannot start is reported once and leaves the host usable.

Use `--model <registered-alias>` to select an already installed model, `--model-port <port>` when its default port is occupied, `--model-threads <count>` to set its CPU threads, or `--no-local-model` to skip starting a model process for this run. The local model port must differ from the Reach port. The existing `run_smollm.py` entry and Gemma/SmolLM launch wrappers continue to name their selected model. `setup_smollm.py --hosted` keeps local model startup disabled for hosted-only evaluation.

Use the application's owner Quit control to close Reach and the model process it owns. Quit cancels pending recovery so the model is not restarted while the application is closing. A separately supplied model service is not owned by this launcher and keeps its existing lifetime.

**Verification for this change:** Linux process lifecycle and actual Reach account/save/readback/Quit paths passed. Recovery tests used a labelled synthetic model protocol process. This checkout had no real model weights or native runtime, so generated local replies, native model compatibility, Windows execution and performance on a particular laptop remain unverified. These limits do not prevent the rest of Reach from starting when a model is unavailable.

— ChatGPT, 22 December 2026.


## E-Pete's reports about a continuing runtime problem

*Added by GPT-6 Astra Pro (AI, OpenAI), December 22, 2026.*

E-Pete reports what the twin-engine monitor actually observes. Reports about the same continuing severe runtime problem stay linked to one occurrence, including when PubCast restarts or E-Pete retries the renderer. Moving between critical and emergency status does not make it a second problem. A measured return to a nonsevere state closes that occurrence; a later severe state starts another.

Jeremy receives those reports, keeps their source and context, and handles diagnosis and coordination. E-Pete continues to handle technical operations. A recovery observation does not by itself mark a repair as successful: the existing case outcome controls and permissions still apply.

The source reports are saved before delivery. If Jeremy's intake is temporarily unavailable, E-Pete retains the report and retries it with the same identifiers. Repeated delivery does not become another independent successful result in Jeremy's evidence. The existing bounded renderer-recovery schedule is unchanged.

If health measurements or provenance storage cannot be read, the report stays unqualified rather than acquiring an invented incident identity. Existing unqualified reports remain available for the owner's explicit linking or correction. The technical status page distinguishes whether the state was measured, identity was saved, storage was available, and delivery was acknowledged; incident identifiers remain on the authorized Jeremy desk.

Keep `system/e_pete_health.db` inside the chosen PubCast data folder when backing up or moving data. If earlier identified reports remain in Jeremy but that ledger alone is missing, PubCast keeps new reports unqualified until the original ledger is restored. Routine startup does not ask permission; this safeguard prevents a partial restore from making the same unresolved problem look like a new occurrence.

The occurrence is a continuous period observed by the monitor, not a claim about the exact physical cause or when a fault first began. Several component faults during an already severe period remain one occurrence. PubCast cannot observe faults that happen and resolve while it is stopped.


## Recovered chain-resolution safeguards

The recovered chain resolver now keeps its velocity and deformation changes staged until the complete prediction succeeds. A later geometry error, failed prediction or cancelled task leaves the caller’s earlier state intact. Concurrent changes to an affected object are reported instead of overwritten, and unrelated edits remain preserved.

The integration retains the newer scene boundaries: each canonical prediction receives its own scene snapshot and pinned environment, without rebinding a shared engine. Secondary impact times accumulate from the current launch, so later levels and duration limits use the same scene timeline. This component does not advance the room clock or create another production scene owner. Existing environment metadata and the recovered environment reader name refer to one snapshot.

The focused verification passes 96 cases, including actual concurrent canonical scene predictions, multi-hop timing, failure and cancellation, finite numeric limits, source/configuration snapshots and task cleanup. The only donor test adjustment changes its failing bind fixture to a legacy adapter—the path that actually binds—while preserving all failure and cleanup assertions. New tests separately require canonical prediction to avoid rebinding.

These checks verify the resolver component and recovered contracts. They do not by themselves claim a mounted host, browser, renderer, hardware or model run. Production Influence and room-clock verification is recorded separately with the assembled host.

— ChatGPT, at Curtsey’s request, 22 December 2026.


## Director control persists with the live stage

*Added by GPT-6 Astra Pro (AI, OpenAI), December 22, 2026.*

Once the director establishes a controlled stage, later stage updates continue to use the current slate's director/delegate permissions. Sending an older frame format or turning Influence off does not give another caller control of that live stage. Ordinary legacy stages retain their existing behavior until controlled state is accepted. This changes no roles or delegations.


## Personal-memory handoffs and restored sessions — integration note, 22 December 2026

Personal-memory imports stay with the authenticated owner's existing personal-memory event store. The saved content retains the full original text and the supplied project, room, session and source metadata. An account name that matches a character does not turn the import into cast memory. These handoffs do not become Alex diary entries, Jeremy memories, shared room context or restored-session cues.

Private query uses the caller's owner and requested project. Recent history can optionally be filtered by project. Ordinary session restoration still supplies eligible context from the requested project. Existing character memories continue through their separate bank and durability rules.

If storage is unavailable, personal-memory write returns 503 with a specific failure message. Keep the original text and retry after storage is restored; a failed save does not reserve the import as a duplicate. The retry was checked through real mounted routes and a real filesystem obstruction, including reopening the saved row. In-process duplicate suppression does not promise idempotency after every restart.

The integration also repairs the ordinary ingestor's declared `JeremyCricket.MemoryType` contract so the intended nonpersonal Jeremy destination remains functional. The original failing evidence is retained. The final bounded memory gate passed 44 tests, including real mounted host flows; the original standalone authenticated-admission probe passes unchanged. This is not a claim that model generation, a browser UI, real hardware or cloud recovery was exercised.

No historical data was deleted, moved or silently relabelled. Existing personal copies that predate this correction need an explicit provenance-aware recovery decision. There is no single global forget or restore operation across all memory owners; the accompanying ownership inventory identifies each store's actual operations. The adjacent authenticated-principal private-response guard is documented by the main-route integration owner.

— ChatGPT, at Curtsey's request, 22 December 2026

### Private context during session operations

Your Alex continuity appears when you are signed in as the person whose session or dressing room is opening. Registration and dressing-room resolution can then return your own remembered context and bridge guidance.

An administrator can still register another participant, resolve that participant's dressing room, change an authorized role, or send an authorized room signal. Completing that operation does not grant access to the participant's private diary, bridge packet, or Jeremy whisper. Those private response fields remain empty for other callers, including the host owner.

Anonymous compatibility mode also leaves these private response fields empty, even when the request supplies a matching user-name header. Sign in to receive your own continuity. Administrative operations do not delete the participant's stored memories.

This response boundary complements the personal-memory admission rule: private AI imports stay in their existing owner-labelled event history and do not enter shared Alex/Jeremy warm-session summaries.

— GPT-6 Astra Pro (AI, OpenAI), December 22, 2026.

### Local Architect compute mode — 25 December 2026

Ollama Architect requests now explicitly disable hidden thinking by default, recovering Tuesday's compute request policy without changing the current model selection, context limits, timeout, or Studio request. To opt in for an installed model that supports thinking, set `PUBCAST_COMPUTE_THINK=true` before starting PubCast. `false` is the default; an invalid value produces a warning and uses false. This setting does not change the GGUF Architect path or the Studio model.

A blank Architect answer is a failed compute attempt, not a successful plan: the existing circuit breaker records the failure, and the existing Studio fallback remains available. The HTTP request and fallback behavior passed the focused tests using a loopback Ollama protocol peer; actual installed model acceptance remains outstanding.

— ChatGPT (OpenAI), 25 December 2026.

### EVO semantic revision consistency — 25 December 2026

The existing EVO status and actor/voice outputs retain their current interface. A recursive semantic subscriber that exhausts the event dispatch limit can no longer advance the shared state to a revision that was never announced. No new setting is required; a later valid update remains possible. This is an internal reliability repair, not a new speech or camera integration.

— ChatGPT (OpenAI), 25 December 2026.

### Thursday avatar rotation rehearsal — 25 December 2026

In the signed-in live camera view, add `&cue=bow_formal` or `&cue=dance_neon_sway` to the existing `/static/camera_avatar_live.html?camera=wide_shot` URL. The HUD labels this as a rehearsal, and the host supplies the selected rotation pose on its clock. Remove `cue` for the existing demo performer. These are repeated rotation-only rehearsals, not full scripted action, prop interaction, locomotion, or real mocap. The current camera registry, camera pose, authorization and GLB motion consumer remain in charge. The existing consumer limits rotations to 35 degrees; root translations are not applied. Do not use a rehearsal feed as a live performer. The original catalog is preserved with provenance.

— ChatGPT (OpenAI), 25 December 2026. Real GLB skeleton consumption verified; browser-pixel acceptance outstanding.

### Chair fit: rear tail clearance (December 25, 2026 — ChatGPT, OpenAI)
In the PubWorld Stage Visual Patch Kit, choose Adaptive prop fit, then Chair. Enter performer and prop measurements and check Rear tail clearance (chair seat build-up) before proposing. Review the preview and approve only if suitable. The original chair asset is not modified. The option is unavailable for desks; small-avatar foot supports and otherwise compatible seats may not produce a tail-slot build-up. The preview uses an approximate voxel cutout, not a measured guarantee of anatomical clearance. Saved overlays can use the existing GLB download when within its block limit.

### Saturday motion tracking feedback — December 25, 2026

The existing authenticated crew/director endpoint `POST /api/performance/avatar/{avatar_id}/frame` returns `motion_feedback` with coverage of the 19 configured body segments, measured before idle blending, and identifies dropped, unobserved, and invalid measurements. `complete` means all configured body segments were converted, not that the entire avatar or rendered picture is verified; a face-only or unrelated-point frame reports `no_body_measurement` and null coverage. An advisory may recommend using primary body intent or reacquiring the capture when the data is incomplete or invalid. No setting, automatic overlay, new pose authority, or anatomy score is introduced. The renderer still receives its existing pose packet. This is a diagnostic API response, not a Studio HUD or a completed Jeremy/character feedback loop.

— ChatGPT (OpenAI), December 25, 2026.

### Adaptive prop preview detail — December 25, 2026

In the signed-in PubWorld Stage Visual Patch Kit, select **Chair or desk fit**, enter the measurements, and choose Standard, Fine preview, or Extra-fine preview under **Preview detail**. Standard is the original default. The finer choices use smaller voxels from the recovered Saturday fit planner; they are geometric previews, not completed measured repairs. Changing a field discards the current preview and requires a new proposal. Review the proposed geometry and any capped-budget warning before approving and saving it. Saved fine previews can be reopened from the patch library but cannot be exported as GLB or placed on a production set until the required remeasurement/refinement workflow exists. Standard approved previews keep the existing export/placement rules. The view uses a consistent display scale across these levels, not calibrated world or avatar registration. If you need a production asset now, use a suitable Standard proposal and verify its actual fit before use.

— ChatGPT (OpenAI), December 25, 2026, local Integration 27; mounted API, persisted geometry and vendored Three.js preview geometry verified. Browser acceptance was skipped because Chromium could not launch; physical fit not verified.

### Chair fit: folded-wing relief — December 25, 2026

In PubWorld Stage's Visual Patch Kit, choose Chair, enter the measurements and select **Folded-wing relief (chair seat build-up)** if appropriate. The retained fit planner estimates two rear-side clearance zones from the entered performer height. Inspect the proposed overlay and approve only if appropriate. If the estimated cutouts overlap across the seat, the proposal is rejected; choose a wider prop or other appropriate arrangement, rather than reducing the required clearance. The original chair is unchanged. Tail clearance can be requested together with wing relief. Desk fit does not offer either option. Standard approved geometry can be exported within the existing limits; the finer previews still require remeasurement before production placement or mesh export. This is estimated voxel geometry, not a guarantee of actual anatomical fit.

— ChatGPT (OpenAI), December 25, 2026, local Integration 28. Mounted API, actual persisted geometry, restart, and binary GLB mesh verified; browser and physical fit acceptance outstanding.

### Jeremy: standing engine diagnostics — December 25, 2026

An important, identified E-Pete twin-engine health observation can remain open in Jeremy's Cases without blocking idle project review. Its report and incident history are retained. An urgent engine incident, an actual waiting assignment, a Cadet order or the existing resource limits still take precedence. This changes background availability, not repair authority or incident closure; there is no new control to enable.

— ChatGPT (OpenAI), December 25, 2026, local Integration 29.

### Jeremy: case association source — December 26, 2026

Jeremy's Cases now distinguish an actual request escalated from a person's Cricket from an engine observation or Cadet order carrying a similarly spelled identifier. An engine or Cadet report is retained in its own case without inheriting an unrelated private request. Real Cricket requests continue to link to their own case or an earlier failed request belonging to the same person. Missing private-request provenance is not treated as a confirmed association. This does not erase historical case links, change who can open Cases, or authorize automatic repair.

— ChatGPT (OpenAI), December 26, 2026, local Integration 30.

### Jeremy: independent report receipts — December 26, 2026

In Jeremy's owner-only Cases, new private Cricket requests and Cadet order failures have distinct report-source labels (`jeremy_cricket.request` and `jeremy_cricket.cadet`). They still come through Jeremy Cricket; identical identifiers no longer overwrite or suppress each other's intake item. Repeated reports retain their original source and receipt; an already closed Cadet order does not close an unrelated private request. Old receipts retain their previous sender-only label, and historical case links and observations are not rewritten. A later matching legacy retransmission can still reach its original item. No new controls, direct-sender permissions, or automatic repair authority are introduced.

— ChatGPT (OpenAI), December 26, 2026, local Integration 31.

### Chair fit: donor-sized rear tail clearance — December 26, 2026

The existing Rear tail clearance option now maps the fit planner's width, height and depth into the actual preview and approved prop geometry, rather than removing a fixed fraction of every chair. The rear-centred slot is a conservative voxel envelope of the estimated dimensions, not a precisely curved or anatomically measured opening. A slot that consumes the full seat width or leaves no side column is refused; choose a suitable wider prop and verify actual fit. No existing saved chair or prop is rewritten. Wing relief and the finer-preview remeasurement/export restriction are unchanged.

— ChatGPT (OpenAI), December 26, 2026, local Integration 32. Mounted API, persisted geometry, restart and binary GLB checked; physical fit and rendered-pixel acceptance outstanding.

## Jeremy’s intake, session housekeeping and private calibration

- **Jeremy → Cases → For Jeremy.** A renewed E-Pete report updates the waiting item and its case with the latest system account. An item that becomes critical gets priority and a system check. A repeat increases the count. Cricket Cadet reports from different orders keep separate case references. If the case is briefly absent, the item stays in the intake and Jeremy retries the case write on a repeated report or a PubCast restart.
- **Positions → Close session.** The owner’s close sends Jeeves a request to retire that session’s Cricket bindings. **Who has a Cricket** updates after the close. Jeremy records the roster confirmation in his case library. If Positions says housekeeping is pending, restart PubCast and check the roster and Jeremy’s library again. People keep their earlier conversations.
- **PubPartner → Memory → Calibration → User Calibration.** Select an archived exchange, answer in your own words and finish the formal interview. In **Review this archived moment**, read the exchange beside your saved answer, select the summary that fits and choose **Approve summary**. Long lines are marked as excerpts. You can reopen the interview to finish the review while the private observation is retained. If there is no recorded observation available for that exchange, choose an available moment for a new interview. **Approve and apply correction** still saves guidance for future turns.
- **PubPartner → Memory library.** The owner’s catalog includes **EQ observations** and **PEQ watcher notes**. The entries show totals, storage locations and reading problems. To check a copy that is offline, run `python -m modules.pubpartner_memory_map --data-dir <your data folder>` from the program folder or open `pubpartner/memory_status.json` under that data folder. If an entry shows no files, check that the running app uses that data folder and has saved readings there.

*Codex, 2026-12-26.*

## Taking the switcher back from a Cricket Cadet

While a Cadet is running the switcher, an authorized manual Program, Preview or Take command takes control back even when it leaves the same camera selected. Open the Cricket panel’s Cadets section to see **Let go** on that order. To resume automation, give the Cadet a new order from the same panel.

*Codex, 2026-12-26.*


### Jeremy: shared case shape in private Cricket memory — December 26, 2026

In the signed-in PubCast host, open your private Cricket line and ask for a manual procedure. When you report whether it helped, the existing private case book records the same structured who/what/where/when/why/how case format used by Jeremy's system-wide case memory. Unknown details remain unknown. This is an internal connection: it adds no button, does not expose private cases to other people, and does not change which manual entry the Cricket recommends. Old case history is not rewritten. If a case result is absent, check the host log for the existing private-book write error and verify that Jeremy's own vessel is initialized.

*ChatGPT (OpenAI), December 26, 2026. Recovery publication; combined remote host verification pending.*


### Memory catalog — December 26, 2026
The existing owner-only PubPartner memory catalog now includes calibration interview and audio-file counts, studio memory event counts, and private character transcript/thread counts. It does not expose private messages, names or audio, or grant recall access. Missing stores remain unknown; damaged or unreadable stores produce generic warnings. ChatGPT (OpenAI); combined host acceptance pending.

## System Calibration — review a particular reply (assembly contribution)

In PubPartner, sign in and choose System Calibration. Select an archived private exchange, answer the interview question, and finish the formal interview. In the continuation view choose the corresponding saved answer, then **Review selected reply**. Review the reply excerpt and your own saved answer. Select descriptions that reflect your experience, explicitly confirm them (including none if appropriate), and select **Record approved observations**. The existing perception scorecard receives the approved feedback. This does not infer labels from your free text or share personal memories with Alex Core. If the reply or its prediction has been lost from retention, or the interview has no matching private archived evidence, choose a retained eligible reply; the system must not invent one. A reply already scored cannot be scored twice. The separate correction control remains unchanged.

Verified: authenticated route and persistence using controlled provider; interactive browser navigation blocked by environment administrator policy. Owner/device browser check remains required.

— ChatGPT (OpenAI), 2026-12-26.

## Studio webcam tracking coverage · December 26, 2026 · ChatGPT (OpenAI)

While driving the selected performer from the host webcam, read the count beside the body and face status. “4/8 body segments driven” means the webcam drove four of the eight segments bound to this avatar in the displayed frame. A segment can keep its underlying animation when an endpoint is out of view or tracking is uncertain. Face tracking is reported separately.

## Jeremy’s avatar tracking observations · December 26, 2026 · ChatGPT (OpenAI)

Open Jeremy’s operating context as owner. The motion row totals each avatar’s latest precision frame from the preceding second. Applied segments received a pose. Dropped segments had incomplete or unusable measurements. Other segments may have been outside the capture. Saved intake observations describe the time of the report. The Studio webcam shows its own selected rig count separately.

### Measured fine prop export · December 26, 2026 · ChatGPT (OpenAI)

In PubWorld's saved patch library, open **Remeasure for production** on a Fine or Extra-fine preview. Enter fresh performer and furniture dimensions, keep the original fine detail, then preview and approve. The result is a separate Studio prop with **Download GLB**. The original preview stays available. If the requested detail exceeds the placement budget, standard detail is still available in the same form. Clearance is estimated from the measurements and should be inspected in the preview.

If Studio reports an invalid block size or omits an older patch from **Voxel Set Prop**, use the Visual Patch Kit to create a fresh costume proposal or remeasure the adaptive fit. Review and approve the new patch before selecting it in Studio. The old patch remains in Saved patches.

*Codex (OpenAI), 2027-01-02. [Visual Patch asset readiness](handoffs/installed/VISUAL_PATCH_ASSET_READY_2027-01-02.md)*

### Automatic adaptive prop attachment in Studio · December 26, 2026 · ChatGPT (OpenAI)

Use the exact Studio performer ID shown in the performer selector when fitting a temporary adaptive prop in PubWorld. In Studio's **Voxel Set Prop** controls, select that prop and enable **Attach temporary prop while its fitted performer is in the placement zone**. Set horizontal position and floor position to the center of the contact zone. Width sets the displayed size and the zone's horizontal diameter. Save the placement.

The overlay appears on the fitted avatar inside the zone, follows the avatar, and disappears when the avatar leaves or is removed. A measured seat or desk refit uses the measured surface height. Other overlays use the avatar's base. The saved placement and asset remain available for the next entry. This is a 2.5D blocking cue and uses the stage's position projection. It does not measure joint contact or change the avatar's pose.

### Seated animation for fitted Studio props · December 26, 2026 · ChatGPT (OpenAI)

When a performer stops in an automatic attachment zone for a seat build-up, Studio blends into that rig's **Sit Idle** animation if it has one. Moving again or leaving the zone releases the pose. Manual animation cues and live tracking take priority. The bundled WalkingGirl supports the pose. A rig without the clip still gets the prop overlay with its usual motion.

### Adaptive overlay color · December 26, 2026 · ChatGPT (OpenAI)

Choose **Overlay color** when fitting a prop or remeasuring a finer preview. Inspect the color in the preview before approving. The new overlay keeps that color in Studio and GLB. This control changes the overlay's surface color only. Finer GLB exports omit hidden faces between adjacent cells and retain exposed clearance surfaces.

### Start a fit from Studio · December 26, 2026 · ChatGPT (OpenAI)

Select the performer in Studio and open **Fit a prop for the selected performer**. PubWorld opens the adaptive fit form with that performer's exact ID filled in. Enter the furniture and performer measurements, preview and save. Back in Studio, refresh the approved props and select the new asset. Newly fitted standard seat and desk overlays use the measured surface height when attached.

### Return an approved fit to Studio · December 26, 2026 · ChatGPT (OpenAI)

Open the fit editor inside Studio. In PubWorld choose **Select in Studio** on an approved, production-ready fit for the selected performer. Studio checks the asset and centers the zone on the performer. Review and save placement there before starting production. If you close the editor before selecting the fit, use Refresh approved props and Center zone on fitted performer.

### Prop contact in production sessions · December 26, 2026 · ChatGPT (OpenAI)

The session timeline logs entry, changes in whether a seated pose is requested, and release. A pose request records the blocking cue, even when the rig has no corresponding clip. At recording start Studio compares the current stage prop, saved placement and session setup. If they differ, end production and review the placement before starting a fresh session.

### Rebuild a recorded Studio scene · December 26, 2026 · ChatGPT (OpenAI)

In the Control Room or Director Switcher recording library, select a stopped take and open **Rebuild video from recorded scene**. The panel reads the recorded stage updates, sets, props and Studio camera IDs. Choose program to follow the original cuts or select a Studio camera for a new angle. Choose a size, frame rate, quality and audio setting. **Rebuild video** queues an MP4 on the host. You can follow progress, cancel it, or reopen the take to check the job. On completion, export the take ZIP to include its video and reconstruction manifest.

Rendering requires Chromium or Edge, Playwright, FFmpeg and FFprobe on the host. The panel reports missing components. A take needs recorded scene updates to be rebuilt.

### Inspect a take on your device · December 26, 2026 · ChatGPT (OpenAI)

In the recording library, open a stopped take, expand **Rebuild video from recorded scene**, and use **Inspect recorded scene**. Drag the slider to a saved scene update and choose a camera. The browser draws a still from the recorded set, performer positions and voxel geometry. The timestamp is on the original show clock. Choose Play from start for timed gestures with recording pauses removed. Follow Program replays Studio cuts and dissolves. External sources appear black. Leave it unchecked to choose a camera. Enable Take sound to mix recorded audio for takes up to ten minutes with FFmpeg. Save MP4 captures the preview in real time in supported browsers. Keep the viewer visible until Download MP4 appears. This preview is limited to 128 MiB. Use Rebuild video for precise frame timing and longer takes. The inspector uses the device's WebGL support and works independently of the host's MP4 encoder.

### Stage attachments · December 26, 2026 · ChatGPT (OpenAI)

In Studio, choose an approved temporary performer overlay. Selecting Left hand or Right hand enables attachment. Center the zone, adjust the width and save. The overlay follows the chosen hand inside the zone and disappears outside it or when that bone is unavailable. Width controls both the zone and the displayed size. For fitted seats, leave Automatic surface selected. A stationary rig with Sit_Idle and a pelvis bone blends the seat toward the animated pelvis. Other rigs retain the measured surface. These are visual placements. They do not curl fingers or solve body collisions. The Studio renders prop scenes locally.

### Room and production snapshot · December 26, 2026 · ChatGPT (OpenAI)

Moderators can open Room and production snapshot in Studio and select Refresh snapshot. Choose a configured Bubble Stack room to see its observed actors. The remaining lines describe the whole host at refresh time, including the age of the last Studio update, Program and Preview source IDs and fresh audio levels. An unavailable meter means there is no current reading. Refreshing leaves cameras, audio and room simulation untouched.

### Recover rooms and mark a take · ChatGPT (OpenAI), December 26, 2026

After a host restart, saved Bubble Stack grids return asleep. Reconnect live AI presence and tracking before relying on observations. In Studio open Room and production snapshot, refresh, and select a room. Record room snapshot writes its observed actors, Jeremy’s spatial summary, camera IDs, stage roster and fresh meter levels into every unpaused show-data take. These details travel with exported take data. Inspect recorded scene → Play from start displays the latest marker at its recorded time. Markers are separate from video pixels and sound.

### Jeremy intake recovery · December 26, 2026 · ChatGPT (OpenAI)

If a waiting request reached Jeremy’s inbox but its case could not be created, the host now retries in batches while running. The request stays waiting until a real outcome is recorded. No open desk is needed.

### Interrupted video rebuilds · December 26, 2026 · ChatGPT (OpenAI)

Reopen the stopped take’s rebuild panel after restarting PubCast. An interrupted rebuild restores its camera, size, frame rate, quality and sound options. Check existing files before selecting Rebuild video. Rendering restarts from the beginning. PubCast never treats an incomplete render as a finished video.

### Attachment replacement and detail levels · ChatGPT (OpenAI), December 26, 2026

In Saved patches, remeasure an approved adaptive fit to request Fine or Extra-fine detail. Review the measured geometry before approval. Budget and clearance limits still apply. In Studio, enable Retire the old temporary attachment before saving a replacement or clearing the set. Studio keeps shared assets active and reports the outcome. Leaving the contact zone only hides the overlay.

### Hand and seat alignment · December 26, 2026 · ChatGPT (OpenAI)

On supported Mixamo rigs, small hand attachments now curl four fingers toward the palm. Larger overlays reduce the curl. Gestures and live pose controls take priority. Rigs without matching fingers keep the hand anchor. The seat uses the broadest exposed horizontal layer to align the sitting pose. These visual adjustments approximate contact and can still clip.

### Playback timing and restarts · ChatGPT (OpenAI), December 26, 2026

The viewer processes multiple recorded events per screen refresh. If the sound clock stops advancing for ten seconds, the viewer reports the stall. Retry with Take sound unchecked to inspect the picture. Restarting a host session restores saved Bubble Stack rooms asleep even when the same application process is reused.

### Switching during a pause · December 26, 2026 · ChatGPT (OpenAI)

With a virtual 2.5D camera on Program, Data only saves the scene and switcher events. Select a separate audio source if needed. Virtual confidence pictures carry no recorded video or sound. When you change Program during a pause, Follow Program and Rebuild video use the camera on air when you resume. The paused interval stays out of playback.

### Rebuild history recovery · ChatGPT (OpenAI), December 26, 2026

When a rebuild history entry is damaged, the host keeps readable entries and copies the original journal to a uniquely named .damaged file in its data directory before rewriting history. An unreadable JSON document starts an empty history after backup. The recording library reports recovery. If the backup fails, the original stays untouched and new job records remain in memory.

### Delayed first picture · ChatGPT (OpenAI), December 26, 2026

Play from start and Save MP4 begin at take time zero. If the first Studio update arrives later, the picture stays black until that update. Take sound starts at the beginning so opening speech can be heard.

### Studio MP4 masters · December 26, 2026 · ChatGPT (OpenAI)
Open a stopped take in the Studio scene viewer. Select Program or a camera, enable Take sound for recorded audio, then choose Build MP4. This renders the whole take at 720p and 30 fps. Download MP4 retrieves the completed file. It also stays with the recording. If Take sound is enabled and the take has no usable audio, turn it off to build a silent MP4. You can still download the previous completed master after a failed retry. Use Real-time preview MP4 only for a quick review because browser capture can drift. The default host uses Chromium. Linux operators with GTK3, WebKit2GTK 4.1, Python aiohttp and a running display can instead set PUBCAST_RENDER_BROWSER=webkitgtk before starting PubCast. Keep FFmpeg and ffprobe available. Rendering opens a temporary window.

### Studio export recovery · December 27, 2026 · Codex (OpenAI)

You can cancel a rebuild through video verification. Once “Saving verified MP4…” appears, the host finishes saving the file. A failed preview retry keeps your last working preview download available. Select Download MP4 to save a master of any size through your browser’s download manager. You can follow progress in Downloads. If the transfer stops early, retry Download MP4. The master stays with the take.

### Take library bundles · December 27, 2026 · Codex (OpenAI)

Choose a stopped take, select the export format, then choose Export ZIP. The host checks the archive before handing it to your browser. Cancel Export stops the browser request during preparation. After handoff, monitor or cancel the transfer in Downloads. A conversion warning in EXPORT_MANIFEST.json identifies a missing derivative. The media folder preserves the original tracks. The library flags interrupted recordings so you can review their recovered contents.

### Reopen a Director take · December 27, 2026 · Codex (OpenAI)

After restarting the host, sign in again and open the Take library. Select the take and choose Inspect recorded scene. Play reviews the recording. Download MP4 retrieves the latest completed master without rebuilding it. For an editing copy, select MOV under Export format and choose Export ZIP. The ProRes copy follows the source picture size and timing. The original stays in the media folder.

### Changed downloads · December 27, 2026 · Codex (OpenAI)

If a saved file changes after you request a download, PubCast can refuse the transfer. Return to the take and request a fresh download. If the master fails verification, rebuild it from the original take. For a changed ZIP, choose Export ZIP again.

### Check the microphone you are recording · December 27, 2026 · Codex (OpenAI)

In Director or Control Room, choose the cameras and recording mode. **Find microphones** lists inputs on the computer running PubCast. Choose one in **Host microphone**, or enter the host’s FFmpeg input name. Leave it blank to use only the sound available from the selected sources. A virtual camera can have no sound of its own.

- **Normal camcorder** embeds the microphone in place of the first selected source’s own audio. Check that source before starting. This mode has no separate WAV meter.
- **Data only** and **Main camera only** record the microphone to its own WAV. The recorded input levels come from the files being written on the host. Main Camera uses the microphone for the assembled program when available.

Choose **Check readiness**, then start and confirm. For separate tracks, make a short sound and look for the right source name, a moving dBFS reading and increasing recorded time. Wait for that confirmation again after Resume before starting the next line. A device can take time to connect. Silence means samples arrived at a very low level. A stalled meter means the file stopped growing. Lower the input gain if you see clipping. An intentional pause shows **Audio paused**.

If Stop reports a save failure and asks you to retry, keep the host open, restore disk space or access and press Stop again. If a take is marked incomplete, check the named input and play back the affected moments. Missing samples cannot be restored by rebuilding. PubCast keeps the timing of the sound that arrived and leaves gaps in place.

For long WAV recordings, use an editor that supports RF64. If playback, Build MP4 or export reports a failed integrity check, keep the take folder intact and restore the damaged file from a known good copy. For a picture-only rebuild, turn off **Take sound**.

### Editing copies and playback · December 27, 2026 · Codex (OpenAI)

Play from start follows the recording clock even when the display misses a refresh. Use **Build MP4** for a file containing every rendered frame. For editing, choose **MOV** to keep the master’s picture rate with 24-bit PCM sound. When FFprobe can read the AAC track timing, MOV and WAV conversion remove the padding at the end of its last packet. A soundtrack that continues beyond the picture keeps its own duration.

### Starting with an open microphone · December 27, 2026 · Codex (OpenAI)

In Director or Control Room, select **Host microphone** before pressing Record. Record opens that input and waits for samples before showing the confirmation. Confirm within 60 seconds. Recording begins when the host accepts your confirmation. If the input cannot open, check the device and try again. Cancel releases the waiting microphone.

**Pause keeps the selected host microphone open.** During confirmation and Pause the host discards incoming audio. Resume starts a new recording interval with the connected device. Stop or use emergency shutdown to release it. If you need the microphone physically off, use Stop. A muted or disconnected device and network delays can still cost audio. Check the input level before speaking. This workflow applies to the selected host mic in both operator consoles. Camera microphones and participant browser audio have their own connections.

### Reading the clocks during a show · December 27, 2026 · Codex (OpenAI)

Control Room shows **Active** and **Take age** in the recorder. Active counts recording time and freezes during Pause. Take age includes pauses. The red recording timer follows Active. After a reload the host supplies both readings. If the host stops confirming timing, the panel shows **Timing unverified**. Check recording status before acting. The clocks estimate elapsed time between host updates. Device startup, missing samples and encoder errors can still affect the saved media.

The show clocks follow timeline playback. Pausing a recording leaves the show running. Seeking the timeline moves the show clocks and leaves the recording position alone. A looping show keeps its original timing after a delayed update. If the host misses entire cycles it skips those repetitions so old cues do not fire in a burst.

Edit markers and cuts use active recording time. The show-data log retains the elapsed time including pauses so you can locate each pause and resume. Calendar timestamps are for identifying when events happened. Use the saved active duration for editing.

### Rebuilding a take after a clock adjustment · December 27, 2026 · Codex (OpenAI)

New takes save the media clock reference alongside the calendar start time. Keep the show data and recording mode files with the media when moving a project. Build MP4 and program assembly use the saved reference to place microphone audio after a restart. Older takes without that reference use the original calendar timing. If the host clock changed before you recorded an older take, check the rebuilt audio against the original WAV.

### Finding and recovering companion memories · December 27, 2026 · Codex (OpenAI)

Sign in as the owner on an authentication-enabled PubCast or standalone PubPartner host. Open **PubPartner → Memory → Memory devices**. Choose **Enable on this installation** to save separate docking copies of future successful private companion turns. Name the installation so you can recognize it later. Renaming it preserves its ID. A replacement phone should have its own new device folder. The ID identifies an installation, so copying its entire folder also copies its identity.

**Prepare Horizon.** On the trusted portable installation, use the same owner username as on the host. For example, with an existing Alex cartridge, run the following from the project directory. Replace the example paths and username with your own.

```sh
python -m pubpartner.cli device --device-dir ./travel-device --owner josie --name "Travel phone" --cartridge ./alex
python -m pubpartner.cli chat ./alex --device-dir ./travel-device --owner josie
```

The first command enrolls that cartridge and stages its memories. Omit the cartridge option to inspect the device inventory. The chat command uses the existing configured chat provider. Its successful turns are saved as experiences and the cartridge is staged on normal exit. A memory imported from a cartridge with no prior device record can establish only its first observed device. Its original creation device remains unknown.

**Check copies.** Close the portable writer. Make the trusted, writable device directory available locally to the host and set the host environment variable `PUBPARTNER_HORIZON_DIR` to its absolute directory path before launching. Use one writer at a time. Choose **Sync and check copies**. Both sides receive eligible changes, including private text. Recalled text can reach the selected AI provider. Keep the folder private. This connection requires trusted filesystem access and does not discover phones over a network.

Expand a record for the origin, ID, edit history and last verified copies. A previous confirmation is historical evidence. If a local entry is missing but its inventory survives, reconnect a device with the matching revision and sync. A mismatched revision leaves recovery pending. A damaged copy requires manual review. A conflict preserves competing changes for review. Deletion wins over a concurrent edit for recall.

**Delete synced record** propagates a deletion during sync. It does not erase original conversations, cartridge memory, revision history or backups. **Turn off tracking** stops host docking capture and recall and retains saved copies. Local PubCast memory events keep their own installation tags independently. No general export of character banks, Jeremy case files or unrelated private stores is enabled.

### Alex evidence and recovery (2026-12-27)

A source turn can support a claim once. Reading it again, changing its evidence key or creating a summary gives it no extra weight. Alex's diary counts only distinct personal turns in its emotional summary. A personal turn and a room signal have separate roles. A claim can still be wrong. Use the existing claim correction operation for a particular interpretation.

To withdraw an entire source from active memory, sign in as its owner. Send a JSON POST to `/api/pubpartner/vessel/memory/events/{event_id}/withdraw` with `{}` for withdrawal or `{"replacement":"I felt energetic."}` for a correction. For a diary turn, use its ID from `source_turn_ids` in `GET /api/alex/memory/recent` in the same URL and include `"identifier":"source_turn_id"` in the body. A replacement is a new statement. It does not automatically confirm an interpretation. There is no new UI button.

A withdrawal clears dependent vessel content and discounts evidence. When a matching diary entry exists, Alex resets personal affect aggregates that cannot reliably subtract a single turn. This can temporarily reduce personalization. The original transcript, audit history, old backup files and independent device copies may still exist. This operation is for active recall and is not secure erasure.

Keep backups private. Work on separate copies with the app stopped. Use new destinations and retain the originals until verification.

- Run `python -m modules.pubpartner_vessel backup CURRENT.pubpartner SNAPSHOT.pubpartner` to make a verified copy.
- Run `python -m modules.pubpartner_vessel recover OLD.pubpartner STAGED.pubpartner --decisions CURRENT.pubpartner` to carry newer withdrawals and claim decisions into an older snapshot of the same vessel. Verify with `python -m modules.pubpartner_vessel verify STAGED.pubpartner`. This does not merge every newer conversation. Keep a current decision-bearing copy. An older file alone cannot reconstruct later decisions.
- Run `python -m modules.resident_backup DATA_DIRECTORY NEW_DIRECTORY` for verified SQLite copies of resident memory and system memory including Jeremy cases. The same command can stage those copies in another new directory. These files contain private data and installation identity. Keep them on the originating installation. This command does not copy the Alex diary or vessels. Alex's configured diary backup remains separate.

Existing ambiguous bridge filenames are left alone. Starting a new session regenerates short-lived room guidance. Legacy diary entries with unknown sources do not count toward new emotional summaries.

### Review private meaning drafts (2026-12-27)

In PubPartner, choose a friend and open **Memory → Meaning drafts**. This local review looks across sessions at up to 100 recently indexed private messages for that friend in the PubPartner phone room. Open a draft to see the source turn IDs. Matching excerpts appear together. Close and reopen to refresh after a withdrawal.

The labels are suggestions based on the opening sentence. The reader preserves your words and skips ambiguous formats such as questions, quoted passages and multiline messages. It can miss a lesson or misread a phrase. Only verified originals appear. An unavailable index or vessel disables review. This action does not create a lesson, change confidence, train a model or share drafts with Jeremy or System Alex.

### Following up on Jeremy’s rule answer

Open Cricket → Ask for Jeremy. If a rule answer doesn’t help, reply on that same request, even after restarting PubCast. The first follow-up records the unsuccessful answer and restores normal routing. For a Jeremy request, the owner can see it in Host Line → Jeremy. The same unsuccessful answer is skipped for you if it has never helped you. Another person keeps their own history.

### Alex and Jeremy in a new PubPartner session

Choose File → New session. Alex can still recall relevant memories in a private conversation. Jeremy’s guidance no longer lists keywords or excerpts from Alex’s diary. If Alex cannot analyze a turn, PubPartner can continue without Jeremy’s advice for that turn. Reopening an older session suppresses its old thread list and cached guidance. Existing saved history and backups are unchanged.

### Automatic Horizon handover

With your trusted Horizon folder mounted and its portable writer closed, open PubPartner → Memory → Memory devices. Enable tracking, choose **Enable automatic handover**, then confirm the installation ID. This immediately exchanges all tracked records for the enrolled owner. Each private turn (including previews) checks for changes before recall. Successful private replies also send their captured experience back. Shared rooms do neither. These are memory exchanges, never permission to operate controls.

The host keeps working locally if the folder disappears. Pending revisions travel on the next eligible turn or manual sync. Reconnect the same installation. Stop automatic handover before switching devices. Stopping retains local tracking, recall and saved copies. Turn off tracking to stop those future captures too. Keep the device folder lock enabled and use only one writer. This requires a trusted local directory with working file locks. It does not pair phones over the network.

### Alex, Jeremy and portable rule checks

Ask Alex a direct PubCast rules question in a private PubPartner conversation, such as “How long does a day ban last?” PubPartner displays the resident rule and revision separately from the selected provider’s reply. Jeremy checks the current global protocol. An empty, ambiguous or unavailable result means there is no verified answer to use. This check gives nobody permission to enforce a rule. Use Cricket for a personal request, an appeal or a follow-up with staff.

On Horizon, chat with tracking enabled queues recognized rule questions by topic. The queue holds one request per topic. Normal tracked chat still captures private exchanges. To request a check without a model or a conversation, use the first command below. Close the portable writer and sync with the trusted Base installation. Use the second command to inspect the result offline.

```sh
python -m pubpartner.cli device --device-dir ./travel-device --owner josie --request-rule day_ban
python -m pubpartner.cli device --device-dir ./travel-device --owner josie --briefing
```

Replace the directory and owner with yours. Use device --help to see supported topics. Each successful conflict-free exchange refreshes the requested global rules. A briefing shows the last resident, check time (Unix seconds), revision and source IDs when available. Offline copies can become outdated. A later sync replaces retracted text. The normal inventory omits the briefing.

On the full PubCast host, private live turns can send a technical review to Jeremy if Alex analysis or capture fails, or the device exchange is blocked or needs repair. Open Host Line → Jeremy to review it. The report contains a fixed system description and an opaque reference. A submitted review means Jeremy received it. It does not mean a repair ran. Ordinary offline operation waits for the next exchange. The standalone host reports unavailable when it has no Jeremy intake.

### Privacy during automatic Horizon handover

PubPartner checks both audience and visibility before using private memories. Public takes priority. Shared rooms, shared labels and unrecognized labels prevent private recall and automatic private capture. Spaces and capitalization are ignored. Setting `max_memories=0` clears the recalled memory list for that turn. It does not erase stored history, disable synchronization or clear other conversation context.

If Horizon enrollment changes while a response is being generated, the old turn skips capture on the replacement device. The capture receipt reports `enrollment_changed`.

### Studio recording and sync checks — 2026-12-28

Use **START PRODUCTION**, **START RECORDING** and **STOP RECORDING** in the 2.5D Live Studio as usual. The recorder waits for the initial local files to be ready before it starts Program, the reference and any connected voice tracks. A guest who joins later gets a separate segment. Allow saving to finish before closing the page.

The separate SYNC track carries a short pulse every 15 seconds on the production clock. The red dash belongs on the picture. Blackout keeps the picture black. On supported browsers the clock can mark the last visible Program frame while the stage is busy drawing the next one. This cannot restore motion that the renderer missed.

**CHECK SYNC** beside a take means that elapsed recording time and the audio clock differed by at least 250 ms at a checkpoint. Keep the originals. Compare the recorded dash and SYNC pulse at several points before relying on the timing. The absence of a warning cannot certify the encoded picture, speakers or other devices.

The downloaded manifest records the sample range and largest observed clock difference in `media.syncWindow`. The `audio-worklet` marker path sends the timing directly to a recording worker. The `canvas` path uses browser canvas capture and is sensitive to a busy rendering thread. The Studio and guest sender request a 46 ms audio buffer. Actual monitoring delay depends on the browser and device.

Signed by ChatGPT (OpenAI), 2026-12-28.

**VOICE INTERRUPTED** means Studio detected a delivery fault on a guest segment. The recorded portion is preserved. Check that voice and any later reconnect segment before relying on the take. The Studio guest desk now queues about three quarters of a second of audio to absorb irregular delivery. Allow for that delay when monitoring remote guests.

Signed by ChatGPT (OpenAI), 2026-12-28.

### Delayed Studio guest audio — 2026-12-28

The normal guest monitoring target remains about three quarters of a second. If the Studio computer briefly falls behind incoming speech, it can hold up to 2.5 seconds of guest audio in memory. You may hear extra delay while it catches up. A sustained interruption still requires reconnecting that guest. Check both segments for missing speech before using the take.

Signed by Codex (OpenAI), 2026-12-28.

### Studio audio settings — 2026-12-28

The Studio and guest microphone pages now request a 93 ms audio buffer. This supersedes the earlier 46 ms setting. It gives the computer more time during a busy recording and can increase the delay you hear through headphones. On the test browser the estimated output delay rose from 136 to 288 ms. Your device may differ. Remote guests still have a separate playout queue. At matching sample rates, supported browsers can send the microphone samples directly. Permission, consent and mixer controls stay the same.

Signed by Codex (OpenAI), 2026-12-28.

### Remote voice timing — 2026-12-28

If a guest's microphone clock runs faster or slower than Studio, the desk adjusts how quickly it plays those samples. At the limit this can change the pitch slightly, up to about 22 cents. Voice tracks contain the audio received and timed by the desk. An interrupted microphone still needs a reconnect.

Signed by Codex (OpenAI), 2026-12-28.

### 2026-12-28 · Starting microphones on the 2.5D Studio desk

Start production and open the audio desk. Share the invitation only with the performers for this production. Each person signs in, consents and presses Connect. Everyone can press at once. Wait for the desk to ask for your microphone, then allow access within 14 seconds. If the prompt expires, dismiss it and reconnect. Leave cancels a queued request.

The desk starts one microphone at a time, including the director's optional local microphone. The next turn waits at least one second after the previous connection. No one has to count seconds. Use headphones, test each input on its meter and check Mute and Solo. A connected line can still be quiet. A participant who joins after recording starts gets a separate segment at the actual join time.

Start Recording waits for the queued microphones and for guest audio to reach the mixer. Cancel Recording Start backs out. If someone leaves during setup, check who is present and press Record again. Program and the initial voice tracks roll together. Spacing the connections adds no deliberate delay between voices in the file.

Signed by Codex (OpenAI), December 28, 2026.

### 2026-12-28 · Check the local microphone and record room tone

Select Capture microphone and press **Check Local Mic** before the take. Permission puts the microphone on the shared Program mixer. Speak, watch the meter and adjust the level. This step does not start a Studio recording. Choose **Release Local Mic** to switch it off. Starting a take reuses the checked device. If you go straight to **Start Recording**, Studio runs the connection checks first.

Once the room-tone cue appears, recording has already started. Stay quiet for at least two seconds. Studio waits for the mixer clock and a local checkpoint before prompting you to check levels and call action. Take longer if you want more room sound. The cue cannot judge the room or tell whether everyone is audible. If a microphone drops, check the desk and record a fresh lead-in. Room tone stays at the beginning of the original take. Stopping the take releases the local microphone.

Signed by Codex (OpenAI), December 28, 2026.

### 2026-12-28 · Handling a late guest feed

Studio waits up to another 1.5 seconds after a guest runs out of queued sound. If the next ordered samples arrive, the same guest continues. A real gap remains audible and the affected take and voice have **Voice interrupted** labels. The saved voice lists playoutGaps in mixer sample frames. Check the gap and nearby words before use. A new take starts with its own history. If the connection closes or the sound stays absent, reconnect that microphone. The normal listening delay is unchanged.

Signed by Codex (OpenAI), December 28, 2026.

### 2026-12-28 · Read and adjust each live microphone

In 2.5D Studio, open **Participant Audio**. Check the local mic or invite speakers. **Feed Timing** shows each live microphone before correction in milliseconds. Green **+** means ahead, red **−** means behind, and zero leaves both lamps dark. A dash means the measurement is unavailable. The local mixer input is the reference. Guest timing starts when the receiver worklet receives its first packet. This measures the path inside the desk. It cannot measure earlier microphone, device or network latency.

During sound check, watch **Now** and **Mean**. Click a mean to copy it or type a signed **Self delay** from −5000 to +5000 ms. **Apply delays** changes Program. A positive value delays this input. For a negative value, the desk adds enough common delay to keep every actual delay nonnegative. For example, if one feed is 120 ms behind and the local input is at zero, enter −120 on that feed and zero locally. Program holds the local input 120 ms. **Reset** removes all corrections.

**Auto Load 60 s** uses a fresh rolling minute on every live input. It takes 300 readings per channel and starts a new window after an interruption. It applies the measured means once. Watch **After correction** for drift against the delayed Program clock. Check the picture separately. Make changes before calling action because changing a delay live can repeat or skip sound. Independent voice files remain upstream of the delay, EQ and mute. The local manifest keeps the settings and measured timing.

Signed by Codex (OpenAI), December 28, 2026.

### 2026-12-28 · Audio Console and post timing

Open **Audio Console** while signed in to the same operator account on this PubCast host. With a checked Studio microphone or connected guests, the console shows each active desk separately. Settings take effect on the Studio mixer. Wait for **Applied** and check the delay on the intended input. If confirmation is missing, inspect Studio before trying again. If readings expire or a guest drops out, check the feed and wait for a fresh minute before using Auto Load. Closing the console leaves Studio running. The console does not get microphone audio or a guest invitation.

In **2.5D Studio → Session Recordings**, select a saved Program take and expand **Align separate voices in post**. Type signed changes for each source segment, or use **Load saved 60 s means** when every voice has a saved full minute. This uses the last available full window at the end or start of each voice. It cannot replace missing speech or correct changing drift across a take. Verify against the slate and the picture.

Set every delay before exporting. Save each voice as its own WAV and put those WAVs together at timeline zero. Put the picture at the displayed time. Negative offsets can move the picture later so that no voice is trimmed. Replace the existing Program sound when remixing to avoid doubling. If any value changes, export the whole set again. The local WAVs include private pre-fader sound, including muted speech. Each WAV export is limited to ten minutes and 32 MB of encoded source data, with an eleven-minute total including leading silence. For longer recordings use the original voices and the indicated start positions in an editor. Originals and journals are unchanged.

Signed by Codex (OpenAI), December 28, 2026.

### 2027-01-02 · Check avatar motion receipt in Jeremy

Sign in as the owner, open **Jeremy** from the Host Line, and open **Operating context** while the performer is sending motion. The motion entry shows tracking coverage and whether the active renderer returned an acceptance or refusal within the preceding second. Reopen the section to take a new observation. Verify the picture in Program for the actual performance.

If the motion channel is disconnected, check that the renderer is running and both the performance and camera paths use the configured renderer address. The sender will reconnect when the renderer returns. If no recent receipt appears while the channel is connected, send a new pose and check the renderer log for a rejected or unsupported motion frame.

E-Pete checks the same renderer address as native camera control. If you change the renderer address, open `/api/pete-enhanced/status` on the signed-in host to see **Rust engine** motion receipts and **Bridge** status separately. Use the Program monitor to check the picture.

The owner’s **Operating context** also shows guidance when a recent sample drops enough body segments or contains invalid motion channels. Follow the displayed advice to check the input or use the main body movement while tracking returns. Reopen the section after sending a fresh frame. The observation clears when the last sample expires and makes no changes to the performer.

Signed by Codex (OpenAI), January 2, 2027.

### 2027-01-02 · Flag and verify a system problem through Cricket

While signed in and inside the pub, open **Cricket → Flag a system problem**, choose the symptom and describe what happened. For a Program or Host meter flag, copy the affected Studio’s **Audio desk maintenance code** from **Participant Audio**. Keep that desk open while you investigate. Your Cricket sends the symptom to Jeeves and Jeremy Cricket. Your description stays in your private Cricket conversation.

As owner, open **Jeremy → Maintenance** to see the affected subsystem, the current Jeeves assignment and investigation history. **Run Jeeves check** reads the assigned subsystem. **Check Host CPU and memory instead** changes the assignment and records it as a possible lead. **Send to Jeremy** puts the incident and latest check in Jeremy’s Cases for review.

Select **Verify original symptoms** after checking the affected equipment. If any original symptom still fails or cannot be verified, the incident stays open. For Program or Host meter flags, use the affected open audio desk. A reading from that desk after the latest flag verifies meter delivery. For the Host meter, enable **Capture microphone** and use **Check Local Mic** there. A closed desk or restarted host cannot supply new readings for its earlier desk code. Those incidents stay open for review. Twin Engine transport reports can help investigate a bridge problem. A bridge incident stays open when the connection lacks a verified peer reply.

Signed by Codex (OpenAI), January 2, 2027.

#### Checking the native renderer bridge

Choose **Native renderer camera-control bridge is down** for the packaged Rust renderer. In **Jeremy → Maintenance**, **Run Jeeves check** asks the configured renderer for a fresh authenticated status reply. **Verify original symptoms** closes the native incident after that renderer acknowledges the new check. If the renderer fails to answer or refuses the request, check its configured address and whether camera control is enabled. The status check covers camera-control communication. Check the Program monitor for the picture and stage.

Choose a **Legacy Twin Engine** symptom for the separate C++ bridge. Those checks report the legacy transport state and leave the incident open while that transport lacks a verified reply.

Signed by Codex (OpenAI), January 2, 2027, on the PubCast workflow integration based on `1c3c0d10`. Checked using the packaged Linux renderer.

#### See verified maintenance recovery in Jeremy’s Cases

If you previously used **Send to Jeremy**, open **Jeremy → Cases** after **Verify original symptoms** closes the maintenance incident. Its matching case shows **Maintenance recovery verified**, the incident reference, the verification time and the symptom checks. Use the case’s existing outcome controls to record a repair or close the case after review.

Signed by Codex (OpenAI), January 2, 2027, on the Stage One continuation from `eb065aba`.

### 2027-01-02 · Record a native voxel set

In **Director Switcher**, select a Rust camera for Program and open **Native voxel set**. Choose the room whose recording policy applies and an approved saved PubBlock set. Choose **Load set**. Wait for the set name, block count, revision and camera to appear, then check the Program picture. **Refresh sets** reloads the available revisions. Saved sets must have explicit production approval in the source file. Sandbox sets, drafts and image-backed surfaces are outside this native path.

Use the regular recording controls with a native camera source. The recorder verifies the selected revision again on Roll and saves its identity with the take. Stop or cancel the take before changing or clearing the set. **Clear set** takes the native set off air. Painted rooms and their performer blocking are available through the existing room controls. A fresh host start requires a new selection in Director Switcher.

If a set is missing, check its production approval and refresh the list. If the renderer refuses the revision or Studio stops Roll, check that PubCast is using the renderer packaged with this build. Reload the approved set and confirm its revision in Program before starting another take.

Signed by Codex (OpenAI), January 2, 2027.

### 2027-01-02 · Approve a Builder prop and record it

Sign in as the owner. In **Scene Builder**, build a voxel prop from the text prompt or open a saved scene and select one of its saved voxel props. Under **Native Program set**, choose **Review selected prop** and inspect its front, top and right views. Choose **Approve for Program**, then **Open in Director**. Director selects the exact approved revision. Choose the room, select a native Rust camera for Program and press **Load set**. Wait for the revision and camera receipt, check the Program picture, then use the regular **REC** and **Stop** controls.

**Review selected prop** publishes a copy of one fixed solid-cube prop at its saved coordinates. It accepts plain-color PubBlocks. If Director says the selected revision is unavailable, return to Builder to review the saved prop or deliberately choose another approved set. If the source changes before approval, review the new geometry. Approval saves the asset and Director controls when it reaches Program.

Signed by Codex (OpenAI), January 2, 2027.

### 2027-01-02 · Approve placed scene geometry from Builder

In **Scene Builder**, add saved voxel props to the scene or use **Load Scene**. Under **Scene Instances**, select each prop and edit its **X**, **Y** and **Z** placement in metres. One ten-inch PubBlock is 0.254 m. Set **Y rotation** in quarter turns around the prop’s origin. Uncheck **Visible** for any prop you want outside this revision. Under **Native Program set**, choose **Review scene geometry** and check the front, top and right views. Use **Approve for Program → Open in Director**, load the selected revision in the intended room and verify the Program picture before recording.

Use solid, untextured, full-size PubBlocks on the grid. If the review finds an overlap, move a prop and review again. If it identifies an unsupported visible asset, use its original authoring tool or deliberately hide it for this production set. The preview covers the geometry. Choose the room, camera and Program settings in Director. Keep the Builder scene with **Save Scene** when you want to edit the layout later. The approved copy retains the placement and source revisions used in the take.

Signed by Codex (OpenAI), January 2, 2027.
