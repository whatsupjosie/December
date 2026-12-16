"""Cricket Cadets: bots that run a piece of studio equipment by following orders.

The user, 2026-12-13: "as part of the Cricket network, there are also the Cricket cadets, which are more advanced bots,
which are capable of autonomously running various bits of programmatic functions, such as operating a camera, following
directions, helping to switch according to how they are directed and according to styles that they are instructed to
follow. Basically, the shift is to follow orders. Complexities of orders."

The design already agreed (handoffs/CRICKET_CORPS_NETWORK_2026-12-03.md, CAMERA_CADET_INTEGRATION_2026-12-04.md):
"Cricket Cadet is an operational designation for a bot deployed to run equipment." Cadets report to Jeremy Cricket.
They act only through actions that already exist and are already authorised (the studio action registry, and the
Camera Cadet runtime for framing and following). Someone working the equipment by hand takes it back at once. Nothing
is granted automatically, and no model text is ever run as a command: an order is a list of plain steps a person wrote.

What a Cadet does here:
- It is put on a piece of equipment by the director or the owner: the switcher, or one camera. One Cadet per piece at a
  time, so several Cadets can work one show (the plan, step 8).
- It is given an order: steps in order, how many times to run them, and a style (cut or dissolve, how long a dissolve
  lasts, how long to hold each shot). Steps: put a camera on preview, take a camera to program, cut, hold, wait for the
  director's cue, frame a mark with a camera, follow a person with a camera, say which camera shows whom (and which is
  the wide shot), decide the shot itself in a named style, do something when someone talks, moves, comes in or leaves,
  and let go of a camera.
- The whole order is checked before anything moves: every camera and every person it names must be there (step 1a).
- It works the steps through the same studio actions the director's console uses. Every switch and every choice it
  makes is written in the security log with the Cadet as the one who did it and the person who gave the order; a
  choice it made itself is written in plain words ("cut to cam_2: Dana is talking").
- If anyone switches by hand while it is working, or moves a camera it is driving, it lets go straight away.
- When it is unsure in the middle of an order (it lost the person it follows, a camera went away, the person it waits
  for left) it looks in the user manual first, then asks Jeremy Cricket on the host line with the choices it can take,
  holds a safe shot while it waits, and carries on with the answer. Nobody answering in time is said to the director,
  and it takes the safe choice (the plan, step 7).
- A part of the system that isn't working is raised by Jeremy Cricket to Jeremy.
- It never starts or stops recording. An order that was running when the program stopped is not started again by
  itself.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Iterator, List, Mapping, Optional, Tuple

from pydantic import BaseModel, ConfigDict, StrictInt

logger = logging.getLogger(__name__)

EQUIPMENT = {"switcher": "The switcher"}
CAMERA_EQUIPMENT = "camera:"          # "camera:<camera id>": a Cadet on one camera of its own
STEP_WORDS = {
    "preview": "Put a camera on preview",
    "program": "Take a camera to program",
    "cut": "Cut (swap program and preview)",
    "hold": "Hold for some seconds",
    "cue": "Wait for the director's cue",
    "frame": "Frame a mark with a camera (rehearsal cameras only, owner's orders)",
    "let_go": "Let go of a camera",
    "follow": "Follow a person with a camera (rehearsal cameras only, owner's orders)",
    "cover": "Say which camera shows a person",
    "wide": "Say which camera is the wide shot",
    "decide": "Choose the shot itself, in a style",
    "when": "Wait until someone talks, moves, comes in or leaves, then do steps",
    "if": "Do steps only if someone is talking, moving, here or gone right now",
}
# How the order is written on the page, one step a line. The page sends the lines as they are; they are read here.
LINE_HELP = ["preview CAMERA", "program CAMERA (or: take CAMERA)", "cut", "hold SECONDS", "cue WHAT YOU'RE WAITING FOR",
             "frame CAMERA SCENE MARK [close_up|medium_shot|full_shot|wide_shot] [deliberate|smooth|whip|shaky]",
             "let go CAMERA",
             "follow CAMERA PERSON [framing] [pan] [until cue]",
             "cover CAMERA PERSON", "wide CAMERA",
             "decide [talk_show|interview|calm] [on preview] [main PERSON] [for N seconds|minutes] [until cue]",
             "when PERSON talks|stops talking|moves|stops moving|comes in|leaves: STEP; STEP",
             "if PERSON talks|stops talking|moves|stops moving|comes in|leaves: STEP; STEP"]
FRAMINGS = ("close_up", "medium_shot", "full_shot", "wide_shot")
PANS = ("deliberate", "smooth", "whip", "shaky")
TRANSITIONS = ("cut", "dissolve")
# The styles a Cadet decides the shot in (the plan, step 5). Each is a short set of numbers. talk_show is what the
# program's AutonomousDirector (modules/director_engine.py) does today. The names and numbers are a starting proposal:
# the owner has not chosen them yet.
STYLES: Dict[str, Dict[str, Any]] = {
    "talk_show": {"words": "Cuts to whoever is talking, goes wide when two talk at once or after 4 seconds of quiet, "
                           "holds each shot at least 2.5 seconds.",
                  "hold": 2.5, "silence": 4.0, "overlap": "wide", "on_silence": "wide"},
    "interview": {"words": "Stays on whoever was talking through quiet and through people talking over each other; "
                           "holds each shot at least 4 seconds.",
                  "hold": 4.0, "silence": 4.0, "overlap": "stay", "on_silence": "stay"},
    "calm": {"words": "Like talk_show, but slower: holds each shot at least 6 seconds and goes wide after 8 seconds "
                      "of quiet.",
             "hold": 6.0, "silence": 8.0, "overlap": "wide", "on_silence": "wide"},
}
CONDITIONS = {"talks": "talks", "is talking": "talks", "starts talking": "talks", "speaks": "talks",
              "stops talking": "stops talking", "moves": "moves", "is moving": "moves", "starts moving": "moves",
              "stops moving": "stops moving", "comes in": "comes in", "arrives": "comes in", "is here": "comes in",
              "leaves": "leaves", "is gone": "leaves"}
NOT_KNOWN = ("stands", "stands up", "sits", "sits down", "is standing", "is sitting", "looks", "smiles", "waves")
SUB_STEPS = ("preview", "program", "cut", "hold", "frame", "let_go", "follow", "cover", "wide")
CAMERA_STEPS = ("frame", "follow", "let_go")       # steps that drive a camera itself

MAX_STEPS = 100
MAX_SUB_STEPS = 10
MAX_REPEAT = 50
MAX_HOLD = 600.0
MAX_DECIDE = 4 * 3600.0
MAX_DISSOLVE_MS = 4000          # the camera manager's own limit
TICK = 0.1                      # how often a Cadet that is watching or deciding looks again
HELP_AFTER = 5.0                # a followed person lost this long: the Cadet asks for help
HELP_WAIT = 30.0                # how long it waits for an answer before it tells the director and takes the safe choice

RUNNING, WAITING_FOR_CUE, WAITING_FOR_HELP, DONE, FAILED, LET_GO, STOPPED = (
    "running", "waiting_for_cue", "waiting_for_help", "done", "failed", "let_go", "stopped")
ACTIVE = (RUNNING, WAITING_FOR_CUE, WAITING_FOR_HELP)
STATE_WORDS = {RUNNING: "Working", WAITING_FOR_CUE: "Waiting for your cue", WAITING_FOR_HELP: "Waiting for help",
               DONE: "Done", FAILED: "Stopped at a step", LET_GO: "Let go: someone took it back by hand",
               STOPPED: "Stopped"}
RESTART_NOTE = "The program restarted while this order was running. Give it again to start over."
HAND_ON_CAMERA = "Someone moved the camera by hand."


class CadetError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


class OrderProblem(Exception):
    """The order asked for something that isn't there or isn't allowed (said to the director, not to Jeremy)."""


class _StopOrder(Exception):
    """The director, by answering a Cadet's question, chose to stop the order."""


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


def _person(value: Any) -> str:
    value = " ".join(str(value or "").split())
    if not value or len(value) > 80:
        raise CadetError(400, "Name the person.")
    return value


def _seconds(value: Any, what: str, most: float = MAX_HOLD) -> float:
    if isinstance(value, bool):
        raise CadetError(400, f"{what} is a number of seconds.")
    try:
        seconds = float(value)
    except (TypeError, ValueError, OverflowError):
        raise CadetError(400, f"{what} is a number of seconds.") from None
    if not math.isfinite(seconds) or not 0 <= seconds <= most:
        raise CadetError(400, f"{what} is from 0 to {int(most)} seconds.")
    return round(seconds, 2)


def _number(word: str) -> bool:
    try:
        return math.isfinite(float(word))
    except ValueError:
        return False


def read_lines(text: Any) -> List[Dict[str, Any]]:
    """The order as the director wrote it, one step a line, into steps. Blank lines and lines starting # are skipped."""
    if not isinstance(text, str):
        raise CadetError(400, "Write the order, one step a line.")
    steps: List[Dict[str, Any]] = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        step = _read_step(line, number, top=True)
        step["line"] = number                      # so a refusal can say which line the director wrote it on
        steps.append(step)
    return steps


def _strip_until_cue(words: List[str]) -> Tuple[List[str], bool]:
    if len(words) >= 2 and words[-2].lower() == "until" and words[-1].lower() == "cue":
        return words[:-2], True
    return words, False


def _read_step(line: str, number: int, top: bool) -> Dict[str, Any]:
    words = line.split()
    verb = words[0].lower()
    rest = words[1:]
    if verb == "let" and rest and rest[0].lower() == "go":
        verb, rest = "let_go", rest[1:]
    elif verb == "take":
        verb = "program"
    elif verb == "wait" and rest and _number(rest[0]):
        verb = "hold"
    elif verb == "style":
        verb = "decide"
    if verb in ("record", "recording", "rec", "stop_recording") or (verb == "start" and rest[:1] == ["recording"]):
        raise CadetError(400, f"Line {number}: a Cadet never starts or stops recording. That stays with a person.")
    if verb in ("preview", "program", "let_go", "wide"):
        if len(rest) != 1:
            raise CadetError(400, f"Line {number}: say which camera, like \"{verb.replace('_', ' ')} cam_1\".")
        return {"do": verb, "camera": rest[0]}
    if verb == "cut":
        if rest:
            raise CadetError(400, f"Line {number}: cut takes nothing after it.")
        return {"do": "cut"}
    if verb == "hold":
        if len(rest) != 1:
            raise CadetError(400, f"Line {number}: say how many seconds, like \"hold 8\".")
        return {"do": "hold", "seconds": rest[0]}
    if verb == "cue":
        if not top:
            raise CadetError(400, f"Line {number}: a cue can't go inside a when or an if.")
        return {"do": "cue", "note": " ".join(rest)}
    if verb == "frame":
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
        return step
    if verb == "follow":
        rest, until = _strip_until_cue(rest)
        if until and not top:
            raise CadetError(400, f"Line {number}: \"until cue\" can't go inside a when or an if.")
        step: Dict[str, Any] = {"do": "follow"}
        while rest and (rest[-1] in FRAMINGS or rest[-1] in PANS):
            step["framing" if rest[-1] in FRAMINGS else "pan"] = rest.pop()
        if not rest:
            raise CadetError(400, f"Line {number}: say who to follow, like \"follow cam_1 Dana\".")
        step["target"] = " ".join(rest)            # the camera, then the person; which is which is settled when given
        if until:
            step["until"] = "cue"
        return step
    if verb == "cover":
        if len(rest) < 2:
            raise CadetError(400, f"Line {number}: cover CAMERA PERSON, like \"cover cam_2 Dana\".")
        return {"do": "cover", "camera": rest[0], "person": " ".join(rest[1:])}
    if verb == "decide":
        if not top:
            raise CadetError(400, f"Line {number}: decide can't go inside a when or an if.")
        return _read_decide(rest, number)
    if verb in ("when", "if"):
        if not top:
            raise CadetError(400, f"Line {number}: a {verb} can't go inside another when or if.")
        return _read_condition(verb, line[len(words[0]):].strip(), number)
    raise CadetError(400, f"Line {number}: a Cadet doesn't know \"{words[0]}\". Steps: " + "; ".join(LINE_HELP))


def _read_decide(rest: List[str], number: int) -> Dict[str, Any]:
    step: Dict[str, Any] = {"do": "decide", "style": "talk_show"}
    words = list(rest)
    if words and words[0].lower() in STYLES:
        step["style"] = words.pop(0).lower()
    elif words and words[0].lower() not in ("on", "main", "for", "until"):
        raise CadetError(400, f"Line {number}: \"{words[0]}\" is not a style. Styles: " + ", ".join(STYLES) + ".")
    while words:
        word = words.pop(0).lower()
        if word == "on" and words and words[0].lower() == "preview":
            words.pop(0)
            step["preview"] = True
        elif word == "until" and words and words[0].lower() == "cue":
            words.pop(0)
            step["until"] = "cue"
        elif word == "for" and len(words) >= 2 and _number(words[0]):
            amount, unit = float(words.pop(0)), words.pop(0).lower().rstrip("s")
            if unit not in ("second", "sec", "minute", "min"):
                raise CadetError(400, f"Line {number}: say seconds or minutes, like \"for 5 minutes\".")
            step["seconds"] = amount * (60 if unit in ("minute", "min") else 1)
        elif word == "main":
            name = []
            while words and words[0].lower() not in ("on", "for", "until"):
                name.append(words.pop(0))
            if not name:
                raise CadetError(400, f"Line {number}: say who the main subject is, like \"main Dana\".")
            step["main"] = " ".join(name)
        else:
            raise CadetError(400, f"Line {number}: decide STYLE, then on preview, main PERSON, for N minutes or "
                                  "until cue if you want.")
    return step


def _read_condition(verb: str, text: str, number: int) -> Dict[str, Any]:
    if ":" not in text:
        raise CadetError(400, f"Line {number}: write {verb} PERSON talks: STEP; STEP (with a colon).")
    head, tail = text.split(":", 1)
    head = " ".join(head.split())
    lowered = head.casefold()
    for words in NOT_KNOWN:
        if lowered.endswith(" " + words):
            raise CadetError(400, f"Line {number}: a Cadet can't tell yet whether someone {words}. Nothing in the "
                                  "program reports it. It can tell talks, stops talking, moves, stops moving, comes in "
                                  "and leaves.")
    event, person = None, ""
    for words in sorted(CONDITIONS, key=len, reverse=True):
        if lowered.endswith(" " + words):
            event, person = CONDITIONS[words], head[: -len(words)].strip()
            break
    if event is None or not person:
        raise CadetError(400, f"Line {number}: say who and what, like \"{verb} Dana talks: take cam_2\". It knows: "
                              "talks, stops talking, moves, stops moving, comes in, leaves.")
    parts = [p.strip() for p in tail.replace(",", ";").split(";") if p.strip()]
    if not parts:
        raise CadetError(400, f"Line {number}: say what to do after the colon.")
    if len(parts) > MAX_SUB_STEPS:
        raise CadetError(400, f"Line {number}: up to {MAX_SUB_STEPS} steps after a {verb}.")
    return {"do": verb, "person": person, "event": event, "then": [_read_step(p, number, top=False) for p in parts]}


def _clean_step(step: Any, may_drive: bool, top: bool = True) -> Dict[str, Any]:
    if (not isinstance(step, dict) or not isinstance(step.get("do"), str)
            or step["do"] not in STEP_WORDS):
        raise CadetError(400, "Each step is one of: " + ", ".join(STEP_WORDS) + ".")
    kind = step["do"]
    if not top and kind not in SUB_STEPS:
        raise CadetError(400, f"A {kind} step can't go inside a when or an if.")
    until = step.get("until")
    if until is not None and (kind not in ("follow", "decide") or until != "cue" or not top):
        raise CadetError(400, "Until cue is only valid for a top-level follow or decide step.")
    out: Dict[str, Any]
    if kind in ("preview", "program", "let_go", "wide"):
        out = {"do": kind, "camera": _camera(step.get("camera"))}
    elif kind == "cut":
        out = {"do": "cut"}
    elif kind == "hold":
        out = {"do": "hold", "seconds": _seconds(step.get("seconds"), "A hold")}
    elif kind == "cue":
        out = {"do": "cue", "note": " ".join(str(step.get("note") or "").split())[:120]}
    elif kind == "frame":
        if not may_drive:
            raise CadetError(403, "Only the owner may order a Cadet to frame a camera; framing is still rehearsal.")
        framing = step.get("framing") or "medium_shot"
        pan = step.get("pan") or "smooth"
        if framing not in FRAMINGS or pan not in PANS:
            raise CadetError(400, "Framing is " + ", ".join(FRAMINGS) + "; pan is " + ", ".join(PANS) + ".")
        scene, mark = str(step.get("scene") or "").strip(), str(step.get("mark") or "").strip()
        if not scene or not mark or len(scene) > 128 or len(mark) > 128:
            raise CadetError(400, "Framing needs a scene and a mark.")
        out = {"do": "frame", "camera": _camera(step.get("camera")), "scene": scene, "mark": mark,
               "framing": framing, "pan": pan}
    elif kind == "follow":
        if not may_drive:
            raise CadetError(403, "Only the owner may order a Cadet to follow someone with a camera; following is "
                                  "still rehearsal.")
        framing = step.get("framing") or "medium_shot"
        pan = step.get("pan") or "smooth"
        if framing not in FRAMINGS or pan not in PANS:
            raise CadetError(400, "Framing is " + ", ".join(FRAMINGS) + "; pan is " + ", ".join(PANS) + ".")
        out = {"do": "follow", "framing": framing, "pan": pan}
        if step.get("person"):
            out["person"] = _person(step.get("person"))
            if step.get("camera"):
                out["camera"] = _camera(step.get("camera"))
        else:
            out["target"] = _person(step.get("target"))
        if step.get("until") == "cue":
            out["until"] = "cue"
    elif kind == "cover":
        out = {"do": "cover", "camera": _camera(step.get("camera")), "person": _person(step.get("person"))}
    elif kind == "decide":
        style = step.get("style", "talk_show")
        if not isinstance(style, str) or style not in STYLES:
            raise CadetError(400, "The styles are " + ", ".join(STYLES) + ".")
        preview = step.get("preview", False)
        if not isinstance(preview, bool):
            raise CadetError(400, "Preview must be true or false.")
        out = {"do": "decide", "style": style, "preview": preview}
        if step.get("main"):
            out["main"] = _person(step.get("main"))
        if step.get("seconds") is not None:
            out["seconds"] = _seconds(step.get("seconds"), "Deciding", MAX_DECIDE)
            if out["seconds"] <= 0:
                raise CadetError(400, "A timed decision needs a positive duration; omit it for an ongoing decision.")
        if step.get("until") == "cue":
            out["until"] = "cue"
    else:                                                   # when / if
        event = step.get("event")
        if not isinstance(event, str) or event not in CONDITIONS.values():
            raise CadetError(400, "A condition is talks, stops talking, moves, stops moving, comes in or leaves.")
        then = step.get("then")
        if not isinstance(then, list) or not then or len(then) > MAX_SUB_STEPS:
            raise CadetError(400, f"Give 1 to {MAX_SUB_STEPS} steps after the condition.")
        out = {"do": kind, "person": _person(step.get("person")), "event": event,
               "then": [_clean_step(s, may_drive, top=False) for s in then]}
    if isinstance(step.get("line"), int) and step["line"] > 0:
        out["line"] = step["line"]
    return out


def _takes_time(step: Dict[str, Any]) -> bool:
    return (step["do"] == "cue" or (step["do"] == "hold" and step["seconds"] > 0)
            or step.get("until") == "cue"
            or (step["do"] == "decide" and step.get("seconds", 0) > 0))


def check_order(steps: Any, style: Any, repeat: Any, may_frame: bool) -> Dict[str, Any]:
    """The order, checked whole before anything moves. Returns the steps, style and repeat as they will be run.
    may_frame: whoever gave it may drive a camera itself (frame and follow are still the owner's rehearsal)."""
    if not isinstance(steps, list) or not steps:
        raise CadetError(400, "An order needs at least one step.")
    if len(steps) > MAX_STEPS:
        raise CadetError(400, f"An order is up to {MAX_STEPS} steps.")
    clean = [_clean_step(step, may_frame) for step in steps]
    if style is not None and not isinstance(style, dict):
        raise CadetError(400, "Order style must be an object.")
    style = {} if style is None else style
    transition = style.get("transition") or "cut"
    if transition not in TRANSITIONS:
        raise CadetError(400, "The style's transition is cut or dissolve.")
    dissolve_ms = style.get("dissolve_ms", 600)
    if isinstance(dissolve_ms, bool) or not isinstance(dissolve_ms, int) or not 0 <= dissolve_ms <= MAX_DISSOLVE_MS:
        raise CadetError(400, f"A dissolve is 0 to {MAX_DISSOLVE_MS} milliseconds.")
    hold_after = _seconds(style.get("hold_after_take", 0), "The hold after each take")
    if isinstance(repeat, bool) or not isinstance(repeat, int) or not 1 <= repeat <= MAX_REPEAT:
        raise CadetError(400, f"Run the order 1 to {MAX_REPEAT} times.")
    paced_take = hold_after > 0 and any(s["do"] in ("program", "cut") for s in clean)
    if repeat > 1 and not paced_take and not any(_takes_time(s) for s in clean):
        # nothing in a round takes any time, so every round would flash past at once
        raise CadetError(400, "To run an order more than once, give it a hold, a cue or a hold after each take; "
                              "otherwise every round goes by in an instant.")
    return {"steps": clean, "repeat": repeat,
            "style": {"transition": transition, "dissolve_ms": dissolve_ms, "hold_after_take": hold_after}}


def step_words(step: Dict[str, Any]) -> str:
    kind = step["do"]
    if kind in ("preview", "program", "wide"):
        return f"{kind} {step['camera']}"
    if kind == "let_go":
        return f"let go {step['camera']}"
    if kind == "hold":
        return f"hold {step['seconds']:g}"
    if kind == "cue":
        return ("cue " + step["note"]).strip()
    if kind == "frame":
        return f"frame {step['camera']} {step['scene']} {step['mark']} {step['framing']} {step['pan']}"
    if kind == "follow":
        who = (f"{step['camera']} {step['person']}" if step.get("camera") else step.get("person")) \
            if step.get("person") else step.get("target", "")
        return f"follow {who} {step['framing']} {step['pan']}" + (" until cue" if step.get("until") else "")
    if kind == "cover":
        return f"cover {step['camera']} {step['person']}"
    if kind == "decide":
        return " ".join(["decide", step["style"]] + (["on preview"] if step.get("preview") else [])
                        + ([f"main {step['main']}"] if step.get("main") else [])
                        + ([f"for {step['seconds']:g} seconds"] if step.get("seconds") else [])
                        + (["until cue"] if step.get("until") else []))
    if kind in ("when", "if"):
        return f"{kind} {step['person']} {step['event']}: " + "; ".join(step_words(s) for s in step["then"])
    return kind


def _where(step: Dict[str, Any], number: int) -> str:
    return f"Line {step['line']}" if step.get("line") else f"Step {number}"


class _Run:
    """What a running order knows while it runs: which camera shows whom, which is the wide shot, the cameras it is
    following people with, and the choices it made itself."""

    def __init__(self, order: Dict[str, Any], key: str, name: str, camera: Optional[str]):
        self.order, self.key, self.name, self.own_camera = order, key, name, camera
        self.id = order["id"]
        self.coverage: Dict[str, str] = {}          # person key -> camera that shows them
        self.wide: Optional[str] = None
        self.follows: Dict[str, Tuple[str, str]] = {}    # camera -> (person key, name)
        self.frame_leases: Dict[str, Callable[[str], bool]] = {}
        self.asked: set = set()
        self.ending = False
        self.choices: List[str] = []
        self.live = ""


class CadetCorps:
    """The Cadets, their orders and the running of them. One running order per Cadet."""

    def __init__(self, db_path: Path, cameras: Any, perform: Callable[[str, Dict[str, Any], str], Dict[str, Any]],
                 log: Callable[[str, str, str, str], Any],
                 frame: Optional[Callable[..., Callable[[str], bool]]] = None,
                 let_go: Optional[Callable[[str], Any]] = None,
                 tell_director: Optional[Callable[[str, str], Awaitable[None]]] = None,
                 to_jeremy: Optional[Callable[[str, str, str], Awaitable[None]]] = None,
                 clock: Callable[[], float] = time.time,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
                 awareness: Any = None, follower: Any = None, manual: Any = None,
                 ask: Optional[Callable[[str, str, str, str, List[str]], Awaitable[None]]] = None,
                 help_wait: float = HELP_WAIT, help_after: float = HELP_AFTER):
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.cameras, self.perform, self.log = cameras, perform, log
        self.frame, self.let_go_camera = frame, let_go
        self.tell_director, self.to_jeremy = tell_director, to_jeremy
        self.clock, self.sleep = clock, sleep
        self.awareness, self.follower, self.manual, self.ask = awareness, follower, manual, ask
        self.help_wait, self.help_after = float(help_wait), float(help_after)
        self._tasks: Dict[str, asyncio.Task] = {}
        self._order_tasks: set[asyncio.Task] = set()
        # Runtime ownership is authoritative for local revocation, not a database lookup.
        self._order_claims: Dict[str, Tuple[str, str, str]] = {}
        self._pending_stops: Dict[str, Tuple[str, str, float]] = {}
        self._cues: Dict[str, asyncio.Event] = {}
        self._runs: Dict[str, _Run] = {}
        self._questions: Dict[str, Dict[str, Any]] = {}
        self._acting = False
        self._stopping = False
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
            have = {r["name"] for r in db.execute("PRAGMA table_info(orders)")}
            for column, kind in (("live", "TEXT NOT NULL DEFAULT ''"), ("choices", "TEXT NOT NULL DEFAULT '[]'"),
                                 ("question", "TEXT NOT NULL DEFAULT ''"), ("before_help", "TEXT NOT NULL DEFAULT ''")):
                if column not in have:
                    db.execute(f"ALTER TABLE orders ADD COLUMN {column} {kind}")
            # An order that was running when the program stopped is not run again by itself.
            marks = ",".join("?" * len(ACTIVE))
            stale = db.execute(f"SELECT id, cadet FROM orders WHERE state IN ({marks})", ACTIVE).fetchall()
            db.execute(f"UPDATE orders SET state = ?, ended = ?, note = ?, live = '', question = '' "
                       f"WHERE state IN ({marks})", (STOPPED, self.clock(), RESTART_NOTE, *ACTIVE))
        for row in stale:
            self.log("CADET_ORDER_STOPPED", "cadet:" + row["cadet"], row["cadet"], f"order={row['id']} reason=restart")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    # —— watching for someone switching by hand ——
    def start(self) -> None:
        self._stopping = False
        if self._listener is None and self.cameras is not None:
            self._listener = self.cameras.subscribe_switch_intent(self._switch_commanded)

    async def stop_all(self) -> None:
        self._stopping = True
        if self._listener is not None:
            self.cameras.unsubscribe_switch_intent(self._listener)
            self._listener = None
        tasks = list(self._order_tasks | set(self._tasks.values()))
        # Revoke live authority before attempting any persistence during shutdown.
        for key, (order_id, _name, _equipment) in list(self._order_claims.items()):
            self._revoke_order(key, order_id, STOPPED, "The program shut down.",
                               "The program shut down.", persist=False)
        for key, run in list(self._runs.items()):
            self._release_equipment(key, "The program shut down.", run=run)
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._flush_pending_stops()
        try:
            with self._db() as db:
                rows = db.execute(f"SELECT id FROM orders WHERE state IN ({','.join('?' * len(ACTIVE))})", ACTIVE).fetchall()
            for row in rows:
                if row["id"] not in self._pending_stops:
                    self._end(row["id"], STOPPED, "The program shut down.")
        except sqlite3.Error as exc:
            logger.error("Cadet shutdown persistence unavailable: error_type=%s", type(exc).__name__)
        self._tasks.clear()
        self._order_tasks.difference_update(tasks)
        self._order_claims.clear()
        self._cues.clear()
        self._questions.clear()
        self._runs.clear()

    def _switch_commanded(self) -> None:
        """Revoke live switcher orders without consulting the order database first."""
        if self._acting:
            return
        for key, (order_id, name, equipment) in list(self._order_claims.items()):
            if equipment == "switcher":
                self._let_go(order_id, key, name,
                             "Someone switched by hand, so the Cadet let go of the switcher.", "switched_by_hand")

    def _let_go(self, order_id: str, key: str, cadet: str, note: str, reason: str) -> None:
        if not self._revoke_order(key, order_id, LET_GO, note, "The order let go."):
            return  # a late notification from an old order cannot revoke its replacement
        self._audit_terminal("CADET_LET_GO", "cadet:" + cadet, cadet, f"order={order_id} reason={reason}")

    def _revoke_order(self, key: str, order_id: str, state: str, note: str, why: str,
                      *, persist: bool = True) -> bool:
        claim = self._order_claims.get(key)
        if claim is None or claim[0] != order_id:
            return False
        self._order_claims.pop(key)
        self._pending_stops[order_id] = (state, note, self.clock())
        try:
            run = self._runs.get(key)
            if run is not None and run.id == order_id:
                self._release_equipment(key, why, run=run)
        finally:
            task = self._tasks.get(key)
            if task is not None:
                task.cancel()
        if persist:
            self._persist_pending_stop(order_id)
        return True

    def _persist_pending_stop(self, order_id: str) -> None:
        pending = self._pending_stops.get(order_id)
        if pending is None:
            return
        try:
            self._end(order_id, pending[0], pending[1])
        except sqlite3.Error as exc:
            logger.error("Cadet stopped locally; persistence pending: order=%s error_type=%s",
                         order_id, type(exc).__name__)

    def _flush_pending_stops(self) -> bool:
        for order_id in tuple(self._pending_stops):
            self._persist_pending_stop(order_id)
        return not self._pending_stops

    def _forget_claim(self, order_id: str) -> None:
        for key, claim in tuple(self._order_claims.items()):
            if claim[0] == order_id:
                self._order_claims.pop(key)

    # —— Cadets ——
    def _equipment_words(self, equipment: str) -> str:
        if equipment.startswith(CAMERA_EQUIPMENT):
            return "Camera " + equipment[len(CAMERA_EQUIPMENT):]
        return EQUIPMENT.get(equipment, equipment)

    def put_on(self, name: Any, equipment: Any, by: str) -> Dict[str, Any]:
        name = _name(name)
        if not isinstance(equipment, str):
            raise CadetError(400, "A Cadet can run: the switcher, or one camera.")
        if equipment.startswith(CAMERA_EQUIPMENT):
            camera = equipment[len(CAMERA_EQUIPMENT):].strip()
            source = self.cameras.get(camera) if self.cameras is not None and camera else None
            if source is None:
                raise CadetError(400, f"There's no camera called {camera or 'that'}.")
            if getattr(source, "is_private", False):
                raise CadetError(400, f"Camera {camera} is private; a Cadet doesn't work private cameras.")
            equipment = CAMERA_EQUIPMENT + camera
        elif equipment not in EQUIPMENT:
            raise CadetError(400, "A Cadet can run: the switcher, or one camera (camera:CAMERA).")
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM cadets WHERE key = ?", (name.casefold(),)).fetchone():
                raise CadetError(409, f"There is already a Cadet called {name}.")
            busy = db.execute("SELECT name FROM cadets WHERE equipment = ?", (equipment,)).fetchone()
            if busy is not None:
                raise CadetError(409, f"Cadet {busy['name']} is on {self._equipment_words(equipment).lower()}. "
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
        self._flush_pending_stops()
        row = self._cadet_row(name)
        with self._db() as db:
            orders = [self._order_out(o) for o in db.execute(
                "SELECT * FROM orders WHERE cadet_key = ? ORDER BY started DESC LIMIT 5", (row["key"],))]
        current = next((o for o in orders if o["state"] in ACTIVE), None)
        return {"name": row["name"], "equipment": row["equipment"],
                "equipment_words": self._equipment_words(row["equipment"]),
                "put_on_by": row["put_on_by"], "at": row["at"], "current": current, "recent": orders}

    def stand_down(self, name: Any, by: str) -> None:
        key = str(name or "").strip().casefold()
        claim = self._order_claims.get(key)
        stopped = False
        try:
            if claim is not None:
                stopped = self._halt({"key": key, "name": claim[1]}, by, "Stood down.") is not None
            if not self._flush_pending_stops():
                raise CadetError(503, "A stopped order has not been saved yet. Stand down was not saved.")
            row = self._cadet_row(name)
            self._halt(row, by, "Stood down.")
            with self._db() as db:
                db.execute("DELETE FROM cadets WHERE key = ?", (row["key"],))
        except sqlite3.Error:
            raise CadetError(503, "The Cadet stopped locally, but stand down was not saved." if stopped
                             else "The order storage is unavailable; stand down was not confirmed.") from None
        self._audit_terminal("CADET_STOOD_DOWN", by, "cadet:" + row["name"], f"equipment={row['equipment']}")

    def all(self) -> List[Dict[str, Any]]:
        with self._db() as db:
            names = [r["name"] for r in db.execute("SELECT name FROM cadets ORDER BY at")]
        return [self.cadet(n) for n in names]

    # —— orders ——
    def _order_out(self, row: sqlite3.Row) -> Dict[str, Any]:
        steps = json.loads(row["steps"])
        pending = self._pending_stops.get(row["id"])
        state, note, ended = pending if pending is not None else (row["state"], row["note"], row["ended"])
        question = json.loads(row["question"]) if pending is None and row["question"] else None
        return {"id": row["id"], "cadet": row["cadet"], "given_by": row["given_by"], "steps": steps,
                "lines": [step_words(s) for s in steps], "style": json.loads(row["style"]), "repeat": row["repeat"],
                "state": state, "state_words": STATE_WORDS[state] + (" (not yet saved)" if pending else ""),
                "persistence_pending": pending is not None, "at_step": row["at_step"],
                "round": row["round"], "started": row["started"], "ended": ended, "note": note,
                "live": row["live"], "choices": json.loads(row["choices"] or "[]"), "question": question}

    def order(self, order_id: str) -> Dict[str, Any]:
        self._flush_pending_stops()
        with self._db() as db:
            row = db.execute("SELECT * FROM orders WHERE id = ?", (str(order_id),)).fetchone()
        if row is None:
            raise CadetError(404, "There is no such order.")
        return self._order_out(row)

    # the order checked against what is really there, before anything moves (the plan, steps 1a, 2 and 6)
    def _person_key(self, words: str, where: str, *, may_be_away: bool = False) -> Tuple[str, str]:
        if self.awareness is None:
            raise CadetError(409, "Cadets can't see who is here in this program, so they can't be given a person.")
        found = self.awareness.find(words)
        if len(found) > 1:
            raise CadetError(400, f"{where}: more than one person is called {words}. Use their account name.")
        if not found:
            if may_be_away:
                return "?" + " ".join(words.split()).casefold(), words
            raise CadetError(400, f"{where}: {words} isn't here. Nobody by that name can be seen right now.")
        person = found[0]
        why = self.awareness.why_not(person, named=True)
        if why:
            raise CadetError(400, f"{where}: {why}")
        return person.key, person.name

    def _check_camera(self, camera: str, where: str, step: Dict[str, Any]) -> None:
        source = self.cameras.get(camera) if self.cameras is not None else None
        if source is None:
            known = ", ".join(sorted(s.source_id for s in self.cameras.list_sources()
                                     if not getattr(s, "is_private", False))) if self.cameras is not None else ""
            raise CadetError(400, f"{where} ({step_words(step)}): there's no camera called {camera}. "
                                  f"Cameras: {known or 'none registered'}. Nothing moved.")
        if getattr(source, "is_private", False):
            raise CadetError(400, f"{where} ({step_words(step)}): camera {camera} is private; a Cadet doesn't work "
                                  "private cameras. Nothing moved.")

    def _against_the_room(self, steps: List[Dict[str, Any]], equipment: str, cadet_key: str) -> None:
        own = equipment[len(CAMERA_EQUIPMENT):] if equipment.startswith(CAMERA_EQUIPMENT) else None
        with self._db() as db:
            camera_cadets = {r["equipment"][len(CAMERA_EQUIPMENT):]: r["name"] for r in db.execute(
                "SELECT name, equipment FROM cadets WHERE equipment LIKE 'camera:%' AND key != ?", (cadet_key,))}
        covered, wide = set(), False

        def check(step: Dict[str, Any], number: int, inside: bool) -> None:
            nonlocal wide
            where, kind = _where(step, number), step["do"]
            if own is not None and kind in ("preview", "program", "cut", "cover", "wide", "decide"):
                raise CadetError(400, f"{where} ({step_words(step)}): a Cadet on camera {own} works that camera only; "
                                      "switching is for the Cadet on the switcher.")
            if kind == "follow" and "target" in step:
                words = step.pop("target").split()
                if own is None or (len(words) > 1 and self.cameras.get(words[0]) is not None):
                    if len(words) < 2:
                        raise CadetError(400, f"{where}: say which camera and who, like \"follow cam_1 Dana\".")
                    step["camera"], step["person"] = words[0], " ".join(words[1:])
                else:
                    step["camera"], step["person"] = own, " ".join(words)
            if kind == "follow" and not step.get("camera"):
                if own is None:
                    raise CadetError(400, f"{where}: say which camera follows {step['person']}.")
                step["camera"] = own
            camera = step.get("camera")
            if camera is not None:
                self._check_camera(camera, where, step)
                if kind in CAMERA_STEPS:
                    if own is not None and camera != own:
                        raise CadetError(400, f"{where} ({step_words(step)}): this Cadet works camera {own} only.")
                    if camera in camera_cadets:
                        raise CadetError(409, f"{where}: Cadet {camera_cadets[camera]} is on camera {camera}. One "
                                              "Cadet drives a camera at a time.")
            if kind == "follow":
                if self.follower is None:
                    raise CadetError(409, "Following isn't available in this program.")
                if self.follower.following(camera) is not None:
                    raise CadetError(409, f"{where}: camera {camera} is already following someone. Let go of it "
                                          "first.")
                step["person_key"], step["person_name"] = self._person_key(step["person"], where)
                covered.add(step["person_key"])
            elif kind == "cover":
                step["person_key"], step["person_name"] = self._person_key(step["person"], where)
                covered.add(step["person_key"])
            elif kind == "wide":
                wide = True
            elif kind == "decide":
                if self.awareness is None:
                    raise CadetError(409, "Cadets can't hear or see who is here in this program, so they can't "
                                          "decide the shot.")
                if not wide:
                    raise CadetError(400, f"{where}: before decide, say which camera is the wide shot, like "
                                          "\"wide cam_1\".")
                if not covered:
                    raise CadetError(400, f"{where}: before decide, say which camera shows whom, like \"cover cam_2 "
                                          "Dana\" or \"follow cam_2 Dana\".")
                if step.get("main"):
                    step["main_key"], step["main_name"] = self._person_key(step["main"], where)
            elif kind in ("when", "if"):
                step["person_key"], step["person_name"] = self._person_key(
                    step["person"], where, may_be_away=step["event"] == "comes in" or (
                        kind == "if" and step["event"] == "leaves"))
                if step["person_key"].startswith("?") and step["event"] == "leaves" and kind == "when":
                    raise CadetError(400, f"{where}: {step['person']} isn't here, so they can't leave.")
                previous_coverage, previous_wide = set(covered), wide
                for sub in step["then"]:
                    sub.setdefault("line", step.get("line"))
                    check(sub, number, True)
                # Conditional coverage cannot establish unconditional prerequisites.
                covered.clear()
                covered.update(previous_coverage)
                wide = previous_wide
            if kind == "frame" and self.frame is None:
                raise CadetError(409, "Framing isn't available in this program.")
            if kind == "let_go" and self.let_go_camera is None and self.follower is None:
                raise CadetError(409, "Letting go of a camera isn't available in this program.")

        for number, step in enumerate(steps, 1):
            check(step, number, False)

    def give(self, name: Any, by: str, steps: Any, style: Any, repeat: Any, may_frame: bool) -> Dict[str, Any]:
        if self._stopping:
            raise CadetError(409, "The Cadet network is shutting down.")
        if not self._flush_pending_stops():
            raise CadetError(503, "A stopped order has not been saved yet. No new order was accepted.")
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            raise CadetError(503, "The Cadet execution loop is unavailable.") from None
        row = self._cadet_row(name)
        checked = check_order(steps, style, repeat, may_frame)
        if any(s["do"] == "let_go" for s in checked["steps"]) and self.let_go_camera is None and self.follower is None:
            raise CadetError(409, "Letting go of a camera isn't available in this program.")
        if self.awareness is not None:
            self.awareness.poll()                                  # who is here right now, not a moment ago
        self._against_the_room(checked["steps"], row["equipment"], row["key"])
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM cadets WHERE key = ? AND equipment = ?",
                          (row["key"], row["equipment"])).fetchone() is None:
                raise CadetError(409, "The Cadet assignment changed. Give the order again.")
            if db.execute(f"SELECT 1 FROM orders WHERE cadet_key = ? AND state IN ({','.join('?' * len(ACTIVE))})",
                          (row["key"], *ACTIVE)).fetchone():
                raise CadetError(409, f"Cadet {row['name']} is already following an order. Stop it first.")
            order_id = "O-" + secrets.token_hex(5)
            db.execute("INSERT INTO orders (id, cadet_key, cadet, given_by, steps, style, repeat, state, started)"
                       " VALUES (?,?,?,?,?,?,?,?,?)",
                       (order_id, row["key"], row["name"], by, json.dumps(checked["steps"]),
                        json.dumps(checked["style"]), checked["repeat"], RUNNING, self.clock()))
        try:
            self.log("CADET_ORDER", by, "cadet:" + row["name"],
                     f"order={order_id} steps={len(checked['steps'])} repeat={checked['repeat']}"
                     f" transition={checked['style']['transition']}")
        except Exception as exc:
            self._end(order_id, FAILED, "The order could not be audited and was not executed.")
            logger.error("Cadet order admission audit failed: order=%s error_type=%s", order_id, type(exc).__name__)
            raise CadetError(503, "The order could not be audited. Nothing moved.") from None
        self._cues[row["key"]] = asyncio.Event()
        task = loop.create_task(self._run(order_id, row["key"], row["name"], row["equipment"]))
        self._track_order_task(row["key"], order_id, task, row["name"], row["equipment"])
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

    def answer(self, name: Any, by: str, question_id: Any, choice: Any) -> Dict[str, Any]:
        """The director's or the owner's answer to a Cadet's question (from the host line or the Cricket panel)."""
        row = self._cadet_row(name)
        asked = self._questions.get(row["key"])
        if asked is None or asked["id"] != question_id or self._state(asked["order"]) != WAITING_FOR_HELP:
            raise CadetError(409, f"Cadet {row['name']} isn't waiting on that question any more.")
        if isinstance(choice, bool) or not isinstance(choice, int) or not 0 <= choice < len(asked["choices"]):
            raise CadetError(400, "Pick one of the Cadet's choices.")
        if asked["answer"] is None:
            asked["answer"] = choice
            asked["by"] = by
            self.log("CADET_HELP_ANSWER", by, "cadet:" + row["name"],
                     f"order={asked['order']} question={asked['id']} choice={asked['choices'][choice][:60]}")
            asked["event"].set()
        return self.order(asked["order"])

    def halt(self, name: Any, by: str) -> Dict[str, Any]:
        key = str(name or "").strip().casefold()
        claim = self._order_claims.get(key)
        try:
            row = {"key": key, "name": claim[1]} if claim is not None else self._cadet_row(name)
            order_id = self._halt(row, by, "Stopped by " + by + ".")
        except sqlite3.Error:
            raise CadetError(503, "The order storage is unavailable; no stop could be confirmed.") from None
        if order_id is None:
            raise CadetError(409, f"Cadet {row['name']} isn't following an order.")
        try:
            return self.order(order_id)
        except sqlite3.Error:
            raise CadetError(503, "The Cadet stopped locally, but its order storage is unavailable.") from None

    def _halt(self, row: sqlite3.Row | Mapping[str, Any], by: str, note: str) -> Optional[str]:
        claim = self._order_claims.get(row["key"])
        if claim is not None:
            order_id = claim[0]
            if self._revoke_order(row["key"], order_id, STOPPED, note, "The order was stopped."):
                self._audit_terminal("CADET_ORDER_STOPPED", by, "cadet:" + row["name"], f"order={order_id}")
                return order_id
        with self._db() as db:
            current = db.execute(f"SELECT id FROM orders WHERE cadet_key = ? AND state IN "
                                 f"({','.join('?' * len(ACTIVE))})", (row["key"], *ACTIVE)).fetchone()
        if current is None:
            return None
        if not self._end(current["id"], STOPPED, note):
            return None
        # This is a persisted orphan, not a live claim. Never cancel a task by name alone.
        self._audit_terminal("CADET_ORDER_STOPPED", by, "cadet:" + row["name"], f"order={current['id']}")
        return current["id"]

    def _audit_terminal(self, action: str, actor: str, target: str, details: str) -> None:
        # A logging outage must not defeat a stop or a manual override.
        try:
            self.log(action, actor, target, details)
        except Exception as exc:
            logger.error("Cadet terminal audit failed: action=%s error_type=%s", action, type(exc).__name__)

    def _track_order_task(self, key: str, order_id: str, task: asyncio.Task, name: str, equipment: str) -> None:
        self._order_claims[key] = (order_id, name, equipment)
        self._tasks[key] = task
        self._order_tasks.add(task)
        task.add_done_callback(lambda finished: self._order_task_done(key, order_id, finished))

    def _order_task_done(self, key: str, order_id: str, task: asyncio.Task) -> None:
        # Also handles tasks cancelled before their coroutine ever starts.
        self._order_tasks.discard(task)
        exc = None if task.cancelled() else task.exception()
        try:
            if order_id in self._pending_stops:
                self._persist_pending_stop(order_id)
            elif task.cancelled():
                self._end(order_id, STOPPED, "Order cancelled.")
            elif exc is not None:
                logger.error("Cadet order task failed: order=%s error_type=%s", order_id, type(exc).__name__)
                self._end(order_id, FAILED, "The order task failed unexpectedly.")
            elif self._still_going(order_id):
                self._end(order_id, FAILED, "The order task ended without a terminal result.")
        except sqlite3.Error as error:
            self._pending_stops.setdefault(order_id, (STOPPED if task.cancelled() else FAILED,
                                                       "The order task ended; persistence was unavailable.", self.clock()))
            logger.error("Cadet terminal persistence unavailable: order=%s error_type=%s", order_id, type(error).__name__)
        finally:
            self._forget_claim(order_id)
            if self._tasks.get(key) is task:
                self._tasks.pop(key, None)
                self._cues.pop(key, None)
            asked = self._questions.get(key)
            if asked is not None and asked["order"] == order_id:
                self._questions.pop(key, None)

    async def _notify_failure(self, callback: Optional[Callable[..., Awaitable[None]]], *args: Any) -> None:
        if callback is None:
            return
        try:
            await asyncio.wait_for(callback(*args), timeout=self.help_wait)
        except Exception as exc:
            logger.error("Cadet failure notification failed: order=%s error_type=%s", args[0], type(exc).__name__)

    def _set(self, order_id: str, **fields: Any) -> None:
        if order_id in self._pending_stops:
            return
        marks = ",".join("?" * len(ACTIVE))
        with self._db() as db:
            db.execute("UPDATE orders SET " + ", ".join(f"{k} = ?" for k in fields) + f" WHERE id = ? AND state IN ({marks})",
                       (*fields.values(), order_id, *ACTIVE))

    def _end(self, order_id: str, state: str, note: str) -> bool:
        """Ends an order that is still going; an order that already ended stays as it ended."""
        requested_state = state
        pending = self._pending_stops.get(order_id)
        state, note, ended = pending if pending is not None else (state, note, self.clock())
        marks = ",".join("?" * len(ACTIVE))
        with self._db() as db:
            if pending is not None:
                db.execute("PRAGMA busy_timeout = 100")  # do not stall manual control on a contended write
            changed = db.execute(f"UPDATE orders SET state = ?, ended = ?, note = ?, question = '' WHERE id = ? "
                                 f"AND state IN ({marks})", (state, ended, note, order_id, *ACTIVE)).rowcount == 1
        self._pending_stops.pop(order_id, None)
        self._forget_claim(order_id)
        return changed and state == requested_state

    def _still_going(self, order_id: str) -> bool:
        if order_id in self._pending_stops:
            return False
        with self._db() as db:
            row = db.execute("SELECT state FROM orders WHERE id = ?", (order_id,)).fetchone()
        return row is not None and row["state"] in ACTIVE

    def _state(self, order_id: str) -> Optional[str]:
        pending = self._pending_stops.get(order_id)
        if pending is not None:
            return pending[0]
        with self._db() as db:
            row = db.execute("SELECT state FROM orders WHERE id = ?", (order_id,)).fetchone()
        return None if row is None else row["state"]

    def _switch(self, action_id: str, body: Dict[str, Any], actor: str) -> Dict[str, Any]:
        # Recheck live privacy at dispatch, including implicit cut sources. Preflight may be stale.
        if action_id == "camera.cut":
            sources = (self.cameras.get_program_source(), self.cameras.get_preview_source())
            if any(source is None for source in sources):
                raise ValueError("Both program and preview must be set before cut")
        elif action_id in ("camera.switch.program", "camera.switch.preview"):
            source = self.cameras.get(body.get("source_id"))
            if source is None:
                raise ValueError(f"Camera source '{body.get('source_id')}' not found")
            sources = (source,)
        else:
            raise ValueError("A Cadet may only switch program or preview, or cut.")
        if any(getattr(source, "is_private", True) for source in sources):
            raise ValueError("A Cadet cannot switch a private camera.")
        self._acting = True
        try:
            return self.perform(action_id, body, actor)
        finally:
            self._acting = False

    def _live(self, run: _Run, words: str) -> None:
        run.live = words[:200]
        self._set(run.id, live=run.live)

    def _choice(self, run: _Run, actor: str, camera: str, words: str) -> None:
        """A choice the Cadet made itself, in plain words, in the security log and on its card."""
        run.choices.append(words[:160])
        del run.choices[:-20]
        self._set(run.id, choices=json.dumps(run.choices))
        self.log("CADET_CHOICE", actor, camera, f"order={run.id} given_by={run.order['given_by']} {words}"[:400])

    # —— following ——
    def _release_equipment(self, key: str, why: str, *, run: Optional[_Run] = None) -> None:
        run = self._runs.get(key) if run is None else run
        if self._runs.get(key) is not run:
            return
        if run is None:
            return
        run.ending = True
        for camera, release in list(run.frame_leases.items()):
            run.frame_leases.pop(camera, None)
            try:
                release(why)
            except Exception:
                logger.exception("Could not release frame assignment for camera %s", camera)
        if self.follower is None:
            return
        for camera in list(run.follows):
            run.follows.pop(camera, None)
            try:
                self.follower.release(camera, why)
            except Exception:
                logger.exception("Could not let go of camera %s", camera)

    def _follow_news(self, run: _Run, person_name: str) -> Callable[[str, str, str], None]:
        def news(camera: str, what: str, words: str) -> None:
            if run.ending or camera not in run.follows:
                return
            if what == "lost":
                self._live(run, f"Lost sight of {person_name} on {camera}; holding where they were.")
            elif what == "widened":
                self._live(run, f"Can't see {person_name}; {camera} went wide.")
                if self.tell_director is not None:
                    self._soon(self.tell_director(run.id, f"Cadet {run.name} can't see {person_name}. Camera {camera} "
                                                          "is holding a wide shot and the Cadet keeps looking."))
            elif what == "found":
                run.asked.discard(camera)
                self._live(run, f"Following {person_name} on {camera}.")
            elif what == "ended":
                person_key, _ = run.follows.pop(camera)
                run.asked.discard(camera)
                if words == HAND_ON_CAMERA:
                    self._let_go(run.id, run.key, run.name,
                                 f"Someone moved camera {camera} by hand, so the Cadet let go.", "camera_by_hand")
                    return
                if run.coverage.get(person_key) == camera:
                    run.coverage.pop(person_key, None)
                self.log("CADET_FOLLOW_ENDED", "cadet:" + run.name, camera, f"order={run.id} why={words[:120]}")
                self._live(run, f"Stopped following {person_name}: {words}")
                if self.tell_director is not None:
                    self._soon(self.tell_director(run.id, f"Cadet {run.name} stopped following {person_name} on "
                                                          f"{camera}: {words}"))
        return news

    @staticmethod
    def _soon(coro: Awaitable[None]) -> None:
        async def say() -> None:
            try:
                await coro
            except Exception:
                logger.exception("A Cadet could not say something on the host line")
        asyncio.get_running_loop().create_task(say())

    def _start_follow(self, run: _Run, step: Dict[str, Any]) -> None:
        camera, key, person = step["camera"], step["person_key"], step["person_name"]
        if self.follower is None:
            raise OrderProblem("following isn't available in this program")
        if camera in run.follows:
            self.follower.release(camera, "The order gave this camera someone else to follow.")
            run.follows.pop(camera, None)
        try:
            self.follower.follow(camera, key, person, lambda: self.awareness.where(key),
                                 framing=step["framing"], pan=step["pan"], notify=self._follow_news(run, person))
        except (ValueError, KeyError, RuntimeError) as exc:
            raise OrderProblem(f"camera {camera} can't follow {person}: {exc}") from None
        run.follows[camera] = (key, person)
        run.coverage[key] = camera
        self._live(run, f"Following {person} on {camera}.")

    async def _check_follows(self, run: _Run, actor: str) -> None:
        """A person lost for long: the Cadet asks what to do, holding the wide shot while it waits."""
        if self.follower is None:
            return
        for camera, (key, person) in list(run.follows.items()):
            if camera in run.asked or self.follower.lost_for(camera) < self.help_after:
                continue
            run.asked.add(camera)
            pick = await self._ask_for_help(
                run, actor, f"What should a Cadet do when the camera loses the person it is following? "
                            f"Camera {camera} lost {person}.",
                ["Keep the wide shot and keep looking", "Let go of the camera", "Stop the order"], safe=0)
            if pick == 1 and camera in run.follows:
                run.follows.pop(camera, None)
                run.coverage.pop(key, None)
                self.follower.release(camera, "The director said to let go.")
                self._live(run, f"Let go of camera {camera}.")
            elif pick == 2:
                raise _StopOrder()

    # —— asking for help in the middle of an order (the plan, step 7) ——
    async def _ask_for_help(self, run: _Run, actor: str, question: str, choices: List[str], safe: int) -> int:
        """The manual first; then Jeremy Cricket asks on the host line. While waiting the card says "Waiting for
        help". No answer in time: the director is told, and the safe choice is taken."""
        if self.manual is not None:
            try:
                found = self.manual.find(question)
            except Exception:
                logger.exception("The manual lookup failed")
                found = None
            # only a line of the manual's "If something goes wrong" that says what to do counts as an answer
            if found is not None and getattr(found.piece, "kind", "") == "trouble":
                text = " ".join(str(found.piece.text).split()).casefold()
                for index, choice in enumerate(choices):
                    if choice.casefold() in text:
                        self._choice(run, actor, "manual", f"the manual ({found.piece.title[:60]}) says: {choice}")
                        return index
        question_id = "Q-" + secrets.token_hex(4)
        asked = {"id": question_id, "order": run.id, "question": question, "choices": choices,
                 "event": asyncio.Event(), "answer": None, "by": None}
        self._questions[run.key] = asked
        before = self._state(run.id) or RUNNING
        self._set(run.id, state=WAITING_FOR_HELP, before_help=before,
                  question=json.dumps({"id": question_id, "question": question, "choices": choices}))
        self.log("CADET_HELP_ASKED", actor, run.name, f"order={run.id} question={question_id}")
        deadline = asyncio.get_running_loop().time() + self.help_wait
        try:
            if self.ask is not None:
                try:
                    await asyncio.wait_for(self.ask(run.id, question_id, run.name,
                                   f"Jeremy Cricket: Cadet {run.name} asks: {question} It is holding a safe shot.",
                                   choices), timeout=self.help_wait)
                except Exception:
                    logger.exception("Could not ask on the host line")
            try:
                if not asked["event"].is_set():
                    await asyncio.wait_for(asked["event"].wait(), max(0.0, deadline - asyncio.get_running_loop().time()))
                pick = asked["answer"]
                self._choice(run, actor, "help", f"{asked['by']} answered: {choices[pick]}")
            except asyncio.TimeoutError:
                pick = safe
                self._choice(run, actor, "help", f"nobody answered in {self.help_wait:g} seconds: {choices[pick]}")
                if self.tell_director is not None:
                    try:
                        await asyncio.wait_for(self.tell_director(run.id, f"Cadet {run.name} asked for help and nobody answered in "
                                                     f"{self.help_wait:g} seconds, so it chose: {choices[pick]}. "
                                                     f"The question: {question}"), timeout=min(self.help_wait, 1.0))
                    except Exception:
                        logger.exception("Could not deliver Cadet help timeout notification")
        finally:
            if self._questions.get(run.key) is asked:
                self._questions.pop(run.key, None)
            if self._state(run.id) == WAITING_FOR_HELP:
                self._set(run.id, state=before if before in ACTIVE else RUNNING, question="")
        return pick

    # —— conditions and judgment ——
    def _true_now(self, step: Dict[str, Any]) -> bool:
        aware, key, event = self.awareness, step["person_key"], step["event"]
        if key.startswith("?"):
            found = aware.find(key[1:])
            here = bool(found) and aware.why_not(found[0], named=True) is None
            if event == "comes in":
                return here
            return not here if event == "leaves" else False
        if event == "talks":
            return aware.talking(key)
        if event == "stops talking":
            return aware.present(key) and not aware.talking(key)
        if event == "moves":
            return aware.moving(key)
        if event == "stops moving":
            return aware.present(key) and not aware.moving(key)
        if event == "comes in":
            return aware.present(key)
        return not aware.present(key)                          # leaves

    async def _wait_for(self, run: _Run, step: Dict[str, Any], actor: str) -> bool:
        """when: wait until it happens. "stops talking" and "stops moving" wait for the change, not for quiet that is
        already there. The person leaving while it waits for them to talk or move: it asks what to do."""
        event, name = step["event"], step["person_name"]
        edge = event in ("stops talking", "stops moving")
        armed = not edge or not self._true_now(step)
        doing = {"talks": "talk", "stops talking": "stop talking", "moves": "move", "stops moving": "stop moving",
                 "comes in": "come in", "leaves": "leave"}[event]
        self._live(run, f"Waiting for {name} to {doing}.")
        while True:
            await asyncio.sleep(0)
            if not self._still_going(run.id):
                return False
            await self._check_follows(run, actor)
            now_true = self._true_now(step)
            if armed and now_true:
                return True
            if not now_true:
                armed = True
            key = step["person_key"]
            if not key.startswith("?") and event not in ("leaves",) and not self.awareness.present(key):
                pick = await self._ask_for_help(
                    run, actor, f"What should a Cadet do when the person it is waiting for leaves? {name} left "
                                f"while it waited for them to {doing}.",
                    ["Keep waiting for them", "Skip this step", "Stop the order"], safe=0)
                if pick == 1:
                    return False
                if pick == 2:
                    raise _StopOrder()
                while self._still_going(run.id) and not self.awareness.present(key):
                    await asyncio.sleep(TICK)
                continue
            await asyncio.sleep(TICK)

    async def _decide(self, run: _Run, step: Dict[str, Any], actor: str, key: str, dissolve: Optional[Dict]) -> None:
        from .director_engine import AutonomousDirector
        style = STYLES[step["style"]]
        aware = self.awareness
        judge = AutonomousDirector(min_hold_duration_sec=style["hold"], silence_threshold_sec=style["silence"],
                                   activate_debounce_sec=0.4, release_debounce_sec=0.4,
                                   threshold_active_db=aware.threshold_db, clock=self.clock)
        judge.state.last_switch_timestamp = self.clock() - style["hold"]      # free to make its first choice
        preview_only = step.get("preview")
        started = self.clock()
        until_cue = step.get("until") == "cue"
        cue = self._cues.setdefault(key, asyncio.Event())
        if until_cue:
            cue.clear()
            self._set(run.id, state=WAITING_FOR_CUE)
        main = step.get("main_key")
        names = {k: p.name for k, p in aware.people().items()}
        where = "preview" if preview_only else "program"
        self._live(run, f"Deciding the shot ({step['style']}) on {where}.")
        while True:
            await asyncio.sleep(0)
            if not self._still_going(run.id):
                return
            if until_cue and cue.is_set():
                self._set(run.id, state=RUNNING)
                return
            if step.get("seconds") and self.clock() - started >= step["seconds"]:
                return
            await self._check_follows(run, actor)
            if run.wide is None or self.cameras.get(run.wide) is None:
                pick = await self._ask_for_help(
                    run, actor, "What should a Cadet do when the wide shot camera is gone while it decides the shot?",
                    ["Hold the shot that's on now", "Stop the order"], safe=0)
                if pick == 1:
                    raise _StopOrder()
                run.wide = None
                return
            seeable = aware.seeable(named=list(run.coverage) + ([main] if main else []))
            levels = {k: aware.levels().get(k, -120.0) for k in seeable}
            coverage = {k: cam for k, cam in run.coverage.items() if k in seeable and self.cameras.get(cam) is not None}
            names.update({k: p.name for k, p in seeable.items()})
            if preview_only:
                shown = self.cameras.get_preview_source()
                judge.state.program_camera = shown.source_id if shown else ""
            else:
                judge.sync_from_camera_manager(self.cameras)
            decision = judge.evaluate_people(levels, coverage, run.wide, main=main, overlap=style["overlap"],
                                             on_silence=style["on_silence"])
            if decision.action == "CUT" and decision.target_camera:
                target = decision.target_camera
                action = "camera.switch.preview" if preview_only else "camera.switch.program"
                body: Dict[str, Any] = {"source_id": target}
                if dissolve and not preview_only:
                    body["transition"] = dict(dissolve)
                try:
                    self._switch(action, body, actor)
                except (ValueError, KeyError) as exc:
                    raise OrderProblem(f"camera {target}: {exc}") from None
                judge.manual_cut(target)
                self._choice(run, actor, target, ("put " if preview_only else "cut to ") + target
                             + (" on preview" if preview_only else "") + ": " + self._reason(decision.reason, names,
                                                                                            style))
            await asyncio.sleep(TICK)

    @staticmethod
    def _reason(reason: str, names: Dict[str, str], style: Dict[str, Any]) -> str:
        """The director's reason, in plain words, with people's names rather than keys."""
        if ": " in reason:
            head, key = reason.split(": ", 1)
            who = names.get(key, key)
            if head == "Sustained speaker":
                return f"{who} is talking"
            if head == "Main subject talking over others":
                return f"{who}, the main subject, is talking over others"
            if head == "Sustained silence; back to the main subject":
                return f"nobody talking for {style['silence']:g} seconds, back to {who}, the main subject"
        if reason == "Overlapping sustained speakers":
            return "more than one person is talking, so the wide shot"
        if reason == "Sustained silence; return wide":
            return f"nobody talking for {style['silence']:g} seconds, so the wide shot"
        return reason

    # —— running an order ——
    def _frame_news(self, run: _Run) -> Callable[[str, str, str], None]:
        def news(camera: str, what: str, words: str) -> None:
            if (what != "ended" or run.ending or self._runs.get(run.key) is not run
                    or camera not in run.frame_leases):
                return
            run.frame_leases.pop(camera)
            if words == HAND_ON_CAMERA:
                self._let_go(run.id, run.key, run.name,
                             f"Someone moved camera {camera} by hand, so the Cadet let go.", "camera_by_hand")
                return
            note = f"Camera {camera} lost its framing assignment: {words}"[:300]
            if self._revoke_order(run.key, run.id, FAILED, note, "The order lost a camera."):
                self._audit_terminal("CADET_STEP_FAILED", "cadet:" + run.name, run.name,
                                     f"order={run.id} camera={camera} kind=frame_revoked")
                if self.tell_director is not None:
                    self._soon(self._notify_failure(self.tell_director, run.id, f"Cadet {run.name} stopped. {note}"))
        return news

    async def _do(self, run: _Run, step: Dict[str, Any], number: int, actor: str, key: str,
                  style: Dict[str, Any], dissolve: Optional[Dict[str, Any]]) -> None:
        kind = step["do"]
        if kind == "hold":
            if run.follows:
                end = self.clock() + step["seconds"]
                while self.clock() < end and self._still_going(run.id):
                    await self._check_follows(run, actor)
                    await self.sleep(min(TICK, max(0.0, end - self.clock())))
            else:
                await self.sleep(step["seconds"])
        elif kind == "cue":
            event = self._cues.setdefault(key, asyncio.Event())
            event.clear()
            self._set(run.id, state=WAITING_FOR_CUE)
            if run.follows:
                while not event.is_set() and self._still_going(run.id):
                    await self._check_follows(run, actor)
                    if self._state(run.id) == RUNNING:
                        self._set(run.id, state=WAITING_FOR_CUE)
                    await asyncio.sleep(TICK)
            else:
                await event.wait()
            if not self._still_going(run.id):
                return
            self._set(run.id, state=RUNNING)
        elif kind in ("preview", "program", "cut"):
            action = {"preview": "camera.switch.preview", "program": "camera.switch.program", "cut": "camera.cut"}[kind]
            body: Dict[str, Any] = {"source_id": step["camera"]} if kind != "cut" else {}
            if kind != "cut" and self.cameras.get(step["camera"]) is None:
                pick = await self._ask_for_help(
                    run, actor, f"What should a Cadet do when a camera in its order is gone? Camera {step['camera']} "
                                "is gone.", ["Skip this step", "Stop the order"], safe=1)
                if pick == 1:
                    raise OrderProblem(f"there's no camera called {step['camera']} any more")
                return
            if dissolve and kind != "preview":
                body["transition"] = dict(dissolve)
            try:
                self._switch(action, body, actor)
            except (ValueError, KeyError) as exc:
                raise OrderProblem(str(exc)) from None
            self.log("CADET_SWITCH", actor, step.get("camera", "program"),
                     f"order={run.id} step={number} action={action} given_by={run.order['given_by']}")
            if kind != "preview" and style["hold_after_take"]:
                await self.sleep(style["hold_after_take"])
        elif kind == "frame":
            try:
                release = self.frame(step["camera"], {"scene_id": step["scene"], "mark_id": step["mark"],
                                                      "framing": step["framing"], "pan_style": step["pan"]},
                                     notify=self._frame_news(run))
                if not callable(release):
                    raise RuntimeError("The camera runtime did not return an order-owned framing handle")
                run.frame_leases[step["camera"]] = release
            except (ValueError, KeyError) as exc:
                raise OrderProblem(str(exc)) from None
            self.log("CADET_FRAME", actor, step["camera"], f"order={run.id} step={number}")
            self._live(run, f"Framing {step['mark']} on {step['camera']}.")
        elif kind == "follow":
            self._start_follow(run, step)
            self.log("CADET_FOLLOW", actor, step["camera"],
                     f"order={run.id} step={number} person={step['person_key']} given_by={run.order['given_by']}")
            if step.get("until") == "cue":
                await self._do(run, {"do": "cue", "note": ""}, number, actor, key, style, dissolve)
                if step["camera"] in run.follows:
                    run.follows.pop(step["camera"], None)
                    self.follower.release(step["camera"], "Cued: the follow is over.")
                    self._live(run, f"Stopped following {step['person_name']} on the cue.")
        elif kind == "let_go":
            if step["camera"] in run.follows:
                run.follows.pop(step["camera"], None)
                if self.follower is not None:
                    self.follower.release(step["camera"], "The order let go.")
            elif step["camera"] in run.frame_leases:
                release = run.frame_leases.pop(step["camera"])
                if not release("The order let go."):
                    raise OrderProblem(f"camera {step['camera']} is no longer owned by this order")
            else:
                raise OrderProblem(f"camera {step['camera']} is not owned by this order")
            self.log("CADET_LET_GO_CAMERA", actor, step["camera"], f"order={run.id} step={number}")
        elif kind == "cover":
            run.coverage[step["person_key"]] = step["camera"]
            self.log("CADET_COVER", actor, step["camera"], f"order={run.id} step={number} person={step['person_key']}")
        elif kind == "wide":
            run.wide = step["camera"]
            self.log("CADET_WIDE", actor, step["camera"], f"order={run.id} step={number}")
        elif kind == "decide":
            self.log("CADET_DECIDE", actor, run.name, f"order={run.id} step={number} style={step['style']} "
                                                      f"on={'preview' if step.get('preview') else 'program'} "
                                                      f"given_by={run.order['given_by']}")
            await self._decide(run, step, actor, key, dissolve)
        elif kind in ("when", "if"):
            if kind == "when":
                if not await self._wait_for(run, step, actor):
                    return
            elif not self._true_now(step):
                self._choice(run, actor, run.name, f"skipped \"{step_words(step)}\": it isn't so right now")
                return
            who = step["person_name"]
            if step["person_key"].startswith("?"):
                found = self.awareness.find(step["person"])
                who = found[0].name if found else who
            self._choice(run, actor, run.name, f"{who} {step['event']}, so: "
                         + "; ".join(step_words(s) for s in step["then"]))
            for sub in step["then"]:
                await asyncio.sleep(0)
                if not self._still_going(run.id):
                    return
                await self._do(run, sub, number, actor, key, style, dissolve)

    async def _run(self, order_id: str, key: str, name: str, equipment: str = "switcher") -> None:
        order = self.order(order_id)
        style, actor = order["style"], "cadet:" + name
        dissolve = ({"type": "dissolve", "duration_ms": style["dissolve_ms"]}
                    if style["transition"] == "dissolve" and style["dissolve_ms"] else None)
        own = equipment[len(CAMERA_EQUIPMENT):] if equipment.startswith(CAMERA_EQUIPMENT) else None
        run = self._runs[key] = _Run(order, key, name, own)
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
                    await self._do(run, step, number, actor, key, style, dissolve)
                    if not self._still_going(order_id):
                        return
            # Continuous camera assignments keep their parent order active until released or stopped.
            while (run.follows or run.frame_leases) and self._still_going(order_id):
                await self._check_follows(run, actor)
                await asyncio.sleep(TICK)
            if self._end(order_id, DONE, ""):
                self._audit_terminal("CADET_ORDER_DONE", actor, name, f"order={order_id}")
        except asyncio.CancelledError:
            self._end(order_id, STOPPED, "Order cancelled.")
            raise
        except _StopOrder:
            self._release_equipment(key, "The order was stopped.", run=run)
            if self._end(order_id, STOPPED, "Stopped, as the answer to the Cadet's question said."):
                self._audit_terminal("CADET_ORDER_STOPPED", actor, name, f"order={order_id} reason=answer")
        except OrderProblem as exc:
            words = f"Step {number} ({step_words(step) if step else 'start'}): {exc}"[:300]
            self._release_equipment(key, "The order failed.", run=run)
            if self._end(order_id, FAILED, words):
                self._audit_terminal("CADET_STEP_FAILED", actor, name, f"order={order_id} step={number} kind=order")
                await self._notify_failure(self.tell_director, order_id,
                                           f"Cadet {name} stopped. {words} The order is under Cadets in the Cricket panel.")
        except Exception as exc:                          # a part of the system, not the order
            logger.exception("Cadet %s could not finish order %s", name, order_id)
            words = f"Step {number} ({step_words(step) if step else 'start'}): {exc}"[:300]
            self._release_equipment(key, "The order failed.", run=run)
            if self._end(order_id, FAILED, words):
                self._audit_terminal("CADET_STEP_FAILED", actor, name, f"order={order_id} step={number} kind=system")
                await self._notify_failure(self.to_jeremy, order_id, f"Cadet {name} could not finish an order", words)
        finally:
            self._release_equipment(key, "The order ended.", run=run)
            if self._runs.get(key) is run:
                self._runs.pop(key, None)
            # Task tracking, including cancelled-before-start tasks, is finalized by its done callback.


class PutOn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    equipment: str = "switcher"


class Order(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Optional[str] = None
    steps: Optional[List[Dict[str, Any]]] = None
    style: Dict[str, Any] = {}
    repeat: StrictInt = 1


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str
    choice: StrictInt


def create_cadet_router(corps: CadetCorps, viewer: Callable[[Dict[str, Any]], Any], cameras: Any,
                        awareness: Any = None):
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
                "styles": {k: v["words"] for k, v in STYLES.items()},
                "who": awareness.snapshot() if awareness is not None else None,
                "program": program.source_id if program else None, "preview": preview.source_id if preview else None}

    @router.get("/who")
    async def who_is_where(identity: Dict[str, Any] = Depends(current_identity)):
        directing(identity)
        if awareness is None:
            raise HTTPException(409, "Cadets can't see who is here in this program.")
        awareness.poll()
        return awareness.snapshot()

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

    @router.post("/{name}/answer")
    async def answer_question(name: str, body: Answer, identity: Dict[str, Any] = Depends(current_identity)):
        return answer(corps.answer, name, directing(identity)["user"], body.question, body.choice)

    @router.post("/{name}/stop")
    async def stop(name: str, identity: Dict[str, Any] = Depends(current_identity)):
        return answer(corps.halt, name, directing(identity)["user"])

    @router.post("/{name}/stand-down")
    async def stand_down(name: str, identity: Dict[str, Any] = Depends(current_identity)):
        answer(corps.stand_down, name, directing(identity)["user"])
        return {"ok": True}

    return router
