# Session handoff: December 7 to 9, 2026 (Claude Opus 5.5, Anthropic)

Written for whoever picks this up next, human or AI. Throughout, "checked" means run through a real path; "not checked" means it was not run.

Session: https://claude.ai/code/session_013UWB22w8stJSmbkG6N15zk

## Josie's instruction that closed the session (quoted exactly)

"I wnt you to  troubleshoot and sebug everything you have produces today and weite a full handoff and push what you feel is ready for integration into maon assembly and what is t there yet to parts assembly"

Then: "I give you permission to make changes to the December repo."

## Where everything went

| Work | Branch (tip) | Went to | Why |
|---|---|---|---|
| Cricket Network (Dec 4 session, Claude Sonnet 5.5): private Cricket line, positions, warnings, freeze, waiting room, day ban, mutes, chat ban | `claude/cricket-network-2026-12-04` (5eafa795) | main-assembly | Its manual entries were already on main-assembly although the code was not, so the manual described features main-assembly lacked. Its tests pass on the merged tree. |
| Cricket desk fixes and manual answers (Dec 7 to 8) | `claude/cricket-desk-fixes-2026-12-07` (9b8a649c) | main-assembly | Built on the Cricket Network. Tests pass. |
| Gemma 4 E2B Q4 as the default local model (Dec 8) | `claude/gemma-default-2026-12-08` (3988a524) | main-assembly | Josie's decision ("yes, let's do that for now"). Checked end to end on Dec 8 with a real Gemma reply. Nothing under it has changed on main-assembly since. |
| Nudge Connector Bridge (Dec 8) | `claude/nudge-connector-bridge-2026-12-08` (1d500f11) | main-assembly | Checked end to end with a real MCP client, a real server and a real browser page. Three bugs were found and fixed while integrating (below). |
| Manual entries (Dec 7 to 8) | `claude/user-manual-2026-12-08` (338049fe) | main-assembly | Follows the code above. |
| Studio webcam desk framing (Dec 9) | `claude/studio-desk-framing-2026-12-09` (dae9cf1c) | parts-assembly, `patches/studio-webcam-desk-framing/`, PARTS.md item 25 | Built on Codex's webcam branch (fdbe6d19), which is not in main-assembly. That feature still has the head-bow and sideways-arm problems the take found. |

The merge into main-assembly was done on `claude/integration-2026-12-09` and moved main-assembly forward to it, with no force push.

## Bugs found and fixed while integrating (December 9)

1. **A muted or chat-banned walker who used the say box was disconnected.**
   - In a room with its own chat, `hub.post_chat_message` raised its refusal as an error, and the walker socket loop treated that as fatal.
   - In a room without its own chat, the words went out to everyone anyway.
   - Now the say box asks `hub.chat_refusal()` first and answers "refused" with the chat's own reason, and the link stays up.
2. **Muting someone for yourself didn't reach the walking page.** Their speech bubbles and room-talk lines still arrived. Now walkers get only lines from people they haven't muted, in both kinds of room. System lines still go to everyone.
3. **Revoking an AI left it walking.**
   - Taking an AI off the guest list stopped its key, but an AI already connected stayed until its sign-in expired, up to 24 hours by default.
   - Revoke now closes its open links and tells it why.
   - A bridge hello from a revoked guest is refused.
4. **The Cricket couldn't answer some manual entries.** Entries written as plain paragraphs, such as Avatar Foundry, voxel props, Rigify and PubPartner's data folder, were skipped, so those questions went to a person. Such a section's first paragraph is now treated as how to get there, and the rest as how to use it.

5. **Positions tests depended on each other.** Three tests in `tests/test_positions_live.py` (from the Cricket branch) failed whenever the whole file ran on its one shared server, though each passed alone. The causes were a leftover open session name, a leftover walker id, and warnings left on a reused person. Each test now uses its own names and closes its walkers. No product code changed.

Bugs 1 to 3 appeared only when the bridge (built on main-assembly) met the Cricket rules (built on the Dec 4 branch). The new live test `test_the_say_box_obeys_mutes_and_chat_bans_and_revoking_ends_a_connected_ai` fails on the code before the fix (the muted line reached Josie's page) and passes after.

## Merge conflicts and how they were settled

- **main.py, slate router:** main-assembly added the Director's PA intercom next to the slate router. The Cricket branch keeps the slate router on `application.state` so the Cricket can decide who may open slates. Both were kept.
- **main.py, routers after the doors:** both the bridge router and the Cricket line router were kept.
- **static/world_walk_live.js:** the event list is the union of both: "cricket_changed", "said" and "say_result".

## Tests on the merged tree

Linux, Python 3.11, Chromium, two processor cores. Everything was run on the integration branch, then the failures were run again on untouched main-assembly.

- **Plain tests (298 files):**
  - 3,225 passed and 8 failed, all 8 on untouched main-assembly too:
    - `test_2i_format_matrix`: m4a, mp4 and mov (the codecs this machine lacks).
    - Two `test_camera_fixes_2026_11_21` tests.
    - Three recording browser tests. All three stop with the recorder's "Local saving cannot keep up" on this slow machine.
- **Browser and live-server tests touching this work (21 files):** 152 passed, 3 failed, 1 skipped. The 3 failures were the positions tests above (bug 5), and they failed on the Cricket branch before merging too. After the fix, all 14 positions tests pass.
- **All other browser and live-server tests (51 files):** 510 passed, 4 failed, 3 skipped.
  - Three of the four fail on untouched main-assembly too: Chromium's sandbox on this machine, a participant-audio mix, and a capture-tab fence.
  - The fourth, `test_renderer_crash_recovers_independent_voice_and_program_without_overwriting`, is flaky. It passed once and failed once on the integration branch, and failed once then passed twice on untouched main-assembly.
- **Gemma, through the real launcher on the merged tree:** `run_smollm.py --model gemma4-e2b`, then a real sign-in and `/api/pubpartner/turns`. Alex answered in 57 seconds: "Hey, I'm doing well. How about you? What's on your mind?"
- **After merging the newest main-assembly (63f1fc7b, its recording safety work):** the integrity, bridge, Cricket, positions, two-player, walker host, model, local-model route, recording safety and speech suites ran again. 279 passed, 1 skipped.
- **Also fixed while checking:** the launcher's description still said SmolLM2 was the default local model.

## Still open: Josie's decisions

- **PubPartner and the bridge (her question of Dec 8):** three ways were offered, with two connections side by side recommended. No decision yet. Also missing:
  - The bridge doesn't read cartridges.
  - Visits aren't saved back to the guest's memory card.
  - The room doesn't show which company's AI is listening.
- **The "Choosing and switching your AI" manual section:** waiting on her answer. Should PubCast get one AI menu for the whole cast with optional per-character overrides, or a separate choice for each character?
- **Alex page with Gemma:** on a two-core machine, the page's moving preview slowed Gemma past PubCast's 3-minute limit. The suggestion was to pause the preview while Alex thinks. Not decided.
- **Mute rule:** she said "If any user wants to mute somebody except the host, they're allowed." It hasn't been asked whether that means nobody can mute the host even for themselves. The current code lets anyone mute anyone for themselves.
- **Studio webcam:** whether to fix the head bow (aim the neck at the ears, not the nose) and the sideways arms (turn directions into the performer's own body frame). Each would be its own commit.

## Not checked

- Windows, Claude Desktop itself, Codex, the Gemini command line, ChatGPT's tunnel, a real phone, a physical webcam.
- The Alex page with Gemma on her laptop.

## Where to look

- Bridge design and use:
  - `handoffs/NUDGE_CONNECTOR_BRIDGE_2026-12-08.md`
  - USER_MANUAL.md "Inviting an AI into PubCast" and "Talking in a room"
- Cricket:
  - `handoffs/CRICKET_PLAN_2026-12-04.md`
  - `handoffs/transcripts/2026-12-07_CRICKET_DESK_FIXES.md`
- Gemma and the manual: `handoffs/transcripts/2026-12-08_MANUAL_GEMMA_BRIDGE.md`
- This closing session: `handoffs/transcripts/2026-12-09_INTEGRATION.md`
- Webcam desk framing:
  - parts-assembly `patches/studio-webcam-desk-framing/README.md`
  - Inside its second patch: `handoffs/STUDIO_DESK_FRAMING_2026-12-09.md`

## Next step

Ask Josie the open questions above, starting with the AI-menu question, because the "switching your AI" manual section and the AI menu build wait on it.
