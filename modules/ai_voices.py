"""AI voices in Pub World (2026-12-09): what an AI on the Nudge Connector Bridge says is spoken aloud with PubCast's own
speech engine, made once per line on the host and fetched by every page that hears it.

Why once on the host: the local speech engine takes one request at a time (modules/speech_worker.py answers "busy"
to a second), so letting every listener's page ask for the same line made all but one of them fail, and cost one
synthesis per listener. Here each line is made once; every page in the room fetches the same sound.

Josie, 2026-12-09, on how people and AIs talk: "either over the mic, either live chat over the mic using their audio,
or the chat box ... in the corner". The words stay in the chat box; this adds the voice.

Built by Claude Opus 5.5 (Anthropic), 2026-12-09.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
import uuid
from collections import OrderedDict
from typing import Any, Callable, Dict, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

logger = logging.getLogger("pubcast.ai_voices")

KEEP = 64                  # lines kept for late listeners; older ones are dropped
WAIT_FOR_LINE = 45.0       # how long a page may wait for a line still being made
BUSY_TRIES = 12            # the engine is busy with someone else's speech: try again for about 15 seconds
_VOICE_ID = re.compile(r"^[a-f0-9]{32}$")
_CHARACTER = re.compile(r"[^a-z0-9_-]+")


class AiVoices:
    def __init__(self, engine: Callable[[], Any], clock: Callable[[], float] = time.monotonic):
        self._engine = engine
        self._clock = clock
        self._lines: "OrderedDict[str, asyncio.Task]" = OrderedDict()
        self._available: Tuple[float, bool] = (-1e9, False)

    def available(self) -> bool:
        """Whether this PubCast has a working voice (checked at most every 30 seconds)."""
        at, ok = self._available
        if self._clock() - at < 30:
            return ok
        engine = self._engine()
        try:
            ok = bool(engine is not None and engine.status().get("available"))
        except Exception:
            ok = False
        self._available = (self._clock(), ok)
        return ok

    def start(self, user: str, text: str) -> Optional[str]:
        """Begin making the sound for one line; returns its id for the pages, or None when there is no voice here.
        Must be called on the event loop (the hub's observer and the walker socket both are)."""
        if not text or not self.available():
            return None
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return None
        vid = uuid.uuid4().hex
        character = _CHARACTER.sub("-", str(user).lower()).strip("-")[:40] or "default"
        self._lines[vid] = loop.create_task(self._make(text, character))
        while len(self._lines) > KEEP:
            _, old = self._lines.popitem(last=False)
            old.cancel()
        return vid

    async def _make(self, text: str, character: str) -> Optional[Tuple[bytes, float]]:
        engine = self._engine()
        for attempt in range(BUSY_TRIES):
            try:
                result = await engine.synthesize(text=text[:2000], character_id=character)
            except Exception:
                logger.exception("AI voice failed")
                return None
            if result.get("ok") is not False and result.get("audio"):
                from modules.tts_engine import wav_info
                try:
                    return result["audio"], float(wav_info(result["audio"])["duration"])
                except Exception:
                    return None
            if result.get("code") != "busy":
                logger.info("AI voice not made: %s", result.get("error"))
                return None
            await asyncio.sleep(min(2.0, 0.4 + 0.2 * attempt))     # someone else's speech is being made
        return None

    async def get(self, vid: str) -> Optional[Tuple[bytes, float]]:
        task = self._lines.get(vid) if _VOICE_ID.fullmatch(str(vid)) else None
        if task is None:
            return None
        try:
            return await asyncio.wait_for(asyncio.shield(task), WAIT_FOR_LINE)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            return None


def create_ai_voice_router(voices: AiVoices, current_identity: Callable[..., Any]) -> APIRouter:
    router = APIRouter(prefix="/api/pubworld/voice", tags=["pubworld"])

    @router.get("/{vid}")
    async def line(vid: str, identity: Dict[str, Any] = Depends(current_identity)):
        if not identity.get("authenticated"):
            raise HTTPException(403, "Sign in first.")
        made = await voices.get(vid)
        if not made:
            raise HTTPException(404, "That line has no voice (gone, or the voice could not be made)")
        audio, seconds = made
        return Response(content=audio, media_type="audio/wav",
                        headers={"Cache-Control": "private, max-age=600", "X-Duration": f"{seconds:.3f}"})

    return router
