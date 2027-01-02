"""
main.py — PubCast AI v5.5 — Production Entry Point
==============================================================================
Boots all systems in dependency order, wires every integration hook,
and starts the FastAPI server.

Boot Sequence (12 steps + sub-steps):
  1.   Hub (message router + history)
  2.   RoomManager
  2b.  PerformanceManager (profile policy — optional)
  2c.  ChoreographyController (animation tick — optional)
  2d.  LightingEngine (preset management — optional)
  3.   InferenceManager (Ollama Studio + GGUF Architect dual-mind)
  4.   CricketKeeper (per-character SQLite memory — optional)
  5.   BotManager (AI co-hosts: Pete, Sir Purfluous, Jeremy Cricket)
  6.   Cameras + RecordingService
  7.   GovernanceEngine (bans, mute, consent, waiting room)
  8.   BYOK Manager (user-supplied API keys — optional)
  9.   ThinkingContext (Jeremy conductor — optional)
  10.  EtherealAvatarManager (57-joint neon avatars — optional)
  11.  EVO Protocol (Switchblade + VDI + E-Pete Sacred Chain — optional)
  12.  Vault (OS-level file protection — optional)
  12b. Doctor (environment verifier — optional)

Run:
  python main.py
  uvicorn main:app --host 0.0.0.0 --port 8000

Rear View Foresight LLC — Feic Mo Chro— — 2026
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

# — Core modules (always present) —
from modules.appconfig import settings
from modules.hub import Hub
from modules.bots import BotManager
from modules.rooms import RoomManager
from modules.inference import InferenceManager
from modules.models import BotConfig, BotProvider, ProductionState
from modules.cameras import CameraManager, create_default_cameras
from modules.recording import RecordingService, create_recording_service
from modules.blackbox_runtime import BlackBoxRuntimeWitness, create_blackbox_witness
from modules.blackbox_routes import create_blackbox_router
from modules.production_routes import create_production_router
from modules.studio_slate import SlateOverlayMiddleware, create_slate_router
from modules.program_audio import ProgramAudioState, apply_audio_event
from modules.studio25d_media_routes import create_studio25d_media_router
from modules.governance import BanRefused, BanType, GovernanceEngine
from modules.governance_routes import create_governance_router
from modules.host_control import create_host_control_router
from modules.production_notes import create_production_notes_router
from modules.pubworld_private import PubWorldPrivate
from modules.cricket_line import CricketLine, CricketLineError, KIND_WORDS, LineHost, Viewer, create_cricket_router
from modules.cricket_line import recover_intake_results
from modules.positions import Positions, STANDING_ACCOUNT_ROLES
from modules.positions_routes import PositionsHost, Presence, create_positions_router
from modules.avatar_studio_bridge import AvatarStudioBridge, create_avatar_studio_router
from modules.pubworld_hotspots import create_hotspot_router
from modules.avatar import load_avatar, save_avatar, list_presets as list_avatar_presets
from modules.avatar import AvatarProfileError, apply_profile_update as apply_avatar_profile_update, profile_view as avatar_profile_view
from modules.character_cast import list_cast_characters, get_cast_character
from modules.feature_flags import alex_little_one_enabled
from modules.persistence import read_json, write_json, sanitize_filename, storage_key, unique_child_path

# — NEW: v5.5 Integration modules —
from modules import timeline_routes
from modules import structured_log_routes
from modules import recording_pipeline_routes
from modules import audio_devices as audio_devices_module
from modules import mic_routes as mic_routes_module
from modules import governance_waiting_room
try:
    from modules import bubble_routes as bubble_routes_module
    from modules.bubble_jeremy_adapter import BubbleJeremyAdapter
    _HAS_BUBBLE_STACK = True
except ImportError:
    bubble_routes_module = None
    BubbleJeremyAdapter = None
    _HAS_BUBBLE_STACK = False
from modules import hotspot_system
from modules.structured_log import init_production_log, emit, get_production_log
from modules.recording_pipeline import ServerRecordingSession
from modules.save_metadata import attach_save_metadata
from modules import dressing_room_security as dr_security
from modules import session_runtime
from modules import credits_export
from modules import memory_engine
from modules import memory_routes, character_routes, story_routes, pete_enhanced_routes, personal_ai_memory_api
from modules import character_profiles, pubcast_story_bible
from modules.alex_core import AlexCore
from modules.alex_jeremy_bridge import AlexJeremyBridge
from modules.pub_manager_authority import PubManagerAuthorityStore, create_pub_manager_authority_router, create_pub_manager_control_router
from modules.session_resurrector import SessionResurrector
from modules.memory_ingestor import MemoryIngestor
from modules.universal_memory_system import UniversalMemorySystem
from modules.system_memory import SystemMemory
from modules import alex_routes, auth_routes, userdb, auth as auth_module
from modules.route_security import auth_enforced, current_identity, bound_actor, require_role
from modules.timeline_routes import register_timeline_handler
from modules.timeline import EventType

# — Optional modules — every import guarded; server boots regardless —
_HAS_CRICKET          = False
_HAS_THINKING_CONTEXT = False
_HAS_ETHEREAL         = False
_HAS_EVO              = False
_HAS_VAULT            = False
_HAS_BYOK             = False
_HAS_PERFORMANCE      = False
_HAS_CHOREO           = False
_HAS_LIGHTING         = False
_HAS_DOCTOR           = False

try:
    from modules.jeremy_cricket import CricketKeeper
    _HAS_CRICKET = True
except ImportError:
    CricketKeeper = None

try:
    from thinking_context import attach_conductor as tc_attach_conductor, CharacterProfile
    _HAS_THINKING_CONTEXT = True
except ImportError:
    tc_attach_conductor = None
    CharacterProfile = None

try:
    from modules.ethereal_avatars import (
        EtherealAvatarManager, create_ethereal_router,
        handle_ethereal_ws_message, ETHEREAL_TYPES,
    )
    _HAS_ETHEREAL = True
except ImportError:
    EtherealAvatarManager      = None
    handle_ethereal_ws_message = None
    ETHEREAL_TYPES             = set()

try:
    from modules.evo import _EVO_CORE_AVAILABLE, EVOOrchestrator
    _HAS_EVO = _EVO_CORE_AVAILABLE
except ImportError:
    _HAS_EVO        = False
    EVOOrchestrator = None

try:
    from modules.byok_manager import BYOKManager
    from modules.byok_routes import mount_byok_routes as create_byok_router
    _HAS_BYOK = True
except ImportError:
    BYOKManager = None

try:
    from modules.pubcast_vault import PubCastVault, create_vault_router
    _HAS_VAULT = True
except ImportError:
    PubCastVault = None

try:
    from modules.performance_manager import PerformanceManager, init_performance_manager
    _HAS_PERFORMANCE = True
except ImportError:
    PerformanceManager = None

try:
    from modules.choreography_controller import ChoreoController as ChoreographyController
    _HAS_CHOREO = True
except ImportError:
    ChoreographyController = None

try:
    from modules.lighting_engine import LightingEngine, LightingHubPatch, list_presets as list_lighting_presets
    _HAS_LIGHTING = True
except ImportError:
    LightingEngine         = None
    LightingHubPatch       = None
    list_lighting_presets  = None

try:
    from modules.doctor import run_doctor as _run_doctor_fn, run_launch_gate as _run_launch_gate_fn
    _HAS_DOCTOR = True
except ImportError:
    _run_doctor_fn = None
    _run_launch_gate_fn = None

# — New subsystem imports (all guarded) —
_HAS_PUBWORLD_ROUTER   = False
_HAS_PUBWORLD_SCENES   = False
_HAS_PUBWORLD_BLOCKS   = False
_HAS_SURFACES          = False
_HAS_PROJECTS          = False
_HAS_AVATAR_ASSETS     = False
_HAS_SCULPTOR          = False
_HAS_STUDIO_CONTROL    = False
_HAS_MOCAP             = False
_HAS_UNITY_BRIDGE      = False
_HAS_VOXEL             = False
_HAS_BRIDGE            = False
_HAS_ORCHESTRATOR      = False
_HAS_VISUAL_PATCH_BRIDGE = False

try:
    from modules.pubworld_router import router as _pubworld_router, push_production_state_to_pubworld, configure_pubworld_state_provider
    _HAS_PUBWORLD_ROUTER = True
except ImportError:
    _pubworld_router = None
    push_production_state_to_pubworld = None
    configure_pubworld_state_provider = None

try:
    from modules.pubworld import list_scenes, create_scene, get_scene
    _HAS_PUBWORLD_SCENES = True
except ImportError:
    list_scenes = create_scene = get_scene = None

try:
    from modules.pubworld_blocks import (
        Block,
        Prop,
        Prototype,
        Tracker,
        create_prop,
        generate_from_prompt as pubworld_generate_from_prompt,
        get_prop,
        list_builder_presets,
        list_prototypes,
        list_props,
        recognize_prop,
        save_builder_preset,
        save_prototype,
    )
    _HAS_PUBWORLD_BLOCKS = True
except ImportError:
    Block = Prop = Prototype = Tracker = None
    create_prop = get_prop = pubworld_generate_from_prompt = None
    list_builder_presets = list_props = save_builder_preset = None
    list_prototypes = save_prototype = recognize_prop = None

try:
    from modules.irm import IRMController
    _HAS_IRM = True
except ImportError:
    IRMController = None
    _HAS_IRM = False

try:
    from modules.avatar_performer import AvatarPerformerManager
    _HAS_AVATAR_PERFORMER = True
except ImportError:
    AvatarPerformerManager = None
    _HAS_AVATAR_PERFORMER = False

try:
    from modules.credentials import CredentialStore
    _HAS_CRED_STORE = True
except ImportError:
    CredentialStore = None
    _HAS_CRED_STORE = False

try:
    from modules.surfaces import Surface, SurfaceManager
    _HAS_SURFACES = True
except ImportError:
    SurfaceManager = None

try:
    from modules.projects import list_autosaves, save_autosave_snapshot
    _HAS_PROJECTS = True
except ImportError:
    list_autosaves = save_autosave_snapshot = None

try:
    from modules.avatar_assets import AvatarManifest, AssetPack
    _HAS_AVATAR_ASSETS = True
except ImportError:
    pass

try:
    from modules.sculptor import Sculptor
    _HAS_SCULPTOR = True
except ImportError:
    Sculptor = None

try:
    from modules.studio_control import StudioControl, StudioState
    from modules.studio_websocket import StudioWebSocketHandler
    _HAS_STUDIO_CONTROL = True
except ImportError:
    StudioControl = None
    StudioWebSocketHandler = None

try:
    from modules.mocap_integration import MocapStreamManager as MocapIntegration
    _HAS_MOCAP = True
except ImportError:
    MocapIntegration = None

try:
    from modules.unity_bridge import UnityBridge
    _HAS_UNITY_BRIDGE = True
except ImportError:
    UnityBridge = None

try:
    from modules.voxel_asset_manager import VoxelAssetManager
    from modules.voxel_llm_adapter import generate_with_cloud as voxel_generate
    from modules.voxel_studio_integration import VoxelStudioIntegration
    from modules.voxel_set_contract import save_voxel_set
    _HAS_VOXEL = True
except ImportError:
    VoxelAssetManager = None
    voxel_generate = None
    VoxelStudioIntegration = None
    save_voxel_set = None

from modules.visual_patch_proposals import VisualProposalRequest, propose_visual_patch

try:
    from modules.visual_patch_approval_bridge import VisualPatchApprovalError, submit_approved_visual_patch
    _HAS_VISUAL_PATCH_BRIDGE = True
except ImportError:
    VisualPatchApprovalError = ValueError
    submit_approved_visual_patch = None

try:
    from modules.pub_manager_recovery import approval_required_actions, build_snapshot, issue_report, safe_actions, suggest_recovery, validate_action
    _HAS_PUB_MANAGER_RECOVERY = True
except ImportError:
    approval_required_actions = build_snapshot = issue_report = safe_actions = suggest_recovery = validate_action = None
    _HAS_PUB_MANAGER_RECOVERY = False

try:
    from modules.bridge_bulletproof import VoxelBridge
    _HAS_BRIDGE = True
except ImportError:
    try:
        from modules.bridge import VoxelBridge
        _HAS_BRIDGE = True
    except ImportError:
        VoxelBridge = None

try:
    from modules.pete_enhanced import PeteEnhanced
    _HAS_PETE_ENHANCED = True
except ImportError:
    PeteEnhanced = None
    _HAS_PETE_ENHANCED = False

try:
    from modules.twin_engine_service import mount_twin_engine, install_twin_engine_routes
    _HAS_TWIN_ENGINE = True
except ImportError:
    mount_twin_engine = install_twin_engine_routes = None
    _HAS_TWIN_ENGINE = False

try:
    from modules.camera_boxer import CameraBoxer, install_camera_boxer_routes
    _HAS_CAMERA_BOXER = True
except ImportError:
    CameraBoxer = install_camera_boxer_routes = None
    _HAS_CAMERA_BOXER = False

try:
    from modules.stt_engine import STTEngine
    _HAS_STT = True
except ImportError:
    STTEngine = None
    _HAS_STT = False

try:
    from modules.tts_engine import TTSEngine
    _HAS_TTS_ENGINE = True
except ImportError:
    TTSEngine = None
    _HAS_TTS_ENGINE = False

try:
    from modules.chat_rooms import (
        create_chat_router, install_chat_websocket,
        VALID_ROLES as CHAT_VALID_ROLES,
    )
    _HAS_CHAT_ROOMS = True
except ImportError:
    create_chat_router = install_chat_websocket = None
    CHAT_VALID_ROLES = set()
    _HAS_CHAT_ROOMS = False

try:
    from modules.animation_authority import AnimationAuthority
    _HAS_ANIM_AUTHORITY = True
except ImportError:
    AnimationAuthority = None
    _HAS_ANIM_AUTHORITY = False

try:
    from modules.cameras_advanced import AdvancedCameraManager
    _HAS_CAMERAS_ADVANCED = True
except ImportError:
    AdvancedCameraManager = None
    _HAS_CAMERAS_ADVANCED = False

try:
    from modules.room_conductor import create_room_conductor, RoomConductorConfig, FreeLocalAdapters
    _HAS_ROOM_CONDUCTOR = True
except ImportError:
    create_room_conductor = RoomConductorConfig = None
    _HAS_ROOM_CONDUCTOR = False

try:
    from modules.key_recovery import VaultKeyBackup as KeyRecovery
    _HAS_KEY_RECOVERY = True
except ImportError:
    KeyRecovery = None
    _HAS_KEY_RECOVERY = False

try:
    from modules.orchestrator import ConversationOrchestrator
    _HAS_ORCHESTRATOR = True
except ImportError:
    ConversationOrchestrator = None

# — modules.wired —
# The old wired orchestrator, EQ integration layer and PubCast adapter were
# imported here but never used. They moved to the archive branch on 2026-12-11
# (MAIN_ASSEMBLY_WIRED_RUNTIME_PIECE5_2026-12-11.md); the boot below uses
# PubCastContextAdapter, the PubPartner spine and PEQ.

# — Logging —
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger("pubcast")

# — Paths —
DATA_DIR   = Path(settings.data_dir)
STATIC_DIR = Path(settings.static_dir)
ASSETS_DIR = Path(settings.assets_dir)

for _d in [
    DATA_DIR, DATA_DIR / "logs", DATA_DIR / "users", DATA_DIR / "bots",
    DATA_DIR / "global", DATA_DIR / "jeremy", DATA_DIR / "ethereal",
    DATA_DIR / "vault", DATA_DIR / "governance", DATA_DIR / "recordings",
    DATA_DIR / "exports", DATA_DIR / "imports", DATA_DIR / "byok",
    DATA_DIR / "evo", DATA_DIR / "pubworld" / "scenes",
    DATA_DIR / "projects", DATA_DIR / "sculptures",
    DATA_DIR / "timelines", DATA_DIR / "hotspots", DATA_DIR / "environments",
    STATIC_DIR, ASSETS_DIR,
]:
    _d.mkdir(parents=True, exist_ok=True)

# The doctor's launch gate requires these (data/secure is git-ignored, so a clean
# checkout lacks it); create them here so the app never fails its own gate.
from modules.doctor import ensure_runtime_dirs as _ensure_runtime_dirs
_ensure_runtime_dirs(DATA_DIR)

# — Global refs —
hub:               Optional[Hub]               = None
bot_manager:       Optional[BotManager]        = None
room_manager:      Optional[RoomManager]       = None
inference:         Optional[InferenceManager]  = None
cameras:           Optional[CameraManager]     = None
recording:         Optional[RecordingService]  = None
blackbox_witness:  Optional[BlackBoxRuntimeWitness] = None
governance:        Optional[GovernanceEngine]  = None
cricket_keeper:    Any = None
system_memory:     Any = None
irm_controller:    Any = None
performer_manager: Any = None
cred_store:        Any = None
ethereal_mgr:      Any = None
avatar_studio:     Any = None
evo_orchestrator:  Any = None
vault:             Any = None
byok_mgr:          Any = None
performance_manager: Any = None
choreo_controller: Any = None
stt_engine:        Any = None
tts_engine:        Any = None
lighting_engine:   Any = None
lighting_hub_patch: Any = None
# — New subsystem globals —
surface_manager:        Any = None
studio_control:         Any = None
studio_ws_handler:      Any = None
voxel_asset_manager:    Any = None
voxel_studio:           Any = None
voxel_bridge:           Any = None
pete_enhanced:          Any = None
unity_bridge:           Any = None
mocap:                  Any = None
conv_orchestrator:      Any = None
# — NEW: v5.5 Integration globals —
production_log:         Any = None
timeline_player:        Any = None
waiting_room_manager:   Any = None
hotspot_manager:        Any = None
pipeline_sessions:      Dict[str, Any] = {}
universal_memory_system: Any = None
memory_access: Any = None                  # modules/memory_access.py, made in the governance step
investigations: Any = None                 # modules/investigation.py, made in the governance step
cadet_corps: Any = None                     # modules/cricket_cadets.CadetCorps, set at startup
cadet_awareness: Any = None                 # modules/cadet_awareness.Awareness, set at startup
auto_security: Any = None                   # modules/auto_security.AutoSecurity, set at startup
linked_copies: Any = None                   # modules/linked_copies.LinkedCopies, set at startup
security_holds: Any = None                  # modules/security_holds.SecurityHolds, set at startup
memory_ingestor:         Any = None
alex_core_instance:     Any = None
alex_bridge:            Any = None
pub_manager_authority:  Any = None
program_audio_state:     Any = None
bubble_jeremy_adapter: Any = None


def _action_observation(operation_id: str, action_id: str, verified: bool, condition: str,
                        observer: str, evidence: Dict[str, Any]) -> Dict[str, Any]:
    return {"operation_id": operation_id, "action_id": action_id, "verified": verified,
            "condition": condition, "observer": observer, "observed_at": time.time(), "evidence": evidence}


async def _execute_pub_manager_engineering_action(row: Dict[str, Any]) -> Dict[str, Any]:
    """Execute the small, explicit set of deterministic engineering actions.

    This resolver reads live globals at execution time, so Pub Manager can be
    constructed early while the target subsystems finish booting later.  No
    arbitrary command, file deletion, shell execution, publishing, or spending
    action is exposed here.
    """
    action = str(row.get("action") or "")
    if action == "emergency_save":
        if studio_control is not None and hasattr(studio_control, "emergency_save"):
            result = studio_control.emergency_save()
            if asyncio.iscoroutine(result):
                result = await result
            return {"executor": "studio_control", "result": result}
        # Honest fallback: preserve a bounded runtime snapshot rather than
        # claiming the full studio save ran when StudioControl is unavailable.
        snapshot_path = DATA_DIR / "emergency_saves" / f"pub_manager_{int(time.time() * 1000)}.json"
        snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "ts": time.time(),
            "kind": "pub_manager_runtime_snapshot",
            "reason": row.get("reason", ""),
            "request_id": row.get("request_id"),
            "systems": {
                "hub": hub is not None,
                "inference": inference.status() if inference is not None else None,
                "recording": recording is not None,
                "studio_control": studio_control is not None,
                "performance_profile": performance_manager.active_profile if performance_manager is not None else None,
            },
        }
        write_json(snapshot_path, payload)
        readback = json.loads(snapshot_path.read_text(encoding="utf-8"))
        return {"executor": "fallback_runtime_snapshot", "path": str(snapshot_path), "fallback": True,
                "ok": readback == payload, "error": "" if readback == payload else "Snapshot readback did not match.",
                "snapshot_readback_matches": readback == payload,
                "scope": "Bounded runtime snapshot only; the full studio save was unavailable."}

    if action == "reduce_performance":
        if performance_manager is None:
            raise RuntimeError("PerformanceManager is unavailable")
        result = performance_manager.set_profile("low")
        observed = performance_manager.active_profile
        return {"executor": "performance_manager", **result,
                "postcondition": _action_observation(row["request_id"], action, observed == "low",
                    "PerformanceManager's active profile is low; frame rate was not measured.",
                    "performance_manager", {"active_profile": observed})}

    if action == "stop_recording":
        if recording is None:
            raise RuntimeError("RecordingService is unavailable")
        if not all(callable(getattr(recording, name, None)) for name in ("list_sessions", "get_session", "stop_session")):
            raise RuntimeError("RecordingService cannot inspect and stop its sessions")
        sessions = recording.list_sessions()
        active = []
        for item in sessions or []:
            state = item.get("state") if isinstance(item, dict) else getattr(item, "state", None)
            state_value = getattr(state, "value", state)
            if str(state_value).lower() in {"active", "recording", "countdown"}:
                active.append(item)
        if any(not (item.get("session_id") if isinstance(item, dict) else getattr(item, "session_id", None))
               for item in active):
            raise RuntimeError("An active recording has no addressable session identity")
        if not active:
            return {"executor": "recording_service", "stopped_sessions": [],
                    "scope": "No active or countdown sessions were found; no stop was performed."}
        stopped = []
        for item in active:
            session_id = item.get("session_id") if isinstance(item, dict) else getattr(item, "session_id", None)
            if session_id:
                recording.stop_session(session_id)
                stopped.append(session_id)
        after = {}
        for session_id in stopped:
            current = recording.get_session(session_id)
            state = current.get("state") if isinstance(current, dict) else getattr(current, "state", None)
            after[session_id] = str(getattr(state, "value", state)).lower()
        return {"executor": "recording_service", "stopped_sessions": stopped,
                "postcondition": _action_observation(row["request_id"], action,
                    all(state == "stopped" for state in after.values()),
                    "Target session metadata is stopped; playable media and browser capture were not verified.",
                    "recording_service", {"target_count": len(stopped), "states": after})}

    raise RuntimeError(f"No engineering executor is registered for {action!r}")


class _StudioPeteShim:
    """Minimal non-speaking Pete stand-in so StudioControl can boot cleanly."""

    is_non_speaking_shim = True

    async def speak(self, *args, **kwargs):
        return None

    async def emergency_flush_buffers(self, *args, **kwargs):
        return None


def _ensure_default_voxel_asset_library(data_dir: Path) -> Path:
    """Create a minimal voxel asset library file if none exists yet."""
    library_path = data_dir / "voxel_asset_library.json"
    if library_path.exists():
        return library_path
    default_library = {
        "furniture": {"standard": [], "fancy": []},
        "home_structure": {"standard": [], "fancy": []},
        "rooms": {"standard": [], "fancy": []},
        "outdoor": {"standard": [], "fancy": []},
        "vehicles": {"standard": [], "fancy": []},
        "props": {"standard": [], "fancy": []},
    }
    library_path.write_text(json.dumps(default_library, indent=2), encoding="utf-8")
    logger.info("[INIT] Created default voxel asset library at %s", library_path)
    return library_path


# — CORS —
def _resolve_cors_origins() -> tuple[list[str], bool]:
    raw = os.getenv("PUBCAST_ALLOWED_ORIGINS", "*")
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    credentials = True
    if "*" in origins:
        if len(origins) > 1:
            origins = [o for o in origins if o != "*"]
            logger.warning("CORS: wildcard mixed with specific — wildcard dropped: %s", origins)
        else:
            credentials = False
            logger.warning("CORS: '*' origin with credentials is not allowed by browsers - allow_credentials forced False. Set PUBCAST_ALLOWED_ORIGINS to specific origin.")
    return origins, credentials


async def _json_dict(request: Request, *, allow_empty: bool = False) -> Dict[str, Any]:
    """Parse a request body and require a JSON object.

    A lot of older routes assumed a dict-shaped body and would explode with a 500
    or odd AttributeError when handed malformed JSON, a list, or a bare string.
    This keeps those boring failures boring.
    """
    try:
        raw = await request.body()
    except Exception as exc:
        if allow_empty:
            return {}
        raise HTTPException(status_code=400, detail="Invalid request body") from exc
    if not raw:
        return {}
    try:
        body = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Malformed JSON body") from exc
    if body is None and allow_empty:
        return {}
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="JSON object body required")
    return body


def _bounded_text(value: Any, *, default: str = '', max_len: int = 120) -> str:
    text = str(default if value is None else value).strip()
    return text[:max_len]


def _bounded_string_list(value: Any, *, field_name: str, max_items: int = 8, max_len: int = 64) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        raw_items = [value]
    elif isinstance(value, (list, tuple, set)):
        raw_items = list(value)
    else:
        raise HTTPException(status_code=400, detail=f"{field_name} must be a string or list of strings")
    out: List[str] = []
    seen: set[str] = set()
    for item in raw_items:
        normalized = _bounded_text(item, max_len=max_len)
        if not normalized or normalized in seen:
            continue
        out.append(normalized)
        seen.add(normalized)
        if len(out) >= max_items:
            break
    return out


def _object_or_empty(value: Any, *, field_name: str) -> Dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise HTTPException(status_code=400, detail=f"{field_name} must be an object")
    return value


def _string_list_field(value: Any, field_name: str, *, max_items: int = 32, max_len: int = 120) -> List[str]:
    if value is None:
        return []
    if not isinstance(value, (list, tuple, set)):
        raise HTTPException(status_code=400, detail=f"{field_name} must be a list of strings")
    out: List[str] = []
    for item in list(value)[:max_items]:
        out.append(_bounded_text(item, max_len=max_len))
    return out


def _caller_or_body_identity(
    *,
    request: Request,
    identity: Dict[str, Any],
    explicit_value: Any = None,
    field_name: str = "actor",
    allow_privileged_override: bool = True,
    fallback: str = "anon",
) -> str:
    """Bind identities only when auth or explicit caller headers make it meaningful.

    Legacy local flows often omit X-Client-Id entirely; in that relaxed case, let explicit
    body values pass through so older pages/tests keep working. Once auth is enforced or the
    caller explicitly sends X-Client-Id, use the shared security helper to prevent spoofing.
    """
    header_value = request.headers.get("X-Client-Id")
    if auth_enforced() or header_value:
        return bound_actor(
            request=request,
            identity=identity,
            explicit_value=explicit_value if explicit_value not in (None, "") else header_value,
            field_name=field_name,
            allow_privileged_override=allow_privileged_override,
        )
    explicit = str(explicit_value or "").strip()
    return explicit or fallback


# — Body-size guard —
class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    MAX_BODY = 1_048_576  # 1 MB default for every route
    # Routes that legitimately carry documents or media. Their own handlers enforce
    # tighter, type-aware ceilings (Foresight: 32 MB of file bytes = ~43 MB of base64
    # JSON); the global cap used to reject any save above ~780 KB before they ran.
    LARGE_BODY_LIMITS = (
        ("/api/profile/photo", 2 * 1024 * 1024),
        ("/api/foresight/workspace/file", 44 * 1024 * 1024),
        ("/api/foresight/files/", 44 * 1024 * 1024),
        ("/api/writers-room/documents/", 3 * 1024 * 1024),  # 2i documents may be up to 2 MB of JSON
        ("/api/media/intake", 256 * 1024 * 1024),
        ("/api/media/clip/preview", 256 * 1024 * 1024),  # a slice of a clip (modules/clip_check_routes.py)
        ("/api/media/clip/check", 2 * 1024 ** 3),  # one whole clip, streamed to disk and deleted after
        ("/api/stt/transcribe", 8 * 1024 * 1024 + 64 * 1024),  # bounded audio plus multipart overhead
        # Production notes: up to 25 MB of attachments (modules/production_notes.py FILES_TOTAL_MAX) plus multipart overhead.
        # The route itself enforces the per-file and per-note ceilings while reading.
        ("/api/notes", 26 * 1024 * 1024),
        ("/api/studio/slate/takes/", 128 * 1024 * 1024),
        ("/api/avatars/imports", 210 * 1024 * 1024),  # avatar GLBs; the route caps the file at 200 MB
        ("/api/avatars/likeness/", 64 * 1024 * 1024),  # a picture (25 MB cap) or a recorded-motion GLB (50 MB cap); the routes enforce their own caps
        # Replay uploads: the route refuses files over 5 MB (and requests over 5 MB + 256 KB) itself; the 1 MB default
        # rejected every replay between 1 and 5 MB before it got there.
        ("/api/upload", 5 * 1024 * 1024 + 256 * 1024),
    )

    # Nesting deeper than this is refused for every JSON body. The validators behind the routes stop at 200 levels and
    # then crash while quoting the request back in their error answer (a 500); no real page sends anything near this.
    MAX_JSON_DEPTH = 100

    @classmethod
    def _shallow(cls, raw: bytes) -> bool:
        """True when valid JSON text nests no deeper than MAX_JSON_DEPTH (call only after json.loads accepted it, so the
        string pattern below always closes and the scan is linear)."""
        depth = 0
        for token in re.finditer(rb'"(?:[^"\\]|\\.)*"|[\[\]{}]', raw):
            char = token.group()
            if char in (b"[", b"{"):
                depth += 1
                if depth > cls.MAX_JSON_DEPTH:
                    return False
            elif char in (b"]", b"}"):
                depth -= 1
        return True

    @classmethod
    def limit_for(cls, path: str) -> int:
        if path == "/api/recording/import":
            # The route streams the bundle to disk and enforces PUBCAST_RECORDING_IMPORT_MAX_BYTES itself; the guard
            # follows the same setting plus multipart overhead. At the 1 MB default no real recording could be imported.
            try:
                return int(os.environ.get("PUBCAST_RECORDING_IMPORT_MAX_BYTES", str(64 * 1024 ** 3))) + 1024 * 1024
            except ValueError:
                return 64 * 1024 ** 3 + 1024 * 1024
        for prefix, limit in cls.LARGE_BODY_LIMITS:
            if path == prefix or (prefix.endswith("/") and path.startswith(prefix)):
                return limit
        return cls.MAX_BODY

    async def dispatch(self, request: Request, call_next):
        max_body = self.limit_for(request.url.path)
        too_large = {"detail": f"Request body too large (max {max_body // (1024 * 1024)}MB)"}
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > max_body:
                    return JSONResponse(too_large, status_code=413)
            except ValueError:
                pass
        body_size = 0
        original_receive = request._receive  # noqa: SLF001

        async def limited_receive():
            nonlocal body_size
            message = await original_receive()
            if message.get("type") == "http.request":
                body_size += len(message.get("body", b""))
                if body_size > max_body:
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        request._receive = limited_receive  # noqa: SLF001
        declared = request.headers.get("content-type", "").lower()
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and ("application/json" in declared or "text/plain" in declared):
            # A body that says it is JSON but is not (broken text, wrong encoding) is the caller's mistake. Answer it
            # here with a plain 400, the same for every route, instead of a server error from whichever handler
            # happened to parse it. The parser is the same one the handlers use, and the body is passed on unchanged.
            chunks = []
            while True:
                message = await limited_receive()
                if message.get("type") != "http.request":
                    break
                chunks.append(message.get("body", b""))
                if not message.get("more_body"):
                    break
            if body_size > max_body:
                return JSONResponse(too_large, status_code=413)
            raw = b"".join(chunks)
            if raw.strip():
                def _no_special_number(token):
                    # NaN, Infinity and -Infinity are not JSON (RFC 8259) and browsers never send them. Python's
                    # parser accepts them, and once one is stored the server cannot send it back (its own JSON writer
                    # refuses it), so the document or record becomes unreadable. Refuse them at the door.
                    raise ValueError(f"{token} is not valid JSON")

                def _finite_float(text):
                    # 1e999 is valid JSON text that Python reads as infinity. Infinity cannot be written back out as
                    # JSON, so a validation error that quotes the request (FastAPI does) failed with a server error.
                    number = float(text)
                    if number in (float("inf"), float("-inf")):
                        raise ValueError(f"{text} is too large a number")
                    return number

                try:
                    json.loads(raw, parse_constant=_no_special_number, parse_float=_finite_float)
                    if raw.count(b"[") + raw.count(b"{") > self.MAX_JSON_DEPTH and not self._shallow(raw):
                        raise ValueError("JSON is nested too deeply")
                except (ValueError, RecursionError):      # a body nested thousands deep exhausts the parser's stack
                    return JSONResponse({"detail": "Malformed JSON body"}, status_code=400)
            replayed = False

            async def replay():
                nonlocal replayed
                if replayed:
                    # After the body, a handler that waits on receive() is waiting for the client to go away
                    # (speech requests do this to stop work for a caller who left). Pass the real stream through;
                    # a made-up disconnect here canceled every speech request as soon as it began.
                    return await original_receive()
                replayed = True
                return {"type": "http.request", "body": raw, "more_body": False}

            request._receive = replay  # noqa: SLF001
        response = await call_next(request)
        if body_size > max_body:
            return JSONResponse(too_large, status_code=413)
        return response


# — ThinkingContext adapter —
class PubCastContextAdapter:
    def __init__(self, h: Hub, bm: BotManager) -> None:
        self._hub = h
        self._bm  = bm
    async def get_recent_history(self, room: str, limit: int = 12) -> list:
        return await self._hub.get_recent_history(room, limit)
    async def nudge(self, room_id: str, hint: str) -> bool:
        return await self._bm.nudge(room_id, hint)


# —
# Lifespan — 12-step boot
# —

async def _finish_recordings_at_shutdown(application: FastAPI) -> None:
    """Let every take still recording finish its files before the server goes (codex/main-debug 62ad072).

    Without this, FFmpeg is cut off with the process and an MP4 it was writing has no index."""
    router = getattr(application.state, "production_router", None)
    finish = getattr(router, "shutdown_captures", None)
    if callable(finish):
        await finish()
    # A reconstruction in progress stops cleanly; its half-made file is removed, never added to a take.
    service = getattr(application.state, "reconstruction_service", None)
    if service is not None:
        await service.shutdown()


async def _close_studio_webcam_at_shutdown(application: FastAPI) -> None:
    """Retain an unconfirmed native capture without skipping other service cleanup."""
    owner = getattr(application.state, "studio_webcam", None)
    if owner is not None:
        try:
            await owner.close()
        except Exception:
            logger.exception("Studio webcam shutdown is unconfirmed; its owner is retained and host re-entry must retry it")


async def _stop_performer_link(application: FastAPI) -> None:
    """End the owned sender and reconnect task before stopping its renderer."""
    task = getattr(application.state, "avatar_performer_connect_task", None)
    if task is not None and not task.done():
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    manager = getattr(application.state, "avatar_performer_manager", None)
    if manager is not None:
        try:
            await manager.stop()
        except Exception:
            logger.debug("AvatarPerformerManager shutdown failed", exc_info=True)


@asynccontextmanager
async def _jeremy_intake_recovery(cases, intake, maintenance):
    cursor = ""

    def repair_missing_cases():
        nonlocal cursor
        ids = intake.waiting_ids_after(cursor)
        missing = cases.missing_intakes(ids)
        cursor = ids[-1] if len(ids) == 32 else ""
        for key in missing:
            try:
                item = intake.get(key)
                if item and item["status"] == "waiting":
                    _remember_jeremy_intake_case(item)
            except Exception:
                logger.exception("Jeremy deferred recovery for intake %s", key)

    async def recover():
        if cases is not None and intake is not None:
            try:
                await asyncio.to_thread(repair_missing_cases)
            except Exception:
                logger.exception("Jeremy deferred missing intake cases")
        try:
            await recover_intake_results(cases, intake, _jeremy_case)
        except Exception:
            logger.exception("Jeremy's intake recovery could not finish this batch")

        if cases is not None and cricket_roster is not None and positions is not None:
            try:
                await asyncio.to_thread(cases.recover_crickets, positions, cricket_roster)
            except Exception:
                logger.exception("Jeremy deferred Cricket housekeeping")
        try:
            await maintenance.recover(cricket_line)
        except Exception:
            logger.exception("Jeeves deferred maintenance diagnostics")

    stopping = asyncio.Event()

    def foreground_work():
        return (intake is None or cadet_corps is None or cadet_corps.has_orders()
                or intake.has_foreground_work())

    async def idle_reviews():
        from modules.jeremy_curiosity import review
        turn = 1
        while not stopping.is_set():
            try:
                await asyncio.wait_for(stopping.wait(), timeout=30)
                return
            except asyncio.TimeoutError:
                pass
            try:
                if cases is not None and await asyncio.to_thread(
                        review, cases, _jeremy_operating_context, turn, foreground=foreground_work,
                        owner_names=userdb.owner_search_names,
                        audio=program_audio_state,
                        pete=pete_enhanced, recording=recording, stopping=stopping,
                        recording_dir=getattr(recording, "recordings_dir", None)):
                    turn += 1
            except Exception:
                logger.exception("Jeremy postponed an idle review")

    async def periodic_recovery():
        while True:
            await asyncio.sleep(5)
            await recover()

    await recover()
    task = asyncio.create_task(periodic_recovery())
    idle = asyncio.create_task(idle_reviews())
    try:
        yield
    finally:
        stopping.set()
        task.cancel()
        await asyncio.gather(task, idle, return_exceptions=True)


@asynccontextmanager
async def lifespan(application: FastAPI):
    global hub, bot_manager, room_manager, inference, cameras, recording, blackbox_witness
    global governance, cricket_keeper, system_memory, ethereal_mgr, avatar_studio, vault, evo_orchestrator
    global byok_mgr, performance_manager, choreo_controller, lighting_engine, lighting_hub_patch
    global surface_manager, studio_control, studio_ws_handler
    global voxel_asset_manager, voxel_studio, voxel_bridge, pete_enhanced, unity_bridge, mocap, conv_orchestrator
    global production_log, timeline_player, waiting_room_manager, hotspot_manager, pipeline_sessions
    global alex_core_instance, alex_bridge, pub_manager_authority, program_audio_state, universal_memory_system, memory_ingestor, bubble_jeremy_adapter
    global irm_controller, performer_manager, cred_store
    global cadet_corps, cadet_awareness
    global stt_engine, tts_engine, jeremy_intake, jeremy_cases

    # This app singleton's lifespan can be entered more than once within a
    # single process: every `with TestClient(app) as c:` against the same
    # `application` object re-triggers ASGI lifespan startup regardless of
    # which fixture or test file constructed that TestClient. Before this
    # guard existed, re-entry registered routers again and replaced global
    # owners. Keep those owners on application.state and re-arm their resources.
    # ThinkingContext now attaches to the existing RoomConductor without wrapping
    # this lifespan or creating another scheduler or memory store.
    if getattr(application.state, "_pubcast_booted", False):
        # Nested TestClients may enter this singleton from another event loop
        # while its owning lifespan is still active. They borrow the live app;
        # they must not re-arm or close the owner's tasks and database handles.
        if getattr(application.state, '_pubcast_lifespan_users', 0):
            application.state._pubcast_lifespan_users += 1
            try:
                yield
            finally:
                application.state._pubcast_lifespan_users -= 1
            return
        # A failed native stop still owns its capture and scene-data exclusion.
        # Confirm cleanup before replacing that owner or re-arming other services;
        # a failed retry refuses this entry without opening more resources.
        previous_webcam = getattr(application.state, "studio_webcam", None)
        if previous_webcam is not None:
            await previous_webcam.close()
        from modules import data_folder_lock
        # Hold the folder through re-entry setup and writer teardown, just as on cold start.
        with data_folder_lock.acquire(DATA_DIR, program="PubCast (main.py)") as rearmed_folder_lock:
            application.state.data_folder_lock = rearmed_folder_lock
            # Room geometry is durable. Presence and tracking belong to one lifespan.
            if _HAS_BUBBLE_STACK and hasattr(application.state, "bubble_grid_dir"):
                application.state.bubble_recovery = await asyncio.to_thread(
                    bubble_routes_module.restore_grids, application.state.bubble_grid_dir)
            # The app-object boot guard intentionally prevents re-registering routers
            # on repeated TestClient/lifespan entries.
            # e-PETE is different: its clean shutdown terminates the owned renderer
            # subprocess and disconnects the shared bridge. Re-arm only that runtime
            # component here so the persistent app singleton does not expose stale
            # "connected" diagnostics on a later lifespan entry.
            # SystemMemory owns a SQLite connection and is closed at lifespan exit.
            # Re-open that connection without replaying full boot; RoomConductor keeps
            # the same SystemMemory object reference across app-singleton re-entry.
            if blackbox_witness is not None:
                blackbox_witness.reopen()
                await blackbox_witness.start_chat_replay()
            rearmed_system_memory = getattr(application.state, "system_memory", None)
            if rearmed_system_memory is not None and getattr(rearmed_system_memory, "_conn", None) is None:
                try:
                    await rearmed_system_memory.init()
                except Exception:
                    logger.warning("Re-entrant SystemMemory re-arm failed", exc_info=True)

            rearmed_conductor = getattr(application.state, 'room_conductor', None)
            if rearmed_conductor is not None and bot_manager is not None:
                for room in sorted({room for cfg in bot_manager.list_configs() for room in cfg.rooms}):
                    await rearmed_conductor.watch_room(room)

            # Re-entry reuses the already-constructed subsystem owners. Emit explicit
            # reused-and-ready evidence so startup diagnostics do not go silent.
            if surface_manager is not None:
                logger.info("[14] Surface manager ready — reused existing owner")
            if voxel_asset_manager is not None:
                asset_count = len(getattr(voxel_asset_manager, "assets", {}) or getattr(voxel_asset_manager, "_assets", {}) or {})
                logger.info("[16] Voxel asset manager ready — reused existing owner (%d assets)", asset_count)
            if studio_control is not None:
                logger.info("[18] Studio Control ready — reused existing owner")
            if evo_orchestrator is not None:
                await evo_orchestrator.start(evo_orchestrator._engine_node, evo_orchestrator._camera_manager)
            rearmed_camera_broadcast = getattr(application.state, "camera_broadcast", None)
            if rearmed_camera_broadcast is not None:
                rearmed_camera_broadcast.start()
            rearmed_camera_pool = getattr(application.state, "camera_pool", None)
            if rearmed_camera_pool is not None:
                rearmed_camera_pool.start()
            rearmed_rust_camera = getattr(application.state, "rust_camera_runtime", None)
            if rearmed_rust_camera is not None:
                try:
                    await rearmed_rust_camera.start()
                except Exception:
                    logger.exception("Rust camera re-entry unavailable")
            rearmed_pete = getattr(application.state, "pete_enhanced", None)
            if rearmed_pete is not None and hasattr(rearmed_pete, "initialize_twin_engine_system"):
                try:
                    await rearmed_pete.initialize_twin_engine_system()
                    pete_enhanced_routes.set_pete_enhanced_instance(rearmed_pete)
                except Exception:
                    logger.warning("Re-entrant e-PETE runtime re-arm failed", exc_info=True)

            rearmed_twin = getattr(application.state, "twin_engine", None)
            if rearmed_twin is not None and hasattr(rearmed_twin, "startup"):
                try:
                    await rearmed_twin.startup()
                except Exception:
                    logger.warning("Re-entrant TwinEngineService re-arm failed", exc_info=True)

            rearmed_performer = getattr(application.state, "avatar_performer_manager", None)
            if rearmed_performer is not None:
                application.state.avatar_performer_connect_task = asyncio.create_task(rearmed_performer.start())
            rearmed_cadet = getattr(application.state, "camera_cadet", None)
            if rearmed_cadet is not None:
                try:
                    rearmed_cadet.start()
                except Exception:
                    logger.exception("Camera Cadet re-entry unavailable")
            from modules.performance.studio_webcam import StudioWebcam
            studio_webcam = StudioWebcam(
                scene_data_active=application.state.production_router.recording_modes.scene_data_active)
            application.state.studio_webcam = studio_webcam
            recording.scene_data_start_check = studio_webcam.assert_scene_data_available
            application.state._pubcast_lifespan_users = 1
            try:
                if cadet_awareness is not None:
                    cadet_awareness.start()
                if cadet_corps is not None:
                    cadet_corps.start()
                async with _jeremy_intake_recovery(jeremy_cases, jeremy_intake, application.state.cricket_maintenance):
                    yield
            finally:
                application.state._pubcast_lifespan_users = 0
                if timeline_player is not None:
                    await timeline_player.stop()
                if cadet_corps is not None:
                    await cadet_corps.stop_all()
                if cadet_awareness is not None:
                    await cadet_awareness.stop()
                if rearmed_cadet is not None:
                    await rearmed_cadet.stop()
                await _close_studio_webcam_at_shutdown(application)
                await _finish_recordings_at_shutdown(application)
                if rearmed_camera_broadcast is not None:
                    await rearmed_camera_broadcast.stop()
                await _stop_performer_link(application)
                if rearmed_rust_camera is not None:
                    try:
                        await rearmed_rust_camera.stop()
                    except Exception:
                        logger.exception("Rust camera re-entry shutdown failed")
                if rearmed_camera_pool is not None:
                    rearmed_camera_pool.close()
                if evo_orchestrator is not None:
                    await evo_orchestrator.stop()
                if rearmed_conductor is not None:
                    await rearmed_conductor.shutdown()
                if bot_manager is not None:
                    await bot_manager.shutdown()
                if blackbox_witness is not None:
                    await blackbox_witness.stop_chat_replay()
                    blackbox_witness.close()
                if rearmed_pete is not None and hasattr(rearmed_pete, "shutdown_twin_engine_system"):
                    try:
                        await rearmed_pete.shutdown_twin_engine_system()
                    except Exception:
                        logger.debug("Re-entrant e-PETE shutdown failed", exc_info=True)
                if rearmed_twin is not None and hasattr(rearmed_twin, "shutdown"):
                    try:
                        await rearmed_twin.shutdown()
                    except Exception:
                        logger.debug("Re-entrant TwinEngineService shutdown failed", exc_info=True)
                if rearmed_system_memory is not None and hasattr(rearmed_system_memory, "close"):
                    try:
                        await rearmed_system_memory.close()
                    except Exception:
                        logger.debug("Re-entrant SystemMemory shutdown failed", exc_info=True)
        return
    # Hold the data folder before the first write, so a second PubCast or PubPartner window on the same folder
    # stops with a plain message instead of forking memory records (modules/data_folder_lock.py). Let go at the
    # end of shutdown; if the process dies first, the operating system lets it go.
    from modules import data_folder_lock
    application.state.data_folder_lock = data_folder_lock.acquire(DATA_DIR, program="PubCast (main.py)")
    application.state._pubcast_booted = True

    logger.info("— PubCast AI v5.6 starting —")
    t0 = time.time()

    # 1. Hub + append-only EQ development evidence seam
    hub = Hub(DATA_DIR)
    from modules.eq_monitoring_recorder import EQMonitoringRecorder
    eq_monitoring_recorder = EQMonitoringRecorder(DATA_DIR, enabled=os.getenv("PUBCAST_EQ_DEV_RECORDING", "1") != "0")
    hub.eq_monitoring_recorder = eq_monitoring_recorder
    application.state.eq_monitoring_recorder = eq_monitoring_recorder
    logger.info("[1/12] Hub ready | EQ development recorder armed")

    # 2. RoomManager
    room_manager = RoomManager()
    logger.info("[2/12] RoomManager ready — %d rooms", len(room_manager.list_rooms()))

    # 2b. PerformanceManager (optional)
    if _HAS_PERFORMANCE and PerformanceManager is not None:
        try:
            performance_manager = init_performance_manager(
                data_dir=DATA_DIR,
                policy_path=Path("system_policy.json"),
            )
            application.state.performance_manager = performance_manager
            logger.info("[2b/12] Performance profile active — %s", performance_manager.active_profile)
        except Exception as exc:
            logger.warning("[2b/12] Performance manager failed: %s", exc)
    else:
        logger.info("[2b/12] Performance profiles — not available")

    # 2c. ChoreographyController (optional)
    if _HAS_CHOREO and ChoreographyController is not None:
        try:
            requested_tick_hz = float(os.getenv("PUBCAST_CHOREO_TICK_HZ", "30"))
            tick_hz = max(10.0, min(60.0, requested_tick_hz))
            choreo_controller = ChoreographyController(
                hub=hub,
                tick_hz=tick_hz,
                scene_frame_sink=(
                    bubble_routes_module.consume_choreography_frame
                    if _HAS_BUBBLE_STACK and bubble_routes_module is not None else None
                ),
            )
            # The status route (modules/runtime_control_routes.py) looks on app.state, as for
            # performance_manager above; without this it reported "unavailable" while this ran.
            application.state.choreo_controller = choreo_controller

            # Wire AnimationAuthority as the layer arbitration system
            if _HAS_ANIM_AUTHORITY and AnimationAuthority is not None:
                choreo_controller._anim_authority = AnimationAuthority()
                logger.info("[2c/12] Choreography controller ready — %.1f Hz | %d actions | AnimationAuthority wired",
                            tick_hz, len(choreo_controller.list_actions()))
            else:
                logger.info("[2c/12] Choreography controller ready — %.1f Hz | %d actions",
                            tick_hz, len(choreo_controller.list_actions()))
        except Exception as exc:
            logger.warning("[2c/12] Choreography controller failed: %s", exc)
    else:
        logger.info("[2c/12] Choreography controller — not available")

    # 2d. LightingEngine (optional)
    if _HAS_LIGHTING and LightingEngine is not None and LightingHubPatch is not None:
        try:
            lighting_engine    = LightingEngine()
            lighting_hub_patch = LightingHubPatch(lighting_engine, hub)
            preset_count = len(list_lighting_presets() or []) if list_lighting_presets else 0
            logger.info("[2d/12] Lighting engine ready — %d presets", preset_count)
        except Exception as exc:
            logger.warning("[2d/12] Lighting engine failed: %s", exc)
    else:
        logger.info("[2d/12] Lighting engine — not available")

    # 3. Inference
    inference = InferenceManager()
    await inference.startup()
    inf_status = inference.status()
    logger.info(
        "[3/12] Inference — Studio %s | Architect %s",
        "ready"   if inf_status.get("studio",    {}).get("available") else "offline",
        "ready"   if inf_status.get("architect", {}).get("available") else "optional/unavailable",
    )

    # 3a. Auth / user database
    application.state.check_owner_session = userdb.check_owner_session
    try:
        await userdb.init_db()
        await userdb.create_owner_if_not_exists()
        auth_routes.set_auth_instance(auth_module)
        application.include_router(auth_routes.router)
        logger.info("[3a/12] Auth routes + user database ready")
    except Exception as exc:
        logger.warning("[3a/12] Auth system failed: %s", exc)

    # 3b. Alex + Alex/Jeremy Bridge + explicit Pub Manager authority reviewer
    blackbox_witness = create_blackbox_witness(DATA_DIR)
    internal_audit_logger = blackbox_witness.internal_audit_logger(dr_security.log_black_box_event)
    try:
        alex_core_instance = AlexCore(user_id='default', data_dir=DATA_DIR / 'alex')
        alex_core_instance.eq_monitoring_recorder = eq_monitoring_recorder
        if choreo_controller is not None:
            from modules.affect_choreo_bridge import get_bridge as get_affect_choreo_bridge
            _affect_choreo_bridge = get_affect_choreo_bridge()
            async def _apply_affect_choreo(alex, session_id):
                return await _affect_choreo_bridge.apply(alex, choreo_controller, room=session_id or "main", avatar_id="pete")
            alex_core_instance.affect_choreo_callback = _apply_affect_choreo
        pub_manager_authority = PubManagerAuthorityStore(
            DATA_DIR,
            blackbox_logger=internal_audit_logger,
            executor=_execute_pub_manager_engineering_action,
        )
        alex_bridge = AlexJeremyBridge(
            DATA_DIR,
            authority_reviewer=pub_manager_authority.reviewer,
            blackbox_logger=internal_audit_logger,
        )
        try:
            from modules.alex_memory_backup import build_alex_backup_from_env
            alex_bridge.alex_backup = build_alex_backup_from_env(DATA_DIR)
            alex_routes.set_alex_backup(alex_bridge.alex_backup)
            # The default Alex instance is created before the bridge; wire it too.
            if alex_core_instance is not None:
                alex_core_instance.after_turn_hook = alex_bridge._notify_alex_backup
        except Exception as _backup_exc:
            print(f"[alex-backup] disabled: {type(_backup_exc).__name__}: {_backup_exc}")
        from modules.care_eq import CareCoordinator
        care_eq_coordinator = CareCoordinator(DATA_DIR)
        alex_bridge.care_eq = care_eq_coordinator
        alex_routes.set_care_eq(care_eq_coordinator)
        application.state.care_eq = care_eq_coordinator
        alex_routes.set_alex_instance(alex_core_instance)
        alex_routes.set_alex_provider(alex_bridge.alex_for)
        alex_routes.set_alex_bridge(alex_bridge)
        application.include_router(alex_routes.router)
        application.include_router(create_pub_manager_authority_router(pub_manager_authority, alex_bridge))
        application.include_router(create_pub_manager_control_router(pub_manager_authority, alex_bridge))
        logger.info("[3b/12] Alex core + Alex/Jeremy bridge + deterministic Pub Manager control plane ready")
    except Exception as exc:
        alex_core_instance = None
        alex_bridge = None
        pub_manager_authority = None
        logger.warning("[3b/12] Alex bridge failed: %s", exc)
    # 4. Jeremy memory infrastructure: SystemMemory is operational/protocol
    # memory; CricketKeeper is per-character private memory. They are distinct.
    system_memory = SystemMemory(data_dir=DATA_DIR / "system")
    await system_memory.init()
    application.state.system_memory = system_memory
    # Jeremy's protocols (modules/jeremy_protocols.py, 2026-12-15): the rules he holds, ported from The-Prime's protocol
    # seed and worded from today's user manual. Added only for a topic that has none, so an owner's own is kept. Seeded
    # before the starting library, which lists them. Never fatal.
    try:
        from modules.jeremy_protocols import seed_protocols
        application.state.jeremy_protocols = await seed_protocols(system_memory)
        logger.info("Jeremy's protocols: %d added, %d already there", len(application.state.jeremy_protocols["added"]),
                    len(application.state.jeremy_protocols["already_there"]))
    except Exception as exc:
        application.state.jeremy_protocols = {"ok": False, "reason": str(exc)}
        logger.exception("Jeremy's protocols could not be seeded")

    if _HAS_CRICKET and CricketKeeper is not None:
        cricket_keeper = CricketKeeper(data_dir=DATA_DIR / "jeremy")
        await cricket_keeper.init()
        logger.info("[4/12] CricketKeeper + SystemMemory ready")
    else:
        logger.info("[4/12] SystemMemory ready — CricketKeeper not available")

    # 5. BotManager
    # The integrated PubPartner uses the existing System Alex/Jeremy owners.
    # It must not launch a second coordination service or a second live route.
    from modules import pubpartner_routes
    from modules.pubpartner_memory_startup import open_vessel, start_memory, stop_memory
    partner_vessel = open_vessel(DATA_DIR)
    application.state.pubpartner_vessel = partner_vessel
    application.state.pubpartner_spine = pubpartner_routes.configure_pubpartner_spine(
        data_dir=DATA_DIR, alex_bridge=alex_bridge,
        cricket_keeper=cricket_keeper, vessel_runtime=partner_vessel, scoped_memory=True,
        ai_choice=True,
    )
    # Same memory start-up as the standalone PubPartner host: stepping stones, a vessel
    # copy if its state is new, and pubpartner/memory_status.json. Never stops the host.
    _partner_memory = start_memory(
        application.state.pubpartner_spine, partner_vessel, DATA_DIR,
        jeremy_open=cricket_keeper is not None, host="pubcast",
    )
    application.state.memory_runtime = _partner_memory["runtime"]
    application.state.memory_status = _partner_memory["status"]
    application.state.pubpartner_spine.provider_dispatcher.runtime_repo_root = Path(__file__).resolve().parent
    from modules.pubpartner_chatgpt_link import callback_access_filter
    logging.getLogger("uvicorn.access").addFilter(callback_access_filter)
    from modules.pubpartner_connector_host import ConnectorHost
    from modules.pubpartner_local_setup import LocalOllama
    application.state.pubpartner_local_ollama = LocalOllama()
    application.state.pubpartner_connector = ConnectorHost(DATA_DIR)
    application.include_router(pubpartner_routes.router)
    from modules.writers_room import create_writers_room_router
    application.include_router(create_writers_room_router(DATA_DIR))
    from modules.manuscript_intelligence import make_router as create_manuscript_intelligence_router
    application.include_router(create_manuscript_intelligence_router(DATA_DIR))

    bot_manager = BotManager(data_dir=DATA_DIR, hub=hub)
    if cricket_keeper:
        bot_manager.set_cricket_keeper(cricket_keeper)
    # Jeremy's identity (modules/jeremy_vessel.py, 2026-12-14): his wardrobe file data/pubpartner/wardrobes/jeremy.ppwear
    # is checked and put into his own vessel (data/pubpartner/vessels/jeremy.pubpartner), where each person's case
    # record is kept too. Jeremy is not a chat bot (2026-12-15) and makes no model call, so nothing "wears" it.
    # A bad or missing wardrobe is logged, never fatal.
    from modules.jeremy_vessel import keep_jeremy_identity, wardrobe_path
    application.state.jeremy_vessel = keep_jeremy_identity(
        DATA_DIR, packaged=wardrobe_path(Path(__file__).resolve().parent / "data"))
    if application.state.jeremy_vessel.get("ok"):
        logger.info("Jeremy's identity is in his vessel (%s characters)", application.state.jeremy_vessel["identity_chars"])
    else:
        logger.warning("Jeremy's identity is not in his vessel: %s", application.state.jeremy_vessel.get("reason"))
    async def communications_chat_callback(payload):
        conductor = getattr(application.state, 'room_conductor', None)
        if conductor is not None:
            room = payload['room']
            if any(room in cfg.rooms for cfg in bot_manager.list_configs()):
                await conductor.watch_room(room)
                accepted = await conductor.on_message(
                    room, str(payload.get('user_id') or ''), str(payload.get('text') or ''),
                    message_id=payload.get('message_id'))
                if not accepted:
                    return  # This committed hub event has already reached the conductor/cast.
                # A person's line (never a character's, an AI walker's or a nudge) is a conversation turn: Jeremy may
                # invite a character on a free local model to reflect, then ask whether it wants to share
                # (modules/room_conductor.py, wired 2026-12-14). In the background so chat never waits on it.
                _uid = str(payload.get('user_id') or '')
                if _uid and not _uid.startswith('__') and not payload.get('nudge') and not bot_manager._is_machine(_uid):
                    conductor.schedule_conversation_turn(
                        str(payload.get('text') or ''),
                        {'room_id': room, 'user_id': _uid, 'message_id': payload.get('message_id')})
        await bot_manager.on_chat_message(payload)
    hub.on_chat_callback = communications_chat_callback
    bot_manager.bridge = nudge_bridge
    hub.add_event_observer(_bridge_observer)
    logger.info("[5/12] BotManager ready — %d bots", len(bot_manager.list_configs()))

    # PEQ (Alex's probabilistic EQ) is on unless PUBCAST_PEQ=off. Every person's chat line is observed in the
    # background (never the bots' own lines); characters receive only the thin care signal as a whisper
    # (modules/bots.py, modules/character_service.py). Two parts of the donor module are deliberately NOT
    # switched on: attach_hub_push (it would broadcast a person's care level to every connected client) and the
    # /api/peq router (tested 2026-12-01: it answers with no login, so anyone could read a person's signal or
    # write observations about them). Both wait for the owner's word and for an authenticated version.
    from modules import peq_integration as _peq
    if _peq.enabled():
        _bot_uids = lambda: {bot_manager.bot_user_id(cfg.bot_id) for cfg in bot_manager.list_configs()}
        _peq_engine_loaded = _peq.start_for_host(Path(__file__).resolve().parent / "modules")
        if _peq.observer_enabled():
            # 2026-12-01, owner's design: PEQ watches the chat; nothing hands it chat. It reads the saved room chat
            # and PubPartner chat itself (modules/peq_observer.py), so every chat path is covered, it can go back
            # through earlier lines, and it keeps its own notes. PUBCAST_PEQ_OBSERVER=off puts back the older hook.
            application.state.peq_observer = _peq.start_observer(DATA_DIR, skip_user=lambda uid: uid in _bot_uids())
        else:
            hub.on_chat_callback = _peq.make_chat_observer(communications_chat_callback, skip_user=lambda uid: uid in _bot_uids())
        if _peq_engine_loaded:
            logger.info("PEQ on: observing chat, whispering care posture to characters")
        else:
            logger.warning("PEQ started DEGRADED (engine not importable); every signal reads AMBIENT")
    else:
        logger.info("PEQ off (PUBCAST_PEQ)")

    # DECISION-2026-12-01-VDI-CHAT: people's chat (never the bots') also feeds the VDI.
    # On unless PUBCAST_VDI_CHAT=off; it is attached to the EVO orchestrator further
    # down, in step 11. Nothing in this host drives the VDI yet, so this has no live
    # effect today. If the VDI looks wrong, read the decision block above class
    # VDIEngine in modules/evo/vdi_engine.py and handoffs/decisions/.
    from modules import vdi_chat_input as _vdichat
    if _vdichat.enabled():
        _vdi_bot_uids = lambda: {bot_manager.bot_user_id(cfg.bot_id) for cfg in bot_manager.list_configs()}
        hub.on_chat_callback = _vdichat.make_chat_observer(hub.on_chat_callback, skip_user=lambda uid: uid in _vdi_bot_uids())
        logger.info("VDI chat input on: people's chat feeds the VDI at weight %.2f", _vdichat.weight())
    else:
        logger.info("VDI chat input off (PUBCAST_VDI_CHAT)")

    # Conversation orchestration belongs to RoomConductor / Jeremy Cricket and the Nudge Protocol.
    if _HAS_IRM and IRMController is not None:
        irm_controller = IRMController()
        logger.info("[5b/12] IRM engine monitor ready")
    else:
        logger.info("[5b/12] IRM engine monitor — not available")
    if _HAS_AVATAR_PERFORMER and AvatarPerformerManager is not None:
        # The same renderer the Rust camera runtime talks to (PUBCAST_RUST_CAMERA_CONTROL_URL), not a second address.
        performer_manager = AvatarPerformerManager(
            ws_url=os.getenv("PUBCAST_RUST_CAMERA_CONTROL_URL", "ws://127.0.0.1:8765"))
        # Fire-and-forget: PerformerStreamer.connect() already retries forever
        # with backoff (see modules/avatar_performer.py). Awaiting it directly
        # here would block boot indefinitely whenever no Rust renderer is
        # running. Backgrounding it means boot never waits, and the connection
        # comes up automatically the moment a renderer is reachable.
        application.state.avatar_performer_connect_task = asyncio.create_task(
            performer_manager.start()
        )
        application.state.avatar_performer_manager = performer_manager
        logger.info(
            "[5b/12] AvatarPerformerManager ready — connecting to Rust renderer "
            "at %s in the background (non-blocking)", performer_manager._url
        )
    else:
        logger.info("[5b/12] AvatarPerformerManager — not available")
    if _HAS_CRED_STORE and CredentialStore is not None:
        try:
            cred_store = CredentialStore(DATA_DIR)
            logger.info("[5b/12] CredentialStore ready")
        except Exception as exc:
            logger.warning("[5b/12] CredentialStore failed: %s", exc)
    else:
        logger.info("[5b/12] CredentialStore — not available")

    # 6. Cameras + Recording
    cameras   = create_default_cameras()
    application.state.pubpartner_spine.blackbox_witness = blackbox_witness
    hub.blackbox_witness = blackbox_witness  # All Hub chat paths emit an offline witness event.
    await blackbox_witness.start_chat_replay()
    application.include_router(create_blackbox_router(blackbox_witness))
    recording = create_recording_service(DATA_DIR, cameras, blackbox_witness=blackbox_witness)
    program_audio_state = ProgramAudioState()
    application.state.studio_cameras = cameras
    application.state.program_audio_state = program_audio_state
    async def _verify_native_voxel_stage():
        stage = getattr(application.state, "rust_stage", None)
        return await stage.verify_selected_voxel() if stage is not None else None

    production_router = create_production_router(
        cameras, recording, hub, blackbox=blackbox_witness,
        program_audio_state=program_audio_state, include_overlapping_compat_routes=False,
        emergency_snapshot=_studio_emergency_snapshot,
        native_recorder=lambda: getattr(application.state, "rust_program_recorder", None),
        verify_voxel_stage=_verify_native_voxel_stage,
    )
    application.include_router(production_router)
    # Kept so shutdown (first entry or a re-entry) can finish the files of takes still recording.
    application.state.production_router = production_router
    # Performer data: where each 2.5D performer stands and moves, mouth weights, gestures and
    # on-screen graphics, written into every live take's show data (modules/performance_capture.py).
    from modules.performance_capture import PerformanceAuthority, create_performance_router
    _performance_sends: set = set()

    def _broadcast_performance(message: dict) -> None:
        task = asyncio.get_running_loop().create_task(hub.broadcast_system_event(message))
        _performance_sends.add(task)
        task.add_done_callback(_performance_sends.discard)

    def _authorize_performance_control(identity: dict) -> bool:
        # Reuse the production director's existing delegation. Physics controls
        # do not create a second owner or grant somebody slate editing rights.
        from modules.auth import role_gte
        slate_router = getattr(application.state, "slate_router", None)
        slate = slate_router.store.current() if slate_router else None
        if slate and slate.get("phase") != "ended":
            actor = identity.get("user_id")
            return actor == slate.get("director_id") or actor in slate.get("editors", [])
        return role_gte(identity.get("role", "guest"), "mod")

    performance_authority = PerformanceAuthority(record=production_router.recording_modes.record_event,
                                                 broadcast=_broadcast_performance,
                                                 storage_path=DATA_DIR / "performance_baseline.json")
    application.state.performance_authority = performance_authority
    production_router.recording_modes.snapshot_providers.append(performance_authority.snapshot)
    application.include_router(create_performance_router(
        performance_authority, authorize_control=_authorize_performance_control))
    # Reconstruction: render a stopped take from its show data, from any camera (modules/reconstruction.py).
    from modules.reconstruction_routes import ReconstructionService, create_reconstruction_router
    reconstruction_service = await asyncio.to_thread(ReconstructionService, recording)
    application.state.reconstruction_service = reconstruction_service
    application.include_router(create_reconstruction_router(reconstruction_service))
    from modules.studio25d_recording_ingest import create_studio25d_recording_router
    application.include_router(create_studio25d_recording_router(recording))
    application.state.slate_router = create_slate_router(DATA_DIR / "production_slates.sqlite3")
    application.include_router(application.state.slate_router)   # Cricket sets who may open slates (below)
    # Director's PA: room-scoped grants, private-room exclusion, chat transcript
    # without AI wake-up, and announcement metadata in every live take.
    from modules.intercom import Intercom
    from modules.intercom_routes import create_intercom_router
    intercom = Intercom(
        hub,
        lambda: getattr(application.state, "tts_engine", None),
        grants_path=DATA_DIR / "intercom_grants.json",
        record=production_router.recording_modes.record_event,
    )
    application.state.intercom = intercom
    application.include_router(create_intercom_router(
        intercom,
        display_name=lambda user_id: hub.user_display_name.get(user_id, user_id),
    ))
    from modules.vision import PubcastVisionManager
    from modules.pubcast_vision_routes import create_vision_router
    vision_manager = PubcastVisionManager(camera_manager=cameras, data_dir=DATA_DIR)
    application.state.vision_manager = vision_manager
    application.include_router(create_vision_router(vision_manager))
    # Post-baseline director/switcher and reviewed 2.5D stage runtime.
    from modules.director_engine import AutonomousDirector
    from modules.switcher_routes import SwitcherService, create_switcher_router
    director_engine = AutonomousDirector()
    switcher_service = SwitcherService(cameras, director=director_engine, recording=recording)
    application.state.director_engine = director_engine
    application.state.switcher_service = switcher_service
    application.include_router(create_switcher_router(switcher_service))
    # Browser-origin 2.5D camera pixels, shared with the SAME canonical switcher.
    # Bounded authenticated confidence previews; not a claim of full WebRTC ingest.
    from modules.camera_pool import CameraPool, create_camera_pool_router
    camera_pool = CameraPool(cameras)
    application.state.camera_pool = camera_pool
    application.include_router(create_camera_pool_router(camera_pool))
    application.include_router(create_studio25d_media_router(cameras, pool=camera_pool))
    # Live camera view: authoritative camera pose + avatar motion for static/camera_avatar_live.html.
    from modules.camera_view_routes import create_camera_view_router
    application.include_router(create_camera_view_router(cameras))
    # Real cameras and microphones: listener addresses for phones/pro cameras, and the host's audio inputs.
    from modules.live_source_routes import create_live_source_router
    application.include_router(create_live_source_router(cameras))
    from modules.studio25d_voxel_props import create_voxel_placement_router
    application.include_router(create_voxel_placement_router(DATA_DIR))
    # Every program/preview change, from any route, reaches the stage pages.
    from modules.camera_broadcast import CameraBroadcastBridge
    camera_broadcast = CameraBroadcastBridge(cameras, hub)
    camera_broadcast.start()
    application.state.camera_broadcast = camera_broadcast

    from modules.pubworld_stage.manifest_store import ManifestStore
    from modules.pubworld_stage.stage_service import StageService
    from modules.pubworld_stage.routes import create_stage_router
    stage_store = ManifestStore(DATA_DIR / "pubworld" / "scenes")
    stage_service = StageService(stage_store)
    application.state.stage_service = stage_service
    application.include_router(create_stage_router(stage_service))

    from modules.rust_camera_runtime import RustCameraRuntime
    from modules.rust_camera_routes import create_rust_camera_router
    from modules.rust_program_recorder import RustProgramRecorder
    rust_camera_runtime = RustCameraRuntime(cameras)
    application.state.rust_camera_runtime = rust_camera_runtime
    rust_program_recorder = RustProgramRecorder(rust_camera_runtime, DATA_DIR / "native_recordings")
    application.state.rust_program_recorder = rust_program_recorder
    rust_camera_runtime.recorder = rust_program_recorder
    from modules.rust_stage import StageDirector
    rust_stage = StageDirector(rust_camera_runtime, DATA_DIR, recording=recording, recorder=rust_program_recorder)
    application.state.rust_stage = rust_stage
    rust_program_recorder.verify_selected_voxel = rust_stage.verify_selected_voxel
    application.include_router(create_rust_camera_router(rust_camera_runtime, rust_program_recorder, rust_stage))
    try:
        await rust_camera_runtime.start()
        if rust_camera_runtime.enabled:
            logger.info("[6a] Authenticated Rust camera Stage-1 control connected")
        else:
            logger.info("[6a] Rust camera Stage-1 source ready but transport off (PUBCAST_ENABLE_RUST_CAMERA_CONTROL=0, or no renderer file for this computer)")
    except Exception as exc:
        logger.warning("[6a] Rust camera Stage-1 transport unavailable: %s", exc)

    # Supplemental camera operator; an optional subsystem must not prevent the
    # existing human-operated studio from starting.
    try:
        from modules.camera_cadet_runtime import CameraCadetRuntime, create_camera_cadet_router
        camera_cadet = CameraCadetRuntime(cameras, stage_service, rust_camera_runtime)
        application.state.camera_cadet = camera_cadet
        application.include_router(create_camera_cadet_router(camera_cadet))
        camera_cadet.start()
    except Exception:
        logger.exception("Camera Cadet unavailable; canonical cameras and switcher remain active")

    from modules.performance.studio_webcam import StudioWebcam, create_studio_webcam_router

    studio_webcam = StudioWebcam(scene_data_active=production_router.recording_modes.scene_data_active)
    application.state.studio_webcam = studio_webcam
    recording.scene_data_start_check = studio_webcam.assert_scene_data_available
    application.include_router(create_studio_webcam_router())

    from modules.performance.avatar_adapter import AvatarPerformanceAdapter
    avatar_performance_adapter = AvatarPerformanceAdapter()
    application.state.avatar_performance_adapter = avatar_performance_adapter
    if performer_manager is not None:
        from modules.performance.routes import create_performance_router
        application.include_router(create_performance_router(avatar_performance_adapter, performer_manager))

    logger.info(
        "[6/12] Cameras (%d) + Recording (%d profiles) + Switcher + 2.5D Stage + Avatar adapter ready",
        len(cameras.list_sources()), len(recording.list_profiles()),
    )

    # AdvancedCameraManager is preserved as an incubating donor, not booted as a
    # second camera authority. Enable only for deliberate isolated compatibility.
    application.state.advanced_cameras = None
    if _HAS_CAMERAS_ADVANCED and os.getenv("PUBCAST_ENABLE_LEGACY_ADVANCED_CAMERA", "0") == "1":
        try:
            advanced_cameras = AdvancedCameraManager(config_path=DATA_DIR / "cameras.json")
            application.state.advanced_cameras = advanced_cameras
            logger.warning("[6b] Legacy AdvancedCameraManager explicitly enabled; canonical CameraManager remains production authority")
        except Exception as exc:
            logger.warning("[6b] Legacy AdvancedCameraManager failed: %s", exc)

    # 7. Governance
    governance = GovernanceEngine(DATA_DIR)
    from modules.guest_identity import GuestAdmission
    from modules.guest_identity_routes import create_guest_identity_router
    application.state.guest_admission = GuestAdmission(governance)
    auth_module.set_guest_admission(application.state.guest_admission)
    application.include_router(create_guest_identity_router(application.state.guest_admission, cred_store))
    # Who may decide what: the owner, and the positions the owner hands out (modules/positions.py).
    global positions, presence
    positions = Positions(DATA_DIR / "positions.db", audit=governance._audit)
    # The user, 2026-12-13: whoever is hosting the session, whose program carries the feed, "cannot be banned.
    # Otherwise the entire session crashes." Someone only hosting the event can be.
    governance.ban_refusal = lambda user: (
        "The owner can't be banned or booted: the session runs on their program." if userdb.is_owner(user) else "")
    from modules.speech_limits import SpeechLimits
    from modules.mute_routes import create_mute_router
    from modules import participant_audio as participant_audio_module
    speech = SpeechLimits(DATA_DIR / "speech_limits.db", audit=governance._audit)
    # "You can't mute the host." The host here is the owner, whose program carries the session. The user, 2026-12-13:
    # "All guests can be muted. The one person who is not a guest can't be muted."
    speech.is_host = userdb.is_owner
    application.include_router(create_mute_router(speech, name_of=pubworld_private.name_of))
    participant_audio_module.SILENCED = governance.is_muted      # a muted person's microphone is not passed on
    participant_audio_module.LOG = governance._audit             # mixer mutes and solos go into the security log
    participant_audio_module.REMOVED = lambda user: governance.is_banned(user)[0]   # a banned or booted person cannot take or keep a microphone slot
    presence = Presence(also=lambda user: user.casefold() in {p.casefold() for p in pubworld_private.people()})
    governance.ban_listeners.append(_on_boot)
    governance_router = create_governance_router(governance, hub, authority_bridge=alex_bridge, authority_store=pub_manager_authority,
                                                 positions=positions, role_of=_role_of, deliver=_deliver_discipline, limits=speech)
    application.include_router(governance_router)
    if hub is not None:                              # "Chat muted" has to silence the studio chat itself
        hub.muted_check = governance.is_muted
        hub.chat_ban_check = speech.chat_banned
        hub.removed_check = lambda user: governance.is_banned(user)[0]
        hub.hides_chat = speech.hides
    application.include_router(create_positions_router(positions, presence, PositionsHost(
        people=_account_people, inside=_people_inside, lift=governance_router.lift, read_log=governance.get_audit_log,
        write_log=governance._audit, verify_log=governance.verify_audit, barred=_cricket_barred,
        changed=_positions_changed, session_closed=_jeremy_session_closed, muted=governance.is_muted, role_of=_role_of, frozen=_is_held_still,
        chat_banned=speech.chat_banned, chat_bans=speech.chat_bans, muted_by=governance.muted_by,
        standing=lambda: [{"user": b.user_id, "kind": b.ban_type.value, "reason": b.reason, "by": b.issued_by}
                          for b in governance.active_bans()],
        held=lambda user: host_router.host.timeouts.get(user.casefold()),
        bring_back=lambda identity, target: _bring_back(host_router.host, identity, target),
        talks=lambda identity: _talks_for(host_router.host, identity),
        appoint_talk=_appoint_talk,
        decide_talk=lambda identity, target, outcome: _decide_talk(host_router.host, identity, target, outcome))))
    application.state.slate_router.store.may_open = lambda user: (not _cricket_barred(user)
                                                                 and positions.can(user, None, "open_production"))
    host_router = create_host_control_router(governance, hub, DATA_DIR, senders=[pubworld_private.send], roster=pubworld_private.roster,
                                             may_hold=_may_hold, guard_hold=_guard_hold,
                                             may_send=_may_send_away)   # possession, timeout, profile, gifts, tracker log, roster
    host_router.host.on_hold = _on_hold
    global _host_control
    _host_control = host_router.host
    if positions is not None:                         # a talking-to is not over until somebody has had the talk
        host_router.host.restore(positions.open_talks())
    pubworld_private.on_room_change = host_router.host.on_room_change
    pubworld_private.pending_for = host_router.host.pending_for
    application.include_router(host_router)
    global _door_log
    _door_log = host_router.host.log                      # knocks and door changes go in the tracker log beside the host's actions
    application.include_router(create_doors_router(pubworld_doors, _doors_changed))
    application.include_router(create_bridge_router(nudge_bridge, userdb, pubworld_doors, require_role, _bridge_nudge,
                                                    _bridge_server_url, disconnect=_bridge_disconnect))
    from modules.route_security import current_identity as _name_tag_identity   # (lifespan binds current_identity later)
    application.include_router(create_name_tag_router(name_tags, _name_tag_identity, changed=_name_tag_changed,
                                                      handle_of=_name_tag_handle))
    application.include_router(create_ai_voice_router(ai_voices, _name_tag_identity))
    # Everyone's private line through their own Cricket (help, Jeremy, whoever is in charge, the owner, security).
    global cricket_line
    cricket_line = CricketLine(DATA_DIR / "cricket_line.db", log=governance._audit)
    cricket_line.may_talk = _may_talk_report
    cricket_line.flush_log()
    # Everyone in a session is issued their own Cricket (modules/cricket_roster.py), and the manual's machine copy
    # tells it where things are, for Show me and Take me there (modules/manual_map.py).
    from modules.cricket_roster import CricketRoster, STANDING as _STANDING_SESSION
    from modules.manual_map import ManualMap
    global cricket_roster
    cricket_roster = CricketRoster(DATA_DIR / "crickets")
    cricket_roster.is_open = lambda sid: sid == _STANDING_SESSION or any(s["id"] == sid for s in positions.sessions())
    # What a Cricket can't answer, Jeremy Cricket reads: the host, security, the owner or Jeremy (modules/jeremy_queue.py).
    from modules.jeremy_queue import JeremyIntake
    jeremy_intake = JeremyIntake(DATA_DIR / "crickets" / "jeremy_intake.db", log=governance._audit)
    from functools import partial
    from modules.partner_delegation import delegate_issue
    if alex_bridge is not None:
        alex_bridge.issue_delegate = partial(delegate_issue, jeremy_intake, _jeremy_first_look)
    # Jeremy's case memory (modules/jeremy_cases.py): every try and how it turned out, and the odds from them. It lives
    # in Jeremy's own store, next to SystemMemory, not in a database of its own.
    from modules.jeremy_cases import JeremyCases, current_build
    # Seed and review use the same cached identity. Keep archive I/O off the event loop.
    await asyncio.to_thread(current_build)
    jeremy_cases = JeremyCases(DATA_DIR / "system" / "system_memory.db")
    from modules.jeeves import bridge_observation, meter_observation, native_bridge_observation, resource_observation
    from modules.jeeves_maintenance import Maintenance
    maintenance = Maintenance(jeremy_cases, {
        "twin_engine_bridge": lambda scope: bridge_observation(getattr(application.state, "twin_engine", None)),
        "native_renderer_bridge": lambda scope: native_bridge_observation(rust_camera_runtime),
        "program_audio": lambda scope: meter_observation(production_router.maintenance_meters(scope)),
        "host_resources": lambda scope: resource_observation(irm_controller),
    }, escalate=_cricket_maintenance_to_jeremy)
    application.state.cricket_maintenance = maintenance
    for queued_item in await asyncio.to_thread(jeremy_intake.waiting):
        await asyncio.to_thread(_remember_jeremy_intake_case, queued_item)
    # The starting library (modules/case_library.py, blueprint 9.3, 2026-12-15): the user manual's procedures, Jeremy's
    # protocols and the test kit's development cases, seeded at every start (nothing already there is added twice). It
    # is a first guess only, kept apart from results seen. Never fatal: a start without it still has every case seen.
    try:
        from modules.case_library import seed_library
        from modules.cricket_manual import CricketManual as _LibraryManual
        application.state.case_library = seed_library(jeremy_cases, manual=_LibraryManual())
        logger.info("Jeremy's starting library: %s added, %s already there (%s)", application.state.case_library["added"],
                    application.state.case_library["already_there"], application.state.case_library["from"])
    except Exception as exc:
        application.state.case_library = {"ok": False, "reason": str(exc)}
        logger.exception("Jeremy's starting library could not be seeded")
    # Each person's own case record (modules/person_cases.py, blueprint 9.3): what helped this person and what did not,
    # kept as evidence in Jeremy's own vessel (data/pubpartner/vessels/jeremy.pubpartner), under the keeper
    # jeremy_cricket. Not in Alex's book: Cricket data does not cross into PubPartner without the owner's say.
    global person_cases
    person_cases = None
    try:
        from modules.jeremy_vessel import vessel_path as _jeremy_vessel_path
        from modules.person_cases import PersonCases
        from modules.pubpartner_vessel.memory import EvidenceMemory
        from modules.pubpartner_vessel.store import VesselStore
        if _jeremy_vessel_path(DATA_DIR).is_file():
            person_cases = PersonCases(EvidenceMemory(VesselStore.open(_jeremy_vessel_path(DATA_DIR))))
            logger.info("Each person's case record is kept in Jeremy's vessel")
        else:
            logger.warning("Each person's case record is off: Jeremy's vessel is not there")
    except Exception:
        person_cases = None
        logger.exception("Each person's case record could not be opened in Jeremy's vessel")
    # Three different people reporting the same problem start an investigation (modules/investigation.py): security's
    # checklist (system error, hack, virus) and the trace from a command to an address to an account.
    from modules.investigation import Investigations
    from modules.investigation_routes import create_investigation_router
    global investigations
    investigations = Investigations(DATA_DIR / "crickets" / "investigations.db", log=governance._audit)
    investigation_router = create_investigation_router(
        investigations, cricket_line, _cricket_viewer, read_log=governance.get_audit_log_since,
        accounts_at=governance.accounts_at_address, write_log=governance._audit,
        security_on_duty=_security_on_duty, intake=jeremy_intake, on_open=_investigation_opened,
        on_jeremy=_jeremy_first_look)
    application.include_router(investigation_router)
    # Cricket Cadets (modules/cricket_cadets.py): a bot put on the switcher follows the director's orders through the
    # same studio actions the console uses, lets go when someone switches by hand, and reports to Jeremy Cricket.
    from modules.cricket_cadets import CadetCorps, create_cadet_router
    from modules.studio_console_actions import execute_studio_action
    _rehearsal = getattr(application.state, "camera_cadet", None)
    # Who is where and who is talking or moving, for the Cadets (the plan, 2026-12-13, steps 2 and 4): the walkers in
    # the pub world, the actors on the loaded stage, an AI whose turn it is, each guest microphone's loudness (never
    # words) and the host's voice from the program meter. Read-only; nothing of it is kept on disk. Nobody in the
    # dressing room is filmed; everywhere else is fair game (the owner, 2026-12-13).
    from modules.cadet_awareness import Awareness, rms_dbfs as _cadet_rms

    def _cadet_crew() -> Dict[str, str]:
        return {h["user"]: h["position"] for h in positions.holdings()} if positions is not None else {}

    def _cadet_ai_speaking() -> Optional[str]:
        conductor = getattr(application.state, "room_conductor", None)
        state = getattr(conductor, "state", None)
        if state is not None and state.active_speaker and time.time() < float(state.speaking_until or 0):
            return str(state.active_speaker)
        return None

    def _cadet_host_level() -> Optional[float]:
        meters = program_audio_state.meter_status()
        if not meters.get("measured") or meters.get("stale"):
            return None
        host = (meters.get("levels") or {}).get("host") or {}
        return host.get("rms_dbfs")

    class _PlacedWalkers:
        """The walkers who are really in a room: someone still outside a door they weren't let through is not."""
        def roster(self, max_age: float = 15.0, now: Optional[float] = None) -> List[Dict[str, Any]]:
            return [r for r in pubworld_private.roster(max_age=max_age, now=now) if _walker_placed(r["user_id"], r)]

        def name_of(self, user: str) -> str:
            return pubworld_private.name_of(user)

    cadet_awareness = Awareness(walkers=_PlacedWalkers(), stage=stage_service,
                                crew=_cadet_crew, ai_speaking=_cadet_ai_speaking, host_level=_cadet_host_level,
                                desk_hosts=lambda: participant_audio_module.DESK_HOSTS())
    participant_audio_module.LEVEL = lambda actor, pcm: cadet_awareness.hear(actor, _cadet_rms(pcm))
    cadet_awareness.start()
    from modules.cricket_manual import CricketManual
    cadet_corps = CadetCorps(
        DATA_DIR / "crickets" / "cadets.db", cameras,
        perform=lambda action_id, body, actor: execute_studio_action(
            action_id, body, cameras=cameras, recording=recording, audio_state=program_audio_state, actor=actor),
        log=governance._audit, frame=(_cadet_frame if _rehearsal is not None else None),
        let_go=(_rehearsal.release if _rehearsal is not None else None),
        tell_director=_cadet_tells_director, to_jeremy=_cadet_to_jeremy,
        awareness=cadet_awareness, follower=_rehearsal, manual=CricketManual(), ask=_cadet_asks,
        help_wait=float(os.environ.get("PUBCAST_CADET_HELP_WAIT") or 30))
    cadet_corps.start()
    application.include_router(create_cadet_router(cadet_corps, _cricket_viewer, cameras, cadet_awareness))
    # Automatic system security (modules/auto_security.py): reads the security log, notices a burst of disciplinary
    # commands or someone guessing at sign-in, writes it down and tells security or Jeremy Cricket. It acts on no one.
    # The user, 2026-12-13: "let it act alone on trouble with the system, not on trouble with people, and never let it
    # do anything that can't be undone." System trouble is held at once (modules/security_holds.py), each hold undone
    # with one press; trouble with people gets a drafted next step and the host decides.
    from modules.auto_security import AutoSecurity, SIGN_IN_FAILED, CHAT_FLOOD_REFUSED
    from modules.route_security import current_identity as _security_identity   # (bound later in lifespan)
    from modules.security_holds import SecurityHolds
    from modules.security_holds_routes import create_security_holds_router
    from modules import control_plane_guard as _guard
    global auto_security, security_holds
    security_holds = SecurityHolds(DATA_DIR / "security" / "holds.db", governance._audit)
    auto_security = AutoSecurity(governance.get_audit_log_since, governance._audit, _auto_security_tells,
                                 holds=security_holds, protected=_is_senior, consider=_auto_security_considers)
    auth_routes.ON_FAILED_SIGN_IN = lambda name: governance._audit(SIGN_IN_FAILED, "someone", str(name)[:64],
                                                                     "sign-in refused")
    auth_routes.SIGN_IN_HELD = security_holds.sign_in_refusal
    auth_routes.ON_SIGNED_IN = lambda name, role, address: (
        security_holds.trust(address, f"{role} signed in") if role in ("owner", "admin", "mod") else None)
    _guard.LOG, _guard.HELD = governance._audit, security_holds.command_refusal
    if hub is not None:
        hub.slow_check = security_holds.chat_refusal
        hub.flood_log = lambda user: governance._audit(CHAT_FLOOD_REFUSED, str(user)[:128], None, "chat flood")
    application.include_router(create_security_holds_router(
        security_holds, _security_identity, may_lift=_security_may_lift, may_warn=_security_may_warn,
        related=_suggestion_related, send=_send_drafted_warning, lifted=_security_hold_lifted,
        on_change=_positions_changed))
    auto_security.start()
    # Linked copies (modules/linked_copies.py): several owners' copies, one security person, one press to boot.
    from modules.linked_copies import LinkedCopies
    from modules.linked_copies_routes import create_linked_copies_router
    from modules.route_security import current_identity as _linked_identity   # (lifespan binds current_identity later)
    global linked_copies
    linked_copies = LinkedCopies(DATA_DIR / "linked_copies.db", _linked_send, governance._audit)
    application.include_router(create_linked_copies_router(
        linked_copies, _linked_identity, may_boot=_may_boot_here, boot_here=_boot_here,
        boot_from_link=_boot_from_link, tell=_tell_host_line))
    application.include_router(create_cricket_router(cricket_line, LineHost(
        viewer=_cricket_viewer, may_send=_cricket_may_send, barred=_cricket_barred, name_of=_cricket_name_of,
        people=_people_names, senior=_is_senior, in_charge=_in_charge, on_change=_cricket_changed,
        session_here=_cricket_session_here, on_jeremy=_jeremy_first_look, record_case=_jeremy_case,
        cases=jeremy_cases, person_cases=person_cases, protocols=system_memory,
        consult_alex_dialogue=_jeremy_dialogue_consult),
        roster=cricket_roster, places=ManualMap(Path(__file__).resolve().parent), intake=jeremy_intake,
        door_for=lambda user, role, room: pubworld_doors.room_status(user, role, room),
        investigate=investigation_router.investigate, maintenance=maintenance))
    # Asking to see one memory (the user, 2026-12-13): Jeremy raises it to the person, and only their yes opens it.
    global memory_access
    from modules.memory_access import MemoryAccess
    from modules.memory_access_routes import create_memory_access_router
    memory_access = MemoryAccess(DATA_DIR / "crickets" / "memory_access.db", log=governance._audit)

    async def _account_exists(name: str) -> bool:
        try:
            return bool(await userdb.get_profile_by_username(name))
        except Exception:
            logger.exception("could not look up the account of %s", name)
            return False

    application.include_router(create_memory_access_router(
        memory_access, memory=lambda: universal_memory_system, may_read=memory_routes.may_read,
        jeremy_reader=lambda identity: bool(identity.get("authenticated")) and identity.get("role") == "owner",
        account_exists=_account_exists, intake=jeremy_intake))
    # Production notes (the sticky notes) and the PubCast profile they belong to. Spots come from the studio's own file.
    application.include_router(create_production_notes_router(DATA_DIR, STATIC_DIR / "world" / "note_spots.json"))
    logger.info("[7/12] Governance ready — bans, freeze, consent, waiting room")

    # 7b. PubWorld Hotspot API
    try:
        hotspot_router = create_hotspot_router(DATA_DIR)
        application.include_router(hotspot_router)
        logger.info("[7b] PubWorld hotspot API ready")
    except Exception as exc:
        logger.warning("[7b] PubWorld hotspot API failed: %s", exc)

    # 7c. NEW: Structured Production Logging
    try:
        production_log = init_production_log(DATA_DIR / "logs")
        emit("startup", "boot_start", {"version": "5.5"})
        application.include_router(structured_log_routes.router)
        logger.info("[7c] Structured production logging ready")
    except Exception as exc:
        logger.warning("[7c] Structured logging failed: %s", exc)

    # 7d. NEW: Timeline Automation System
    try:
        timeline_routes.init_timeline_system(DATA_DIR)
        timeline_player = timeline_routes.player
        application.include_router(timeline_routes.router)
        logger.info("[7d] Timeline automation ready")
    except Exception as exc:
        logger.warning("[7d] Timeline system failed: %s", exc)

    # 7e. NEW: Waiting Room / Airlock
    try:
        waiting_room_manager = governance_waiting_room.init_waiting_room(auto_approve=False)
        application.include_router(governance_waiting_room.create_full_host_waiting_room_router(governance))
        logger.info("[7e] Waiting room / airlock ready")
    except Exception as exc:
        logger.warning("[7e] Waiting room failed: %s", exc)

    # 7e2. Chat room system — role-gated rooms + private messaging with request/accept/decline
    if _HAS_CHAT_ROOMS:
        try:
            from modules.route_security import current_identity
            chat_router = create_chat_router(hub, current_identity)
            application.include_router(chat_router)
            install_chat_websocket(application, hub, current_identity)
            logger.info(
                "[7e2] Chat rooms ready — %d rooms, 6 roles, DM bypass: host/security/mod "
                "| /api/chat/rooms  /ws/chat/{room_id}  /api/chat/dm/request",
                len(__import__('modules.chat_rooms', fromlist=['ROOM_REGISTRY']).ROOM_REGISTRY),
            )
        except Exception as exc:
            logger.warning("[7e2] Chat rooms failed: %s", exc)

    # 7f. NEW: Hotspot Trigger System
    try:
        hotspot_manager = hotspot_system.init_hotspot_system(DATA_DIR)
        application.include_router(hotspot_system.router)
        # Register default handlers
        hotspot_manager.register_handler("transition", hotspot_system.default_transition_handler)
        hotspot_manager.register_handler("animation", hotspot_system.default_animation_handler)
        hotspot_manager.register_handler("custom", hotspot_system.default_custom_handler)
        logger.info("[7f] Hotspot system ready — %d rooms", len(hotspot_manager._rooms))
    except Exception as exc:
        logger.warning("[7f] Hotspot system failed: %s", exc)

    # 7g. NEW: Recording Pipeline Routes
    try:
        application.include_router(recording_pipeline_routes.create_recording_pipeline_router(include_marker_route=False))
        logger.info("[7g] Recording pipeline export routes ready")
    except Exception as exc:
        logger.warning("[7g] Recording pipeline routes failed: %s", exc)

    # 7g2. Audio device management + mic routes -- these routers were fully
    # built (correct /api/audio/... and /api/mic/... paths, real device
    # enumeration logic) but never wired into the app with include_router.
    try:
        application.include_router(audio_devices_module.router)
        application.include_router(mic_routes_module.router)
        logger.info("[7g2] Audio device + mic routes ready")
    except Exception as exc:
        logger.warning("[7g2] Audio device + mic routes failed: %s", exc)

    # 7g3. Bubble Stack spatial-awareness routes
    # Recovered and regression-tested in the historical line; the missing piece
    # was registration in the full host. Keep Bubble state owned by its router
    # and expose only its summary provider to Jeremy/RoomConductor.
    if _HAS_BUBBLE_STACK and bubble_routes_module is not None:
        try:
            application.state.bubble_grid_dir = DATA_DIR / "bubble_grids"
            application.state.bubble_recovery = await asyncio.to_thread(
                bubble_routes_module.restore_grids, application.state.bubble_grid_dir)
            application.include_router(bubble_routes_module.router)
            if BubbleJeremyAdapter is not None and hasattr(bubble_routes_module, "get_bubble_summary"):
                bubble_jeremy_adapter = BubbleJeremyAdapter(bubble_routes_module.get_bubble_summary)
                application.state.bubble_jeremy_adapter = bubble_jeremy_adapter
            logger.info("[7g3] Bubble Stack routes ready — /api/bubble-stack")
        except Exception as exc:
            bubble_jeremy_adapter = None
            logger.warning("[7g3] Bubble Stack route registration failed: %s", exc)
    else:
        logger.info("[7g3] Bubble Stack — not available")

    # 7h. Character/story/memory route surface
    try:
        universal_memory_system = UniversalMemorySystem(data_dir=DATA_DIR)
        for character_id in ("pete", "repeat", "sir_purfluous", "jeremy", "default"):
            universal_memory_system.get_or_create_bank(character_id)
        loaded_count = universal_memory_system.load_from_db(DATA_DIR)
        memory_ingestor = MemoryIngestor(
            DATA_DIR,
            memory_system=universal_memory_system,
            alex=alex_core_instance,
            project_id="pubcast",
        )
        memory_routes.set_memory_instance(universal_memory_system)
        personal_ai_memory_api.configure_personal_memory_api(
            data_dir=DATA_DIR,
            memory_system=universal_memory_system,
            ingestor=memory_ingestor,
        )

        class _CharacterProfileAdapter:
            def list_characters(self):
                return character_profiles.list_characters()

            def get_character(self, character_id: str):
                profile = character_profiles.get_character_profile(character_id)
                return profile.__dict__ if profile else None

        class _CharacterEngineAdapter:
            async def speak(self, character_id: str, message: str, context: Optional[Dict[str, Any]] = None):
                # Legacy character endpoint delegates to the canonical BotManager
                # and the same private transcript authority as Foresight.
                # No parallel inference shortcut may bypass profiles/memory.
                from modules.character_service import speak_to_character
                result = await speak_to_character(
                    bot_manager, hub, bot_id=character_id, message=message,
                    user_id=(context or {}).get("user_id", ""),
                    room_id=(context or {}).get("room_id", "studio"),
                )
                return result["reply"]

            def get_character_context(self, character_id: str):
                profile = character_profiles.get_character_profile(character_id)
                return profile.__dict__ if profile else {"character_id": character_id, "known": False}

        class _StoryBibleAdapter:
            def get_overview(self):
                return {
                    "themes": pubcast_story_bible.THEMES,
                    "theme_song_fragment": pubcast_story_bible.THEME_SONG_LYRICS_FRAGMENT,
                }

            def get_characters(self):
                roots = getattr(pubcast_story_bible, "CHARACTER_ROOTS", {})
                return {key: value.__dict__ for key, value in roots.items()}

            def get_beats(self):
                return [dict(beat.__dict__) for beat in pubcast_story_bible.STORY_ARC]

        character_routes.set_character_instances(_CharacterEngineAdapter(), _CharacterProfileAdapter())
        story_routes.set_story_instance(_StoryBibleAdapter())
        application.include_router(memory_routes.router)
        application.include_router(character_routes.router)
        application.include_router(story_routes.router)
        application.include_router(pete_enhanced_routes.router)
        application.include_router(personal_ai_memory_api.router)
        logger.info("[7h] Character/story/memory routes ready; loaded %d persisted memories", loaded_count)
    except Exception as exc:
        logger.warning("[7h] Character/story/memory routes failed: %s", exc)

    # 8. BYOK
    if _HAS_BYOK and BYOKManager is not None:
        try:
            byok_mgr = BYOKManager(DATA_DIR / "byok")
            create_byok_router(application, byok_mgr)
            bot_manager.set_byok_manager(byok_mgr)
            application.state.pubpartner_spine.set_byok_manager(byok_mgr)
            logger.info("[8/12] BYOK ready — user-supplied API keys enabled")
        except Exception as exc:
            logger.warning("[8/12] BYOK failed: %s", exc)
    else:
        logger.info("[8/12] BYOK — not available")

    # 9. ThinkingContext's compatibility handle is attached to RoomConductor in
    # step 15b. This host owns its lifecycle and memory; mount() is for standalone hosts.

    # 10. Ethereal Avatars
    if _HAS_ETHEREAL and EtherealAvatarManager is not None:
        try:
            ethereal_mgr = EtherealAvatarManager(DATA_DIR)
            application.include_router(create_ethereal_router(ethereal_mgr))
            avatar_studio = AvatarStudioBridge(ethereal_mgr, cameras, hub)
            application.include_router(create_avatar_studio_router(avatar_studio))
            logger.info("[10/12] Ethereal Avatars ready — 57 joints, %d colors",
                        len(ethereal_mgr.get_available_colors()))
            logger.info("[10b/12] Avatar Studio bridge ready")
        except Exception as exc:
            logger.warning("[10/12] Ethereal Avatars failed: %s", exc)
    else:
        logger.info("[10/12] Ethereal Avatars — not available")

    # 11. EVO Protocol — Switchblade + VDI + E-Pete
    if _HAS_EVO and EVOOrchestrator is not None:
        try:
            from modules.evo_host import EVOInferenceBackend
            evo_orchestrator = EVOOrchestrator(
                active_character="pete",
                llm_backend=EVOInferenceBackend(inference),
            )
            # Start the owned worker. Render/camera attachments remain explicit;
            # construction alone must not be reported as an active runtime.
            await evo_orchestrator.start(engine_node=None, camera_manager=None)
            # DECISION-2026-12-01-VDI-CHAT (see the chat callback wiring in step 5)
            if _vdichat.enabled():
                evo_orchestrator.attach_chat_input(_vdichat.get_input(), _vdichat.weight())
            application.state.evo_orchestrator = evo_orchestrator
            logger.info("[11/12] EVO worker started; render/camera attachments are not configured")
        except Exception as exc:
            logger.warning("[11/12] EVO Protocol failed: %s", exc)
    else:
        logger.info("[11/12] EVO Protocol — not available")

    # 12. Vault
    if _HAS_VAULT and PubCastVault is not None:
        try:
            vault = PubCastVault(DATA_DIR / "vault")
            application.include_router(create_vault_router(vault))
            logger.info("[12/12] Vault ready — OS-level protection active")
        except Exception as exc:
            logger.warning("[12/12] Vault failed: %s", exc)
    else:
        logger.info("[12/12] Vault — not available")

    logger.info("[12b] Doctor — %s", "ready" if _HAS_DOCTOR else "not available")

    # 12c. Key recovery — vault key backup and passphrase recovery path
    if _HAS_KEY_RECOVERY:
        try:
            key_recovery = KeyRecovery(DATA_DIR / "vault")
            application.state.key_recovery = key_recovery
            logger.info("[12c] Key recovery ready — vault backup path available")
        except Exception as exc:
            logger.warning("[12c] Key recovery failed: %s", exc)

    # — New subsystems boot —

    # PubWorld router — live production state broadcast to map/world clients
    if _HAS_PUBWORLD_ROUTER and _pubworld_router:
        try:
            if configure_pubworld_state_provider is not None:
                configure_pubworld_state_provider(hub.get_production_state)
            application.include_router(_pubworld_router)
            logger.info("[13] PubWorld router ready — /pubworld/ws live broadcast")
        except Exception as exc:
            logger.warning("[13] PubWorld router failed: %s", exc)

    # Surface manager — placeable media screens in rooms
    if _HAS_SURFACES:
        try:
            surface_manager = SurfaceManager(DATA_DIR)
            logger.info("[14] Surface manager ready")
        except Exception as exc:
            logger.warning("[14] Surface manager failed: %s", exc)

    # Conversation orchestrator — multi-agent turn coordination
    if _HAS_ORCHESTRATOR:
        try:
            conv_orchestrator = ConversationOrchestrator()
            logger.info("[15] ConversationOrchestrator ready")
        except Exception as exc:
            logger.warning("[15] ConversationOrchestrator failed: %s", exc)

    # 15b. Room conductor — Jeremy Cricket conversation orchestra (memory, whisper, conduct)
    if _HAS_ROOM_CONDUCTOR:
        try:
            _room_conductor = await create_room_conductor(
                memory_system    = universal_memory_system,
                bot_manager      = bot_manager,
                hub              = hub,
                # Free local models only (Ollama). A character on a provider that bills is never called by the
                # conductor; see FreeLocalAdapters in modules/room_conductor.py (2026-12-14).
                adapter_registry = FreeLocalAdapters(bot_manager),
                cricket_keeper   = cricket_keeper,
                system_memory    = system_memory,
                case_memory      = jeremy_cases,
            )
            if _HAS_BUBBLE_STACK and bubble_routes_module is not None and hasattr(bubble_routes_module, "get_bubble_summary"):
                _room_conductor.set_bubble_summary_provider(bubble_routes_module.get_bubble_summary)
            application.state.room_conductor = _room_conductor
            if _HAS_THINKING_CONTEXT and tc_attach_conductor is not None:
                tc_attach_conductor(application, _room_conductor)
            for room in sorted({room for cfg in bot_manager.list_configs() for room in cfg.rooms}):
                await _room_conductor.watch_room(room)
            logger.info("[15b] RoomConductor (Jeremy Cricket) ready — conducting conversations")
        except Exception as exc:
            logger.warning("[15b] RoomConductor failed: %s", exc)

    # Voxel stack — asset manager + LLM generator + studio integration
    if _HAS_VOXEL:
        try:
            voxel_library_path = _ensure_default_voxel_asset_library(DATA_DIR)
            voxel_asset_manager = VoxelAssetManager(library_path=voxel_library_path)
            logger.info("[16] Voxel asset manager ready — %d assets catalogued",
                        len(voxel_asset_manager.get_all_assets()))
        except Exception as exc:
            logger.warning("[16] Voxel stack failed: %s", exc)

    # Twin-engine connection — V3 Windows SHM -> TCP -> filesystem fallback
    if _HAS_BRIDGE:
        try:
            voxel_bridge = VoxelBridge(DATA_DIR)
            if voxel_asset_manager is not None and hasattr(voxel_asset_manager, "config"):
                voxel_asset_manager.config["bridge"] = voxel_bridge
            bridge_status = (
                voxel_bridge.status()
                if hasattr(voxel_bridge, "status") and callable(voxel_bridge.status)
                else getattr(voxel_bridge, "status", "available")
            )
            # Do not connect here. PeteEnhanced activates the shared bridge when
            # available; TwinEngineService connects it otherwise. This prevents
            # three independent connect() calls against one transport.
            logger.info("[17] Voxel bridge constructed — activation deferred to runtime owner (%s)", bridge_status)
        except Exception as exc:
            logger.warning("[17] Voxel bridge not connected (renderer not running): %s", exc)

    # e-PETE — internal twin-engine diagnostics/orchestration.
    # Historical Horizon wiring placed this *after* the real VoxelBridge exists.
    # motion_system is intentionally empty here: PeteEnhanced currently stores the
    # reference for compatibility but does not consume it. Do not replace this with
    # a fake motion runtime just to make the constructor look complete.
    if _HAS_PETE_ENHANCED and PeteEnhanced is not None and voxel_bridge is not None:
        try:
            candidate_pete = PeteEnhanced(
                hub=hub,
                bridge=voxel_bridge,
                motion_system={},
                data_dir=DATA_DIR,
                owns_bridge=False,
            )
            candidate_pete.to_jeremy = _e_pete_to_jeremy
            # This read-only receipt check does not assign episode identity.
            candidate_pete.incident_history_exists = lambda source: jeremy_intake.has_incident_source(source)
            # The camera runtime owns the renderer process; e-PETE connects to it and asks it to restart.
            candidate_pete.renderer_owner = getattr(application.state, "rust_camera_runtime", None)
            pete_ready = await candidate_pete.initialize_twin_engine_system()
            if pete_ready:
                pete_enhanced = candidate_pete
                pete_enhanced_routes.set_pete_enhanced_instance(pete_enhanced)
                application.state.pete_enhanced = pete_enhanced
                logger.info(
                    "[17a] e-PETE diagnostics active — mode=%s activation=%s",
                    pete_enhanced.get_runtime_component_status().get("runtime_mode"),
                    pete_enhanced.get_runtime_component_status().get("runtime_activation"),
                )
            else:
                pete_enhanced = None
                application.state.pete_enhanced = None
                logger.warning("[17a] e-PETE diagnostics unavailable — bridge/runtime activation failed")
        except Exception as exc:
            pete_enhanced = None
            application.state.pete_enhanced = None
            logger.warning("[17a] e-PETE guarded initialization failed: %s", exc)
    else:
        application.state.pete_enhanced = None
        logger.info("[17a] e-PETE — not available or bridge missing")

    # Twin engine service — proper mount with camera state + /api/twin/* routes
    if _HAS_TWIN_ENGINE:
        try:
            _twin = await mount_twin_engine(app, bridge=voxel_bridge, camera_manager=cameras)
            install_twin_engine_routes(app)
            logger.info(
                "[17b] Twin engine service mounted — mode=%s  /api/twin/status ready",
                _twin.mode.value,
            )
        except Exception as exc:
            logger.warning("[17b] Twin engine service failed to mount: %s", exc)

    # Camera boxer — tiered resource donation, driven by real bridge stress
    if _HAS_CAMERA_BOXER:
        try:
            _boxer = CameraBoxer(bridge=voxel_bridge)
            _boxer.start()
            install_camera_boxer_routes(app, _boxer)
            app.state.camera_boxer = _boxer
            logger.info(
                "[17c] Camera boxer ready — "
                "T1≥65%% T2≥80%% T3≥92%% | audio always protected | /api/boxer/status"
            )
        except Exception as exc:
            logger.warning("[17c] Camera boxer failed to start: %s", exc)

    # Local speech assets are explicit installs; configured does not mean loaded.
    if _HAS_STT:
        try:
            stt_engine = STTEngine(
                model_size   = os.getenv("PUBCAST_STT_MODEL", "tiny.en"),
                device       = os.getenv("PUBCAST_STT_DEVICE", "auto"),
                compute_type = os.getenv("PUBCAST_STT_COMPUTE", "auto"),
                data_dir     = DATA_DIR,
            )
            app.state.stt_engine = stt_engine
            logger.info(
                "[17d] STT configured — Whisper %s on %s; availability at /api/stt/status",
                stt_engine.model_size, stt_engine.device,
            )
        except Exception as exc:
            logger.warning("[17d] STT engine failed: %s", exc)

    # Local neural/system voice provider; no automatic download or GPU load.
    if _HAS_TTS_ENGINE:
        try:
            tts_engine = TTSEngine(data_dir=DATA_DIR)
            app.state.tts_engine = tts_engine
            voices = tts_engine.list_voices()
            logger.info(
                "[17e] TTS configured — %d local voice choice(s); availability at /api/tts/status",
                len(voices),
            )
            if voices:
                logger.info("[17e] Character voices: %s", list(voices.keys()))
        except Exception as exc:
            logger.warning("[17e] TTS engine failed: %s", exc)

    # Studio control — Iron Core preflight, audio matrix, dead man's switch
    if _HAS_STUDIO_CONTROL:
        try:
            # Prefer the real internal e-PETE orchestrator when available.
            # StudioControl's Pete hooks are advisory and remain safe with the
            # local shim if e-PETE could not activate.
            studio_pete = pete_enhanced if pete_enhanced is not None else _StudioPeteShim()
            studio_control = StudioControl(hub=hub, pete=studio_pete, data_dir=DATA_DIR)
            if _HAS_VOXEL and voxel_asset_manager is not None:
                try:
                    voxel_studio = VoxelStudioIntegration(
                        asset_manager=voxel_asset_manager,
                        studio_control=studio_control,
                        pete=pete_enhanced,
                        stage_director=rust_stage,
                    )
                    voxel_hooks_active = await voxel_studio.register_preflight_hooks()
                    if voxel_hooks_active:
                        logger.info("[18a] Native voxel preflight and Scene-on-Roll active")
                    else:
                        logger.info("[18a] Voxel manager present; native preflight and Scene-on-Roll inactive")
                except Exception as exc:
                    logger.warning("[18a] Voxel studio integration failed: %s", exc)
            studio_ws_handler = StudioWebSocketHandler(
                studio_control=studio_control,
            )
            logger.info("[18] Studio Control ready — preflight + audio matrix active")
        except Exception as exc:
            logger.warning("[18] Studio Control failed: %s", exc)

    # Unity bridge — Unity — PubCast hub WebSocket
    if _HAS_UNITY_BRIDGE:
        try:
            unity_bridge = UnityBridge(hub=hub)
            logger.info("[19] Unity bridge ready — /unity/ws")
        except Exception as exc:
            logger.warning("[19] Unity bridge failed: %s", exc)

    # MoCap integration — live motion capture streaming
    if _HAS_MOCAP:
        try:
            mocap = MocapIntegration(hub=hub, pete=pete_enhanced)
            logger.info("[20] MoCap transport ready — Hub broadcast active; optional avatar/render/record hooks report their own capability state")
        except Exception as exc:
            logger.warning("[20] MoCap integration failed: %s", exc)

    elapsed = time.time() - t0
    logger.info("— PubCast AI v5.5 ready in %.1fs —", elapsed)
    logger.info("    http://%s:%d/",                                       settings.host, settings.port)
    logger.info("    Stage:         /static/stage.html")
    logger.info("    Panoramic:     /static/stage_panoramic.html")
    logger.info("    Control Room:  /static/control_room.html")
    logger.info("    Studio Ctrl:   /studio-control")
    logger.info("    World:         /static/world.html")
    logger.info("    PubWorld Stage:/pubworld-stage")
    logger.info("    Builder:       /builder")
    logger.info("    Map:           /static/map.html")
    logger.info("    Dressing:      /dressing")
    logger.info("    Launch:        /launch")
    logger.info("    Bar:           /bar")
    logger.info("    Gallery:       /gallery")
    logger.info("    Analytics:     /analytics")
    logger.info("    Health:        /health")
    logger.info("    Doctor:        /static/doctor.html  |  /api/doctor")
    logger.info("    Lighting Lab:  /static/pubcast_lighting_explorer.html")
    logger.info("    Voxel API:     /api/voxel/assets  |  /api/voxel/generate")
    logger.info("    Studio API:    /api/studio/status  |  /api/studio/preflight")
    logger.info("    Unity WS:      /unity/ws/{client_id}")
    logger.info("    Studio WS:     /studio/ws")

    # — NEW: Wire event handlers —
    
    # Timeline event handlers
    if timeline_player:
        try:
            # Camera switches
            async def handle_timeline_camera(params):
                requested = params.get('to') or params.get('cam') or 'wide_shot'
                to_cam = {'wide': 'wide_shot', 'medium': 'medium_shot', 'close': 'close_up'}.get(requested, requested)
                transition = params.get('transition', 'cut')
                if not cameras or not cameras.set_program_source(to_cam):
                    raise ValueError(f"Unavailable timeline camera: {to_cam}")
                if production_log:
                    emit("timeline", "camera_switch", {"to": to_cam, "transition": transition})

            # Lighting changes
            async def handle_timeline_lighting(params):
                preset = params.get('preset')
                if lighting_engine and preset:
                    # Use correct method: set_preset
                    lighting_engine.set_preset(preset)
                    if hub is not None:
                        await hub.broadcast_system_event({"type": "lighting_preset",
                            "payload": {"preset": preset, "layer": None, "transition": 0.0}})
                if production_log:
                    emit("timeline", "lighting_change", {"preset": preset})
            
            # Bot chat
            async def handle_timeline_chat(params):
                user = params.get('user', '')
                text = params.get('text', '')
                room = params.get('room', 'studio')  # Default room for timeline events
                if hub and user and text:
                    # Use correct Hub method: post_chat_message(room, user_id, text)
                    await hub.post_chat_message(room, user, text)
                if production_log:
                    emit("timeline", "bot_chat", {"user": user, "room": room})
            
            # Recording control. The timeline owns exactly one take at a time and only ever
            # stops that take, so an operator's own session is never touched by a stop cue.
            timeline_take = None

            async def handle_timeline_record(params):
                nonlocal timeline_take
                action = params.get("action")
                if action == "start":
                    if timeline_take and recording.get_session(timeline_take).state.value in {"active", "paused", "countdown"}:
                        raise ValueError("Timeline already has an active recording")
                    program = cameras.get_program_source()
                    session = recording.start_session(
                        session_id=None,
                        sources=params.get("sources", [program.source_id] if program else []),
                        profile_id=params.get("profile_id", "broadcast_mp4"),
                        operator="timeline_automation", preset=params.get("preset"),
                        countdown_seconds=0,
                    )
                    timeline_take = session.session_id
                    try:
                        paths = await production_router.begin_take(session)
                        if len(paths) != len(session.sources):
                            raise RuntimeError("Timeline could not start every requested encoder")
                    except BaseException:
                        try:
                            await production_router.end_take(timeline_take)
                        except Exception:
                            logger.exception("Timeline take %s could not be closed after a failed start", timeline_take)
                        raise
                elif action == "stop":
                    if not timeline_take:
                        raise ValueError("Timeline has no recording to stop")
                    _session, artifacts, warnings = await production_router.end_take(timeline_take)
                    if warnings:
                        raise RuntimeError("Timeline recording has capture problems: " + "; ".join(warnings))
                    if not artifacts:
                        raise RuntimeError("Timeline recording produced no media")
                else:
                    raise ValueError("Unknown timeline recording action")
                if production_log:
                    emit("timeline", "recording_" + action, {"session_id": timeline_take})

            register_timeline_handler(EventType.CAMERA, handle_timeline_camera)
            register_timeline_handler(EventType.LIGHTING, handle_timeline_lighting)
            register_timeline_handler(EventType.CHAT, handle_timeline_chat)
            register_timeline_handler(EventType.RECORD, handle_timeline_record)
            
            logger.info("[INIT] Timeline event handlers registered")
        except Exception as exc:
            logger.warning("[INIT] Timeline handler registration failed: %s", exc)
    
    # Hotspot event handlers
    if hotspot_manager and hub:
        try:
            # Override default transition handler with hub broadcast
            async def handle_hotspot_transition(action, user_id, hotspot_id, room):
                destination = action.get("destination", "unknown")
                spawn_point = action.get("spawnPoint", "default")
                
                await hub.broadcast_system_event({
                    "type": "transition",
                    "user_id": user_id,
                    "from_room": room,
                    "to_room": destination,
                    "spawn_point": spawn_point,
                })
                
                if production_log:
                    emit("hotspots", "transition", {
                        "user_id": user_id,
                        "from": room,
                        "to": destination,
                    })
                
                return {"transitioned": True, "destination": destination}
            
            hotspot_manager.register_handler("transition", handle_hotspot_transition)
            logger.info("[INIT] Hotspot event handlers registered")
        except Exception as exc:
            logger.warning("[INIT] Hotspot handler registration failed: %s", exc)
    
    # Camera switch logging
    if cameras and production_log:
        try:
            original_set_program = cameras.set_program_source
            def logged_set_program(source_id: str, **how) -> bool:
                from_cam = cameras.get_program_source()
                result = original_set_program(source_id, **how)
                emit("cameras", "switch", {"from": from_cam.source_id if from_cam else "unknown", "to": source_id})
                return result
            cameras.set_program_source = logged_set_program
            logger.info("[INIT] Camera logging enabled")
        except Exception as exc:
            logger.warning("[INIT] Camera logging failed: %s", exc)
    
    if production_log:
        emit("startup", "boot_complete", {"duration_ms": int((time.time() - t0) * 1000)})

    # — Test/introspection aliases —
    # The startup test suite (tests/test_01_startup.py through test_06_regression.py)
    # checks service readiness via short module-level aliases and via
    # application.state, rather than the full internal names above. Expose
    # both so that contract holds without renaming the internal globals
    # everything else in this file already depends on.
    global bot_mgr, cam, rec, room_mgr, studio_ctrl, voxel_asset_mgr, unity_bridge_mgr
    global performer_mgr
    bot_mgr = bot_manager
    cam = cameras
    rec = recording
    room_mgr = room_manager
    studio_ctrl = studio_control
    voxel_asset_mgr = voxel_asset_manager
    unity_bridge_mgr = unity_bridge
    performer_mgr = performer_manager
    application.state.hub = hub
    application.state.data_dir = DATA_DIR
    application.state._pubcast_lifespan_users = 1

    async with _jeremy_intake_recovery(jeremy_cases, jeremy_intake, application.state.cricket_maintenance):
        yield
    application.state._pubcast_lifespan_users = 0

    # — Shutdown —
    logger.info("— PubCast AI shutting down —")
    if auto_security is not None:
        await auto_security.stop()
    if cadet_corps is not None:
        await cadet_corps.stop_all()
    if cadet_awareness is not None:
        await cadet_awareness.stop()
    camera_cadet = getattr(application.state, "camera_cadet", None)
    if camera_cadet is not None:
        await camera_cadet.stop()
    if timeline_player is not None:
        await timeline_player.stop()
    if mocap is not None:
        await mocap.stop_stream()
    await _close_studio_webcam_at_shutdown(application)
    await _finish_recordings_at_shutdown(application)
    _peq_watcher = getattr(application.state, "peq_observer", None)
    if _peq_watcher is not None:
        await _peq_watcher.stop()
    for _speech in (stt_engine, tts_engine):
        if _speech is not None:
            await _speech.close()
    _camera_broadcast = getattr(application.state, "camera_broadcast", None)
    if _camera_broadcast is not None:
        await _camera_broadcast.stop()
    # Stop only processes started through this authenticated host boundary.
    _stop_shells = getattr(application.state, "foresight_stop_sessions", None)
    if callable(_stop_shells):
        await _stop_shells()
    if choreo_controller and hasattr(choreo_controller, "stop"):
        try:
            await choreo_controller.stop()
        except Exception:
            pass
    if evo_orchestrator and hasattr(evo_orchestrator, "stop"):
        try:
            await evo_orchestrator.stop()
        except Exception:
            pass
    await application.state.pubpartner_local_ollama.stop()
    await application.state.pubpartner_connector.stop()
    # Save Alex's vessel state before the rest of the host closes. Never raises.
    stop_memory(application.state.pubpartner_vessel, DATA_DIR)
    if getattr(application.state.pubpartner_spine, "docking_node", None) is not None:
        application.state.pubpartner_spine.docking_node.close()
    if pete_enhanced and hasattr(pete_enhanced, "shutdown_twin_engine_system"):
        try:
            await pete_enhanced.shutdown_twin_engine_system()
        except Exception:
            logger.debug("e-PETE shutdown failed", exc_info=True)
    # The performer link goes before the renderer it talks to: end its background connect or
    # reconnect first, so nothing is left retrying against a renderer that is being stopped.
    await _stop_performer_link(application)
    rust_camera_runtime = getattr(application.state, "rust_camera_runtime", None)
    camera_pool = getattr(application.state, "camera_pool", None)
    if camera_pool is not None:
        camera_pool.close()
    if rust_camera_runtime is not None:
        try:
            await rust_camera_runtime.stop()
        except Exception:
            logger.debug("RustCameraRuntime shutdown failed", exc_info=True)
    twin_engine_runtime = getattr(application.state, "twin_engine", None)
    if twin_engine_runtime is not None and hasattr(twin_engine_runtime, "shutdown"):
        try:
            await twin_engine_runtime.shutdown()
        except Exception:
            logger.debug("TwinEngineService shutdown failed", exc_info=True)
    if vault and hasattr(vault, "shutdown"):
        vault.shutdown()
    if _room_conductor and hasattr(_room_conductor, "shutdown"):
        try:
            await _room_conductor.shutdown()
        except Exception:
            logger.debug("RoomConductor shutdown failed", exc_info=True)
    if system_memory and hasattr(system_memory, "close"):
        try:
            await system_memory.close()
        except Exception:
            logger.debug("SystemMemory shutdown failed", exc_info=True)
    if bot_manager is not None:
        await bot_manager.shutdown()
    if cricket_keeper and hasattr(cricket_keeper, "close_all"):
        await cricket_keeper.close_all()
    if blackbox_witness is not None:
        await blackbox_witness.stop_chat_replay()
        blackbox_witness.close()
    # Last: let the data folder go only after every writer above has stopped.
    application.state.data_folder_lock.release()
    logger.info("— PubCast AI stopped —")


# —
# Application
# —

app = FastAPI(
    title="PubCast AI",
    version="5.5.0",
    description="Collaborative AI-Infused Virtual Production — Rear View Foresight LLC",
    lifespan=lifespan,
)


@app.exception_handler(BanRefused)
async def _ban_refused(_request: Request, exc: BanRefused):
    return JSONResponse({"detail": str(exc)}, status_code=403)

_cors_origins, _cors_credentials = _resolve_cors_origins()
# Safety net for two kinds of caller mistake that no route should turn into a server error: a number too big for the
# database or the machine (OverflowError) and a name too long for the file system. Routes still validate their own
# inputs; this only keeps a missed one from answering 500.
@app.exception_handler(OverflowError)
async def _number_out_of_range(request: Request, exc: OverflowError):
    return JSONResponse({"detail": "A number in the request is out of range"}, status_code=400)


@app.exception_handler(OSError)
async def _os_error_for_the_caller(request: Request, exc: OSError):
    import errno
    if getattr(exc, "errno", None) == errno.ENAMETOOLONG:
        return JSONResponse({"detail": "A name in the request is too long"}, status_code=400)
    raise exc


app.add_middleware(CORSMiddleware,
    allow_origins=_cors_origins, allow_credentials=_cors_credentials,
    allow_methods=["*"], allow_headers=["*"])
app.add_middleware(SlateOverlayMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(BodySizeLimitMiddleware)
from modules.unicode_guard import UnicodeGuardMiddleware  # noqa: E402
app.add_middleware(UnicodeGuardMiddleware)
from modules.control_plane_guard import ControlPlaneGuardMiddleware  # noqa: E402
app.add_middleware(ControlPlaneGuardMiddleware)
from modules.guest_session_guard import GuestSessionGuardMiddleware  # noqa: E402
app.add_middleware(GuestSessionGuardMiddleware)
from modules.request_address import AddressMiddleware  # noqa: E402
app.add_middleware(AddressMiddleware)   # outermost: every security-log entry knows the address it came from
app.mount("/2i-assets", StaticFiles(directory=str(Path(__file__).resolve().parent / "2i" / "2i-assets")), name="writers-room-assets")

if STATIC_DIR.exists() and any(STATIC_DIR.iterdir()):
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
# ASSETS_DIR is created at startup. Mount it even when initially empty, or a
# newly uploaded VTR clip cannot be played until the next server restart.
app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

# Conversation Ownership is a separate transcript/archive authority. It is
# intentionally mounted outside the 2i manuscript and PubPartner memory seams.
from modules.conversation_routes import create_conversation_router
app.include_router(create_conversation_router(DATA_DIR, lambda: hub, lambda: getattr(app.state, "pubpartner_spine", None)))

# Foresight is the unified same-origin entry point for characters and distinct
# optional 2i utilities. It calls the authoritative managers; no copies.
from modules.foresight_gateway import create_foresight_gateway
app.include_router(create_foresight_gateway(lambda: bot_manager, lambda: hub))
# The authenticated local formats, workspace, and host tooling all belong to
# this Reach/Foresight process. They are not independent servers.
from modules.foresight_file_formats import create_file_format_router
from modules.foresight_workspace import create_workspace_router
from modules.foresight_host_tools import create_host_tools_router
app.include_router(create_file_format_router())
app.include_router(create_workspace_router(DATA_DIR))
_foresight_host_tools = create_host_tools_router(DATA_DIR)
app.include_router(_foresight_host_tools)

# Imported avatars: any GLB/glTF/OBJ/FBX, converted in the browser, stored as a
# canonical-height GLB. The server re-measures every upload (modules/avatar_imports.py).
from modules.avatar_imports import create_avatar_import_router  # noqa: E402
_avatar_imports = create_avatar_import_router(DATA_DIR)
app.include_router(_avatar_imports)
# A picture in, an editable rigged avatar out (modules/avatar_likeness/routes.py). Needs requirements-avatar.txt; without it the
# routes answer 503 with the install line and the rest of the host is unaffected. Nothing is downloaded at startup.
from modules.avatar_likeness.routes import create_avatar_likeness_router  # noqa: E402
app.include_router(create_avatar_likeness_router(DATA_DIR, _avatar_imports.store))
# Bella Faux Pas Studio progress (room, spot, who you walk as, your avatars, size tuning), per owner on this host.
from modules.studio_progress import create_studio_progress_router  # noqa: E402
app.include_router(create_studio_progress_router(DATA_DIR))
# Liar's Dice at the Vortex Bar booth: server-side game, one per signed-in person (modules/liars_dice.py).
from modules.liars_dice_api import create_liars_dice_router  # noqa: E402
app.include_router(create_liars_dice_router(DATA_DIR))
from modules.keymap_store import create_keymap_router  # noqa: E402
app.include_router(create_keymap_router(DATA_DIR))          # per-person key assignments (static/keymap.js)
from modules.camera_moves import create_camera_moves_router  # noqa: E402
app.include_router(create_camera_moves_router(DATA_DIR))    # saved, repeatable camera moves (static/camera_rig.js)
from modules.counter_layout import create_counter_layout_router  # noqa: E402
app.include_router(create_counter_layout_router(DATA_DIR))
# New PubPartner cartridges (pubpartner/cartridge.py init_cartridge), each registered as a friend; never the Alex vessel.
from modules.pubpartner_cartridges import create_pubpartner_cartridge_router  # noqa: E402
app.include_router(create_pubpartner_cartridge_router(DATA_DIR))
app.state.foresight_stop_sessions = _foresight_host_tools.stop_owned_sessions



# —
# Routes
# —

@app.get("/")
async def root():
    for candidate in [STATIC_DIR / "index.html", STATIC_DIR / "waiting_room.html"]:
        if candidate.exists():
            return FileResponse(candidate)
    return {"message": "PubCast AI v5.5", "health": "/health", "doctor": "/api/doctor"}


@app.get("/airlock")
async def serve_airlock():
    """Serve the waiting room / airlock UI."""
    airlock_path = STATIC_DIR / "waiting_room.html"
    if airlock_path.exists():
        return FileResponse(airlock_path)
    return {"error": "Airlock UI not found", "expected": str(airlock_path)}


@app.get("/health")
async def health():
    local_model_service = getattr(app.state, "local_model_service", None)
    return {
        "status": "ok", "version": "5.5.0",
        "systems": {
            "hub":                hub is not None,
            "rooms":              len(room_manager.list_rooms()) if room_manager else 0,
            "bots":               len(bot_manager.list_configs()) if bot_manager else 0,
            "inference":          inference.status() if inference else None,
            "local_model":        local_model_service.snapshot() if local_model_service else None,
            "cameras":            len(cameras.list_sources()) if cameras else 0,
            "recording_profiles": len(recording.list_profiles()) if recording else 0,
            "governance":         governance is not None,
            "performance":        performance_manager is not None,
            "choreography":       choreo_controller is not None,
            "lighting":           lighting_engine is not None,
            "cricket":            cricket_keeper is not None,
            "byok":               byok_mgr is not None,
            "thinking_context":   _HAS_THINKING_CONTEXT,
            "ethereal":           _HAS_ETHEREAL and ethereal_mgr is not None,
            "evo":                _HAS_EVO and evo_orchestrator is not None,
            "vault":              _HAS_VAULT and vault is not None,
            "doctor":             _HAS_DOCTOR,
            # New subsystems
            "pubworld_router":    _HAS_PUBWORLD_ROUTER,
            "surfaces":           surface_manager is not None,
            "voxel":              voxel_asset_manager is not None,
            "voxel_bridge":       voxel_bridge is not None,
            "studio_control":     studio_control is not None,
            "unity_bridge":       unity_bridge is not None,
            "mocap":              mocap is not None,
            "orchestrator":       conv_orchestrator is not None,
            "room_conductor":     getattr(app.state, "room_conductor", None) is not None,
            "chat_rooms":         _HAS_CHAT_ROOMS,
            "recording":          recording is not None,
            "stt":                bool(stt_engine and stt_engine.status()["available"]),
            "tts":                bool(tts_engine and tts_engine.status()["available"]),
            # NEW: v5.5 Integration systems
            "production_log":     production_log is not None,
            "timeline":           timeline_player is not None,
            "waiting_room":       waiting_room_manager is not None,
            "hotspot_system":     hotspot_manager is not None,
        },
    }


@app.get("/api/state/production")
async def get_production_state():
    return hub.get_production_state() if hub else {}


@app.post("/api/state/production")
async def update_production_state(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if not hub:
        raise HTTPException(503, "Hub not initialized")
    body = await _json_dict(request)
    from pydantic import ValidationError
    try:
        updated = hub.update_production_state(body)
    except ValidationError:
        raise HTTPException(422, "Invalid production state fields")
    await hub.broadcast_system_event({"type": "production_state", "payload": updated})
    # Also push to PubWorld map clients
    if _HAS_PUBWORLD_ROUTER and push_production_state_to_pubworld:
        await push_production_state_to_pubworld(updated)
    return updated


@app.get("/api/production/crew")
async def get_production_crew(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """The crew desk (modules/response_execution_layer.py via modules/bots.py): the live or
    rehearsal session, its disclaimer, strikes per participant and signals sent to the director."""
    desk = getattr(bot_manager, "crew_desk", None) if bot_manager else None
    if desk is None:
        return {"active": False, "available": False}
    return {"available": True, **desk.status()}


@app.get("/api/state/user")
async def get_user_state(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """Return persisted display name / avatar colour for the requesting client."""
    client_id = bound_actor(request=request, identity=identity, explicit_value=request.headers.get("X-Client-Id"), field_name="X-Client-Id", allow_privileged_override=False)
    user_file  = DATA_DIR / "users" / f"{storage_key(client_id)}.json"
    if user_file.exists():
        try:
            payload = read_json(user_file)
            if alex_little_one_enabled():
                from modules.alex_little_one.care_profile import normalize_care_profile
                payload["care_profile"] = normalize_care_profile(payload.get("care_profile"))
            else:
                payload.pop("care_profile", None)
            return payload
        except Exception as exc:
            logger.warning("user state read failed for %s: %s", client_id, exc)
    payload = {"user_id": client_id, "display_name": "", "avatar_color": "#00e0ff", "badge": ""}
    if alex_little_one_enabled():
        from modules.alex_little_one.care_profile import DEFAULT_CARE_PROFILE
        payload["care_profile"] = dict(DEFAULT_CARE_PROFILE)
    return payload


@app.post("/api/state/user")
async def set_user_state(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """Persist display name / avatar colour for the requesting client."""
    body       = await _json_dict(request)
    client_id  = bound_actor(request=request, identity=identity, explicit_value=request.headers.get("X-Client-Id"), field_name="X-Client-Id", allow_privileged_override=False)
    user_file  = DATA_DIR / "users" / f"{storage_key(client_id)}.json"
    existing = read_json(user_file) if user_file.exists() else {}
    payload = dict(existing)
    payload.update({
        "user_id":      client_id,
        "display_name": str(body.get("display_name", payload.get("display_name", "")))[:64],
        "avatar_color": str(body.get("avatar_color", payload.get("avatar_color", "#00e0ff")))[:20],
        "badge":        str(body.get("badge", payload.get("badge", "")))[:32],
    })
    if alex_little_one_enabled():
        from modules.alex_little_one.care_profile import normalize_care_profile
        if "care_profile" in body:
            payload["care_profile"] = normalize_care_profile(body.get("care_profile"), payload.get("care_profile"))
        else:
            payload["care_profile"] = normalize_care_profile(payload.get("care_profile"))
    write_json(user_file, payload)
    if hub:
        await hub.broadcast_presence_update(client_id, payload["display_name"])
    response_payload = dict(payload)
    if not alex_little_one_enabled():
        response_payload.pop("care_profile", None)
    return {"ok": True, **response_payload}


@app.post("/api/upload")
async def upload_file(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Bounded host upload with an atomic, non-overwriting final publication.

    A replay is public media: it is not put under /assets until the completed
    bytes have passed validation. Staging remains outside the mounted asset root.
    """
    import os
    import tempfile

    MAX_FILE_BYTES = 5 * 1024 * 1024
    # Reject declared oversized requests before multipart parsing/spooling.
    # Transfer-encoded requests still need an upstream request-body limit.
    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            content_length = int(declared)
        except ValueError:
            raise HTTPException(400, "Invalid Content-Length")
        if content_length < 0 or content_length > MAX_FILE_BYTES + 256 * 1024:
            raise HTTPException(413, "Upload exceeds the 5 MB limit")

    form = None
    temporary = None
    try:
        form = await request.form(max_files=1, max_fields=1)
        upload = form.get("file")
        target = str(form.get("target", "")).strip()
        if not upload or not hasattr(upload, "filename") or not hasattr(upload, "read"):
            raise HTTPException(400, "No file provided")
        if target not in {"", "vod"}:
            raise HTTPException(400, "Unknown upload destination")
        safe_name = sanitize_filename(upload.filename or "upload") or "upload"
        if safe_name in {".", ".."}:
            raise HTTPException(400, "Invalid filename")
        extension = Path(safe_name).suffix.lower()
        if target == "vod" and extension not in {".mp4", ".webm", ".ogv"}:
            raise HTTPException(400, "Replay uploads must be MP4, WebM or Ogg video")

        dest_dir = ASSETS_DIR / "vod" if target == "vod" else DATA_DIR / "imports"
        dest_dir.mkdir(parents=True, exist_ok=True)
        # This sibling directory is not exposed by the /assets StaticFiles mount.
        # Use the same filesystem so os.link can atomically publish validated bytes.
        staging_dir = ASSETS_DIR.parent if target == "vod" else DATA_DIR
        fd, temporary_name = tempfile.mkstemp(prefix=".pubcast-upload-", dir=staging_dir)
        temporary = Path(temporary_name)
        size = 0
        with os.fdopen(fd, "wb") as out:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_FILE_BYTES:
                    raise HTTPException(413, "Upload exceeds the 5 MB limit")
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())

        if not size:
            raise HTTPException(400, "Cannot upload an empty file")
        # Automatic security quarantines a file that runs when opened (the user, 2026-12-13: "Quarantine a suspicious
        # file"). It goes to DATA_DIR/quarantine, not imports, until a person lets it through with one press. The
        # owner's own uploads are not held ("never ... acting against the owner").
        quarantined = ""
        if target == "" and security_holds is not None and identity.get("role") != "owner":
            from modules.security_holds import suspicious_file
            with temporary.open("rb") as head:
                quarantined = suspicious_file(safe_name, head.read(8))
            if quarantined:
                dest_dir = DATA_DIR / "quarantine"
                dest_dir.mkdir(parents=True, exist_ok=True)
        if target == "vod":
            import shutil
            import subprocess
            from starlette.concurrency import run_in_threadpool

            with temporary.open("rb") as media:
                magic = media.read(12)
            is_mp4 = extension == ".mp4" and len(magic) >= 8 and magic[4:8] == b"ftyp"
            is_webm = extension == ".webm" and magic.startswith(bytes.fromhex("1a45dfa3"))
            is_ogg = extension == ".ogv" and magic.startswith(b"OggS")
            if not (is_mp4 or is_webm or is_ogg):
                raise HTTPException(400, "Replay file content does not match its video format")
            probe = shutil.which("ffprobe")
            if not probe:
                raise HTTPException(503, "Replay validation requires FFprobe on this host")
            try:
                inspected = await run_in_threadpool(
                    subprocess.run,
                    [probe, "-v", "error", "-protocol_whitelist", "file,pipe",
                     "-select_streams", "v:0",
                     "-show_entries", "stream=codec_type,width,height:format=format_name",
                     "-of", "json", str(temporary)],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    timeout=10, check=False,
                )
            except subprocess.TimeoutExpired:
                raise HTTPException(422, "Replay video inspection timed out")
            except OSError:
                raise HTTPException(503, "Replay video inspection could not run")
            if inspected.returncode:
                raise HTTPException(422, "Replay video container is not readable")
            try:
                inspected_data = json.loads(inspected.stdout)
                streams = inspected_data.get("streams", [])
                formats = set(str(inspected_data["format"]["format_name"]).split(","))
                is_video = bool(streams and streams[0].get("codec_type") == "video"
                                and int(streams[0].get("width") or 0) > 0
                                and int(streams[0].get("height") or 0) > 0)
                format_ok = bool(formats.intersection(
                    {".mp4": {"mov", "mp4"}, ".webm": {"matroska", "webm"},
                     ".ogv": {"ogg"}}[extension]))
            except (TypeError, ValueError, KeyError, IndexError):
                raise HTTPException(422, "Replay video inspection returned invalid metadata")
            if not is_video or not format_ok:
                raise HTTPException(422, "Replay must contain a supported video track")

        # A link publishes the already complete file atomically, without
        # overwriting any other upload if two names collide between checks.
        for attempt in range(1000):
            dest_path = unique_child_path(dest_dir, safe_name)
            try:
                os.link(temporary, dest_path)
                break
            except FileExistsError:
                continue
            except OSError:
                raise HTTPException(503, "Storage does not support safe atomic upload publishing")
        else:
            raise HTTPException(409, "No unique upload filename could be allocated")

        logger.info("Upload received: %s — %s (target=%s)", upload.filename, dest_path, target)
        result = {"ok": True, "filename": dest_path.name, "target": target, "size": size}
        if quarantined:
            from modules.security_holds import QUARANTINE
            said = (f"Automatic security quarantined a file {identity.get('user_id') or 'someone'} uploaded, because "
                    f"{quarantined}. It is not in the imports folder. A person can undo it with one press on the "
                    "Positions page.")
            held = security_holds.hold(QUARANTINE, dest_path.name, "suspicious_file", said, f"file={dest_path.name}")
            await _auto_security_tells({"rule": "suspicious_file", "key": dest_path.name, "acted": True,
                                        "hold": held["id"]}, said)
            result.update(quarantined=True, why=quarantined)
        if target == "vod":
            result["asset"] = "vod/" + dest_path.name
        return result
    except HTTPException:
        raise
    except Exception:
        logger.exception("Upload failed")
        raise HTTPException(500, "Upload could not be saved")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        if form is not None:
            await form.close()

@app.get("/api/bots")
async def list_bots(identity: Dict[str, Any] = Depends(current_identity)):
    if not bot_manager:
        return []
    configs = bot_manager.list_configs()
    if identity.get("authenticated") and identity.get("role") in {"mod", "admin", "owner"}:
        return [cfg.model_dump() for cfg in configs]
    # Ordinary participants need names/models, not private character prompts,
    # key variable names, provider settings or owner identifiers.
    return [{"bot_id": cfg.bot_id, "name": cfg.name, "provider": cfg.provider.value,
             "model": cfg.model, "rooms": list(cfg.rooms)} for cfg in configs]


@app.post("/api/bots")
async def register_bot(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if not bot_manager:
        raise HTTPException(503, "BotManager not initialized")
    body   = await _json_dict(request)
    try:
        config = BotConfig(**body)
    except (TypeError, ValueError) as exc:         # a missing, unknown or wrongly typed field is a bad request
        raise HTTPException(400, f"Invalid bot settings: {exc}") from None
    try:
        bot_manager.upsert_config(config)
    except ValueError as exc:                      # a name that is not a chat bot (modules/bots.NOT_CHAT_BOTS)
        raise HTTPException(400, str(exc)) from None
    return {"ok": True, "bot_id": config.bot_id}


@app.delete("/api/bots/{bot_id}")
async def delete_bot(bot_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """The Control Room's Delete button. Removes the bot's saved settings, not its memory.
    Built-in characters are copied back from data/bots the next time the program starts."""
    if not bot_manager:
        raise HTTPException(503, "BotManager not initialized")
    if bot_id not in {cfg.bot_id for cfg in bot_manager.list_configs()}:
        raise HTTPException(404, f"No bot called '{bot_id}'")
    bot_manager.delete_config(bot_id)
    return {"ok": True, "bot_id": bot_id}


@app.post("/api/bots/{bot_id}/chat")
async def chat_with_bot(bot_id: str, request: Request,
                        identity: Dict[str, Any] = Depends(current_identity)):
    """
    Send a message directly to a named bot and get a reply.
    This is the primary interface for talking to characters.

    Body: { "message": str, "room_id": str, "user_id": str }
    """
    if not identity.get("authenticated"):
        raise HTTPException(401, "Sign in to use private character chat")
    if not bot_manager:
        raise HTTPException(503, "BotManager not initialized")
    body = await _json_dict(request)
    message = body.get("message")
    room_id = body.get("room_id", "studio")
    user_id = bound_actor(request=request, identity=identity,
                          explicit_value=body.get("user_id"), field_name="user_id",
                          allow_privileged_override=False)

    if not message:
        raise HTTPException(400, "message is required")

    cfg = bot_manager.get_config(bot_id)
    if cfg is None:
        raise HTTPException(404, f"Bot '{bot_id}' not found")

    from modules.character_service import speak_to_character
    return await speak_to_character(bot_manager, hub, bot_id=bot_id,
                                    message=message, room_id=room_id, user_id=user_id)


@app.post("/api/bots/{bot_id}/speak")
async def bot_speak(
    bot_id: str,
    request: Request,
    identity: Dict[str, Any] = Depends(require_role("mod")),
):
    """Post text verbatim into a room as a named bot; no LLM call.

    This is a control-plane impersonation surface, so production auth uses the
    same mod boundary as bot registration/deletion. Relaxed local mode remains
    backward compatible through ``require_role``.
    """
    if not bot_manager:
        raise HTTPException(503, "BotManager not initialized")
    body = await _json_dict(request)
    room, text = body.get("room") or "studio", body.get("text") or ""
    if not isinstance(room, str) or not isinstance(text, str):
        raise HTTPException(400, "room and text must be text")
    room, text = room.strip(), text.strip()
    if not text:
        raise HTTPException(400, "text is required")
    cfg = bot_manager.get_config(bot_id)
    if cfg is None:
        raise HTTPException(404, f"Bot '{bot_id}' not found")
    if hub is None:
        raise HTTPException(503, "Hub not initialized")
    bot_uid = bot_manager.bot_user_id(bot_id)
    await hub.post_chat_message(room, bot_uid, text)
    return {"ok": True, "bot_id": bot_id, "room": room, "text": text}


async def _requested_partner_turn(bot_id, request, identity, required):
    from modules.auth import role_gte
    if not identity.get('authenticated') or not role_gte(identity.get('role', 'guest'), 'mod'):
        raise HTTPException(403, 'Authenticated host required')
    if bot_manager is None:
        raise HTTPException(503, 'BotManager not initialized')
    body = await _json_dict(request)
    room = str(body.get('room') or 'studio').strip()
    hint = str(body.get('direction') or '').strip()
    if len(hint) > 8000:
        raise HTTPException(400, 'Direction exceeds 8000 characters')
    try:
        outcome = await bot_manager.request_turn(bot_id, room, hint,
            actor=identity['user_id'], required=required)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {'ok': outcome['state'] == 'completed', **outcome}


@app.post('/api/bots/{bot_id}/invite')
async def invite_partner(bot_id: str, request: Request, identity=Depends(current_identity)):
    return await _requested_partner_turn(bot_id, request, identity, required=False)


@app.post('/api/bots/{bot_id}/request-turn')
async def require_partner_turn(bot_id: str, request: Request, identity=Depends(current_identity)):
    # Existing /speak retains its exact-text contract. This requests generation.
    return await _requested_partner_turn(bot_id, request, identity, required=True)


@app.get('/api/bots/{bot_id}/turn-requests/{request_id}')
async def partner_turn_receipt(bot_id: str, request_id: str, identity=Depends(current_identity)):
    from modules.auth import role_gte
    if not identity.get('authenticated') or not role_gte(identity.get('role', 'guest'), 'mod'):
        raise HTTPException(403, 'Authenticated host required')
    if bot_manager is None:
        raise HTTPException(503, 'BotManager not initialized')
    item = bot_manager.turn_requests.get(request_id)
    if item is None or item['bot_id'] != bot_id:
        raise HTTPException(404, 'Turn request not found')
    return item


@app.get("/api/bots/{bot_id}/status")
async def bot_status(bot_id: str, identity: Dict[str, Any] = Depends(current_identity)):
    """Check a specific bot's config and whether it has a key configured."""
    if not bot_manager:
        raise HTTPException(503, "BotManager not initialized")
    cfg = bot_manager.get_config(bot_id)
    if cfg is None:
        raise HTTPException(404, f"Bot '{bot_id}' not found")
    has_key = bool(os.getenv(cfg.api_key_env, "").strip()) if cfg.api_key_env else False
    metadata = {"bot_id": cfg.bot_id, "name": cfg.name,
                "provider": cfg.provider.value, "model": cfg.model,
                "rooms": list(cfg.rooms)}
    # Keys and deployment variable names are privileged diagnostic information.
    if identity.get("authenticated") and identity.get("role") in {"mod", "admin", "owner"}:
        metadata.update({"has_key": has_key, "key_env": cfg.api_key_env})
    return metadata
    if bot_manager:
        bot_manager.delete_config(bot_id)
    return {"ok": True}


@app.get("/api/rooms")
async def list_rooms():
    return room_manager.to_dict() if room_manager else {"rooms": []}


@app.post("/api/inference/generate")
async def generate_text(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    if not inference:
        raise HTTPException(503, "Inference not initialized")
    body = await _json_dict(request)
    return await inference.generate_text(
        prompt          = body.get("prompt", ""),
        temperature     = body.get("temperature", 0.7),
        max_tokens      = body.get("max_tokens", 256),
        requested_route = body.get("route", body.get("role", "auto")),
        task_type       = body.get("task_type", ""),
        user_facing     = body.get("user_facing"),
        allow_fallback  = body.get("allow_fallback"),
    )


@app.post("/api/inference/tts")
async def text_to_speech(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    if not inference:
        raise HTTPException(503, "Inference not initialized")
    body = await _json_dict(request)
    text, voice = body.get("text", ""), body.get("voice", "default")
    if not isinstance(text, str) or not isinstance(voice, str):
        raise HTTPException(400, "text and voice must be text")
    return await inference.synthesize_speech(text=text, voice=voice)


@app.get("/api/inference/status")
async def inference_status():
    """Report inference configuration and availability without turning diagnostics into a 500."""
    if not inference:
        return {
            "available": False,
            "reason": "Inference not initialized",
            "profile": None,
            "available_profiles": [],
        }
    try:
        payload = inference.status()
        payload.setdefault("available", True)
        return payload
    except Exception as exc:
        return {
            "available": False,
            "error": str(exc),
            "profile": None,
            "available_profiles": [],
        }


# Local speech keeps the existing URLs and uses the same lifespan engines.
from modules.speech_routes import create_speech_router
app.include_router(create_speech_router(lambda: stt_engine, lambda: tts_engine, DATA_DIR))


@app.get("/api/lighting/presets")
async def get_lighting_presets():
    if not lighting_engine:
        return {"available": False, "presets": []}
    presets = list_lighting_presets() if list_lighting_presets else []
    return {"available": True, "presets": presets}


@app.get("/api/lighting/active")
async def get_active_lighting():
    """Current lighting state -- what's actually live right now, not just the preset catalog."""
    if not lighting_engine:
        return {"available": False, "state": None}
    return {"available": True, "state": lighting_engine.serialize()}


@app.post("/api/lighting/apply")
async def apply_lighting_preset(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if not lighting_engine:
        raise HTTPException(503, "Lighting engine not initialized")
    body = await _json_dict(request)
    preset = str(body.get("preset") or "").strip()
    # LightingEngine has set_preset(); the old call to apply_preset() failed on every request.
    # The resolver falls back to STUDIO_NEUTRAL for a name it doesn't know, so check the name first
    # rather than report a preset that was never applied.
    known = list_lighting_presets() if list_lighting_presets else []
    if preset not in known:
        raise HTTPException(400, f"Unknown lighting preset: {preset or '(none)'}")
    layer = body.get("layer")
    if layer is not None and layer not in lighting_engine.LAYERS:
        raise HTTPException(400, f"Unknown lighting layer: {layer}")
    try:
        transition = max(0.0, float(body.get("transition", 0.0) or 0.0))
    except (TypeError, ValueError):
        raise HTTPException(400, "transition must be a number of seconds")
    mix_with = str(body.get("mix_with") or "").strip()
    if mix_with and mix_with not in known:
        raise HTTPException(400, f"Unknown lighting preset: {mix_with}")
    try:
        blend = min(1.0, max(0.0, float(body.get("blend", 0.5))))
    except (TypeError, ValueError):
        raise HTTPException(400, "blend must be a number from 0 to 1")
    settings = body.get("settings") or {}
    problem = lighting_engine.settings_problem(settings)
    if problem:
        raise HTTPException(400, problem)
    if mix_with:
        lighting_engine.mix_presets(preset, mix_with, blend, layer=layer)
    else:
        lighting_engine.set_preset(preset, layer=layer, transition_seconds=transition)
    if settings:
        lighting_engine.apply_settings(settings, layer=layer)
    # A preset can be validly applied in partial/test initialization before
    # the Hub exists. Broadcasting is supplemental; do not turn a successful
    # lighting state change into a false API failure when hub is unavailable.
    if hub is not None:
        await hub.broadcast_system_event({"type": "lighting_preset",
                                          "payload": {"preset": preset, "layer": layer, "transition": transition}})
    return {"ok": True, "preset": preset, "layer": layer, "transition": transition}


@app.get("/api/evo/status")
async def evo_status():
    if not _HAS_EVO or evo_orchestrator is None:
        return {"available": False}
    try:
        s = evo_orchestrator.get_status() if hasattr(evo_orchestrator, "get_status") else {}
        return {"available": True, **s}
    except Exception as exc:
        return {"available": False, "error": str(exc)}


@app.get("/api/doctor")
async def doctor_report():
    if not _HAS_DOCTOR or _run_doctor_fn is None:
        return {"available": False, "message": "Doctor module not loaded"}
    try:
        return _run_doctor_fn(DATA_DIR)
    except Exception as exc:
        return {"available": False, "error": str(exc)}


@app.get("/api/doctor/launch-gate")
async def doctor_launch_gate():
    """Return only the launch-gate sub-report — used by doctor.html to decide
    whether to show a GO / NO-GO banner without fetching the full report."""
    if not _HAS_DOCTOR or _run_launch_gate_fn is None:
        return {"allowed": False, "reason": "Doctor module not loaded", "blocking_checks": ["doctor_module_unavailable"]}
    try:
        return _run_launch_gate_fn(DATA_DIR)
    except Exception as exc:
        return {"allowed": False, "reason": str(exc), "blocking_checks": []}


# — Choreography routes —

@app.get("/api/choreo/actions")
async def choreo_list_actions():
    """Return the full action catalogue (label, duration, category) for the UI."""
    if choreo_controller is None:
        # Degrade gracefully: return the static default table so the UI still renders
        from modules.choreography_controller import DEFAULT_ACTIONS
        return {"available": False, "actions": DEFAULT_ACTIONS}
    return {"available": True, "actions": choreo_controller.list_actions()}


@app.post("/api/choreo/start")
async def choreo_start(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Start a choreography sequence. Body: {room, tick_hz, avatars, steps, constraints}"""
    if choreo_controller is None:
        raise HTTPException(503, "Choreography controller not initialized")
    body = await _json_dict(request)
    room        = body.get("room", "studio")
    steps       = body.get("steps", [])
    avatars     = body.get("avatars")
    tick_hz     = body.get("tick_hz")
    constraints = body.get("constraints")
    if not steps:
        raise HTTPException(400, "steps is required")
    result = await choreo_controller.start(
        room=room, avatars=avatars, steps=steps,
        tick_hz=tick_hz, constraints=constraints,
    )
    return result


@app.post("/api/choreo/stop")
async def choreo_stop(identity: Dict[str, Any] = Depends(require_role("mod"))):
    if choreo_controller is None:
        raise HTTPException(503, "Choreography controller not initialized")
    await choreo_controller.stop()
    return {"ok": True, "stopped": True}



@app.get("/api/choreo/constraints")
async def choreo_get_constraints():
    """Return current MotionConstraints as a plain dict."""
    if choreo_controller is None:
        from dataclasses import asdict
        from modules.choreography_controller import MotionConstraints
        return {"available": False, "constraints": asdict(MotionConstraints())}
    return {"available": True, "constraints": choreo_controller.get_constraints()}


@app.post("/api/choreo/constraints")
async def choreo_set_constraints(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Patch MotionConstraints fields.
    Accepts either a flat body  { enabled, max_horizontal_speed, — }
    or the wrapped shape        { constraints: { enabled, — } }
    that stage_panoramic.html sends.
    """
    if choreo_controller is None:
        raise HTTPException(503, "Choreography controller not initialised")
    body = await _json_dict(request)
    # Unwrap nested { constraints: {...} } if present
    patch = body.get("constraints", body) if isinstance(body, dict) else body
    updated = choreo_controller.set_constraints(patch)
    return {"ok": True, "constraints": updated}


@app.post("/api/choreo/cue")
async def choreo_cue_action(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Fire an action cue for an avatar.
    Body: { room, avatar_id, action, intensity?, duration?, props? }
    Broadcasts an avatar_action_cue WS event to all room subscribers.
    """
    if choreo_controller is None:
        raise HTTPException(503, "Choreography controller not initialised")
    body = await _json_dict(request)
    room      = body.get("room", "studio")
    avatar_id = body.get("avatar_id", "")
    action    = body.get("action", "")
    if not avatar_id or not action:
        raise HTTPException(400, "avatar_id and action are required")
    try:
        result = await choreo_controller.cue_action(
            room      = room,
            avatar_id = avatar_id,
            action    = action,
            intensity = float(body.get("intensity", 1.0)),
            duration  = body.get("duration"),
            props     = body.get("props"),
        )
        return {"ok": True, "cue": result}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


# — Performance profile route —

@app.get("/api/performance/status")
async def performance_status():
    """Return the active performance profile and its settings.
    stage_panoramic.html uses this to gate high-fidelity render features."""
    if performance_manager is None:
        return {
            "available": False,
            "profile": "medium",
            "settings": {"architect_enabled": True, "max_fps": 30, "shadows": True},
        }
    snap = performance_manager.current_profile_snapshot()
    return {"available": True, **snap}


# —
# Static page routes — serve pages from the pubworld build
# —

TEMPLATE_PAGES = {
    "analytics.html",
    "bar.html",
    "control.html",
    "dressing.html",
    "dressing_foundry.html",
    "gallery.html",
}
templates = Jinja2Templates(directory=str(STATIC_DIR))

def _page(name: str, request: Request):
    """Return a rendered template for Jinja pages or a raw static file otherwise."""
    p = STATIC_DIR / name
    if not p.exists():
        raise HTTPException(404, f"Page not found: {name}")
    if name in TEMPLATE_PAGES:
        return templates.TemplateResponse(request, name)
    return FileResponse(p)


@app.get("/api/studio/foley-manifest")
async def installed_foley_manifest():
    manifest = json.loads((STATIC_DIR / "foley_manifest.json").read_text(encoding="utf-8"))
    missing = []
    for group in ("one_shots", "loops"):
        installed = {}
        for name, entry in manifest[group].items():
            url = entry["url"]
            if url.startswith("/assets/") and not (ASSETS_DIR / url.removeprefix("/assets/")).is_file():
                missing.append(name)
            else:
                installed[name] = entry
        manifest[group] = installed
    return {**manifest, "missing": missing}


@app.get("/foresight", include_in_schema=False)
@app.get("/counter", include_in_schema=False)
async def page_foresight(request: Request):
    return _page("foresight.html", request)


# The Foresight Counter: the tray system with physics, the fan and the tray menus (foresight_counter.html). It runs
# beside the earlier page until it takes over /foresight.
@app.get("/foresight-counter", include_in_schema=False)
async def page_foresight_counter(request: Request):
    return _page("foresight_counter.html", request)


@app.get("/login", include_in_schema=False)
async def page_login(request: Request):
    return _page("login.html", request)

@app.get("/control",         include_in_schema=False) 
async def page_control(request: Request):        return _page("control.html", request)

@app.get("/studio-control",  include_in_schema=False)
async def page_studio_control(request: Request): return _page("studio_control_room.html", request)

@app.get("/audio-console", include_in_schema=False)
async def page_audio_console(request: Request): return _page("audio_console.html", request)

@app.get("/director-console", include_in_schema=False)
async def page_director_console(request: Request): return _page("director_console.html", request)

@app.get("/typewriter-console", include_in_schema=False)
async def page_typewriter_console(request: Request): return _page("typewriter_console.html", request)

@app.get("/safe-console", include_in_schema=False)
async def page_safe_console(request: Request): return _page("safe_console.html", request)

@app.get("/recovery", include_in_schema=False)
async def page_recovery_console(request: Request): return _page("safe_console.html", request)

@app.get("/director-switcher", include_in_schema=False)
async def page_director_switcher(request: Request): return _page("director_switcher.html", request)

@app.get("/avatar-import", include_in_schema=False)
async def page_avatar_import(request: Request): return _page("avatar_import.html", request)

@app.get("/avatar-from-picture", include_in_schema=False)
async def page_avatar_from_picture(request: Request): return _page("avatar_from_picture.html", request)

@app.get("/avatar-walk-test", include_in_schema=False)
async def page_avatar_walk_test(request: Request): return _page("avatar_walk_test.html", request)

@app.get("/data/avatars/manifest.json", include_in_schema=False)
async def avatar_manifest_file():
    manifest_path = DATA_DIR / "avatars" / "manifest.json"
    if not manifest_path.exists():
        raise HTTPException(404, "Avatar manifest not found")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return FileResponse(manifest_path, media_type="application/json")
    # Imported avatars appear as one more pack; the curated file is never rewritten.
    imported = _avatar_imports.store.manifest_pack()
    if imported["assets"]:
        manifest["packs"] = [p for p in manifest.get("packs", []) if p.get("pack_id") != "imported"] + [imported]
    return JSONResponse(manifest)

@app.get("/dressing",        include_in_schema=False)
async def page_dressing(request: Request):       return _page("dressing.html", request)

@app.get("/dressing-foundry",include_in_schema=False)
async def page_dressing_foundry(request: Request): return _page("dressing_foundry.html", request)

@app.get("/pubworld-stage",  include_in_schema=False)
async def page_pubworld_stage(request: Request): return _page("pubworld_stage.html", request)

@app.get("/builder",         include_in_schema=False)
async def page_builder(request: Request):        return _page("builder.html", request)

@app.get("/launch",          include_in_schema=False)
async def page_launch(request: Request):         return _page("launch.html", request)

@app.get("/bar",             include_in_schema=False)
async def page_bar(request: Request):            return _page("bar.html", request)

@app.get("/gallery",         include_in_schema=False)
async def page_gallery(request: Request):        return _page("gallery.html", request)

@app.get("/analytics",       include_in_schema=False)
async def page_analytics(request: Request):      return _page("analytics.html", request)

# Compatibility aliases for legacy/front-end navigation paths that several
# bundled pages still use directly. Keep these small and explicit so the UI
# stops shipping dead links during static navigation flows.
@app.get("/world",           include_in_schema=False)
async def page_world(request: Request):          return _page("world.html", request)

# Bella Faux Pas Studio, the game section of PubCast: the walkable 2.5D world. The same rooms and PubWorld backend as
# /world, walked on each picture's own floor at its own camera scale (static/world_walk.html, docs/WORLD_WALK.md).
# ?live=<room id> or ?view=<room>/<view> picks where to start; with neither it starts in the dressing room.
@app.get("/walk",            include_in_schema=False)
@app.get("/world-walk",      include_in_schema=False)
async def page_world_walk(request: Request):     return _page("world_walk.html", request)

# The hosts' background chat (modules/chat_rooms.py "hostline"): Jeremy announces knocks and requests to speak. The page
# itself is plain; the room's API and socket refuse anyone below moderator.
@app.get("/host-line",       include_in_schema=False)
async def page_host_line(request: Request):      return _page("host_line.html", request)

@app.get("/positions",       include_in_schema=False)
async def page_positions(request: Request):      return _page("positions.html", request)

@app.get("/stage",           include_in_schema=False)
async def page_stage(request: Request):          return _page("stage.html", request)

@app.get("/studio",          include_in_schema=False)
async def page_studio(request: Request):         return _page("stage_panoramic.html", request)

@app.get("/byok",            include_in_schema=False)
async def page_byok(request: Request):           return _page("byok.html", request)

@app.get("/bridge",          include_in_schema=False)
async def page_bridge(request: Request):         return _page("bridge.html", request)   # Invite an AI (Nudge Connector Bridge)

@app.get("/api/byok")
async def byok_root_info():
    """Compatibility endpoint for older pages that probe /api/byok directly."""
    return {
        "ok": True,
        "mounted": byok_mgr is not None,
        "catalog": "/api/byok/catalog",
        "hardware": "/api/byok/hardware",
        "models": "/api/byok/models",
        "ollama_status": "/api/byok/ollama/status",
    }

@app.get("/map",             include_in_schema=False)
async def page_map(request: Request):            return _page("map.html", request)


# —
# PubWorld Scenes API
# —

@app.get("/api/pubworld/scenes")
async def pw_list_scenes():
    if not _HAS_PUBWORLD_SCENES:
        return {"scenes": []}
    return {"scenes": [s.model_dump() for s in list_scenes(DATA_DIR)]}

@app.post("/api/pubworld/scenes")
async def pw_create_scene(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if not _HAS_PUBWORLD_SCENES:
        raise HTTPException(503, "PubWorld scene manager not available")
    body = await _json_dict(request)
    name = body.get("name", "Untitled Scene")
    desc = body.get("description", "")
    try:
        scene = create_scene(DATA_DIR, name=name, description=desc)
    except ValueError as exc:                      # a name or description that is not text
        raise HTTPException(400, f"Invalid scene: {exc}") from None
    return {"ok": True, "scene": scene.model_dump()}

@app.get("/api/pubworld/scenes/{scene_id}")
async def pw_get_scene(scene_id: str):
    if not _HAS_PUBWORLD_SCENES:
        raise HTTPException(503, "PubWorld scene manager not available")
    scene = get_scene(DATA_DIR, scene_id)
    if not scene:
        raise HTTPException(404, f"Scene not found: {scene_id}")
    return scene.model_dump()

@app.get("/api/pubworld/props")
async def pw_list_props(scene_id: str | None = None):
    if list_props is None:
        return {"props": []}
    props = list_props(DATA_DIR, scene_id=scene_id)
    return {"props": [p.model_dump() for p in props]}


def _generated_blocks_to_pubworld_blocks(blocks: Any) -> List[Dict[str, Any]]:
    """Normalize generated voxel block shapes into PubWorld Block payloads."""
    rows: List[Dict[str, Any]] = []
    for block in blocks or []:
        if not isinstance(block, dict):
            continue
        raw_pos = block.get("position")
        if isinstance(raw_pos, (list, tuple)) and len(raw_pos) >= 3:
            x, y, z = raw_pos[:3]
        else:
            x = block.get("x", 0)
            y = block.get("y", 0)
            z = block.get("z", 0)
        try:
            row = {
                "x": int(round(float(x))),
                "y": int(round(float(y))),
                "z": int(round(float(z))),
                "kind": str(block.get("kind") or block.get("type") or "cube"),
            }
        except (TypeError, ValueError, OverflowError):      # 1e999 reads as infinity; round(infinity) is an OverflowError
            continue
        color = block.get("color")
        if color:
            row["color"] = str(color)
        texture = block.get("texture")
        if texture:
            row["texture"] = str(texture)
        rows.append(row)
    return rows


def _pubworld_blocks_to_stage_voxels(blocks: Any) -> List[List[int]]:
    voxels: List[List[int]] = []
    for block in blocks or []:
        if isinstance(block, dict):
            x = block.get("x", 0)
            y = block.get("y", 0)
            z = block.get("z", 0)
        else:
            x = getattr(block, "x", 0)
            y = getattr(block, "y", 0)
            z = getattr(block, "z", 0)
        try:
            voxels.append([int(x), int(y), int(z)])
        except (TypeError, ValueError):
            continue
    return voxels


@app.post("/api/pubworld/props")
async def pw_create_prop(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if create_prop is None:
        raise HTTPException(503, "PubWorld block manager not available")
    body = await _json_dict(request)
    scene_id = str(body.get("scene_id") or "scene_default")
    label = str(body.get("label") or body.get("name") or "Voxel Prop")
    description = str(body.get("description") or "")
    blocks = _generated_blocks_to_pubworld_blocks(body.get("blocks") or body.get("voxels") or [])
    prop = create_prop(
        DATA_DIR,
        scene_id=scene_id,
        label=label,
        description=description,
        blocks=blocks,
        variants=body.get("variants"),
    )
    return {"ok": True, "prop": prop.model_dump(), "voxels": _pubworld_blocks_to_stage_voxels(prop.blocks)}


@app.post("/api/pubworld/props/generate")
async def pw_generate_prop(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if create_prop is None:
        raise HTTPException(503, "PubWorld block manager not available")
    body = await _json_dict(request)
    prompt = str(body.get("prompt") or "").strip()
    if not prompt:
        raise HTTPException(400, "prompt required")
    scene_id = str(body.get("scene_id") or "scene_default")
    provider = str(body.get("provider") or "pubworld_rules")

    provider_used = "pubworld_rules"
    label = prompt[:64] or "Voxel Prompt"
    generated_blocks: List[Dict[str, Any]] = []
    if _HAS_VOXEL and voxel_generate is not None and provider != "pubworld_rules":
        result, provider_used = await voxel_generate(prompt, provider=provider)
        if provider_used == "unknown_provider":
            raise HTTPException(400, "Unknown voxel provider")
        if result:
            label, generated_blocks = result
    if not generated_blocks and pubworld_generate_from_prompt is not None:
        label, rule_blocks = pubworld_generate_from_prompt(prompt)
        generated_blocks = [b.model_dump() if hasattr(b, "model_dump") else dict(b) for b in rule_blocks]
        provider_used = "pubworld_rules"

    blocks = _generated_blocks_to_pubworld_blocks(generated_blocks)
    prop = create_prop(
        DATA_DIR,
        scene_id=scene_id,
        label=str(body.get("label") or label),
        description=prompt,
        blocks=blocks,
    )
    return {
        "ok": True,
        "label": label,
        "provider": provider_used,
        "count": len(blocks),
        "blocks": blocks,
        "voxels": _pubworld_blocks_to_stage_voxels(blocks),
        "prop": prop.model_dump(),
    }


@app.get("/api/pubworld/generate/status")
async def pw_generate_status():
    """Generation is synchronous (no background job queue) — this reports
    which generator backends are actually available rather than a fake
    job-progress payload."""
    return {
        "async": False,
        "local_available": _HAS_PUBWORLD_BLOCKS and pubworld_generate_from_prompt is not None,
        "cloud_available": _HAS_VOXEL and voxel_generate is not None,
    }


@app.get("/api/pubworld/prototypes")
async def pw_list_prototypes():
    if list_prototypes is None:
        return {"prototypes": []}
    return {"prototypes": [p.model_dump() for p in list_prototypes(DATA_DIR)]}


@app.post("/api/pubworld/prototypes")
async def pw_save_prototype(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if save_prototype is None:
        raise HTTPException(503, "PubWorld prototype recognition not available")
    body = await _json_dict(request)
    label = str(body.get("label") or "Prototype")
    description = str(body.get("description") or "")
    blocks = _generated_blocks_to_pubworld_blocks(body.get("blocks") or [])
    proto = save_prototype(DATA_DIR, label=label, description=description, blocks=blocks)
    return {"ok": True, "prototype": proto.model_dump()}


@app.post("/api/pubworld/recognize")
async def pw_recognize_prop(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """Match a set of placed blocks against saved prototypes (rotation-aware). Needs a sign-in: it answers with the
    names of the studio's saved prototypes and does real matching work on whatever it is sent."""
    if recognize_prop is None or list_prototypes is None:
        raise HTTPException(503, "PubWorld prototype recognition not available")
    body = await _json_dict(request)
    blocks = _generated_blocks_to_pubworld_blocks(body.get("blocks") or body.get("voxels") or [])
    if not blocks:
        raise HTTPException(400, "blocks required")
    match = recognize_prop(blocks, list_prototypes(DATA_DIR))
    return {"ok": True, "match": match}


@app.post("/api/visual-patch/propose")
async def visual_patch_propose(
    body: VisualProposalRequest,
    identity: Dict[str, Any] = Depends(require_role("mod")),
):
    """Evaluate a selected stage region or prop fit for director review."""
    return propose_visual_patch(body, actor=str(identity.get("user_id") or "director"))


@app.post("/api/visual-patch/approve")
async def visual_patch_approve(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Persist an approved Visual Patch Kit proposal through PubWorld/voxel storage."""
    if not _HAS_VISUAL_PATCH_BRIDGE or submit_approved_visual_patch is None:
        raise HTTPException(503, "Visual Patch approval bridge not available")
    body = await _json_dict(request)
    try:
        result = submit_approved_visual_patch(
            DATA_DIR,
            body,
            create_prop_func=create_prop,
            save_voxel_set_func=save_voxel_set,
            stage_voxels_func=_pubworld_blocks_to_stage_voxels,
        )
        if blackbox_witness is not None:
            blackbox_witness.record_event("visual_patch.approved", source="visual_patch", actor=str(identity.get("user_id") or "director"), data={"patch_kind": result.get("patch_kind"), "target": result.get("target"), "scene_id": body.get("scene_id", "scene_default"), "auto_approved": bool(result.get("approval", {}).get("auto_approved"))})
        return result
    except VisualPatchApprovalError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        logger.exception("Visual Patch approval submission failed")
        raise HTTPException(500, str(exc))


@app.get("/api/pubworld/builder/presets")
async def pw_list_builder_presets():
    if list_builder_presets is None:
        return {"presets": []}
    return {"presets": [p.model_dump() for p in list_builder_presets(DATA_DIR)]}


async def _builder_production_owner(identity=Depends(current_identity)) -> str:
    if not identity.get("authenticated"):
        raise HTTPException(401, "Sign in to review a Builder set for production")
    if identity.get("role") != "owner":
        raise HTTPException(403, "Only the owner can approve a Builder set for production")
    return identity["user_id"]


def _read_builder_prop(prop_id: str):
    if get_prop is None:
        raise HTTPException(503, "PubWorld block manager not available")
    if not re.fullmatch(r"prp_[a-f0-9]{10}", prop_id):
        raise HTTPException(404, "Saved Builder prop not found")
    try:
        prop = get_prop(DATA_DIR, prop_id)
        if prop.prop_id != prop_id:
            raise ValueError("The saved prop ID does not match its file")
        return prop
    except FileNotFoundError as exc:
        raise HTTPException(404, "Saved Builder prop not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        logger.warning("Could not read saved Builder prop %s", prop_id, exc_info=True)
        raise HTTPException(503, "Could not read the saved prop. Check the PubCast work folder.") from exc


def _builder_production_candidate(prop_id: str, actor: str):
    from modules.native_voxel_stage import builder_candidate

    try:
        return builder_candidate(_read_builder_prop(prop_id), actor)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def _scene_production_candidate(body: dict, actor: str):
    from modules.native_voxel_stage import BuilderSceneLayout, builder_scene_candidate
    from pydantic import ValidationError

    try:
        scene = BuilderSceneLayout.model_validate(body.get("scene"))
        return builder_scene_candidate(scene, actor, _read_builder_prop)
    except ValidationError as exc:
        issue = exc.errors(include_input=False, include_url=False)[0]
        location = ".".join(map(str, issue["loc"])) or "scene"
        raise HTTPException(422, f"Invalid Builder {location}. {issue['msg']}") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/pubworld/builder/props/{prop_id}/production")
async def pw_review_builder_production(prop_id: str, actor: str = Depends(_builder_production_owner)):
    _, info, cells = _builder_production_candidate(prop_id, actor)
    return JSONResponse({"set": info, "cells": cells}, headers={"Cache-Control": "no-store"})


@app.post("/api/pubworld/builder/props/{prop_id}/production")
async def pw_approve_builder_production(prop_id: str, request: Request, actor: str = Depends(_builder_production_owner)):
    body = await _json_dict(request)
    return _approve_builder_revision(_builder_production_candidate(prop_id, actor), body.get("revision"))


@app.post("/api/pubworld/builder/scene/production/review")
async def pw_review_builder_scene(request: Request, actor: str = Depends(_builder_production_owner)):
    _, info, cells = _scene_production_candidate(await _json_dict(request), actor)
    return JSONResponse({"set": info, "cells": cells}, headers={"Cache-Control": "no-store"})


@app.post("/api/pubworld/builder/scene/production/approve")
async def pw_approve_builder_scene(request: Request, actor: str = Depends(_builder_production_owner)):
    body = await _json_dict(request)
    return _approve_builder_revision(_scene_production_candidate(body, actor), body.get("revision"))


def _approve_builder_revision(prepared: tuple[dict, dict, list], revision):
    from modules.native_voxel_stage import publish_builder_set

    candidate, info, _ = prepared
    if revision != info["revision"]:
        raise HTTPException(409, "The Builder geometry changed. Review the set again.")
    try:
        approved = publish_builder_set(DATA_DIR, candidate, info)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OSError as exc:
        logger.warning("Could not save Builder production set %s", info["asset_id"], exc_info=True)
        raise HTTPException(503, "Could not save the approved set. Check the PubCast work folder.") from exc
    return {"ok": True, "set": approved}


@app.post("/api/pubworld/builder/presets")
async def pw_save_builder_preset(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if save_builder_preset is None:
        raise HTTPException(503, "PubWorld builder presets not available")
    body = await _json_dict(request)
    name = str(body.get("name") or "Builder Preset")
    blocks = _generated_blocks_to_pubworld_blocks(body.get("blocks") or [])
    preset = save_builder_preset(DATA_DIR, name=name, blocks_data=blocks, links_data=body.get("links"))
    return {"ok": True, "preset": preset.model_dump(), "voxels": _pubworld_blocks_to_stage_voxels(preset.blocks)}


# —
# Surfaces API
# —

@app.get("/api/surfaces")
async def list_surfaces_ep(room_id: str = None):
    if surface_manager is None:
        return {"surfaces": []}
    surfaces = await surface_manager.list_surfaces(room_id=room_id)
    return {"surfaces": [s.model_dump() for s in surfaces]}

@app.post("/api/surfaces")
async def create_surface_ep(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if surface_manager is None:
        raise HTTPException(503, "Surface manager not available")
    body = await _json_dict(request)
    s = await surface_manager.create_surface(
        room_id=body.get("room_id", "studio"),
        label=body.get("label", "Screen"),
        kind=body.get("kind", "custom"),
        quad=body.get("quad"),
        creator_id=bound_actor(request=request, identity=identity, explicit_value=body.get("creator_id"), field_name="creator_id"),
        media_mode=body.get("media_mode", "video"),
    )
    return {"ok": True, "surface": s.model_dump()}


# —
# Projects / autosave API
# —

def _inside_data_dir(path) -> str:
    """A path the way a caller may see it: from the data folder down, never the host's own folder names."""
    try:
        return Path(path).resolve().relative_to(Path(DATA_DIR).resolve()).as_posix()
    except (ValueError, OSError):
        return Path(path).name


@app.get("/api/projects/{slug}/autosaves")
async def list_project_autosaves(slug: str, identity: Dict[str, Any] = Depends(current_identity)):
    if not _HAS_PROJECTS:
        return {"autosaves": []}
    try:
        rows = list_autosaves(DATA_DIR, slug)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    return {"autosaves": [{**row, "path": _inside_data_dir(row["path"])} if "path" in row else row for row in rows]}

@app.post("/api/projects/{slug}/autosaves")
async def save_project_autosave(slug: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    if not _HAS_PROJECTS or save_autosave_snapshot is None:
        raise HTTPException(503, "Project autosave system unavailable")
    body = await _json_dict(request)
    session_id = body.get('session_id')
    if session_id:
        try:
            body['session_credits'] = session_runtime.session_credit_block(DATA_DIR, session_id)
        except Exception:
            pass
    try:
        save_path = await save_autosave_snapshot(DATA_DIR, slug, body)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    saved = json.loads(save_path.read_text(encoding="utf-8"))
    return {
        "ok": True,
        "path": _inside_data_dir(save_path),
        "save_manifest": saved.get("save_manifest", {}),
        "project_identity": saved.get("project_identity", {}),
        "session_credits": saved.get("session_credits", {}),
    }

@app.post("/api/projects/{slug}/savefile/preview")
async def preview_project_savefile(slug: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    wrapped = attach_save_metadata(slug=slug, payload=body, save_kind="manual_save")
    return {"ok": True, "savefile": wrapped}


# —
# Voxel API
# —

def _credits_slug(slug: str) -> str:
    """The same project-name rule the autosave routes use: no '..', no path characters, no oversized names."""
    try:
        from modules.projects import clean_slug
        return clean_slug(slug)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@app.get("/api/projects/{slug}/credits/export")
async def export_project_credits(slug: str, mode: str = 'industry_standard'):
    slug = _credits_slug(slug)
    return {"ok": True, **credits_export.generate_credits(DATA_DIR, slug, mode=mode)}



@app.get("/api/projects/{slug}/credits/crawl.txt")
async def export_project_credit_crawl(slug: str, mode: str = 'industry_standard'):
    slug = _credits_slug(slug)
    data = credits_export.generate_credits(DATA_DIR, slug, mode=mode)
    content = credits_export.render_credit_crawl(data)
    return JSONResponse({'ok': True, 'filename': f'{slug}_credits.txt', 'content': content})

@app.get("/api/voxel/assets")
async def voxel_list_assets(category: str = None):
    if voxel_asset_manager is None:
        return {"available": False, "assets": []}
    if category:
        assets = voxel_asset_manager.get_assets_by_category(category)
    else:
        assets = voxel_asset_manager.get_all_assets()
    return {"available": True, "count": len(assets),
            "assets": [a.to_dict() for a in assets]}

@app.get("/api/voxel/assets/search")
async def voxel_search_assets(q: str = ""):
    if voxel_asset_manager is None:
        return {"assets": []}
    results = voxel_asset_manager.search_assets(q)
    return {"assets": [a.to_dict() for a in results]}

@app.post("/api/voxel/generate")
async def voxel_generate_ep(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Generate voxel blocks from a text prompt, using the local voxel path by default."""
    if not _HAS_VOXEL or voxel_generate is None:
        raise HTTPException(503, "Voxel generator not available")
    body = await _json_dict(request)
    prompt = body.get("prompt", "").strip()
    if not prompt:
        raise HTTPException(400, "prompt required")
    provider = body.get("provider", "local")
    try:
        result, provider_used = await voxel_generate(prompt, provider=provider)
        if provider_used == "unknown_provider":
            raise HTTPException(400, "Unknown voxel provider")
        if not result:
            raise HTTPException(502, "Voxel generator returned no blocks")
        label, blocks = result
        voxels = _pubworld_blocks_to_stage_voxels(_generated_blocks_to_pubworld_blocks(blocks))
        return {
            "ok": True,
            "label": label,
            "provider": provider_used,
            "blocks": blocks,
            "voxels": voxels,
            "count": len(blocks) if blocks else 0,
        }
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise exc
        raise HTTPException(500, str(exc))

@app.get("/api/voxel/status")
async def voxel_status():
    integration_status = voxel_studio.get_integration_status() if voxel_studio is not None else None
    return {
        "asset_manager": voxel_asset_manager is not None,
        "studio_integration": voxel_studio is not None,
        "studio_integration_status": integration_status,
        "bridge": voxel_bridge is not None,
        "bridge_status": (voxel_bridge.status() if hasattr(voxel_bridge, "status") and callable(voxel_bridge.status) else getattr(voxel_bridge, "status", None)) if voxel_bridge else None,
    }


@app.get("/api/bridge/status")
async def bridge_status():
    """Dedicated status endpoint for the voxel/render bridge (Rust renderer
    connection). Same underlying data as /api/voxel/status's bridge fields,
    exposed at its own path since the render bridge is a distinct concern
    from voxel asset management."""
    if not voxel_bridge:
        return {"connected": False, "status": None}
    status = voxel_bridge.status()
    status_value = status.value if hasattr(status, "value") else status
    return {
        "connected": status_value not in (None, "disconnected", "emergency"),
        "status": status_value,
    }


@app.post("/api/bridge/connect")
async def bridge_connect(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Attempt (or re-attempt) a real handshake with the Rust renderer.
    Honest result — returns connected=False if no renderer is actually
    listening, it does not fabricate success."""
    if not voxel_bridge:
        raise HTTPException(503, "Voxel bridge not initialised")
    connected = voxel_bridge.connect()
    # Two bridge classes exist (modules/bridge.py has to_dict(); modules/bridge_bulletproof.py, the one the host starts,
    # does not), so this route answered 500 for every call. Read what the running bridge really offers.
    if hasattr(voxel_bridge, "to_dict"):
        snapshot = voxel_bridge.to_dict()
    else:
        state = voxel_bridge.status()
        snapshot = {"status": getattr(state, "value", state)}
        try:
            metrics = voxel_bridge.get_metrics()
            snapshot["metrics"] = metrics if isinstance(metrics, dict) else dict(getattr(metrics, "__dict__", {}))
        except Exception:
            snapshot["metrics"] = None
    return {"ok": True, **snapshot, "connected": connected}


@app.get("/api/engine/status")
async def engine_status():
    """Distributed-engine resource health (CPU/memory/GPU) from the IRM
    controller. Real system metrics — psutil when available, /proc fallback
    otherwise, 0.0 for GPU fields when no GPU/nvidia-smi is present."""
    if irm_controller is None:
        return {"available": False}
    report = irm_controller.check()
    return {"available": True, **report.to_dict()}


def _voxel_block_kit_status() -> Dict[str, Any]:
    try:
        from modules.voxel_block_kit import DEFAULT_MATERIALS
        from modules.voxel_set_contract import (
            DEFAULT_UNIT_PROFILE,
            PUB_BLOCK_INCHES,
            PUB_BLOCK_METERS,
            PUB_BLOCK_SUBDIVISIONS,
            inches_to_pub_units,
            pub_block_measurement,
        )
    except Exception as exc:
        return {
            "available": False,
            "severity": "warn",
            "message": f"PubBlock voxel kit unavailable: {type(exc).__name__}: {exc}",
        }

    measurements = {name: pub_block_measurement(subdivision) for name, subdivision in PUB_BLOCK_SUBDIVISIONS.items()}
    return {
        "available": True,
        "severity": "ok",
        "message": "PubBlock voxel block kit available as read-only build metadata",
        "unit_profile": DEFAULT_UNIT_PROFILE,
        "base_block_inches": PUB_BLOCK_INCHES,
        "base_block_meters": PUB_BLOCK_METERS,
        "subdivisions": dict(PUB_BLOCK_SUBDIVISIONS),
        "unit_inches": {name: measurement["unit_inches"] for name, measurement in measurements.items()},
        "unit_meters": {name: measurement["unit_meters"] for name, measurement in measurements.items()},
        "builders": [
            "stage_floor",
            "flat_wall",
            "backdrop_panel",
            "guide_grid",
            "doorway_wall",
            "rectangular_prism",
            "make_voxel_set",
        ],
        "materials": sorted(DEFAULT_MATERIALS.keys()),
        "capabilities": [
            "pubblock_measurements",
            "full_half_quarter_blocks",
            "floor_builder",
            "wall_builder",
            "doorway_builder",
            "image_backdrop_surfaces",
            "hidden_guide_grids",
            "contract_validation",
            "sandbox_only_asset_creation",
        ],
        "sample_checks": {
            "six_foot_avatar_rounded_full_blocks": inches_to_pub_units(72, subdivision=1),
            "six_foot_avatar_quarter_units": inches_to_pub_units(72, subdivision=4),
            "quarter_block_inches": measurements["quarter"]["unit_inches"],
        },
        "read_only": True,
        "creates_map_rooms": False,
        "creates_consoles": False,
    }


@app.get("/api/voxel/block-kit/status")
async def voxel_block_kit_status():
    return _voxel_block_kit_status()


@app.get("/api/voxel/block-kit/preview/capabilities")
async def voxel_block_kit_preview_capabilities():
    try:
        from modules.voxel_block_preview import preview_capabilities
        return preview_capabilities()
    except Exception as exc:
        return {"available": False, "read_only": True, "error": f"{type(exc).__name__}: {exc}"}


@app.post("/api/voxel/block-kit/preview")
async def voxel_block_kit_preview(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        raise HTTPException(400, "preview request body must be an object")
    kind = str(body.get("preview_kind") or body.get("kind") or "stage_floor")
    params = body.get("params") if isinstance(body.get("params"), dict) else body
    try:
        from modules.voxel_block_preview import VoxelBlockPreviewError, preview_voxel_asset
        # Building blocks is plain computing that can take a moment; keep it off the loop that serves everyone else.
        return await asyncio.to_thread(preview_voxel_asset, kind, params)
    except VoxelBlockPreviewError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"{type(exc).__name__}: {exc}")


# —
# Studio Control API
# —

@app.get("/api/studio/status")
async def studio_status():
    if studio_control is None:
        return {"available": False}
    try:
        return {"available": True, **studio_control.get_status_summary()}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

@app.post("/api/studio/preflight")
async def studio_preflight(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Trigger the 5-second preflight countdown."""
    if studio_control is None:
        raise HTTPException(503, "Studio Control not available")
    body = await _json_dict(request)
    room = body.get("room", "studio")
    try:
        result = await studio_control.start_preflight(room=room)
        return {"ok": bool(result.get("success")), "result": result}
    except Exception as exc:
        raise HTTPException(500, str(exc))

async def _studio_emergency_snapshot() -> Dict[str, Any]:
    """Persist the console state after the production router stops capture."""
    if studio_control is None:
        return {"ok": False, "error": "Studio Control not available"}
    return await studio_control.emergency_save()


# —


def _ai_model_slot_status() -> Dict[str, Any]:
    try:
        from modules.ai_runtime_slots import load_model_slot_status
        status = load_model_slot_status(Path(__file__).resolve().parent)
    except Exception as exc:
        return {"available": False, "severity": "warn", "message": str(exc)}
    slots = status.get("slots", {}) if isinstance(status, dict) else {}
    missing = [role for role, item in slots.items() if not item.get("available")]
    disabled = [role for role, item in slots.items() if item.get("available") and not item.get("enabled")]
    severity = "warn" if missing or disabled else "ok"
    message = "model slots configured" if severity == "ok" else "model slots configured but not fully enabled"
    return {"available": True, "severity": severity, "message": message, **status}
# ------------------------------------------------------------------------------
# Pub Manager Recovery API

_LEGACY_EQ_IMPORTABLE: Optional[bool] = None


def _legacy_eq_importable() -> bool:
    """Whether the legacy EQ layer (modules/wired/eq_integration_layer.py) actually imports. Tried once, on the
    first status request, never at start-up; the answer says it imports, not that it is running."""
    global _LEGACY_EQ_IMPORTABLE
    if _LEGACY_EQ_IMPORTABLE is None:
        try:
            import modules.wired.eq_integration_layer  # noqa: F401
            _LEGACY_EQ_IMPORTABLE = True
        except Exception:
            _LEGACY_EQ_IMPORTABLE = False
    return _LEGACY_EQ_IMPORTABLE


def _pub_manager_raw_status() -> Dict[str, Any]:
    return {
        "runtime": {"message": "main route layer responding"},
        "websocket": {"message": "hub present" if hub is not None else "hub unavailable", "warning": None if hub is not None else "hub unavailable"},
        "assets": {"message": "avatar manifest present" if (DATA_DIR / "avatars" / "manifest.json").exists() else "avatar manifest missing", "warning": None if (DATA_DIR / "avatars" / "manifest.json").exists() else "avatar manifest missing"},
        "avatar": {"message": "avatar routes mounted"},
        "motion": {"message": "mocap available" if mocap is not None else "mocap not active", "warning": None if mocap is not None else "mocap not active"},
        "audio": {"message": "program audio state available" if program_audio_state is not None else "program audio unavailable", "warning": None if program_audio_state is not None else "program audio unavailable", "status": program_audio_state.status() if program_audio_state is not None else None},
        "recording": {"message": "recording service available" if recording is not None else "recording unavailable", "warning": None if recording is not None else "recording unavailable"},
        "visual_patch": {"message": "visual patch approval available" if _HAS_VISUAL_PATCH_BRIDGE else "visual patch bridge unavailable", "warning": None if _HAS_VISUAL_PATCH_BRIDGE else "visual patch bridge unavailable"},
        "conversation_ai": {"message": "conversation orchestrator available" if conv_orchestrator is not None else "conversation orchestrator not active", "warning": None if conv_orchestrator is not None else "conversation orchestrator not active"},
        "alex": {"message": "Alex bridge available" if alex_bridge is not None else "Alex bridge not active", "warning": None if alex_bridge is not None else "Alex bridge not active"},
        "jeremy": {"message": "Jeremy Cricket available" if cricket_keeper is not None else "Jeremy Cricket not active", "warning": None if cricket_keeper is not None else "Jeremy Cricket not active"},
        "evo": {"message": "EVO orchestrator available" if evo_orchestrator is not None else "EVO orchestrator not active", "warning": None if evo_orchestrator is not None else "EVO orchestrator not active"},
        "eq": {"message": "System Alex coordination initialized" if alex_bridge is not None else "System Alex coordination unavailable",
               "warning": "Legacy EQ/PEQ/CRE-EQ live producers not verified; import or file presence is not runtime proof",
               "legacy_eq_importable": _legacy_eq_importable(), "system_alex_initialized": alex_bridge is not None},
        "model_slots": _ai_model_slot_status(),
        "voxel_block_kit": _voxel_block_kit_status(),
        "storage": {"message": "data dir present" if DATA_DIR.exists() else "data dir missing", "warning": None if DATA_DIR.exists() else "data dir missing"},
    }

@app.get("/api/ai/model-slots")
async def ai_model_slots_status():
    return _ai_model_slot_status()

@app.get("/api/menu/coverage")
async def menu_coverage_status():
    path = Path(__file__).resolve().parent / "config" / "menu_coverage.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"available": False, "error": str(exc)}
    return {"available": True, **data}

@app.get("/api/runtime-spine/status")
async def runtime_spine_status():
    spine_root = Path(__file__).resolve().parent / "runtime" / "spine"
    expected_files = [
        "event_bus.py", "runtime_state.py", "station_registry.py", "performer_registry.py",
        "performers/performer_state.py", "performers/locomotion.py", "performers/animation_authority.py",
        "performers/replication.py", "stations/base_station.py", "stations/camera_station.py",
        "stations/director_station.py", "stations/pub_station.py",
    ]
    missing = [rel for rel in expected_files if not (spine_root / rel).exists()]
    try:
        from runtime.spine import EventBus, PerformerRegistry, RuntimeState, StationRegistry
        from runtime.spine.performers.animation_authority import AnimationAuthority
        from runtime.spine.performers.locomotion import LocomotionSystem
        exported = [cls.__name__ for cls in (EventBus, PerformerRegistry, RuntimeState, StationRegistry, AnimationAuthority, LocomotionSystem)]
        import_ok = True
        error = ""
    except Exception as exc:
        exported = []
        import_ok = False
        error = f"{type(exc).__name__}: {exc or 'no detail'}"
    return {
        "available": import_ok and not missing,
        "import_ok": import_ok,
        "error": error,
        "missing_files": missing,
        "exported": exported,
        "capabilities": ["event_bus", "performer_registry", "station_registry", "locomotion", "animation_authority", "replication_scaffold"],
    }

async def _execute_pub_manager_recovery_action(action_id: str) -> Dict[str, Any]:
    """Execute only recovery actions this host can prove it performed."""
    if action_id == "program_audio.stop_all":
        if program_audio_state is None:
            raise HTTPException(503, "Program audio state unavailable")
        return {"action_id": action_id, "status": apply_audio_event(program_audio_state, {"action": "stop_all"})}

    if action_id == "animation.stop_all":
        if choreo_controller is None:
            raise HTTPException(503, "Choreography controller unavailable")
        await choreo_controller.stop()
        return {"action_id": action_id, "stopped": True}

    if action_id == "avatar.reset_pose":
        if performer_manager is None:
            raise HTTPException(503, "Avatar performer manager unavailable")
        await performer_manager.broadcast_dropout()
        return {"action_id": action_id, "reset": True, "performer_count": performer_manager.performer_count}

    if action_id == "mocap.pause":
        if mocap is None:
            raise HTTPException(503, "Mocap manager unavailable")
        await mocap.stop_stream()
        return {"action_id": action_id, "paused": True, "status": mocap.get_status()}

    if action_id == "room.reload_assets":
        if voxel_asset_manager is None:
            raise HTTPException(503, "Voxel asset manager unavailable")
        return {"action_id": action_id, **voxel_asset_manager.reload_asset_library()}

    if action_id == "recording.status":
        if recording is None:
            raise HTTPException(503, "Recording service unavailable")
        sessions = recording.list_sessions() if hasattr(recording, "list_sessions") else []
        normalized = [item if isinstance(item, dict) else item.to_dict() for item in (sessions or [])]
        return {"action_id": action_id, "sessions": normalized, "count": len(normalized)}

    if action_id == "assets.check_manifest":
        manifest_path = DATA_DIR / "avatars" / "manifest.json"
        if not manifest_path.exists():
            return {"action_id": action_id, "ok": False, "manifest_path": str(manifest_path), "error": "manifest_missing"}
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return {"action_id": action_id, "ok": False, "manifest_path": str(manifest_path), "error": f"{type(exc).__name__}: {exc}"}
        return {"action_id": action_id, "ok": True, "manifest_path": str(manifest_path), "entries": len(payload) if hasattr(payload, "__len__") else None}

    if action_id == "issue.export":
        if issue_report is None or build_snapshot is None:
            raise HTTPException(503, "Issue-report support unavailable")
        snapshot = build_snapshot(_pub_manager_raw_status())
        report = issue_report(snapshot)
        export_dir = DATA_DIR / "exports" / "pub_manager"
        export_dir.mkdir(parents=True, exist_ok=True)
        path = export_dir / f"issue_{int(time.time() * 1000)}.json"
        write_json(path, report)
        return {"action_id": action_id, "path": str(path), "report": report}

    if action_id == "ai.model_slots":
        return {"action_id": action_id, **_ai_model_slot_status()}

    if action_id == "ai.switchblade_status":
        return {"action_id": action_id, "status": await switchblade_status()}

    if action_id == "runtime.spine_status":
        return {"action_id": action_id, "status": await runtime_spine_status()}

    if action_id == "voxel.block_kit_status":
        return {"action_id": action_id, **_voxel_block_kit_status()}

    if action_id == "voxel.block_kit_preview":
        from modules.voxel_block_preview import preview_voxel_asset
        return {"action_id": action_id, "preview": preview_voxel_asset("stage_floor", {})}

    raise HTTPException(404, f"Recovery action is not implemented on this host: {action_id}")

@app.get("/api/pub-manager/safe-actions")
async def pub_manager_safe_actions():
    if not _HAS_PUB_MANAGER_RECOVERY or safe_actions is None:
        return {"available": False, "error": "Pub Manager recovery scaffold unavailable"}
    risky = approval_required_actions() if approval_required_actions is not None else []
    return {"available": True, "safe_actions": safe_actions(), "approval_required_actions": risky}

@app.get("/api/switchblade/status")
async def switchblade_status():
    from modules.pub_partner_chat import ROLE_TO_SLOT, chat_status
    from modules.switchblade_router import AUTO_ROLES, CREATIVE_TERMS, SUPPORT_TERMS, TECHNICAL_TERMS
    try:
        slot_status = chat_status(Path(__file__).resolve().parent)
    except Exception as exc:
        slot_status = {"available": False, "error": str(exc), "slots": {}}
    return {
        "available": True,
        "auto_roles": sorted(AUTO_ROLES),
        "manual_roles": sorted(role for role in ROLE_TO_SLOT if role not in AUTO_ROLES),
        "slot_status": slot_status,
        "signals": {
            "creative_terms": sorted(CREATIVE_TERMS),
            "technical_terms": sorted(TECHNICAL_TERMS),
            "support_terms": sorted(SUPPORT_TERMS),
        },
    }

@app.post("/api/switchblade/route-preview")
async def switchblade_route_preview(request: Request):
    from modules.pub_partner_chat import chat_status
    from modules.switchblade_router import decide_switchblade_role
    body = await _json_dict(request)
    decision = decide_switchblade_role(str(body.get("role") or "auto"), str(body.get("message") or ""))
    try:
        slots = chat_status(Path(__file__).resolve().parent).get("slots", {})
    except Exception:
        slots = {}
    return {"available": True, "decision": decision.to_dict(), "slot_status": slots.get(decision.slot, {})}
@app.get("/api/pub-manager/status")
async def pub_manager_status():
    if not _HAS_PUB_MANAGER_RECOVERY or build_snapshot is None:
        return {"available": False, "error": "Pub Manager recovery scaffold unavailable"}
    snapshot = build_snapshot(_pub_manager_raw_status())
    return {"available": True, **snapshot.to_dict(), "suggestions": suggest_recovery(snapshot)}

@app.post("/api/pub-manager/action")
async def pub_manager_action(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if not _HAS_PUB_MANAGER_RECOVERY or validate_action is None:
        raise HTTPException(503, "Pub Manager recovery scaffold unavailable")
    body = await _json_dict(request)
    action_id = str(body.get("action_id") or "").strip()
    result = validate_action(action_id)
    if result.get("requires_approval"):
        return {"ok": False, "result": result, "message": "Action requires explicit approval or is unknown."}
    from modules.pub_manager_recovery import interpret_execution_result
    import uuid
    operation_id = "recovery-" + uuid.uuid4().hex
    started_at = time.time()
    try:
        execution = await _execute_pub_manager_recovery_action(action_id)
        # The readback is part of this same dispatched operation. If it fails
        # after a write, retain correlation and require inspection before retry.
        if action_id == "assets.check_manifest":
            execution["postcondition"] = _action_observation(operation_id, action_id, execution.get("ok") is True,
                "The avatar manifest exists and parses as JSON; referenced assets were not rendered.",
                "filesystem_readback", {"manifest_readable": execution.get("ok") is True,
                                         "entries": execution.get("entries")})
        elif action_id == "issue.export":
            saved = json.loads(Path(execution["path"]).read_text(encoding="utf-8"))
            execution["postcondition"] = _action_observation(operation_id, action_id, saved == execution["report"],
                "The issue report was written and read back.", "filesystem_readback",
                {"report_matches": saved == execution["report"]})
        outcome = interpret_execution_result(execution, operation_id=operation_id, action_id=action_id,
                                             not_before=started_at)
    except Exception as exc:
        # A lost result can follow a real effect. Keep the operation identity and
        # require inspection; never turn that uncertainty into an automatic retry.
        outcome = interpret_execution_result(None, operation_id=operation_id, action_id=action_id,
            state="uncertain", error="The executor did not return a complete result.", not_before=started_at)
        code = exc.status_code if isinstance(exc, HTTPException) else 500
        detail = exc.detail if isinstance(exc, HTTPException) else "The command outcome is uncertain. Inspect the system before retrying."
        logger.warning("Recovery action %s did not return a result (%s)", action_id, type(exc).__name__)
        return JSONResponse(status_code=code, content={"ok": False, "detail": detail, "result": result,
            "outcome": outcome, "goal_verified": None, "actor": str(identity.get("user_id") or "director")})
    return {
        "ok": outcome["ok"],
        "result": result,
        "execution": execution,
        "outcome": outcome,
        "goal_verified": outcome["goal_verified"],
        "actor": str(identity.get("user_id") or "director"),
        "message": ("The observed result was verified." if outcome["goal_verified"] is True
                    else "The action failed." if outcome["state"] == "failed"
                    else "The action returned; its intended result has not been verified."),
    }
@app.get("/api/pub-manager/issue-report")
async def pub_manager_issue_report():
    if not _HAS_PUB_MANAGER_RECOVERY or issue_report is None or build_snapshot is None:
        return {"available": False, "error": "Pub Manager recovery scaffold unavailable"}
    snapshot = build_snapshot(_pub_manager_raw_status())
    return {"available": True, "report": issue_report(snapshot)}


@app.get("/general-chat", include_in_schema=False)
async def general_chat_page():
    return FileResponse(STATIC_DIR / "general_chat.html")

@app.get("/pub-partner-chat", include_in_schema=False)
async def pub_partner_chat_page():
    return FileResponse(STATIC_DIR / "pub_partner_chat.html")

@app.get("/api/pub-partner-chat/status")
async def pub_partner_chat_status():
    from modules.pub_partner_chat import chat_status
    try:
        return {"available": True, **chat_status(Path(__file__).resolve().parent)}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

@app.post("/api/pub-partner-chat/message")
async def pub_partner_chat_message(request: Request, identity=Depends(current_identity)):
    from modules.pub_partner_chat import chat_with_pub_partner
    if not identity.get('authenticated'):
        raise HTTPException(401, 'Sign in to use private partner chat')
    body = await _json_dict(request)
    body['user_id'] = bound_actor(request=request, identity=identity, explicit_value=body.get('user_id'),
                                  allow_privileged_override=False)
    return await chat_with_pub_partner(
        repo_root=Path(__file__).resolve().parent,
        data_dir=DATA_DIR,
        body=body,
        alex_bridge=alex_bridge,
        blackbox_witness=blackbox_witness,
        spine=request.app.state.pubpartner_spine,
    )


@app.get("/2i-v22", include_in_schema=False)
async def writers_room_v22_page():
    """Compatibility URL for the integrated v22 writer."""
    return FileResponse(Path(__file__).resolve().parent / "2i" / "writers-room-v22.html")


@app.get("/2i", include_in_schema=False)
@app.get("/writers-room", include_in_schema=False)
async def writers_room_page():
    return FileResponse(Path(__file__).resolve().parent / "2i" / "writers-room-v22.html")


@app.get("/2i/chat", include_in_schema=False)
async def twoi_chat_page():
    return FileResponse(STATIC_DIR / "twoi_chat.html")


@app.get("/2i/chat/archive", include_in_schema=False)
async def two_i_chat_archive_page():
    return FileResponse(STATIC_DIR / "twoi_chat_archive.html")


@app.get("/pubpartner", include_in_schema=False)
async def pubpartner_page():
    return FileResponse(STATIC_DIR / "pubpartner.html")

@app.get("/api/internal/room-conductor/status")
async def internal_room_conductor_status(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Internal-only Room Conductor diagnostics; not a guest character surface."""
    conductor = getattr(app.state, "room_conductor", None)
    if conductor is None:
        raise HTTPException(503, "Room Conductor not initialized")
    try:
        stats = conductor.get_stats() if hasattr(conductor, "get_stats") else {}
        return {
            "ok": True,
            "internal_only": True,
            "guest_visible": False,
            "character_slot": False,
            "bubble_context_provider": bool(getattr(conductor, "_bubble_summary_provider", None)),
            "jeremy_identity_vessel": getattr(app.state, "jeremy_vessel", None),
            "stats": stats,
        }
    except Exception as exc:
        raise HTTPException(500, f"Room Conductor status error: {exc}") from exc


# Unity Bridge API
# —

@app.get("/api/internal/pete/status")
async def internal_pete_status(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Internal e-PETE status alias; never a guest-visible character surface."""
    pete = getattr(app.state, "pete_enhanced", None)
    if pete is None:
        raise HTTPException(503, "Pete Enhanced not initialized")
    return pete.get_twin_engine_status()


@app.get("/api/internal/pete/diagnostics")
async def internal_pete_diagnostics(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Detailed internal diagnostics while preserving honest fallback state."""
    pete = getattr(app.state, "pete_enhanced", None)
    if pete is None:
        raise HTTPException(503, "Pete Enhanced not initialized")
    status = pete.get_twin_engine_status()
    return {
        "ok": True,
        "internal_only": True,
        "guest_visible": False,
        "status": status,
        "component_status": status.get("components", {}),
    }


@app.get("/api/internal/pete/runtime-components")
async def internal_pete_runtime_components(identity: Dict[str, Any] = Depends(require_role("mod"))):
    """Detected runtime pieces; file presence never implies runtime success."""
    pete = getattr(app.state, "pete_enhanced", None)
    if pete is None:
        raise HTTPException(503, "Pete Enhanced not initialized")
    return {
        "ok": True,
        "internal_only": True,
        "guest_visible": False,
        "components": pete.get_runtime_component_status(),
    }


@app.get("/api/unity/status")
async def unity_status():
    if unity_bridge is None:
        return {"available": False}
    return {"available": True, **unity_bridge.status()}


@app.get("/api/unity/world-brain")
async def unity_world_brain():
    """Snapshot of the shared world-state key/value store Unity reads from."""
    if unity_bridge is None or not hasattr(unity_bridge, "_world_brain"):
        return {"available": False, "keys": {}}
    snapshot = await unity_bridge._world_brain.snapshot()
    return {"available": True, "keys": snapshot}


# —
# MoCap API
# —

@app.get("/api/mocap/status")
async def mocap_status():
    if mocap is None:
        return {"available": False}
    try:
        s = mocap.get_status() if hasattr(mocap, "get_status") else {}
        return {"available": True, **s}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

@app.post("/api/mocap/start")
async def mocap_start(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    if mocap is None:
        raise HTTPException(503, "MoCap not available")
    body = await _json_dict(request)
    source_url = _bounded_text(body.get("source_url") or body.get("url") or "udp://127.0.0.1:9001", max_len=500)
    try:
        result = await mocap.start_stream(source_url)
        if not result:
            raise HTTPException(503, f"MoCap stream could not start from {source_url}")
        return {"ok": True, "source_url": source_url, "status": mocap.get_status()}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, str(exc))

@app.post("/api/mocap/stop")
async def mocap_stop(identity: Dict[str, Any] = Depends(require_role("mod"))):
    if mocap is None:
        raise HTTPException(503, "MoCap not available")
    try:
        await mocap.stop_stream()
        return {"ok": True, "status": mocap.get_status()}
    except Exception as exc:
        raise HTTPException(500, str(exc))


# —
# Frontend compatibility routes backed by current Reach runtime owners.
# Routes report unavailable state honestly when their owner is absent.
# —

@app.get("/api/health")
async def api_health_alias():
    """Comprehensive health check — some pages call /api/health instead of
    /health and expect subsystem counts plus AI provider key presence,
    not just a bare status flag."""
    return {
        "status": "ok",
        "version": "5.6.0",
        "timestamp": time.time(),
        "cameras": len(cameras.list_sources()) if cameras else 0,
        "ws_rooms": len(room_manager.list_rooms()) if room_manager else 0,
        "ai_providers": {
            "anthropic": bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("PUBCAST_ANTHROPIC_KEY")),
            "openai": bool(os.environ.get("OPENAI_API_KEY") or os.environ.get("PUBCAST_OPENAI_KEY")),
            "gemini": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("PUBCAST_GEMINI_KEY")),
        },
    }


@app.get("/api/agents")
async def list_agents():
    """conference.js lists agents/bots for the conference room."""
    if bot_manager is None:
        return {"agents": []}
    return {"agents": [
        {"agent_id": cfg.bot_id, "name": cfg.name, "display_name": cfg.name,
         "provider": cfg.provider, "active": True}
        for cfg in bot_manager.list_configs()
    ]}



@app.post("/api/session/register")
async def register_session_user(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    caller_id = _caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('user_id'), field_name='user_id', allow_privileged_override=True)
    user_id = _bounded_text(caller_id, max_len=120) or 'anon'
    display_name = _bounded_text(body.get('display_name') or user_id, max_len=120) or user_id
    session_id = _bounded_text(body.get('session_id') or f"session_{int(time.time())}", max_len=120)
    project_id = _bounded_text(body.get('project_id') or 'default', max_len=120)
    raw_host_user_id = _bounded_text(body.get('host_user_id'), max_len=120) or None
    host_user_id = raw_host_user_id
    if raw_host_user_id:
        # Host assignment may not contradict the caller unless a privileged token is present.
        host_user_id = bound_actor(request=request, identity=identity, explicit_value=raw_host_user_id, field_name='host_user_id')
    stored_user_state = read_json(DATA_DIR / "users" / f"{user_id}.json")
    care_profile = None
    if alex_little_one_enabled():
        from modules.alex_little_one.care_profile import normalize_care_profile
        care_profile = normalize_care_profile(body.get('care_profile'), stored_user_state.get('care_profile'))
    participant = session_runtime.register_participant(
        DATA_DIR,
        session_id=session_id,
        user_id=user_id,
        display_name=display_name,
        project_id=project_id,
        session_role=_bounded_string_list(body.get('session_role'), field_name='session_role'),
        project_role=_bounded_string_list(body.get('project_role'), field_name='project_role'),
        license_role=_bounded_text(body.get('license_role') or 'personal', max_len=40),
        host_user_id=host_user_id,
        credit_name=_bounded_text(body.get('credit_name') or display_name, max_len=120),
        presence_mode=_bounded_text(body.get('presence_mode') or 'avatar_static', max_len=40),
        availability=_bounded_text(body.get('availability') or 'available', max_len=40),
        creditable=bool(body.get('creditable', True)),
        care_profile=care_profile,
    )
    entry_context = await _alex_entry_context(
        identity=identity,
        user_id=user_id,
        session_id=session_id,
        project_id=project_id,
        room_id=participant.get('dressing_room_id', 'dressing_room'),
        display_name=display_name,
        metadata=body,
    )
    return {
        'ok': True,
        'participant': participant,
        'alex_bridge': entry_context['packet'],
        'jeremy_whisper': entry_context['jeremy_whisper'],
        'session_resurrection': entry_context['resurrection'],
    }


@app.get("/api/session/{session_id}/roster")
async def session_roster(session_id: str):
    return {'ok': True, 'session_id': session_id, 'participants': session_runtime.get_roster(DATA_DIR, session_id)}


def _may_read_own_context(identity: Dict[str, Any], user_id: str) -> bool:
    """Administrative participant actions do not grant another person's private context."""
    return bool(identity.get("authenticated") and identity.get("user_id") == user_id)


async def _alex_entry_context(
    *,
    identity: Dict[str, Any],
    user_id: str,
    session_id: str,
    project_id: str,
    room_id: str,
    display_name: str = "",
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build the Alex/Jeremy entry packet, preferring warm resurrection when available."""
    if not alex_bridge or not _may_read_own_context(identity, user_id):
        return {"packet": None, "jeremy_whisper": "", "resurrection": None}

    try:
        alex = alex_bridge.alex_for(user_id)
        resurrector = SessionResurrector(
            alex=alex,
            bridge=alex_bridge,
            memory_engine=memory_engine,
            data_dir=DATA_DIR,
        )
        context = await resurrector.resurrect(
            user_id=user_id,
            session_id=session_id,
            project_id=project_id,
            room_id=room_id,
            display_name=display_name,
        )
        bridge_whisper = alex_bridge.jeremy_whisper(user_id=user_id, session_id=session_id)
        return {
            "packet": context.packet,
            "jeremy_whisper": "\n\n".join(part for part in [bridge_whisper, context.whisper] if part),
            "resurrection": {
                "summary": context.summary,
                "memory_count": context.memory_count,
                "offline_mins": context.offline_mins,
                "whisper": context.whisper,
            },
        }
    except Exception as exc:
        logger.warning("Alex/Jeremy resurrection failed; using entry packet fallback: %s", exc)
        packet = alex_bridge.build_entry_packet(
            user_id=user_id,
            session_id=session_id,
            project_id=project_id,
            room_id=room_id,
            display_name=display_name,
            metadata=metadata,
        )
        return {
            "packet": packet,
            "jeremy_whisper": alex_bridge.jeremy_whisper(user_id=user_id, session_id=session_id),
            "resurrection": {"fallback": True, "error": str(exc)},
        }


if alex_little_one_enabled():
    @app.get("/api/session/{session_id}/public-role-policy")
    async def session_public_role_policy(session_id: str):
        return {'ok': True, 'session_id': session_id, 'policy': session_runtime.public_role_policy(DATA_DIR, session_id)}


    @app.post("/api/session/{session_id}/public-role/phrase")
    async def public_role_phrase(session_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        body = await _json_dict(request)
        user_id = _bounded_text(_caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('user_id') or request.headers.get('X-Client-Id'), field_name='user_id', allow_privileged_override=True), max_len=120) or 'anon'
        try:
            result = session_runtime.apply_public_role_phrase(
                DATA_DIR,
                session_id=_bounded_text(session_id, max_len=120),
                user_id=user_id,
                text=_bounded_text(body.get('text') or '', max_len=240),
            )
        except KeyError as exc:
            raise HTTPException(404, str(exc))
        user_file = DATA_DIR / "users" / f"{user_id}.json"
        user_state = read_json(user_file) if user_file.exists() else {"user_id": user_id}
        user_state["care_profile"] = result["care_profile"]
        write_json(user_file, user_state)
        return {'ok': True, 'session_id': session_id, 'user_id': user_id, **result}


    @app.post("/api/session/{session_id}/public-role/moderate")
    async def moderate_public_role_message(session_id: str, request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
        body = await _json_dict(request)
        target_user_id = _bounded_text(body.get('target_user_id'), max_len=120)
        result = session_runtime.moderate_public_role_message(
            DATA_DIR,
            session_id=_bounded_text(session_id, max_len=120),
            message=_bounded_text(body.get('message') or '', max_len=2000),
        )
        moderation = result.get('moderation', {})
        applied = "none"
        if target_user_id and not moderation.get('allowed', True) and governance:
            acting_user_id = _bounded_text(bound_actor(request=request, identity=identity, explicit_value=body.get('acting_user_id') or request.headers.get('X-Client-Id', 'system'), field_name='acting_user_id'), max_len=120)
            reason = "Alex Little One public role boundary violation: " + ", ".join(moderation.get('violations') or [])
            if moderation.get('action') == 'mute':
                governance.mute_user(target_user_id, acting_user_id, duration_seconds=300)
                applied = "muted"
            elif moderation.get('action') == 'remove':
                governance.ban_user(target_user_id, reason, acting_user_id)
                applied = "removed"
            else:
                applied = "warned"
        return {'ok': True, 'session_id': session_id, 'target_user_id': target_user_id, 'applied': applied, **result}


    @app.post("/api/session/{session_id}/public-role/owner-attempt")
    async def public_role_owner_attempt(session_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        body = await _json_dict(request)
        result = session_runtime.review_public_role_owner_attempt(
            DATA_DIR,
            session_id=_bounded_text(session_id, max_len=120),
            text=_bounded_text(body.get('text') or '', max_len=1000),
        )
        return {'ok': True, 'session_id': session_id, **result}


@app.post("/api/session/{session_id}/role")
async def update_session_role(session_id: str, request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    body = await _json_dict(request)
    target_user_id = _bounded_text(body.get('target_user_id'), max_len=120)
    if not target_user_id:
        raise HTTPException(400, 'target_user_id is required')
    session_role = _bounded_string_list(body.get('session_role'), field_name='session_role') if 'session_role' in body else None
    project_role = _bounded_string_list(body.get('project_role'), field_name='project_role') if 'project_role' in body else None
    try:
        participant = session_runtime.update_role(
            DATA_DIR,
            session_id=_bounded_text(session_id, max_len=120),
            acting_user_id=_bounded_text(bound_actor(request=request, identity=identity, explicit_value=body.get('acting_user_id') or request.headers.get('X-Client-Id', 'anon'), field_name='acting_user_id'), max_len=120),
            target_user_id=target_user_id,
            session_role=session_role,
            project_role=project_role,
            creditable=body.get('creditable'),
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc))
    private_reply = alex_bridge and _may_read_own_context(identity, participant.get('user_id'))
    bridge_packet = alex_bridge.current_packet(user_id=participant.get('user_id'), session_id=session_id) if private_reply else None
    return {'ok': True, 'participant': participant, 'alex_bridge': bridge_packet, 'jeremy_whisper': alex_bridge.jeremy_whisper(user_id=participant.get('user_id'), session_id=session_id) if private_reply else ''}


@app.get("/api/session/{session_id}/call-menu")
async def session_call_menu(session_id: str):
    return {'ok': True, 'session_id': session_id, 'contacts': session_runtime.call_menu(DATA_DIR, session_id)}


@app.post("/api/dressing-room/resolve")
async def resolve_dressing_room(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    caller_id = _caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('user_id') or request.headers.get('X-Client-Id'), field_name='user_id', allow_privileged_override=True)
    user_id = _bounded_text(caller_id, max_len=120) or 'anon'
    display_name = _bounded_text(body.get('display_name') or user_id, max_len=120) or user_id
    session_id = _bounded_text(body.get('session_id') or 'default', max_len=120)
    project_id = _bounded_text(body.get('project_id') or 'default', max_len=120)
    resolved = session_runtime.resolve_dressing_room(DATA_DIR, session_id=session_id, user_id=user_id, display_name=display_name, project_id=project_id)
    entry_context = await _alex_entry_context(
        identity=identity,
        user_id=user_id,
        session_id=session_id,
        project_id=project_id,
        room_id=resolved.get('dressing_room_id', 'dressing_room'),
        display_name=display_name,
        metadata=body,
    )
    return {
        'ok': True,
        **resolved,
        'alex_bridge': entry_context['packet'],
        'jeremy_whisper': entry_context['jeremy_whisper'],
        'session_resurrection': entry_context['resurrection'],
    }

@app.get("/api/dressing-room/security/status")
async def dressing_room_security_status(request: Request, project_id: str = 'default', session_id: str = 'default'):
    room_owner_id = request.headers.get('X-Client-Id', 'anon')
    status = dr_security.get_status(DATA_DIR, room_owner_id=room_owner_id, session_id=session_id)
    status.update({'ok': True, 'project_id': project_id, 'session_id': session_id, 'room_owner_id': room_owner_id})
    return status

@app.post("/api/dressing-room/security/code")
async def dressing_room_security_code(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    room_owner_id = _bounded_text(_caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('room_owner_id') or request.headers.get('X-Client-Id'), field_name='room_owner_id'), max_len=120) or 'anon'
    action = _bounded_text(body.get('action') or 'set', max_len=20).lower() or 'set'
    if action not in {'set', 'disable'}:
        raise HTTPException(status_code=400, detail='action must be set or disable')
    try:
        if action == 'disable':
            result = dr_security.disable_code(DATA_DIR, room_owner_id, _bounded_text(body.get('current_code') or body.get('code') or '', max_len=32))
        else:
            result = dr_security.set_code(DATA_DIR, room_owner_id, _bounded_text(body.get('code') or '', max_len=32))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    return {'ok': True, **result, 'room_owner_id': room_owner_id}

@app.post("/api/dressing-room/security/enter")
async def dressing_room_security_enter(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    room_owner_id = _bounded_text(body.get('room_owner_id') or request.headers.get('X-Client-Id', 'anon'), max_len=120) or 'anon'
    acting_identity = _bounded_text(_caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('acting_identity') or request.headers.get('X-Client-Id'), field_name='acting_identity', allow_privileged_override=True), max_len=120) or 'anon'
    return dr_security.attempt_entry(
        DATA_DIR,
        room_owner_id=room_owner_id,
        acting_identity=acting_identity,
        project_id=_bounded_text(body.get('project_id') or 'default', max_len=120),
        session_id=_bounded_text(body.get('session_id') or 'default', max_len=120),
        credential_type=_bounded_text(body.get('credential_type') or 'personal', max_len=40),
        code=_bounded_text(body.get('code'), max_len=32) or None,
        valid_routing=bool(body.get('valid_routing', True)),
        access_log=_string_list_field(body.get('accessed_files') or body.get('access_log') or [], 'access_log'),
    )


@app.post("/api/memory/events")
async def record_memory_event(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    body = await _json_dict(request)
    event = memory_engine.record_event(
        DATA_DIR,
        session_id=_bounded_text(body.get('session_id') or 'default', max_len=120),
        project_id=_bounded_text(body.get('project_id') or 'default', max_len=120),
        user_id=_bounded_text(_caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('user_id') or request.headers.get('X-Client-Id'), field_name='user_id', allow_privileged_override=True), max_len=120) or 'anon',
        room_id=_bounded_text(body.get('room_id') or 'unknown', max_len=120),
        feature_id=_bounded_text(body.get('feature_id') or '', max_len=120),
        event_type=_bounded_text(body.get('event_type') or 'interaction', max_len=80),
        summary=_bounded_text(body.get('summary') or '', max_len=1000),
        speaking_style=_bounded_text(body.get('speaking_style') or '', max_len=120),
        mood_trace=_bounded_text(body.get('mood_trace') or '', max_len=240),
        payload=_object_or_empty(body.get('payload'), field_name='payload'),
    )
    return {'ok': True, 'event': event}


@app.get("/api/memory/context")
async def get_memory_context(
    request: Request,
    session_id: str,
    project_id: str,
    room_id: str,
    user_id: Optional[str] = None,
    identity: Dict[str, Any] = Depends(current_identity),
):
    # SECURITY: previously `user_id` was a raw client-suppliable query param with
    # no auth dependency at all -- any caller could read another user's memory
    # context plus their Alex/Jeremy bridge packet and Jeremy whisper content by
    # simply passing that user's id. Scoped to the authenticated caller via the
    # same bound_actor() helper already used by /api/user/state above (no
    # privileged override -- a regular user cannot read someone else's context
    # just by holding a mod role either, since this is a private memory read,
    # not an administrative action).
    scoped_user_id = bound_actor(
        request=request, identity=identity, explicit_value=user_id,
        field_name="user_id", allow_privileged_override=False,
    )
    context = memory_engine.context_summary(DATA_DIR, session_id=session_id, project_id=project_id, user_id=scoped_user_id, room_id=room_id)
    if alex_bridge:
        context['alex_bridge'] = alex_bridge.current_packet(user_id=scoped_user_id, session_id=session_id)
        context['jeremy_whisper'] = alex_bridge.jeremy_whisper(user_id=scoped_user_id, session_id=session_id)
    return {'ok': True, 'context': context}

@app.post("/api/alex-jeremy/signal")
async def alex_jeremy_signal(request: Request, identity: Dict[str, Any] = Depends(require_role("mod"))):
    body = await _json_dict(request)
    if not alex_bridge:
        raise HTTPException(503, 'Alex/Jeremy bridge not initialized')
    user_id = _bounded_text(_caller_or_body_identity(request=request, identity=identity, explicit_value=body.get('user_id') or request.headers.get('X-Client-Id'), field_name='user_id', allow_privileged_override=True), max_len=120) or 'anon'
    packet = alex_bridge.signal_from_jeremy(
        user_id=user_id,
        session_id=_bounded_text(body.get('session_id') or 'default', max_len=120),
        room_state=_bounded_text(body.get('room_state') or 'stable', max_len=40),
        urgency=_bounded_text(body.get('urgency') or 'low', max_len=40),
        reason=_bounded_text(body.get('reason') or 'unspecified', max_len=240),
        payload=_object_or_empty(body.get('payload'), field_name='payload'),
    )
    private_reply = _may_read_own_context(identity, user_id)
    return {'ok': True, 'alex_bridge': packet if private_reply else None,
            'jeremy_whisper': alex_bridge.jeremy_whisper(user_id=user_id, session_id=body.get('session_id') or 'default') if private_reply else ''}


@app.get("/api/alex-jeremy/packet")
async def alex_jeremy_packet(
    request: Request,
    session_id: str,
    user_id: Optional[str] = None,
    identity: Dict[str, Any] = Depends(current_identity),
):
    # SECURITY: same IDOR class as /api/memory/context above -- previously a
    # raw client-suppliable user_id with zero auth dependency. Scoped to the
    # authenticated caller the same way.
    if not alex_bridge:
        raise HTTPException(503, 'Alex/Jeremy bridge not initialized')
    scoped_user_id = bound_actor(
        request=request, identity=identity, explicit_value=user_id,
        field_name="user_id", allow_privileged_override=False,
    )
    return {'ok': True, 'alex_bridge': alex_bridge.current_packet(user_id=scoped_user_id, session_id=session_id), 'jeremy_whisper': alex_bridge.jeremy_whisper(user_id=scoped_user_id, session_id=session_id)}

@app.get("/api/cast/characters")
async def list_cast_characters_route():
    return {"characters": [spec.model_dump() for spec in list_cast_characters()], "count": len(list_cast_characters())}


@app.get("/api/cast/characters/{character_id}")
async def get_cast_character_route(character_id: str):
    spec = get_cast_character(character_id)
    if not spec:
        raise HTTPException(404, f"Cast character '{character_id}' not found")
    return spec.model_dump()


@app.get("/api/avatars/me")
async def get_my_avatar(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """dressing.html / dressing.js — return the caller's persisted avatar profile."""
    client_id = bound_actor(request=request, identity=identity, explicit_value=request.headers.get("X-Client-Id"), field_name="X-Client-Id", allow_privileged_override=False)
    avatar = load_avatar(DATA_DIR, client_id)
    response = {"available": True, "user_id": client_id, **avatar_profile_view(avatar)}
    saved_mood = "mood" in (getattr(avatar, "metadata", {}) or {})
    if ethereal_mgr is not None:
        try:
            skin = ethereal_mgr.get_or_create_skin(client_id)
            # A mood the user saved wins; the live skin only fills in when none was saved.
            if not saved_mood:
                response["mood"] = getattr(skin, "mood", response["mood"])
            response["gesture"] = getattr(skin, "current_gesture", response["gesture"])
        except Exception:
            pass
    return response


@app.post("/api/avatars/me")
async def update_my_avatar(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """dressing.js — update caller's avatar skin and persisted profile."""
    client_id = bound_actor(request=request, identity=identity, explicit_value=request.headers.get("X-Client-Id"), field_name="X-Client-Id", allow_privileged_override=False)
    body = await _json_dict(request)
    existing = load_avatar(DATA_DIR, client_id)
    try:
        updated = apply_avatar_profile_update(existing, body)
    except AvatarProfileError as exc:
        raise HTTPException(422, str(exc)) from None
    try:
        avatar = save_avatar(DATA_DIR, client_id, updated)
    except OSError as exc:
        logger.exception("Avatar profile save failed for %s", client_id)
        raise HTTPException(503, "Avatar profile could not be saved") from exc
    if ethereal_mgr is not None:
        try:
            if "color" in body or "glow_color" in body:
                ethereal_mgr.set_color(client_id, avatar.glow_color)
            if "mood" in body:
                ethereal_mgr.set_mood(client_id, avatar.metadata.get("mood"))
        except Exception:
            pass
    return {"ok": True, "user_id": client_id, **avatar_profile_view(avatar)}


@app.get("/api/avatars/presets")
async def list_avatar_presets_route():
    """dressing.html — list available avatar presets."""
    return {"presets": [p.model_dump() for p in list_avatar_presets()]}


@app.post("/api/avatars/me/bake")
async def bake_my_avatar(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """dressing.js — bake a photo into a voxel avatar portrait."""
    client_id = bound_actor(request=request, identity=identity, explicit_value=request.headers.get("X-Client-Id"), field_name="X-Client-Id", allow_privileged_override=False)
    if not _HAS_SCULPTOR or Sculptor is None:
        return {"ok": False, "reason": "Sculptor not available — upload a photo when it is"}
    # Multipart photo upload
    try:
        import shutil
        form = await request.form()
        photo = form.get("photo") or form.get("file")
        if not photo or not hasattr(photo, "filename"):
            raise HTTPException(400, "photo file required")
        dest = DATA_DIR / "sculptures" / f"{client_id}_photo{__import__('pathlib').Path(photo.filename).suffix}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as f:
            shutil.copyfileobj(photo.file, f)
        sculptor = Sculptor(mode="webcam")
        result = sculptor.bake_from_photo(dest, client_id)
        if result is None:
            return {"ok": False, "reason": "No face detected in photo"}
        return {"ok": True, "bake": result}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, str(exc))


@app.get("/api/vod")
async def list_vod():
    """gallery.html — list completed recordings available for playback.
    gallery.html reads `d.files` (array of {name, url, ...}), so the
    per-session artifact list is flattened into playable file entries here."""
    if recording is None:
        return {"files": []}
    try:
        sessions = recording.list_sessions() if hasattr(recording, "list_sessions") else []
        files: List[Dict[str, Any]] = []
        for session in sessions:
            data = session.to_dict() if hasattr(session, "to_dict") else session
            if not isinstance(data, dict):
                continue
            for art in data.get("artifacts") or []:
                files.append({
                    "name": art.get("name"),
                    "url": f"/api/vod/{data['session_id']}/{art.get('name')}",
                    "format": art.get("format"),
                    "size_bytes": art.get("size_bytes"),
                    "session_id": data.get("session_id"),
                    "state": data.get("state"),
                    "ended_at": data.get("ended_at"),
                })
        return {"files": files, "count": len(files)}
    except Exception:
        return {"files": [], "count": 0}


@app.get("/api/vod/{session_id}/{artifact_name}")
async def vod_download(session_id: str, artifact_name: str):
    """Serve a single recorded artifact file for playback/download.
    Looks up the artifact by name within the session's own tracked artifact
    list (never builds a filesystem path from the raw request path), so
    there's no traversal risk."""
    if recording is None:
        raise HTTPException(503, "Recording service not available")
    try:
        session = recording.get_session(session_id)
    except Exception:
        raise HTTPException(404, "Recording session not found")
    for art in getattr(session, "artifacts", []):
        if art.name == artifact_name:
            try:
                await asyncio.to_thread(recording.verify_artifact, session, art)
            except OSError as exc:
                raise HTTPException(404, "Artifact file unavailable on disk") from exc
            except ValueError as exc:
                raise HTTPException(409, "Recording failed its integrity check") from exc
            return FileResponse(art.file_path, filename=art.file_path.name)
    raise HTTPException(404, "Artifact not found")


@app.get("/api/performer/status")
async def performer_status():
    """launch.html — overall performer/avatar pipeline health check."""
    return {
        "available":    True,
        "running":      bool(performer_manager and performer_manager._running),
        "ethereal":     _HAS_ETHEREAL and ethereal_mgr is not None,
        "evo":          _HAS_EVO and evo_orchestrator is not None,
        "mocap":        mocap is not None,
        "bridge":       voxel_bridge is not None,
        "voxel":        voxel_asset_manager is not None,
        "studio":       studio_control is not None,
        "ws_renderer":  __import__('pathlib').Path("bin/ws_renderer").exists(),
    }


@app.get("/api/me")
async def get_me(identity: Dict[str, Any] = Depends(current_identity)):
    """Current caller's normalized identity."""
    return identity


@app.get("/api/health/breakers")
async def health_breakers():
    """Circuit breaker status for every registered breaker."""
    from modules.circuit_breaker import all_breaker_stats
    return {"breakers": all_breaker_stats()}


@app.get("/api/jeremy/health")
async def jeremy_health():
    """Per-character health for every loaded Jeremy Cricket instance."""
    if not cricket_keeper:
        return {"available": False, "characters": []}
    return {"available": True, "characters": await cricket_keeper.health_all()}


@app.get("/api/audio/tts")
@app.post("/api/audio/tts")
async def audio_tts_alias(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
    """tts.js calls /api/audio/tts — proxy to the inference TTS endpoint."""
    if inference is None:
        raise HTTPException(503, "Inference not available")
    try:
        body = await _json_dict(request) if request.method == "POST" else {}
    except Exception:
        body = {}
    text = body.get("text", body.get("prompt", ""))
    voice = body.get("voice", "default")
    if not text:
        raise HTTPException(400, "text required")
    # Delegate to existing TTS handler
    result = await inference.tts(text=text, voice=voice) if hasattr(inference, "tts") else \
             {"audio_url": None, "text": text, "note": "TTS engine not configured"}
    return result


@app.get("/api/cameras/program/{source_id}")
async def get_program_camera(source_id: str):
    """switcher.js — get program camera state."""
    if cameras is None:
        raise HTTPException(503, "Camera manager not available")
    src = cameras.get(source_id)
    if src is None:
        raise HTTPException(404, f"Camera not found: {source_id}")
    return {"source_id": source_id, "is_program": cameras.get_program_source() and
            cameras.get_program_source().source_id == source_id}


@app.post("/api/cameras/program/{source_id}")
async def set_program_camera(source_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """switcher.js — set program camera."""
    if cameras is None:
        raise HTTPException(503, "Camera manager not available")
    ok = cameras.set_program_source(source_id)
    if not ok:
        raise HTTPException(404, f"Camera not found: {source_id}")
    if hub and not getattr(hub, "camera_events_bridged", False):
        await hub.broadcast_system_event({
            "type": "camera_switch",
            "payload": {"target": "program", "source_id": source_id}
        })
    if _HAS_PUBWORLD_ROUTER and push_production_state_to_pubworld:
        await push_production_state_to_pubworld({"camera": source_id})
    return {"ok": True, "program": source_id}


@app.get("/api/cameras/preview/{source_id}")
async def get_preview_camera(source_id: str):
    """switcher.js — get preview camera state."""
    if cameras is None:
        raise HTTPException(503, "Camera manager not available")
    src = cameras.get(source_id)
    if src is None:
        raise HTTPException(404, f"Camera not found: {source_id}")
    return {"source_id": source_id, "is_preview": cameras.get_preview_source() and
            cameras.get_preview_source().source_id == source_id}


@app.post("/api/cameras/preview/{source_id}")
async def set_preview_camera(source_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
    """switcher.js — set preview camera."""
    if cameras is None:
        raise HTTPException(503, "Camera manager not available")
    ok = cameras.set_preview_source(source_id)
    if not ok:
        raise HTTPException(404, f"Camera not found: {source_id}")
    if hub and not getattr(hub, "camera_events_bridged", False):
        await hub.broadcast_system_event({
            "type": "camera_switch",
            "payload": {"target": "preview", "source_id": source_id}
        })
    return {"ok": True, "preview": source_id}


# —
# WebSocket
# —

# — PubWorld 2.5D client WS —
# world.html connects here. It tracks which room the player is in client-side
# and sends room_change, ping, and hotspot action messages.

_pubworld_clients: dict[str, WebSocket] = {}
pubworld_private = PubWorldPrivate()      # walker sockets whose owner is verified, for private host notices

# — The doors of this PubCast place (modules/pubworld_doors.py): who may come in, knocking, and the host's answer —
from modules.pubworld_doors import (PubWorldDoors, create_doors_router, rooms_from_world,  # noqa: E402
                                    is_host as _door_host)
_door_rooms, _door_start = rooms_from_world(STATIC_DIR / "world" / "world.json")
# visitors arrive at the front of the place, not in the owner's private spawn (the dressing room)
pubworld_doors = PubWorldDoors(DATA_DIR, _door_rooms, arrival="monument" if "monument" in _door_rooms else _door_start)
_door_log: Optional[Any] = None                       # the host's tracker log (modules/host_control.py), set with the host router
_knock_sweeper: Optional["asyncio.Task[None]"] = None
_walker_spots: Dict[str, Tuple[str, str]] = {}        # person -> the (room, view) the other players were last shown them in
_asked_host: Dict[str, float] = {}                    # person -> when they last asked to speak with the host

# — The Nudge Connector Bridge (modules/nudge_bridge.py): AIs from their own apps walk, speak and are nudged here —
from modules.nudge_bridge import NudgeBridge, create_bridge_router, clean_text as _bridge_text  # noqa: E402
nudge_bridge = NudgeBridge(json.loads((STATIC_DIR / "world" / "world.json").read_text(encoding="utf-8")), DATA_DIR)


def _bridge_people_in(room: str) -> List[str]:
    """Everyone standing in a world room (any of its views) whose door is open to them: who hears what is said there."""
    out = []
    for u in pubworld_private.people():
        rec = pubworld_private.record(u)
        if rec and rec.get("room") == room and _walker_placed(u, rec):
            out.append(u)
    return out


def _bridge_hearers(room: str, speaker: str) -> List[str]:
    """Who hears `speaker` in a world room: everyone standing there, except anyone who muted them for themselves."""
    people = _bridge_people_in(room)
    if hub is None or not speaker:
        return people
    return [u for u in people if not hub.listener_hides(u, speaker)]


async def _bridge_disconnect(user: str, reason: str) -> int:
    """Close every walker link an AI has open (the owner took it off the guest list). Returns how many were closed."""
    closed = 0
    for sock in pubworld_private.sockets_of(user):
        try:
            await sock.send_text(json.dumps({"type": "bridge_ended", "reason": reason}))
        except Exception:
            pass
        try:
            await sock.close(code=4403)
            closed += 1
        except Exception:
            pass
    nudge_bridge.forget(user)
    return closed


def _bridge_observer(kind: str, room: Optional[str], message: Dict[str, Any]) -> None:
    """The hub's room chat, reaching the walkers in that room: what people, AIs and characters say there."""
    try:
        found = nudge_bridge.on_hub_event(kind, room, message)
    except Exception:
        logger.exception("bridge observer failed")
        return
    if not found:
        return
    rooms, event = found
    if event["user"] and pubworld_private.connected(event["user"]):      # a walker: the name the other players know
        event["name"] = pubworld_private.name_of(event["user"])
    if event.get("ai"):                                     # an AI's line is also spoken: made once here, fetched by each page
        event["voice"] = ai_voices.start(event["user"], event["text"])

    async def deliver() -> None:
        system = bool(((message.get("payload") or {}) if isinstance(message, dict) else {}).get("system"))
        for world_room in rooms:
            hearers = _bridge_people_in(world_room) if system else _bridge_hearers(world_room, event["user"])
            await pubworld_private.send(hearers, dict(event, room=world_room))
    try:
        asyncio.get_running_loop().create_task(deliver())
    except RuntimeError:
        pass


async def _bridge_nudge(live_room: str, hint: str) -> bool:
    return bool(bot_manager and await bot_manager.nudge(live_room, hint))


def _bridge_server_url(request: Request) -> str:
    return str(request.base_url).rstrip("/")


nudge_bridge.send = lambda users, event: pubworld_private.send(users, event)
nudge_bridge.people_in = _bridge_people_in

# Name tags (2026-12-09): the AI mark and the optional real name ride on each walker's public record; showing tags is each
# viewer's own choice on their own page, and the page draws them above the picture so PubCast's recorder never has them.
from modules.name_tags import NameTags, create_name_tag_router  # noqa: E402
from modules.ai_voices import AiVoices, create_ai_voice_router  # noqa: E402
ai_voices = AiVoices(lambda: getattr(app.state, "tts_engine", None))
name_tags = NameTags(DATA_DIR)
pubworld_private.tag_of = lambda user: {"ai": nudge_bridge.is_ai_account(user), "real_name": name_tags.shown_real_name(user)}


async def _name_tag_handle(user: str) -> str:
    """The name everyone already sees for this person: their PubCast display name, as the walker shows it."""
    try:
        prof = await userdb.get_profile_by_username(user)
    except Exception:
        prof = None
    return str((prof or {}).get("display_name") or user)


async def _name_tag_changed(user: str) -> None:
    """Someone changed what their tag shows: the people who can see them get the new record now."""
    rec = pubworld_private.record(user)
    if rec and _walker_placed(user, rec):
        await pubworld_private.send(_walker_viewers(user, rec["room"], rec.get("view", "")),
                                    dict(pubworld_private.public(rec), type="peer"))


def _door_note(person: str, kind: str, text: str) -> None:
    if _door_log is not None:
        try:
            _door_log.add(person, kind, text)
        except Exception:
            logger.exception("door log failed")


def _walker_placed(user: str, rec: Optional[Dict[str, Any]]) -> bool:
    """Standing somewhere other players may see: in a room, at a spot, and allowed through that room's door."""
    return bool(rec and rec.get("room") and rec.get("pos") is not None
                and pubworld_doors.may_be_in(user, pubworld_private.role(user), rec["room"]))


def _walker_viewers(user: str, room: str, view: str) -> List[str]:
    return [u for u in pubworld_private.neighbours(user, room, view) if _walker_placed(u, pubworld_private.record(u))]


async def _relay_walker(user: str, old: Optional[Dict[str, Any]], ws: WebSocket) -> bool:
    """Tell the other players in the same picture where this walker is now, and who leaves or joins whose picture.
    Returns True when the walker reported a room whose door is not open to them (nothing was relayed)."""
    if old is None:
        return False
    rec = pubworld_private.record(user)
    if rec is None:
        return False
    placed = _walker_placed(user, rec)
    spot_now = (rec["room"], rec["view"]) if placed else None
    spot_was = _walker_spots.get(user.casefold())
    if spot_now:
        _walker_spots[user.casefold()] = spot_now
    else:
        _walker_spots.pop(user.casefold(), None)
    if spot_was and spot_was != spot_now:
        await pubworld_private.send(_walker_viewers(user, *spot_was), {"type": "peer_left", "user": user})
    if not placed:
        return bool(rec.get("room")) and rec.get("pos") is not None and rec["room"] in pubworld_doors.rooms
    if spot_was != spot_now:                              # just arrived in this picture: who is already here
        peers = [pubworld_private.public(pubworld_private.record(u)) for u in _walker_viewers(user, *spot_now)]
        await ws.send_text(json.dumps({"type": "peers", "room": spot_now[0], "view": spot_now[1], "peers": peers}))
    await pubworld_private.send(_walker_viewers(user, *spot_now), dict(pubworld_private.public(rec), type="peer"))
    return False


def _door_hosts() -> List[str]:
    return [u for u in pubworld_private.people() if _door_host(pubworld_private.role(u))]


def _public_knock(kn: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "door_knock", "id": kn["id"], "user": kn["user"], "name": kn["name"], "door": kn["door"],
            "label": kn["label"], "at": kn["at"]}


async def _send_doors(users: Optional[List[str]] = None) -> None:
    for u in (pubworld_private.people() if users is None else users):
        await pubworld_private.send([u], pubworld_doors.view_for(u, pubworld_private.role(u)))


HOST_LINE = "hostline"                                # modules/chat_rooms.py: the hosts' background chat


async def _jeremy(text: str, actions: Optional[List[Dict[str, Any]]] = None, ref: str = "") -> None:
    """Jeremy announces something on the host line (never in a room guests, actors or crew can open)."""
    if hub is None:
        return
    try:
        await hub.post_system_message(HOST_LINE, text, actions=actions, ref=ref)
    except Exception:
        logger.exception("Jeremy could not post to the host line")


cricket_line: Optional[CricketLine] = None
cricket_roster = None          # modules/cricket_roster.CricketRoster, set at startup
jeremy_intake = None           # modules/jeremy_queue.JeremyIntake: Jeremy's inbox, set at startup
jeremy_cases = None            # modules/jeremy_cases.JeremyCases: Jeremy's case memory, set at startup
person_cases = None            # modules/person_cases.PersonCases: each person's case record, in Jeremy's vessel


def _jeremy_operating_context() -> Dict[str, Any]:
    """Observe existing owners without starting anything or copying their private payloads."""
    from modules.jeremy_operating_context import snapshot
    conductor = getattr(app.state, "room_conductor", None)
    owners = {
        "runtime": True, "hub": hub is not None, "renderer": pete_enhanced is not None,
        "room_conductor": conductor is not None and not getattr(conductor, "_stopping", False),
        "system_memory": system_memory is not None and getattr(system_memory, "_conn", None) is not None,
        "intake": jeremy_intake is not None, "case_library": jeremy_cases is not None,
        "authority": pub_manager_authority is not None, "audio": program_audio_state is not None,
        "recording": recording is not None, "motion": mocap is not None or performer_manager is not None,
        "performance": performance_manager is not None, "storage": DATA_DIR.is_dir(),
    }
    rows = {name: {"system": name, "initialized": initialized,
                   "available": None if initialized else False,
                   "reason": "owner_initialized" if initialized else "owner_absent"}
            for name, initialized in owners.items()}
    rows["runtime"].update(available=True, reason="state_read")
    readers = {
        "renderer": lambda: {"twin_health": pete_enhanced.get_twin_engine_status()["twin_engine_health"]},
        "room_conductor": lambda: {"watcher_count": conductor.get_stats()["rooms_watched"]},
        "audio": lambda: {"mix_sequence": program_audio_state.status()["mix_sequence"]},
        "performance": lambda: {"profile": performance_manager.active_profile},
    }
    def recording_state():
        sessions = recording.list_sessions()
        states = [item.get("state") if isinstance(item, dict) else getattr(item, "state", None)
                  for item in sessions]
        return {"session_count": len(sessions), "active_session_count": sum(
            str(getattr(state, "value", state)).lower() in {"active", "recording", "countdown"} for state in states)}
    readers["recording"] = recording_state
    if performer_manager is not None:
        readers["motion"] = performer_manager.tracking_status
    for name, read in readers.items():
        if not owners[name]:
            continue
        try:
            rows[name].update(facts=read(), reason="state_read")
        except Exception:
            rows[name].update(available=False, reason="read_failed")
    return snapshot(list(rows.values()))


def _system_check_line(context: Optional[Dict[str, Any]] = None, *, include_tracking_guidance: bool = False) -> str:
    from modules.jeremy_operating_context import summary
    return summary(context if context is not None else _jeremy_operating_context(),
                   include_tracking_guidance=include_tracking_guidance)


async def _jeremy_owner(identity: Dict[str, Any] = Depends(current_identity)) -> Dict[str, Any]:
    # Match the existing intake boundary, including when development auth is off.
    if not identity.get("authenticated"):
        raise HTTPException(401, "Sign in to read Jeremy's operating context and protocols.")
    if identity.get("role") != "owner":
        raise HTTPException(403, "Only the owner reads or changes Jeremy's protocols.")
    return identity


@app.get("/api/jeremy/operating-context")
async def jeremy_operating_context(identity: Dict[str, Any] = Depends(_jeremy_owner)):
    context = _jeremy_operating_context()
    return {"ok": True, "context": context, "summary": _system_check_line(context, include_tracking_guidance=True)}


@app.get("/api/jeremy/protocols")
async def jeremy_protocols_view(topic: str = "", scope: str = "global",
                               identity: Dict[str, Any] = Depends(_jeremy_owner)):
    if system_memory is None or getattr(system_memory, "_conn", None) is None:
        raise HTTPException(503, "Jeremy's protocol store is not running.")
    if not scope.strip() or len(scope) > 120 or len(topic) > 120:
        raise HTTPException(400, "Use a topic and scope of at most 120 characters.")
    history = await system_memory.get_protocol_history(topic or None, scope=scope)
    if topic:
        view = await system_memory.get_protocol_view(topic, scope=scope)
        return {"ok": True, "view": view, "history": history}
    topics = sorted({row["topic"] for row in history})
    return {"ok": True, "views": [await system_memory.get_protocol_view(name, scope=scope) for name in topics]}


@app.post("/api/jeremy/protocols")
async def jeremy_protocol_revision(request: Request, identity: Dict[str, Any] = Depends(_jeremy_owner)):
    from modules.system_memory import ProtocolRevisionConflict
    if system_memory is None or getattr(system_memory, "_conn", None) is None:
        raise HTTPException(503, "Jeremy's protocol store is not running.")
    body = await _json_dict(request)
    topic, content, scope = body.get("topic"), body.get("content", ""), body.get("scope", "global")
    operation, revision, targets = body.get("operation"), body.get("expected_revision"), body.get("target_ids", [])
    if not isinstance(topic, str) or not topic.strip() or len(topic) > 120 or not isinstance(content, str) \
            or len(content) > 20000 or not isinstance(scope, str) or not scope.strip() or len(scope) > 120:
        raise HTTPException(400, "Give a topic, scope and the exact protocol text (at most 20,000 characters).")
    if not isinstance(operation, str) or operation not in {"establish", "supplement", "replace", "retract", "archive", "clarify"} \
            or type(revision) is not int or revision < 0 or not isinstance(targets, list) \
            or any(type(target) is not int or target < 1 for target in targets):
        raise HTTPException(400, "Choose an operation, the revision you read and any target entry IDs.")
    try:
        entry_id = await system_memory.store_protocol(
            topic, content, operation=operation, target_ids=targets, scope=scope,
            expected_revision=revision, source="owner:" + str(identity["user_id"]),
            effective_from=body.get("effective_from"), effective_until=body.get("effective_until"))
    except ProtocolRevisionConflict as exc:
        raise HTTPException(409, {"message": "The protocol changed. Read it again before revising it.",
                                  "expected_revision": exc.expected_revision,
                                  "current_revision": exc.current_revision}) from None
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    return {"ok": True, "entry_id": entry_id,
            "view": await system_memory.get_protocol_view(topic, scope=scope)}


def _what_led_to(item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The case this intake item came from, for a trail of association (blueprint 9.3: "Every memory is a stepping
    stone to and from somewhere"): the Cricket case of the request itself, or else the same person's own request in
    the last day whose manual answer did not get them there (they tried the manual, it failed, then this came to
    Jeremy). Only the case's id is kept, never anyone's words. None when nothing led to it."""
    rid = item.get("report_id") or ""
    if jeremy_cases is None or cricket_line is None or not rid:
        return None
    # Only the private-line escalation producer (cricket_line.jeremy_cricket_reads)
    # uses this exact subject and receipt. Cadets, investigations, memory requests
    # and engine monitors also carry report IDs; those are different namespaces.
    from modules.jeremy_queue import CRICKET_REQUEST_SOURCE
    source = item.get("report_source") or "jeremy_cricket"
    if (item.get("sender") != "jeremy_cricket" or item.get("subject") != f"request {rid}"
            or source not in (CRICKET_REQUEST_SOURCE, "jeremy_cricket")
            or not any(report.get("source") == source and report.get("ref") == rid
                       for report in item.get("reports", []))):
        return None
    try:
        # Resolve the real request before its case; a retained case alone does not
        # establish that this item actually originated on the private line.
        user = cricket_line.about(rid)["user"]
        case = jeremy_cases.find("cricket", rid)
        if case is not None:
            return case
        since = time.time() - 86400
        for earlier in cricket_line.mine(user):
            if earlier["id"] == rid or (earlier.get("updated") or 0) < since:
                continue
            case = jeremy_cases.find("cricket", earlier["id"])
            if case and case["tries"] and case["tries"][-1]["result"] in ("red", "partial"):
                return case
    except CricketLineError as exc:
        if exc.status == 404:
            logger.warning("Cricket request provenance missing for Jeremy item %s", item.get("id"))
        else:
            logger.exception("What led to Jeremy's item %s could not be read", item.get("id"))
    except Exception:
        logger.exception("What led to Jeremy's item %s could not be read", item.get("id"))
    return None


async def _jeremy_rule_for(item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The protocol that applies to an intake item (modules/jeremy_protocols.py, 2026-12-15), read from his store: for
    automatic security, the rule its finding touches; for anything else, the rule the item's subject and summary are
    about (never anyone's own words: those are not in the intake). None when no rule applies."""
    try:
        from modules.jeremy_protocols import AUTO_SECURITY_TOPICS, held_rule, rule_topic
        subject = str(item.get("subject") or "")
        if subject.startswith("automatic security: "):
            topic = AUTO_SECURITY_TOPICS.get(subject[len("automatic security: "):].split(" ", 1)[0])
        else:
            topic = rule_topic(f"{subject} {item.get('summary') or ''}")
        return await held_rule(system_memory, topic)
    except Exception:
        logger.exception("Jeremy could not look up a rule for %s", item.get("id"))
        return None


async def _jeremy_dialogue_consult(user: str, report_id: str, brief: str, cards_only: bool = False) -> Dict[str, Any]:
    from modules.pub_partner_chat import consult_alex_for_scene
    return await consult_alex_for_scene(repo_root=Path(__file__).resolve().parent,
                                        spine=app.state.pubpartner_spine,
                                        user=user, report_id=report_id, brief=brief, cards_only=cards_only)


def _remember_jeremy_intake_case(item):
    if jeremy_cases is None:
        return
    try:
        origin = _what_led_to(item)
        jeremy_cases.open_intake(item, led_from=origin["id"] if origin else "")
    except Exception:
        logger.exception("Jeremy could not save intake case %s", item.get("id"))


async def _jeremy_first_look(item: Dict[str, Any]) -> None:
    """Something went into Jeremy's intake. For a failing system Jeremy runs the system check and keeps it with the
    item; either way he says on the host line that it is there (never anyone's words), for the owner to open."""
    alert = item.get("new", True) or item.get("urgency_raised")
    private = item.get("private_dialogue")
    _remember_jeremy_intake_case(item)
    if not alert and item.get("urgency") != "critical":
        return
    context = _jeremy_operating_context()
    if jeremy_intake is not None:
        jeremy_intake.attach_operating_context(item["id"], context)
        item = jeremy_intake.get(item["id"]) or item
        context = item.get("operating_context") or context
    note = _system_check_line(context) if item.get("urgency") == "critical" else ""
    rule = await _jeremy_rule_for(item)
    kept = note
    if rule is not None:                              # the rule he holds that applies, kept whole with the item
        kept = (note + " " if note else "") + f"The rule I hold on this ({rule['topic']}): {rule['content']}"
        note = (note + " " if note else "") + f"The rule I hold on it is {rule['topic'].replace('_', ' ')}."
    if kept and jeremy_intake is not None:
        try:
            current = jeremy_intake.get(item["id"])
            if current and (item.get("urgency") == "critical" or current["urgency"] != "critical"):
                jeremy_intake.attach_check(item["id"], kept)
        except Exception:
            logger.exception("Could not save intake check %s", item["id"])
    if private or not alert:
        return
    await _jeremy(f"{item['from']} put something in front of me ({item['urgency']}): {item['subject']}."
                  + (f" {note}" if note else "") + " The owner can open it under Cases in Jeremy.",
                  ref=item["id"])


async def _jeremy_case(line: str, item: Dict[str, Any]) -> Optional[str]:
    """A done intake item is closed in Jeremy's case memory (modules/jeremy_cases.py), in Jeremy's own store, where
    whole-copy cases live. If nothing was recorded as tried, what was done goes in as one try whose result is not
    known, so the course is remembered without claiming it worked."""
    if jeremy_cases is None:
        return None
    from modules.jeremy_cases import UNKNOWN
    case = jeremy_cases.open_intake(item)
    if not case["tries"] and item.get("outcome"):
        jeremy_cases.record_try(case["id"], item["outcome"], UNKNOWN, "marked done without a result", item.get("done_by", ""))
    return jeremy_cases.close(case["id"], line, closing_try=item.get("done_try"))["id"]


def _security_on_duty() -> bool:
    """Someone holds a position that answers security in an open session right now."""
    return bool(positions is not None and any("answer_security" in h["authorities"] for h in positions.holdings()))


async def _investigation_opened(found: Dict[str, Any]) -> None:
    """Said on the host line, with no one's name and no one's words."""
    await _jeremy(f"{len(found['people'])} different people reported what may be the same problem. Security is "
                  "looking into it: the checklist is under Looking into it in the Cricket panel.", ref=found["id"])


async def _auto_security_tells(finding: Dict[str, Any], words: str) -> None:
    """What automatic security noticed is said on the host line. With nobody on security duty it also goes to
    Jeremy Cricket's intake for Jeremy (the user: "if security, and if not security, Jeremy Cricket")."""
    on_duty = _security_on_duty()
    tail = (" Security can read it in the security log." if on_duty
            else " Nobody is on security duty, so it is with Jeremy.")
    if hub is not None:
        try:
            said = words if finding.get("acted") else "Automatic security: " + words
            await hub.post_system_message(HOST_LINE, said + tail,
                                          author="Automatic security", author_id="system_security")
        except Exception:
            logger.exception("automatic security could not post to the host line")
    if not on_duty and jeremy_intake is not None:
        item = jeremy_intake.raise_item("jeremy_cricket", f"automatic security: {finding['rule']} {finding['key']}"[:120],
                                        "important", words)
        if item.get("new") or item.get("urgency_raised") or item.get("summary_changed"):
            await _jeremy_first_look(item)


def _security_may_lift(identity: Dict[str, Any]) -> bool:
    """Who may undo what automatic security did with one press: the owner, staff accounts, and positions that answer
    security or may let people back in."""
    if not identity.get("authenticated"):
        return False
    user, role = str(identity["user_id"]), str(identity.get("role") or "guest")
    if role in ("owner", "admin", "mod"):
        return True
    return positions is not None and (positions.can(user, role, "answer_security") or positions.can(user, role, "unban"))


def _security_may_warn(identity: Dict[str, Any]) -> bool:
    """Who may send a drafted warning: whoever may send the system's warnings by hand (/api/governance/warn)."""
    if not identity.get("authenticated"):
        return False
    user, role = str(identity["user_id"]), str(identity.get("role") or "guest")
    if role in ("owner", "admin", "mod"):
        return True
    return positions is not None and (positions.can(user, role, "waiting_room") or positions.can(user, role, "boot"))


def _suggestion_related(suggestion: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The related events beside a draft, as security_log.related labels them. Addresses stay out."""
    from modules import security_log
    rows = security_log.related(governance.get_audit_log(1000), int(suggestion["anchor"]))
    return [{k: e.get(k) for k in ("log_id", "timestamp", "action", "actor_id", "target_id", "why")} for e in rows][:30]


async def _auto_security_considers(found: Dict[str, Any]) -> None:
    """Trouble with people: draft the next step on the discipline ladder and put it in front of the host. Never for
    the owner, a host or staff. It never sends anything itself: the user, 2026-12-13, "There's never going to be
    nobody there because the hosts always there otherwise nobody turns the program on." """
    from modules.positions import SYSTEM_WARNINGS
    target, anchor = found["target"], found["anchor"]
    if positions is None or security_holds is None or await _is_senior(target):
        return
    sent = positions.system_warnings_today(target)["sent"]
    if sent < len(SYSTEM_WARNINGS):
        level, text = sent + 1, SYSTEM_WARNINGS[sent]
        step = "Send the first warning" if level == 1 else "Send the second warning"
    else:
        level, text = None, ""
        step = ("They have had both warnings today. What comes next is the host's to choose: freeze them, send "
                "them to the waiting room, or boot them.")
    why = "Security's investigation traced a problem to this account and decided it was on purpose."
    drafted = security_holds.suggest(int(anchor["log_id"]), target, why, level, text, step)
    if drafted is None:
        return
    await _tell_host_line("Automatic security drafted a next step about someone. It is under Automatic security on "
                          "the Positions page with the related events, for the host to decide.")
    if not _security_on_duty() and jeremy_intake is not None:
        item = jeremy_intake.raise_item("jeremy_cricket", f"automatic security: draft {drafted['id']}", "important",
                                        "Automatic security drafted a next step for the host. " + why)
        if item.get("new") or item.get("urgency_raised") or item.get("summary_changed"):
            await _jeremy_first_look(item)


async def _send_drafted_warning(drafted: Dict[str, Any], identity: Dict[str, Any]) -> Dict[str, Any]:
    """Send a drafted warning on a person's one press. The warning's author in the log is automatic security, with
    the person who pressed beside it. Automatic security never sends one by itself."""
    from modules.security_holds import ACTOR, WARNING_SENT
    from modules.positions import PositionError
    target = drafted["target"]
    by = str(identity["user_id"])
    if await _is_senior(target):
        raise HTTPException(403, "Automatic security never acts against the owner, a host or staff.")
    if by.casefold() == target.casefold():
        raise HTTPException(400, "You can't warn yourself.")
    if not positions.may_act_on(by, identity.get("role"), target, await _role_of(target)):
        raise HTTPException(403, "That is the owner's call.")
    if governance.is_banned(target)[0]:
        raise HTTPException(409, "They are already out.")
    if positions.system_warnings_today(target)["sent"] + 1 != drafted["level"]:
        raise HTTPException(409, "Their warnings changed since this was drafted. Set it aside; a new draft will come "
                                 "if it happens again.")
    try:
        warning = positions.warn(target, ACTOR)
    except PositionError as exc:
        raise HTTPException(exc.status, exc.message) from None
    governance._audit(WARNING_SENT, ACTOR, target, f"suggestion={drafted['id']} level={warning['level']} "
                      f"pressed_by={by}")
    security_holds.decide(drafted["id"], "sent", by)
    delivered = await _deliver_discipline(target, warning)
    return {"level": warning["level"], "delivered": delivered}


async def _security_hold_lifted(hold: Dict[str, Any], identity: Dict[str, Any]) -> None:
    """After the one press: a quarantined file goes back where it was going, and the host line hears who undid it."""
    from modules.security_holds import QUARANTINE, SIGN_IN
    if hold["kind"] == SIGN_IN:
        from modules import auth_routes
        auth_routes.release_address(hold["key"])
    if hold["kind"] == QUARANTINE:
        name = dict(p.split("=", 1) for p in hold["detail"].split() if "=" in p).get("file", "")
        source = DATA_DIR / "quarantine" / Path(name).name
        if name and source.is_file():
            dest_dir = DATA_DIR / "imports"
            dest_dir.mkdir(parents=True, exist_ok=True)
            for _ in range(1000):
                dest = unique_child_path(dest_dir, source.name)
                try:
                    os.link(source, dest)
                    source.unlink()
                    break
                except FileExistsError:
                    continue
    await _tell_host_line(f"{identity['user_id']} undid what automatic security did: {hold['what'].lower()}.")


async def _tell_host_line(text: str) -> None:
    """Said on this copy's host line by the system."""
    if hub is None:
        return
    try:
        await hub.post_system_message(HOST_LINE, text, author="Security", author_id="system_security")
    except Exception:
        logger.exception("could not post to the host line")


async def _linked_send(method: str, url: str, headers: Dict[str, str], body: bytes):
    """A signed call to a linked copy. Never follows a redirect, so the call goes only where the owner linked."""
    import httpx
    async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
        r = await client.request(method, url, headers=headers, content=body)
    try:
        answer = r.json()
    except ValueError:
        answer = None
    return r.status_code, answer


async def _may_boot_here(identity: Dict[str, Any]) -> bool:
    """The owner, a moderator account, or someone holding a position with "boot" here right now, who isn't banned."""
    user, role = str(identity.get("user_id") or ""), identity.get("role")
    if role == "owner":
        return True
    if not user or governance.is_banned(user)[0]:
        return False
    return role in ("mod", "admin") or bool(positions is not None and positions.can(user, role, "boot"))


async def _boot_here(identity: Dict[str, Any], target: str, reason: str) -> None:
    """A boot on this copy, held to the same rules as the Boot button: the owner and staff protected, the warnings
    first for anyone acting through a position, and the host lets them back in."""
    actor, role = str(identity.get("user_id") or ""), identity.get("role")
    if target.casefold() == actor.casefold():
        raise HTTPException(400, "You can't boot yourself.")
    if positions is not None:
        if not positions.may_act_on(actor, role, target, await _role_of(target)):
            raise HTTPException(403, "Only the owner can do that to this person.")
        refusal = positions.ladder_refusal(actor, role, target)
        if refusal and role not in ("mod", "admin"):
            raise HTTPException(409, refusal)
    governance.ban_user(target, reason or "Booted", actor, BanType.SESSION)
    if hub is not None:
        asyncio.create_task(hub.broadcast_system_event({"type": "user_kicked", "payload": {"user_id": target}}))


async def _boot_from_link(link: Any, by: str, target: str, reason: str) -> None:
    """A boot pressed on a linked copy. This copy carries it out only if `by` may boot here too, under the same
    account name, given by this copy's own owner; and not against this copy's owner or staff. The warnings were
    given where the press was made."""
    # Only a position this copy's owner gave counts. An account name alone never carries an owner's or a moderator
    # account's power across a link, because two copies can have different people under the same name.
    if positions is None or governance.is_banned(by)[0] or not positions.can(by, None, "boot"):
        raise HTTPException(403, f"{by} hasn't been given the power to boot on this copy.")
    if not positions.may_act_on(by, None, target, await _role_of(target)):
        raise HTTPException(403, "Only this copy's owner can do that to this person.")
    governance.ban_user(target, (reason or "Booted") + f" (from linked copy {link['name']})", by, BanType.SESSION)
    if hub is not None:
        asyncio.create_task(hub.broadcast_system_event({"type": "user_kicked", "payload": {"user_id": target}}))


def _cadet_frame(source_id: str, assignment: Dict[str, Any]) -> Any:
    """A Cadet's framing step goes through the Camera Cadet runtime, the same as the owner's own framing route."""
    from modules.camera_cadet_runtime import CadetAssignment
    try:
        request = CadetAssignment(**assignment)
    except Exception as exc:                         # pydantic's own wording of a bad mark or framing
        raise ValueError(str(exc)) from None
    return app.state.camera_cadet.assign(source_id, request)


async def _cadet_tells_director(order_id: str, words: str) -> None:
    """A Cadet's order asked for something that isn't there: said on the host line, which the director reads."""
    await _jeremy(words, ref=order_id)


async def _cadet_asks(order_id: str, question_id: str, cadet: str, words: str, choices: List[str]) -> None:
    """A Cadet unsure in the middle of an order: Jeremy Cricket asks on the host line, one button for each choice. The
    director and the owner answer; anyone else's press is refused by the answer route itself."""
    from urllib.parse import quote
    answer = f"/api/cricket/cadets/{quote(cadet, safe='')}/answer"
    await _jeremy(words, ref=question_id, actions=[
        {"label": choice[:40], "post": answer, "body": {"question": question_id, "choice": i}}
        for i, choice in enumerate(choices)])


async def _cadet_to_jeremy(order_id: str, subject: str, words: str) -> None:
    """A part of the system stopped a Cadet. Cadets report to Jeremy Cricket, and Jeremy Cricket raises it to Jeremy."""
    if jeremy_intake is None:
        return
    from modules.jeremy_queue import CADET_ORDER_SOURCE
    item = jeremy_intake.raise_item("jeremy_cricket", subject, "important", words, report_id=order_id,
                                    report_source=CADET_ORDER_SOURCE)
    if item.get("new") or item.get("urgency_raised") or item.get("summary_changed") or item.get("report_added"):
        await _jeremy_first_look(item)


async def _cricket_maintenance_to_jeremy(incident_id: str, priority: str, evidence: Dict[str, Any]) -> str:
    from modules.jeeves_maintenance import SYMPTOMS
    from modules.jeremy_queue import MAINTENANCE_REPORT_SOURCE
    symptoms = ", ".join(SYMPTOMS[key].title for key in evidence["symptoms"])
    observed = ", ".join(f"{key}: {sample['state']}" for key, sample in evidence["last_observation"].items())
    summary = (f"Symptoms: {symptoms}. Jeeves at revision {evidence['assignment_revision']}: {observed}. "
               f"{evidence['finding']} See the current maintenance incident before proceeding.")
    item = await asyncio.to_thread(
        jeremy_intake.raise_item, "jeremy_cricket", f"maintenance incident {incident_id}", priority, summary, incident_id,
        incident_source=MAINTENANCE_REPORT_SOURCE, incident_ref=incident_id, report_source=MAINTENANCE_REPORT_SOURCE,
        once_per_report=True)
    if item["new"]:
        await _jeremy_first_look(item)
    return item["id"]


async def _e_pete_to_jeremy(
    subject: str, urgency: str, summary: str, *, incident_source: str = "", incident_ref: str = "",
    report_id: str = ""
) -> bool:
    """E-Pete reports an identified occurrence when its monitor knows one.

    Repeated health text alone is a report, not proof of an independent incident.
    Existing callers without provenance retain their report for owner review.
    """
    if jeremy_intake is None:
        return False
    item = jeremy_intake.raise_item(
        "e_pete", subject, urgency, summary, report_id=report_id,
        incident_source=incident_source, incident_ref=incident_ref,
    )
    if item.get("new") or item.get("urgency_raised") or item.get("summary_changed") or item.get("report_added"):
        await _jeremy_first_look(item)
    elif item.get("status") == "waiting":
        # A duplicate can be the first delivery after the case store recovered.
        # Reconcile the durable item without sending another Host Line alert.
        _remember_jeremy_intake_case(item)
    return True

positions: Optional[Positions] = None
_host_control: Any = None                      # who is in the waiting room right now (modules/host_control.py)
presence: Optional[Presence] = None


async def _role_of(user: str) -> str:
    """The account's role, used to protect the owner and staff from position holders."""
    if str(pubworld_private.role(user)) == "owner":      # signed in as the owner right now
        return "owner"
    try:
        prof = await userdb.get_profile_by_username(user)
    except Exception:                                    # if we can't tell, only the owner may act on them
        logger.exception("could not look up the account of %s", user)
        return "owner"
    return str((prof or {}).get("role") or "guest")


async def _account_people() -> List[Dict[str, str]]:
    """Everyone the host knows, under the name their sign-in carries (a visitor's is their own identity number)."""
    return [{"user": str(p["user_id"] if p.get("visiting") else p["username"]),
             "name": str(p.get("display_name") or p.get("username"))[:80], "role": str(p.get("role") or "guest")}
            for p in await userdb.list_profiles()]


async def _people_names() -> List[Tuple[str, List[str]]]:
    """The names each person can be called by in what someone writes."""
    out = []
    for p in await userdb.list_profiles():
        user = str(p["user_id"] if p.get("visiting") else p["username"])
        shown = str(p.get("display_name") or "")
        out.append((user, [n for n in (shown, str(p.get("username") or ""), (shown.split() or [""])[0]) if n]))
    return out


def _people_inside() -> List[Dict[str, str]]:
    return [{"user": u, "name": pubworld_private.name_of(u)} for u in pubworld_private.people()]


async def _is_senior(user: str) -> bool:
    role = await _role_of(user)
    return role == "owner" or role in STANDING_ACCOUNT_ROLES or bool(positions is not None and positions.held(user))


def _in_charge(room: str) -> Dict[str, Any]:
    if positions is None or presence is None:
        return {"title": "owner", "users": [], "sessions": []}
    return positions.in_charge(room, presence.present)


def _cricket_session_here(room: str) -> Optional[Tuple[str, str]]:
    """The session someone in `room` is in, for issuing their Cricket; None for the standing everyday one."""
    if positions is None:
        return None
    found = positions.session_for(room)
    return (found["id"], found["name"]) if found else None


def _cricket_viewer(identity: Dict[str, Any]) -> Viewer:
    user, role = str(identity["user_id"]), str(identity.get("role") or "guest")
    if presence is not None:
        presence.touch(user)
    if positions is None:
        return Viewer(user, is_owner=role == "owner")
    return Viewer(user, is_owner=role == "owner", reach=positions.reach(user, role))


def _cricket_may_send(user: str, role: str) -> Optional[str]:
    """Why this person may not start a report right now, or None."""
    if pubworld_doors.place_status(user, role) != "in":
        return "Your Cricket starts once you're inside. At the door, use Knock or Ask to speak with the host."
    return None


def _cricket_barred(user: str) -> bool:
    return bool(governance is not None and governance.is_banned(user)[0])


async def _cricket_name_of(user: str) -> str:
    try:
        prof = await userdb.get_profile_by_username(user)
    except Exception:
        prof = None
    return str((prof or {}).get("display_name") or user)[:40]


async def _cricket_changed(event: str, report_id: str, detail: Dict[str, Any]) -> None:
    """Something happened on a private line. Walker pages are only told that it did (never what was said): they read it
    again over HTTP, where their current sign-in decides what they may see. A new help request is also noted on
    the host line (which moderator accounts read), without the person's words and never when it concerns someone."""
    if cricket_line is None:
        return
    try:
        about = cricket_line.about(report_id)
        told = [about["user"]]
        for u in pubworld_private.people():
            viewer = _cricket_viewer_of(u, str(pubworld_private.role(u)))
            if u.casefold() != about["user"].casefold() and cricket_line.may_see(report_id, viewer):
                told.append(u)
        await pubworld_private.send(told, {"type": "cricket_changed", "id": report_id})
        if event == "new" and hub is not None and about["kind"] == "help" \
                and not about["concerning"] and not about["unclear"]:
            words = f"{about['name']}'s Cricket: {KIND_WORDS[about['kind']]}."
            if detail.get("grouped", 0) > 1:
                words += f" {detail['grouped']} help requests may be the same problem (not confirmed)."
            await hub.post_system_message(HOST_LINE, words + " Open the Cricket button to read and answer.",
                                          author="Jeremy Cricket", author_id="jeremy_cricket", ref=report_id)
    except Exception:                                    # the message is already saved; only the notice failed
        logger.exception("cricket line notice failed")


def _cricket_viewer_of(user: str, role: str) -> Viewer:
    """Like _cricket_viewer, for someone we are about to notify (this does not count as them being active)."""
    reach = positions.reach(user, role) if positions is not None else {}
    return Viewer(user, is_owner=role == "owner", reach=reach)


async def _jeremy_session_closed(session_id: str) -> bool:
    if jeremy_cases is None or cricket_roster is None or positions is None:
        return False
    try:
        return await asyncio.to_thread(jeremy_cases.retire_crickets, session_id, positions, cricket_roster)
    except Exception:
        logger.exception("Jeremy deferred Cricket retirement for %s", session_id)
        return False


async def _positions_changed() -> None:
    """Positions or boot notices changed: connected pages read them again."""
    await pubworld_private.send(pubworld_private.people(), {"type": "cricket_changed", "id": ""})


def _on_boot(ban: Any) -> None:
    """Every boot or ban, however it was decided, is told to whoever is in charge and to the owner."""
    if positions is None:
        return
    positions.record_boot(ban.ban_id, ban.user_id, ban.issued_by, ban.ban_type.value, ban.reason)
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:                                 # decided outside the server loop: pages see it on their timer
        return
    told = [u for u in pubworld_private.people()
            if str(pubworld_private.role(u)) == "owner" or positions.hears_of_boots(u)]
    loop.create_task(pubworld_private.send(told, {"type": "cricket_changed", "id": ""}))


def _may_hold(identity: Dict[str, Any]) -> bool:
    """Someone below admin who may use the waiting room: a position or a moderator account, and not themselves out."""
    return bool(positions is not None and not _cricket_barred(identity["user_id"])
                and positions.can(identity["user_id"], identity.get("role"), "waiting_room"))


async def _guard_hold(identity: Dict[str, Any], target: str, held_by: Optional[str]) -> None:
    """The same protection boots have: nobody but the owner acts on the owner, or overrides the owner's decision."""
    if positions is None:
        return
    if not positions.may_act_on(identity["user_id"], identity.get("role"), target, await _role_of(target)):
        raise HTTPException(403, "Only the owner can do that to this person.")
    frozen = governance.is_frozen(target)[1] if governance is not None and _is_held_still(target) else None
    for by in (held_by, frozen.frozen_by if frozen is not None else None):
        if by and identity.get("role") != "owner" and await _role_of(by) == "owner":
            raise HTTPException(403, "The owner made that decision. Only the owner can undo it.")


async def _bring_back(host: Any, identity: Dict[str, Any], target: str) -> None:
    await _guard_hold(identity, target, (host.timeouts.get(target.casefold()) or {}).get("by"))
    await host.end_timeout(identity["user_id"], target)


def _may_send_away(identity: Dict[str, Any], target: str) -> Optional[str]:
    """Why they can't be sent to the waiting room yet: both system messages come first."""
    if positions is None:
        return None
    return positions.ladder_refusal(str(identity.get("user_id") or ""), identity.get("role"), target)


def _is_held_still(user: str) -> bool:
    """Frozen by staff. (A host controlling an avatar also freezes it, but then the page must keep moving.)"""
    if governance is None:
        return False
    state = governance.is_frozen(user)[1]
    return state is not None and (state.pose_override or {}).get("mode") != "possession"


def _frozen_event(frozen: bool) -> Dict[str, Any]:
    return {"type": "host_freeze" if frozen else "host_unfreeze"}


def _warning_event(warning: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "host_warning", "id": warning["id"], "level": warning["level"], "text": warning["text"]}


async def _deliver_discipline(user: str, what: Dict[str, Any]) -> bool:
    """Put a system warning, a freeze or its end on that person's walking page. True when a page received it."""
    event = _frozen_event(what["frozen"]) if "frozen" in what else _warning_event(what)
    delivered = int(await pubworld_private.send([user], event))
    if delivered and "frozen" not in what:
        positions.warning_received(what["id"])
    if positions is not None:
        await _positions_changed()
    return bool(delivered)


def _on_hold(what: str, target: str, by: str = "", kind: str = "", warning: str = "", seconds: int = 0,
             reason: str = "", room: str = "", by_owner: bool = False) -> None:
    """Keep the waiting-room record (warnings, cool-downs) and tell whoever is in charge."""
    if positions is None:
        return
    if what == "seen":
        positions.wait_seen(target)
    elif what == "sent":
        if _is_held_still(target):                       # they are in the waiting room now, not frozen where they stood
            governance.unfreeze_avatar(target, by)
            asyncio.get_running_loop().create_task(pubworld_private.send([target], _frozen_event(False)))
        wait_id = positions.record_wait(target, by, kind, warning, seconds, room, reason, by_owner)
        positions.record_boot(wait_id, target, by, "talking" if kind == "talk" else "waiting", reason or warning)
        if kind == "talk" and cricket_line is not None:       # their private conversation with whoever comes to talk
            positions.set_talk_report(wait_id, cricket_line.open_talk(target, pubworld_private.name_of(target), room))
    else:
        positions.end_wait(target, by)
        if not _cricket_barred(target):                      # let go from a talking-to: they did not come back
            positions.mark_undone(target, by, waiting=True)
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:                                 # outside the server loop: pages see it on their timer
        return
    staff = [u for u in pubworld_private.people()         # the person in the waiting room gets only their own events
             if u.casefold() != target.casefold()
             and (str(pubworld_private.role(u)) == "owner" or positions.hears_of_boots(u)
                  or positions.can(u, pubworld_private.role(u), "waiting_room"))]
    loop.create_task(pubworld_private.send(staff, {"type": "cricket_changed", "id": ""}))


# ---- the talking-to: someone waits until the host, or someone the host appoints, has talked with them ------------
LAST_WARNING_LINE = "This is your last warning. If this continues, you're going to be permanently banned."  # Josie's words
LET_GO_REASON = "Banned for 24 hours, not permanently."
# The user, 2026-12-13, asked whether a let-go should end at midnight or last a full day: "24 hours".
LET_GO_HOURS = 24.0


def _in_waiting_room(user: str) -> bool:
    return bool(_host_control is not None and user.casefold() in _host_control.timeouts)


def _may_talk_report(report_id: str, user: str, is_owner: bool) -> bool:
    """Who may read and answer one talking-to conversation."""
    if positions is None:
        return is_owner
    talk = positions.talk_by_report(report_id)
    if talk is None or _cricket_barred(user) or _in_waiting_room(user):
        return False
    return positions.may_talk(user, "owner" if is_owner else None, talk)


async def _talks_for(host: Any, identity: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The open talking-tos this person may hold or hand to someone."""
    if positions is None:
        return []
    user, role = str(identity["user_id"]), identity.get("role")
    if _cricket_barred(user) or _in_waiting_room(user):
        return []
    out = []
    for talk in positions.open_talks():
        decides = positions.may_talk(user, role, talk)
        appoints = (talk["user_key"] != user.casefold()
                    and (role == "owner" or (not talk["owner_sent"] and positions.hosts_talks(user, role))))
        if not (decides or appoints):
            continue
        out.append({"user": talk["user"], "name": await _cricket_name_of(talk["user"]), "since": talk["at"],
                    "by_name": await _cricket_name_of(talk["sent_by"]), "note": talk["warning"] or talk["reason"],
                    "report": talk["talk_report"], "appointee": talk["appointee"],
                    "appointee_name": await _cricket_name_of(talk["appointee"]) if talk["appointee"] else "",
                    "may_decide": decides, "may_appoint": appoints,
                    "last_warning": positions.warnings_today(talk["user"])["last_warning"]})
    return out


async def _appoint_talk(identity: Dict[str, Any], target: str, appointee: str) -> None:
    user, role = str(identity["user_id"]), identity.get("role")
    talk = positions.open_talk(target)
    if talk is None:
        raise HTTPException(404, "They are not waiting for a talking-to.")
    if (_in_waiting_room(user) or talk["user_key"] == user.casefold()
            or not (role == "owner" or (not talk["owner_sent"] and positions.hosts_talks(user, role)))):
        raise HTTPException(403, "Only the host or the owner can appoint someone to hold this talking-to.")
    if appointee.casefold() == talk["user_key"]:
        raise HTTPException(400, "Nobody can hold their own talking-to.")
    if _cricket_barred(appointee) or _in_waiting_room(appointee):
        raise HTTPException(409, "They can't take this on right now.")
    if not positions.may_act_on(appointee, await _role_of(appointee), talk["user"], await _role_of(talk["user"])):
        raise HTTPException(400, "They can't act on that person. The owner can.")
    positions.appoint(talk["user"], appointee, user)
    await pubworld_private.send([appointee], {"type": "cricket_changed", "id": talk["talk_report"]})


async def _decide_talk(host: Any, identity: Dict[str, Any], target: str, outcome: str) -> None:
    """Let them in (it was a glitch, or with a last warning), or let them go: banned for 24 hours."""
    user, role = str(identity["user_id"]), identity.get("role")
    first = positions.open_talk(target)
    if first is None:
        raise HTTPException(404, "They are not waiting for a talking-to.")
    if not positions.may_talk(user, role, first) or _in_waiting_room(user):
        raise HTTPException(403, "Only the host, or someone the host or owner appoints, can end this talking-to.")
    if not positions.may_act_on(user, role, first["user"], await _role_of(first["user"])):
        raise HTTPException(403, "Only the owner can do that to this person.")
    name = await _cricket_name_of(user)
    talk = positions.open_talk(target)                       # looked at again: nothing below waits on anything
    if talk is None or talk["id"] != first["id"]:
        raise HTTPException(409, "That talking-to has already ended.")
    person, report = talk["user"], talk["talk_report"]
    governance._audit("TALK_" + outcome.upper(), user, person, f"talking_to={talk['id']}")
    if cricket_line is not None and report:
        if outcome == "last_warning":                        # kept in their conversation, so they can read it again
            reach = positions.reach(user, role)
            try:
                cricket_line.reply(report, Viewer(user, is_owner=role == "owner", reach=reach), name, LAST_WARNING_LINE)
            except CricketLineError:
                logger.warning("the last warning could not be added to a full conversation")
        cricket_line.end_talk(report, user)
    positions.settle_talk(person, user, outcome)
    if outcome == "let_go" and not governance.is_banned(person)[0]:      # never shorten a ban already standing
        governance.ban_user(person, LET_GO_REASON, user, BanType.TEMPORARY, LET_GO_HOURS)
        if hub is not None:
            asyncio.create_task(hub.broadcast_system_event({"type": "user_banned", "payload": {"user_id": person}}))
    if (host.timeouts.get(person.casefold()) or {}).get("kind") == "talk":
        await host.end_timeout(user, person, talked=True, tell=False)
    if outcome != "let_go":
        back = {"type": "host_timeout_end", "room": talk["room"]}
        if outcome == "last_warning":
            back["text"] = LAST_WARNING_LINE
        await pubworld_private.send([person], back)
    if report and cricket_line is not None:
        await _cricket_changed("closed", report, {})
    await _positions_changed()


def _knock_words(kn: Dict[str, Any]) -> str:
    where = "" if kn["door"] == "_place" else f" of {kn['label']}"
    return f"{kn['name']} is at the door{where} requesting to enter. Shall we let them in?"


async def _knock_over(kn: Dict[str, Any], outcome: str, by: str = "") -> None:
    """A knock has ended (let in, refused, unanswered, or the visitor left): tell the visitor and every host."""
    if outcome != "left":
        result = {"type": "knock_result", "result": outcome, "door": kn["door"], "label": kn["label"]}
        if outcome == "refused" and kn.get("note"):
            result["note"] = kn["note"]                 # the host's note goes to the visitor alone
        await pubworld_private.send([kn["user"]], result)
    await pubworld_private.send(_door_hosts(), {"type": "door_knock_done", "id": kn["id"], "outcome": outcome, "by": by})
    if outcome == "in":
        await _send_doors([kn["user"]])
    said = {"in": f"{kn['name']} is in" + (f", let in by {by}." if by else "."),
            "refused": f"{kn['name']} was turned away" + (f" by {by}" if by else "") + (" with a note." if kn.get("note") else "."),
            "no_answer": f"Nobody answered {kn['name']} in time; they were told nobody is answering.",
            "left": f"{kn['name']} left the door."}.get(outcome)
    if said:
        await _jeremy(said, ref=kn["id"])
    _door_note(kn["user"], "door", f"knocked at {kn['label']}: {outcome}" + (f" by {by}" if by else ""))


async def _sweep_knocks() -> None:
    while pubworld_doors.pending():
        await asyncio.sleep(5.0)
        for kn in pubworld_doors.expire():
            await _knock_over(kn, "no_answer")


def _start_knock_sweeper() -> None:
    global _knock_sweeper
    if _knock_sweeper is None or _knock_sweeper.done():
        _knock_sweeper = asyncio.get_running_loop().create_task(_sweep_knocks())


async def _doors_changed(kind: str, detail: Dict[str, Any]) -> None:
    """After the host changes a door or answers a knock: every walker learns its doors again, and anyone now outside a
    room they are standing in stops being shown to the others there."""
    if kind == "answer":
        await _knock_over(detail, "in" if detail.get("let_in") else "refused", str(detail.get("by") or ""))
        return
    await _send_doors()
    for u in pubworld_private.people():
        spot = _walker_spots.get(u.casefold())
        if spot and not _walker_placed(u, pubworld_private.record(u)):
            _walker_spots.pop(u.casefold(), None)
            await pubworld_private.send(_walker_viewers(u, *spot), {"type": "peer_left", "user": u})
    _door_note(str(detail.get("by") or "host"), "doors", f"{kind}: " + json.dumps({k: v for k, v in detail.items() if k != "by"}))


async def _walker_verified(ws: WebSocket, user: str, role: Optional[str]) -> None:
    """A walker has proved who they are: their name for the other players, their doors, and (a host) the knocks waiting."""
    pubworld_private.register(user, ws, role)
    try:
        prof = await userdb.get_profile_by_username(user)
    except Exception:
        prof = None
    pubworld_private.set_name(user, (prof or {}).get("display_name") or user)
    await ws.send_text(json.dumps(pubworld_doors.view_for(user, role)))
    if _door_host(role):
        for kn in pubworld_doors.pending():
            await ws.send_text(json.dumps(_public_knock(kn)))

def _where_they_were(user: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """A frozen walker's report, with the place and movement replaced by the last ones the host had."""
    last = pubworld_private.record(user)
    if not last:
        return data
    return dict(data, room=last.get("room"), view=last.get("view"), pos=last.get("pos"), vx=0, vy=0, moving=False)


async def _walker_banned(ws: WebSocket, user_id: str) -> bool:
    """A banned person may not stay on the walker: tell them (with the reason the host gave) and close the socket."""
    if governance is None:                                # no ban store running (an app built without its startup), as
        return False                                      # every other socket here treats it: `if governance and user_id`
    banned, reason = governance.is_banned(user_id)
    if not banned:
        return False
    try:
        await ws.send_text(json.dumps({"type": "banned", "reason": str(reason or "")[:512]}))
    except Exception:
        pass
    try:
        await ws.close(code=4403)
    except Exception:
        pass
    return True


async def _replay_host_state(ws: WebSocket, user_id: str) -> None:
    """A page that was reloaded or reconnected during a possession or a timeout must not come back free."""
    for event in (pubworld_private.pending_for(user_id) if pubworld_private.pending_for else []):
        await ws.send_text(json.dumps(event))
    if _is_held_still(user_id):                           # reloading does not unfreeze
        await ws.send_text(json.dumps(_frozen_event(True)))
    if positions is not None:                             # a warning sent while they were away
        for warning in positions.unreceived_warnings(user_id):
            await ws.send_text(json.dumps(_warning_event(warning)))
            positions.warning_received(warning["id"])


# Live voice on the walking page (2026-12-09): people in the same room hear each other. See modules/walker_voice.py.
from modules.walker_voice import WalkerVoice  # noqa: E402


def _voice_who(token: str):
    payload = auth_module.decode_access_token(token) if token else None
    user = str((payload or {}).get("sub") or "").strip()
    return (user, str(payload.get("role") or "guest")) if user else None


def _voice_room(user: str) -> Optional[str]:
    rec = pubworld_private.record(user)
    return rec["room"] if _walker_placed(user, rec) else None


walker_voice = WalkerVoice(
    authenticate=_voice_who,
    banned=lambda user: governance.is_banned(user) if governance is not None else (False, ""),
    room_of=_voice_room,
    hearers=_bridge_hearers,
    refusal=lambda user: hub.chat_refusal(user) if hub is not None else "",
)


@app.websocket("/pubworld/voice")
async def pubworld_voice(ws: WebSocket):
    """Live voice between people standing in the same room. The first message is {"type":"auth","token":...,
    "codec":"mulaw16k"}; after that, binary frames: u32 sequence, u8 codec (1 = mu-law), 16 kHz samples."""
    origin, host_header = ws.headers.get("origin"), ws.headers.get("host")
    if origin and origin not in {f"http://{host_header}", f"https://{host_header}"}:
        await ws.close(code=1008, reason="Same-origin voice only")
        return
    await walker_voice.serve(ws)


@app.websocket("/pubworld/ws/{client_id}")
async def pubworld_ws(ws: WebSocket, client_id: str):
    """PubWorld live channel with an in-band JWT handshake when auth is enforced.

    Native browser WebSockets cannot attach an Authorization header.  Tokens are
    deliberately kept out of the URL (where proxies/history may retain them):
    secured Reach requires the first client message to be
    ``{"type":"auth","token":...}`` before any production state is revealed.
    """
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", client_id):
        await ws.close(code=1008, reason="Invalid PubWorld client identifier")
        return

    await ws.accept()
    actor_id = client_id
    verified = False                                      # becomes true only when a valid token has proved who this is
    role: Optional[str] = None                            # the role the proving token carries
    probe, probe_id = None, 0                             # the host's own round-trip timing: (id, sent at)
    move_budget, move_at = 10.0, time.monotonic()         # quick position updates: bursts of 10, then 25 a second at most
    told_closed = 0.0                                     # when this page was last told the room it reports is not open to it

    if auth_enforced():
        try:
            raw_auth = await asyncio.wait_for(ws.receive_text(), timeout=8.0)
            auth_message = json.loads(raw_auth)
        except (asyncio.TimeoutError, ValueError, TypeError, json.JSONDecodeError):
            await ws.send_text(json.dumps({"type": "auth_error", "message": "Authentication required"}))
            await ws.close(code=4401)
            return
        if not isinstance(auth_message, dict) or auth_message.get("type") != "auth":
            await ws.send_text(json.dumps({"type": "auth_error", "message": "Authentication required"}))
            await ws.close(code=4401)
            return
        payload = auth_module.decode_access_token(str(auth_message.get("token") or ""))
        if not payload:
            await ws.send_text(json.dumps({"type": "auth_error", "message": "Invalid or expired token"}))
            await ws.close(code=4401)
            return
        actor_id = str(payload.get("sub") or "").strip()
        role = str(payload.get("role") or "guest")
        if not actor_id:
            await ws.send_text(json.dumps({"type": "auth_error", "message": "Invalid token identity"}))
            await ws.close(code=4401)
            return
        await ws.send_text(json.dumps({"type": "auth_ok", "user_id": actor_id}))

    if auth_enforced() and await _walker_banned(ws, actor_id):
        return
    if client_id in _pubworld_clients:
        await ws.close(code=1008, reason="PubWorld client identifier already in use")
        return
    _pubworld_clients[client_id] = ws
    if auth_enforced():                                   # the handshake above proved who this is
        verified = True

    welcome_payload: dict = {"type": "welcome", "payload": {}}
    if hub:
        welcome_payload["payload"]["production_state"] = hub.get_production_state()
    await ws.send_text(json.dumps(welcome_payload))
    if verified:
        await _walker_verified(ws, actor_id, role)
        await _replay_host_state(ws, actor_id)

    try:
        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
            except Exception:
                continue
            if not isinstance(data, dict):
                await ws.send_text(json.dumps({"type": "error", "message": "Expected an event object"}))
                continue
            msg_type = data.get("type", "")

            if verified and await _walker_banned(ws, actor_id):         # banned while connected: out within one message (presence arrives every 2 s)
                break

            if msg_type == "auth":
                # a valid token in-band proves who this socket is, with or without enforced auth; a bad one proves nothing
                proof = auth_module.decode_access_token(str(data.get("token") or "")) if data.get("token") else None
                proven = str((proof or {}).get("sub") or "").strip()
                if proven and (not verified or proven.casefold() == actor_id.casefold()):     # once proved, a socket cannot become someone else
                    actor_id = proven
                    newly = not verified
                    role = str((proof or {}).get("role") or "guest")
                    verified = True
                    if await _walker_banned(ws, actor_id):
                        break
                    await ws.send_text(json.dumps({"type": "auth_ok", "user_id": actor_id}))
                    await _walker_verified(ws, actor_id, role)
                    if newly:
                        await _replay_host_state(ws, actor_id)
                    continue
                await ws.send_text(json.dumps({"type": "auth_ok", "user_id": actor_id}))
            elif msg_type == "ping":
                await ws.send_text(json.dumps({"type": "pong"}))
            elif msg_type == "presence" and verified:
                # where this verified walker is and how it is doing; the host's roster is built from these, and the
                # other players in the same picture are told where this one is
                if _is_held_still(actor_id):                  # frozen: whatever the page says, they have not moved
                    data = _where_they_were(actor_id, data)
                if await _relay_walker(actor_id, pubworld_private.update_presence(actor_id, data), ws) and time.monotonic() - told_closed > 5.0:
                    told_closed = time.monotonic()
                    await ws.send_text(json.dumps(dict(pubworld_doors.view_for(actor_id, role), type="door_closed", room=str(data.get("room") or ""))))
                if probe is None or time.monotonic() - probe[1] > 5.0:
                    probe_id += 1; probe = (probe_id, time.monotonic())
                    await ws.send_text(json.dumps({"type": "rtt_ping", "id": probe_id}))
            elif msg_type == "rtt_pong" and verified and probe is not None and data.get("id") == probe[0]:
                pubworld_private.set_rtt(actor_id, (time.monotonic() - probe[1]) * 1000.0); probe = None
            elif msg_type == "room_change":
                room_id = data.get("room", "")
                logger.debug("PubWorld client %s (%s) entered room %s", client_id, actor_id, room_id)
                await ws.send_text(json.dumps({"type": "room_ack", "room": room_id}))
            elif msg_type == "hotspot":
                from modules.pubworld_hotspots import ACTION_HANDLERS
                action = data.get("action", "")
                action_data = data.get("data", {})
                handler = ACTION_HANDLERS.get(action)
                if handler:
                    try:
                        result = handler(actor_id, data.get("room", ""), action_data)
                        await ws.send_text(json.dumps({"type": "hotspot_result", **result}))
                    except Exception as exc:
                        await ws.send_text(json.dumps({"type": "hotspot_result", "status": "error", "message": str(exc)}))
                else:
                    await ws.send_text(json.dumps({"type": "hotspot_result", "status": "unknown_action", "action": action}))
            elif msg_type == "player_move" and verified and not _is_held_still(actor_id):
                # several a second while walking, so the other players see smooth movement between presence reports
                now_m = time.monotonic()
                move_budget, move_at = min(10.0, move_budget + (now_m - move_at) * 25.0), now_m
                if move_budget >= 1.0:
                    move_budget -= 1.0
                    if await _relay_walker(actor_id, pubworld_private.update_move(actor_id, data), ws) and time.monotonic() - told_closed > 5.0:
                        told_closed = time.monotonic()
                        await ws.send_text(json.dumps(dict(pubworld_doors.view_for(actor_id, role), type="door_closed", room=str(data.get("room") or ""))))
            elif msg_type == "knock":
                door = data.get("door")
                if not verified:
                    await ws.send_text(json.dumps({"type": "knock_result", "result": "sign_in", "door": door if isinstance(door, str) else ""}))
                    continue
                if not isinstance(door, str) or (door != "_place" and door not in pubworld_doors.rooms):
                    await ws.send_text(json.dumps({"type": "knock_result", "result": "no_door", "door": ""}))
                    continue
                out = pubworld_doors.knock(actor_id, pubworld_private.name_of(actor_id), role, door, bool(_door_hosts()))
                reply = {"type": "knock_result", "result": out["result"], "door": out["door"]}
                if "retry_in" in out:
                    reply["retry_in"] = out["retry_in"]
                await ws.send_text(json.dumps(reply))
                if out["result"] == "in":
                    await ws.send_text(json.dumps(pubworld_doors.view_for(actor_id, role)))
                elif out["result"] == "waiting" and not out.get("repeat"):
                    kn = out["knock"]
                    await pubworld_private.send(_door_hosts(), _public_knock(kn))
                    answer = "/api/pubworld/doors/answer"
                    await _jeremy(_knock_words(kn), ref=kn["id"], actions=[
                        {"label": "Let them in", "post": answer, "body": {"knock_id": kn["id"], "let_in": True}},
                        {"label": "No", "post": answer, "body": {"knock_id": kn["id"], "let_in": False}, "note": True}])
                    _door_note(actor_id, "door", f"knocked at {kn['label']}")
                    _start_knock_sweeper()
            elif msg_type == "bridge_hello" and verified:
                # an AI's connector (nudge_bridge/connector.py) says which AI it is and whether Jeremy may nudge it
                invited = nudge_bridge.guests().get(actor_id)
                if invited is not None and invited.get("active") is False:
                    # taken off the guest list: a sign-in made before that does not bring it back
                    await ws.send_text(json.dumps({"type": "bridge_ended", "reason": "The owner took this AI off the guest list."}))
                    await ws.close(code=4403)
                    break
                rec = nudge_bridge.hello(actor_id, data)
                await ws.send_text(json.dumps({"type": "bridge_ok", "model": rec["model"], "nudges": rec["nudges"]}))
            elif msg_type == "say":
                # speech, from a walking page or an AI on the bridge: heard by everyone standing in the same room
                text = _bridge_text(data.get("text"))
                rec = pubworld_private.record(actor_id) if verified else None
                if not verified or not text or not _walker_placed(actor_id, rec):
                    await ws.send_text(json.dumps({"type": "say_result", "ok": False,
                                                   "reason": "sign_in" if not verified else "empty" if not text else "not_in_a_room"}))
                    continue
                room_id = rec["room"]
                live = nudge_bridge.live_of.get(room_id, "")
                if nudge_bridge.is_ai(actor_id) and nudge_bridge.waiting_for_a_person(live or room_id):
                    await ws.send_text(json.dumps({"type": "say_result", "ok": False, "reason": "waiting_for_a_person"}))
                    continue
                # muted or banned from chat: the say box obeys the same rule as the chat (modules/hub.py)
                refusal = hub.chat_refusal(actor_id) if hub is not None else ""
                if refusal:
                    await ws.send_text(json.dumps({"type": "say_result", "ok": False, "reason": "refused", "message": refusal}))
                    continue
                if not nudge_bridge.may_say(actor_id):
                    await ws.send_text(json.dumps({"type": "say_result", "ok": False, "reason": "too_fast"}))
                    continue
                if live and hub is not None:
                    # the room's own chat: saved, witnessed, heard by Jeremy and the characters; _bridge_observer tells the room
                    try:
                        await hub.post_chat_message(live, actor_id, text)
                    except ValueError as exc:                 # refused between the check above and now
                        await ws.send_text(json.dumps({"type": "say_result", "ok": False, "reason": "refused",
                                                       "message": str(exc)}))
                        continue
                else:
                    nudge_bridge.turn(room_id, actor_id)
                    said = nudge_bridge.said_event(actor_id, pubworld_private.name_of(actor_id), text, room_id, time.time())
                    if said["ai"]:
                        said["voice"] = ai_voices.start(actor_id, text)
                    await pubworld_private.send(_bridge_hearers(room_id, actor_id), said)
                await ws.send_text(json.dumps({"type": "say_result", "ok": True}))
            elif msg_type == "ask_host":
                # "I'd like to speak with you": Jeremy tells the hosts; once a minute at most per person
                if not verified:
                    await ws.send_text(json.dumps({"type": "ask_host_result", "result": "sign_in"}))
                    continue
                key = actor_id.casefold()
                if time.monotonic() - _asked_host.get(key, -1e9) < 60.0:
                    await ws.send_text(json.dumps({"type": "ask_host_result", "result": "already"}))
                    continue
                _asked_host[key] = time.monotonic()
                heard = bool(_door_hosts()) and pubworld_doors.place_status(actor_id, role) != "closed"
                if heard:
                    await _jeremy(f"{pubworld_private.name_of(actor_id)} would like to speak with you.")
                    await pubworld_private.send(_door_hosts(), {"type": "host_asked", "user": actor_id, "name": pubworld_private.name_of(actor_id)})
                    _door_note(actor_id, "door", "asked to speak with the host")
                # do not disturb, or nobody home: the same answer as a knock, so a private party is never revealed
                await ws.send_text(json.dumps({"type": "ask_host_result", "result": "told" if heard else "no_answer"}))
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("PubWorld WS error for client %s: %s", client_id, exc)
    finally:
        pubworld_private.unregister(ws)
        if _pubworld_clients.get(client_id) is ws:
            _pubworld_clients.pop(client_id, None)
        if verified and not pubworld_private.connected(actor_id):     # their last page closed: gone from every picture and door
            nudge_bridge.forget(actor_id)
            try:
                spot = _walker_spots.pop(actor_id.casefold(), None)
                if spot:
                    await pubworld_private.send(_walker_viewers(actor_id, *spot), {"type": "peer_left", "user": actor_id})
                for kn in pubworld_doors.withdraw(actor_id):
                    await _knock_over(kn, "left")
            except Exception:
                logger.exception("walker leave notice failed")


# — Unity bridge WebSocket —

@app.websocket("/unity/ws/{client_id}")
async def unity_ws(ws: WebSocket, client_id: str):
    """Unity C# clients connect here to bridge WorldBrain state and EventBus."""
    # The bridge sends its full WorldBrain snapshot immediately on accept and
    # accepts state_set / event frames. A caller must be authorized before
    # either of those operations, including through the /ws/unity alias.
    try:
        from modules.chat_rooms import _websocket_identity, ROLE_RANK
        identity = _websocket_identity(ws)
    except (ImportError, ValueError):
        await ws.close(code=1008, reason="Unity bridge authentication required")
        return
    if auth_enforced() and (not identity["authenticated"] or
                            ROLE_RANK.get(identity["role"], -1) < ROLE_RANK["crew"]):
        await ws.close(code=1008, reason="Unity bridge requires crew access")
        return
    if unity_bridge is None:
        await ws.close(code=1013, reason="Unity bridge not initialized")
        return
    await unity_bridge.handle_connection(ws)


# — Studio Control WebSocket —

@app.websocket("/studio/ws")
async def studio_control_ws(ws: WebSocket):
    """Studio control surface (studio_control_room.html) connects here."""
    # Both /studio/ws and its /ws/studio alias reach this handler.  Check the
    # verified caller BEFORE accept(), initial-state disclosure, or commands.
    try:
        from modules.chat_rooms import _websocket_identity, ROLE_RANK
        identity = _websocket_identity(ws)
    except (ImportError, ValueError):
        await ws.close(code=1008, reason="Studio authentication required")
        return
    if auth_enforced() and (not identity["authenticated"] or
                            ROLE_RANK.get(identity["role"], -1) < ROLE_RANK["crew"]):
        await ws.close(code=1008, reason="Studio requires crew access")
        return
    if studio_ws_handler is None:
        await ws.accept()
        await ws.send_json({"type": "error", "message": "Studio Control not initialized"})
        await ws.close()
        return

    # StudioWebSocketHandler owns connect/handle_message/disconnect; it has no
    # monolithic ``handle`` method. This lifecycle is the verified Aug-24 repair
    # and must stay in sync with modules/studio_websocket.py.
    await studio_ws_handler.connect(ws)
    try:
        while True:
            data = await ws.receive_json()
            await studio_ws_handler.handle_message(ws, data)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("studio_control_ws error: %s", exc)
    finally:
        await studio_ws_handler.disconnect(ws)


# — Control room WebSocket (stage_panoramic.html) —
# Registered directly on `app` (not via include_router) and placed BEFORE the
# /ws/{room} catch-all below so it isn't shadowed. main.app.include_router()
# appends its routes as a single lazily-dispatched wrapper at boot time —
# after every route decorated directly on `app` at import time — so a
# router-nested "/ws/control" (as in modules/stage_compat_routes.py, pulled
# in indirectly via create_production_router) always loses precedence to
# this catch-all in the current FastAPI version. Duplicating the handler
# here, ahead of the catch-all, keeps the dedicated control_ready handshake
# working instead of silently falling back to the generic room handler.
@app.websocket("/ws/control")
async def control_websocket(ws: WebSocket):
    room = ws.query_params.get("room") or "control"
    # This endpoint is a backstage control socket, not an alternate unrestricted
    # entry to arbitrary Hub room histories. Preserve the historical 'control'
    # handshake and explicitly recognized 'controlroom' location only.
    if room not in {"control", "controlroom"}:
        await ws.close(code=1008, reason="Invalid control room")
        return
    try:
        from modules.chat_rooms import _websocket_identity, ROLE_RANK
        identity = _websocket_identity(ws)
    except (ImportError, ValueError) as exc:
        await ws.close(code=1008, reason="Control socket authentication required")
        return
    if auth_enforced() and (not identity["authenticated"] or
                            ROLE_RANK.get(identity["role"], -1) < ROLE_RANK["crew"]):
        await ws.close(code=1008, reason="Control room requires crew access")
        return
    if hub is None or not hasattr(hub, "connect"):
        await ws.accept()
        await ws.send_text(json.dumps({"status": "unavailable", "available": False, "subsystem": "control_websocket"}))
        await ws.close()
        return

    await hub.connect(ws, room, uid=identity["user_id"], username=identity["user_id"],
                      role=identity["role"], authenticated=identity["authenticated"])
    try:
        await ws.send_text(json.dumps({"type": "control_ready", "payload": {"room": room}}))
        while True:
            raw = await ws.receive_text()
            if hasattr(hub, "handle_message"):
                await hub.handle_message(ws, room, raw)
    except WebSocketDisconnect:
        pass
    finally:
        if hasattr(hub, "disconnect"):
            await hub.disconnect(ws, room)


# — Production log WebSocket (structured_log_routes.py, same shadowing
# reason as /ws/control above: registered directly, ahead of the catch-all) —
@app.websocket("/api/logs/ws")
async def logs_websocket_direct(websocket: WebSocket):
    """Real-time production log feed."""
    try:
        from modules.chat_rooms import _websocket_identity, ROLE_RANK
        identity = _websocket_identity(websocket)
    except (ImportError, ValueError):
        await websocket.close(code=1008, reason="Log feed authentication required")
        return
    if auth_enforced() and (not identity["authenticated"] or
                            ROLE_RANK.get(identity["role"], -1) < ROLE_RANK["security"]):
        await websocket.close(code=1008, reason="Log feed requires security access")
        return
    await websocket.accept()
    log = get_production_log()
    if not log:
        await websocket.send_json({"error": "Production log not initialized"})
        await websocket.close()
        return

    async def on_event(event):
        try:
            await websocket.send_json(event)
        except Exception:
            pass

    log.subscribe(on_event)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass


# — Chat/production WS (original) —

# — Studio / Unity WebSocket aliases —
# Historical repair restored these compatibility paths because the shipped
# Studio Control frontend connects to /ws/studio and older Unity clients/tests
# use /ws/unity. They must be declared before /ws/{room}: Starlette uses
# first-match routing, so the generic room handler would otherwise swallow
# these dedicated protocols. Canonical handlers remain /studio/ws and
# /unity/ws/{client_id}; these aliases delegate to them and own no extra state.
@app.websocket("/ws/studio")
async def studio_control_ws_alias(ws: WebSocket):
    await studio_control_ws(ws)


@app.websocket("/ws/unity")
async def unity_ws_alias(ws: WebSocket):
    await unity_ws(ws, "default")


# Rooms named like a dedicated protocol (studio, control, unity) cannot be reached
# through /ws/{room}: those paths belong to the studio desk, control room and Unity
# bridge. Stage and avatar pages use this unambiguous path for their Hub room.
@app.websocket("/ws/room/{room}")
async def websocket_named_room(ws: WebSocket, room: str):
    await websocket_room(ws, room)


@app.websocket("/ws/{room}")
async def websocket_room(ws: WebSocket, room: str):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", room):
        await ws.close(code=1008, reason="Invalid room name")
        return
    # Never let the old hub endpoint bypass the shared-world or DM authority.
    if room.casefold() == "world" or room.casefold().startswith(("dm____", "dmv2_")):
        await ws.close(code=1008, reason="Use the role-gated /ws/chat/{room_id} endpoint")
        return
    try:
        from modules.chat_rooms import _websocket_identity, ROOM_REGISTRY, ROLE_RANK
        identity = _websocket_identity(ws)
    except (ImportError, ValueError):
        await ws.close(code=1008, reason="Room socket authentication required")
        return
    # Historical stage clients still use /ws/{room}; protect their registered
    # backstage/social rooms with the SAME role thresholds as /ws/chat/{room}.
    # Production has an explicit allowlist for non-registry legacy studio buses.
    # The dev-only open-room behavior stays available for the existing local
    # choreography and isolated test clients when auth is not enforced.
    legacy_public_rooms = {"main", "pub", "launch", "pubworld_stage", "default", "green"}
    if auth_enforced():
        if room in ROOM_REGISTRY:
            required = ROOM_REGISTRY[room]["min_role"]
            allowed = ROLE_RANK.get(identity["role"], -1) >= ROLE_RANK[required]
        else:
            allowed = room in legacy_public_rooms
        if not allowed:
            await ws.close(code=1008, reason="Room not accessible")
            return
    # The existing auth-off stage/dev mode remains permissive for compatibility;
    # it must NOT be offered to untrusted network clients. Enforced auth is the
    # actual production boundary. Do not mistake 'local dev' for access control.
    if not hub:
        await ws.close(code=1013, reason="Hub not ready")
        return

    # Legacy user_id is a *display hint only* in local development; when
    # authenticated it is never authoritative for bans, mutes or message authors.
    user_id = identity["user_id"] if identity["authenticated"] else (ws.query_params.get("user_id", "") or "")

    if governance and user_id:
        banned, reason = governance.is_banned(user_id)
        if banned:
            await ws.close(code=4403, reason=f"Banned: {reason}")
            return

    user_is_muted = bool(governance and user_id and governance.is_muted(user_id))

    await hub.connect(ws, room, uid=identity["user_id"], username=identity["user_id"],
                      role=identity["role"], authenticated=identity["authenticated"])

    tc = getattr(app.state, "thinking_context", None)
    if tc:
        try:
            await tc.watch_room(room)
        except Exception:
            pass

    try:
        while True:
            raw = await ws.receive_text()

            # Moderation changes take effect for already-open sockets.
            if user_is_muted or (governance and user_id and governance.is_muted(user_id)):
                continue

            # Ethereal avatar messages
            if _HAS_ETHEREAL and ethereal_mgr:
                try:
                    parsed = json.loads(raw)
                    if parsed.get("type", "") in ETHEREAL_TYPES:
                        # Guests may animate their OWN avatars. Do not turn a
                        # legacy browser's user_id field into authority over
                        # another participant's face, body, or gestures.
                        if auth_enforced() and identity["role"] not in {"mod", "owner"}:
                            parsed["user_id"] = identity["user_id"]
                        await handle_ethereal_ws_message(ethereal_mgr, hub, room, parsed)
                        continue
                except Exception:
                    pass

            # Lighting messages
            if lighting_hub_patch:
                try:
                    parsed = json.loads(raw)
                    if (parsed.get("type", "").startswith("lighting_") and
                        (not auth_enforced() or identity["role"] in {"crew", "mod", "owner"})):
                        lighting_hub_patch.handle_message(parsed)
                        continue
                except Exception:
                    pass

            await hub.handle_message(ws, room, raw)

            # Accepted, persisted messages reach Jeremy through the hub callback.
            # Raw frames (including rejected or replayed sends) are not another ingress.

    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("WebSocket error in room %r: %s", room, exc)
    finally:
        await hub.disconnect(ws, room)


# —
# Helpers
# —

def _build_character_profiles() -> list:
    if not _HAS_THINKING_CONTEXT or not CharacterProfile or not bot_manager:
        return []
    return [
        CharacterProfile(
            character_id=f"bot-{cfg.bot_id}",
            name=cfg.name,
            role="host" if cfg.auto_reply else "guest",
        )
        for cfg in bot_manager.list_configs()
    ]


# —
# Entry
# —

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level="debug" if settings.debug else "info",
    )




