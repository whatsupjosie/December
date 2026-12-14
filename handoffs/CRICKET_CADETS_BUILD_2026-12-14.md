# Cricket Cadets: the plan built into PubCast (2026-12-14)

For a cold reader. Branch: `main-assembly`. Task: "Build the Cricket Cadet plan into PubCast". Written by Claude Opus 5.5
(AI, Anthropic). Built on `fbffd54`. The plan: `START_HERE/CRICKET_CADETS_PLAN_2026-12-13.md`.

**Later the same day** the owner took out "don't film me": only the dressing room is never filmed. The text below
says how it stands now; the last part, "Later the same day", says what changed and how it was tested.

**Integrated.** Every piece below is in the running program on `main-assembly` (wired in `main.py`, reachable from the
Cricket panel), tested before it went in and after, on a real running PubCast with sign-in required, stopped and
started again.

## What the user asked for (her words, unchanged)

> "So they can follow somebody with the camera, but they can't decide that another subject is more important at the
> moment and change to that shot."

> "Integrate it, wire it, complete it. As best as it can be completed, given the related but separate shortcomings of
> the program that remain, such as the manual."

## What was built, step by step (the plan's numbering)

1a. **The whole order is checked before anything moves.** Every camera an order names must be there and not private,
    and every person must be here and allowed; a refusal names the line ("Line 2 (program nope): there's no camera
    called nope. Cameras: cam_a, cam_b, cam_c. Nothing moved."). `CadetCorps.give` / `_against_the_room` in
    `modules/cricket_cadets.py`. A camera that goes away in the middle of an order: the Cadet asks (step 7), and the
    director hears it stopped.
1b. **"Cadet never waits" brought over** from `0ae2d6a`: `modules/rust_camera_runtime.py`,
    `modules/camera_cadet_runtime.py` (the coalescing mirror). 300 rapid moves leave at most 1 waiting task (were 300).
2.  **Who is where.** New `modules/cadet_awareness.py`: walkers who proved who they are and are really in a room
    (someone outside a door they weren't let through is not counted; adapter `_PlacedWalkers` in `main.py`), actors on
    the loaded stage with their place in metres when the scene is metre-calibrated (a stage actor with a walker's
    account name is that person), and an AI character while it is its turn. Left out: anyone in the dressing room
    (`is_dressing_room` in `modules/cadet_awareness.py`), even when named, and crew (director, security manager,
    moderators) unless an order names them. Route: `GET /api/cricket/cadets/who` (director and owner).
3.  **Follow a person.** `CameraCadetRuntime.follow` in `modules/camera_cadet_runtime.py`: each tick the person goes
    into the camera's scene where they are now. Lost: holds, after 1.5 s goes wide and says so; found: back to the
    framing. A hand on the camera or the person going into the dressing room ends it at once. Order line
    `follow CAMERA PERSON [framing] [pan] [until cue]`; owner only (rehearsal), like framing.
4.  **Who is talking or moving.** Per-person loudness only, never words: `participant_audio.LEVEL` turns each guest
    frame into one dBFS number (a muted person's frames are not passed on). The host's voice from the Program meter's
    "host" channel for whoever has a director's desk open (`participant_audio.DESK_HOSTS`). An AI's turn from the room
    conductor. A feed of talking / stopped talking / moving / stopped moving / came in / left with a time, a
    confidence and its source. Threshold -35 dBFS for 0.4 s: a starting number, not yet measured.
5.  **Decide the shot in a named style.** `AutonomousDirector.evaluate_people` in `modules/director_engine.py` (any
    people, any cameras; main subject; overlap and quiet "wide" or "stay"). Order lines `cover CAMERA PERSON`,
    `wide CAMERA`, `decide [talk_show|interview|calm] [on preview] [main PERSON] [for N seconds|minutes] [until cue]`.
    talk_show is the existing director's numbers. Each choice goes in the security log as `CADET_CHOICE` in plain
    words ("cut to cam_b: Dana is talking") and on the Cadet's card.
6.  **Orders with conditions.** `when PERSON talks|stops talking|moves|stops moving|comes in|leaves: STEP; STEP` and
    `if ...: ...` (up to 10 steps). "stands"/"sits" are refused honestly: nothing reports posture. Someone not here yet
    may be named only for `comes in`.
7.  **Ask for help mid-order.** Manual first (only an "If something goes wrong" line of the manual that names a choice
    counts), then Jeremy Cricket asks on the host line with one button per choice, posting to
    `POST /api/cricket/cadets/{name}/answer` (director and owner only). The card says "Waiting for help". It holds a
    safe shot; after 30 s (`PUBCAST_CADET_HELP_WAIT`) it takes the safe choice and tells the director.
8.  **Equipment beyond the switcher.** A Cadet can be put on one camera (`camera:CAMERA`): it works that camera only.
    One Cadet per piece. Sound, lighting and slate wait for the owner's order (her decision 9).
9.  **Hand override and safety at each step.** A hand on the switcher lets go (as before); a hand on a camera a Cadet
    drives lets go; Stop ends everything including follows; a Cadet never starts or stops recording (an order line
    about recording is refused); an order running when the program stopped is never started again.

The Cricket panel (`static/cricket_line.js`): what to put a Cadet on (switcher or a camera), the styles, who the Cadets
can see with who is left out and why, each Cadet's live line and its own choices, and the question with its buttons.

## Files

Changed: `modules/cricket_cadets.py`, `modules/camera_cadet_runtime.py`, `modules/rust_camera_runtime.py`,
`modules/director_engine.py`, `modules/participant_audio.py`, `main.py`, `static/cricket_line.js`, `USER_MANUAL.md`
(Cricket Cadets entry brought up to date, signed and dated), `tests/test_cricket_cadets.py`,
`tests/test_cricket_cadets_live.py`, `tests/test_camera_cadet_runtime.py`, `tests/test_camera_cadet_renderer_gate.py`.
New: `modules/cadet_awareness.py`, `tests/test_cricket_cadets_judgment.py`, this handoff.

## Tested (RAN), before and after

- **Before (the code at `fbffd54`, with the new tests):** the new Cadet tests fail (12 of 13 in the two Cadet files;
  the judgment file can't load, `modules.cadet_awareness` does not exist); the 4 follow tests and the never-waits test
  fail in the runtime file. The old Cadet tests all passed on `fbffd54` before any change (77 Cadet and camera tests).
- **After:** `tests/test_cricket_cadets.py` (10), `tests/test_cricket_cadets_judgment.py` (12),
  `tests/test_cricket_cadets_live.py` (3, real host, sign-in enforced, stopped and started again),
  `tests/test_camera_cadet_*.py` all pass. The live test: a walker showed under who the Cadets can see; don't film me
  left them out and was kept across a restart; refusals for a missing camera, someone not here, recording; an order
  waiting on a person who left made Jeremy Cricket ask on the host line with a button per choice, a guest's press was
  refused, the director's answer was carried out; a Cadet on one camera refused a switch.
- Full test folder: see the run recorded at the end of this file.

## Not tested, and why

- The panel in a browser: no browser can be installed in this workspace (Chromium downloads are blocked).
- A real rendered person followed by the native renderer: it needs the renderer on the owner's laptop. Following was
  checked with the runtime and a stand-in renderer. `status()["rendered_picture_checked"]` stays false.
- The -35 dBFS talking threshold against real microphones, and a guest's real microphone through the audio
  invitation (the level hook was checked with numbers).
- Windows, a phone, a screen reader.

## What the program still can't do (the related, separate shortcomings)

- People walking the pub rooms have a place in a picture, not in the stage's metres, so a camera can follow only a
  stage actor in a metre-calibrated scene today. Nothing in the app feeds real walkers onto the stage, and the native
  renderer doesn't draw walkers or stage actors.
- The AI performers' registry isn't live, so an AI counts only through the room conductor's speaking turn.
- Nothing reports posture, so "stands"/"sits" are refused.
- The manual has no "If something goes wrong" line that tells a Cadet which choice to take, so today it always asks.

## The owner's nine decisions: what was chosen until she says otherwise

1. Who may be seen: decided by the owner (below): everyone except whoever is in the dressing room; crew only when named.
2. Following stays rehearsal: owner-only orders, rehearsal cameras only.
3. Who orders: follow and frame the owner; cover, wide, decide, when, if the director and the owner.
4. Program by default; `on preview` keeps a Cadet's choices on preview.
5. Styles: talk_show, interview, calm (numbers above).
6. Condition words: talks, stops talking, moves, stops moving, comes in, leaves.
7. Jeremy Cricket asks on the host line; the director or the owner answers; 30 seconds; then the safe choice.
8. Loudness only, in memory for seconds, never words.
9. Camera Cadet built first; sound, lighting and slate wait for her order; a Cadet never records.

## Full test folder (RAN, 2026-12-14)

After the change: 4075 passed, 46 failed, 99 errors, 481 skipped (42 minutes). Every one of the 145 failures and
errors was run again on the old code (`fbffd54`): 144 fail there too (browser tests that can't get Chromium here, 2i
format and Foresight workspace tests, and others that were already failing). One,
`tests/test_pubpartner_backup_isolation.py::test_live_cartridge_memory_is_consistently_snapshotted`, failed only in
the long run: it counts every SQLite connection opened anywhere in the process and saw one extra. On the new code it
passes alone three times and with all the PubPartner tests before it, and it touches no Cadet code, so it is a timing
fluke of the long run, not a new failure. The PubPartner Alex vessel blob `96fa66a7…` is unchanged.

## Later the same day: only the dressing room is never filmed

The owner, 2026-12-13 (her words, unchanged): "That "don't film me" thing is unnecessary. You sign a waiver when you
enter the Pubcast studio. We're filming in there. You might be filmed. You might be recorded. That's what this place
is and does. You're entering a movie studio. And you fucking know it. And we'll have signs that remind people. The only
place that cannot be filmed is the dressing room. Everywhere else, I'm sorry, is fair game." Then: "And even in the
dressing room, we will keep the content of a conversation if it's run through Pubcast. We just won't record." And:
"That there's black box territory."

Changed:
- `modules/cadet_awareness.py`: `DontFilm` gone; `is_dressing_room(room)` (`dressing_room`, `dressing`,
  `avatar_foundry`, and each person's own `dressing_<16 hex>` from `modules/session_runtime.py`) decides who is left
  out; a person in the dressing room is left out even when an order names them. Do-not-disturb rooms are filmed.
- `modules/cricket_cadets.py`: the `/api/cricket/cadets/dont-film` routes are gone. `main.py`: no don't-film file and
  no do-not-disturb test for the Cadets. `static/cricket_line.js`: the Don't film me box is gone.
- Left in place, untouched: any `data/crickets/cadet_dont_film.json` already on disk (runtime data; nothing reads it
  now); the camera flag "private" (a camera marked private is still refused, as before this task); the recorder's own
  rule that the dressing room is never recorded (`modules/recording.py`, "dressing": "never").
- Conversation in the dressing room: the hub already keeps every room's chat log, the dressing room's included, so
  nothing changed for it. Whether it also goes into the Blackbox record is the Blackbox program's work, as the owner
  said; not done here.

Tested (RAN): before, on the code of the first push (`548e165`), the new tests fail (the judgment file can't load
`is_dressing_room`; the panel still has the box; the don't-film address still answers 200). After: the Cadet,
judgment, live and camera Cadet tests pass (51), including the real host: the owner walking in the dressing room is
left out and an order naming her is refused, a guest in the bar is filmed, the old address answers not found.

The checks no AI here could run (the panel in a browser, following with the renderer on the owner's laptop, talking
with real microphones, deciding with real people, Windows, a phone, a screen reader) are on `TESTS_A_PERSON_RUNS.md`
at the top of the repository, at the owner's word, December 13, 2026: "Just put it on the list of tests".
