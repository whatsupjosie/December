"""Opt-in operator of existing virtual camera sources, not a switcher.

Caller provides live scene data and verified rotation conventions.
No startup hook: the host must explicitly schedule tick and close it.
"""
from __future__ import annotations
import logging

logger = logging.getLogger(__name__)
from .camera_engine import (
    CameraNode, CameraTransform, Euler, Vec3, OperatorMode,
    IntentMode, SceneGraph, ShotSpec, CameraRole, MotionConstraint, ShootingStyle,
)

class AutonomousCameraOperator:
    def __init__(self, manager, scene: SceneGraph, *, pitch_sign: int):
        if pitch_sign not in (-1, 1):
            raise ValueError("pitch_sign must be explicitly verified")
        self.manager = manager
        self.scene = scene
        self.pitch_sign = pitch_sign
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
        if source.transport.value not in ("virtual", "voxel_3d"):
            raise ValueError("external camera control requires a dedicated adapter")
        if mode not in (OperatorMode.AI_OPERATOR, OperatorMode.BOT_OPERATOR,
                        OperatorMode.SCRIPTED, OperatorMode.AUTONOMOUS_SAFE):
            raise ValueError("operator mode must be autonomous")
        if not shots:
            raise ValueError("explicit shot assignment required")
        p, r, f = self._pose(source)
        node = CameraNode(source_id, source.name, operator_mode=mode,
                          intent_mode=IntentMode.HOLD_COMPOSITION,
                          transform=CameraTransform(Vec3(*p),
                              Euler(r[0] * self.pitch_sign, r[1], r[2]), f),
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
        program = self.manager.get_program_source()
        preview = self.manager.get_preview_source()
        for source_id, node in list(self.nodes.items()):
            source = self.manager.get(source_id)
            status = self.manager.status(source_id)
            if (source is None or source is not self._sources[source_id] or
                    source.transport.value not in ("virtual", "voxel_3d") or
                    status is None or not status.online or
                    self._pose(source) != self._expected[source_id]):
                self.release(source_id)
                continue
            if program and program.source_id == source_id:
                node.assign_role(CameraRole.PROGRAM)
            elif preview and preview.source_id == source_id:
                node.assign_role(CameraRole.PREVIEW)
            else:
                node.assign_role(CameraRole.STANDBY)
            try:
                frame = node.tick(self.scene, movement_visible=source_id not in unexposed_sources)
                t = frame.transform
                # Never move the camera mount or alter audio/recording/switch state.
                expected = (tuple(source.position),
                            (t.pitch * self.pitch_sign, t.yaw, source.rotation[2]), t.fov)
                if expected != self._expected[source_id]:
                    if not self.manager.update_pose(source_id, rotation=expected[1], fov=t.fov):
                        self.release(source_id)
                        continue
                    if source_id not in self.nodes:
                        continue
                    if self._pose(source) != expected:
                        self.release(source_id)
                        continue
                    self._expected[source_id] = expected
                frames[source_id] = frame
            except Exception:
                # Fail closed on a bad operator assignment. Other cameras remain usable.
                self.release(source_id)
                logger.exception("Camera operator released %s after failure", source_id)
        return frames
