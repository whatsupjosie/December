"""Live voice between people on the walking page (2026-12-09).

Josie, 2026-12-09, on how people talk: "either over the mic, either live chat over the mic using their audio, or the
chat box, you know, in the corner". The chat box and the microphone-to-text button were already built; this is the
"live chat over the mic using their audio" part, which she said yes to building.

How it works, and why this way:
- Each page that turns voice on opens one WebSocket here and sends its microphone as 16 kHz mu-law frames (20 ms
  each), only while the person is actually talking (the page's own voice gate) or holding push-to-talk. The host
  passes each frame to the other people standing in the same room who have voice on. Nothing is stored: frames are
  forwarded and forgotten, so walking-page voice is never recorded.
- Relayed by the host, not sent browser to browser: the same choice PubCast already made for guests' microphones
  (modules/participant_audio.py). It needs no outside STUN/TURN servers (PubCast is offline-first), works wherever the
  page itself reaches the host, and lets the host enforce mutes: a frame the speaker may not send never leaves here.
- Who hears whom is the same as who hears a typed line (main._bridge_hearers): everyone placed in the same room whose
  door is open to them, except anyone who muted the speaker for themselves. Josie's rule, 2026-12-08: "If any user
  wants to mute somebody ... But them muting somebody on their computer does not mute them for everyone else ... if
  the owner does it, or someone the owner is given authority to, that may ... mute that individual for everyone."
  A personal mute stops that one listener's copy; a mute (or chat ban) from the owner or staff stops the voice for
  everyone, and the speaker is told.
- AIs on the Nudge Connector Bridge do not hear voices (they work in text). The microphone-to-text button is how a
  person speaks to them.

Mu-law at 16 kHz is 128 kbit/s while someone talks and nothing while they don't. It was chosen over Opus so every
browser can encode and decode it with no codec support; the frame header names the codec, so Opus can be added later
without breaking pages.

Built by Claude Opus 5.5 (Anthropic), 2026-12-09.
"""
from __future__ import annotations

import asyncio
import json
import logging
import struct
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger("pubcast.walker_voice")

RATE = 16000                     # samples a second; one byte a sample (mu-law)
CODEC_MULAW = 1
FRAME_MIN, FRAME_MAX = 80, 1600  # 5 ms to 100 ms of audio in one frame
BURST_SECONDS = 2.0              # a sender may run ahead of real time by this much (a stall catching up) ...
SUSTAINED = 1.25                 # ... and refills at 1.25 x real time, so a flood is still cut off
OUTBOX_FRAMES = 40               # about 0.8 s queued per listener; a slow listener loses its oldest audio, nobody else waits
IDLE_SECONDS = 20.0              # no frame and no ping for this long: the connection is gone
CHECK_SECONDS = 2.0              # how often a talking person's ban is looked at again


@dataclass
class Link:
    user: str
    ws: WebSocket
    outbox: "asyncio.Queue[Any]" = field(default_factory=lambda: asyncio.Queue(OUTBOX_FRAMES))
    dropped: int = 0
    task: Optional[asyncio.Task] = None
    told_refused: str = ""
    told_listeners: int = -1


class WalkerVoice:
    """The relay. Everything it needs to know about people comes from the host, through these callables."""

    def __init__(self, *,
                 authenticate: Callable[[str], Optional[Tuple[str, str]]],
                 banned: Callable[[str], Tuple[bool, str]],
                 room_of: Callable[[str], Optional[str]],
                 hearers: Callable[[str, str], List[str]],
                 refusal: Callable[[str], str],
                 clock: Callable[[], float] = time.monotonic):
        self.authenticate, self.banned, self.room_of = authenticate, banned, room_of
        self.hearers, self.refusal, self.clock = hearers, refusal, clock
        self.links: Dict[str, Link] = {}
        self.relayed = 0                 # frames passed on (for the host's checks)

    def on(self, user: str) -> bool:
        return str(user).casefold() in self.links

    def listeners_of(self, speaker: str) -> List[Link]:
        """The voice links that hear `speaker` right now (same room, door open, not muted by them, voice on)."""
        room = self.room_of(speaker)
        if not room:
            return []
        me = speaker.casefold()
        out = []
        for user in self.hearers(room, speaker):
            link = self.links.get(user.casefold())
            if link is not None and user.casefold() != me:
                out.append(link)
        return out

    async def _drain(self, link: Link) -> None:
        """One task per listener sends its queue in order; a stall here never holds up a speaker or anyone else."""
        try:
            while True:
                item = await link.outbox.get()
                if item is None:
                    return
                if isinstance(item, bytes):
                    await asyncio.wait_for(link.ws.send_bytes(item), 5)
                else:
                    await asyncio.wait_for(link.ws.send_text(json.dumps(item)), 5)
        except Exception:
            return

    def _put(self, link: Link, item: Any) -> None:
        try:
            link.outbox.put_nowait(item)
        except asyncio.QueueFull:
            try:
                link.outbox.get_nowait()              # behind: the oldest audio goes, the newest is what matters live
                link.dropped += 1
            except asyncio.QueueEmpty:
                pass
            try:
                link.outbox.put_nowait(item)
            except asyncio.QueueFull:
                pass

    def _tell(self, link: Link, message: Dict[str, Any]) -> None:
        self._put(link, message)

    async def serve(self, ws: WebSocket) -> None:
        await ws.accept()
        try:
            hello = json.loads(await asyncio.wait_for(ws.receive_text(), 8.0))
        except Exception:
            await self._close(ws, 4401, "Sign in to use voice")
            return
        who = self.authenticate(str(hello.get("token") or "")) if isinstance(hello, dict) and hello.get("type") == "auth" else None
        if not who:
            await self._close(ws, 4401, "Sign in to use voice")
            return
        user = who[0]
        out, why = self.banned(user)
        if out:
            await self._close(ws, 4403, "Banned: " + str(why or "")[:200])
            return
        if hello.get("codec") != "mulaw16k":
            await self._close(ws, 1003, "This page sends a voice format the host does not take")
            return
        key = user.casefold()
        old = self.links.get(key)
        link = Link(user, ws)
        self.links[key] = link
        if old is not None:                           # voice opened again (another tab): the newest one speaks
            await self._end(old, 4409, "Voice was turned on in another window")
        link.task = asyncio.get_running_loop().create_task(self._drain(link), name="walker-voice-" + key)
        await ws.send_text(json.dumps({"type": "voice_ok", "user": user, "rate": RATE, "codec": "mulaw16k"}))
        sequence = -1
        capacity = RATE * BURST_SECONDS
        budget, refilled, checked = capacity, self.clock(), self.clock()
        try:
            while True:
                packet = await asyncio.wait_for(ws.receive(), IDLE_SECONDS)
                if packet["type"] == "websocket.disconnect":
                    break
                if self.links.get(key) is not link:
                    break
                text = packet.get("text")
                if text is not None:
                    if text == "ping":
                        self._listeners_note(link, user)
                    continue
                data = packet.get("bytes") or b""
                if not (5 + FRAME_MIN <= len(data) <= 5 + FRAME_MAX) or data[4] != CODEC_MULAW:
                    raise ValueError("not a voice frame")
                seq = struct.unpack_from("<I", data)[0]
                if seq <= sequence:
                    raise ValueError("voice frames out of order")
                sequence = seq
                now = self.clock()
                budget = min(capacity, budget + (now - refilled) * RATE * SUSTAINED)
                refilled = now
                budget -= len(data) - 5
                if budget < -RATE * 0.25:
                    raise ValueError("voice sent faster than real time")
                if now - checked > CHECK_SECONDS:
                    checked = now
                    out, why = self.banned(user)
                    if out:
                        await self._end(link, 4403, "Banned: " + str(why or "")[:200])
                        return
                refused = self.refusal(user)
                if refused != link.told_refused:
                    link.told_refused = refused
                    self._tell(link, {"type": "voice_refused", "reason": refused} if refused else {"type": "voice_allowed"})
                if refused:
                    continue                          # muted (or chat-banned) by the owner or staff: nobody hears it
                listeners = self.listeners_of(user)
                if not listeners:
                    self._listeners_note(link, user, 0)
                    continue
                name = user.encode("utf-8")[:64]
                frame = bytes([len(name)]) + name + data
                for other in listeners:
                    self._put(other, frame)
                self.relayed += 1
                self._listeners_note(link, user, len(listeners))
        except (WebSocketDisconnect, asyncio.TimeoutError, ValueError, RuntimeError, KeyError, TypeError,
                json.JSONDecodeError) as exc:
            if isinstance(exc, ValueError):
                logger.info("voice link for %s ended: %s", user, exc)
        finally:
            if self.links.get(key) is link:
                del self.links[key]
            await self._end(link, 1000, "")

    def _listeners_note(self, link: Link, user: str, count: Optional[int] = None) -> None:
        """Tell a speaker how many people can hear them, when that number changes (shown on their page)."""
        if count is None:
            count = len(self.listeners_of(user))
        if count != link.told_listeners:
            link.told_listeners = count
            self._tell(link, {"type": "voice_listeners", "count": count})

    async def _end(self, link: Link, code: int, reason: str) -> None:
        try:
            link.outbox.put_nowait(None)
        except asyncio.QueueFull:
            if link.task:
                link.task.cancel()
        await self._close(link.ws, code, reason)

    @staticmethod
    async def _close(ws: WebSocket, code: int, reason: str) -> None:
        try:
            await ws.close(code=code, reason=reason[:120])
        except Exception:
            pass

    async def end_for(self, user: str, reason: str) -> bool:
        """Close a person's voice (banned, booted, timed out by the host)."""
        link = self.links.pop(str(user).casefold(), None)
        if link is None:
            return False
        await self._end(link, 4403, reason)
        return True
