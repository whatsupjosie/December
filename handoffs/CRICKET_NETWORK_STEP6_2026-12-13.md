# Cricket network, step 6: Cricket Cadets that follow orders (2026-12-13)

For a cold reader. Branch: `main-assembly`. Task: "Build the Cricket network into PubCast". Written by Claude Opus 5.5. Step 5 is `handoffs/CRICKET_NETWORK_STEP5_2026-12-13.md`.

## What the user asked for (her words, unchanged)

2026-12-13: "as part of the Cricket network, there are also the Cricket cadets, which are more advanced bots, which are capable of autonomously running various bits of programmatic functions, such as operating a camera, following directions, helping to switch according to how they are directed and according to styles that they are instructed to follow. Basically, the shift is to follow orders. Complexities of orders."

Her brief for this step: "Cricket Cadets. Read the Camera Cadet design first."

From the design already agreed (`handoffs/CRICKET_CORPS_NETWORK_2026-12-03.md`, `handoffs/CAMERA_CADET_INTEGRATION_2026-12-04.md`): "Cricket Cadet is an operational designation for a bot deployed to run equipment." Cadets report to Jeremy Cricket. They act only through actions that already exist and are authorised. A person working the equipment by hand takes it back. Nothing is granted automatically, and model text never runs as a command.

## What now works, and where

| What | File |
|---|---|
| Cadets, orders and the running of them. A Cadet is put on the switcher (one per switcher). An order is a list of steps (preview, program, cut, hold, cue, frame, let go), run 1 to 50 times, with a style (cut or dissolve, dissolve length, hold after each take). The order is checked whole before anything moves. Steps run through the studio action registry, the same one the director's console calls. If program or preview moves and the Cadet didn't move it, the Cadet lets go at once. A camera that isn't there stops the order and is said to the director on the host line; a part of the program that fails is raised by Jeremy Cricket to Jeremy's intake. An order running when the program stopped is marked stopped and never resumed. Kept in `DATA_DIR/crickets/cadets.db`. | `modules/cricket_cadets.py` (`CadetCorps`, `read_lines`, `check_order`) |
| Routes under `/api/cricket/cadets`: list, put on, give an order (plain lines or steps), cue, stop, stand down. Only the owner, or whoever holds `open_production` (the director) in a session open now. Framing steps only from the owner, the same right as the existing Camera Cadet routes. | `modules/cricket_cadets.py` (`create_cadet_router`), `main.py` (startup wiring, `_cadet_frame`, `_cadet_tells_director`, `_cadet_to_jeremy`, shutdown) |
| A take to program and a cut through the studio action registry may now carry a dissolve (`transition`). The camera manager checks it before anything moves; without it nothing changes. | `modules/studio_console_actions.py` |
| The Cricket panel's **Cadets** section, for the director and the owner: put a Cadet on, write the order one step a line, choose the style, give it, cue, stop, stand down. Half-written orders survive the panel's refresh. | `static/cricket_line.js` (`renderCadets`, `composer`, `putOnForm`) |
| The security log names every Cadet line in words. | `static/positions.js` (`ACTIONS`) |
| Manual entry "Cricket Cadets: a bot on the switcher that follows your orders". ManualMap finds it (page /walk; controls Cricket and Cadets found). | `USER_MANUAL.md` |

Security log lines: `CADET_PUT_ON`, `CADET_ORDER`, `CADET_SWITCH` (actor `cadet:NAME`, details include `given_by=`), `CADET_CUE`, `CADET_FRAME`, `CADET_LET_GO_CAMERA`, `CADET_LET_GO` (switched by hand), `CADET_ORDER_DONE`, `CADET_ORDER_STOPPED` (including `reason=restart`), `CADET_STEP_FAILED` (`kind=order` or `kind=system`), `CADET_STOOD_DOWN`.

## How it was proved

- Before: `tests/test_cricket_cadets_live.py` and `tests/test_cricket_cadets.py` on the code without this step: the live test failed (404 on `/api/cricket/cadets`; the panel had no Cadets section) and the unit test could not import the module.
- After: both pass. `tests/test_cricket_cadets.py` (6 tests) runs the real camera manager and the real studio action registry: plain lines read and checked, a cue, dissolves on every take, repeats, switching by hand, a wrong camera to the director, a failing part to Jeremy, stop, stand down, and a restart that never runs the order. `tests/test_cricket_cadets_live.py` runs the real server with sign-in, stopped and started again; its steps are in the manual entry's Checked line.
- Run again alongside: camera broadcast, the Camera Cadet tests, shared switchers, studio console actions and routes, the Cricket line, Jeremy's queue, positions (128 passed).
- Not proved: the panel in a browser (none can be installed here); framing a real rehearsal camera (needs the native renderer and `PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL=1`); Windows.

## Choices Claude made that the user may change

- Who gives orders: the owner and the director (`open_production`). A host running a gathering does not, yet.
- Framing steps only on the owner's order, because the Camera Cadet it uses is owner-only rehearsal today.
- Cadets switch program and preview only. They never start or stop recording or touch audio: those console actions need a person's confirmation.
- Any hand on program or preview counts as taking the switcher back, even a change on preview alone.
- A wrong order (a camera that isn't there) is said to the director on the host line and is not raised to Jeremy. A failing part is raised to Jeremy as important, once per subject while it waits.
- The Cadets section lives in the Cricket panel (walking page and Host Line). The switcher page (/control, `static/control.html`) doesn't load the sign-in script the panel needs (`reach_auth.js`), so the panel was not added there.
- After a restart, an order is never started again by itself.

## Next

Step 7: automatic security and linked copies.
