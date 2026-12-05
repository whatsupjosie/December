"""Opt-in operator of existing virtual camera sources, not a switcher.

Caller provides live scene data and verified rotation conventions.
No startup hook: the host must explicitly schedule tick and close it.
"""
from __future__ import annotations
import logging
import math

logger = logging.getLogger(__name__)
from .camera_engine import (
    CameraNode, CameraTransform, Euler, Vec3, OperatorMode,
    IntentMode, SceneGraph, ShotSpec, CameraRole, MotionConstraint, ShootingStyle,
)

class AutonomousCameraOperator:
    def __init__(self, manager, scene: SceneGraph, *, pitch_sign: int, yaw_sign: int = 1, yaw_offset: float = 0.0, pose_writer=None):
        if pitch_sign not in (-1, 1):
            raise ValueError("pitch_sign must be explicitly verified")
        self.manager = manager
        self.scene = scene
        if yaw_sign not in (-1, 1) or not math.isfinite(yaw_offset):
            raise ValueError("invalid yaw convention")
        self.pitch_sign = pitch_sign
        self.yaw_sign = yaw_sign
        self.yaw_offset = yaw_offset
        self._pose_writer = pose_writer or manager.update_pose
        self.nodes = {}
        self._expected = {}
        self._sources = {}

    @staticmethod
    def _pose(source):
        return (tuple(source.position), tuple(source.rotation), source.fov)

    def assign(self, source_id: str, shots: list[ShotSpec], *,
               mode: OperatorMode = OperatorMode.AI_OPERATOR,
               shooting_style: ShootingStyle | None = None):
        source = self.manager.get(source_id)
        if source is None:
            raise KeyError(source_id)
        if source_id in self.nodes:
            raise ValueError("release existing operator assignment before reassigning")
        status = self.manager.status(source_id)
        if status is None or not status.online:
            raise ValueError("camera must be online")
        if source.transport.value not in ("virtual", "voxel_3d"):
            raise ValueError("external camera control requires a dedicated adapter")
        if mode not in (OperatorMode.AI_OPERATOR, OperatorMode.BOT_OPERATOR,
                        OperatorMode.SCRIPTED, OperatorMode.AUTONOMOUS_SAFE):
            raise ValueError("operator mode must be autonomous")
        if not shots:
            raise ValueError("explicit shot assignment required")
        p, r, f = self._pose(source)
        if len(p) != 3 or len(r) != 3 or not all(math.isfinite(v) for v in (*p, *r, f)) or not 1 <= f <= 179:
            raise ValueError("invalid canonical camera pose")
        if any(not isinstance(shot, ShotSpec) for shot in shots):
            raise TypeError("assignment must contain ShotSpec objects")
        if len({shot.shot_id for shot in shots}) != len(shots):
            raise ValueError("duplicate shot IDs")
        node = CameraNode(source_id, source.name, operator_mode=mode,
                          intent_mode=IntentMode.HOLD_COMPOSITION,
                          transform=CameraTransform(Vec3(*p),
                              Euler(r[0] * self.pitch_sign, (r[1] - self.yaw_offset) * self.yaw_sign, r[2]), f),
                          motion_constraint=MotionConstraint.STATIONARY_PTZ,
                          shooting_style=shooting_style or ShootingStyle())
        node.load_shot_queue(shots)
        self.nodes[source_id] = node
        self._expected[source_id] = self._pose(source)
        self._sources[source_id] = source
        return node

    def release(self, source_id: str):
        self.nodes.pop(source_id, None)
        self._expected.pop(source_id, None)
        self._sources.pop(source_id, None)

    def close(self):
        self.nodes.clear()
        self._expected.clear()
        self._sources.clear()

    def tick(self, *, unexposed_sources=()):
        """Synchronously propose poses. Any external pose edit revokes ownership.

        Host must serialize ticks and manual controls on its event loop.
        Host must explicitly release before manual input, even if pose is unchanged.
        unexposed_sources must be confirmed absent from Program AND all recording/output paths.
        Omitted or uncertain exposure is treated as visible; Program is always protected.
        """
        frames = {}
        unexposed_sources = frozenset(unexposed_sources)
        for source_id, node in list(self.nodes.items()):
            try:
                if self.nodes.get(source_id) is not node:
                    continue
                source = self.manager.get(source_id)
                status = self.manager.status(source_id)
                if (source is None or source is not self._sources[source_id] or
                        source.transport.value not in ("virtual", "voxel_3d") or
                        status is None or not status.online or
                        self._pose(source) != self._expected[source_id]):
                    self.release(source_id)
                    continue
                # Read switching state for each camera, including synchronous callbacks.
                program = self.manager.get_program_source()
                preview = self.manager.get_preview_source()
                if program and program.source_id == source_id:
                    node.assign_role(CameraRole.PROGRAM)
                elif preview and preview.source_id == source_id:
                    node.assign_role(CameraRole.PREVIEW)
                else:
                    node.assign_role(CameraRole.STANDBY)
                frame = node.tick(self.scene, movement_visible=source_id not in unexposed_sources)
                t = frame.transform
                expected = (tuple(source.position),
                            (t.pitch * self.pitch_sign, t.yaw * self.yaw_sign + self.yaw_offset, source.rotation[2]), t.fov)
                if not all(math.isfinite(v) for v in (*expected[0], *expected[1], expected[2])) or not 1 <= t.fov <= 179:
                    raise ValueError("invalid operator output")
                # Recheck before any write: host callbacks may have reclaimed this source.
                if self.nodes.get(source_id) is not node:
                    continue
                if self.manager.get(source_id) is not source or self._pose(source) != self._expected[source_id]:
                    self.release(source_id)
                    continue
                if expected != self._expected[source_id]:
                    ok = self._pose_writer(source_id, rotation=expected[1], fov=t.fov)
                    if self.nodes.get(source_id) is not node:
                        continue
                    if not ok or self.manager.get(source_id) is not source or self._pose(source) != expected:
                        self.release(source_id)
                        continue
                    self._expected[source_id] = expected
                frames[source_id] = frame
            except Exception:
                if self.nodes.get(source_id) is node:
                    self.release(source_id)
                logger.exception("Camera operator released %s after failure", source_id)
        return frames
