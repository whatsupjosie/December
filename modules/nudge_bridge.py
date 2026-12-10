"""The Nudge Connector Bridge: an AI working in its own app (Claude, ChatGPT, Gemini, Grok, a local model) comes into
PubCast as a walker, sees the room, speaks, moves, and is nudged by Jeremy Cricket like any character.

Josie, 2026-12-08: "Connector to act as a tunnel, feeding Claude actively, and all of their text and stuff appears
directly in Pubcast as if they are directly in the room ... we could still transmit them images and just maps of the room
and everybody's location in it so they can still interact and do so actively." And: "we'll have to somehow extend the
nudge protocol and call it the nudge connector bridge."

How it fits what was already built:
- The AI's connector (nudge_bridge/connector.py) signs in and opens the same live link a walking page opens
  (/pubworld/ws/...). Doors, knocks, being seen, the host's controls and bans work for it unchanged.
- Speaking is new for every walker, person or AI: a "say" on that link. In a room with a chat room of its own (its
  live id) the words go through hub.post_chat_message, so they are saved, witnessed by the Black Box, heard by
  Jeremy's room conductor, and answered by the characters there. Every walker in that room is told, from the hub's
  observer, so a character's answer reaches them too.
- The Nudge Protocol (modules/room_conductor.py -> BotManager.nudge) gains AI walkers as candidates. A nudge for one is
  sent down its link; its connector hands it to the AI the next time it listens.
- The owner invites an AI here: an account, a one-time key, and the AI's place on the guest list.

Built by Claude Opus 5.5, 2026-12-08.
"""
from __future__ import annotations

import json
import logging
import re
import secrets
import sys
import threading
import time
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request

logger = logging.getLogger("pubcast.nudge_bridge")

SAY_MAX = 400                     # characters in one thing said
SAY_BURST, SAY_PER_SECOND = 3.0, 0.8
MACHINE_STREAK_MAX = 6            # as modules/bots.py: six machine turns in a row, then quiet until a person speaks
MODELS = ("Claude", "ChatGPT", "Gemini", "Grok", "Local model", "Other")
_USERNAME = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")
ROOT = Path(__file__).resolve().parent.parent


def clean_text(value: Any) -> str:
    """One line of speech: no control characters, collapsed spaces, at most SAY_MAX characters."""
    if not isinstance(value, str):
        return ""
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", value)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:SAY_MAX]


def username_for(name: str, taken: Callable[[str], bool]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:24] or "ai"
    if not base[0].isalnum():
        base = "ai-" + base
    if len(base) < 2:
        base = "ai-" + base
    candidate, n = base, 2
    while taken(candidate):
        candidate, n = f"{base}-{n}", n + 1
    return candidate


class NudgeBridge:
    """Which walkers are AIs come through the bridge, what they said last, and how they are nudged."""

    def __init__(self, world: Dict[str, Any], data_dir: Path, clock: Callable[[], float] = time.time):
        self.clock = clock
        self.live_of: Dict[str, str] = {}
        self.world_of: Dict[str, List[str]] = {}
        self.names: Dict[str, str] = {}
        for room in world.get("rooms") or []:
            rid, live = str(room.get("id") or ""), str(room.get("live_id") or "")
            self.names[rid] = str(room.get("name") or rid)
            if rid and live:
                self.live_of[rid] = live
                self.world_of.setdefault(live, []).append(rid)
        self._ais: Dict[str, Dict[str, Any]] = {}
        self._streak: Dict[str, int] = {}          # room (chat room or world room) -> machine turns in a row
        self._budget: Dict[str, Tuple[float, float]] = {}
        self._lock = threading.Lock()
        self._file = Path(data_dir) / "nudge_bridge" / "guests.json"
        self._ai_accounts: Optional[set] = None    # invited AI accounts, read once and kept current by save_guest
        # set by main.py: send an event to people's walker links; who is standing in a room (placed, door open)
        self.send: Optional[Callable[[List[str], Dict[str, Any]], Awaitable[int]]] = None
        self.people_in: Optional[Callable[[str], List[str]]] = None

    # ---- the AIs on the bridge right now ---------------------------------------------------------------------------
    def hello(self, user: str, data: Dict[str, Any]) -> Dict[str, Any]:
        model = str(data.get("model") or "").strip()[:40] or "AI"
        rec = {"user": user, "model": model, "nudges": data.get("nudges") is not False,
               "since": self.clock(), "last_said": 0.0}
        with self._lock:
            old = self._ais.get(user.casefold())
            if old:
                rec["last_said"] = old.get("last_said", 0.0)
            self._ais[user.casefold()] = rec
        return dict(rec)

    def forget(self, user: str) -> None:
        with self._lock:
            self._ais.pop(user.casefold(), None)
            self._budget.pop(user.casefold(), None)

    def is_ai(self, user: str) -> bool:
        return str(user).casefold() in self._ais

    def is_ai_account(self, user: str) -> bool:
        """An AI, for anyone's name tag: connected through the bridge now, or an account the owner made for an AI."""
        key = str(user).casefold()
        if key in self._ais:
            return True
        if self._ai_accounts is None:
            self._ai_accounts = {name.casefold() for name in self.guests()}
        return key in self._ai_accounts

    def ais(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._ais.values()]

    # ---- speaking ----------------------------------------------------------------------------------------------------
    def may_say(self, user: str) -> bool:
        """Bursts of three, then a little under one a second, for every walker (person or AI)."""
        now = self.clock()
        key = user.casefold()
        with self._lock:
            budget, at = self._budget.get(key, (SAY_BURST, now))
            budget = min(SAY_BURST, budget + (now - at) * SAY_PER_SECOND)
            if budget < 1.0:
                self._budget[key] = (budget, now)
                return False
            self._budget[key] = (budget - 1.0, now)
            if key in self._ais:
                self._ais[key]["last_said"] = now
        return True

    def said_event(self, user: str, name: str, text: str, room: str, at: float) -> Dict[str, Any]:
        return {"type": "said", "user": user, "name": name, "text": text, "room": room, "at": at, "ai": self.is_ai_account(user)}

    async def tell_room(self, room: str, event: Dict[str, Any]) -> int:
        if not self.send or not self.people_in:
            return 0
        return await self.send(self.people_in(room), event)

    def on_hub_event(self, kind: str, room: Optional[str], message: Dict[str, Any]) -> Optional[Tuple[List[str], Dict[str, Any]]]:
        """A chat line in a room's own chat (a world room's live id) reaches every walker standing in that room.
        Returns (world rooms, event) to deliver, or None. Called from the hub's observer (synchronous)."""
        if kind != "room" or not room or not isinstance(message, dict) or message.get("type") != "chat":
            return None
        rooms = self.world_of.get(room)
        payload = message.get("payload") or {}
        text = clean_text(payload.get("text"))
        if not rooms or not text:
            return None
        user = str(payload.get("user_id") or "")
        name = str(payload.get("user") or user)[:60]
        self.turn(room, user)
        event = self.said_event(user, name, text, "", float(payload.get("t") or self.clock()))
        event["chat_room"] = room
        return rooms, event

    # ---- the stop on machines talking among themselves --------------------------------------------------------------
    def is_machine(self, user: str) -> bool:
        """A character (bot-...) or an AI on the bridge. People are never machines."""
        return str(user).startswith("bot-") or self.is_ai(user)

    def turn(self, room: str, speaker: str) -> None:
        """Count machine turns in a row in a room; a person speaking starts the count again."""
        with self._lock:
            self._streak[room] = self._streak.get(room, 0) + 1 if self.is_machine(speaker) else 0

    def waiting_for_a_person(self, room: str) -> bool:
        """After MACHINE_STREAK_MAX machine turns in a row, AIs on the bridge wait for a person to speak (the same six
        the characters already stop at, modules/bots.py)."""
        return self._streak.get(room, 0) >= MACHINE_STREAK_MAX

    # ---- the Nudge Protocol ------------------------------------------------------------------------------------------
    def candidates(self, live_room: str) -> List[Tuple[str, float]]:
        """AI walkers who take nudges and stand in a world room whose chat is `live_room`: (user, when they last spoke)."""
        rooms = set(self.world_of.get(live_room, []))
        if not rooms or not self.people_in:
            return []
        here = {u.casefold() for r in rooms for u in self.people_in(r)}
        with self._lock:
            return [(r["user"], r.get("last_said", 0.0)) for k, r in self._ais.items() if k in here and r.get("nudges")]

    async def deliver_nudge(self, user: str, live_room: str, hint: str) -> bool:
        if not self.send:
            return False
        rooms = self.world_of.get(live_room, [])
        delivered = await self.send([user], {"type": "nudge", "from": "Jeremy Cricket", "hint": clean_text(hint) or
                                             "The room has gone quiet. Say something if you have something to say.",
                                             "room": rooms[0] if rooms else "", "at": self.clock()})
        if delivered:
            with self._lock:
                rec = self._ais.get(user.casefold())
                if rec:
                    rec["last_said"] = self.clock()          # a nudged AI goes to the back of the line
        return delivered > 0

    # ---- the guest list of invited AIs -------------------------------------------------------------------------------
    def guests(self) -> Dict[str, Dict[str, Any]]:
        try:
            data = json.loads(self._file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def save_guest(self, username: str, record: Dict[str, Any]) -> None:
        with self._lock:
            data = self.guests()
            data[username] = record
            self._file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._file.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self._file)
            self._ai_accounts = {name.casefold() for name in data}


def setup_text(server: str, username: str, key: str, model: str) -> Dict[str, str]:
    """What the owner pastes into the AI's own app. Paths are this computer's own, so they work as shown."""
    script = str(ROOT / "nudge_bridge" / "connector.py")
    python = sys.executable or "python"
    args = [script, "--server", server, "--user", username, "--model", model]
    desktop = {"mcpServers": {"pubcast": {"command": python, "args": args, "env": {"PUBCAST_BRIDGE_KEY": key}}}}
    quoted = " ".join(f'"{a}"' if " " in a else a for a in args)
    py = f'"{python}"' if " " in python else python
    return {
        "claude_desktop": json.dumps(desktop, indent=2),
        "claude_code": f"claude mcp add pubcast --scope user -e PUBCAST_BRIDGE_KEY={key} -- {py} {quoted}",
        "codex": "[mcp_servers.pubcast]\n" f"command = {json.dumps(python)}\n" f"args = {json.dumps(args)}\n"
                 f"env = {{ PUBCAST_BRIDGE_KEY = {json.dumps(key)} }}",
        "gemini": json.dumps({"mcpServers": {"pubcast": {"command": python, "args": args,
                                                         "env": {"PUBCAST_BRIDGE_KEY": key}}}}, indent=2),
        "any": f"{py} {quoted}   (with PUBCAST_BRIDGE_KEY={key} in its environment)",
    }


def create_bridge_router(bridge: NudgeBridge, userdb: Any, doors: Any, require_role: Callable[[str], Any],
                         nudge: Callable[[str, str], Awaitable[bool]], server_url: Callable[[Any], str],
                         disconnect: Optional[Callable[[str, str], Awaitable[int]]] = None):
    router = APIRouter(prefix="/api/bridge", tags=["nudge-bridge"])

    async def body_of(request: Request) -> Dict[str, Any]:
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(400, "Send JSON") from None
        if not isinstance(body, dict):
            raise HTTPException(400, "Send a JSON object")
        return body

    def actor(identity: Dict[str, Any]) -> str:
        return str(identity.get("sub") or identity.get("username") or identity.get("user_id") or "")

    @router.get("/guests")
    async def list_guests(identity: Dict[str, Any] = Depends(require_role("owner"))):
        here = {r["user"].casefold(): r for r in bridge.ais()}
        out = []
        for username, rec in sorted(bridge.guests().items()):
            live = here.get(username.casefold())
            out.append({"username": username, "name": rec.get("name", username), "model": rec.get("model", ""),
                        "created": rec.get("created"), "active": rec.get("active", True),
                        "connected": bool(live), "connected_as": (live or {}).get("model", "")})
        return {"guests": out, "models": list(MODELS)}

    @router.post("/guests")
    async def invite_ai(request: Request, identity: Dict[str, Any] = Depends(require_role("owner"))):
        body = await body_of(request)
        name = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()[:40]
        model = str(body.get("model") or "").strip()
        if not name:
            raise HTTPException(400, "Give the AI a name")
        if model not in MODELS:
            raise HTTPException(400, "Choose which AI it is: " + ", ".join(MODELS))
        existing = bridge.guests()
        taken_cache: Dict[str, bool] = {}

        username = None
        for _ in range(50):
            candidate = username_for(name, lambda u: u in existing or taken_cache.get(u, False))
            if not _USERNAME.match(candidate):
                candidate = "ai-" + secrets.token_hex(3)
            key = secrets.token_urlsafe(24)
            made = await userdb.create_member(candidate, key, "guest", name, "")
            if made:
                username = candidate
                break
            taken_cache[candidate] = True
        if not username:
            raise HTTPException(409, "Could not find a free account name; try another name")
        try:
            doors.set_invited("_place", username, True)
        except ValueError as exc:
            raise HTTPException(409, f"The account was made but the guest list is full: {exc}") from None
        bridge.save_guest(username, {"name": name, "model": model, "created": time.time(), "by": actor(identity),
                                     "active": True})
        return {"ok": True, "username": username, "name": name, "model": model, "key": key,
                "setup": setup_text(server_url(request), username, key, model)}

    @router.post("/guests/{username}/key")
    async def new_key(username: str, request: Request, identity: Dict[str, Any] = Depends(require_role("owner"))):
        """A new key; the old one stops working. Used when a key is lost or shown to the wrong person."""
        rec = bridge.guests().get(username)
        if not rec:
            raise HTTPException(404, "No invited AI by that name")
        from modules import auth as auth_module
        key = secrets.token_urlsafe(24)
        await userdb.update_password_hash(username, auth_module.get_password_hash(key))
        doors.set_invited("_place", username, True)
        bridge.save_guest(username, dict(rec, active=True))
        return {"ok": True, "username": username, "key": key,
                "setup": setup_text(server_url(request), username, key, rec.get("model", "Other"))}

    @router.post("/guests/{username}/revoke")
    async def revoke(username: str, identity: Dict[str, Any] = Depends(require_role("owner"))):
        """Takes the AI off the guest list, changes its key to one nobody has, and closes its links if it is here now.
        Nothing is deleted; a new key (above) brings it back."""
        rec = bridge.guests().get(username)
        if not rec:
            raise HTTPException(404, "No invited AI by that name")
        from modules import auth as auth_module
        await userdb.update_password_hash(username, auth_module.get_password_hash(secrets.token_urlsafe(32)))
        doors.set_invited("_place", username, False)
        bridge.save_guest(username, dict(rec, active=False))
        closed = await disconnect(username, "The owner took this AI off the guest list.") if disconnect else 0
        return {"ok": True, "username": username, "active": False, "disconnected": closed}

    @router.post("/nudge")
    async def nudge_room(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
        """Staff can ask Jeremy to nudge a room now, through the same Nudge Protocol he uses himself."""
        body = await body_of(request)
        room = str(body.get("room") or "").strip()
        live = bridge.live_of.get(room, room if room in bridge.world_of else "")
        if not live:
            raise HTTPException(404, "That room has no conversation of its own")
        hint = clean_text(body.get("hint")) or "Someone would like to hear from you."
        return {"ok": True, "room": room, "nudged": bool(await nudge(live, hint))}

    return router
