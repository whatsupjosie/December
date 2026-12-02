"""modules/vdi_chat_input.py: people's chat as one extra input to the installed VDI.

Decision record: DECISION-2026-12-01-VDI-CHAT, in
handoffs/decisions/DECISION_2026-12-01_VDI_CHAT_AND_NOV22_MEMORY.md.

The engine in ``modules/evo/vdi_engine.py`` (the "Viewer Dynamics Index") reads
faces, room audio, topic weight and the performer. It never heard chat. The
parked chat engine (``modules/vdi_chat_engine.py``, the "Voice Dominance Index";
byte-identical to parts-assembly 7e5b6d0, blob 6e13c184d2b816afee25d0847672a6b30d930a43)
reads chat speed, word length, sentiment, reactions and bond strength. This
module feeds people's chat lines to the chat engine and hands its score to
``EVOOrchestrator``, which blends it into the installed VDI at a small weight.

What it deliberately does:

* Reads people only. The host passes the bots to ``skip_user`` so a character's
  own lines are never read as the audience.
* Returns ``None`` when nobody has chatted in the last minute, so a quiet room
  is "no chat signal" and never pulls the installed VDI anywhere.
* Counts the people who chatted recently itself (``recent_chatters``). The chat
  engine's own ``active_users`` counts only people given a session record, and
  nothing in PubCast keeps one, so on its own it reads 0 while people chat.
* Never registers a session record. PubCast keeps no history across visits
  (prior sessions, minutes watched, voluntary returns). Inventing zeros would
  tell the engine "known brand-new audience" (bond strength about 0.05) where
  its own design for "unknown" is 0.2. So bond strength stays at that design
  default until a real history exists. ``ChatVDIInput.engine`` is the place to
  call ``update_session`` once PubCast records one.
* Never raises into chat. A failure here is logged at debug level and the
  message goes on.

Off switch: ``PUBCAST_VDI_CHAT=off``. Weight: ``PUBCAST_VDI_CHAT_WEIGHT``
(0 to 1, default 0.20, Claude's pick, hers to change).
"""
from __future__ import annotations

import asyncio
import logging
import os
import threading
import time
from typing import Any, Callable, Dict, Optional

from .vdi_chat_engine import ChatEvent, ListenerArousalIndex, VDIEngine as ChatVDIEngine, VDIReport as ChatVDIReport

logger = logging.getLogger("pubcast.vdi_chat_input")

DECISION_ID = "DECISION-2026-12-01-VDI-CHAT"
DEFAULT_WEIGHT = 0.20
# The chat engine calls a person "active" if heard in the last ten minutes.
ACTIVE_SECONDS = 600.0
_OFF = {"0", "off", "false", "no"}


def enabled() -> bool:
    """On unless ``PUBCAST_VDI_CHAT`` is 0, off, false or no."""
    return os.getenv("PUBCAST_VDI_CHAT", "").strip().lower() not in _OFF


def weight() -> float:
    """How much chat counts in the installed VDI: ``PUBCAST_VDI_CHAT_WEIGHT`` (0 to 1) or 0.20."""
    raw = os.getenv("PUBCAST_VDI_CHAT_WEIGHT", "").strip()
    if not raw:
        return DEFAULT_WEIGHT
    try:
        value = float(raw)
    except ValueError:
        logger.warning("PUBCAST_VDI_CHAT_WEIGHT=%r is not a number; using %.2f", raw, DEFAULT_WEIGHT)
        return DEFAULT_WEIGHT
    if not 0.0 <= value <= 1.0:
        logger.warning("PUBCAST_VDI_CHAT_WEIGHT=%r is outside 0 to 1; using %.2f", raw, DEFAULT_WEIGHT)
        return DEFAULT_WEIGHT
    return value


class ChatVDIInput:
    """Owns one chat engine; fed by the host's chat callback, read by the EVO tick."""

    def __init__(self, engine: Optional[ChatVDIEngine] = None):
        self.engine = engine if engine is not None else ChatVDIEngine()
        self._lock = threading.Lock()
        self._chatters: Dict[str, float] = {}
        self._last_chat_at: Optional[float] = None
        self._heard = 0
        self._last_report: Optional[ChatVDIReport] = None

    def observe(self, user_id: Any, text: Any, room_id: str = "", timestamp: Optional[float] = None) -> bool:
        """Take in one person's chat line. Returns False for an empty line or an anonymous speaker."""
        user = str(user_id or "").strip()
        body = str(text or "")
        if not user or user == "anon" or not body.strip():
            return False
        when = float(timestamp) if timestamp is not None else time.time()
        with self._lock:
            self.engine.ingest_chat_event(ChatEvent(user_id=user, text=body, timestamp=when, room_id=room_id or "hub"))
            self._chatters[user] = when
            self._last_chat_at = when
            self._heard += 1
            self._forget_stale(when)
        return True

    def score(self) -> Optional[float]:
        """The chat VDI (0 to 1), or None if nobody has chatted in the last minute."""
        with self._lock:
            now = time.time()
            if self._last_chat_at is None or now - self._last_chat_at > ListenerArousalIndex.WINDOW_SECONDS:
                return None
            self._last_report = self.engine.get_vdi()
            return float(self._last_report.vdi)

    def snapshot(self) -> Dict[str, Any]:
        """Plain numbers for status pages. Reading it does not move the engine's smoothing."""
        with self._lock:
            now = time.time()
            self._forget_stale(now)
            report = self._last_report
            return {
                "decision": DECISION_ID,
                "people_heard": self._heard,
                "recent_chatters": len(self._chatters),
                "seconds_since_chat": None if self._last_chat_at is None else round(now - self._last_chat_at, 1),
                "last_chat_vdi": None if report is None else round(report.vdi, 4),
                "last_lai": None if report is None else round(report.lai, 4),
                "last_cbs": None if report is None else round(report.cbs, 4),
                "last_cci": None if report is None else round(report.cci, 4),
                "last_voice_mode": None if report is None else report.voice_mode.value,
                "bond_strength_note": "cbs is the chat engine's default for an unknown audience; PubCast keeps no session history yet",
            }

    def _forget_stale(self, now: float) -> None:
        cutoff = now - ACTIVE_SECONDS
        for user in [u for u, t in self._chatters.items() if t < cutoff]:
            del self._chatters[user]


_input: Optional[ChatVDIInput] = None
_input_lock = threading.Lock()


def get_input() -> ChatVDIInput:
    """The one chat input the host shares between the chat callback and the EVO tick."""
    global _input
    with _input_lock:
        if _input is None:
            _input = ChatVDIInput()
        return _input


def reset_input() -> None:
    """Drop the shared input (tests only)."""
    global _input
    with _input_lock:
        _input = None


def make_chat_observer(
    existing_callback: Optional[Callable] = None,
    skip_user: Optional[Callable[[str], bool]] = None,
    chat_input: Optional[ChatVDIInput] = None,
) -> Callable:
    """Wrap ``hub.on_chat_callback`` so every person's line also reaches the chat input.

    The original callback runs first and its result is returned unchanged. Anything that
    goes wrong here is swallowed (debug log) so chat is never held up or broken by it.
    ``skip_user(user_id) -> True`` keeps a speaker out (the host passes the bots).
    """
    async def _observer(payload: Dict[str, Any]) -> Any:
        result = None
        if existing_callback is not None:
            result = existing_callback(payload)
            if asyncio.iscoroutine(result):
                result = await result
        try:
            user_id = str(payload.get("user_id") or payload.get("user") or "")
            if user_id and not (skip_user is not None and skip_user(user_id)):
                (chat_input if chat_input is not None else get_input()).observe(
                    user_id, payload.get("text"), room_id=str(payload.get("room") or ""),
                )
        except Exception as exc:
            logger.debug("VDI chat input skipped one line: %s", exc)
        return result

    return _observer
