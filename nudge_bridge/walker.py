"""An AI's walker: the same live link a walking page opens (/pubworld/ws/...), held by the AI's connector.

It signs in with the AI's own account, says which AI it is (bridge_hello), reports where it stands every two seconds,
walks the page's own paths, and keeps what happens around it as plain present-tense lines for the AI to hear.
"""
from __future__ import annotations

import asyncio
import collections
import json
import logging
import math
import secrets
import time
from typing import Any, Deque, Dict, List, Optional, Tuple

import httpx
import websockets

from . import geometry as geo

logger = logging.getLogger("nudge_bridge.walker")

PRESENCE_EVERY = 2.0
STEP_EVERY = 0.12
EVENTS_KEPT = 200


class BridgeError(Exception):
    """Something the AI should be told in plain words."""


class BridgeWalker:
    def __init__(self, server: str, user: str, key: str, model: str, nudges: bool = True, char: str = "pete",
                 avatar: str = ""):
        self.server = server.rstrip("/")
        self.user, self.key, self.model, self.nudges = user, key, model, nudges
        self.char, self.avatar = char, avatar
        self.world: Dict[str, Any] = {}
        self.rooms: Dict[str, Dict[str, Any]] = {}
        self.doors: Dict[str, Any] = {}
        self.room: str = ""
        self.view: Dict[str, Any] = {}
        self.pos: Optional[Tuple[float, float]] = None
        self.moving = False
        self.peers: Dict[str, Dict[str, Any]] = {}         # user key -> what the server last said about them
        self.name = user
        self.events: Deque[Tuple[int, float, str]] = collections.deque(maxlen=EVENTS_KEPT)
        self._seq = 0
        self._heard_to = 0                                  # the last event the AI has been told about
        self._cond: Optional[asyncio.Condition] = None
        self._ws: Any = None
        self._tasks: List[asyncio.Task] = []
        self._replies: Dict[str, asyncio.Future] = {}
        self._walk: Optional[asyncio.Task] = None
        self.connected = False
        self.stopped = False
        self.banned = ""

    # ---- connecting ------------------------------------------------------------------------------------------------
    async def _login(self) -> str:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(self.server + "/api/auth/login", json={"username": self.user, "password": self.key})
            if r.status_code in (401, 403):
                raise BridgeError("PubCast did not accept this AI's account key. Ask the owner for a new key.")
            if r.status_code == 429:
                raise BridgeError("Too many sign-in attempts; wait a minute and try again.")
            r.raise_for_status()
            token = r.json().get("access_token")
            if not self.world:
                w = await client.get(self.server + "/static/world/world.json")
                w.raise_for_status()
                self.world = w.json()
                self.rooms = {room["id"]: room for room in self.world.get("rooms") or []}
            try:
                me = await client.get(self.server + "/api/auth/verify", headers={"Authorization": f"Bearer {token}"})
                if me.status_code == 200:
                    self.name = str(me.json().get("username") or self.name)
            except httpx.HTTPError:
                pass
            return str(token)

    async def connect(self) -> None:
        if self.connected:
            return
        if self.banned:
            raise BridgeError(f"The host removed this AI from PubCast. {self.banned}".strip())
        self._cond = self._cond or asyncio.Condition()
        token = await self._login()
        ws_url = self.server.replace("http://", "ws://", 1).replace("https://", "wss://", 1)
        self._ws = await websockets.connect(f"{ws_url}/pubworld/ws/nb_{secrets.token_hex(5)}", max_size=2 ** 20)
        await self._ws.send(json.dumps({"type": "auth", "token": token}))
        first = json.loads(await asyncio.wait_for(self._ws.recv(), 10))
        if first.get("type") == "auth_error":
            await self._ws.close()
            raise BridgeError("PubCast refused the sign-in: " + str(first.get("message") or ""))
        self.connected, self.stopped = True, False
        await self._ws.send(json.dumps({"type": "bridge_hello", "model": self.model, "nudges": self.nudges}))
        self._tasks = [asyncio.create_task(self._read()), asyncio.create_task(self._presence_loop())]
        for _ in range(50):                                  # the doors arrive straight after sign-in
            if self.doors:
                break
            await asyncio.sleep(0.1)

    async def close(self) -> None:
        self.stopped = True
        for t in self._tasks + ([self._walk] if self._walk else []):
            t.cancel()
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass
        self.connected = False
        self.room, self.view, self.pos, self.peers = "", {}, None, {}

    async def _send(self, msg: Dict[str, Any]) -> None:
        if not self.connected or self._ws is None:
            raise BridgeError("Not in PubCast right now. Use enter_pubcast first.")
        await self._ws.send(json.dumps(msg))

    # ---- what comes in -------------------------------------------------------------------------------------------
    async def _note(self, text: str) -> None:
        self._seq += 1
        self.events.append((self._seq, time.time(), text))
        if self._cond:
            async with self._cond:
                self._cond.notify_all()

    def _who(self, m: Dict[str, Any]) -> str:
        return str(m.get("name") or m.get("user") or "Someone")

    async def _read(self) -> None:
        try:
            async for raw in self._ws:
                try:
                    m = json.loads(raw)
                except ValueError:
                    continue
                await self._handle(m)
        except Exception as exc:                            # the link dropped
            logger.info("bridge link closed: %s", exc)
        finally:
            was = self.connected
            self.connected = False
            if was and not self.stopped:
                await self._note("Your link to PubCast dropped. Use enter_pubcast to come back in.")

    async def _handle(self, m: Dict[str, Any]) -> None:
        t = m.get("type")
        if t == "doors":
            self.doors = m
        elif t == "door_closed":
            self.doors = dict(m, type="doors")
            await self._note(f"The door to {self.room_name(m.get('room') or self.room)} is closed to you now.")
        elif t == "peers":
            if m.get("room") == self.room and m.get("view") == self.view.get("id"):
                old = set(self.peers)
                self.peers = {str(p["user"]).casefold(): p for p in m.get("peers") or []}
                for k in set(self.peers) - old:
                    await self._note(f"{self._who(self.peers[k])} is here.")
        elif t == "peer":
            if m.get("room") == self.room and m.get("view") == self.view.get("id"):
                k = str(m.get("user")).casefold()
                if k not in self.peers:
                    await self._note(f"{self._who(m)} comes into view.")
                self.peers[k] = m
            else:
                gone = self.peers.pop(str(m.get("user")).casefold(), None)
                if gone:
                    await self._note(f"{self._who(gone)} leaves.")
        elif t == "peer_left":
            gone = self.peers.pop(str(m.get("user")).casefold(), None)
            if gone:
                await self._note(f"{self._who(gone)} leaves.")
        elif t == "said":
            if str(m.get("user")).casefold() != self.user.casefold():
                await self._note(f"{self._who(m)} says: “{m.get('text', '')}”")
        elif t == "say_result":
            fut = self._replies.pop("say", None)
            if fut and not fut.done():
                fut.set_result(m)
        elif t == "nudge":
            await self._note(f"{m.get('from') or 'Jeremy Cricket'} nudges you: {m.get('hint') or ''}")
        elif t == "knock_result":
            fut = self._replies.pop("knock", None)
            if fut and not fut.done():
                fut.set_result(m)
            elif m.get("result") == "in":
                await self._note("The host let you in.")
        elif t == "host_notice":
            await self._note("Message from the host: " + str(m.get("text") or ""))
        elif t == "host_drive":
            pos = m.get("pos")
            if isinstance(pos, list) and len(pos) == 2 and self.view:
                await self._note("The host is moving your avatar.")
                self._start_walk([(float(pos[0]), float(pos[1]))])
        elif t == "host_release":
            await self._note("The host has given your avatar back to you.")
        elif t == "host_teleport":
            await self._note(f"The host sent you to {self.room_name(m.get('room'))}.")
        elif t == "host_timeout_end":
            await self._note("Your time out is over.")
        elif t == "banned":
            self.banned = str(m.get("reason") or "")
            self.stopped = True
            await self._note("The host removed you from PubCast." + (f" Reason: {self.banned}" if self.banned else ""))
        elif t == "bridge_ended":
            self.banned = str(m.get("reason") or "The owner ended this AI's invitation.")
            self.stopped = True
            await self._note(f"You are no longer invited to PubCast. {self.banned}")

    async def _presence_loop(self) -> None:
        while not self.stopped:
            try:
                if self.room and self.pos:
                    await self._ws.send(json.dumps(self._where(moving=self.moving, kind="presence")))
            except Exception:
                return
            await asyncio.sleep(PRESENCE_EVERY)

    def _where(self, moving: bool = False, kind: str = "presence", vx: float = 0.0, vy: float = 0.0) -> Dict[str, Any]:
        return {"type": kind, "room": self.room, "view": self.view.get("id", ""),
                "pos": [round(self.pos[0], 2), round(self.pos[1], 2)], "char": self.char, "avatar": self.avatar,
                "moving": moving, "vx": vx, "vy": vy}

    # ---- rooms ---------------------------------------------------------------------------------------------------
    def room_name(self, room_id: Any) -> str:
        if room_id == "_place":
            return "PubCast"
        room = self.rooms.get(str(room_id or ""))
        return str(room.get("name")) if room else str(room_id or "somewhere")

    def door_status(self, room_id: str) -> str:
        if (self.doors.get("place") or "") != "in":
            return str(self.doors.get("place") or "closed")
        return str((self.doors.get("rooms") or {}).get(room_id, "closed"))

    def walkable_rooms(self) -> List[str]:
        return [r for r, room in self.rooms.items() if any((v.get("zones") for v in room.get("views") or []))]

    def find_room(self, words: str) -> Optional[str]:
        w = words.strip().lower().replace("’", "'")
        for rid, room in self.rooms.items():
            if w in (rid.lower(), str(room.get("name", "")).lower(), str(room.get("live_id") or "").lower()):
                return rid
        hits = [rid for rid, room in self.rooms.items() if w and (w in str(room.get("name", "")).lower() or w in rid)]
        return hits[0] if len(hits) == 1 else None

    async def place(self, room_id: str, from_room: Optional[str] = None) -> None:
        room = self.rooms.get(room_id)
        if not room:
            raise BridgeError(f"There is no room called {room_id}.")
        view = next((v for v in room.get("views") or [] if v.get("zones")), None)
        if not view:
            raise BridgeError(f"{self.room_name(room_id)} has no floor to stand on yet.")
        status = self.door_status(room_id)
        if status != "in":
            raise BridgeError(f"The door to {self.room_name(room_id)} is not open to you ({status}). You can knock.")
        prev = self.room
        self.room, self.view, self.peers = room_id, view, {}
        start = geo.start_position(view, from_room or prev or None)
        self.pos = geo.nearest_walkable(view, start)
        await self._send(self._where(kind="presence"))
        await self._send({"type": "room_change", "room": room.get("live_id") or room_id, "world_room": room_id,
                          "view": view.get("id", "")})

    async def enter(self, room_id: str = "") -> str:
        await self.connect()
        place = str(self.doors.get("place") or "")
        if place != "in":
            return ("You are outside PubCast: the owner hasn't let this AI in yet. You can knock (knock tool) and "
                    "wait for the host to answer.")
        target = room_id or self.room or str(self.doors.get("arrival") or self.world.get("start") or "")
        if room_id:
            found = self.find_room(room_id)
            if not found:
                raise BridgeError("No room by that name. Rooms with a floor: " +
                                  ", ".join(self.room_name(r) for r in self.walkable_rooms()))
            target = found
        await self.place(target)
        await asyncio.sleep(0.4)
        return f"You are in {self.room_name(self.room)}."

    async def knock(self, room_id: str = "") -> str:
        await self.connect()
        door = "_place"
        if room_id:
            found = self.find_room(room_id)
            if not found:
                raise BridgeError("No room by that name.")
            door = found
        fut = asyncio.get_running_loop().create_future()
        self._replies["knock"] = fut
        await self._send({"type": "knock", "door": door})
        try:
            m = await asyncio.wait_for(fut, 10)
        except asyncio.TimeoutError:
            return "No answer came back from the door."
        return {"waiting": "You knocked. The host has been told; listen for their answer.",
                "in": "You're in.", "refused": "The host said no this time." + (f" Note: {m.get('note')}" if m.get("note") else ""),
                "no_answer": "Nobody is answering right now.",
                "wait": f"You can knock again in {m.get('retry_in')} seconds."}.get(m.get("result"), str(m.get("result")))

    # ---- moving --------------------------------------------------------------------------------------------------
    def _start_walk(self, route: List[Tuple[float, float]]) -> None:
        if self._walk and not self._walk.done():
            self._walk.cancel()
        self._walk = asyncio.create_task(self._walk_route(route))

    async def _walk_route(self, route: List[Tuple[float, float]]) -> None:
        try:
            for target in route:
                while self.pos and geo.dist(self.pos, target) > 0.5:
                    dx, dy = target[0] - self.pos[0], target[1] - self.pos[1]
                    d = math.hypot(dx, dy)
                    step = min(d, max(1.0, geo.walk_speed_px(self.view, self.pos, dx, dy) * STEP_EVERY))
                    self.pos = (self.pos[0] + dx / d * step, self.pos[1] + dy / d * step)
                    self.moving = True
                    await self._send(self._where(moving=True, kind="player_move", vx=dx / d, vy=dy / d))
                    await asyncio.sleep(STEP_EVERY)
        finally:
            self.moving = False
            if self.connected and self.pos:
                try:
                    await self._send(self._where(kind="presence"))
                except Exception:
                    pass

    async def walk_to(self, where: str) -> str:
        if not self.room or not self.pos:
            raise BridgeError("You aren't standing anywhere yet. Use enter_pubcast first.")
        v, w = self.view, where.strip()
        low = w.lower().replace("’", "'")
        # a person in this picture
        for p in self.peers.values():
            if low in (str(p.get("name", "")).lower(), str(p.get("user", "")).lower()) and p.get("pos"):
                there = (float(p["pos"][0]), float(p["pos"][1]))
                d = geo.dist(self.pos, there) or 1
                gap = 26 * geo.ppi_at(v, there[1])                   # about 26 inches away, on your side of them
                spot = geo.nearest_walkable(v, (there[0] + (self.pos[0] - there[0]) / d * gap,
                                                there[1] + (self.pos[1] - there[1]) / d * gap))
                return await self._go(spot, f"You walk over to {p.get('name') or p.get('user')}.")
        # a door (by where it leads)
        for door in v.get("doors") or []:
            to = str(door.get("to") or "")
            if low in (to.lower(), self.room_name(to).lower(), str(door.get("label") or "").lower()) or \
                    (len(low) > 3 and low in self.room_name(to).lower()):
                status = self.door_status(to)
                if status != "in":
                    return f"The door to {self.room_name(to)} is not open to you ({status}). You can knock."
                spot = geo.nearest_walkable(v, geo.snap_to_floor(v, door["at"]))   # doors often sit just off the floor
                said = await self._go(spot, "")
                if said.startswith("There's no way"):
                    return said
                prev = self.room
                await self.place(to, from_room=prev)
                return f"You go through the door to {self.room_name(to)}."
        # a spot in the room
        for h in v.get("hotspots") or []:
            if low in (str(h.get("label", "")).lower(), str(h.get("id", "")).lower()):
                spot = geo.nearest_walkable(v, geo.snap_to_floor(v, h["at"]))
                return await self._go(spot, f"You walk to the spot marked \u201c{h.get('label') or h.get('id')}\u201d.")
        # x,y in the picture
        try:
            x, y = (float(n) for n in w.replace(" ", "").split(","))
            return await self._go(geo.nearest_walkable(v, (x, y)), "You walk there.")
        except ValueError:
            pass
        names = [str(p.get("name") or p.get("user")) for p in self.peers.values()] + \
                [self.room_name(d.get("to")) for d in v.get("doors") or []] + [str(h.get("label")) for h in v.get("hotspots") or []]
        raise BridgeError("I couldn't find that here. You can walk to: " + ", ".join(dict.fromkeys(n for n in names if n)))

    async def _go(self, spot: Tuple[float, float], said: str) -> str:
        route = geo.find_path(self.view, self.pos, spot)
        if not route:
            return "There's no way to walk there from where you are."
        self._start_walk(route)
        await self._walk
        return said

    # ---- talking -------------------------------------------------------------------------------------------------
    async def say(self, text: str) -> str:
        if not self.room:
            raise BridgeError("You aren't in a room yet. Use enter_pubcast first.")
        fut = asyncio.get_running_loop().create_future()
        self._replies["say"] = fut
        await self._send({"type": "say", "text": text})
        try:
            m = await asyncio.wait_for(fut, 10)
        except asyncio.TimeoutError:
            return "It isn't clear the room heard you; the link may be slow."
        if m.get("ok"):
            return "Said."
        return {"waiting_for_a_person": "Not said: AIs and characters have spoken six times in a row here, so the room "
                                        "waits for a person to speak before any AI speaks again.",
                "too_fast": "Not said: a little slower, please.", "not_in_a_room": "Not said: you aren't standing in a room.",
                "empty": "Not said: there were no words.",
                "refused": "Not said. " + str(m.get("message") or "")}.get(m.get("reason"), "Not said.").strip()

    # ---- hearing -------------------------------------------------------------------------------------------------
    async def listen(self, seconds: float) -> List[str]:
        """Everything since the last listen; waits up to `seconds` for something to happen if nothing has."""
        self._cond = self._cond or asyncio.Condition()
        deadline = time.monotonic() + max(0.0, seconds)
        async with self._cond:
            while not any(seq > self._heard_to for seq, _, _ in self.events):
                left = deadline - time.monotonic()
                if left <= 0:
                    break
                try:
                    await asyncio.wait_for(self._cond.wait(), left)
                except asyncio.TimeoutError:
                    break
        new = [(seq, t) for seq, _, t in self.events if seq > self._heard_to]
        if new:
            self._heard_to = new[-1][0]
        return [t for _, t in new]
