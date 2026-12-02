# Decision record, 2026-12-01: chat into the VDI, and the Nov 22 memory path

Written for anyone who opens this cold. Two decisions, both made by Josie on 2026-12-01 in the same conversation.
Search the code for the IDs below to find every place each one touches.

- `DECISION-2026-12-01-VDI-CHAT`
- `DECISION-2026-12-01-NOV22-MEMORY`

Branch `claude/vdi-chat-and-memory-decision-2026-12-01`. Commits: `ffe5452` (memory note, comments only), `0fcdaba` (chat into the VDI),
`184b4a9` (VDI notes, comments only), then this record. Nothing pushed to `main`; nothing deleted.

## Her words (exact)

- "I want you to make a note in the setup about the situation, and I want you to go ahead and follow through with your suggestions. Just make sure within the program to make special note of this particular moment and this decision, so we can explore other avenues if there are other problems, because it'll come back to this choice."
- "make a written note in the notes for this part of the program, like within the program, somewhere in the code. So when you go through the code looking for a problem later, you'll see this decision, and if there's a problem in this area, that'll be a flag and a clue."
- "Obviously, I shouldn't have to say this, but make sure to make the note somewhere where it's not going to interfere with the code and the function and make things fuck up because you added a note to help us solve things if things fuck up."
- "Well, wire in VDI, Jesus. We have it, let's make it useful. Or at least test it enough practically to find out if it's not useful."

How the notes were kept from touching the code: each note is a comment block, committed on its own, and I compared the syntax tree of every
edited file before and after (Python's `ast`); they were identical. The check script is `handoffs/decisions/ast_same.py` (eight lines: parse the file at a
git revision and the file now, compare `ast.dump`; run it as `python -I handoffs\decisions\ast_same.py <file> HEAD`).

---

## Decision 1: chat as one extra input to the installed VDI (`DECISION-2026-12-01-VDI-CHAT`)

### What the two VDIs are (I got this wrong earlier in the conversation and corrected it)

Both measure the **audience's state** and turn it into one of four voice modes (content_clear, mixed, voice_dominant, identity). Neither measures who is dominating a conversation.

- **Installed** (`modules/evo/vdi_engine.py`, "Viewer Dynamics Index"): reads faces, room audio (silence, laughter, murmur, applause), topic weight, and the performer. Smooths over five readings. Mode lines at 0.30, 0.55, 0.80.
- **Parked** (parts-assembly `modules/vdi_engine.py`, "Voice Dominance Index", now `modules/vdi_chat_engine.py`): reads chat speed, word length, sentiment, reactions (35%), bond strength from session history (40%), content complexity (25%). Mode lines at 0.35, 0.60, 0.80.

### Options and what each costs

1. **Leave the chat engine parked.** For: touches nothing running. Against: the installed VDI never hears chat, and the bond idea stays unused.
2. **Replace the installed VDI with the chat one.** For: one engine built around the bond idea. Against: loses the face, audio and performer inputs and the smoothing; the two draw mode lines in different places.
3. **Add chat as an extra input to the installed VDI. CHOSEN** (her "go ahead and follow through with your suggestions"). For: keeps everything, adds the one input it lacks. Against: edits a running part; how much chat counts is a design call.

### What was built (all in `0fcdaba`)

- `modules/vdi_chat_engine.py`: the parked file, **byte-identical**. Source: parts-assembly commit `7e5b6d0` (2026-11-29), `modules/vdi_engine.py`, git blob `6e13c184d2b816afee25d0847672a6b30d930a43`. A test pins that hash.
- `modules/vdi_chat_input.py`: hands people's chat lines to it. Reads people only (the host passes the bots to `skip_user`). Returns nothing when nobody has chatted in the last minute. Counts recent chatters itself. Never breaks chat.
- `modules/evo/vdi_engine.py`: `VDISignals.chat_score`, `VDIReport.chat_score` and `chat_weight`, `VDIEngine(chat_weight=...)`. A chat share of the raw score is blended in before smoothing. No chat score, or weight 0, gives exactly the old numbers (test: 0.3605 for default signals, worked out by hand).
- `modules/evo/evo_integration.py`: `attach_chat_input`; `tick()` passes the chat score; `get_current_state()` shows `chat_vdi`. `inject_signals()` is deliberately untouched: a manual injection means exactly what was injected.
- `main.py`: the chat callback is wrapped after PEQ's; the input is attached when EVO starts.
- Status: `/api/evo/status` shows `chat_vdi` (decision ID, people heard, recent chatters, last chat VDI and its parts).

### Switches and numbers that are Claude's picks, not hers

- **Weight 0.20** is Claude's pick (it equals the installed engine's "session/context" share, so chat cannot dominate). Change it with `$env:PUBCAST_VDI_CHAT_WEIGHT = "0.35"` (0 to 1; anything else falls back to 0.20 with a warning).
- Off completely: `$env:PUBCAST_VDI_CHAT = "off"`.
- The chat engine's own "unknown audience" bond strength (0.2) is used because PubCast gives it no session history; I registered no invented history (it would have said "known brand-new audience", about 0.05).

### What I found when I tested it (this is the part to read if the VDI looks wrong)

1. **Nothing in the live host drives the installed VDI.** `EVOOrchestrator.tick()` and `inject_signals()` are called only by tests (checked by search over `main.py` and `modules/`). So the VDI produces nothing live today, with or without chat. Prosody and the Switchblade use the VDI only inside `tick(text)`, which the host never calls. E-Pete is the one live reader: its status check reads `vdi_score` and `identity_moment` from the orchestrator's current state (`modules/evo/epete.py`, about line 503). With no tick it always sees the defaults (0.5, no identity moment), so a live driver would change what E-Pete sees.
2. **At weight 0.20 with no cameras or mics, chat does not change the mode.** Simulated rooms (fake clock, real engines; script `handoffs/decisions/vdi_chat_room_simulation.py`, reproducible):

   | Room | Chat VDI, last minute | Installed VDI with chat at 0.20 | Mode |
   | --- | --- | --- | --- |
   | No chat at all | n/a | 0.3605 | mixed |
   | Quiet, 3 people, calm, 2 a minute | 0.266 | 0.342 | mixed |
   | Thoughtful, 3 people, long lines, 1 a minute | 0.270 | 0.342 | mixed |
   | Lively, 4 people, excited, 20 a minute | 0.389 | 0.366 | mixed |
   | Heated, 6 people, negative, 40 a minute | 0.391 | 0.367 | mixed |
   | Packed, 50 people, excited, 150 a minute | 0.491 | 0.386 | mixed |

   The chat score itself responds to the room (0.27 quiet, 0.39 lively, 0.49 packed). Blended at 0.20 the installed VDI moves only between about 0.34 and 0.39 and stays "mixed" in every room.
3. **Even with chat alone deciding (weight 1.0) the mode stays "mixed"** in the lively and packed rooms (0.389 and 0.490). The cause is bond strength: it is 40% of the chat VDI and stuck at 0.2, so the chat VDI can reach 0.57 at most and never gets to voice_dominant or identity.
4. **Heated and excited rooms read the same** (0.391 against 0.389). The engine measures arousal, and the donor's design counts strong positive and strong negative alike. That is its design, not a bug, but it means the VDI cannot tell a happy room from an angry one.
5. The chat engine's sentiment is a short English word list; its full-arousal speed is 120 messages a minute, so small rooms read low.
6. The donor's "0 active users while 5 chatted": reproduced. Active users counts only people given a session record (`update_session`); chat alone leaves it 0. The math is fine and the hookup was missing. `recent_chatters` in the status is my own count; the engine's count stays 0 until session records exist.

**Plain reading: wired and switchable, tested, and not yet useful.** It becomes useful only when (a) something drives the VDI and (b) bond strength has real history.

### Other avenues (not taken yet; each is hers to choose)

- **Give bond strength real history.** The engine already has the door (`ChatVDIInput.engine.update_session(...)`, fields: prior sessions, minutes watched, voluntary returns). PubCast does not track those across visits. PubPartner keeps per-person session files (`sessions/<user>/<session>.json`, from memory item C), which could supply a session count. Whether a person's sessions with their companion count as "bond with the show" is her design call, so I did not wire it. This is the lever the test points at.
- **Drive the VDI from the host** (for example a short timer that feeds chat-only signals to `inject_signals`). It would make `/api/evo/status` show a live reading, but at today's numbers the reading is always "mixed". It also writes the EVO semantic state from mostly neutral defaults, and it would change what E-Pete reads (including `identity_moment`), so it is a live-behavior change, not a display. Not done.
- **Connect speech to `tick(text)`** so prosody, E-Pete and the Switchblade actually use the mode. Larger job; the speech route today takes a person's own speed setting (0.7 to 1.5), which the VDI should not override without her say.
- **More weight for chat when no sensors are attached.** The test says this alone does not help (weight 1.0 still reads "mixed").
- **Go back to option 1 or 2.** To undo: `$env:PUBCAST_VDI_CHAT = "off"` is the quick switch; `git revert 184b4a9 0fcdaba` removes the code and its notes (the memory note `ffe5452` is separate and can stay).

My recommendation (mine; she decides): bond history first, since it is the one change the numbers say matters; then a host driver; speech last.

### Tested and not tested

Tested: 20 new tests (`tests/test_vdi_chat_input.py`), including a byte-for-byte hash of the parked file, the hand-worked 0.3605 and 0.4684, bots skipped, a failing VDI never breaking chat, a quiet room not pulling the score, and three real host boots (on, off, weight) each in its own process with a temporary data folder. 157 passed and 1 skipped (`llama-cpp-python` not installed, the same skip as before) across the VDI, EVO, PEQ, affect and host suites. The room simulation above.
Not tested: a real camera or microphone feeding the VDI; anything with the live speech path; a real room of people.

### One more thing found

Booting the host (`TestClient(main.app)`) on the repository's own data folder **rewrites the tracked Alex vessel file** `data/pubpartner/vessels/alex.pubpartner`. I saw it twice today and restored it with `git checkout`; the blob is back to `96fa66a728d07d5ff43b0d3d7fc17a466765cec1`. This is very likely the cause of the whole-suite pollution noted on 2026-12-01 (the code that does the rewrite is not located). The new host tests avoid it by using a temporary data folder.

---

## Decision 2: the Nov 22 memory path (`DECISION-2026-12-01-NOV22-MEMORY`)

This is PARTS item 23 (the PubPartner Nov 22 commits), which my Nov 30 ledger (`handoffs/PARTS_FINISH_2026-11-30.md`, "Waiting on her", item 5) listed as an open choice.

**Correction to that ledger:** the parts list (parts-assembly `PARTS.md`, item 23) already says, from Nov 27 and Nov 29, that both Nov 22 commits (Beyond-October `6cba39b` and `7fd1fea`) were already inside December's `pubpartner` branch (`da0f2a9`), that main-assembly used that branch as its base (`be3f305`), and that item 23 was moved to the archive. So it was not really waiting on her. The earlier ledger was out of date. I left that ledger as written and put a correction under it.

Options:
1. **Keep what is installed and keep item 23 archived. CHOSEN.** For: one memory path; the stepping stones, one-program-per-folder lock, torn-row repair and per-user folders are built on it and tested. Against: if the Nov 22 version had something she specifically wanted that the base lacks, it stays out. I cannot see it from here.
2. **Install the Nov 22 path beside or instead.** For: would restore that something. Against: two paths for one cartridge's memories; everything built since sits on the installed path.

**Not verified:** the two Nov 22 commits are not in this clone, so I did not compare their content line by line with `modules/pubpartner_core.py`. The only evidence is the parts list and the `be3f305` commit message.

**Where to look if cartridge memories go wrong** (missing, duplicated, or shown to anyone but the creator): `PubPartnerSpine._owned_cartridge_memories` in `modules/pubpartner_core.py` (the note block sits right above it), and `modules/pubpartner_cartridge_context.py` (its docstring explains why a second, weaker-checked memory path was left out).
If she remembers something specific from Nov 22 she wants: name it, and the archive copy is in Parts-Live-Archive under `pubpartner/from-parts-assembly/patches/pubpartner-nov22-onto-eq/`.
