"""Parallel Camera Cadet runtime: explicit opt-in, authored virtual rehearsal marks only."""
from __future__ import annotations

import asyncio
import logging
import math
import os
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .autonomous_camera_operator import AutonomousCameraOperator
from .camera_engine import SceneGraph, SceneObject, Vec3, ShotSpec, TargetSpec, ShootingStyle, PanStyle
from .route_security import current_identity

log = logging.getLogger(__name__)


async def require_authenticated_owner(identity=Depends(current_identity)):
    """Never inherit permissive development-mode role bypass for automation."""
    if not identity.get("authenticated"):
        raise HTTPException(401, "Authenticated owner required")
    if identity.get("role") != "owner":
        raise HTTPException(403, "Owner role required")
    return identity


class CadetAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene_id: str = Field(min_length=1, max_length=128)
    mark_id: str = Field(min_length=1, max_length=128)
    framing: Literal["close_up", "medium_shot", "full_shot", "wide_shot"] = "medium_shot"
    pan_style: Literal["deliberate", "smooth", "whip", "shaky"] = "smooth"
    visible_zoom: bool = False


class CameraCadetRuntime:
    """Uses the canonical manager, never constructs a second CameraEngine or switcher.

    The first mounted mode is an explicitly assigned stationary virtual rehearsal.
    Real participant tracking, ground/aerial execution, and automatic exposure
    decisions require separate authorization and renderer verification.
    """
    def __init__(self, cameras, stage, rust, *, enabled=None):
        self.cameras = cameras
        self.stage = stage
        self.rust = rust
        self.enabled = (os.getenv("PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL") == "1"
                        if enabled is None else bool(enabled))
        self._origin = object()
        self._task = None
        self._sub = None
        self._assignments = {}
        self._command_revisions = {}
        self._frames = {}
        self.last_error = None
        self.operator = AutonomousCameraOperator(
            cameras, SceneGraph(), pitch_sign=-1, yaw_sign=-1, yaw_offset=180,
            pose_writer=self._write_pose)

    def _write_pose(self, source_id, **pose):
        before = self.cameras.pose_command_revision(source_id)
        ok = self.cameras.update_pose(source_id, _origin=self._origin, **pose)
        after = self.cameras.pose_command_revision(source_id)
        if not ok or after != before + 1 or source_id not in self._assignments:
            self.release(source_id)
            return False
        self._command_revisions[source_id] = after
        return True

    def _manual_intent(self, source_id, origin):
        if origin is not self._origin:
            self.release(source_id)

    def start(self):
        if self._task is not None and not self._task.done():
            return
        if not self.enabled:
            return
        if self._sub is None:
            self._sub = self.cameras.subscribe_pose_intent(self._manual_intent)
        self._task = asyncio.create_task(self._run())

    async def stop(self):
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self.operator.close()
        self._assignments.clear()
        self._command_revisions.clear()
        self._frames.clear()
        self.operator.scene = SceneGraph()
        if self._sub is not None:
            self.cameras.unsubscribe_pose_intent(self._sub)
            self._sub = None

    def release(self, source_id):
        self.operator.release(source_id)
        self._assignments.pop(source_id, None)
        self._command_revisions.pop(source_id, None)
        self._frames.pop(source_id, None)

    def _mark(self, request):
        manifest = self.stage.scene
        if manifest is None or manifest.scene_id != request.scene_id:
            raise ValueError("Load the assigned rehearsal scene first")
        if manifest.scale_calibration.meters_per_unit != 1.0:
            raise ValueError("Rehearsal requires metre-calibrated scene coordinates")
        marks = [m for m in manifest.blocking_marks if m.mark_id == request.mark_id]
        if len(marks) != 1:
            raise ValueError("An unambiguous authored blocking mark is required")
        mark = marks[0]
        p = tuple(mark.position)
        if len(p) != 3 or not all(math.isfinite(v) and abs(v) <= 10000 for v in p):
            raise ValueError("Invalid blocking mark coordinates")
        return manifest, p

    def assign(self, source_id, request):
        if not self.enabled or self._task is None or self._task.done():
            raise RuntimeError("Camera Cadet rehearsal is disabled")
        if not self.rust.cadet_control_ready(source_id):
            raise RuntimeError("Native renderer has not acknowledged this camera or is unhealthy")
        source = self.cameras.get(source_id)
        if (source is None or source.is_private or source.transport.value != "voxel_3d"
                or source.endpoint != "rust://" + source_id or not source_id.startswith("rust_cam_")):
            raise ValueError("Select a public, canonical native Rust camera")
        if source_id in self._assignments:
            raise ValueError("Release existing assignment before reassigning")
        manifest, p = self._mark(request)
        # The native renderer uses +Z at yaw zero and positive pitch up;
        # the recovered operator uses -Z at yaw zero and positive pitch down.
        target = "mark:" + source_id
        self.operator.assign(source_id, [ShotSpec(target, request.scene_id,
            targets=[TargetSpec(target, framing_goal=request.framing, maintain_headroom=False)],
            framing_type=request.framing)], shooting_style=ShootingStyle(
                pan_style=PanStyle(request.pan_style), visible_zoom=request.visible_zoom))
        self._assignments[source_id] = (request, manifest, p)
        self._command_revisions[source_id] = self.cameras.pose_command_revision(source_id)
        return self.status()

    def tick(self):
        scene = SceneGraph()
        for source_id, (request, manifest, p) in tuple(self._assignments.items()):
            try:
                current, current_p = self._mark(request)
                source = self.cameras.get(source_id)
                if (current is not manifest or current_p != p or source is None
                        or source.is_private or source.transport.value != "voxel_3d"
                        or source.endpoint != "rust://" + source_id
                        or not self.rust.cadet_control_ready(source_id)
                        or self.cameras.pose_command_revision(source_id) != self._command_revisions.get(source_id)):
                    self.release(source_id)
                    continue
                scene.register(SceneObject("mark:" + source_id, request.mark_id,
                    Vec3(*p), Vec3(.4, .9, .3)))
            except (TypeError, ValueError, AttributeError):
                self.release(source_id)
        self.operator.scene = scene
        # Existing Rust bridge serializes requests. Do not pile up automatic
        # pose writes while earlier camera events await that bridge.
        if self.rust.camera_mirror_busy():
            return
        self._frames = self.operator.tick()  # Unknown recording exposure is treated as visible.
        for source_id in tuple(self._assignments):
            if source_id not in self.operator.nodes:
                self.release(source_id)

    async def _run(self):
        try:
            while True:
                try:
                    if self._assignments:
                        self.tick()
                except Exception:
                    self.last_error = "Cadet rehearsal suspended after tick failure"
                    log.exception("Cadet rehearsal suspended")
                    for source_id in tuple(self._assignments):
                        self.release(source_id)
                await asyncio.sleep(.1)
        finally:
            self.operator.close()
            self._assignments.clear()
            self._command_revisions.clear()
            self._frames.clear()

    def status(self):
        return {"enabled": self.enabled, "running": self._task is not None and not self._task.done(),
                "authority": "canonical_camera_manager", "mode": "stationary_ptz_rehearsal",
                "live_performer_tracking": False, "mobile_execution": False,
                "last_error": self.last_error,
                "operator_estimates": {sid: frame.to_dict() for sid, frame in self._frames.items()},
                "assignments": {sid: request.model_dump() for sid, (request, _, _) in self._assignments.items()}}


def create_camera_cadet_router(runtime):
    router = APIRouter(prefix="/api/camera-cadet", tags=["Camera Cadet"])
    @router.get("/status")
    async def status(identity=Depends(require_authenticated_owner)):
        return runtime.status()

    @router.post("/assign/{source_id}")
    async def assign(source_id: str, body: CadetAssignment, identity=Depends(require_authenticated_owner)):
        try:
            return runtime.assign(source_id, body)
        except (ValueError, KeyError) as exc:
            raise HTTPException(400, str(exc)) from None
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from None

    @router.post("/release/{source_id}")
    async def release(source_id: str, identity=Depends(require_authenticated_owner)):
        runtime.release(source_id)
        return runtime.status()

    return router
