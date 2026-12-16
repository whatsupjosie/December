"""Parallel Camera Cadet runtime: explicit opt-in, authored virtual rehearsal marks only."""
from __future__ import annotations

import asyncio
import logging
import math
import os
import time
from typing import Callable, Literal, Optional, Tuple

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


FOLLOW_HOLD_SECONDS = 1.5      # a followed person who can't be seen: hold where they were last seen this long, then widen


class _Follow:
    """A camera following a person (the Cricket Cadet plan, step 3, 2026-12-14). locate() says where they are now:
    ("ok", metres, ""), ("lost", None, why) or ("end", None, why). notify(camera, what, words) hears lost, widened,
    found and ended."""
    __slots__ = ("subject", "name", "framing", "pan", "locate", "notify", "manifest", "p", "lost_since", "widened",
                 "scene_id")

    def __init__(self, subject, name, framing, pan, locate, notify, manifest, p):
        self.subject, self.name, self.framing, self.pan = subject, name, framing, pan
        self.locate, self.notify, self.manifest, self.p = locate, notify, manifest, p
        self.scene_id = manifest.scene_id
        self.lost_since = None
        self.widened = False

    def tell(self, source_id, what, words=""):
        if self.notify is not None:
            try:
                self.notify(source_id, what, words)
            except Exception:
                log.exception("A follow listener failed")


class CameraCadetRuntime:
    """Uses the canonical manager, never constructs a second CameraEngine or switcher.

    The first mounted mode is an explicitly assigned stationary virtual rehearsal.
    Real participant tracking, ground/aerial execution, and automatic exposure
    decisions require separate authorization and renderer verification.
    """
    def __init__(self, cameras, stage, rust, *, enabled=None, clock=time.monotonic):
        self.clock = clock
        self._follows = {}
        self.cameras = cameras
        self.stage = stage
        self.rust = rust
        self.enabled = (os.getenv("PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL") == "1"
                        if enabled is None else bool(enabled))
        self._origin = object()
        self._task = None
        self._sub = None
        self._assignments = {}
        self._frame_owners = {}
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
        if not ok or after != before + 1 or (source_id not in self._assignments and source_id not in self._follows):
            self.release(source_id, "The camera did not take the move.")
            return False
        self._command_revisions[source_id] = after
        return True

    def _manual_intent(self, source_id, origin):
        if origin is not self._origin:
            self.release(source_id, "Someone moved the camera by hand.")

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
        for source_id in tuple(self._assignments) + tuple(self._follows):
            self.release(source_id, "The camera runtime stopped.")
        self.operator.close()
        self._command_revisions.clear()
        self._frames.clear()
        self.operator.scene = SceneGraph()
        if self._sub is not None:
            self.cameras.unsubscribe_pose_intent(self._sub)
            self._sub = None

    def release(self, source_id, why=""):
        self.operator.release(source_id)
        self._assignments.pop(source_id, None)
        self._command_revisions.pop(source_id, None)
        self._frames.pop(source_id, None)
        owner = self._frame_owners.pop(source_id, None)
        follow = self._follows.pop(source_id, None)
        if owner is not None:
            try:
                owner[1](source_id, "ended", why or "Let go.")
            except Exception:
                log.exception("A frame assignment listener failed")
        if follow is not None:
            follow.tell(source_id, "ended", why or "Let go.")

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

    def _may_drive(self, source_id):
        if not self.enabled or self._task is None or self._task.done():
            raise RuntimeError("Camera Cadet rehearsal is disabled")
        if not self.rust.cadet_control_ready(source_id):
            raise RuntimeError("Native renderer has not acknowledged this camera or is unhealthy")
        source = self.cameras.get(source_id)
        if (source is None or source.is_private or source.transport.value != "voxel_3d"
                or source.endpoint != "rust://" + source_id or not source_id.startswith("rust_cam_")):
            raise ValueError("Select a public, canonical native Rust camera")
        if source_id in self._assignments or source_id in self._follows:
            raise ValueError("Release existing assignment before reassigning")

    def _stage_in_metres(self):
        manifest = self.stage.scene
        if manifest is None:
            raise ValueError("Load the stage scene first")
        if manifest.scale_calibration.meters_per_unit != 1.0:
            raise ValueError("Rehearsal requires metre-calibrated scene coordinates")
        return manifest

    def _shot(self, source_id, scene_id, target, framing, pan):
        return dict(shots=[ShotSpec(target, scene_id,
            targets=[TargetSpec(target, framing_goal=framing, maintain_headroom=False)], framing_type=framing)],
            shooting_style=ShootingStyle(pan_style=PanStyle(pan), visible_zoom=False))

    def follow(self, source_id, subject, name, locate: Callable[[], Tuple[str, Optional[tuple], str]],
               framing="medium_shot", pan="smooth", notify=None):
        """Keep a camera on a person who moves: each tick the person goes into the camera's scene where they are now,
        instead of a fixed mark. Lost: the camera holds, then widens, and says so. A hand on the camera or the person
        going into the dressing room ends it at once."""
        if framing not in ("close_up", "medium_shot", "full_shot", "wide_shot") or pan not in (
                "deliberate", "smooth", "whip", "shaky"):
            raise ValueError("Framing is close_up, medium_shot, full_shot or wide_shot; pan is deliberate, smooth, "
                             "whip or shaky")
        self._may_drive(source_id)
        manifest = self._stage_in_metres()
        state, p, why = locate()
        if state != "ok" or p is None:
            raise ValueError(why or f"{name} can't be seen on the stage")
        target = "person:" + source_id
        self.operator.assign(source_id, **self._shot(source_id, manifest.scene_id, target, framing, pan))
        self._follows[source_id] = _Follow(subject, name, framing, pan, locate, notify, manifest, tuple(p))
        self._command_revisions[source_id] = self.cameras.pose_command_revision(source_id)
        return self.status()

    def _reframe(self, source_id, follow, framing):
        node = self.operator.nodes.get(source_id)
        if node is not None:
            node.load_shot_queue(self._shot(source_id, follow.scene_id, "person:" + source_id, framing,
                                            follow.pan)["shots"])

    def _tick_follow(self, source_id, follow, scene, now):
        source = self.cameras.get(source_id)
        if (self.stage.scene is not follow.manifest or source is None
                or source.is_private or source.transport.value != "voxel_3d"
                or source.endpoint != "rust://" + source_id
                or not self.rust.cadet_control_ready(source_id)
                or self.cameras.pose_command_revision(source_id) != self._command_revisions.get(source_id)):
            self.release(source_id, "The stage scene or the camera changed, or the renderer stopped answering.")
            return
        state, p, why = follow.locate()
        if state == "end":
            self.release(source_id, why)
            return
        if state == "ok" and p is not None and len(p) == 3 and all(math.isfinite(v) and abs(v) <= 10000 for v in p):
            follow.p = tuple(p)
            if follow.lost_since is not None:
                follow.lost_since = None
                if follow.widened:
                    follow.widened = False
                    self._reframe(source_id, follow, follow.framing)
                follow.tell(source_id, "found", f"{follow.name} is back in view.")
        else:
            if follow.lost_since is None:
                follow.lost_since = now
                follow.tell(source_id, "lost", why or f"{follow.name} can't be seen.")
            if not follow.widened and now - follow.lost_since >= FOLLOW_HOLD_SECONDS:
                follow.widened = True
                self._reframe(source_id, follow, "wide_shot")
                follow.tell(source_id, "widened", f"Still can't see {follow.name}, so the camera went wide.")
        # held where they were last seen while lost
        scene.register(SceneObject("person:" + source_id, follow.name, Vec3(*follow.p), Vec3(.5, 1.8, .4)))

    def lost_for(self, source_id):
        follow = self._follows.get(source_id)
        if follow is None or follow.lost_since is None:
            return 0.0
        return max(0.0, self.clock() - follow.lost_since)

    def following(self, source_id):
        follow = self._follows.get(source_id)
        return None if follow is None else follow.subject

    def assign(self, source_id, request):
        self._assign(source_id, request)
        return self.status()

    def assign_for_order(self, source_id, request, *, notify):
        """Return a release handle belonging only to this framing assignment."""
        if not callable(notify):
            raise TypeError("An order-owned frame requires a revocation listener")
        self._assign(source_id, request)
        token = object()
        self._frame_owners[source_id] = (token, notify)

        def release_owned(why):
            owner = self._frame_owners.get(source_id)
            if owner is None or owner[0] is not token:
                return False
            self.release(source_id, why)
            return True

        return release_owned

    def _assign(self, source_id, request):
        self._may_drive(source_id)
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

    def tick(self):
        scene = SceneGraph()
        for source_id, assignment in tuple(self._assignments.items()):
            if self._assignments.get(source_id) is not assignment:
                continue  # another camera's revocation may have ended the same order
            request, manifest, p = assignment
            try:
                current, current_p = self._mark(request)
                source = self.cameras.get(source_id)
                if (current is not manifest or current_p != p or source is None
                        or source.is_private or source.transport.value != "voxel_3d"
                        or source.endpoint != "rust://" + source_id
                        or not self.rust.cadet_control_ready(source_id)
                        or self.cameras.pose_command_revision(source_id) != self._command_revisions.get(source_id)):
                    self.release(source_id, "The scene or the camera changed, or the renderer stopped answering.")
                    continue
                scene.register(SceneObject("mark:" + source_id, request.mark_id,
                    Vec3(*p), Vec3(.4, .9, .3)))
            except (TypeError, ValueError, AttributeError):
                self.release(source_id, "The authored blocking mark is no longer valid.")
        now = self.clock()
        for source_id, follow in tuple(self._follows.items()):
            try:
                self._tick_follow(source_id, follow, scene, now)
            except (TypeError, ValueError, AttributeError):
                self.release(source_id, "The follow could not be worked out.")
        self.operator.scene = scene
        # The Cadet never waits on anyone. It steps toward its framing live, every tick; the Rust
        # bridge sends each camera's newest pose only, so these steps cannot pile up a backlog.
        self._frames = self.operator.tick()  # Unknown recording exposure is treated as visible.
        for source_id in tuple(self._assignments) + tuple(self._follows):
            if source_id not in self.operator.nodes:
                self.release(source_id, "The camera operator let go.")

    async def _run(self):
        try:
            while True:
                try:
                    if self._assignments or self._follows:
                        self.tick()
                except Exception:
                    self.last_error = "Cadet rehearsal suspended after tick failure"
                    log.exception("Cadet rehearsal suspended")
                    for source_id in tuple(self._assignments) + tuple(self._follows):
                        self.release(source_id, "The camera runtime stopped after a fault.")
                await asyncio.sleep(.1)
        finally:
            for source_id in tuple(self._assignments) + tuple(self._follows):
                self.release(source_id, "The camera runtime stopped.")
            self.operator.close()
            self._command_revisions.clear()
            self._frames.clear()

    def status(self):
        return {"enabled": self.enabled, "running": self._task is not None and not self._task.done(),
                "authority": "canonical_camera_manager", "mode": "stationary_ptz_rehearsal",
                "live_performer_tracking": bool(self._follows), "mobile_execution": False,
                "rendered_picture_checked": False,
                "following": {sid: {"person": f.subject, "name": f.name, "framing": f.framing, "pan": f.pan,
                                    "lost": f.lost_since is not None, "widened": f.widened}
                              for sid, f in self._follows.items()},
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
