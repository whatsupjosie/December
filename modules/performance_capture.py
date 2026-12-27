# PubCast AI — performance_capture.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""Performer data: the one server record of what the 2.5D stage is showing.

The 2.5D studio draws its performers, set and graphics in the director's browser. Until now the
server only knew which camera was live, so a data-only take could not be turned back into a
picture: nobody had kept where each performer stood, how they moved, their mouth shapes, or
what graphics were on screen.

The director's studio sends a performance frame whenever any of that changes (and the mouth
weights while someone talks). This module checks each frame, keeps the latest one for pages that
ask, tells subscribed pages when the stage changes, and writes each frame into every take that is
recording, through the same show data as camera cuts and pauses (modules/recording_modes.py).
modules/reconstruction.py reads those frames back to draw the take from any camera.

The frame shape is the camera pool's director scene (modules/camera_pool.py, ``Scene``), widened
with what a reconstruction also needs: mouth weight, gestures, the set images, the voxel prop.
A pool scene is a valid performance frame.
"""
from __future__ import annotations

from copy import deepcopy
import inspect
import logging
import math
from pathlib import Path
import threading
import time
from typing import Any, Callable, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from modules.auth import role_gte
from modules.data_folder_lock import _try_lock, _unlock
from modules.persistence import read_json, write_json
from modules.route_security import auth_enforced, current_identity

logger = logging.getLogger("pubcast.performance_capture")

STATIC_PATH = r"^/static/[A-Za-z0-9_\-./]+$"
# The existing cast-Pete control uses this bundled asset, outside /static/. Do not
# widen the recorder or render host to arbitrary server assets.
PETE_AVATAR_URL = "/assets/pete_avatar_pubcast_v56.glb"
AVATAR_PATH = r"^(?:/static/[A-Za-z0-9_\-./]+|/assets/pete_avatar_pubcast_v56\.glb)$"
MAX_PERFORMERS = 8
MAX_VOXEL_BLOCKS = 4096
MAX_BATCH = 120
BROADCAST_MIN_INTERVAL = 0.1        # pages hear about stage changes at most ten times a second


def _finite(value: float, name: str, limit: float) -> float:
    if not math.isfinite(value) or abs(value) > limit:
        raise ValueError(f"{name} must be a finite number within ±{limit:g}")
    return value


def _planar(value: List[float], name: str, limit: float) -> List[float]:
    """This first supported slice uses horizontal wind and a horizontal support plane."""
    if value[1] != 0.0 or not all(math.isfinite(v) for v in value):
        raise ValueError(f"{name} must be a finite horizontal vector [x, 0, z]")
    if math.hypot(value[0], value[2]) > limit + 1e-9:
        raise ValueError(f"{name} magnitude must not exceed {limit:g}")
    return value


class StageInfluence(BaseModel):
    """One shared field and one scene clock; camera draws never advance this clock."""
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    version: Literal[1] = 1
    enabled: bool = False
    paused: bool = False
    wind_mps: List[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0], min_length=3, max_length=3)
    air_density_kg_m3: float = Field(default=1.225, ge=0.0, le=10.0)
    gravity_mps2: float = Field(default=9.80665, ge=0.0, le=100.0)
    scene_time_s: float = Field(default=0.0, ge=0.0, le=1_000_000_000.0)

    @field_validator("wind_mps")
    @classmethod
    def _wind(cls, value: List[float]) -> List[float]:
        return _planar(value, "wind_mps", 100.0)


class PerformerInfluence(BaseModel):
    """Visual compliance controls do not change the body's mass or support calculation."""
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    enabled: bool = True
    face_gain: float = Field(default=0.0, ge=0.0, le=5.0)
    hair_gain: float = Field(default=1.0, ge=0.0, le=5.0)
    face_limit_m: float = Field(default=0.003, ge=0.0, le=0.03)
    hair_limit_m: float = Field(default=0.12, ge=0.0, le=0.5)
    body_enabled: bool = True
    mass_kg: float = Field(default=70.0, ge=1.0, le=500.0)
    drag_area_m2: float = Field(default=0.7, ge=0.0, le=5.0)
    drag_coefficient: float = Field(default=1.0, ge=0.0, le=3.0)
    ground_friction: float = Field(default=0.6, ge=0.0, le=2.0)
    body_limit_m: float = Field(default=5.0, ge=0.0, le=20.0)


class InfluenceResponse(BaseModel):
    """Resolved state is recorded verbatim so playback never reruns the wind solver."""
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    version: Literal[1] = 1
    scene_time_s: float = Field(default=0.0, ge=0.0, le=1_000_000_000.0)
    hair_offset_m: List[float] = Field(min_length=3, max_length=3)
    hair_velocity_mps: List[float] = Field(min_length=3, max_length=3)
    face_offset_m: List[float] = Field(min_length=3, max_length=3)
    body_offset_m: List[float] = Field(min_length=3, max_length=3)
    body_velocity_mps: List[float] = Field(min_length=3, max_length=3)
    body_force_n: List[float] = Field(min_length=3, max_length=3)
    support_force_n: float = Field(ge=0.0, le=50_000.0)
    body_limited: bool = False

    @field_validator("hair_offset_m", "face_offset_m", "body_offset_m", "hair_velocity_mps",
                     "body_velocity_mps", "body_force_n")
    @classmethod
    def _vectors(cls, value: List[float], info) -> List[float]:
        limit = {"hair_offset_m": 0.5, "face_offset_m": 0.03, "body_offset_m": 20.0,
                 # Accepted velocity and air/profile bounds can exceed 330 MN.
                 # Preserve the solver's force instead of clipping its recording.
                 "body_force_n": 1_000_000_000.0}.get(info.field_name, 2000.0)
        return _planar(value, info.field_name, limit)


class PerformerFrame(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    id: str = Field(min_length=1, max_length=96, pattern=r"^[A-Za-z0-9_.:\-]+$")
    slot: str = Field(default="", max_length=32)
    avatar: Optional[Literal["female", "male"]] = None
    avatar_url: Optional[str] = Field(default=None, max_length=200, pattern=AVATAR_PATH)
    position: List[float] = Field(min_length=2, max_length=2)     # stage picture, 0..1 each
    vx: float = 0.0
    vy: float = 0.0
    moving: bool = False
    jaw: Optional[float] = Field(default=None, ge=0.0, le=1.0)    # mouth open, for speech
    viseme: Optional[str] = Field(default=None, max_length=16, pattern=r"^[A-Za-z_]+$")
    influence: Optional[PerformerInfluence] = None
    response: Optional[InfluenceResponse] = None

    @field_validator("position")
    @classmethod
    def _position(cls, value: List[float]) -> List[float]:
        if not all(math.isfinite(v) and 0.0 <= v <= 1.0 for v in value):
            raise ValueError("position must be two numbers between 0 and 1")
        return value

    @field_validator("vx", "vy")
    @classmethod
    def _velocity(cls, value: float) -> float:
        return _finite(value, "velocity", 10.0)

    @field_validator("avatar_url")
    @classmethod
    def _no_escape(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and ".." in value:
            raise ValueError("avatar_url must name a permitted bundled avatar without traversal")
        return value

    @model_validator(mode="after")
    def _has_body(self) -> "PerformerFrame":
        if self.avatar is None and self.avatar_url is None:
            raise ValueError("each performer needs avatar (female or male) or avatar_url")
        if self.response is not None:
            if self.influence is None:
                raise ValueError("a resolved Influence response needs its performer influence profile")
            for component in ("hair", "face", "body"):
                _planar(getattr(self.response, f"{component}_offset_m"), f"{component}_offset_m",
                        getattr(self.influence, f"{component}_limit_m"))
        return self


class Gesture(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    performer: str = Field(min_length=1, max_length=96)
    clip: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_ .\-|()]+$")


class SetImages(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    back: Optional[str] = Field(default=None, max_length=200, pattern=STATIC_PATH)
    mid: Optional[str] = Field(default=None, max_length=200, pattern=STATIC_PATH)
    front: Optional[str] = Field(default=None, max_length=200, pattern=STATIC_PATH)

    @model_validator(mode="after")
    def _inside(self) -> "SetImages":
        for value in (self.back, self.mid, self.front):
            if value and ".." in value:
                raise ValueError("set images must stay inside /static/")
        return self


class VoxelBlock(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    x: int = Field(ge=-512, le=512)
    y: int = Field(ge=-512, le=512)
    z: int = Field(ge=-512, le=512)
    color: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")


class VoxelProp(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    prop_id: str = Field(default="", max_length=96)
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    size: float = Field(gt=0.0, le=1.0)
    angle: float = Field(ge=-360.0, le=360.0)
    attachment_performer_id: Optional[str] = Field(default=None, min_length=1, max_length=80)
    attachment_pose: Optional[Literal["seat", "left_hand", "right_hand"]] = None
    attachment_height_m: Optional[float] = Field(default=None, ge=0, le=8)
    blocks: List[VoxelBlock] = Field(min_length=1, max_length=MAX_VOXEL_BLOCKS)


class PerformanceFrame(BaseModel):
    """Everything the 2.5D stage draws apart from the camera. Camera choice comes from the switcher."""
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    package: str = Field(min_length=1, max_length=32, pattern=r"^[a-z0-9_]+$")
    performers: List[PerformerFrame] = Field(max_length=MAX_PERFORMERS)
    lowerThird: bool = False
    lowerText: str = Field(default="", max_length=160)
    scores: List[int] = Field(default_factory=lambda: [0, 0], min_length=2, max_length=2)
    blackout: bool = False
    hologram: bool = False
    assets: Optional[SetImages] = None
    voxelProp: Optional[VoxelProp] = None
    influence: Optional[StageInfluence] = None
    gestures: List[Gesture] = Field(default_factory=list, max_length=MAX_PERFORMERS)
    # The sender's own monotonic clock in milliseconds. Optional; lets a batch keep its spacing.
    client_ms: Optional[float] = Field(default=None, ge=0.0)
    # Control epochs are transport metadata. They are not physical state or recording time.
    expected_generation: Optional[int] = Field(default=None, ge=0)
    expected_revision: Optional[int] = Field(default=None, ge=0)

    @field_validator("scores")
    @classmethod
    def _scores(cls, value: List[int]) -> List[int]:
        if not all(-1_000_000 <= v <= 1_000_000 for v in value):
            raise ValueError("scores out of range")
        return value

    @model_validator(mode="after")
    def _unique(self) -> "PerformanceFrame":
        ids = [p.id for p in self.performers]
        if len(set(ids)) != len(ids):
            raise ValueError("performer ids must be unique")
        known = set(ids)
        for gesture in self.gestures:
            if gesture.performer not in known:
                raise ValueError(f"gesture for unknown performer {gesture.performer}")
        if (self.expected_generation is None) != (self.expected_revision is None):
            raise ValueError("expected_generation and expected_revision must be sent together")
        if any(p.response is not None for p in self.performers) and self.influence is None:
            raise ValueError("resolved Influence responses need the shared stage influence field")
        return self

    def stage(self) -> Dict[str, Any]:
        """The frame without its one-shot parts (gestures) or sender clock: what stays on screen."""
        return self.model_dump(exclude={"gestures", "client_ms", "expected_generation", "expected_revision"},
                               exclude_none=True)


class BaselineCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_generation: int = Field(ge=0)
    expected_revision: int = Field(ge=0)


class BackToOneCommand(BaselineCommand):
    scope: Literal["selected", "all"]
    performer_ids: List[str] = Field(default_factory=list, max_length=MAX_PERFORMERS)
    reset_prop: bool = False
    reset_environment: bool = False

    @model_validator(mode="after")
    def _selection(self) -> "BackToOneCommand":
        if len(set(self.performer_ids)) != len(self.performer_ids):
            raise ValueError("performer_ids must be unique")
        if any(not name or len(name) > 96 for name in self.performer_ids):
            raise ValueError("performer_ids must be nonempty supported performer identifiers")
        if self.scope == "selected" and not (self.performer_ids or self.reset_prop or self.reset_environment):
            raise ValueError("select at least one performer, the voxel prop, or the shared wind environment")
        if self.scope == "all" and (self.performer_ids or self.reset_prop or self.reset_environment):
            raise ValueError("scope all restores the full baseline; do not send a partial selection")
        return self


class PerformanceBatch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    frames: List[PerformanceFrame] = Field(min_length=1, max_length=MAX_BATCH)

    @model_validator(mode="after")
    def _clocked(self) -> "PerformanceBatch":
        if len(self.frames) > 1:
            stamps = [f.client_ms for f in self.frames]
            if any(s is None for s in stamps):
                raise ValueError("every frame in a batch needs client_ms")
            if any(b < a for a, b in zip(stamps, stamps[1:])):
                raise ValueError("client_ms must not go backwards within a batch")
        return self


class _StoredBaseline(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    stage: PerformanceFrame
    actor: str = Field(min_length=1, max_length=200)
    saved_at: float = Field(ge=0.0)
    revision: int = Field(ge=1)


class _ControlStore(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: Literal[1]
    generation: int = Field(ge=1)
    revision: int = Field(ge=1)
    baseline: _StoredBaseline


class PerformanceAuthority:
    """Keeps the latest stage, records every change into live takes, and tells pages about it.

    ``record`` is ``RecordingModeController.record_event``: it writes to every take that is
    recording (not paused) and returns how many took it. ``broadcast`` sends a hub system event.

    Live stage ownership is one mounted authority inside the host's existing DataFolderLock,
    not distributed simulation across workers. Baseline writes additionally use the same
    operating-system lock primitives and compare the persisted epoch, so an accidentally
    duplicated or stale authority cannot replace another owner's saved baseline.
    """

    def __init__(self, *, record: Optional[Callable[..., int]] = None,
                 broadcast: Optional[Callable[[Dict[str, Any]], Any]] = None,
                 clock: Callable[[], float] = time.monotonic,
                 storage_path: Optional[Path] = None):
        self._record = record
        self._broadcast = broadcast
        self._clock = clock
        self._lock = threading.Lock()
        self.sequence = 0
        self.latest: Optional[Dict[str, Any]] = None
        self.latest_at: Optional[float] = None
        self.actor: Optional[str] = None
        self._last_broadcast = 0.0
        self.recorded = 0
        self.unchanged = 0
        self.generation = 0
        self.revision = 0
        self._storage_path = Path(storage_path) if storage_path is not None else None
        self._baseline: Optional[Dict[str, Any]] = None
        self._storage_error: Optional[str] = None
        self._recording_warning: Optional[str] = None
        # Accepted controlled state belongs to this live authority even when a
        # later frame omits optional Influence/epoch fields. That omission must
        # never reopen the legacy unauthenticated/undelegated write path.
        self._controlled = False
        self._load_control_store()

    def _load_control_store(self) -> None:
        if self._storage_path is None or not self._storage_path.exists():
            return
        try:
            stored = _ControlStore.model_validate(read_json(self._storage_path))
            if stored.baseline.revision > stored.revision:
                raise ValueError("baseline revision is newer than its control revision")
            self.generation, self.revision = stored.generation, stored.revision
            self._baseline = {"stage": stored.baseline.stage.stage(), "actor": stored.baseline.actor,
                              "saved_at": stored.baseline.saved_at, "revision": stored.baseline.revision}
        except Exception:
            logger.exception("Saved performance baseline could not be loaded; file was preserved")
            self._storage_error = "Saved Back to One baseline could not be read or validated; its file was preserved."

    def _check_expected(self, generation: Optional[int], revision: Optional[int], *, legacy: bool = False) -> None:
        if legacy and generation is None and revision is None and self.generation == 0 and self.revision == 0:
            return
        if generation != self.generation or revision != self.revision:
            raise HTTPException(409, {"message": "Stage controls changed. Reload the authoritative stage before sending another frame or command.",
                                      "generation": self.generation, "revision": self.revision})

    def _write_control_store(self, baseline: Dict[str, Any], generation: int, revision: int) -> None:
        if self._storage_error is not None:
            raise HTTPException(503, self._storage_error)
        if self._storage_path is None:
            raise HTTPException(503, "Durable Back to One storage is not configured for this host")
        try:
            self._storage_path.parent.mkdir(parents=True, exist_ok=True)
            # Lock a stable sibling, not the JSON inode replaced by write_json. Reuse
            # PubCast's existing Windows/POSIX primitives; do not invent another owner.
            with open(str(self._storage_path) + ".lock", "a+b") as lease:
                if not _try_lock(lease.fileno()):
                    raise HTTPException(409, "Another Back to One command is saving. Retry after it finishes.")
                try:
                    if self._storage_path.exists():
                        stored = _ControlStore.model_validate(read_json(self._storage_path))
                        disk_epoch = (stored.generation, stored.revision)
                    else:
                        disk_epoch = (0, 0)
                    if disk_epoch != (self.generation, self.revision):
                        raise HTTPException(409, "Another stage owner changed the saved baseline. This host's live state was not changed; restart it before saving or resetting this scene.")
                    write_json(self._storage_path, {"version": 1, "generation": generation, "revision": revision,
                                                   "baseline": deepcopy(baseline)})
                finally:
                    _unlock(lease.fileno())
        except HTTPException:
            raise
        except Exception:
            logger.exception("Performance baseline/control write failed; live state was not changed")
            raise HTTPException(503, "Could not save Back to One controls. The previous baseline and live stage are unchanged; retry when storage is available.")

    def _baseline_status(self) -> Dict[str, Any]:
        if self._baseline is None:
            return {"available": False}
        stage = self._baseline["stage"]
        return {"available": True, "package": stage["package"], "actor": self._baseline["actor"],
                "saved_at": self._baseline["saved_at"], "revision": self._baseline["revision"],
                "performer_ids": [p["id"] for p in stage["performers"]], "has_prop": "voxelProp" in stage}

    def _state_locked(self) -> Dict[str, Any]:
        age = None if self.latest_at is None else round(self._clock() - self.latest_at, 3)
        return {"sequence": self.sequence, "generation": self.generation, "revision": self.revision,
                "stage": deepcopy(self.latest), "age_seconds": age, "baseline": self._baseline_status(),
                "recorded_frames": self.recorded, "unchanged_frames_skipped": self.unchanged,
                "storage_error": self._storage_error, "recording_warning": self._recording_warning}

    def _record_frame(self, entry: Dict[str, Any], at: float) -> int:
        takes = 0
        if self._record is not None:
            try:
                # Recorder and subscribers receive detached values. A later live reset must
                # never mutate a take or a snapshot that a consumer already owns.
                takes = self._record("performance.frame", deepcopy(entry), at=at)
                self._recording_warning = None
            except Exception:
                self._recording_warning = "The current stage could not be written to active takes."
                logger.exception("Performance frame %s could not be recorded", self.sequence)
        self.recorded += 1
        return takes

    def _send(self, message: Optional[Dict[str, Any]]) -> None:
        if message is None or self._broadcast is None:
            return
        try:
            self._broadcast(message)
        except Exception:
            logger.exception("Performance state broadcast failed")

    @staticmethod
    def _has_controls(frames: List[PerformanceFrame]) -> bool:
        return any(f.expected_generation is not None or f.influence is not None
                   or any(p.influence is not None for p in f.performers) for f in frames)

    def manages(self, frames: List[PerformanceFrame]) -> bool:
        """An established controlled scene keeps the slate's existing editor policy."""
        with self._lock:
            return self._controlled or self._baseline is not None or self._has_controls(frames)

    def publish(self, frames: List[PerformanceFrame], *, actor: str) -> Dict[str, Any]:
        if not frames or len(frames) > MAX_BATCH:
            raise ValueError(f"publish requires one to {MAX_BATCH} frames")
        now = self._clock()
        newest = frames[-1].client_ms
        stage_changed = False
        takes = 0
        with self._lock:
            # Check the entire batch before keeping anything: a delayed pre-reset frame
            # cannot roll back even the first part of a current-generation batch.
            for frame in frames:
                self._check_expected(frame.expected_generation, frame.expected_revision, legacy=True)
            self._controlled = self._controlled or self._has_controls(frames)
            for frame in frames:
                stage = frame.stage()
                gestures = [g.model_dump() for g in frame.gestures]
                if stage == self.latest and not gestures:
                    self.unchanged += 1
                    continue
                # Frames in a batch keep their spacing: each lands as long before "now" as the
                # sender says it came before the newest one.
                at = now
                if newest is not None and frame.client_ms is not None:
                    at = now - max(0.0, (newest - frame.client_ms) / 1000.0)
                self.sequence += 1
                stage_changed = stage_changed or stage != self.latest
                self.latest, self.latest_at, self.actor = stage, now, actor
                entry = {"sequence": self.sequence, "stage": stage}
                if gestures:
                    entry["gestures"] = gestures
                takes = max(takes, self._record_frame(entry, at))
            sequence = self.sequence
            message = None
            if stage_changed and self._broadcast is not None and now - self._last_broadcast >= BROADCAST_MIN_INTERVAL:
                self._last_broadcast = now
                message = {"type": "performance_state", "payload": {"sequence": sequence, "stage": deepcopy(self.latest)}}
            result = {"ok": True, "sequence": sequence, "generation": self.generation,
                      "revision": self.revision, "takes_recording": takes,
                      "recording_warning": self._recording_warning}
        self._send(message)
        return result

    def save_baseline(self, command: BaselineCommand, *, actor: str) -> Dict[str, Any]:
        """Capture the current real stage without replacing the original rig, motion or takes."""
        with self._lock:
            self._check_expected(command.expected_generation, command.expected_revision)
            if self.latest is None:
                raise HTTPException(409, "Publish the current stage before saving a Back to One baseline")
            generation, revision = self.generation + 1, self.revision + 1
            baseline = {"stage": deepcopy(self.latest), "actor": actor, "saved_at": time.time(),
                        "revision": revision}
            # Persistence precedes in-memory commit. Failed writes are safe to retry with
            # the same expected tokens and never claim a saved baseline.
            self._write_control_store(baseline, generation, revision)
            self._baseline = baseline
            self.generation, self.revision = generation, revision
            result = {"ok": True, "takes_recording": 0, **self._state_locked()}
            message = {"type": "performance_state", "payload": deepcopy(result)}
        self._send(message)
        return result

    def back_to_one(self, command: BackToOneCommand, *, actor: str) -> Dict[str, Any]:
        """Restore supported selected state, or the full saved scene, through this same owner."""
        with self._lock:
            self._check_expected(command.expected_generation, command.expected_revision)
            if self._baseline is None:
                raise HTTPException(409, "Save a Back to One baseline before resetting the stage")
            if self.latest is None:
                raise HTTPException(409, "Publish the current stage before resetting to the saved baseline")
            baseline = self._baseline["stage"]
            if self.latest["package"] != baseline["package"]:
                raise HTTPException(409, "The saved baseline belongs to a different production package; save a baseline for this package first")
            if command.scope == "all":
                stage = deepcopy(baseline)
            else:
                stage = deepcopy(self.latest)
                saved_performers = {p["id"]: p for p in baseline["performers"]}
                live_performers = {p["id"] for p in stage["performers"]}
                unknown = set(command.performer_ids) - (set(saved_performers) & live_performers)
                if unknown:
                    raise HTTPException(422, "Selected performer is unknown in the current stage or baseline: " + ", ".join(sorted(unknown)))
                selected = set(command.performer_ids)
                stage["performers"] = [deepcopy(saved_performers[p["id"]]) if p["id"] in selected else p
                                       for p in stage["performers"]]
                for requested, key in ((command.reset_prop, "voxelProp"), (command.reset_environment, "influence")):
                    if requested:
                        if key in baseline:
                            stage[key] = deepcopy(baseline[key])
                        else:
                            stage.pop(key, None)
                # A selected restore can retain a live response while removing an old
                # environment, or restore a saved response into a stage without one.
                # Supply the required disabled field without enabling unselected wind.
                if "influence" not in stage and any(p.get("response") for p in stage["performers"]):
                    stage["influence"] = StageInfluence().model_dump()
            # Blackout is an asserted live control, including PANIC. Restoring stage
            # content must not clear it in the authoritative frame or recorded take;
            # the director can clear it explicitly through the normal live control.
            if self.latest.get("blackout"):
                stage["blackout"] = True
            stage = PerformanceFrame.model_validate(stage).stage()
            generation, revision = self.generation + 1, self.revision + 1
            self._write_control_store(self._baseline, generation, revision)
            now = self._clock()
            self.generation, self.revision = generation, revision
            self.sequence += 1
            self.latest, self.latest_at, self.actor = stage, now, actor
            entry = {"sequence": self.sequence, "stage": stage,
                     "control": {"action": "back_to_one", "scope": command.scope,
                                 "performer_ids": command.performer_ids, "reset_prop": command.reset_prop,
                                 "reset_environment": command.reset_environment,
                                 "baseline_revision": self._baseline["revision"], "generation": generation}}
            takes = self._record_frame(entry, now)
            result = {"ok": True, "takes_recording": takes, **self._state_locked()}
            self._last_broadcast = now
            message = {"type": "performance_state", "payload": deepcopy(result)}
        self._send(message)
        return result

    def snapshot(self) -> Optional[tuple]:
        """The stage as it is now, for a take that is just beginning (RecordingModeController.snapshot_providers)."""
        with self._lock:
            if self.latest is None:
                return None
            return ("performance.frame", {"sequence": self.sequence, "stage": deepcopy(self.latest), "snapshot": True})

    def state(self) -> Dict[str, Any]:
        with self._lock:
            return self._state_locked()


def create_performance_router(authority: PerformanceAuthority, *,
                              authorize_control: Optional[Callable[[Dict[str, Any]], Any]] = None) -> APIRouter:
    router = APIRouter(prefix="/api/performance", tags=["Performer data"])

    def actor_of(identity: Dict[str, Any]) -> str:
        return str(identity.get("user_id") or identity.get("username") or "operator")

    async def may_control(identity: Dict[str, Any]) -> None:
        if not identity.get("authenticated"):
            raise HTTPException(401, "Sign in before changing Influence or Back to One controls")
        if authorize_control is not None:
            result = authorize_control(identity)
            if inspect.isawaitable(result):
                result = await result
            if result is False:
                raise HTTPException(403, "Only this slate's director or delegated editors may change the stage")
        elif not role_gte(identity.get("role", "guest"), "mod"):
            raise HTTPException(403, "A director or authorized stage editor is required")

    @router.put("/frame")
    async def put_frame(frame: PerformanceFrame, identity: Dict[str, Any] = Depends(current_identity)):
        if authority.manages([frame]):
            await may_control(identity)
        elif auth_enforced() and not role_gte(identity.get("role", "guest"), "mod"):
            raise HTTPException(403, "mod role required")
        return authority.publish([frame], actor=actor_of(identity))

    @router.post("/frames")
    async def post_frames(batch: PerformanceBatch, identity: Dict[str, Any] = Depends(current_identity)):
        if authority.manages(batch.frames):
            await may_control(identity)
        elif auth_enforced() and not role_gte(identity.get("role", "guest"), "mod"):
            raise HTTPException(403, "mod role required")
        return authority.publish(batch.frames, actor=actor_of(identity))

    @router.get("/state")
    async def get_state(identity: Dict[str, Any] = Depends(current_identity)):
        if auth_enforced() and not role_gte(identity.get("role", "guest"), "mod"):
            await may_control(identity)
        return authority.state()

    @router.post("/baseline")
    async def post_baseline(command: BaselineCommand, identity: Dict[str, Any] = Depends(current_identity)):
        await may_control(identity)
        return authority.save_baseline(command, actor=actor_of(identity))

    @router.post("/back-to-one")
    async def post_back_to_one(command: BackToOneCommand, identity: Dict[str, Any] = Depends(current_identity)):
        await may_control(identity)
        return authority.back_to_one(command, actor=actor_of(identity))

    return router


__all__ = ["PerformanceFrame", "PerformanceBatch", "PerformerFrame", "PerformanceAuthority",
           "StageInfluence", "PerformerInfluence", "InfluenceResponse", "BaselineCommand", "BackToOneCommand",
           "create_performance_router"]
