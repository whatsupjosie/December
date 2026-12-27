"""FastAPI routes for PubCast Bubble Stack adapter.

Import and include with:
    app.include_router(router)
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple
from math import isfinite

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .bubble_stack import BUBBLE_STAT_SCHEMA, BubbleGridConfig, BubbleStack, serialize_bubble_stat
from .skeleton_tracker import SkeletonFrame, SkeletonTracker
from .route_security import require_role

router = APIRouter(prefix="/api/bubble-stack", tags=["bubble-stack"])
_stacks: Dict[str, BubbleStack] = {}
_tracker = SkeletonTracker()


class ConfigureRoomPayload(BaseModel):
    room_id: str
    origin: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    dimensions: Tuple[float, float, float] = (10.0, 3.0, 10.0)
    radius: float = Field(default=1.0, gt=0)
    spacing: float = Field(default=1.0, gt=0)


class AIPresencePayload(BaseModel):
    actor_ids: List[str] = Field(default_factory=list)


class SkeletonFramePayload(BaseModel):
    actor_id: str
    bones: Dict[str, Tuple[float, float, float]]
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)




@router.get("")
def list_bubble_rooms():
    """List configured Bubble Stack rooms without creating or waking them."""
    return {"ok": True, "rooms": list_stacks()}


@router.get("/schema")
def get_bubble_stat_schema():
    """Return the stable public BubbleStat schema used by PubCast adapters."""
    return {"ok": True, "schema": BUBBLE_STAT_SCHEMA}


@router.post("/{room_id}/configure")
def configure_room(
    room_id: str,
    payload: ConfigureRoomPayload,
    identity: Dict[str, Any] = Depends(require_role("mod")),
):
    if payload.room_id != room_id:
        raise HTTPException(status_code=400, detail="room_id path and payload must match")
    config = BubbleGridConfig(
        room_id=room_id,
        origin=payload.origin,
        dimensions=payload.dimensions,
        radius=payload.radius,
        spacing=payload.spacing,
    )
    try:
        stack = BubbleStack(config)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _stacks[room_id] = stack
    return {"ok": True, "room_id": room_id, "state": stack.state.value, "bubble_count": len(stack.bubbles)}


@router.post("/{room_id}/ai-presence")
def set_ai_presence(
    room_id: str,
    payload: AIPresencePayload,
    identity: Dict[str, Any] = Depends(require_role("mod")),
):
    stack = get_stack(room_id)
    if stack is None:
        # Human-only rooms remain valid. AI presence without a configured
        # Bubble Stack is reported as AI_BLIND instead of crashing the room.
        return {"ok": True, "room_id": room_id, "state": "AI_BLIND", "ai_actor_ids": payload.actor_ids}
    stack.set_ai_presence(payload.actor_ids)
    return {"ok": True, "room_id": room_id, "state": stack.state.value, "ai_actor_ids": payload.actor_ids}


@router.post("/{room_id}/skeleton-frame")
def ingest_skeleton_frame(
    room_id: str,
    payload: SkeletonFramePayload,
    identity: Dict[str, Any] = Depends(require_role("mod")),
):
    stack = get_stack(room_id)
    if stack is None:
        return {"ok": True, "room_id": room_id, "state": "AI_BLIND", "actor_id": payload.actor_id}
    if len(payload.bones) > 256 or not all(isfinite(v) for p in payload.bones.values() for v in p):
        raise HTTPException(status_code=422, detail="skeleton must contain at most 256 finite bone positions")
    # Tracker history is room-local and shares the stack's serialization boundary.
    with stack._lock:
        frame = SkeletonFrame(actor_id=payload.actor_id, bones=payload.bones)
        tracker = getattr(stack, "_route_tracker", None)
        if tracker is None:
            tracker = stack._route_tracker = SkeletonTracker()
        posture = tracker.classify_posture(frame)
        bones = tracker.to_bone_presence(frame, confidence=payload.confidence)
        stack.ingest_skeleton_frame(payload.actor_id, bones, posture=posture.label)
    return {"ok": True, "room_id": room_id, "actor_id": payload.actor_id, "posture": posture.__dict__}


@router.get("/{room_id}/status")
def get_room_status(room_id: str):
    """Room status is the same stable BubbleStat summary exposed for diagnostics."""
    return get_bubble_summary(room_id)


@router.post("/{room_id}/sleep")
def sleep_room(
    room_id: str,
    identity: Dict[str, Any] = Depends(require_role("mod")),
):
    """Put a configured Bubble Stack into SLEEPING by clearing AI presence."""
    stack = get_stack(room_id)
    if stack is None:
        return {"ok": True, "room_id": room_id, "state": "AI_BLIND"}
    stack.set_ai_presence([])
    return {"ok": True, "room_id": room_id, "state": stack.state.value}


@router.get("/{room_id}/stat")
def get_bubble_stat(room_id: str):
    return get_bubble_summary(room_id)


@router.get("/{room_id}/production")
async def production_view(room_id: str, request: Request, response: Response,
                          identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Inspect the selected room alongside host-wide production, without advancing either."""
    host = request.app.state
    stack = _require_stack(room_id)
    if not all(hasattr(host, key) for key in ("studio_cameras", "program_audio_state", "performance_authority")):
        raise HTTPException(503, "Studio production services are unavailable.")
    with stack._lock:
        room = serialize_bubble_stat(stack.build_stat())
    frame = host.performance_authority.state()
    stage = frame["stage"] or {}
    program = host.studio_cameras.get_program_source()
    preview = host.studio_cameras.get_preview_source()
    audio = host.program_audio_state
    meters = audio.meter_status()
    fresh = bool(meters.get("measured") and not meters.get("stale"))
    response.headers["Cache-Control"] = "no-store"
    return {
        "room": {"id": room_id, "state": room["state"], "actors": room["actors_seen"]},
        "studio": {"package": stage.get("package"), "sequence": frame["sequence"],
                   "age_seconds": frame["age_seconds"],
                   "performers": [row["id"] for row in stage.get("performers", [])]},
        "program": program.source_id if program else None,
        "preview": preview.source_id if preview else None,
        "audio": {"mix_sequence": audio.status()["mix_sequence"], "fresh": fresh,
                  "rms_dbfs": {key: level.get("rms_dbfs") for key, level in meters["levels"].items()}
                  if fresh else {}},
    }


@router.get("/{room_id}/ai-context")
def get_ai_context(room_id: str):
    stack = get_stack(room_id)
    if stack is None:
        return {
            "world_state": get_bubble_summary(room_id),
            "active_conversation": [],
            "event_queue": [],
            "jeremy": "Bubble Stack: AI spatial awareness is blind/unconfigured for this room.",
        }
    return stack.build_ai_context()


def _require_stack(room_id: str) -> BubbleStack:
    try:
        return _stacks[room_id]
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Bubble Stack is not configured for this room") from exc


# ─────────────────────────────────────────────────────────────────────────────
# Adapter helpers for PubCast integration
# ─────────────────────────────────────────────────────────────────────────────

def get_stack(room_id: str) -> BubbleStack | None:
    """Return a configured BubbleStack for adapters, or None if absent."""
    return _stacks.get(room_id)


def consume_choreography_frame(room_id: str, payload: Dict[str, Any], dt: float) -> Dict[str, Any] | None:
    """Internal sink for the existing, authorized choreography scene owner.

    No independent clock or public per-object tick endpoint is introduced. A
    room with no configured Bubble Stack continues its existing human-only path.
    """
    stack = get_stack(room_id)
    if stack is None:
        return None
    if payload.get("room") != room_id:
        raise ValueError("choreography frame room does not match its owner")
    with stack._lock:
        result = stack.ingest_choreography_frame(payload.get("avatars"), dt)
        return {
            "state": stack.state.value,
            "engine": stack.engine_version,
            "advanced": result is not None,
            "time_seconds": stack._pikpc_engine.time_seconds if stack.pikpc_active else None,
            "pose_source": "choreography_world_roots",
        }


def list_stacks() -> Dict[str, str]:
    """Return room_id → state for lightweight diagnostics."""
    return {room_id: stack.state.value for room_id, stack in _stacks.items()}


def get_bubble_summary(room_id: str) -> Dict[str, object]:
    """Return BubbleStat as a plain dict, using AI_BLIND when no stack exists."""
    stack = _stacks.get(room_id)
    if stack is None:
        return {
            "room_id": room_id,
            "state": "AI_BLIND",
            "ai_present": False,
            "bubble_count": 0,
            "active_bubble_count": 0,
            "actors_seen": [],
            "postures": {},
            "nearby": {},
            "meaningful_events": [{"type": "bubble_stack_missing_or_unconfigured"}],
        }
    return serialize_bubble_stat(stack.build_stat())

