# Cricket network, step 2: Jeremy Cricket's queue and Jeremy's intake (2026-12-13)

For a cold reader. Branch: `main-assembly`. Task: "Build the Cricket network into PubCast". Written by Claude Opus 5.5. Step 1 is `handoffs/CRICKET_NETWORK_STEP1_2026-12-13.md`.

## What the user asked for (her words, unchanged)

2026-12-13: "for answers that they do not have or more advanced questions that they need assistance with, that they can raise an item in the queue with Jeremy Cricket, who will then check to see if Jeremy Cricket is having some problem, and then raise it up to Jeremy Cricket, raise it up to Jeremy himself, who will then deal with the problem."

2026-12-04 (handoffs/CRICKET_PLAN_2026-12-04.md, section 8): "Jeremy's time is valuable. So typically Jeremy talks to other people. Other people don't talk directly to Jeremy, except for Alex and the pub manager and EP. You know, EP as the orchestrator and engine control operator and the AI. Most everyone else is filtered through by Jeremy Cricket, who helps determine the order of importance and urgency."

"So yeah, Jeremy Cricket should be able to look at the request and identify whether it's like, okay, this is a question for the host, this is a question for security, this is a question for the owner, this is a question for Jeremy."

"if you let the little tasks get buried, then you're still causing a systems crash because the system isn't working and nothing is happening."

## What now works, and where

| What | File |
|---|---|
| Jeremy Cricket's reading: a Help me or Ask for Jeremy request that the person's own Cricket did not answer goes to the host, security, the owner or Jeremy, with a reason. Security is read first. The word lists are Claude's [C]. Nothing the person sent to a named place (owner, security, host, password) is moved, and nothing that names someone. | `modules/jeremy_queue.py` (`route`) |
| Moving a request: a `routed` column on reports; who may read it follows the new place (the owner always). A request moved to security starts as important. Each move is a `CASE_ROUTED` line in the security log with the reason. The desk card says "Jeremy Cricket sent it to …". | `modules/cricket_line.py` (`CricketLine.route_to`, `jeremy_cricket_reads` in the router), `static/cricket_line.js` |
| Jeremy's intake: only Jeremy Cricket, Alex, the Pub Manager and E-Pete may add to it (`DIRECT`). Same open matter from the same sender is counted, not repeated. Ordered with the desk's own rule (`service_order`: crash first, a small item that has waited 20 s and an important one take turns). `JEREMY_INTAKE` and `JEREMY_DONE` lines in the security log. Kept in `data/crickets/jeremy_intake.db`; nothing is deleted. | `modules/jeremy_queue.py` (`JeremyIntake`) |
| Jeremy's first look: for a critical item he runs the Pub Manager's system check (`_pub_manager_raw_status`) and keeps it with the item; he says on the host line that something is waiting, never with anyone's words. | `main.py` (`_system_check_line`, `_jeremy_first_look`) |
| Done: the owner types what was done; a case line (who raised it, urgency, times, wait, outcome; no one's words) goes into Jeremy's SystemMemory, topic `cricket_case`, which the blueprint names the home of whole-copy cases. | `main.py` (`_jeremy_case`), `modules/jeremy_queue.case_line` |
| E-Pete to Jeremy: when the twin engine turns critical or reaches an emergency, E-Pete puts it in Jeremy's intake. | `modules/pete_enhanced.py` (`to_jeremy`, `_tell_jeremy`), `main.py` (`_e_pete_to_jeremy`, set before the engine starts) |
| The owner's **For Jeremy** section in the Cricket panel. | `static/cricket_line.js` (`renderJeremy`), GET `/api/cricket` (`jeremy`, owner only), GET `/api/cricket/jeremy`, POST `/api/cricket/jeremy/{id}/done` |

## How it was proved

- Before it went in: `tests/test_jeremy_queue.py`, 18 tests on the reading, who may raise to Jeremy, counting repeats, the order (crash first, a waited small item ahead of every important one, then an important one's turn), done, the case line, and E-Pete's message with the engine's own code (the engine not started).
- After it went in: `tests/test_jeremy_queue_live.py` on the real host (sign-in enforced, temporary data folder, real accounts): tampering went to security and a help-only moderator could not see it; an appeal went to the owner alone; a crash went to Jeremy, kept Jeremy's system check, stayed on the help desk, and Jeremy's host-line line carried no one's words; a guest was refused the intake; an empty Done was refused; Done went into SystemMemory; the security log had `CASE_ROUTED`, `JEREMY_INTAKE` and `JEREMY_DONE`.
- The existing Cricket line tests, on their own and on the real host, still pass (78 passed, 2 skipped for no browser). `tests/horizon_ref_epete_voxel_bridge_pass_1.py` fails here and on the unchanged branch alike: it needs the renderer running.
- Not proved: anything pressed in a browser (none can be installed here); E-Pete raising on a real running engine; Windows.

## Defaults the user may change

- Jeremy's intake is read and closed by the owner, because nothing else decides for Jeremy yet. Who else may read it is hers to say (it fits her first open decision, who approves privileges).
- The word lists in `route` are Claude's; add to them.

## Next

Step 3: the security log (reporter and subject apart, related-event highlighting, who may see it, the connection address recorded).
