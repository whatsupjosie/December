"""Cricket Cadets: bots that run a piece of studio equipment by following orders.

The user, 2026-12-13: "as part of the Cricket network, there are also the Cricket cadets, which are more advanced bots,
which are capable of autonomously running various bits of programmatic functions, such as operating a camera, following
directions, helping to switch according to how they are directed and according to styles that they are instructed to
follow. Basically, the shift is to follow orders. Complexities of orders."

The design already agreed (handoffs/CRICKET_CORPS_NETWORK_2026-12-03.md, CAMERA_CADET_INTEGRATION_2026-12-04.md):
"Cricket Cadet is an operational designation for a bot deployed to run equipment." Cadets report to Jeremy Cricket.
They act only through actions that already exist and are already authorised (the studio action registry, and the
Camera Cadet runtime for framing). Someone working the equipment by hand takes it back at once. Nothing is granted
automatically, and no model text is ever run as a command: an order is a list of plain steps a person wrote.

What a Cadet does here:
- It is put on a piece of equipment (the switcher) by the director or the owner. One Cadet per piece at a time.
- It is given an order: steps in order (put a camera on preview, take a camera to program, cut, hold, wait for the
  director's cue, frame a mark with a camera, let go of a camera), how many times to run them, and a style (cut or
  dissolve, how long a dissolve lasts, how long to hold each shot).
- It works the steps through the same studio actions the director's console uses. Every switch it makes is written in
  the security log with the Cadet as the one who did it and the person who gave the order.
- If anyone switches by hand while it is working, it lets go straight away and says so.
- If a step cannot be done, it stops. A wrong order (a camera that isn't there) is said to the director on the host
  line. A part of the system that isn't working is raised by Jeremy Cricket to Jeremy.
- An order that was running when the program stopped is not started again by itself.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

from .cameras import CameraSwitchEvent

logger = logging.getLogger(__name__)

EQUIPMENT = {"switcher": "The switcher"}
STEP_WORDS = {
    "preview": "Put a camera on preview",
    "program": "Take a camera to program",
    "cut": "Cut (swap program and preview)",
    "hold": "Hold for some seconds",
    "cue": "Wait for the director's cue",
    "frame": "Frame a mark with a camera (rehearsal cameras only, owner's orders)",
    "let_go": "Let go of a camera",
}
# How the order is written on the page, one step a line. The page sends the lines as they are; they are read here.
LINE_HELP = ["preview CAMERA", "program CAMERA (or: take CAMERA)", "cut", "hold SECONDS", "cue WHAT YOU'RE WAITING FOR",
             "frame CAMERA SCENE MARK [close_up|medium_shot|full_shot|wide_shot] [deliberate|smooth|whip|shaky]",
             "let go CAMERA"]
FRAMINGS = ("close_up", "medium_shot", "full_shot", "wide_shot")
PANS = ("deliberate", "smooth", "whip", "shaky")
TRANSITIONS = ("cut", "dissolve")

MAX_STEPS = 100
MAX_REPEAT = 50
MAX_HOLD = 600.0
MAX_DISSOLVE_MS = 4000          # the camera manager's own limit

RUNNING, WAITING_FOR_CUE, DONE, FAILED, LET_GO, STOPPED = (
    "running", "waiting_for_cue", "done", "failed", "let_go", "stopped")
STATE_WORDS = {RUNNING: "Working", WAITING_FOR_CUE: "Waiting for your cue", DONE: "Done", FAILED: "Stopped at a step",
               LET_GO: "Let go: someone switched by hand", STOPPED: "Stopped"}
RESTART_NOTE = "The program restarted while this order was running. Give it again to start over."


class CadetError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


class OrderProblem(Exception):
    """The order asked for something that isn't there or isn't allowed (said to the director, not to Jeremy)."""


def _name(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CadetError(400, "Give the Cadet a name.")
    value = " ".join(value.split())
    if len(value) > 40 or not all(ch.isalnum() or ch in " -_'." for ch in value):
        raise CadetError(400, "A Cadet's name is up to 40 letters, numbers, spaces, dashes or dots.")
    return value


def _camera(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 128:
        raise CadetError(400, "Name the camera.")
    return value.strip()


def _seconds(value: Any, what: str) -> float:
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        raise CadetError(400, f"{what} is a number of seconds.") from None
    if not math.isfinite(seconds) or not 0 <= seconds <= MAX_HOLD:
        raise CadetError(400, f"{what} is from 0 to {int(MAX_HOLD)} seconds.")
    return round(seconds, 2)


def read_lines(text: Any) -> List[Dict[str, Any]]:
    """The order as the director wrote it, one step a line, into steps. Blank lines and lines starting # are skipped."""
    if not isinstance(text, str):
        raise CadetError(400, "Write the order, one step a line.")
    steps: List[Dict[str, Any]] = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        words = line.split()
        verb = words[0].lower()
        rest = words[1:]
        if verb == "let" and rest and rest[0].lower() == "go":
            verb, rest = "let_go", rest[1:]
        elif verb == "take":
            verb = "program"
        elif verb == "wait" and rest and _number(rest[0]):
            verb = "hold"
        if verb in ("preview", "program", "let_go"):
            if len(rest) != 1:
                raise CadetError(400, f"Line {number}: say which camera, like \"{verb.replace('_', ' ')} cam_1\".")
            steps.append({"do": verb, "camera": rest[0]})
        elif verb == "cut":
            if rest:
                raise CadetError(400, f"Line {number}: cut takes nothing after it.")
            steps.append({"do": "cut"})
        elif verb == "hold":
            if len(rest) != 1:
                raise CadetError(400, f"Line {number}: say how many seconds, like \"hold 8\".")
            steps.append({"do": "hold", "seconds": rest[0]})
        elif verb == "cue":
            steps.append({"do": "cue", "note": " ".join(rest)})
        elif verb == "frame":
            if not 3 <= len(rest) <= 5:
                raise CadetError(400, f"Line {number}: frame CAMERA SCENE MARK, then a framing and a pan if you want.")
            step = {"do": "frame", "camera": rest[0], "scene": rest[1], "mark": rest[2]}
            for extra in rest[3:]:
                if extra in FRAMINGS:
                    step["framing"] = extra
                elif extra in PANS:
                    step["pan"] = extra
                else:
                    raise CadetError(400, f"Line {number}: \"{extra}\" is not a framing or a pan.")
            steps.append(step)
        else:
            raise CadetError(400, f"Line {number}: a Cadet doesn't know \"{words[0]}\". Steps: " + "; ".join(LINE_HELP))
    return steps


def _number(word: str) -> bool:
    try:
        float(word)
        return True
    except ValueError:
        return False


def check_order(steps: Any, style: Any, repeat: Any, may_frame: bool) -> Dict[str, Any]:
    """The order, checked whole before anything moves. Returns the steps, style and repeat as they will be run."""
    if not isinstance(steps, list) or not steps:
        raise CadetError(400, "An order needs at least one step.")
    if len(steps) > MAX_STEPS:
        raise CadetError(400, f"An order is up to {MAX_STEPS} steps.")
    clean: List[Dict[str, Any]] = []
    for step in steps:
        if not isinstance(step, dict) or step.get("do") not in STEP_WORDS:
            raise CadetError(400, "Each step is one of: " + ", ".join(STEP_WORDS) + ".")
        kind = step["do"]
        if kind in ("preview", "program", "let_go"):
            clean.append({"do": kind, "camera": _camera(step.get("camera"))})
        elif kind == "cut":
            clean.append({"do": "cut"})
        elif kind == "hold":
            clean.append({"do": "hold", "seconds": _seconds(step.get("seconds"), "A hold")})
        elif kind == "cue":
            clean.append({"do": "cue", "note": " ".join(str(step.get("note") or "").split())[:120]})
        else:
            if not may_frame:
                raise CadetError(403, "Only the owner may order a Cadet to frame a camera; framing is still rehearsal.")
            framing = step.get("framing") or "medium_shot"
            pan = step.get("pan") or "smooth"
            if framing not in FRAMINGS or pan not in PANS:
                raise CadetError(400, "Framing is " + ", ".join(FRAMINGS) + "; pan is " + ", ".join(PANS) + ".")
            scene, mark = str(step.get("scene") or "").strip(), str(step.get("mark") or "").strip()
            if not scene or not mark or len(scene) > 128 or len(mark) > 128:
                raise CadetError(400, "Framing needs a scene and a mark.")
            clean.append({"do": "frame", "camera": _camera(step.get("camera")), "scene": scene, "mark": mark,
                          "framing": framing, "pan": pan})
    style = style if isinstance(style, dict) else {}
    transition = style.get("transition") or "cut"
    if transition not in TRANSITIONS:
        raise CadetError(400, "The style's transition is cut or dissolve.")
    dissolve_ms = style.get("dissolve_ms", 600)
    if isinstance(dissolve_ms, bool) or not isinstance(dissolve_ms, int) or not 0 <= dissolve_ms <= MAX_DISSOLVE_MS:
        raise CadetError(400, f"A dissolve is 0 to {MAX_DISSOLVE_MS} milliseconds.")
    hold_after = _seconds(style.get("hold_after_take", 0), "The hold after each take")
    if isinstance(repeat, bool) or not isinstance(repeat, int) or not 1 <= repeat <= MAX_REPEAT:
        raise CadetError(400, f"Run the order 1 to {MAX_REPEAT} times.")
    if repeat > 1 and not hold_after and not any(s["do"] in ("hold", "cue") for s in clean):
        # nothing in a round takes any time, so every round would flash past at once
        raise CadetError(400, "To run an order more than once, give it a hold, a cue or a hold after each take; "
                              "otherwise every round goes by in an instant.")
    return {"steps": clean, "repeat": repeat,
            "style": {"transition": transition, "dissolve_ms": dissolve_ms, "hold_after_take": hold_after}}


def step_words(step: Dict[str, Any]) -> str:
    kind = step["do"]
    if kind in ("preview", "program"):
        return f"{kind} {step['camera']}"
    if kind == "let_go":
        return f"let go {step['camera']}"
    if kind == "hold":
        return f"hold {step['seconds']:g}"
    if kind == "cue":
        return ("cue " + step["note"]).strip()
    if kind == "frame":
        return f"frame {step['camera']} {step['scene']} {step['mark']} {step['framing']} {step['pan']}"
    return kind


class CadetCorps:
    """The Cadets, their orders and the running of them. One running order per Cadet."""

    def __init__(self, db_path: Path, cameras: Any, perform: Callable[[str, Dict[str, Any], str], Dict[str, Any]],
                 log: Callable[[str, str, str, str], Any],
                 frame: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
                 let_go: Optional[Callable[[str], Any]] = None,
                 tell_director: Optional[Callable[[str, str], Awaitable[None]]] = None,
                 to_jeremy: Optional[Callable[[str, str, str], Awaitable[None]]] = None,
                 clock: Callable[[], float] = time.time,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep):
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.cameras, self.perform, self.log = cameras, perform, log
        self.frame, self.let_go_camera = frame, let_go
        self.tell_director, self.to_jeremy = tell_director, to_jeremy
        self.clock, self.sleep = clock, sleep
        self._tasks: Dict[str, asyncio.Task] = {}
        self._cues: Dict[str, asyncio.Event] = {}
        self._acting = False
        self._listener: Optional[int] = None
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS cadets (key TEXT PRIMARY KEY, name TEXT NOT NULL, equipment TEXT NOT NULL,
                    put_on_by TEXT NOT NULL, at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, cadet_key TEXT NOT NULL, cadet TEXT NOT NULL,
                    given_by TEXT NOT NULL, steps TEXT NOT NULL, style TEXT NOT NULL, repeat INTEGER NOT NULL,
                    state TEXT NOT NULL, at_step INTEGER NOT NULL DEFAULT 0, round INTEGER NOT NULL DEFAULT 1,
                    started REAL NOT NULL, ended REAL, note TEXT NOT NULL DEFAULT '');
            """)
            # An order that was running when the program stopped is not run again by itself.
            stale = db.execute("SELECT id, cadet FROM orders WHERE state IN (?, ?)", (RUNNING, WAITING_FOR_CUE)).fetchall()
            db.execute("UPDATE orders SET state = ?, ended = ?, note = ? WHERE state IN (?, ?)",
                       (STOPPED, self.clock(), RESTART_NOTE, RUNNING, WAITING_FOR_CUE))
        for row in stale:
            self.log("CADET_ORDER_STOPPED", "cadet:" + row["cadet"], row["cadet"], f"order={row['id']} reason=restart")

    def _db(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    # —— watching for someone switching by hand ——
    def start(self) -> None:
        if self._listener is None and self.cameras is not None:
            self._listener = self.cameras.subscribe(self._camera_changed)

    async def stop_all(self) -> None:
        if self._listener is not None:
            self.cameras.unsubscribe(self._listener)
            self._listener = None
        tasks = list(self._tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    def _camera_changed(self, event: Any) -> None:
        """Program or preview moved. If the Cadet didn't move it, someone is working the switcher by hand."""
        if self._acting or not isinstance(event, CameraSwitchEvent):
            return
        with self._db() as db:
            rows = db.execute("SELECT o.id, o.cadet, o.cadet_key FROM orders o JOIN cadets c ON c.key = o.cadet_key"
                              " WHERE c.equipment = 'switcher' AND o.state IN (?, ?)",
                              (RUNNING, WAITING_FOR_CUE)).fetchall()
        for row in rows:
            self._end(row["id"], LET_GO, "Someone switched by hand, so the Cadet let go of the switcher.")
            self.log("CADET_LET_GO", "cadet:" + row["cadet"], row["cadet"], f"order={row['id']} reason=switched_by_hand")
            task = self._tasks.pop(row["cadet_key"], None)
            if task is not None:
                task.cancel()

    # —— Cadets ——
    def put_on(self, name: Any, equipment: Any, by: str) -> Dict[str, Any]:
        name = _name(name)
        if equipment not in EQUIPMENT:
            raise CadetError(400, "A Cadet can run: " + ", ".join(EQUIPMENT) + ".")
        with self._db() as db:
            if db.execute("SELECT 1 FROM cadets WHERE key = ?", (name.casefold(),)).fetchone():
                raise CadetError(409, f"There is already a Cadet called {name}.")
            busy = db.execute("SELECT name FROM cadets WHERE equipment = ?", (equipment,)).fetchone()
            if busy is not None:
                raise CadetError(409, f"Cadet {busy['name']} is on {EQUIPMENT[equipment].lower()}. "
                                      "Stand them down first.")
            db.execute("INSERT INTO cadets (key, name, equipment, put_on_by, at) VALUES (?,?,?,?,?)",
                       (name.casefold(), name, equipment, by, self.clock()))
        self.log("CADET_PUT_ON", by, "cadet:" + name, f"equipment={equipment}")
        return self.cadet(name)

    def _cadet_row(self, name: Any) -> sqlite3.Row:
        key = str(name or "").strip().casefold()
        with self._db() as db:
            row = db.execute("SELECT * FROM cadets WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise CadetError(404, "There is no Cadet by that name.")
        return row

    def cadet(self, name: Any) -> Dict[str, Any]:
        row = self._cadet_row(name)
        with self._db() as db:
            orders = [self._order_out(o) for o in db.execute(
                "SELECT * FROM orders WHERE cadet_key = ? ORDER BY started DESC LIMIT 5", (row["key"],))]
        current = next((o for o in orders if o["state"] in (RUNNING, WAITING_FOR_CUE)), None)
        return {"name": row["name"], "equipment": row["equipment"], "equipment_words": EQUIPMENT[row["equipment"]],
                "put_on_by": row["put_on_by"], "at": row["at"], "current": current, "recent": orders}

    def stand_down(self, name: Any, by: str) -> None:
        row = self._cadet_row(name)
        self._halt(row, by, "Stood down.")
        with self._db() as db:
            db.execute("DELETE FROM cadets WHERE key = ?", (row["key"],))
        self.log("CADET_STOOD_DOWN", by, "cadet:" + row["name"], f"equipment={row['equipment']}")

    def all(self) -> List[Dict[str, Any]]:
        with self._db() as db:
            names = [r["name"] for r in db.execute("SELECT name FROM cadets ORDER BY at")]
        return [self.cadet(n) for n in names]

    # —— orders ——
    @staticmethod
    def _order_out(row: sqlite3.Row) -> Dict[str, Any]:
        steps = json.loads(row["steps"])
        return {"id": row["id"], "cadet": row["cadet"], "given_by": row["given_by"], "steps": steps,
                "lines": [step_words(s) for s in steps], "style": json.loads(row["style"]), "repeat": row["repeat"],
                "state": row["state"], "state_words": STATE_WORDS[row["state"]], "at_step": row["at_step"],
                "round": row["round"], "started": row["started"], "ended": row["ended"], "note": row["note"]}

    def order(self, order_id: str) -> Dict[str, Any]:
        with self._db() as db:
            row = db.execute("SELECT * FROM orders WHERE id = ?", (str(order_id),)).fetchone()
        if row is None:
            raise CadetError(404, "There is no such order.")
        return self._order_out(row)

    def give(self, name: Any, by: str, steps: Any, style: Any, repeat: Any, may_frame: bool) -> Dict[str, Any]:
        row = self._cadet_row(name)
        checked = check_order(steps, style, repeat, may_frame)
        if any(s["do"] == "frame" for s in checked["steps"]) and self.frame is None:
            raise CadetError(409, "Framing isn't available in this program.")
        if any(s["do"] == "let_go" for s in checked["steps"]) and self.let_go_camera is None:
            raise CadetError(409, "Letting go of a camera isn't available in this program.")
        with self._db() as db:
            if db.execute("SELECT 1 FROM orders WHERE cadet_key = ? AND state IN (?, ?)",
                          (row["key"], RUNNING, WAITING_FOR_CUE)).fetchone():
                raise CadetError(409, f"Cadet {row['name']} is already following an order. Stop it first.")
            order_id = "O-" + secrets.token_hex(5)
            db.execute("INSERT INTO orders (id, cadet_key, cadet, given_by, steps, style, repeat, state, started)"
                       " VALUES (?,?,?,?,?,?,?,?,?)",
                       (order_id, row["key"], row["name"], by, json.dumps(checked["steps"]),
                        json.dumps(checked["style"]), checked["repeat"], RUNNING, self.clock()))
        self.log("CADET_ORDER", by, "cadet:" + row["name"],
                 f"order={order_id} steps={len(checked['steps'])} repeat={checked['repeat']}"
                 f" transition={checked['style']['transition']}")
        self._cues[row["key"]] = asyncio.Event()
        self._tasks[row["key"]] = asyncio.get_running_loop().create_task(self._run(order_id, row["key"], row["name"]))
        return self.order(order_id)

    def cue(self, name: Any, by: str) -> Dict[str, Any]:
        row = self._cadet_row(name)
        with self._db() as db:
            waiting = db.execute("SELECT id FROM orders WHERE cadet_key = ? AND state = ?",
                                 (row["key"], WAITING_FOR_CUE)).fetchone()
        event = self._cues.get(row["key"])
        if waiting is None or event is None:
            raise CadetError(409, f"Cadet {row['name']} isn't waiting for a cue.")
        self.log("CADET_CUE", by, "cadet:" + row["name"], f"order={waiting['id']}")
        event.set()
        return self.order(waiting["id"])

    def halt(self, name: Any, by: str) -> Dict[str, Any]:
        row = self._cadet_row(name)
        order_id = self._halt(row, by, "Stopped by " + by + ".")
        if order_id is None:
            raise CadetError(409, f"Cadet {row['name']} isn't following an order.")
        return self.order(order_id)

    def _halt(self, row: sqlite3.Row, by: str, note: str) -> Optional[str]:
        with self._db() as db:
            current = db.execute("SELECT id FROM orders WHERE cadet_key = ? AND state IN (?, ?)",
                                 (row["key"], RUNNING, WAITING_FOR_CUE)).fetchone()
        if current is None:
            return None
        self._end(current["id"], STOPPED, note)
        self.log("CADET_ORDER_STOPPED", by, "cadet:" + row["name"], f"order={current['id']}")
        task = self._tasks.pop(row["key"], None)
        if task is not None:
            task.cancel()
        return current["id"]

    def _set(self, order_id: str, **fields: Any) -> None:
        with self._db() as db:
            db.execute("UPDATE orders SET " + ", ".join(f"{k} = ?" for k in fields) + " WHERE id = ?",
                       (*fields.values(), order_id))

    def _end(self, order_id: str, state: str, note: str) -> None:
        """Ends an order that is still going; an order that already ended stays as it ended."""
        with self._db() as db:
            db.execute("UPDATE orders SET state = ?, ended = ?, note = ? WHERE id = ? AND state IN (?, ?)",
                       (state, self.clock(), note, order_id, RUNNING, WAITING_FOR_CUE))

    def _still_going(self, order_id: str) -> bool:
        with self._db() as db:
            row = db.execute("SELECT state FROM orders WHERE id = ?", (order_id,)).fetchone()
        return row is not None and row["state"] in (RUNNING, WAITING_FOR_CUE)

    def _switch(self, action_id: str, body: Dict[str, Any], actor: str) -> Dict[str, Any]:
        self._acting = True
        try:
            return self.perform(action_id, body, actor)
        finally:
            self._acting = False

    async def _run(self, order_id: str, key: str, name: str) -> None:
        order = self.order(order_id)
        style, actor = order["style"], "cadet:" + name
        dissolve = ({"type": "dissolve", "duration_ms": style["dissolve_ms"]}
                    if style["transition"] == "dissolve" and style["dissolve_ms"] else None)
        number, step = 0, None
        try:
            for round_no in range(1, order["repeat"] + 1):
                for number, step in enumerate(order["steps"], 1):
                    # give way after every step, so the program keeps answering and a hand on the switcher is seen
                    # between two switches, however short the order's holds are
                    await asyncio.sleep(0)
                    if not self._still_going(order_id):
                        return
                    self._set(order_id, at_step=number, round=round_no)
                    kind = step["do"]
                    if kind == "hold":
                        await self.sleep(step["seconds"])
                    elif kind == "cue":
                        event = self._cues.setdefault(key, asyncio.Event())
                        event.clear()
                        self._set(order_id, state=WAITING_FOR_CUE)
                        await event.wait()
                        if not self._still_going(order_id):
                            return
                        self._set(order_id, state=RUNNING)
                    elif kind in ("preview", "program", "cut"):
                        action = {"preview": "camera.switch.preview", "program": "camera.switch.program",
                                  "cut": "camera.cut"}[kind]
                        body: Dict[str, Any] = {"source_id": step["camera"]} if kind != "cut" else {}
                        if dissolve and kind != "preview":
                            body["transition"] = dict(dissolve)
                        try:
                            self._switch(action, body, actor)
                        except (ValueError, KeyError) as exc:
                            raise OrderProblem(str(exc)) from None
                        self.log("CADET_SWITCH", actor, step.get("camera", "program"),
                                 f"order={order_id} step={number} action={action} given_by={order['given_by']}")
                        if kind != "preview" and style["hold_after_take"]:
                            await self.sleep(style["hold_after_take"])
                    elif kind == "frame":
                        try:
                            self.frame(step["camera"], {"scene_id": step["scene"], "mark_id": step["mark"],
                                                        "framing": step["framing"], "pan_style": step["pan"]})
                        except (ValueError, KeyError) as exc:
                            raise OrderProblem(str(exc)) from None
                        self.log("CADET_FRAME", actor, step["camera"], f"order={order_id} step={number}")
                    elif kind == "let_go":
                        if self.let_go_camera is not None:
                            self.let_go_camera(step["camera"])
                        self.log("CADET_LET_GO_CAMERA", actor, step["camera"], f"order={order_id} step={number}")
            self._end(order_id, DONE, "")
            self.log("CADET_ORDER_DONE", actor, name, f"order={order_id}")
        except asyncio.CancelledError:
            raise
        except OrderProblem as exc:
            words = f"Step {number} ({step_words(step)}): {exc}"[:300]
            self._end(order_id, FAILED, words)
            self.log("CADET_STEP_FAILED", actor, name, f"order={order_id} step={number} kind=order")
            if self.tell_director is not None:
                await self.tell_director(order_id, f"Cadet {name} stopped. {words} The order is under Cadets in "
                                                   "the Cricket panel.")
        except Exception as exc:                          # a part of the system, not the order
            logger.exception("Cadet %s could not finish order %s", name, order_id)
            words = f"Step {number} ({step_words(step) if step else 'start'}): {exc}"[:300]
            self._end(order_id, FAILED, words)
            self.log("CADET_STEP_FAILED", actor, name, f"order={order_id} step={number} kind=system")
            if self.to_jeremy is not None:
                await self.to_jeremy(order_id, f"Cadet {name} could not finish an order", words)
        finally:
            if self._tasks.get(key) is asyncio.current_task():
                self._tasks.pop(key, None)


class PutOn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    equipment: str = "switcher"


class Order(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Optional[str] = None
    steps: Optional[List[Dict[str, Any]]] = None
    style: Dict[str, Any] = {}
    repeat: int = 1


def create_cadet_router(corps: CadetCorps, viewer: Callable[[Dict[str, Any]], Any], cameras: Any):
    """/api/cricket/cadets. The director (whoever holds open_production) and the owner put Cadets on equipment and
    give them orders. Nobody else sees them."""
    from fastapi import APIRouter, Depends, HTTPException

    from .route_security import current_identity

    router = APIRouter(prefix="/api/cricket/cadets", tags=["Cricket Cadets"])

    def directing(identity: Dict[str, Any]) -> Dict[str, Any]:
        if not identity.get("authenticated"):
            raise HTTPException(401, "Sign in first.")
        seen = viewer(identity)
        if not (seen.is_owner or "open_production" in seen.reach):
            raise HTTPException(403, "Only the director and the owner give Cadets their orders.")
        return {"user": str(identity["user_id"]), "owner": bool(seen.is_owner)}

    def answer(fn, *args):
        try:
            return fn(*args)
        except CadetError as exc:
            raise HTTPException(exc.status, exc.message) from None

    @router.get("")
    async def everything(identity: Dict[str, Any] = Depends(current_identity)):
        who = directing(identity)
        cams = [{"id": s.source_id, "name": s.name} for s in cameras.list_sources() if not getattr(s, "is_private", False)]
        program, preview = cameras.get_program_source(), cameras.get_preview_source()
        return {"cadets": corps.all(), "equipment": EQUIPMENT, "steps": STEP_WORDS, "lines": LINE_HELP,
                "transitions": list(TRANSITIONS), "cameras": cams, "may_frame": who["owner"],
                "program": program.source_id if program else None, "preview": preview.source_id if preview else None}

    @router.post("")
    async def put_on(body: PutOn, identity: Dict[str, Any] = Depends(current_identity)):
        who = directing(identity)
        return answer(corps.put_on, body.name, body.equipment, who["user"])

    @router.post("/{name}/orders")
    async def give(name: str, body: Order, identity: Dict[str, Any] = Depends(current_identity)):
        who = directing(identity)
        if (body.text is None) == (body.steps is None):
            raise HTTPException(400, "Write the order as lines, or send the steps, not both.")
        steps = answer(read_lines, body.text) if body.text is not None else body.steps
        return answer(corps.give, name, who["user"], steps, body.style, body.repeat, who["owner"])

    @router.post("/{name}/cue")
    async def cue(name: str, identity: Dict[str, Any] = Depends(current_identity)):
        return answer(corps.cue, name, directing(identity)["user"])

    @router.post("/{name}/stop")
    async def stop(name: str, identity: Dict[str, Any] = Depends(current_identity)):
        return answer(corps.halt, name, directing(identity)["user"])

    @router.post("/{name}/stand-down")
    async def stand_down(name: str, identity: Dict[str, Any] = Depends(current_identity)):
        answer(corps.stand_down, name, directing(identity)["user"])
        return {"ok": True}

    return router
