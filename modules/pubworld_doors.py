"""Who may come into a PubCast place and its rooms: the doors.

Josie's design (2026-11-30): rooms are locked by default and you need an invite from the host or owner to come in.
Anyone who finds the door can knock; the knock never shows in chat, the host gets a private "<name> is at the door
requesting to enter. Let them in?" and answers yes or no. Do not disturb (a private party) is invite only: no knock is
heard and nothing from outside gets through. An open house lets anyone who reaches the door walk in. The owner picks,
per room, what visitors ("neighbours": whoever comes knocking) may do.

How that is kept here:

* The way in (door ``_place``) has a mode: ``knock`` (the default), ``dnd`` or ``open``, and an invited list.
* Every room follows the way in (mode ``place``, the default) or has its own mode and its own invited list. A room with
  its own mode is still behind the way in: you must be inside the place before its own door matters.
* Hosts (moderator and above) are always in, see every knock and answer it. Changing a door's mode is for an admin or
  the owner; inviting and answering is for any host.
* A knock on a door nobody can hear (do not disturb, or no host connected) gets the same answer, "nobody is answering",
  so a private party is never revealed to whoever is outside.
* A visitor refused at a door waits before knocking there again: one minute, then two, four ... at most fifteen.
* Letting someone in from a knock admits them until PubCast restarts; an invite is kept on disk.

This module holds the rules and the state only. main.py delivers the events to the walker sockets.
"""
from __future__ import annotations

import json
import logging
import re
import secrets
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request

from .auth import role_gte
from .route_security import require_role

logger = logging.getLogger("pubcast.pubworld_doors")

PLACE = "_place"
MODES = ("knock", "dnd", "open")
ROOM_MODES = ("place",) + MODES
HOST_ROLE = "mod"                  # sees and answers knocks, invites people
SETTINGS_ROLE = "admin"            # changes what a door does (the owner is above admin)
KNOCK_TTL = 120.0                  # an unanswered knock is given up after two minutes
COOLDOWN_BASE = 60.0
COOLDOWN_MAX = 900.0
INVITED_MAX = 500
NOTE_MAX = 200                     # a host's note with a no
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@~-]{0,79}")
_ROOM = re.compile(r"[a-z0-9_]{1,64}")

STATUS_IN, STATUS_KNOCK, STATUS_CLOSED = "in", "knock", "closed"


def is_host(role: Optional[str]) -> bool:
    return role_gte(str(role or "guest"), HOST_ROLE)


def clean_user(value: Any) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value.strip()):
        raise ValueError("user_id must be a short account name")
    return value.strip()


def _key(user: str) -> str:
    return str(user).casefold()


class PubWorldDoors:
    """The doors of one PubCast place. Thread-safe; every change is written to disk before it is reported."""

    def __init__(self, data_dir: Path, rooms: Dict[str, str], arrival: str = "", *, clock: Callable[[], float] = time.time):
        self.path = Path(data_dir) / "pubworld" / "doors.json"
        self.rooms: Dict[str, str] = {r: str(label or r) for r, label in rooms.items() if _ROOM.fullmatch(r)}
        self.clock = clock
        self._lock = threading.RLock()
        self.place: Dict[str, Any] = {"mode": "knock", "invited": []}
        self.room_doors: Dict[str, Dict[str, Any]] = {}
        self.arrival = arrival if arrival in self.rooms else (next(iter(self.rooms), ""))
        self.admitted: Dict[str, set] = {}                         # door -> user keys let in from a knock (until restart)
        self.knocks: Dict[str, Dict[str, Any]] = {}                # knock id -> the knock
        self.refusals: Dict[Tuple[str, str], Tuple[int, float]] = {}   # (user key, door) -> (times refused, may knock again at)
        self._load()

    # ---- disk -------------------------------------------------------------------------------------------------
    def _load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, ValueError) as exc:
            # a damaged file must not open the doors: keep the locked defaults and say so
            logger.error("doors file %s is unreadable (%s); every door stays at knock until it is fixed", self.path, exc)
            return
        if not isinstance(raw, dict):
            return
        place = raw.get("place") if isinstance(raw.get("place"), dict) else {}
        self.place = {"mode": place.get("mode") if place.get("mode") in MODES else "knock",
                      "invited": self._clean_list(place.get("invited"))}
        for room, door in (raw.get("rooms") or {}).items() if isinstance(raw.get("rooms"), dict) else ():
            if room in self.rooms and isinstance(door, dict):
                mode = door.get("mode") if door.get("mode") in ROOM_MODES else "place"
                self.room_doors[room] = {"mode": mode, "invited": self._clean_list(door.get("invited"))}
        if raw.get("arrival") in self.rooms:
            self.arrival = raw["arrival"]

    @staticmethod
    def _clean_list(v: Any) -> List[str]:
        out: List[str] = []
        seen = set()
        for u in v if isinstance(v, list) else ():
            if isinstance(u, str) and _ID.fullmatch(u.strip()) and _key(u) not in seen:
                seen.add(_key(u)); out.append(u.strip())
        return out[:INVITED_MAX]

    def _save(self) -> None:
        payload = {"version": 1, "place": self.place, "arrival": self.arrival,
                   "rooms": {r: d for r, d in sorted(self.room_doors.items()) if d["mode"] != "place" or d["invited"]}}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(f".{uuid.uuid4().hex}.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    # ---- the rules --------------------------------------------------------------------------------------------
    def _door(self, door: str) -> Dict[str, Any]:
        if door == PLACE:
            return self.place
        if door not in self.rooms:
            raise KeyError(door)
        return self.room_doors.get(door) or {"mode": "place", "invited": []}

    def door_for_room(self, room: str) -> str:
        """The door that decides this room: its own, or the way in when it follows the place."""
        d = self.room_doors.get(room)
        return room if d and d["mode"] != "place" else PLACE

    def _own_status(self, user: str, door: str) -> str:
        d = self._door(door)
        k = _key(user)
        if d["mode"] == "open" or k in {_key(u) for u in d["invited"]} or k in self.admitted.get(door, ()):
            return STATUS_IN
        return STATUS_KNOCK if d["mode"] == "knock" else STATUS_CLOSED

    def place_status(self, user: str, role: Optional[str]) -> str:
        with self._lock:
            return STATUS_IN if is_host(role) else self._own_status(user, PLACE)

    def room_status(self, user: str, role: Optional[str], room: str) -> str:
        """in / knock / closed for this person at this room's door. A room the world does not list is not a door here."""
        with self._lock:
            if is_host(role) or room not in self.rooms:
                return STATUS_IN
            outside = self._own_status(user, PLACE)
            if outside != STATUS_IN:
                return outside
            door = self.door_for_room(room)
            return STATUS_IN if door == PLACE else self._own_status(user, door)

    def may_be_in(self, user: str, role: Optional[str], room: str) -> bool:
        return self.room_status(user, role, room) == STATUS_IN

    def view_for(self, user: str, role: Optional[str]) -> Dict[str, Any]:
        """What one walker's page is told: whether they are inside, where visitors arrive, and each room's door for them."""
        with self._lock:
            # a door nobody outside can knock on (do not disturb) looks like any other closed door from outside: the knock
            # gets "nobody is answering", so whoever is outside never learns there is a private party
            shown = (lambda st: STATUS_KNOCK if st == STATUS_CLOSED else st)
            return {"type": "doors", "host": is_host(role), "place": shown(self.place_status(user, role)), "arrival": self.arrival,
                    "rooms": {r: shown(self.room_status(user, role, r)) for r in self.rooms}}

    # ---- knocking ---------------------------------------------------------------------------------------------
    def knock(self, user: str, name: str, role: Optional[str], door: str, hosts_listening: bool) -> Dict[str, Any]:
        """A visitor knocks. Returns {"result": in | waiting | no_answer | wait, ...}; "waiting" carries the knock to show hosts."""
        with self._lock:
            if door != PLACE and door not in self.rooms:
                raise KeyError(door)
            now = self.clock()
            status = self.place_status(user, role) if door == PLACE else self.room_status(user, role, door)
            if status == STATUS_IN:
                return {"result": "in", "door": door}
            if door != PLACE and self.place_status(user, role) != STATUS_IN:
                door = PLACE                                     # still outside the place: the knock is on the way in
                status = self.place_status(user, role)
            k = _key(user)
            count, until = self.refusals.get((k, door), (0, 0.0))
            if until > now:
                return {"result": "wait", "door": door, "retry_in": round(until - now)}
            for kn in self.knocks.values():
                if kn["key"] == k and kn["door"] == door:
                    return {"result": "waiting", "door": door, "knock": dict(kn), "repeat": True}
            if status == STATUS_CLOSED or not hosts_listening:
                return {"result": "no_answer", "door": door}
            kn = {"id": secrets.token_urlsafe(9), "user": user, "key": k, "name": (str(name or "").strip() or user)[:40],
                  "door": door, "label": "the way in" if door == PLACE else self.rooms[door], "at": now}
            self.knocks[kn["id"]] = kn
            return {"result": "waiting", "door": door, "knock": dict(kn)}

    def answer(self, knock_id: str, by: str, let_in: bool, note: str = "") -> Dict[str, Any]:
        """Yes or no to one knock. A no may carry a short note for the visitor (a kind reason, never shown to anyone else)."""
        note = " ".join(str(note or "").split())[:NOTE_MAX]
        with self._lock:
            kn = self.knocks.pop(knock_id, None)
            if kn is None:
                raise KeyError(knock_id)
            if let_in:
                self.admitted.setdefault(kn["door"], set()).add(kn["key"])
                self.refusals.pop((kn["key"], kn["door"]), None)
            else:
                count, _ = self.refusals.get((kn["key"], kn["door"]), (0, 0.0))
                wait = min(COOLDOWN_MAX, COOLDOWN_BASE * (2 ** count))
                self.refusals[(kn["key"], kn["door"])] = (count + 1, self.clock() + wait)
            return dict(kn, by=by, let_in=bool(let_in), note="" if let_in else note)

    def answer_all(self, by: str) -> List[Dict[str, Any]]:
        """Let everyone who is knocking in (a premiere, a party)."""
        with self._lock:
            return [self.answer(kid, by, True) for kid in list(self.knocks)]

    def expire(self) -> List[Dict[str, Any]]:
        with self._lock:
            now = self.clock()
            gone = [kid for kid, kn in self.knocks.items() if now - kn["at"] >= KNOCK_TTL]
            return [self.knocks.pop(kid) for kid in gone]

    def withdraw(self, user: str) -> List[Dict[str, Any]]:
        """The visitor left (closed the page): their knocks are no longer at the door."""
        with self._lock:
            k = _key(user)
            gone = [kid for kid, kn in self.knocks.items() if kn["key"] == k]
            return [self.knocks.pop(kid) for kid in gone]

    def pending(self) -> List[Dict[str, Any]]:
        with self._lock:
            return sorted((dict(kn) for kn in self.knocks.values()), key=lambda kn: kn["at"])

    # ---- the host's settings ----------------------------------------------------------------------------------
    def set_mode(self, door: str, mode: str) -> None:
        with self._lock:
            if door == PLACE:
                if mode not in MODES:
                    raise ValueError("the way in is knock, dnd or open")
                self.place = dict(self.place, mode=mode)
            else:
                if door not in self.rooms:
                    raise KeyError(door)
                if mode not in ROOM_MODES:
                    raise ValueError("a room is place, knock, dnd or open")
                cur = self.room_doors.get(door) or {"mode": "place", "invited": []}
                self.room_doors[door] = dict(cur, mode=mode)
            self._save()

    def set_invited(self, door: str, user: str, invited: bool) -> None:
        user = clean_user(user)
        with self._lock:
            d = dict(self._door(door))
            people = [u for u in d["invited"] if _key(u) != _key(user)]
            if invited:
                if len(people) >= INVITED_MAX:
                    raise ValueError("that door's invited list is full")
                people.append(user)
            else:
                self.admitted.get(door, set()).discard(_key(user))   # un-inviting also takes back a knock's admission
            d["invited"] = people
            if door == PLACE:
                self.place = d
            else:
                self.room_doors[door] = d
            self._save()

    def set_arrival(self, room: str) -> None:
        with self._lock:
            if room not in self.rooms:
                raise KeyError(room)
            self.arrival = room
            self._save()

    def settings(self) -> Dict[str, Any]:
        with self._lock:
            return {"place": {"mode": self.place["mode"], "invited": list(self.place["invited"])}, "arrival": self.arrival,
                    "rooms": [{"id": r, "label": label, "mode": (self.room_doors.get(r) or {}).get("mode", "place"),
                               "invited": list((self.room_doors.get(r) or {}).get("invited", []))} for r, label in self.rooms.items()],
                    "knocks": self.pending()}


def rooms_from_world(world_json: Path) -> Tuple[Dict[str, str], str]:
    """The rooms the walker can show, by id and name, and the world's start room."""
    try:
        w = json.loads(Path(world_json).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.error("world.json unreadable for the doors (%s)", exc)
        return {}, ""
    rooms = {r["id"]: str(r.get("name") or r["id"]) for r in w.get("rooms", []) if isinstance(r, dict) and isinstance(r.get("id"), str)}
    return rooms, str(w.get("start") or "")


def create_doors_router(doors: PubWorldDoors, on_change: Callable[[str, Dict[str, Any]], Any]) -> APIRouter:
    """The host's door controls. on_change(kind, detail) is awaited after each change so main.py can tell the walkers."""
    router = APIRouter(prefix="/api/pubworld/doors", tags=["pubworld-doors"])
    router.doors = doors  # type: ignore[attr-defined]

    async def body_of(request: Request) -> Dict[str, Any]:
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "body must be JSON") from None
        if not isinstance(body, dict):
            raise HTTPException(400, "body must be an object")
        return body

    def actor(identity: Dict[str, Any]) -> str:
        return str(identity.get("user_id") or identity.get("sub") or "local")

    def door_of(body: Dict[str, Any]) -> str:
        door = body.get("door")
        if not isinstance(door, str) or (door != PLACE and door not in doors.rooms):
            raise HTTPException(404, "no such door")
        return door

    @router.get("")
    async def read(identity: Dict[str, Any] = Depends(require_role(HOST_ROLE))):
        return {"ok": True, **doors.settings()}

    @router.post("/mode")
    async def mode(request: Request, identity: Dict[str, Any] = Depends(require_role(SETTINGS_ROLE))):
        body = await body_of(request)
        door = door_of(body)
        try:
            doors.set_mode(door, str(body.get("mode") or ""))
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        await on_change("mode", {"door": door, "mode": body.get("mode"), "by": actor(identity)})
        return {"ok": True, **doors.settings()}

    @router.post("/arrival")
    async def arrival(request: Request, identity: Dict[str, Any] = Depends(require_role(SETTINGS_ROLE))):
        body = await body_of(request)
        try:
            doors.set_arrival(str(body.get("room") or ""))
        except KeyError:
            raise HTTPException(404, "no such room") from None
        await on_change("arrival", {"room": doors.arrival, "by": actor(identity)})
        return {"ok": True, **doors.settings()}

    @router.post("/invite")
    async def invite(request: Request, identity: Dict[str, Any] = Depends(require_role(HOST_ROLE))):
        body = await body_of(request)
        door = door_of(body)
        if not isinstance(body.get("invited"), bool):
            raise HTTPException(400, "invited must be true or false")
        try:
            doors.set_invited(door, body.get("user_id"), body["invited"])
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        await on_change("invite", {"door": door, "user": str(body.get("user_id")).strip(), "invited": body["invited"], "by": actor(identity)})
        return {"ok": True, **doors.settings()}

    @router.post("/answer")
    async def answer(request: Request, identity: Dict[str, Any] = Depends(require_role(HOST_ROLE))):
        body = await body_of(request)
        if not isinstance(body.get("let_in"), bool):
            raise HTTPException(400, "let_in must be true or false")
        note = body.get("note", "")
        if not isinstance(note, str):
            raise HTTPException(400, "note must be text")
        try:
            kn = doors.answer(str(body.get("knock_id") or ""), actor(identity), body["let_in"], note)
        except KeyError:
            raise HTTPException(409, "that knock was already answered or has gone") from None
        await on_change("answer", kn)
        return {"ok": True, "knock": {k: v for k, v in kn.items() if k != "key"}}

    @router.post("/answer-all")
    async def answer_all(identity: Dict[str, Any] = Depends(require_role(HOST_ROLE))):
        done = doors.answer_all(actor(identity))
        for kn in done:
            await on_change("answer", kn)
        return {"ok": True, "let_in": [kn["user"] for kn in done]}

    return router


__all__ = ["PubWorldDoors", "create_doors_router", "rooms_from_world", "is_host", "PLACE", "MODES", "ROOM_MODES",
           "STATUS_IN", "STATUS_KNOCK", "STATUS_CLOSED", "KNOCK_TTL"]
