"""What the Cricket Cadets know about the people in the show: who is where, and who is talking or moving.

The plan (START_HERE/CRICKET_CADETS_PLAN_2026-12-13.md, steps 2 and 4) for the user's ask of 2026-12-13: "So they can
follow somebody with the camera, but they can't decide that another subject is more important at the moment and change
to that shot." Following and deciding both need one picture of who is where and who is active.

Where it comes from (nothing here is guessed):
- Walkers (modules/pubworld_private.py): people who proved who they are and walk the pub's rooms. Each has a room, a
  view and a place in that picture, and says whether they are moving. A walker's place is in the picture, not in the
  stage's metres, so a walker on their own has no metres here: unknown stays unknown.
- Stage actors (modules/pubworld_stage/stage_service.py): a position in the loaded stage scene. Those are metres only
  when the scene is calibrated to metres (the same test the Camera Cadet runtime makes before it aims at anything).
  A stage actor whose name is a walker's account name is that person.
- Each guest's microphone line (modules/participant_audio.py): how loud it is, and nothing else. Never the words: the
  level is worked out from the sound as it passes and only the number is kept, in memory, for a few seconds.
- The host's microphone: the host channel of the Program player's meters (modules/program_audio.py).
- The AI characters' speaking turn (modules/room_conductor.py): whose turn it is, which is not the same as being heard,
  so it is marked as a turn, not as sound.

Who a Cadet may see (the Dec 3 design, handoffs/DIRECTOR_AND_DRONE_DESIGN_2026-12-03.md, item 7, until the owner says
otherwise): nobody who said "don't film me", nobody inside a private room (a room whose door is do not disturb, a
private party), and not the director, the security manager or the moderators, unless an order names them. The host is a
subject: the host is the show. Anyone not seen for 15 seconds drops out.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

logger = logging.getLogger(__name__)

STALE_SECONDS = 15.0             # anyone not seen for this long drops out (the walkers' own roster age)
TALK_THRESHOLD_DB = -35.0        # a microphone line this loud or louder counts as talking; a starting number, to be measured
ACTIVATE_SECONDS = 0.4           # talking this long before it counts (AutonomousDirector's debounce)
RELEASE_SECONDS = 0.4            # quiet this long before it stops counting (the same)
LEVEL_STALE_SECONDS = 0.5        # no sound from a line for this long is silence
MOVE_METRES = 0.15               # a stage position that changes this much is a move
MOVE_HOLD_SECONDS = 0.6          # a stage actor still counts as moving this long after the last move
SILENT = -120.0
AI_TURN_DB = -10.0               # an AI character whose turn it is, counted as plainly talking
CREW = ("director", "security_manager", "moderator")
CREW_WORDS = {"director": "the director", "security_manager": "the security manager", "moderator": "a moderator"}
FEED_LENGTH = 200

TALKING, STOPPED_TALKING, MOVING, STOPPED_MOVING, CAME_IN, LEFT = (
    "talking", "stopped talking", "moving", "stopped moving", "came in", "left")


def rms_dbfs(pcm: bytes) -> float:
    """How loud a piece of 16-bit mono sound is, in dBFS. Only this number leaves the function."""
    if len(pcm) < 2:
        return SILENT
    import numpy as np
    samples = np.frombuffer(pcm[: len(pcm) - len(pcm) % 2], dtype="<i2").astype(np.float64)
    power = float(np.mean(samples * samples)) if samples.size else 0.0
    if power <= 0:
        return SILENT
    return max(SILENT, min(0.0, 10 * math.log10(power / (32768.0 * 32768.0))))


class DontFilm:
    """Each signed-in person says for themselves whether Cadets may film them. Kept on disk across restarts."""

    def __init__(self, path: Path, clock: Callable[[], float] = time.time):
        self.path, self.clock = Path(path), clock
        self._lock = threading.Lock()
        self._who: Dict[str, Dict[str, Any]] = {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self._who = {str(k): v for k, v in data.items() if isinstance(v, dict)}
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            logger.exception("The don't-film list could not be read; nobody is on it until it is set again")

    def is_on(self, user: str) -> bool:
        return str(user).casefold() in self._who

    def set(self, user: str, on: bool) -> bool:
        key = str(user).casefold()
        with self._lock:
            if on:
                self._who[key] = {"user": str(user), "at": self.clock()}
            else:
                self._who.pop(key, None)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._who), encoding="utf-8")
            tmp.replace(self.path)
        return on


@dataclass
class Person:
    key: str                          # casefolded account name, "ai:<id>" or "stage:<id>"
    id: str
    name: str
    kind: str                         # walker, stage or ai
    seen: float
    room: str = ""
    view: str = ""
    pos: Optional[List[float]] = None             # place in the room's picture (walkers)
    metres: Optional[Tuple[float, float, float]] = None   # place on the stage, in the scene's metres, when known
    moving: bool = False
    private: bool = False
    dont_film: bool = False
    crew: Optional[str] = None

    def out(self) -> Dict[str, Any]:
        return {"key": self.key, "id": self.id, "name": self.name, "kind": self.kind, "room": self.room,
                "view": self.view, "pos": self.pos, "metres": list(self.metres) if self.metres else None,
                "moving": self.moving, "private": self.private, "dont_film": self.dont_film, "crew": self.crew,
                "seen": self.seen}


@dataclass
class _Talk:
    latched: bool = False
    since: Optional[float] = None          # when the line went over (or under) the threshold, for the debounce
    latched_at: Optional[float] = None
    source: str = "microphone"


@dataclass
class _Heard:
    db: float
    at: float


class Awareness:
    """One read-only picture of who is where and who is active, for the Cadets."""

    def __init__(self, *, dont_film: DontFilm, walkers: Any = None, stage: Any = None,
                 room_private: Callable[[str], bool] = lambda room: False,
                 crew: Callable[[], Dict[str, str]] = dict,
                 ai_speaking: Callable[[], Optional[str]] = lambda: None,
                 host_level: Callable[[], Optional[float]] = lambda: None,
                 desk_hosts: Callable[[], Iterable[str]] = tuple,
                 clock: Callable[[], float] = time.time,
                 threshold_db: float = TALK_THRESHOLD_DB):
        self.dont_film, self.walkers, self.stage = dont_film, walkers, stage
        self.room_private, self.crew, self.ai_speaking = room_private, crew, ai_speaking
        self.host_level, self.desk_hosts, self.clock = host_level, desk_hosts, clock
        self.threshold_db = float(threshold_db)
        self._heard: Dict[str, _Heard] = {}
        self._talk: Dict[str, _Talk] = {}
        self._moving: Dict[str, bool] = {}
        self._stage_last: Dict[str, Tuple[Tuple[float, float, float], float]] = {}
        self._present: Dict[str, Person] = {}
        self._feed: List[Dict[str, Any]] = []
        self._listeners: List[Callable[[Dict[str, Any]], Any]] = []
        self._task: Optional[asyncio.Task] = None
        self._polled = False

    # —— what comes in ——
    def hear(self, actor: str, db: float, now: Optional[float] = None) -> None:
        """A guest's microphone line, as a loudness number. Called for each piece of sound that passes."""
        if not isinstance(actor, str) or not actor or not isinstance(db, (int, float)) or not math.isfinite(db):
            return
        self._heard[actor.casefold()] = _Heard(max(SILENT, min(0.0, float(db))), self.clock() if now is None else now)

    def listen(self, callback: Callable[[Dict[str, Any]], Any]) -> None:
        self._listeners.append(callback)

    # —— who is where ——
    def _stage_metres(self) -> Dict[str, Tuple[str, Tuple[float, float, float]]]:
        stage = self.stage
        scene = getattr(stage, "scene", None)
        if stage is None or scene is None:
            return {}
        try:
            calibrated = float(scene.scale_calibration.meters_per_unit) == 1.0
        except (AttributeError, TypeError, ValueError):
            calibrated = False
        out: Dict[str, Tuple[str, Tuple[float, float, float]]] = {}
        for actor_id, actor in list(getattr(stage, "actors", {}).items()):
            if not getattr(actor, "visible", True):
                continue
            p = getattr(actor, "position", None)
            if not calibrated or not isinstance(p, (list, tuple)) or len(p) != 3:
                continue
            try:
                point = tuple(float(v) for v in p)
            except (TypeError, ValueError):
                continue
            if all(math.isfinite(v) and abs(v) <= 10000 for v in point):
                out[str(actor_id).casefold()] = (str(actor_id), point)            # type: ignore[assignment]
        return out

    def _gather(self, now: float) -> Dict[str, Person]:
        people: Dict[str, Person] = {}
        try:
            crew = {str(k).casefold(): v for k, v in (self.crew() or {}).items() if v in CREW}
        except Exception:
            logger.exception("Could not read who holds the crew positions")
            crew = {}
        if self.walkers is not None:
            for rec in self.walkers.roster(max_age=STALE_SECONDS, now=now):
                user = str(rec.get("user_id") or "")
                if not user:
                    continue
                key = user.casefold()
                room = str(rec.get("room") or "")
                people[key] = Person(key, user, self.walkers.name_of(user), "walker", float(rec.get("seen") or now),
                                     room=room, view=str(rec.get("view") or ""), pos=rec.get("pos"),
                                     moving=bool(rec.get("moving")))
        for key, (actor_id, point) in self._stage_metres().items():
            person = people.get(key)                  # a walker with the same account name is the same person
            if person is None:
                person = people["stage:" + key] = Person("stage:" + key, actor_id, actor_id, "stage", now)
            person.metres = point
            last = self._stage_last.get(person.key)
            if last is None:
                self._stage_last[person.key] = (point, -1e9)               # first sight is not a move
            elif max(abs(a - b) for a, b in zip(last[0], point)) >= MOVE_METRES:
                self._stage_last[person.key] = (point, now)
            if now - self._stage_last[person.key][1] < MOVE_HOLD_SECONDS:
                person.moving = True
        try:
            speaking = self.ai_speaking()
        except Exception:
            speaking = None
        if speaking and str(speaking).casefold() not in people:
            people["ai:" + str(speaking).casefold()] = Person("ai:" + str(speaking).casefold(), str(speaking),
                                                            str(speaking), "ai", now)
        for person in people.values():
            person.dont_film = self.dont_film.is_on(person.id)
            person.crew = crew.get(person.id.casefold())
            if person.room:
                try:
                    person.private = bool(self.room_private(person.room))
                except Exception:
                    person.private = True          # unsure is private
        return people

    def people(self) -> Dict[str, Person]:
        """Everyone present as of the last look, before anyone is left out."""
        if not self._polled:
            self.poll()
        return dict(self._present)

    def why_not(self, person: Person, named: bool = False) -> Optional[str]:
        """Why a Cadet may not point a camera at this person, or None."""
        if person.dont_film:
            return f"{person.name} has asked not to be filmed."
        if person.private:
            return f"{person.name} is in a private room."
        if person.crew and not named:
            return f"{person.name} is {CREW_WORDS[person.crew]}, and crew are not filmed unless the order names them."
        return None

    def seeable(self, named: Iterable[str] = ()) -> Dict[str, Person]:
        """The people a Cadet may point a camera at; crew only when the order names them."""
        named_keys = set(named)
        return {k: p for k, p in self.people().items() if self.why_not(p, k in named_keys) is None}

    def find(self, name: str) -> List[Person]:
        """Everyone whose account name or shown name is this name (case doesn't matter)."""
        wanted = " ".join(str(name).split()).casefold()
        if not wanted:
            return []
        present = self.people().values()
        exact = [p for p in present if p.id.casefold() == wanted or p.key == wanted]
        return exact or [p for p in present if p.name.casefold() == wanted]

    def where(self, key: str) -> Tuple[str, Optional[Tuple[float, float, float]], str]:
        """For a camera following someone: ("ok", metres, ""), ("lost", None, why) or ("end", None, why)."""
        person = self._present.get(key)
        if person is None:
            return "lost", None, "They can't be seen right now."
        reason = self.why_not(person, named=True)
        if person.dont_film or person.private:
            return "end", None, reason or ""
        if person.metres is None:
            return "lost", None, f"{person.name} isn't on the stage."
        return "ok", person.metres, ""

    # —— who is active ——
    def _level(self, key: str, now: float) -> Tuple[float, str]:
        heard = self._heard.get(key)
        if heard is not None and now - heard.at <= LEVEL_STALE_SECONDS:
            return heard.db, "microphone"
        return SILENT, ""

    def levels(self) -> Dict[str, float]:
        """Each present person's loudness right now, in dBFS (silence is -120). For the director's choices."""
        now = self.clock()
        out = {}
        for key in self._present:
            out[key] = self._effective_level(key, now)[0]
        return out

    def _effective_level(self, key: str, now: float) -> Tuple[float, str]:
        level, source = self._level(key, now)
        try:
            speaking = self.ai_speaking()
        except Exception:
            speaking = None
        if speaking and key in (str(speaking).casefold(), "ai:" + str(speaking).casefold()):
            return max(level, AI_TURN_DB), "turn"
        try:
            hosts = {str(h).casefold() for h in (self.desk_hosts() or ())}
            host_db = self.host_level() if hosts and key in hosts else None
        except Exception:
            host_db = None
        if host_db is not None and math.isfinite(host_db) and host_db > level:
            return float(host_db), "host meter"
        return level, source

    def talking(self, key: str) -> bool:
        state = self._talk.get(key)
        return bool(state and state.latched)

    def talking_for(self, key: str) -> float:
        state = self._talk.get(key)
        if not state or not state.latched or state.latched_at is None:
            return 0.0
        return max(0.0, self.clock() - state.latched_at)

    def moving(self, key: str) -> bool:
        person = self._present.get(key)
        return bool(person and person.moving)

    def present(self, key: str) -> bool:
        return key in self._present

    def _event(self, now: float, person: Person, what: str, confidence: float, source: str) -> None:
        event = {"at": now, "who": person.key, "name": person.name, "what": what,
                 "confidence": round(confidence, 2), "source": source}
        self._feed.append(event)
        del self._feed[:-FEED_LENGTH]
        for callback in list(self._listeners):
            try:
                callback(event)
            except Exception:
                logger.exception("An activity listener failed")

    def poll(self, now: Optional[float] = None) -> None:
        """Look again: who came in or left, who started or stopped talking or moving."""
        now = self.clock() if now is None else now
        before = self._present
        people = self._gather(now)
        self._present = people
        self._polled = True
        for key, person in people.items():
            if key not in before:
                self._event(now, person, CAME_IN, 1.0, person.kind)
        for key, person in before.items():
            if key not in people:
                if self._talk.get(key) and self._talk[key].latched:
                    self._event(now, person, STOPPED_TALKING, 1.0, "left")
                self._event(now, person, LEFT, 1.0, person.kind)
                self._talk.pop(key, None)
                self._moving.pop(key, None)
                self._stage_last.pop(key, None)
        for key, person in people.items():
            level, source = self._effective_level(key, now)
            state = self._talk.setdefault(key, _Talk())
            loud = level >= self.threshold_db
            if loud == state.latched:
                state.since = None
            else:
                if state.since is None:
                    state.since = now
                wait = ACTIVATE_SECONDS if loud else RELEASE_SECONDS
                if source == "turn":
                    wait = 0.0
                if now - state.since >= wait:
                    state.latched, state.since, state.source = loud, None, source or state.source
                    state.latched_at = now if loud else None
                    confidence = {"microphone": 0.9, "host meter": 0.8, "turn": 0.6}.get(state.source, 0.7)
                    self._event(now, person, TALKING if loud else STOPPED_TALKING, confidence, state.source)
            was = self._moving.get(key, False)
            if person.moving != was:
                self._moving[key] = person.moving
                self._event(now, person, MOVING if person.moving else STOPPED_MOVING, 0.9,
                            "walker" if person.kind == "walker" else "stage")
        for key in [k for k in self._heard if now - self._heard[k].at > STALE_SECONDS]:
            self._heard.pop(key, None)

    def feed(self, limit: int = 50) -> List[Dict[str, Any]]:
        return list(self._feed[-limit:])

    def snapshot(self) -> Dict[str, Any]:
        """What the director and the owner see: who is where, who is active, and who is left out and why."""
        now = self.clock()
        people = []
        for key, person in sorted(self._present.items(), key=lambda kv: kv[1].name.casefold()):
            row = person.out()
            row.update({"talking": self.talking(key), "level_db": round(self._effective_level(key, now)[0], 1),
                        "left_out": self.why_not(person)})
            people.append(row)
        return {"people": people, "feed": self.feed(), "threshold_db": self.threshold_db,
                "stale_seconds": STALE_SECONDS}

    # —— running ——
    def start(self, every: float = 0.1) -> None:
        if self._task is not None and not self._task.done():
            return

        async def run() -> None:
            while True:
                try:
                    self.poll()
                except Exception:
                    logger.exception("Cadet awareness could not look")
                await asyncio.sleep(every)

        self._task = asyncio.get_running_loop().create_task(run())

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
