"""
modules/timeline_routes.py — Timeline Automation System Routes
Rear View Foresight LLC — Feic Mo Chroí — 2026-04-18
"""
from __future__ import annotations
import asyncio, inspect, logging, math
from pathlib import Path
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from .timeline import TimelinePlayer, TimelineDefinition, EventType, TimelineState
from .route_security import require_role, authorize_websocket

logger = logging.getLogger("pubcast.timeline_routes")

# ═══════════════════════════════════════════════════════════════════════════
# MODELS
# ═══════════════════════════════════════════════════════════════════════════

class TimelineLoadRequest(BaseModel):
    name: str

class TimelineStatus(BaseModel):
    state: str
    elapsed: float
    progress: float
    timeline_name: Optional[str] = None
    duration: Optional[float] = None
    loop: bool = False
    # The show clocks: how far in and, for a show with a set length, how much is left. See TimelinePlayer.clocks.
    frame_rate: Optional[int] = None
    set_length: Optional[float] = None
    elapsed_time_code: Optional[str] = None
    remaining: Optional[float] = None
    remaining_time_code: Optional[str] = None

# ═══════════════════════════════════════════════════════════════════════════
# ROUTER & PLAYER SINGLETON
# ═══════════════════════════════════════════════════════════════════════════

router = APIRouter(prefix="/api/timeline", tags=["Timeline"])
player = TimelinePlayer()

# Data directory (set during init)
TIMELINES_DIR: Optional[Path] = None

def init_timeline_system(data_dir: Path):
    """Initialize timeline system with data directory."""
    global TIMELINES_DIR
    TIMELINES_DIR = data_dir / "timelines"
    TIMELINES_DIR.mkdir(parents=True, exist_ok=True)
    logger.info(f"Timeline system initialized: {TIMELINES_DIR}")

# ═══════════════════════════════════════════════════════════════════════════
# EVENT HANDLER REGISTRY
# ═══════════════════════════════════════════════════════════════════════════

# External systems register handlers here
_event_handlers: Dict[EventType, list] = {}

def register_timeline_handler(event_type: EventType, handler):
    """
    Register a handler for timeline events.
    
    Example:
        async def handle_camera(params):
            await camera_manager.switch_to(params['to'])
        
        register_timeline_handler(EventType.CAMERA, handle_camera)
    """
    if event_type not in _event_handlers:
        _event_handlers[event_type] = []
    _event_handlers[event_type].append(handler)
    logger.info(f"Registered handler for {event_type.value}")

async def _dispatch_event(event):
    for handler in _event_handlers.get(event.event_type, []):
        result = handler(event.params)
        if inspect.isawaitable(result):
            result = await result
        if result is False:
            raise RuntimeError(f"Handler rejected {event.event_type.value} cue")


# The player's CUSTOM slot receives each cue once, including custom cues.
player.register_handler(EventType.CUSTOM, _dispatch_event)

# ═══════════════════════════════════════════════════════════════════════════
# API ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@router.get("/status", response_model=TimelineStatus)
async def get_status():
    """Get current timeline playback status."""
    timeline_name = player._timeline.name if player._timeline else None
    duration = player._timeline.duration if player._timeline else None
    
    elapsed = player.elapsed
    clocks = player.clocks(elapsed) or {}
    return TimelineStatus(
        state=player.state.value,
        elapsed=elapsed,
        progress=min(1.0, elapsed / duration) if duration else 0,
        timeline_name=timeline_name,
        duration=duration,
        loop=bool(player._timeline and player._timeline.loop),
        frame_rate=clocks.get("frame_rate"),
        set_length=clocks.get("set_length"),
        elapsed_time_code=clocks.get("elapsed_time_code"),
        remaining=clocks.get("remaining"),
        remaining_time_code=clocks.get("remaining_time_code"),
    )

@router.get("/list")
async def list_timelines():
    """List all available timelines."""
    if not TIMELINES_DIR:
        raise HTTPException(500, "Timeline system not initialized")
    
    timelines = []
    for path in TIMELINES_DIR.glob("*.json"):
        try:
            tl = TimelineDefinition.load(path)
            timelines.append({
                "name": tl.name,
                "filename": path.stem,
                "description": tl.description,
                "duration": tl.duration,
                "frame_rate": tl.frame_rate,
                "set_length": tl.set_length,
                "event_count": len(tl.events),
                "loop": tl.loop,
            })
        except Exception as e:
            logger.warning(f"Failed to load timeline {path.name}: {e}")
    
    return {"timelines": timelines}

@router.post("/load")
async def load_timeline(req: TimelineLoadRequest, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Load a timeline by name."""
    if not TIMELINES_DIR:
        raise HTTPException(500, "Timeline system not initialized")
    
    path = TIMELINES_DIR / f"{req.name}.json"
    if not path.exists():
        raise HTTPException(404, f"Timeline '{req.name}' not found")
    
    try:
        timeline = TimelineDefinition.load(path)
        issues = player.load_timeline(timeline)
        if issues:
            raise HTTPException(400, f"Timeline validation failed: {issues}")
        
        logger.info(f"Loaded timeline: {timeline.name}")
        
        return {
            "loaded": timeline.name,
            "duration": timeline.duration,
            "frame_rate": timeline.frame_rate,
            "set_length": timeline.set_length,
            "events": len(timeline.events),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to load timeline {req.name}: {e}")
        raise HTTPException(500, f"Failed to load timeline: {str(e)}")

@router.post("/play")
async def play(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Start timeline playback."""
    if player._timeline is None:
        raise HTTPException(400, "No timeline loaded")
    
    if not await player.start():
        raise HTTPException(400, "Timeline already active")
    logger.info("Timeline playback started")
    return {"action": "playing", "state": player.state.value}

@router.post("/pause")
async def pause(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Pause timeline playback."""
    if player.state != TimelineState.RUNNING:
        raise HTTPException(400, "Timeline not running")
    
    await player.pause()
    logger.info("Timeline playback paused")
    return {"action": "paused", "elapsed": player.elapsed}

@router.post("/resume")
async def resume(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Resume paused timeline."""
    if player.state != TimelineState.PAUSED:
        raise HTTPException(400, "Timeline not paused")
    
    await player.resume()
    logger.info("Timeline playback resumed")
    return {"action": "resumed", "state": player.state.value}

@router.post("/stop")
async def stop(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Stop timeline playback."""
    await player.stop()
    logger.info("Timeline playback stopped")
    return {"action": "stopped"}

@router.post("/seek")
async def seek(time: float, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Seek to specific time in timeline."""
    if not player._timeline:
        raise HTTPException(400, "No timeline loaded")
    
    if not math.isfinite(time) or time < 0 or time > player._timeline.duration:
        raise HTTPException(400, f"Time must be 0-{player._timeline.duration}")
    
    player.seek(time)
    logger.info(f"Seeked to {time}s")
    return {"seeked_to": time, "elapsed": player.elapsed}

# ═══════════════════════════════════════════════════════════════════════════
# WEBSOCKET REAL-TIME STATUS
# ═══════════════════════════════════════════════════════════════════════════

@router.websocket("/ws")
async def timeline_websocket(websocket: WebSocket):
    """Real-time timeline status updates."""
    if await authorize_websocket(websocket, "crew") is None:
        return
    await websocket.accept()
    logger.info("Timeline WebSocket client connected")
    
    try:
        while True:
            elapsed = player.elapsed
            status = {
                "state": player.state.value,
                "elapsed": elapsed,
                "progress": min(1.0, elapsed / player._timeline.duration) if player._timeline else 0,
            }
            
            if player._timeline:
                status["timeline"] = player._timeline.name
                status["duration"] = player._timeline.duration
                status["loop"] = player._timeline.loop
                status["clocks"] = player.clocks(elapsed)
            
            await websocket.send_json(status)
            await asyncio.sleep(0.1)  # 10Hz updates
    except WebSocketDisconnect:
        logger.info("Timeline WebSocket client disconnected")
