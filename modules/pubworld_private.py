"""Private delivery to walker sockets (/pubworld/ws/{client_id} in main.py).

The walker's socket is not in the Hub, so ``Hub.send_private_event`` cannot reach it. This registry holds the walker
sockets whose owner has been *verified* (a valid token, never a bare client id) under that person's id, and sends an
event to exactly the people named. Host control uses it for the possession notice, drive commands and timeouts.

A person is matched case-insensitively, as the Hub does. A socket that never proved who it is is never registered, so
an unverified client can neither receive another person's notice nor be mistaken for them.
"""
from __future__ import annotations

import json
import logging
import math
import re
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Set

logger = logging.getLogger("pubcast.pubworld_private")


def _finite(v: Any, lo: float, hi: float) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi else None


_LIBRARY_ID = re.compile(r"[A-Za-z0-9._~-]{1,80}")
# the dog program (static/world_pet.js): what it can be doing, its bark faces, and the only words its bubble may carry
# (a fixed list, so a pet can never be used to pass messages around the chat and its moderation)
PET_ACTS = ("follow", "stay", "sit", "speak", "fetch", "return", "treat", "eat", "dead", "up", "idle")
PET_MOODS = ("happy", "sad", "confused", "")
PET_WORDS = ("", "Woof!", "Woof! Woof!", "Woof?", "Woo\u2026", "nom nom nom")
PET_CUES = ("", "throw", "treat")
PEER_MAX_AGE = 15.0


def _pos(v: Any) -> Optional[List[float]]:
    if not (isinstance(v, list) and len(v) == 2):
        return None
    p = [_finite(v[0], -1e5, 1e5), _finite(v[1], -1e5, 1e5)]
    return None if None in p else [round(p[0], 2), round(p[1], 2)]


def _avatar(v: Any) -> str:
    return v if isinstance(v, str) and _LIBRARY_ID.fullmatch(v) else ""


def _pet(v: Any) -> Optional[Dict[str, Any]]:
    """A companion the walker's own page drives (the dog). Only these fields, cleaned, ever reach anyone else."""
    if not isinstance(v, dict):
        return None
    pos = _pos(v.get("pos"))
    if pos is None:
        return None
    act = v.get("act") if v.get("act") in PET_ACTS else "idle"
    mood = v.get("mood") if v.get("mood") in PET_MOODS else ""
    ball = _pos(v.get("ball"))
    return {"avatar": _avatar(v.get("avatar")), "name": str(v.get("name") or "")[:24], "pos": pos,
            "vx": _finite(v.get("vx"), -1e4, 1e4) or 0.0, "vy": _finite(v.get("vy"), -1e4, 1e4) or 0.0,
            "moving": v.get("moving") is True, "run": v.get("run") is True, "act": act, "mood": mood,
            "words": v.get("words") if v.get("words") in PET_WORDS else "", "ball": ball,
            "bh": (_finite(v.get("bh"), 0, 240) or 0.0) if ball else 0.0,
            "cue": v.get("cue") if v.get("cue") in PET_CUES else "",
            "seq": int(v["seq"]) if isinstance(v.get("seq"), int) and 0 <= v["seq"] < 2 ** 31 else 0}


class PubWorldPrivate:
    def __init__(self) -> None:
        self._by_user: Dict[str, Set[Any]] = {}
        self._presence: Dict[str, Dict[str, Any]] = {}
        self._names: Dict[str, str] = {}                     # display names, from the user database, never from the page
        self._roles: Dict[str, str] = {}                     # each verified person's role, from their proven token
        self._ids_by_key: Dict[str, str] = {}
        self.on_room_change: Optional[Callable[[str, str, str], None]] = None      # (person, room they left, room they entered)
        self.pending_for: Optional[Callable[[str], List[Dict[str, Any]]]] = None   # what a newly connected page of this person must be told (host holds)
        self.tag_of: Optional[Callable[[str], Dict[str, Any]]] = None    # name tag extras from the host: {"ai", "real_name"}

    def register(self, user_id: str, ws: Any, role: Optional[str] = None) -> None:
        if isinstance(user_id, str) and user_id.strip():
            self._by_user.setdefault(user_id.casefold(), set()).add(ws)
            if role is not None:
                self._roles[user_id.casefold()] = str(role)
            self._ids_by_key[user_id.casefold()] = user_id

    def sockets_of(self, user_id: str) -> List[Any]:
        """Every walker socket this person has open (a page, or an AI's connector)."""
        return list(self._by_user.get(str(user_id).casefold(), ()))

    def role(self, user_id: str) -> Optional[str]:
        return self._roles.get(str(user_id).casefold())

    def people(self) -> List[str]:
        """Everyone with a verified walker socket open, as they proved themselves."""
        return [self._ids_by_key.get(k, k) for k in self._by_user]

    def unregister(self, ws: Any) -> None:
        for key in list(self._by_user):
            self._by_user[key].discard(ws)
            if not self._by_user[key]:
                del self._by_user[key]
                self._presence.pop(key, None)                  # the last socket of a person is gone: they are no longer on the roster
                self._roles.pop(key, None); self._ids_by_key.pop(key, None)

    # ---- who is where: only what a verified walker says about itself, cleaned, and the round trip the host measures itself ----
    def update_presence(self, user_id: str, data: Dict[str, Any], now: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """Store what a verified walker says about itself. Returns the record as it was before ({} for a first report),
        or None when nothing was stored (an unverified socket never appears on the roster)."""
        key = str(user_id).casefold()
        if key not in self._by_user:
            return None
        pos = data.get("pos")
        pos = [_finite(pos[0], -1e5, 1e5), _finite(pos[1], -1e5, 1e5)] if isinstance(pos, list) and len(pos) == 2 else None
        if pos is not None and None in pos:
            pos = None
        old = self._presence.get(key) or {}
        rec = {"user_id": str(user_id), "room": str(data.get("room") or "")[:80], "view": str(data.get("view") or "")[:80],
               "pos": pos, "char": str(data.get("char") or "")[:48], "fps": _finite(data.get("fps"), 0, 1000),
               "meshes": _finite(data.get("meshes"), 0, 1e4), "bones": _finite(data.get("bones"), 0, 1e4), "tris": _finite(data.get("tris"), 0, 1e8),
               "rtt_ms": old.get("rtt_ms"), "seen": time.time() if now is None else now,
               # what the other players see: the avatar, which way it is going, and any companion
               "avatar": _avatar(data.get("avatar")), "vx": _finite(data.get("vx"), -1e4, 1e4) or 0.0,
               "vy": _finite(data.get("vy"), -1e4, 1e4) or 0.0, "moving": data.get("moving") is True, "pet": _pet(data.get("pet"))}
        self._presence[key] = rec
        if old and old.get("room") != rec["room"] and self.on_room_change:
            try:
                self.on_room_change(str(user_id), old.get("room", ""), rec["room"])
            except Exception:                                  # a listener must never break the socket
                logger.exception("room change listener failed")
        return dict(old)

    def update_move(self, user_id: str, data: Dict[str, Any], now: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """A quick position update between presence reports (several a second while walking). Keeps the host's
        measurements from the last presence. Returns the record as it was before, or None if nothing was stored."""
        key = str(user_id).casefold()
        if key not in self._by_user:
            return None
        old = dict(self._presence.get(key) or {})
        pos = _pos(data.get("pos"))
        if pos is None:
            return None
        rec = dict(old) if old else {"user_id": str(user_id), "fps": None, "meshes": None, "bones": None, "tris": None, "rtt_ms": None}
        rec.update({"room": str(data.get("room") or "")[:80], "view": str(data.get("view") or "")[:80], "pos": pos,
                    "char": str(data.get("char") or rec.get("char") or "")[:48], "avatar": _avatar(data.get("avatar")),
                    "vx": _finite(data.get("vx"), -1e4, 1e4) or 0.0, "vy": _finite(data.get("vy"), -1e4, 1e4) or 0.0,
                    "moving": data.get("moving") is True, "pet": _pet(data.get("pet")),
                    "seen": time.time() if now is None else now})
        self._presence[key] = rec
        if old and old.get("room") != rec["room"] and self.on_room_change:
            try:
                self.on_room_change(str(user_id), old.get("room", ""), rec["room"])
            except Exception:
                logger.exception("room change listener failed")
        return old

    def set_name(self, user_id: str, name: str) -> None:
        if isinstance(user_id, str) and user_id.strip():
            self._names[user_id.casefold()] = (str(name or "").strip() or user_id)[:40]

    def name_of(self, user_id: str) -> str:
        return self._names.get(str(user_id).casefold(), str(user_id))

    def record(self, user_id: str) -> Optional[Dict[str, Any]]:
        """A copy of what this verified walker last said about itself, or None."""
        key = str(user_id).casefold()
        rec = self._presence.get(key) if key in self._by_user else None
        return dict(rec) if rec else None

    def public(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        """What other players may know about someone: never their measurements, round trip or the host's notes."""
        key = rec["user_id"].casefold()
        out = {"user": rec["user_id"], "name": self._names.get(key, rec["user_id"]), "room": rec.get("room", ""),
               "view": rec.get("view", ""), "pos": rec.get("pos"), "char": rec.get("char", ""), "avatar": rec.get("avatar", ""),
               "vx": rec.get("vx", 0.0), "vy": rec.get("vy", 0.0), "moving": bool(rec.get("moving")), "pet": rec.get("pet"),
               "ai": False, "real_name": ""}
        if self.tag_of:                                   # name tags: decided by the host, never by the page
            try:
                tag = self.tag_of(rec["user_id"]) or {}
                out["ai"], out["real_name"] = bool(tag.get("ai")), str(tag.get("real_name") or "")[:60]
            except Exception:
                logger.exception("name tag lookup failed")
        return out

    def neighbours(self, user_id: str, room: str, view: str, now: Optional[float] = None) -> List[str]:
        """Everyone else standing in the same picture (same room and view), fresh within PEER_MAX_AGE."""
        t = time.time() if now is None else now
        me = str(user_id).casefold()
        return [r["user_id"] for k, r in self._presence.items()
                if k != me and k in self._by_user and r.get("room") == room and r.get("view") == view and room
                and r.get("pos") is not None and t - r.get("seen", 0) <= PEER_MAX_AGE]

    def peers_for(self, user_id: str, now: Optional[float] = None) -> List[Dict[str, Any]]:
        mine = self._presence.get(str(user_id).casefold())
        if not mine or mine.get("pos") is None:
            return []
        return [self.public(self._presence[n.casefold()]) for n in self.neighbours(user_id, mine.get("room", ""), mine.get("view", ""), now)]

    def set_rtt(self, user_id: str, ms: float) -> None:
        rec = self._presence.get(str(user_id).casefold())
        if rec is not None and _finite(ms, 0, 1e6) is not None:
            rec["rtt_ms"] = round(float(ms), 1)

    def roster(self, max_age: float = 15.0, now: Optional[float] = None) -> List[Dict[str, Any]]:
        t = time.time() if now is None else now
        return [dict(r, age=round(t - r["seen"], 1)) for k, r in sorted(self._presence.items()) if k in self._by_user and t - r["seen"] <= max_age]

    def connected(self, user_id: str) -> int:
        return len(self._by_user.get(str(user_id).casefold(), ()))

    async def send(self, user_ids: Iterable[str], event: Dict[str, Any]) -> int:
        """Send `event` to every verified socket of the named people. Returns how many sockets it was written to."""
        wire = json.dumps(event)
        delivered = 0
        for uid in {u.casefold() for u in user_ids if isinstance(u, str) and u}:
            for ws in list(self._by_user.get(uid, ())):
                try:
                    await ws.send_text(wire)
                    delivered += 1
                except Exception:
                    logger.warning("private walker delivery failed; dropping that socket")
                    self.unregister(ws)
        return delivered


__all__ = ["PubWorldPrivate", "PET_ACTS", "PET_MOODS", "PET_WORDS", "PET_CUES"]
