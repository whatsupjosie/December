# Cricket Cadets: what they can do, what they can't do yet, and how to fix it (2026-12-13)

Written by Claude Opus 5.5 on 2026-12-13, branch `main-assembly`. This is a plan only. No code was changed.

## What the user asked for (her words, unchanged)

2026-12-13: "as part of the Cricket network, there are also the Cricket cadets, which are more advanced bots, which are capable of autonomously running various bits of programmatic functions, such as operating a camera, following directions, helping to switch according to how they are directed and according to styles that they are instructed to follow. Basically, the shift is to follow orders. Complexities of orders."

She also asked: "can they follow it diligently, accurately, effectively, and can they get the help they need when they need it?"

And: "So they can follow somebody with the camera, but they can't decide that another subject is more important at the moment and change to that shot." Then: "then I need you to write down what they can and cannot do and how to fix it. Right now we're just making a plan to improve them."

Her earlier Camera Cadet rules (2026-12-05): the Cadet "needs to run on its own", and "It doesn't have to wait on anyone". A person who touches the equipment takes it back.

## Two corrections to what she was told today

1. She was told that a camera that isn't there stops the order at the start. That is not true. The order is checked for its wording and limits before anything moves, but not for whether each camera exists. A missing camera is found only when the Cadet reaches that step, after the earlier steps have already gone to air. The test proves it: in `tests/test_cricket_cadets.py`, the order "take cam_a, take nope" puts cam_a on program, then stops at step 2. Step 1 below fixes this.
2. She was told the camera engine isn't connected to the Cadets. It is, in one place: a Cadet's "frame" step runs through `modules/camera_cadet_runtime.py`, which drives the camera engine (`modules/camera_engine.py`) through `modules/autonomous_camera_operator.py`. What isn't connected is any live person, the room conductor, or the speaker-driven director.

## How this was checked

- Read: `modules/cricket_cadets.py`, `modules/camera_cadet_runtime.py`, `modules/autonomous_camera_operator.py`, the parts of `modules/camera_engine.py` that aim and follow, `modules/director_engine.py`, `modules/switcher_routes.py`, `modules/room_conductor.py` (speaking turns), `modules/program_audio.py` (meters), `modules/pubworld_private.py` (where walkers are), `modules/jeremy_queue.py`, `modules/studio_console_actions.py`, and the Cadet wiring in `main.py`.
- Read: `handoffs/CRICKET_NETWORK_STEP6_2026-12-13.md`, `CRICKET_CORPS_NETWORK_2026-12-03.md`, `CAMERA_CADET_INTEGRATION_2026-12-04.md`, `CAMERA_CADET_AUDIT_2026-12-04.md`, `DIRECTOR_AND_DRONE_DESIGN_2026-12-03.md`, `REALITY_OPERATOR_ROADMAP_2026-12-03.md`, `CAMERA_CONTROL_MODES_2026-10-29.md`.
- Run today on `main-assembly` (aba85ae): 73 tests pass in `tests/test_cricket_cadets.py`, `test_camera_cadet_runtime.py`, `test_camera_cadet_canonical_manager.py`, `test_camera_cadet_renderer_gate.py`, `test_autonomous_camera_operator_hardening.py`, `test_drone_planning.py` and `test_post_baseline_integration.py`. These use the real camera manager and the real studio action registry, not a running server.
- Not run today: `tests/test_cricket_cadets_live.py` (the real server with sign-in). It needs a browser, which can't be installed here. The step 6 handoff records it passing on 2026-12-13.
- Searched every branch for a better camera operator. The newest Camera Cadet work is on `claude/camera-cadet-live-2026-12-05`, and one piece of it never reached `main-assembly` (step 1b below). The cinematography notes and Drone workflow are on `camera-operator-hardening-2026-12-03`. Nothing anywhere already follows a live person or chooses shots by judgment.

---

## Part 1: What a Cadet can do today

| What it does | How I know |
|---|---|
| **Takes an order written as plain lines**, one step a line: put a camera on preview, take a camera to program, cut, hold for some seconds, wait for the director's cue, frame a mark, let go of a camera. Notes starting with # are skipped. | Tested (unit tests) |
| **Checks the order's wording and limits before anything moves**: up to 100 steps, holds up to 600 seconds, dissolves up to 4000 milliseconds, 1 to 50 repeats. A wrong word gives the line number and the list of steps. | Tested |
| **Follows a simple style**: cut or dissolve, how long a dissolve lasts, and how long to hold after each take. | Tested |
| **Repeats the whole order** up to 50 times, step by step in order. | Tested |
| **Waits for the director's cue**, then carries on. | Tested |
| **Switches through the same studio actions as the director's console**, so every page sees its cuts. | Tested; read in `main.py` |
| **Writes every switch in the security log** with the Cadet's name and the name of whoever gave the order. | Tested |
| **Lets go the moment someone switches program or preview by hand**, and says so on its card. | Tested |
| **Says a wrong order to the director** on the host line (for example a camera that isn't there), and **raises a broken part of the program to Jeremy Cricket**, who puts it in front of Jeremy. | Tested |
| **Never restarts an order by itself** after the program restarts. | Tested |
| **Frames a fixed mark with a camera**: a mark someone placed in the scene, with a framing (close, medium, full, wide) and a pan style (deliberate, smooth, whip, shaky). It only turns and zooms the camera; it doesn't move it. A hand on that camera takes it back. Owner's orders only, rehearsal only. It needs the native renderer connected and the setting `PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL=1`. | Tested with a stand-in renderer; never checked in rendered pictures |
| **Only the owner and the director** (whoever holds `open_production`) can see Cadets or give them orders. | Tested |

## Part 2: What a Cadet can't do yet, measured against her words

| Her words | Where it falls short today |
|---|---|
| "operating a camera" | It can only point a camera at a fixed mark, and only in owner's rehearsal. It can't move a camera along the floor or through the air (ground and aerial planning exists in `modules/drone_planning.py` but nothing uses it). Nobody has checked in a rendered picture that its framing is right. |
| "follow somebody with the camera" | It can't. `camera_cadet_runtime.py` says outright that "Real participant tracking ... require separate authorization and renderer verification", and its status reports `live_performer_tracking: False`. The Cadet doesn't know where any person is. |
| "decide that another subject is more important at the moment and change to that shot" | It can't. It has no idea who is talking or moving. The program already has a small speaker-driven director (`AutonomousDirector` in `modules/director_engine.py`: minimum hold, back to wide on silence, wide when two talk at once), but nothing ever asks it for a decision. It also only knows three fixed names (anchor_a, anchor_b, guest) and three fixed cameras. |
| "according to styles that they are instructed to follow" | Style today is only cut or dissolve, dissolve length and hold length. There is no style for which shots to prefer, how fast to cut, when to go wide or when to show a reaction. |
| "Complexities of orders" | An order is a fixed list. There are no conditions ("when the guest talks", "if she stands, go wide", "until the song ends"), no choices between steps, and nothing to wait on except the director's cue. |
| "accurately" | A missing camera is found only when the Cadet reaches it, after earlier steps have gone to air (see the correction above). The Cadet also doesn't know what each camera shows, only its name. |
| "diligently" | Within a fixed list, yes. But her 2026-12-05 rule ("It doesn't have to wait on anyone") isn't in `main-assembly`: the framing Cadet still pauses whenever the renderer bridge is busy (`camera_mirror_busy()` in `camera_cadet_runtime.py`). The fix exists on `claude/camera-cadet-live-2026-12-05` (commit 0ae2d6a) and was never brought over. |
| "effectively" | It never sees the picture. It can't tell whether its shot is good, whether the subject is in frame, or whether something is blocking the view. |
| "can they get the help they need when they need it?" | Only after it has stopped. It can't ask a question in the middle of an order, wait for the answer and carry on. It can't look anything up in the user manual, though the Crickets for people already can (`modules/cricket_manual.py`). |
| Running more than the switcher | One Cadet, on the switcher only. It never touches recording or sound, and the framing step borrows the owner's rehearsal camera rather than being its own camera job. |
| "the room conductor tracks who is talking" | It tracks whose turn it is in the AI characters' chat (`active_speaker` in `room_conductor.py`), not who is heard. It knows nothing about humans. |

---

## Part 3: How to fix it

The steps are in order because each one needs the one before. Every step follows the workflow: test before it goes in, test again after, on the real server, then write the handoff and the manual entry. Where a step needs a rendered picture, that check needs the native renderer, which runs on the owner's laptop (as in the owner's run on 2026-12-06).

### Step 1. Make what's there right first (small)

- **1a. Check every camera before anything moves.** Builds on `check_order` and `CadetCorps.give` in `cricket_cadets.py`. New: when an order is given, look up every camera it names in the camera manager, and refuse the whole order if one is missing. Test before: the existing test shows cam_a going to air before the order stops. After: nothing moves and the director is told which line names the missing camera.
- **1b. Bring over "the Cadet never waits".** Builds on commit 0ae2d6a on `claude/camera-cadet-live-2026-12-05`: the renderer bridge sends each camera's newest position from one task, so nothing piles up, and the Cadet stops pausing on `camera_mirror_busy()`. Bring over only `rust_camera_runtime.py`, the two lines in `camera_cadet_runtime.py` and their tests. Leave that branch's `cameras.py` behind, because the one in `main-assembly` is newer. Test before and after with that commit's own measurement: 300 rapid moves should leave at most one waiting task.

### Step 2. Know where everyone is

This is the first part of "notice", and following and deciding both need it.

- **Builds on** the places that already hold positions:
  - Walkers (real people) in `modules/pubworld_private.py`. Each has a room, a view, a position on the floor, a speed and a "moving" flag, and only people who proved who they are get recorded.
  - Stage actors in `modules/pubworld_stage/stage_service.py`, in three dimensions.
  - AI performers in `runtime/spine/performers/performer_state.py`, in three dimensions, with speed.
  - Planned moves for scripted takes. `PerformanceTimeline` and `SceneGraph.planned_pose` in `camera_engine.py` let the camera look ahead to where a performer will be.
- **New:** one read-only "who is where" picture. It puts each person in the scene's metres, on the same axes the renderer uses, with the time it was last seen. Anyone not seen recently drops out, and anything unknown stays unknown rather than guessed. This is the first shared contract in `REALITY_OPERATOR_ROADMAP_2026-12-03.md`.
- **Test before:** the Cadet's scene holds only fixed marks. **After:** on the real server, a walker crosses the room and the picture shows them in the right place and drops them when they leave. In the renderer, a camera pointed at that place shows that person.
- **Her decisions:**
  - Who may Cadets see? Everyone in a shooting session, or only assigned performers?
  - The Dec 3 design says the director and crew are not subjects by default, and private rooms and "stop following me" override everything. Keep that?

### Step 3. Follow a moving person

- **Builds on** the camera engine, which already has most of what following needs:
  - a "follow subject" mode, and follow behaviours (locked, soft follow, anticipate, drift) with a dead zone and a lead;
  - predicting where someone is going, styled pans, and fallbacks when the subject is lost;
  - the Camera Cadet runtime's live tick, its "a hand takes it back" listener, and its check that the renderer answered.
- **New:**
  - The runtime puts a person from step 2 into the camera's scene each tick, instead of a fixed mark.
  - A new order step: `follow CAMERA PERSON [framing] [behaviour]`.
  - When the person is lost, the camera holds, then widens, and tells the director.
  - The runtime reads back the rendered picture to check the person is really in frame. Today it only has the operator's own estimate.
- **Test before:** a person can't be named. **After:**
  - On the real server, a walker crosses the set and the camera keeps them inside the frame.
  - A hand on the camera takes it back at once, and someone going into a private room ends the follow.
  - A rendered-picture check on the renderer shows the subject in frame. How much of the time is measured and written down, not promised in advance.
- **Her decisions:**
  - Can following live people leave rehearsal, or does it stay owner-only rehearsal for now?
  - Who may order a follow: only the owner, or the director too?

### Step 4. Notice who is talking or moving, people and AIs alike

- **Builds on:**
  - Program audio meters in `modules/program_audio.py`. The player that renders Program reports loudness for each channel, but the channels are host, guest and AI, so all guests share one meter and all AIs share another.
  - Each guest's microphone already arrives on its own line, in `modules/participant_audio.py`.
  - The room conductor's speaking turn for AI characters.
  - The walkers' "moving" flag and speed from step 2.
  - The debounce in `AutonomousDirector`, which waits a moment before deciding someone has started or stopped talking.
- **New:** a loudness reading for each person, not each channel: each guest and each AI voice. Loudness only, never the words. Then a "who is active" feed: talking, moving, stood up, came in, left, each with a time and a confidence.
- **Test before:** two guests talking show as one "guest" level. **After:** on the real server, two guests and an AI take turns and the feed names the right one each time. How fast it notices is measured and written down.
- **Her decision:** may Cadets use each person's loudness? This plan proposes loudness only, never words.

### Step 5. Decide which shot matters, in the director's style

- **Builds on:**
  - `AutonomousDirector`. It is already mounted with the switcher, but its `evaluate` is never called.
  - The camera engine's shot priorities, shot queue and fallbacks.
  - The shot-choice rules already set down in `REALITY_OPERATOR_ROADMAP_2026-12-03.md`. Hard rules come first: no-go zones, privacy and permission. Then a simple scoring: the main performer covered, who is talking, a usable picture, not repeating the same angle, continuity. Then a minimum hold, so it doesn't cut frantically.
- **New:**
  - Named styles the director gives a Cadet. Each is a short set of rules and numbers: how long to hold, when to go wide, whether to show reactions, how fast to cut, which framings to prefer. A talk-show style matches what `AutonomousDirector` does today.
  - Matching people to cameras from steps 2 and 3, instead of three fixed names.
  - A main subject the director can set.
  - Each choice written in the security log in plain words, for example "cut to Guest 2: talking for over a second".
- **Test before:** nothing calls the director. **After:**
  - A recorded run of meter and position readings is played through it and gives the expected cuts.
  - A real-server run with two guests and an AI.
  - A hand on the switcher still takes it back at once.
- **Her decisions:**
  - The list of styles, their names and their defaults.
  - May a Cadet take a shot to program on its own judgment, or only put it on preview for the director to press Take, at least at first?
  - Who may give judgment-based orders: the director, the owner, or both?

### Step 6. Orders with conditions

- **Builds on** `read_lines`, `check_order` and the order runner in `cricket_cadets.py`. It keeps the existing rules: an order is checked whole before anything moves, and no AI's text is ever run as a command.
- **New:** a small, fixed set of condition words that read the feeds from steps 2 and 4, the director's cue and the show clock. For example:
  - `when PERSON talks: preview CAMERA, cut`
  - `if PERSON stands: program wide`
  - `follow PERSON until cue`
  - `style talk_show for 5 minutes`

  A condition that names someone or something that isn't there is refused before anything moves.
- **Test before:** "a Cadet doesn't know 'when'". **After:** unit tests for each word, then a real-server run where conditions fire on a real guest talking and a real walker moving.
- **Her decision:** the words she wants to use. The ones above are only a starting proposal.

### Step 7. Ask for help in the middle of an order and carry on

- **Builds on:**
  - The Cricket manual lookup in `modules/cricket_manual.py`, which needs no AI and no internet.
  - Jeremy Cricket's intake in `modules/jeremy_queue.py`, which already records an answer when an item is done.
  - The Dec 3 design. Jeremy Cricket gives short, time-limited advice; the Cadet checks it against what it can see before using it; and the Cadet keeps a safe hold if the answer is late. Jeremy is never needed for every frame.
- **New:**
  - When the Cadet is unsure, it looks in the manual first, then asks Jeremy Cricket. The question offers the choices it can take.
  - While it waits, it holds a safe shot, and its card says "Waiting for help".
  - When the answer comes, it carries on. If no answer comes in time, it tells the director.
- **Test before:** every problem stops the order. **After:** on the real server, a Cadet asks, gets an answer and continues, and a question nobody answers goes to the director.
- **Her decisions:**
  - During a live show, who answers a Cadet: Jeremy Cricket, the director, or both?
  - How long does a Cadet wait before it tells the director?

### Step 8. Equipment beyond the switcher

- **Builds on:** the studio action registry in `modules/studio_console_actions.py` (camera visibility, recording checks, sound status), the program audio faders, the lighting cues on the show timeline, the slate, and `modules/drone_planning.py` for cameras that move.
- **New:**
  - First, a camera Cadet on its own camera, separate from the switcher Cadet, so several Cadets can work one show together.
  - Then sound levels, lighting cues and the slate, in whatever order she chooses.
  - Cameras that move along the floor or fly come after following is proven on a still camera (the Dec 3 design).
  - Recording start and stop keep a person's confirmation, as they do today.
- **Test:** for each new piece of equipment, the same before-and-after on the real server, including a hand on it.
- **Her decisions:**
  - Which equipment comes next, and in what order?
  - May a Cadet ever start or stop recording?

### Step 9. Keep the hand override and the safety rules (every step)

These already hold, and every step above keeps them:

- a hand on the switcher or the camera takes it back at once;
- nothing restarts by itself after a restart;
- the whole order is checked before anything moves;
- every action goes in the security log with who gave the order;
- the renderer must answer before a camera is driven;
- one writer per camera.

Each new step adds the same: a "hand on it" test for every new piece of equipment. Following also obeys private rooms, "don't film me", and the no-go zones in the Dec 3 design (no entry, no shooting from, keep out of frame). There is one stop button for any order, and the Cadet never turns on recording.

---

## Her decisions, all in one place

1. Who may Cadets see and follow? Everyone in a shooting session, or only assigned performers? Do the director and crew stay out by default?
2. Can following live people leave rehearsal?
3. Who may order a follow, and who may give judgment-based orders: the owner, the director, or both?
4. May a Cadet take a shot to program on its own judgment, or only put it on preview for the director?
5. The styles: their names and defaults.
6. The condition words.
7. During a live show, who answers a Cadet's question, and how long it waits.
8. May Cadets use each person's loudness (loudness only, never words)?
9. Which equipment comes after the switcher and the camera, and may a Cadet ever start or stop recording?

The `USER_MANUAL.md` entry for Cricket Cadets was read and is accurate, so it was left alone.
