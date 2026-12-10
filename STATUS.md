# Build — Foresight integration status

**2026-10-22, integration checkpoint.** This is the authoritative short status for
Foresight inside this Build. It is **not** a declaration that all of PubCast is
finished. Never treat a file, route, recovered donor, or test fixture as proof
of live functionality.

## Market-readiness acceptance

Each system needs explicit user-facing acceptance criteria. Track its status as working, integrated or finished, with the verified commit, environment and evidence.

- **Working** means the component passes its own observable checks.
- **Integrated** means the normal PubCast workflow connects the component to its real inputs and consumers.
- **Finished** means the integrated workflow passes acceptance, failure and recovery checks, and regressions for affected behavior. Significant repairs require independent review. Revisit temporary blockers before closing each phase.

Check the release candidate across Studio and Control Room, capture and export, speech and avatars, Alex and Jeremy, access and consent, offline operation, and supported devices. Track verified capabilities and open gates in the existing integration and acceptance ledgers. Verify and reuse existing implementations before replacing them.

### Windows release checklist

**Open.** There is no Windows laptop available for the physical-device checks. The engineering team owns this checklist and will run it before closing production acceptance. Continue runtime integration, Linux and browser verification, and fixes that can be exercised now. Keep full-show and endurance runs in the production-proof phase.

Run against the exact integrated release candidate with disposable data. Record the commit, Windows build, PowerShell version, browser, GPU and drivers, devices, result and evidence for each item. Record any unsupported or blocked configuration explicitly. A Windows VM can cover software paths. Hardware checks require the corresponding real devices.

**Install, launch and storage**

- [ ] Clean install and first run as a standard user with Windows PowerShell 5.1. Exercise the distributed PubCast launcher, direct Reach launch, the offline 2i launcher and the standalone PubPartner launcher. Verify prerequisite discovery without developer-specific paths, startup with no network, clean shutdown and relaunch. Test the packaged executable where shipped.
- [ ] Run from paths with spaces and non-ASCII names and with a separate data root. Check the supported Python/runtime combinations and platform binaries, including FFmpeg, FFprobe and any optional tracker or local speech packages used by the candidate. Verify that optional components can be absent while offline core workflows still start.
- [ ] Back up the app, restore into a new location with the original unavailable, and read back a manuscript, workspace file, cartridge, session, avatar, studio progress, Counter layout and playable take after restart. Verify original bytes and the isolation of private data. Exercise interrupted writes, full and unavailable destination storage, and Windows file locking and retry. [Recovery acceptance](docs/RECOVERY_ACCEPTANCE_2026-11-01.md)

**Foresight, 2i and PubPartner**

- [ ] Launch Foresight on the supported Windows browser, including the Edge path used by the Windows checks. Open and switch trays, check scaling, keyboard access and graphics fallback, and verify layout and files after full host/browser restart. Run `CHECK_FORESIGHT_WINDOWS.ps1` on the same candidate.
- [ ] Open 2i from Foresight and from the offline launcher. Exercise Notebook, Typewriter and Standard views, native open/save/reopen, Save Now during an in-flight write, failed-save recovery, reload and competing windows. Verify the newest text independently on disk and exercise the deployed IndexedDB migration and recovery paths. Check supported office-file import/export without altering the source. [2i beta gates](docs/2i-public-beta-plan-2026-11-18.md)
- [ ] Open PubPartner in Reach and standalone. Create, select, export and restore a cartridge, then restart and verify identity, voice, avatar and permitted memory recall. Verify local/offline response and the configured model where available, plus private-memory exclusion from shared turns. Exercise the Windows launcher and the real-launcher memory probe.
- [ ] Exercise each supported Windows AI connector client on its normal entry path. Verify admission, room observation, talk and walk, a nudge the guest can decline, and clean disconnect/reconnect. Check the actual provider/tunnel only where included in the candidate. [Nudge Connector Bridge](handoffs/NUDGE_CONNECTOR_BRIDGE_2026-12-08.md)

**Studio, devices and recorded output**

- [ ] Build the Windows Rust target from the shipped sources and dependencies, including an offline rebuild where promised, and launch the packaged Windows renderer. On real GPU hardware verify DX12 startup, renderer shutdown/restart, authoritative Program frames after a camera cut, and avatar motion visible in Studio. [Rust build](rust_crate/VENDORED.md) · [Recording audit](handoffs/RECORDING_DAY_AUDIT_2026-12-09.md)
- [ ] Walk from Foresight into the studio and open the Control Room. Verify room and avatar state after restart, camera configuration and saved moves, Program/Preview cut and dissolve, VTR or local clip playback, and audio routing. With two independent clients, exercise consent/admission, room voice, mute and reconnect using their actual devices.
- [ ] Use an actual webcam, microphone, speakers/headphones and supported phone or external feed. Exercise permission refusal/regrant, device selection and unplug/replug. Verify live picture and wired Program audio, editable local dictation, speech playback/Stop, optional Windows voices when enabled, and visible avatar lip/face motion for rigs that support it. [Speech limits](docs/SPEECH_SYSTEM.md)
- [ ] Exercise live body and face tracking where included. Use a full-body shot, seated crop and sideways turn. Verify on-screen limbs and facial motions, stable behavior in low light and normal animation for joints out of frame. Verify the release Python version can install and load the tracker.
- [ ] Record through the actual Studio and Control Room controls in Normal, Data Only and Program-only modes. Exercise camera cuts, audio routing, pause/resume, Stop and PANIC. Independently decode the required Program output and independent tracks, check slate/timecode and track identity, and reopen the take after restart. Exercise disconnect, storage failure, and interrupted recording. Verify that incomplete takes remain recoverable and a subsequent take uses a new destination.
- [ ] Terminate the Windows host mid-take and verify renderer/encoder child cleanup in Task Manager, including FFmpeg, plus recovery and a clean restart. Use Windows-native evidence for process lifetime and storage faults. [Control Room completion](handoffs/CONTROL_ROOM_ENGINE_COMPLETION.md)
- [ ] During production proof, run the sustained multi-device show with physical sources, independent guest audio, camera cuts, a planned reconnect, Program and isolated tracks, and cross-device sync measurements. Read back artifacts from beginning, middle and end. Import and relink the export in an independent Windows Resolve session. Verify replay or selective native output only where the candidate claims it.

### Studio speech and Pete

Local synthesized speech drives the bundled Pete rig through the Studio's dialogue mixer. Chromium with local Flite has verified rendered mouth movement, signal on the Program mixer, and neutral reset on Stop, normal completion, and production shutdown. This is audio-level mouth movement. Phoneme timing, phoneme-specific shapes, real device checks, and casting through the shared camera pool remain open. The original Studio cast remains the default.

## 2026-12-01: two decisions recorded: chat into the VDI, and the Nov 22 memory path

Record: `handoffs/decisions/DECISION_2026-12-01_VDI_CHAT_AND_NOV22_MEMORY.md`. Branch `claude/vdi-chat-and-memory-decision-2026-12-01`. Her words: "Just make sure within the program to make special note of this particular moment and this decision, so we can explore other avenues if there are other problems, because it'll come back to this choice." Search the code for `DECISION-2026-12-01-VDI-CHAT` and `DECISION-2026-12-01-NOV22-MEMORY`; each note is a comment block and the files' code was checked identical before and after the note.

- **Chat into the VDI:** people's chat (never the bots') is one extra input to the installed VDI at weight 0.20 (Claude's pick; `$env:PUBCAST_VDI_CHAT_WEIGHT`; off with `$env:PUBCAST_VDI_CHAT = "off"`). The parked chat engine came in byte-identical (`modules/vdi_chat_engine.py`). Tested: 20 new tests, 157 passed and 1 skipped in the VDI, EVO, PEQ, affect and host suites. **Found: it is wired but not yet useful.** Nothing in the live host calls the VDI's tick, and with no cameras chat at 0.20 never moves the mode off "mixed" (simulated rooms in the record). The lever the numbers point at is real session history for bond strength; that and a host driver are her call.
- **Nov 22 memory path:** keep what is installed; item 23 stays archived. The Nov 30 ledger listed it as waiting on her, which was out of date (the parts list already said it was inside December's base). Not verified line by line: the two Nov 22 commits are not in this clone.
- **Found:** booting the host on the repo's own data folder rewrites the tracked Alex vessel file (restored; blob `96fa66a728d07d5ff43b0d3d7fc17a466765cec1` confirmed). Likely the source of the whole-suite pollution.

## 2026-12-01: Alex's EQ is on: PEQ and affect v2

Ledger: `handoffs/installed/EQ_ON_2026-12-01.md`. Branch `claude/eq-on-2026-12-01`. Her words: "Turn on the EQ. It's not going to learn, and we're not going to learn if it's not on." and "Turn them both on." PEQ now starts with the host, observes people's chat lines (not the bots'), and characters get only the thin care whisper; `$env:PUBCAST_PEQ = "off"` turns it off. Affect v2 is on unless `$env:PUBCAST_AFFECT_V2 = "off"`; with its model file each message waits about 14 s (measured Nov 30), without the file it reads like the old engine. Found by trying it: PEQ started degraded (module path) until the host path handling was added. Left off on purpose: the `/api/peq/*` routes (they answer with no login) and the hub broadcast of a person's care level. PEQ's state is in memory only (no saving found). Tested: 9 new tests, 700 passed in the Alex/EQ/character suites, whole suite compared with main-assembly. Not tested: Windows/PowerShell 5, a real model with the whisper, affect v2 with its real model.

## 2026-12-01: Walking girl has a relaxed standing idle and 26 more animations

Ledger: `handoffs/installed/WALKING_GIRL_ANIMATIONS_2026-12-01.md`. Branch `claude/walking-girl-animations-2026-12-01`. Her words: "We need to equip Josie there with a lot more animation, including idle standing. She looks like she's trying to take a poop standing up." `Idle` is now a relaxed stance (weight shifts leg to leg, soft knees and elbows, breathing, feet flat, hip-width apart) instead of the stiff straight-legged sway; 26 clips from Quaternius's CC0 Universal Animation Library are added (talking, folded arms, phone, yes/no, sitting down/idle/talking/up, three walks, jog, sprint, dance, pick up, jump, carry, drink, throw, two flinches, crouch idle and crouch walk with feet planted). Her uploaded animation files were read for clips: none has usable skeletal clip data (names, parameters, layer models and walk-only keyframes); the gesture catalog would have to be newly authored. Four more library clips were rendered and left out (knockback fall, wall push, chest open, kneeling fix) for reasons recorded in the ledger. Her Face Study variant gets the same clips with its own face untouched. Mesh, skin and texture are unchanged. Tested: Python, retarget and file checks, real-Chromium load and playback. Not tested: Windows/PowerShell 5, a real GPU, any picker UI (none exists yet; the walker and Studio still choose "Walk", "Idle" and the first gesture by name).

## 2026-11-30: parts finish pass; the renderer builds offline from this repository

Ledger: `handoffs/PARTS_FINISH_2026-11-30.md`. Branch `claude/parts-finish-2026-11-30`. Her words: "I want everything finished installed, except for the one or two items where there's a conflict you need to talk to me about." Installed: the renderer's vendored crates (`rust_crate/vendor/`, `rust_crate/VENDORED.md`). The ledger lists the seven items waiting on her decision and the collections that are not parts.

## 2026-11-30: PubPartner memory items A, B and C installed

Ledger: `docs/PUBPARTNER_MEMORY_ABC_2026-11-30.md`. Branch `claude/pubpartner-memory-abc-2026-11-30`. Her words: "clearly we should put in the memory items A to D from the debugging path, and we should absolutely put in the stone." D was what the stones fixed (installed Nov 29); the stones-versus-Jeremy weighting stays as it is ("Let's see what happens").

- **A:** one program per data folder (`modules/data_folder_lock.py`). A second PubCast or PubPartner on the same folder stops at start-up and names who holds it; a crash never leaves it locked. `$env:PUBPARTNER_DATA_LOCK = "off"` skips it.
- **B:** a row torn by a power cut no longer blocks a session or poisons the receipt, verbatim audit or encounter chain; edited or hidden rows still fail.
- **C:** file names two people can never share (`modules/pubpartner_names.py`); sessions and receipts in a folder per user; old files move at start only when their contents prove whose they are, and anything else is left in place and shown on the memory map.
- **Not tested:** Windows and PowerShell 5 (the Windows lock and NTFS renames are untested), a real model provider.

## 2026-11-30: Gemma 4 E2B is the local model; (i) help in every AI menu; affect v2 installed (off by default)

Ledger: `handoffs/AI_MODEL_AND_MENUS_2026-11-30.md`. Branch `claude/lock-in-2026-11-30` (merges `claude/affect-v2-2026-11-30` and `claude/ai-menu-2026-11-30`). Her words: "E2B Q4 it is. Until we find something better" and "make sure that we have the option to switch out the model when we want to, when we're ready, in all cases." Alex's reader defaults to `gemma4-e2b` and swaps with `PUBCAST_AFFECT_MODEL`; affect v2 stays off unless `PUBCAST_AFFECT_V2=1`. Not done yet: the Gemma tuning round, ChatGPT sign-in in 2i and PubCast, the King of the Mountain ladder; see the ledger.

## 2026-11-29 (evening): Avatar from a picture, the mini console in Pub World, the EQ half and Sir Purfluous installed; tune-up fixes

Ledger: `handoffs/PARTS_TUNEUP_2026-11-29.md`, with one handoff per install in `handoffs/installed/` (AVATAR_FROM_PICTURE, MINI_CONSOLE, EQ, SIR_PURFLUOUS, all dated 2026-11-29). Branch `claude/parts-tuneup-2026-11-29`. Her words: "integrate whatever is left after ... So long as they're not broken, dangerous, stubborn, and unusual."

- **Avatar from a picture:** `/avatar-from-picture`, the one-picture-to-rigged-avatar builder and its routes. 70 passed, 2 skipped (model files placed by hand).
- **On-set mini console:** the page the switcher's rail already linked to, and a "Mini console" button in Pub World for a moderator or the owner that opens it over the walker. 14 real-browser tests.
- **EQ half of item 24:** the hardened EQ engines, PEQ, CRE-EQ and the EQ observation layer (PEQ is not switched on in the host). The 0.4 "everyday wins" level is in (her decision, on her "use your best judgment"). The acute-moment gate now lets a service through when the person asked for one; safety-check questions stay blocked.
- **Sir Purfluous:** back in (her Nov 25 call was "right now goes into parts assembly"); one commit, baaf8e7, to revert if she meant him to stay out. 441 tests and his diagnostics pass.
- **Fixed:** calibration no longer loses what is typed while its moments load; the 14 Primp tests skip with a reason instead of erroring when pytest-playwright is missing (in their own environment all 14 pass); two tests no longer leave files in the repo folder.
- **Found, not fixed:** Pete's 3D model file renders broken (identity bind matrices, inside-out meshes, face missing in renders), so his mouth moves in the numbers but not on screen; Stop on a recording takes about 30 s on this 2-CPU machine. Details in the ledger.
- **Not tested:** Windows and PowerShell 5, phones, a screen reader, a live model, a real show.

## 2026-11-29: Director Dock, slate launcher and long-take harness installed; PubPartner's browser screens run

Ledgers: `handoffs/installed/DIRECTOR_DOCK_INSTALLED_2026-11-29.md`, `SLATE_LAUNCHER_INSTALLED_2026-11-29.md`, `STUDIO_LONG_TAKE_INSTALLED_2026-11-29.md`, and the "Update: the five browser screens" section of `PUBPARTNER_INSTALLED_2026-11-29.md`. Branch `claude/parts-integration-2026-11-29`. The three parts are copied to Parts-Live-Archive (`director-dock/`, `slate-launcher/`, `studio-long-take/`).

- **Director Dock:** the row of Summon Consoles buttons now sits in the Control Room itself, no longer inside the bot panel. Its buttons are plain buttons that report whether they are pressed, and the editor's keyboard shortcuts no longer fire from them. `tests/test_director_dock_browser.py`: 4 real-browser tests, 3 of which fail without the change.
- **Slate launcher:** the launcher button shows only for crew and above, people allowed to open a production, and the people the open slate itself names (its director, delegated editors, department check-ins and the roll call, which is how performers are reached), and the slate overlay is no longer put on the sign-in and profile pages. 14 new tests (2 in `tests/test_studio_slate.py`, 12 real-browser and HTTP in `tests/test_studio_slate_launcher_browser.py`); 9 fail without the change.
- **Studio long-take harness:** `tools/acceptance/studio_long_take.py`, the Beyond-October blob 45d34e44 with a `PUBCAST_LONG_TAKE_MINUTES` setting (default 30) and a fix for a crash in reading ffprobe's output, which had never been caught because the harness had never been run end to end. A 2-minute take passes the whole path. The 30-minute take has not been run.
- **PubPartner:** the five browser screens that waited on a real browser were run in real Chromium. One test, the calibration screen, had a race of its own (it passed only when earlier tests had warmed the host); the test was fixed (4e15ee9), the page was not changed.
- **Whole suite:** before 3553 passed, 5 failed, 14 errors; after 3570 passed, 6 failed, 14 errors. By name: 18 new tests pass and the calibration test moved from failing to passing. Two failures appear only after (a 2i GIF test that passed on rerun, and a clacker recording test that also fails on untouched main-assembly). The rest fail the same before and after; the handoffs list each by name.
- **Not tested:** Windows and PowerShell 5, a real operator session, and the 30-minute take.

## 2026-11-24: Liar's Dice at the Vortex Bar booth

Ledger: `handoffs/LIARS_DICE_2026-11-24.md`.

- Click the booth table in the Vortex Bar in `/walk` and choose "Play Liar's Dice". Rules, dice and opponents run on the host (`modules/liars_dice.py`, `modules/liars_dice_api.py`); one saved game per signed-in person, kept across restarts. The table is `static/world_walk_liarsdice.js`.
- Tested: 79 engine tests, 25 route tests, and one real-browser test against `run_reach.py` (click the table, play, leave, restart PubCast, resume, host unreachable, forget). Not tested: how the sound sounds, phones, a screen reader. Not built: first-person hands and cup art, 3D dice, opponent avatars and voices.
- The table spot is my placement (status "proposed"). `tools/world_src/gen_placements.py` is behind the committed `data/world/placements.json` (it would delete the 2026-11-02 floor-painting hotspot); do not regenerate from it until it is brought up to date.

## 2026-11-02: Production notes (sticky notes) and the PubCast profile

Ledger: `handoffs/PRODUCTION_NOTES_2026-11-02.md`.

- Every account has a profile with a permanent user ID, display name and email; the owner or a moderator adds crew accounts. Notes are kept on the host and shown in the studio as sticky notes on the mirror and on spots the sender chose, in each surface's perspective, with a gold star that glints; the corkboard's note opens the menu (by date or project); notes open like an email and can be copied to email from the sender's own email program.
- Tested: 9 API tests and a real-browser test against `run_reach.py`, plus the studio, auth and host-control regressions (not a full-suite run). Not built: email replies back into PubCast, the user menu and the "place sticky note" picker, spots for the remaining places.

## 2026-10-29: Control page integration and host control

Ledgers: `handoffs/CONTROL_PAGE_INTEGRATION_2026-10-29.md`, `HOST_CONTROL_SERVER_2026-10-29.md`, `KEYMAP_2026-10-29.md`, `CAMERA_CONTROL_MODES_2026-10-29.md`.

- The Control page's Vision Mixer (Cut, Fade, sources, Preview, Program) now works and takes assignable keys; a Camera station moves a real camera and records, saves and replays moves exactly.
- Host control is in the walker (`/walk`): the walker reports in (room, spot, who they walk as, frame rate, round trip, avatar size measured from the loaded file); a Host panel for a moderator or above lists who is there and does profile, gifts, take control, "walk them where I click", the disciplinary waiting room (a plain full-screen screen showing Josie's configured text, not a place in the world), boot and ban. A banned person is put out of the walker and refused on return. A reload does not free someone in a timeout or possession.
- Real-browser tests against the real app pass for all of the above (two browsers, owner and guest); see the ledgers for what is untested (two machines, Windows, ban across restart, auth-off behaviour).

## 2026-10-28: saving across PubCast (in progress)

Ledger: `handoffs/SAVING_2026-10-28.md`.

- **2i file workspace tests:** `tests/test_foresight_file_workspace.py` now runs against the real writers-room and auth routes. It was 13 failed, now 14 passed.
- **Bella Faux Pas progress** is now saved on the host per owner (`modules/studio_progress.py`, `/api/studio/progress`). It covers room, spot, who you walk as, your library avatar for each character, hologram, size tuning and cans.
  - The studio can wear avatars from the avatar library.
  - `tests/test_bella_faux_pas_progress.py` quits and restarts `run_reach.py` and checks that all of it comes back: 11 passed.
- **Counter layout** is now also kept on the host per owner (`/api/foresight/counter-layout`), and the newer copy is used on start. It comes back after a restart in a fresh browser. `tests/test_foresight_counter_layout_host.py`: 9 passed.
- **PubPartner cartridges:** File › New cartridge… makes a real cartridge (`init_cartridge`, proved with `load_cartridge`) in `data/pubpartner/cartridges/`. It becomes a friend you can talk to, and it can have an avatar from the library. The Alex vessel is untouched. `tests/test_pubpartner_cartridges.py`: 8 passed.
- **PubPartner menus were unusable:** the top bar's clip-path hid every drop-down. They now show and click; the bar's design is unchanged. `tests/test_pubpartner_menus_browser.py`: 2 passed.
- **Full suite after all of this** (Python 3.12, 120 s limit per test): 1,981 passed, 5 failed, 3 skipped. Before: 1,938 passed, 17 failed, 0 errors on 2026-10-27, and 1,798 passed, 15 failed, 2 errors on clean `022d9ec`.
  - 4 of the 5 are the known `test_foresight_airgapped_ui.py` tray-admission timeouts, the same as on clean October-24.
  - The 5th, `test_foresight_file_workspace.py::test_python_syntax_check_in_native_editor_without_external_services`, timed out in the browser during the full run. It passed three times out of three on its own. It is load-sensitive, not fixed.
- **Every save survives a restart:** `tests/test_saves_survive_restart.py` saves a 2i document, a workspace file, a PubPartner session and turn, a conversation, a chat message, an avatar, a cartridge, studio progress and the Counter layout, then quits and restarts `run_reach.py` and reads each one back: 1 passed. DMs are not covered yet.

## 2026-10-27: Bella Faux Pas Studio (walkable world) integrated

Details and ledger: `handoffs/WORLD_WALK_INTEGRATION_2026-10-27.md`. Guide: `docs/WORLD_WALK.md`.

- **The studio:** Bella Faux Pas Studio, the game section, opens from its own fan blade or File › Open…, in the dressing room. It runs at `/walk` and is live on the same PubWorld socket and hotspot backend as `/world`.
- **Canvas 2D fallback:** it was not actually wired into `foresight_counter.html`. It is now: on a WebGL2 failure the page falls back to `ForesightCanvas2D` and shows a "Graphics compatibility mode" status badge.
- **Full suite** (Python 3.12, 120 s limit per test):
  - clean `022d9ec`: 1,798 passed, 15 failed, 2 errors
  - with this change: 1,938 passed, 17 failed, 0 errors
  - The failing set is the same Foresight browser tests. 13 are in `test_foresight_file_workspace.py` and 4 in `test_foresight_airgapped_ui.py`; the two Canvas 2D tests among them used to error at setup and now reach tray admission, where they time out like the other two.
- **Launch acceptance:** `tests/test_bella_faux_pas_launch_acceptance.py` passes. It covers `run_reach.py`, login, the empty Counter, 2i, PubPartner and the studio.

## Already implemented — do not rebuild from scratch

- Foresight Counter entry point, locally hosted under `/foresight-counter`.
  `run_reach.py` now opens it by default; the original `/foresight` route and
  explicit `--start-page foresight-legacy` remain for compatibility.
- Real Counter geometry, collision physics, five-tray support, fan, locking,
  sizing, menus, persistence and per-program content-provider contract.
- A **Canvas 2D fallback** for devices where HDR/WebGL2 initialization fails:
  ordinary controls and layout remain available with a clearly labeled,
  visually simpler renderer. The original HDR renderer is unchanged.
- Same-origin Reach routes and assets for 2i, PubPartner and other program
  pages. 2i text/manuscript handling, offline local-file workspace and rich
  archive recovery exist; editing rich DOCX *inside* 2i is still unmounted.
- Authenticated supervisor-controlled Quit, saved working copies, local folder
  save/reopen, and source-original preservation.
- The verified Pete identity metadata is now packaged; do not replace the
  distinct PubPartner Alex vessel with donor bytes.

## Verified in this integration run

| Check | Result | Scope |
| --- | --- | --- |
| `pytest` application and workspace subset | 57 passed | Python, FastAPI, formats, roles, routes, local storage contracts |
| `pytest` geometry/physics subset | 35 passed | Deterministic Counter engine; not a target-hardware FPS proof |
| `pytest tests/test_foresight_airgapped_ui.py` | 4 passed | Actual menu clicks, lock/unlock, close/reopen, 2i iframe creation, snapshot restoration; GPU-stubbed for two, actual Canvas 2D fallback for two |
| `pytest tests/test_writers_room_real_http.py` | 1 passed | Real HTTP process and manuscript restart path |
| `python tools/workbench_preflight.py` | passed | Served Counter, 2i, PubPartner pages, scripts and registrations |
| `python tools/foresight_checks/audit_launcher.py` | passed | Real owner setup, anonymous denial, file write/readback, Python syntax, supervised Quit |

The commands above were run on Linux in an isolated test environment using
Python 3.13. The test files and logs are shipped; outcomes are not cumulative
proof of a full studio acceptance run.

## Unverified, and **not** claimed complete

- A clean offline Windows/PowerShell 5 installation on the owner's hardware;
  native file chooser and user permissions, WebGL performance and physical GPU.
- Real page-to-page communication and 2i input inside a Foresight iframe on an
  authenticated browser session. Sandbox browser navigation is administratively
  blocked, so the browser regressions exercised isolated DOM scripts instead.
- Live PubPartner provider/model, multi-document chat continuity, external
  recorder capture, camera/audio hardware and every hosted program's own Save.
- Full five-window GUI stress/load cycle under laptop hardware. A historical
  20.19 ms physics measurement exceeded its **16 ms** target; a passing logic
  suite does not overturn that performance issue.

## Blocked/deferred

- Rich DOCX editor engine binary bundle, HarfBuzz WASM and offline fonts are
  absent from this source checkpoint. Rich `.2i` v5 remains safely recoverable
  without claiming rich editing.
- The recovered donor `data/pubpartner/vessels/alex.pubpartner` in local donor
  ZIPs differs from the repository's authoritative Git blob
  `96fa66a728d07d5ff43b0d3d7fc17a466765cec1`. It is deliberately excluded
  from this distribution rather than impersonating the canonical vessel.
  That vessel remains in the `October` repository under `Backup-Consolidation`.
- The model named `ministral-pubcast:3b` may not exist on the user's machine;
  do not promise a live reply from PubPartner until a provider is verified.
- Automatic ChatGPT-surface capture is not established. It is not needed for
  the Foresight Counter commissioning milestone.
- Github Actions `startup_failure` with zero jobs has not been diagnosed.

## Where work goes next

1. Run `CHECK_FORESIGHT_WINDOWS.ps1` on Windows with a disposable user-data
   directory, installing declared dependencies once and caching wheels where
   possible. Collect command/output/date for every check.
2. Commission Counter in a full browser with real Reach auth. Open, move,
   resize, lock, park, close and restore five application trays. Exercise
   menu actions with mouse and keyboard, saving, denial/cancel, restart, and
   unsupported graphics fallback. Track layout jitter and dropped frames.
3. Connect the existing 2i conversation pane (without rewriting its chat
   engine), then check PubPartner model/vessel separately when authorized.
4. Check the original source and unchanged SHA manifests before promoting to
   a finished production milestone.

**No user's manuscripts, data stores, private keys, recordings or credentials
were intentionally included in this packaged source milestone.**
