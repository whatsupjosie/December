# Pub World for more than one person: doors, knocking, Jeremy's host line, players seeing each other

Branch `claude/two-player-world-2026-11-30`, cut from main-assembly `dc84a53`. Written for a cold reader: what Josie
asked for (her words quoted), what was built, what was verified, and what is not done.

## What Josie asked for

- 2026-11-30: "How do we make this a two-player game? Make it so I can be the girl, and you can be the dog ... someone
  can log in and join in, pick an avatar, make an avatar, bring an avatar. Or I can assign an avatar."
- On access: "by default, the rooms should be locked. You know, and you need an invite from the host or owner to come
  in. You know, and you can have it so people can knock ... maybe that wouldn't show up in chat, but maybe the host
  would get a system message saying, so-and-so is at the door requesting to enter. Shall we let them in? And you can
  say yes or no. And then, if you put on straight up, like, do not disturb or private party ... you won't hear the
  knocking, you won't get outside messages." An open house is allowed if the owner wants it. Per room: she chose
  "Owner picks per room". "Neighbors" = whoever comes knocking.
- Scope: she chose "My PubCast first": access works for everyone signed in to her PubCast; a shared directory between
  PubCast installs (the "town square" between servers, profiles, crews, play dates) is a later, separate build.
- Where knocks are announced: "Jeremy on some level will announce to you in the official pubcast background chat,
  you know, the one that guests and actors and even the crew might not see ... saying just like, I'd like to speak
  with you."
- She asked whether there is a more standard protocol. I compared VRChat's statuses (Join Me / Ask Me / Do Not
  Disturb) and Zoom's waiting room (Admit / Admit All, host-only notification) and proposed four changes: the knock in
  both places (Jeremy's line with buttons, and a pop-up card), "Let everyone in", "No, with a note", and knockers waiting
  in the waiting room with Sir Purfluous. She answered "Continue."

## What was built (exact paths)

| Path | What |
|---|---|
| `modules/pubworld_doors.py` (new) | The rules. The way in (`_place`) is `knock` (default), `dnd` or `open`; each room follows it (`place`, default) or has its own mode and invited list. Hosts (moderator and up) are always in. Knocks live two minutes; after each No the visitor waits 1, 2, 4 ... at most 15 minutes. Do-not-disturb and "no host connected" give the same answer ("nobody is answering"), and from outside a do-not-disturb door looks like any closed door, so a private party is never revealed. A No may carry a note of up to 200 characters for the visitor only. Invites persist in `data/pubworld/doors.json`; a knock's admission lasts until restart. Routes under `/api/pubworld/doors`: GET, `answer`, `answer-all`, `invite` (moderator+), `mode`, `arrival` (admin/owner). |
| `modules/pubworld_private.py` | Roles and display names of proven walkers; avatar id, direction, moving and a companion (`pet`) in presence; `update_move` for quick moves; `public()` is all other players may learn (never fps, triangles, round trip or host notes); `neighbours()` = same room and view, fresh within 15 s. |
| `modules/chat_rooms.py` | New room `hostline` ("Host Line", tier secure, minimum role `mod`): guests, crew (actors) and security cannot open it. |
| `modules/hub.py` | `post_system_message()`: a Jeremy line kept in the room log, marked `system`, never sent to the AI chat callback. |
| `main.py` | Walker socket: proven walkers get their doors; `peer` / `peers` / `peer_left` relayed only between people allowed in that room and picture; `player_move` (burst of 10, then 25 a second); `knock`; `ask_host` ("I'd like to speak with you", once a minute); Jeremy posts every knock with Let them in / No buttons and every outcome on the host line; `/host-line` page route. Also fixed a pre-existing crash: `_walker_banned` used `governance` when no ban store was running (failed on `dc84a53` too). |
| `static/world_walk_live.js` | Passes the new events to the page as `pubcast:world`; `knock()`, `move()`, `askHost()`. |
| `static/world_walk.html` | Other players drawn in their own library avatars (a person at their character's height, the Husky at 36 in), gliding between updates, with name tags; companions drawn too. The waiting room for visitors outside the way in, with Sir Purfluous's own lines read as written from `data/bots/sir_purfluous_waiting_room.json` (arrival, pending, approved, denied), Knock and Ask to speak with the host. Room doors ask before you walk in. Host knock cards: Yes / No / No with a note, Let everyone in (two or more waiting), "would like to speak with you" cards. Host door panel: door, mode, invited list, where visitors arrive, a link to the host line. Visitors start where visitors arrive (Monument Entrance), never in the owner's dressing room. |
| `static/world_chat_widget.js`, `static/world_chat.css` | The chat widget opens any room named by `data-room` (default still `world`); Jeremy's lines are set apart and carry the hosts' buttons (they post only to `/api/pubworld/doors/answer` or `answer-all`; the server checks the role again). |
| `static/host_line.html` (new) | The Host Line page. |

## Verified (on the real host: `uvicorn main:app`, auth enforced, real sockets, real HTTP, real Chromium)

- `tests/test_pubworld_doors.py` (13): the rules.
- `tests/test_two_player_world.py` (8): knock, yes, see each other walk, peer_left on another picture and on close;
  No then waiting longer; do not disturb never heard; invites; open house saved on disk; a leaving visitor takes their
  knock; a host page opened later sees waiting knocks; Jeremy's line text and buttons, nobody below moderator can read
  it, a note reaches only the visitor and is never posted; "would like to speak with you"; Let everyone in; Purfluous
  lines; two browsers (Josie as the Walking girl, a visitor as the Husky, each drawn in the other's page); the Host
  Line page's button lets a visitor in and the waiting room lifts.
- Older tests brought up to the new protocol (each change commented in the test): `tests/test_host_control_end_to_end.py`
  (the walker helper expects the doors greeting; guest browser tests are invited first; the owner joins the visitor's
  picture before driving), `tests/world_chat_integration/test_pubworld_socket_authority.py` (doors greeting),
  `tests/world_chat_integration/test_world_room.py` (the widget's room is now a parameter).
- Regression set: 301 + 11 passed (world chat integration, walker browser tests, host control, avatar library,
  websockets, routing, slate launcher, saves).
- Screenshots: `handoffs/two_player_2026-11-30/` (visitor at the door, Josie hears the knock, each sees the other,
  Jeremy on the host line).

## Whole suite (2026-12-01)

Every test file under `tests/` was run (six chunks in parallel; `tests/primp_chromium` skipped because it needs the
pytest-playwright plugin, which breaks the asyncio tests here and was uninstalled). Results:

- Failing on this branch AND on `dc84a53` before it (not caused by this work, left alone):
  `test_capture_engine_safety::test_a_paused_stretch_is_not_in_a_live_cameras_file` (the camera pause rebuild that is
  waiting on Josie's decision), `test_admitted_guest_recording_browser::test_independently_admitted_guests_mix_record_reconnect_and_export`,
  `test_studio_pete_speech::test_pete_speaks_and_returns_to_neutral`,
  `test_participant_audio_browser::test_two_peers_mix_controls_separate_durable_stems_and_original_server_export`.
- Failed only under the parallel load and passed when rerun alone: `test_04_websockets::test_ws_room_chat_message`,
  `test_segmented_capture_and_preservation`, `test_timeline_playback_controls`, `test_foresight_frames` (2),
  `test_reconstruction_e2e`, `test_recording_modes_e2e`, `test_recording_pipeline_e2e`.
- Fixed here: `test_dependency_and_entrypoint_authority::test_active_tree_contains_no_source_backup_artifacts` failed
  on the `Cargo.toml.orig` files that `cargo vendor` keeps in `rust_crate/vendor` (they are listed in each crate's
  `.cargo-checksum.json`; deleting them breaks the offline renderer build). The test now exempts exactly those.
- `tests/world_chat_integration/test_pubworld_socket_authority.py` also failed on `dc84a53` (the ban check crash fixed
  above); it passes now.

## Not done / not verified

- The dog program (follow, sit, stay, speak, fetch, treat, play dead, emoji barks) is next. Presence already carries a
  companion, and other pages already draw it.
- "Give avatar" from the host panel, and "Walk as myself" polish, are not built yet.
- Knocks reach a host only on an open walker page or the Host Line page; the Foresight Counter does not show them yet.
- The waiting room is a screen, not a walkable picture (the world has no waiting-room picture yet), and Purfluous
  there is his scripted lines, not the bot.
- The older Governance waiting room (airlock, waivers) is separate from these doors; joining them is Josie's decision.
- Not run: Windows, PowerShell 5, phones, more than three people at once, two different machines over a network.
