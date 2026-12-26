"""
thinking_context/mount.py
══════════════════════════
Drop-in FastAPI integration. Mount this in any FastAPI app in ~5 lines.

USAGE
─────

    # main.py (your app)
    from fastapi import FastAPI
    from thinking_context import mount, CharacterProfile

    app = FastAPI()

    class MyAdapter:
        \"\"\"Thin wrapper — implement these two methods for your app.\"\"\"

        async def get_recent_history(self, room: str, limit: int = 12):
            # Return recent messages as list of {"user_id", "text", "ts"} dicts
            return await your_hub.recent_messages(room, limit)

        async def nudge(self, room_id: str, hint: str) -> bool:
            # Inject hint and trigger your AI agent
            return await your_bots.inject_and_trigger(room_id, hint)

    adapter = MyAdapter()

    characters = [
        CharacterProfile(character_id="bot-1", name="Alice", role="host"),
        CharacterProfile(character_id="bot-2", name="Bob",   role="commentator"),
    ]

    mount(app, adapter, characters=characters)

That's it. Jeremy starts watching on startup, saves memory on shutdown,
and whispers to your bots whenever a room needs it.

OPTIONAL PARAMETERS
───────────────────

    mount(
        app,
        adapter,
        characters       = [...],        # list of CharacterProfile
        snapshot_path    = "data/memory_snapshot.json",
        poll_interval    = 5.0,          # seconds between Jeremy's room checks
        silence_threshold = 45.0,        # seconds of quiet before Jeremy considers nudging
        min_nudge_interval = 90.0,       # minimum seconds between nudges in same room
        drama_threshold  = 0.65,         # 0–1, how dramatic the room needs to be before nudging
        include_router   = True,         # mount /thinking-context/status endpoint
        startup_rooms    = [],           # room IDs to watch immediately on startup
                                         # (if empty, call tc.watch_room(room_id) yourself)
    )

RUNTIME API
───────────
After mount(), the ThinkingContext instance is available at:

    app.state.thinking_context

Use it to manage rooms:

    tc = app.state.thinking_context
    await tc.watch_room("my-room")
    await tc.release_room("my-room")

Or inject it with FastAPI dependency:

    from thinking_context import get_thinking_context
    from fastapi import Depends

    @app.post("/rooms/{room_id}/join")
    async def join_room(room_id: str, tc=Depends(get_thinking_context)):
        await tc.watch_room(room_id)

Rear View Foresight LLC — Feic Mo Chroí
"""
from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable, List, Optional

from fastapi import FastAPI, HTTPException, Request

from .jeremy import JeremyCricket, JeremyConfig, create_jeremy_cricket
from .memory import CharacterProfile, UniversalMemorySystem

logger = logging.getLogger("thinking_context")


# ─────────────────────────────────────────────────────────────────────────────
# ThinkingContext — the runtime handle your app gets back from mount()
# ─────────────────────────────────────────────────────────────────────────────

class ThinkingContext:
    """
    The live instance created by mount() or attached to a host-owned conductor.
    Stored at app.state.thinking_context.
    Use it to manage room lifecycles at runtime.
    """

    def __init__(self, jeremy: Any, memory: Any, *, owned_by_host: bool = False) -> None:
        self._jeremy = jeremy
        self._memory = memory
        self._owned_by_host = owned_by_host
        self._started_at = time.time()

    async def watch_room(self, room_id: str) -> None:
        """Start watching a room. Call when a room opens."""
        await self._jeremy.watch_room(room_id)

    async def release_room(self, room_id: str) -> None:
        """Stop watching a room. Call when a room closes."""
        await self._jeremy.release_room(room_id)

    async def on_message(
        self, room_id: str, user_id: str, text: str, *, message_id: Optional[str] = None
    ) -> Optional[bool]:
        """
        Notify Jeremy about a new message.
        Call this from your chat broadcast path — fire and forget.

        Example in your hub/broadcast function:
            asyncio.create_task(tc.on_message(room_id, user_id, text))
        """
        if self._owned_by_host:
            return await self._jeremy.on_message(room_id, user_id, text, message_id=message_id)
        await self._jeremy.on_message(room_id, user_id, text)

    @property
    def conductor(self) -> Any:
        """The existing scheduler behind this compatibility handle."""
        return self._jeremy

    @property
    def memory(self) -> Any:
        """Direct access to the memory system if you need it."""
        return self._memory

    def stats(self) -> dict:
        stats = self._jeremy.get_stats()
        if self._owned_by_host:
            # The legacy public endpoint only exposed these aggregates. Detailed
            # room rules, decisions and offers belong to the host's staff route.
            stats = {key: stats[key] for key in (
                "rooms_watched", "characters_known", "orchestrator",
                "total_reflections", "mode",
            ) if key in stats}
        return {
            "uptime_seconds": round(time.time() - self._started_at, 1),
            "lifecycle_owner": "host" if self._owned_by_host else "thinking_context",
            "jeremy":         stats,
        }


# ─────────────────────────────────────────────────────────────────────────────
# FastAPI dependency helper
# ─────────────────────────────────────────────────────────────────────────────

def get_thinking_context(request: Request) -> ThinkingContext:
    """
    FastAPI dependency. Inject the live ThinkingContext into any route.

        @app.post("/rooms/{room_id}")
        async def open_room(room_id: str, tc=Depends(get_thinking_context)):
            await tc.watch_room(room_id)
    """
    tc: Optional[ThinkingContext] = getattr(request.app.state, "thinking_context", None)
    if tc is None:
        raise HTTPException(
            status_code=503,
            detail="ThinkingContext is not active on this host.",
        )
    return tc


# ─────────────────────────────────────────────────────────────────────────────
# mount() — the entry point
# ─────────────────────────────────────────────────────────────────────────────

def attach_conductor(
    app: FastAPI, conductor: Any, *, include_router: bool = True
) -> ThinkingContext:
    """Expose a host-owned RoomConductor without starting another scheduler.

    The host retains startup, shutdown, message delivery and memory ownership.
    Reattaching the same owner is harmless and never wraps the app's lifespan.
    Standalone applications should continue to call mount() at app-build time.
    """
    if getattr(app.state, "_thinking_context_mode", None) == "standalone":
        raise RuntimeError("ThinkingContext already owns this app's standalone lifecycle.")
    for method in ("watch_room", "release_room", "on_message", "get_stats"):
        if not callable(getattr(conductor, method, None)):
            raise TypeError(f"The host conductor must provide {method}().")
    memory = getattr(conductor, "memory", None)
    if memory is None:
        raise TypeError("The host conductor must provide its existing memory system.")
    tc = getattr(app.state, "thinking_context", None)
    if tc is not None and (
        not isinstance(tc, ThinkingContext) or not tc._owned_by_host or tc.conductor is not conductor
    ):
        raise RuntimeError("A different ThinkingContext conductor is already attached to this app.")
    if tc is None:
        tc = ThinkingContext(conductor, memory, owned_by_host=True)
        app.state.thinking_context = tc
    app.state._thinking_context_mode = "host"
    if include_router:
        _include_status_router(app)
    return tc


def mount(
    app:                 FastAPI,
    adapter:             Any,
    *,
    characters:          Optional[List[CharacterProfile]] = None,
    snapshot_path:       str   = "data/memory_snapshot.json",
    poll_interval:       float = 5.0,
    silence_threshold:   float = 45.0,
    min_nudge_interval:  float = 90.0,
    drama_threshold:     float = 0.65,
    include_router:      bool  = True,
    startup_rooms:       Optional[List[str]] = None,
) -> None:
    """
    Wire Thinking Context into a FastAPI app.

    Parameters
    ----------
    app         : your FastAPI instance
    adapter     : any object with get_recent_history() and nudge() methods
    characters  : list of CharacterProfile to register (can add more later)
    snapshot_path : where to save/load memory between restarts
    include_router : if True, mounts GET /thinking-context/status
    startup_rooms  : rooms to watch immediately on startup
    """

    _validate_adapter(adapter)
    if getattr(app.state, "_thinking_context_mode", None) is not None:
        raise RuntimeError("ThinkingContext is already configured for this app; use one lifecycle owner.")
    app.state._thinking_context_mode = "standalone"

    # ── Build lifespan ────────────────────────────────────────────────────────

    # Preserve any existing lifespan the app already has
    _existing_lifespan = getattr(app.router, "lifespan_context", None)

    @asynccontextmanager
    async def _lifespan(application: FastAPI):
        # ── startup ───────────────────────────────────────────────────────────
        memory = UniversalMemorySystem()

        restored = memory.restore(snapshot_path)
        if restored:
            logger.info("💾 ThinkingContext: restored %d memory entries.", restored)
        else:
            logger.info("🆕 ThinkingContext: fresh session — no prior memory.")

        for char in (characters or []):
            memory.register_character(char)

        jeremy = await create_jeremy_cricket(
            memory_system    = memory,
            bot_manager      = adapter,
            hub              = adapter,
            config           = JeremyConfig(
                poll_interval      = poll_interval,
                silence_threshold  = silence_threshold,
                min_nudge_interval = min_nudge_interval,
                drama_threshold    = drama_threshold,
            ),
        )

        tc = ThinkingContext(jeremy, memory)
        application.state.thinking_context = tc

        try:
            for room_id in (startup_rooms or []):
                await tc.watch_room(room_id)
                logger.info("ThinkingContext: watching room '%s'", room_id)

            logger.info("✅ ThinkingContext: mounted and ready.")

            # Run existing lifespan if any
            if _existing_lifespan:
                async with _existing_lifespan(application):
                    yield
            else:
                yield
        finally:
            # Also clean up when the host startup or request lifespan raises.
            logger.info("ThinkingContext: shutting down Jeremy...")
            try:
                await jeremy.shutdown()
                logger.info("ThinkingContext: saving memory to %s", snapshot_path)
                memory.serialize(snapshot_path)
                logger.info("ThinkingContext: memory saved.")
            finally:
                application.state.thinking_context = None

    app.router.lifespan_context = _lifespan

    # ── Optional status router ────────────────────────────────────────────────

    if include_router:
        _include_status_router(app)


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _include_status_router(app: FastAPI) -> None:
    if getattr(app.state, "_thinking_context_status_registered", False):
        return

    async def status(request: Request):
        return get_thinking_context(request).stats()

    # include_router also merges lifespans in FastAPI, even for a status-only
    # router. Direct registration keeps an externally owned lifespan untouched.
    app.add_api_route("/thinking-context/status", status, methods=["GET"], tags=["thinking-context"])
    app.state._thinking_context_status_registered = True


def _validate_adapter(adapter: Any) -> None:
    """Give a clear error if the adapter is missing required methods."""
    missing = []
    if not callable(getattr(adapter, "get_recent_history", None)):
        missing.append("get_recent_history(self, room: str, limit: int) -> List[dict]")
    if not callable(getattr(adapter, "nudge", None)):
        missing.append("nudge(self, room_id: str, hint: str) -> bool")
    if missing:
        raise TypeError(
            "ThinkingContext adapter is missing required methods:\n"
            + "\n".join(f"  • {m}" for m in missing)
            + "\n\nSee thinking_context.protocols.ContextHost for the full interface."
        )
