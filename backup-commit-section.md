## Commit ledger and individual patches

| Commit | Date returned by GitHub | Message |
|---|---|---|
| [`9da8b345d1ad`](https://github.com/whatsupjosie/December/commit/9da8b345d1adb22fa0222f74e0bc808507f79a3b) | 2026-12-05T06:43:09Z | Port existing Camera Cadet source from Dec 3: modules/camera_engine.py |
| [`d2b16b75b117`](https://github.com/whatsupjosie/December/commit/d2b16b75b1170cec4a3b76dccada65455e8725ff) | 2026-12-05T06:43:12Z | Port existing Camera Cadet source from Dec 3: modules/autonomous_camera_operator.py |
| [`55650fe7af85`](https://github.com/whatsupjosie/December/commit/55650fe7af85ae95fd33651759be17a289ad16c8) | 2026-12-05T06:43:14Z | Port existing Camera Cadet source from Dec 3: modules/drone_planning.py |
| [`edb8245fa765`](https://github.com/whatsupjosie/December/commit/edb8245fa76565e408a5fbc93a4da43291f611b5) | 2026-12-05T06:43:16Z | Port existing Camera Cadet source from Dec 3: tests/test_autonomous_camera_operator_hardening.py |
| [`a57949002ac2`](https://github.com/whatsupjosie/December/commit/a57949002ac2ad739c227f1e086ea434808ddf42) | 2026-12-05T06:43:17Z | Port existing Camera Cadet source from Dec 3: tests/test_drone_planning.py |
| [`63d680f7c929`](https://github.com/whatsupjosie/December/commit/63d680f7c929757db8eea10176267ab942802dfb) | 2026-12-05T06:43:46Z | Exercise parallel Camera Cadet against actual canonical CameraManager |
| [`bfd7bdfa8b07`](https://github.com/whatsupjosie/December/commit/bfd7bdfa8b0793d8057850b0cd7a1328beff0f4d) | 2026-12-05T06:43:47Z | Run focused Camera Cadet integration gate on isolated branch |
| [`7e57057e5e94`](https://github.com/whatsupjosie/December/commit/7e57057e5e94bf998f6e501cc2ef57875b04c31b) | 2026-12-05T06:47:17Z | Connect parallel camera authority boundary: modules/cameras.py |
| [`fa72ce7c09ac`](https://github.com/whatsupjosie/December/commit/fa72ce7c09ac9918a4531e6fad2fad7d96723cde) | 2026-12-05T06:47:19Z | Connect parallel camera authority boundary: modules/autonomous_camera_operator.py |
| [`c23515ed3f2b`](https://github.com/whatsupjosie/December/commit/c23515ed3f2b26a69582531cc01128925ef9db41) | 2026-12-05T06:48:11Z | Mount opt-in Camera Cadet on canonical native rehearsal marks |
| [`14179e2d2db5`](https://github.com/whatsupjosie/December/commit/14179e2d2db50e717c2819c02968a76bd6d2d828) | 2026-12-05T06:48:23Z | Wire supplemental Camera Cadet into real Reach startup and shutdown |
| [`34475194cf4f`](https://github.com/whatsupjosie/December/commit/34475194cf4f02f8f12ecbacd4de5adb07d29471) | 2026-12-05T06:49:01Z | Test mounted rehearsal lifecycle, native axes and idempotent manual release |
| [`221e376477d5`](https://github.com/whatsupjosie/December/commit/221e376477d5143c6a5918639b105b4bf642ec13) | 2026-12-05T06:49:04Z | Compile and run complete focused Camera Cadet integration gate |
| [`03392387da47`](https://github.com/whatsupjosie/December/commit/03392387da47a918417852ca6cdc53510bd5cf55) | 2026-12-05T06:49:53Z | Keep existing studio operational if optional Cadet cannot load |
| [`2f9cdc87fe55`](https://github.com/whatsupjosie/December/commit/2f9cdc87fe55347dd9acfd844adff0f136a77b7a) | 2026-12-05T06:49:55Z | Record actual integration, enablement and unverified build boundaries |
| [`30f89c473ee5`](https://github.com/whatsupjosie/December/commit/30f89c473ee594e6a2f4806d5bd8535c32e59935) | 2026-12-05T06:50:09Z | Integrate parallel Camera Cadet into Main Assembly  Integrate supplemental Camera Cadet and native rehearsal runtime |

### 9da8b345d1adb22fa0222f74e0bc808507f79a3b

Port existing Camera Cadet source from Dec 3: modules/camera_engine.py

```diff
@@ -0,0 +1,1417 @@
+"""
+modules/camera_engine.py  —  PubCast Unified Camera Engine  v2
+════════════════════════════════════════════════════════════════════════════════
+
+One engine.  Two internal layers.  One registry.  No seam.
+
+Architecture:
+  CameraEngine
+    ├── SceneGraph          world truth — cameras query, never rebuild
+    ├── ShotResolver        translates intent → concrete transform (the smart part)
+    ├── CameraNode          per-camera: role, intent, transform, fallback
+    │     └── TargetTracker smooth interpolation only, no intelligence
+    ├── TickLoop            30fps asyncio background task (starts on boot)
+    └── StudioEventBus      all cross-system communication goes here
+
+Design rules enforced structurally:
+  - A return shot is a VIEW EVENT, not a rebuild event.
+  - Cameras are queries against a known world, not engines of reconstruction.
+  - The tick loop runs; routes serve its last-known state. Nothing computes on request.
+  - Fallback is PROACTIVE: ShotResolver flags degradation before the cut.
+  - EVO subscribes to the bus. EVO never calls engine methods directly.
+
+Coordinate convention:
+  +X right, +Y up, camera at +Z looks toward -Z.
+  Forward vector at yaw=0: (sin(0), 0, -cos(0)) = (0, 0, -1).
+
+Rear View Foresight LLC — Feic Mo Chroí — 2026
+"""
+from __future__ import annotations
+
+import asyncio
+import logging
+import copy
+import math
+import time
+from dataclasses import dataclass, field
+from enum import Enum
+from typing import Any, Callable, Dict, List, Optional, Tuple
+
+logger = logging.getLogger("pubcast.camera")
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Math  (maps 1:1 to glam in Rust)
+# ══════════════════════════════════════════════════════════════════════════════
+
+@dataclass
+class Vec3:
+    x: float = 0.0
+    y: float = 0.0
+    z: float = 0.0
+
+    def __add__(self, o: "Vec3") -> "Vec3":
+        return Vec3(self.x + o.x, self.y + o.y, self.z + o.z)
+
+    def __sub__(self, o: "Vec3") -> "Vec3":
+        return Vec3(self.x - o.x, self.y - o.y, self.z - o.z)
+
+    def __mul__(self, s: float) -> "Vec3":
+        return Vec3(self.x * s, self.y * s, self.z * s)
+
+    def length(self) -> float:
+        return math.sqrt(self.x**2 + self.y**2 + self.z**2)
+
+    def normalized(self) -> "Vec3":
+        l = self.length()
+        return Vec3(self.x / l, self.y / l, self.z / l) if l > 1e-9 else Vec3(0, 0, -1)
+
+    def dot(self, o: "Vec3") -> float:
+        return self.x * o.x + self.y * o.y + self.z * o.z
+
+    def lerp(self, o: "Vec3", t: float) -> "Vec3":
+        t = max(0.0, min(1.0, t))
+        return Vec3(self.x + (o.x - self.x) * t,
+                    self.y + (o.y - self.y) * t,
+                    self.z + (o.z - self.z) * t)
+
+    def to_dict(self) -> dict:
+        return {"x": round(self.x, 4), "y": round(self.y, 4), "z": round(self.z, 4)}
+
+
+@dataclass
+class Euler:
+    pitch: float = 0.0
+    yaw:   float = 0.0
+    roll:  float = 0.0
+
+    def lerp(self, o: "Euler", t: float) -> "Euler":
+        t = max(0.0, min(1.0, t))
+        def _la(a: float, b: float) -> float:
+            d = ((b - a) + 180) % 360 - 180
+            return a + d * t
+        return Euler(_la(self.pitch, o.pitch), _la(self.yaw, o.yaw), _la(self.roll, o.roll))
+
+    def to_dict(self) -> dict:
+        return {"pitch": round(self.pitch, 3),
+                "yaw":   round(self.yaw,   3),
+                "roll":  round(self.roll,  3)}
+
+
+@dataclass
+class CameraTransform:
+    position: Vec3  = field(default_factory=lambda: Vec3(0, 1.7, 5))
+    rotation: Euler = field(default_factory=Euler)
+    fov:      float = 60.0
+
+    def lerp_to(self, o: "CameraTransform", t: float) -> "CameraTransform":
+        t = max(0.0, min(1.0, t))
+        return CameraTransform(
+            self.position.lerp(o.position, t),
+            self.rotation.lerp(o.rotation, t),
+            self.fov + (o.fov - self.fov) * t,
+        )
+
+    @property
+    def yaw(self) -> float:
+        return self.rotation.yaw
+
+    @property
+    def pitch(self) -> float:
+        return self.rotation.pitch
+
+    def to_dict(self) -> dict:
+        return {"position": self.position.to_dict(),
+                "rotation": self.rotation.to_dict(),
+                "fov":      round(self.fov, 2)}
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Scene graph
+# ══════════════════════════════════════════════════════════════════════════════
+
+class ObjectClass(str, Enum):
+    STATIC          = "static"
+    LAZY_UPDATE     = "lazy_update"
+    DYNAMIC         = "dynamic"
+    DESTRUCTIBLE    = "destructible"
+    SAFETY_CRITICAL = "safety_critical"
+
+
+@dataclass
+class SceneObject:
+    object_id:    str
+    name:         str
+    position:     Vec3
+    bounds:       Vec3
+    object_class: ObjectClass = ObjectClass.STATIC
+    is_dirty:     bool = False
+    cue_armed:    bool = False
+    occupied:     bool = False
+    priority:     int  = 5
+
+    def to_dict(self) -> dict:
+        return {"object_id": self.object_id, "name": self.name,
+                "class": self.object_class.value, "position": self.position.to_dict(),
+                "dirty": self.is_dirty, "cue_armed": self.cue_armed,
+                "occupied": self.occupied, "priority": self.priority}
+
+
+@dataclass(frozen=True)
+class TrackPose:
+    """Immutable authored pose on the authoritative performance clock (seconds)."""
+    position: Tuple[float, float, float]
+    rotation: Optional[Tuple[float, float, float]] = None
+
+
+@dataclass(frozen=True)
+class PerformanceTimeline:
+    """Read-only sample interface; host supplies the real animation evaluator.
+
+    sampler must return TrackPose or None outside the authored interval.
+    A path without timing is not a performance timeline.
+    """
+    revision: str
+    sampler: Callable[[float], Optional[TrackPose]]
+
+    def sample(self, seconds: float) -> Optional[TrackPose]:
+        if not math.isfinite(seconds):
+            return None
+        pose = self.sampler(seconds)
+        if pose is None or not isinstance(pose, TrackPose):
+            return None
+        if len(pose.position) != 3 or not all(math.isfinite(v) for v in pose.position):
+            return None
+        if pose.rotation is not None and (len(pose.rotation) != 3 or
+                not all(math.isfinite(v) for v in pose.rotation)):
+            return None
+        return pose
+
+
+class SceneGraph:
+    """
+    The virtual world's source of truth.
+    Cameras QUERY this. They do not UPDATE it.
+    A return shot to the table is a VIEW EVENT, not a table reconstruction.
+    """
+
+    def __init__(self) -> None:
+        self._objects: Dict[str, SceneObject] = {}
+        self._performance_time: Optional[float] = None
+        self._performance_tracks: Dict[str, PerformanceTimeline] = {}
+
+    def set_performance_snapshot(self, seconds: Optional[float],
+                                 tracks: Dict[str, PerformanceTimeline]) -> None:
+        """Host publishes active take time and tracks together each tick.
+
+        Pass None/empty tracks on pause, seek, free roam, or invalid clock.
+        The camera cannot advance the performance clock or change choreography.
+        """
+        if seconds is not None and not math.isfinite(seconds):
+            raise ValueError("performance time must be finite")
+        self._performance_time = seconds
+        self._performance_tracks = dict(tracks) if seconds is not None else {}
+
+    def planned_pose(self, object_id: str, offset_seconds: float = 0.0) -> Optional[TrackPose]:
+        track = self._performance_tracks.get(object_id)
+        if track is None or self._performance_time is None:
+            return None
+        try:
+            return track.sample(self._performance_time + offset_seconds)
+        except Exception:
+            logger.warning("Performance track unavailable for %s", object_id, exc_info=True)
+            return None
+
+    def clear_performance_snapshot(self) -> None:
+        self.set_performance_snapshot(None, {})
+
+    def register(self, obj: SceneObject) -> None:
+        self._objects[obj.object_id] = obj
+
+    def update(self, object_id: str, **kwargs: Any) -> bool:
+        obj = self._objects.get(object_id)
+        if not obj:
+            return False
+        for k, v in kwargs.items():
+            if hasattr(obj, k):
+                setattr(obj, k, v)
+        return True
+
+    def get(self, object_id: str) -> Optional[SceneObject]:
+        return self._objects.get(object_id)
+
+    def all_objects(self) -> List[SceneObject]:
+        return list(self._objects.values())
+
+    def query_frustum(self, transform: CameraTransform,
+                      max_distance: float = 20.0) -> List[SceneObject]:
+        """
+        Objects visible from this transform.
+        Convention: yaw=0 → forward = (0, 0, -1).
+        """
+        visible: List[SceneObject] = []
+        half_fov = math.radians(transform.fov * 0.5) * 1.15
+        yr       = math.radians(transform.yaw)
+        pr       = math.radians(transform.pitch)
+        fw       = Vec3(math.sin(yr) * math.cos(pr), -math.sin(pr),
+                        -math.cos(yr) * math.cos(pr))
+
+        for obj in self._objects.values():
+            to_obj = obj.position - transform.position
+            dist   = to_obj.length()
+            if dist < 0.01 or dist > max_distance:
+                continue
+            dot   = fw.dot(to_obj.normalized())
+            angle = math.acos(max(-1.0, min(1.0, dot)))
+            if angle <= half_fov:
+                visible.append(obj)
+
+        visible.sort(key=lambda o: o.priority)
+        return visible
+
+    def to_dict(self) -> dict:
+        return {oid: obj.to_dict() for oid, obj in self._objects.items()}
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Enumerations
+# ══════════════════════════════════════════════════════════════════════════════
+
+class CameraRole(str, Enum):
+    PROGRAM        = "program"
+    PREVIEW        = "preview"
+    STANDBY        = "standby"
+    ANALYSIS       = "analysis"
+    RECORDING_ONLY = "recording_only"
+
+
+class CameraType(str, Enum):
+    VIRTUAL_SCENE = "virtual_scene"
+    EXTERNAL_FEED = "external_feed"
+
+
+class CameraTransport(str, Enum):
+    VIRTUAL = "virtual"
+    NDI     = "ndi"
+    RTMP    = "rtmp"
+    SRT     = "srt"
+    WEBCAM  = "webcam"
+    FILE    = "file"
+    RTSP    = "rtsp"
+    VOXEL_3D = "voxel_3d"
+
+
+class OperatorMode(str, Enum):
+    MANUAL_HUMAN    = "manual_human"
+    AI_OPERATOR     = "ai_operator"
+    BOT_OPERATOR    = "bot_operator"
+    SCRIPTED        = "scripted"
+    LOCKED_OFF      = "locked_off"
+    AUTONOMOUS_SAFE = "autonomous_safe"
+
+
+class MotionConstraint(str, Enum):
+    UNRESTRICTED = "unrestricted"
+    STATIONARY_PTZ = "stationary_ptz"
+
+
+class PanStyle(str, Enum):
+    DELIBERATE = "deliberate"
+    SMOOTH = "smooth"
+    WHIP = "whip"
+    SHAKY = "shaky"
+
+
+class AcquisitionMode(str, Enum):
+    RAPID = "rapid"
+    STYLED = "styled"
+
+
+@dataclass(frozen=True)
+class ShootingStyle:
+    """Camera defaults; a shot may override these without altering mount restraint."""
+    framing_lock: Optional[str] = None
+    pan_style: PanStyle = PanStyle.SMOOTH
+    acquisition: AcquisitionMode = AcquisitionMode.RAPID
+    visible_zoom: bool = False
+    shake_degrees: float = 0.35
+
+    def __post_init__(self):
+        if self.framing_lock not in (None, "extreme_close_up", "close_up",
+                "medium_close_up", "medium_shot", "full_shot", "wide_shot"):
+            raise ValueError("unsupported framing lock")
+        if not isinstance(self.visible_zoom, bool):
+            raise ValueError("visible_zoom must be boolean")
+        if not math.isfinite(self.shake_degrees) or not 0 <= self.shake_degrees <= 2:
+            raise ValueError("shake_degrees must be between 0 and 2")
+        object.__setattr__(self, "pan_style", PanStyle(self.pan_style))
+        object.__setattr__(self, "acquisition", AcquisitionMode(self.acquisition))
+
+    def to_dict(self) -> dict:
+        return {"framing_lock": self.framing_lock, "pan_style": self.pan_style.value,
+                "acquisition": self.acquisition.value, "visible_zoom": self.visible_zoom,
+                "shake_degrees": self.shake_degrees}
+
+
+class IntentMode(str, Enum):
+    FOLLOW_SUBJECT    = "follow_subject"
+    HOLD_COMPOSITION  = "hold_composition"
+    WATCH_CUE_OBJECT  = "watch_cue_object"
+    PREPARE_NEXT_SHOT = "prepare_next_shot"
+    HOLD_WIDE         = "hold_wide"
+    REACTION_COVERAGE = "reaction_coverage"
+
+
+class FollowBehavior(str, Enum):
+    LOCKED      = "locked"
+    SOFT_FOLLOW = "soft_follow"
+    ANTICIPATE  = "anticipate"
+    DRIFT       = "drift"
+
+
+class TrackingMode(str, Enum):
+    AUTO = "auto"
+    REACTIVE = "reactive"
+    PREDICTIVE = "predictive"
+    CHOREOGRAPHED = "choreographed"
+
+
+class ShotStatus(str, Enum):
+    QUEUED     = "queued"
+    PREHEATING = "preheating"
+    READY      = "ready"
+    LIVE       = "live"
+    COMPLETED  = "completed"
+    BLOCKED    = "blocked"
+    FALLBACK   = "fallback"
+
+
+_FALLBACK_ORDER = ["none", "preserve_intent", "simplified_continuation",
+                   "coverage_preservation", "neutral_hold"]
+
+
+class FallbackLevel(str, Enum):
+    NONE                    = "none"
+    PRESERVE_INTENT         = "preserve_intent"
+    SIMPLIFIED_CONTINUATION = "simplified_continuation"
+    COVERAGE_PRESERVATION   = "coverage_preservation"
+    NEUTRAL_HOLD            = "neutral_hold"
+
+    def worse_than(self, other: "FallbackLevel") -> bool:
+        return _FALLBACK_ORDER.index(self.value) > _FALLBACK_ORDER.index(other.value)
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Shot spec & queue
+# ══════════════════════════════════════════════════════════════════════════════
+
+@dataclass
+class TargetSpec:
+    target_id:         str
+    framing_goal:      str            = "medium_shot"
+    follow_behavior:   FollowBehavior = FollowBehavior.SOFT_FOLLOW
+    maintain_headroom: bool           = True
+    preserve_eyeline:  bool           = True
+    priority:          int            = 1
+    dead_zone_degrees: float          = 0.75
+    anticipation_seconds: float       = 0.35
+    tracking_mode:     TrackingMode   = TrackingMode.AUTO
+    track_tolerance_m: float          = 0.10
+
+
+@dataclass
+class ShotSpec:
+    shot_id:           str
+    scene_id:          str
+    priority:          int              = 10
+    targets:           List[TargetSpec] = field(default_factory=list)
+    framing_type:      str              = "medium_shot"
+    fov_override:      Optional[float]  = None
+    cue_conditions:    List[str]        = field(default_factory=list)
+    fallback_shot_ids: List[str]        = field(default_factory=list)
+    status:            ShotStatus       = ShotStatus.QUEUED
+    shooting_style:    Optional[ShootingStyle] = None
+
+
+class ShotQueue:
+    def __init__(self) -> None:
+        self._shots: List[ShotSpec] = []
+
+    def load(self, shots: List[ShotSpec]) -> None:
+        self._shots = sorted(copy.deepcopy(shots), key=lambda s: s.priority)
+
+    def current(self) -> Optional[ShotSpec]:
+        for s in self._shots:
+            if s.status in (ShotStatus.QUEUED, ShotStatus.PREHEATING,
+                            ShotStatus.READY, ShotStatus.LIVE):
+                return s
+        return None
+
+    def peek_next(self) -> Optional[ShotSpec]:
+        found = False
+        for s in self._shots:
+            if found and s.status == ShotStatus.QUEUED:
+                return s
+            if s.status in (ShotStatus.LIVE, ShotStatus.PREHEATING, ShotStatus.READY):
+                found = True
+        return None
+
+    def clear(self) -> None:
+        self._shots.clear()
+
+    def __len__(self) -> int:
+        return len(self._shots)
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Shot evaluation
+# ══════════════════════════════════════════════════════════════════════════════
+
+@dataclass
+class ShotEvaluation:
+    composition_score: float = 1.0
+    visibility_score:  float = 1.0
+    continuity_score:  float = 1.0
+    stability_score:   float = 1.0
+    overall:           float = 1.0
+    quality:           str   = "excellent"
+    notes:             List[str] = field(default_factory=list)
+
+    def compute(self) -> None:
+        self.overall = (self.composition_score * 0.35 +
+                        self.visibility_score  * 0.35 +
+                        self.continuity_score  * 0.15 +
+                        self.stability_score   * 0.15)
+        if   self.overall >= 0.85: self.quality = "excellent"
+        elif self.overall >= 0.70: self.quality = "good"
+        elif self.overall >= 0.50: self.quality = "acceptable"
+        elif self.overall >= 0.30: self.quality = "degraded"
+        else:                      self.quality = "unusable"
+
+    def to_dict(self) -> dict:
+        return {"composition": round(self.composition_score, 3),
+                "visibility":  round(self.visibility_score,  3),
+                "continuity":  round(self.continuity_score,  3),
+                "stability":   round(self.stability_score,   3),
+                "overall":     round(self.overall,           3),
+                "quality":     self.quality,
+                "notes":       self.notes}
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Shot resolver  —  THE intelligence layer
+# Cameras are not smart. The resolver is smart.
+# ══════════════════════════════════════════════════════════════════════════════
+
+class ShotResolver:
+    """
+    Given a camera's current intent and the scene graph, produce:
+      - A desired CameraTransform to interpolate toward
+      - A ShotEvaluation scoring achievability
+      - A recommended FallbackLevel if the shot is compromised
+
+    This is the correct place for:
+      - Headroom calculation
+      - Anticipation leading
+      - Pre-shot feasibility detection
+      - 180-degree line checking (stub for next sprint)
+
+    Bots and AI operators set intent on the camera.
+    The resolver translates that intent into transform every tick.
+    The camera applies it. Intelligence and motion are decoupled.
+    """
+
+    HEADROOM_OFFSET    = 0.28
+    ANTICIPATION_LEAD  = 0.35
+    RECOVERY_THRESHOLD = 0.82
+
+    def __init__(self) -> None:
+        self._velocity_cache: Dict[str, Vec3] = {}
+        self._last_positions: Dict[str, Vec3] = {}
+
+    def reset_tracking(self) -> None:
+        self._velocity_cache.clear()
+        self._last_positions.clear()
+
+    def resolve(
+        self,
+        current: CameraTransform,
+        target:  Optional[TargetSpec],
+        intent:  IntentMode,
+        scene:   SceneGraph,
+        dt:      float,
+        fov_override: Optional[float] = None,
+    ) -> Tuple[CameraTransform, ShotEvaluation, FallbackLevel]:
+        eval_    = ShotEvaluation()
+        fallback = FallbackLevel.NONE
+
+        if intent in (IntentMode.HOLD_COMPOSITION, IntentMode.HOLD_WIDE):
+            eval_.compute()
+            return current, eval_, fallback
+        if target is None:
+            eval_.visibility_score = 0.0
+            eval_.composition_score = 0.0
+            eval_.notes.append("no_target_assigned")
+            eval_.compute()
+            return current, eval_, FallbackLevel.PRESERVE_INTENT
+
+        obj = scene.get(target.target_id)
+        if obj is None:
+            eval_.visibility_score = 0.0
+            eval_.composition_score = 0.0
+            eval_.notes.append("target_not_in_scene")
+            eval_.compute()
+            return current, eval_, FallbackLevel.PRESERVE_INTENT
+
+        # Target position with headroom
+        look_at = Vec3(
+            obj.position.x,
+            obj.position.y + (self.HEADROOM_OFFSET if target.maintain_headroom else 0.0),
+            obj.position.z,
+        )
+
+        # Velocity estimate for anticipation
+        last = self._last_positions.get(target.target_id)
+        vel  = self._velocity_cache.get(target.target_id, Vec3())
+        if last is not None and dt > 0:
+            raw = (obj.position - last) * (1.0 / dt)
+            vel = vel.lerp(raw, 0.25)
+        self._velocity_cache[target.target_id] = vel
+        self._last_positions[target.target_id] = Vec3(
+            obj.position.x, obj.position.y, obj.position.z)
+
+        mode = TrackingMode(target.tracking_mode)
+        lead = max(0.0, min(1.0, target.anticipation_seconds))
+        planned_now = planned_next = None
+        if mode in (TrackingMode.AUTO, TrackingMode.CHOREOGRAPHED):
+            planned_now = scene.planned_pose(target.target_id)
+            planned_next = scene.planned_pose(target.target_id, lead)
+        # Verify the authored track still matches observed world truth. Never aim at
+        # stale choreography after an interruption or performer deviation.
+        tolerance = max(0.0, min(1.0, target.track_tolerance_m))
+        if (planned_now is not None and planned_next is not None and
+                (Vec3(*planned_now.position) - obj.position).length() <= tolerance):
+            look_at = look_at + (Vec3(*planned_next.position) - Vec3(*planned_now.position))
+            eval_.notes.append("tracking:choreographed")
+        elif mode == TrackingMode.PREDICTIVE or (mode in (TrackingMode.AUTO, TrackingMode.CHOREOGRAPHED)
+                and target.follow_behavior == FollowBehavior.ANTICIPATE):
+            # Bound extrapolation to avoid chasing mocap spikes or teleports.
+            offset = vel * lead
+            if offset.length() > 1.5:
+                offset = offset.normalized() * 1.5
+            look_at = look_at + offset
+            eval_.notes.append("tracking:predictive")
+        else:
+            eval_.notes.append("tracking:reactive")
+        if mode == TrackingMode.CHOREOGRAPHED and "tracking:choreographed" not in eval_.notes:
+            eval_.notes.append("authored_track_unavailable_or_diverged")
+
+        # Desired yaw and pitch
+        dx   = look_at.x - current.position.x
+        dy   = look_at.y - current.position.y
+        dz   = look_at.z - current.position.z
+        dist = math.sqrt(dx**2 + dy**2 + dz**2)
+
+        horiz = math.hypot(dx, dz)
+        # Overhead/underneath: preserve heading when yaw is undefined.
+        if dist < 0.01:
+            eval_.visibility_score = 0.0
+            eval_.composition_score = 0.0
+            eval_.notes.append("target_at_camera")
+            eval_.compute()
+            return current, eval_, FallbackLevel.PRESERVE_INTENT
+        desired_yaw = math.degrees(math.atan2(dx, -dz)) if horiz > 1e-6 else current.yaw
+        desired_pitch = -math.degrees(math.atan2(dy, horiz))
+
+        # Conservative lens-only framing: preserve the operator's mount position.
+        fractions = {"extreme_close_up": 0.28, "close_up": 0.50,
+                     "medium_close_up": 0.75, "medium_shot": 1.0,
+                     "full_shot": 1.5, "wide_shot": 2.2, "wide": 2.2}
+        fraction = fractions.get(target.framing_goal.lower())
+        fov = current.fov
+        if fraction is not None and dist > 0.01:
+            extent = max(abs(obj.bounds.y), abs(obj.bounds.x), 0.05)
+            fov = max(12.0, min(100.0, math.degrees(2 * math.atan2(extent * fraction, dist))))
+        if fov_override is not None and math.isfinite(fov_override) and 1 <= fov_override <= 179:
+            fov = fov_override
+        # Small performer movements should not make a camera hunt constantly.
+        dead_zone = max(0.0, min(5.0, target.dead_zone_degrees))
+        yaw_delta = abs((desired_yaw - current.yaw + 180) % 360 - 180)
+        if yaw_delta <= dead_zone:
+            desired_yaw = current.yaw
+        if abs(desired_pitch - current.pitch) <= dead_zone:
+            desired_pitch = current.pitch
+        if abs(fov - current.fov) < 0.5:
+            fov = current.fov
+        desired_tf = CameraTransform(
+            position=current.position,
+            rotation=Euler(pitch=desired_pitch, yaw=desired_yaw, roll=current.rotation.roll),
+            fov=fov,
+        )
+
+        # Evaluation
+        yaw_err = abs(((desired_yaw - current.yaw) + 180) % 360 - 180)
+        pitch_err = abs(desired_pitch - current.pitch)
+        angular_err = math.hypot(yaw_err, pitch_err)
+        eval_.visibility_score  = (1.0 if dist < 10.0
+                                   else max(0.0, 1.0 - (dist - 10.0) / 8.0))
+        eval_.composition_score = max(0.0, 1.0 - angular_err / 45.0)
+        eval_.continuity_score  = 1.0
+        eval_.stability_score   = 0.8 if target.follow_behavior == FollowBehavior.DRIFT else 1.0
+        eval_.compute()
+
+        if   eval_.quality == "unusable": fallback = FallbackLevel.COVERAGE_PRESERVATION
+        elif eval_.quality == "degraded": fallback = FallbackLevel.PRESERVE_INTENT
+
+        return desired_tf, eval_, fallback
+
+    def can_recover(self, confidence: float) -> bool:
+        return confidence >= self.RECOVERY_THRESHOLD
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Target tracker  —  smooth interpolation only, no intelligence
+# ══════════════════════════════════════════════════════════════════════════════
+
+class TargetTracker:
+    _SPEEDS: Dict[str, float] = {
+        "locked":      0.25,
+        "soft_follow": 0.055,
+        "anticipate":  0.07,
+        "drift":       0.018,
+    }
+
+    def step(self, current: CameraTransform, desired: CameraTransform,
+             behavior: FollowBehavior, dt: float = 1.0 / 30.0) -> CameraTransform:
+        speed = self._SPEEDS.get(behavior.value, 0.055)
+        alpha = 1.0 - (1.0 - speed) ** (max(0.0, min(dt, 0.1)) * 30.0)
+        return current.lerp_to(desired, alpha)
+
+    def styled_step(self, current: CameraTransform, desired: CameraTransform,
+                    style: ShootingStyle, dt: float, *, rapid: bool = False) -> CameraTransform:
+        dt = max(0.0, min(dt, 0.1))
+        # Exponential approach plus a speed cap; same time base for both axes and lens.
+        # Rapid acquisition is for explicitly unexposed virtual cameras only.
+        tau, angular_rate, zoom_rate = {
+            PanStyle.DELIBERATE: (1.1, 22.0, 9.0),
+            PanStyle.SMOOTH: (0.38, 75.0, 35.0),
+            PanStyle.WHIP: (0.08, 500.0, 60.0),
+            PanStyle.SHAKY: (0.30, 100.0, 35.0),
+        }[style.pan_style]
+        if rapid:
+            tau, angular_rate, zoom_rate = 0.035, 900.0, 900.0
+        alpha = -math.expm1(-dt / tau)
+        def delta(a, b):
+            return (b-a+180) % 360 - 180
+        # Share progress across pan, tilt and lens for choreographed moves.
+        # Independent speed limits must not let one axis finish substantially early.
+        if not rapid and style.pan_style in (PanStyle.DELIBERATE, PanStyle.SMOOTH):
+            for distance, rate in (
+                (abs(delta(current.pitch, desired.pitch)), angular_rate),
+                (abs(delta(current.yaw, desired.yaw)), angular_rate),
+                (abs(delta(current.rotation.roll, desired.rotation.roll)), angular_rate),
+                (abs(desired.fov-current.fov), zoom_rate),
+            ):
+                if distance > 1e-9:
+                    alpha = min(alpha, rate*dt/distance)
+        def step(a, b, rate, angular=False):
+            change = delta(a, b) if angular else b-a
+            return a + max(-rate*dt, min(rate*dt, change*alpha))
+        return CameraTransform(current.position.lerp(desired.position, alpha),
+            Euler(step(current.pitch, desired.pitch, angular_rate, True),
+                  step(current.yaw, desired.yaw, angular_rate, True),
+                  step(current.rotation.roll, desired.rotation.roll, angular_rate, True)),
+            step(current.fov, desired.fov, zoom_rate))
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Camera frame  —  one tick of output
+# ══════════════════════════════════════════════════════════════════════════════
+
+@dataclass
+class CameraFrame:
+    camera_id:       str
+    role:            CameraRole
+    transform:       CameraTransform
+    visible_objects: List[str]
+    cue_flags:       List[str]
+    evaluation:      ShotEvaluation
+    fallback_level:  FallbackLevel
+    intent_mode:     IntentMode
+    operator_mode:   OperatorMode
+    parallax:        dict
+    timestamp:       float = field(default_factory=time.time)
+    shooting_style:  Optional[ShootingStyle] = None
+    movement_visible: bool = True
+
+    def to_dict(self) -> dict:
+        return {
+            "shooting_style": self.shooting_style.to_dict() if self.shooting_style else None,
+            "movement_visible": self.movement_visible,
+            "camera_id":       self.camera_id,
+            "role":            self.role.value,
+            "transform":       self.transform.to_dict(),
+            "visible_objects": self.visible_objects,
+            "cue_flags":       self.cue_flags,
+            "evaluation":      self.evaluation.to_dict(),
+            "fallback_level":  self.fallback_level.value,
+            "intent_mode":     self.intent_mode.value,
+            "operator_mode":   self.operator_mode.value,
+            "parallax":        self.parallax,
+            "timestamp":       round(self.timestamp, 3),
+        }
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Camera node
+# ══════════════════════════════════════════════════════════════════════════════
+
+class CameraNode:
+    """
+    One camera in the PubCast studio.
+
+    State lives here. Intelligence lives in ShotResolver.
+    The camera applies the resolver's output through the tracker.
+    """
+
+    COVERAGE_FOV = 68.0
+
+    def __init__(
+        self,
+        camera_id:     str,
+        name:          str,
+        camera_type:   CameraType    = CameraType.VIRTUAL_SCENE,
+        role:          CameraRole    = CameraRole.STANDBY,
+        operator_mode: OperatorMode  = OperatorMode.AUTONOMOUS_SAFE,
+        intent_mode:   IntentMode    = IntentMode.HOLD_WIDE,
+        transform:     Optional[CameraTransform] = None,
+        transport:     CameraTransport = CameraTransport.VIRTUAL,
+        endpoint:      str           = "",
+        *, motion_constraint: MotionConstraint = MotionConstraint.UNRESTRICTED,
+        shooting_style: Optional[ShootingStyle] = None,
+    ) -> None:
+        self.camera_id     = camera_id
+        self.name          = name
+        self.camera_type   = camera_type
+        self.role          = role
+        self.operator_mode = operator_mode
+        self.intent_mode   = intent_mode
+        self.transport     = transport
+        self.endpoint      = endpoint
+
+        self.transform:    CameraTransform = transform or CameraTransform()
+        self.set_motion_constraint(motion_constraint)
+        self.shooting_style = shooting_style
+        self._shake_phase = 0.0
+        self._coverage_tf: CameraTransform = CameraTransform(
+            Vec3(0, 2.2, 5.5), Euler(pitch=-5), self.COVERAGE_FOV)
+
+        self.shot_queue:  ShotQueue       = ShotQueue()
+        self.targets:     List[TargetSpec] = []
+        self.fallback:    FallbackLevel    = FallbackLevel.NONE
+
+        self._resolver:  ShotResolver   = ShotResolver()
+        self._tracker:   TargetTracker  = TargetTracker()
+        self._last_tick: float          = time.monotonic()
+        self._eval:      ShotEvaluation = ShotEvaluation()
+        self._visible:   List[str]      = []
+        self._cue_flags: List[str]      = []
+        self._online:    bool           = True
+
+    def assign_role(self, role: CameraRole) -> None:
+        self.role = role
+
+    def set_motion_constraint(self, constraint: MotionConstraint) -> None:
+        """Explicitly set/re-anchor a mount restraint at the current pose.
+
+        Only a director/host command should call this, never a shot or fallback.
+        """
+        self.motion_constraint = MotionConstraint(constraint)
+        p = self.transform.position
+        self._mount_position = (p.x, p.y, p.z)
+        self._mount_roll = self.transform.rotation.roll
+
+    def _constrain_transform(self, transform: CameraTransform) -> CameraTransform:
+        if self.motion_constraint != MotionConstraint.STATIONARY_PTZ:
+            return transform
+        return CameraTransform(Vec3(*self._mount_position),
+            Euler(transform.pitch, transform.yaw, self._mount_roll), transform.fov)
+
+    def set_shooting_style(self, style: ShootingStyle) -> None:
+        self.shooting_style = style
+        self._shake_phase = 0.0
+
+    def set_operator_mode(self, mode: OperatorMode) -> None:
+        self.operator_mode = mode
+        self._resolver.reset_tracking()
+        self._last_tick = time.monotonic()
+        self.fallback = FallbackLevel.NONE
+
+    def can_operate(self) -> bool:
+        return (self.camera_type == CameraType.VIRTUAL_SCENE and
+                self.operator_mode not in (OperatorMode.MANUAL_HUMAN, OperatorMode.LOCKED_OFF))
+
+    def set_target(self, object_id: Optional[str],
+                   behavior: FollowBehavior = FollowBehavior.SOFT_FOLLOW,
+                   framing: str = "medium_shot") -> None:
+        self._resolver.reset_tracking()
+        if object_id is None:
+            self.targets = []
+            self.intent_mode = IntentMode.HOLD_COMPOSITION
+            return
+        self.targets    = [TargetSpec(object_id, framing, behavior)]
+        self.intent_mode = IntentMode.FOLLOW_SUBJECT
+
+    def load_shot_queue(self, shots: List[ShotSpec]) -> None:
+        self.shot_queue.load(shots)
+        self._resolver.reset_tracking()
+        self.targets = []
+        self.intent_mode = IntentMode.HOLD_COMPOSITION
+        self.fallback = FallbackLevel.NONE
+
+    def prepare_next_shot(self) -> None:
+        shot = self.shot_queue.current()
+        if shot and shot.status == ShotStatus.QUEUED:
+            shot.status = ShotStatus.PREHEATING
+            self._resolver.reset_tracking()
+            self.targets = copy.deepcopy(shot.targets)
+            self.intent_mode = (IntentMode.PREPARE_NEXT_SHOT if self.targets
+                                else IntentMode.HOLD_COMPOSITION)
+            if self.targets and shot.framing_type != "medium_shot":
+                self.targets[0].framing_goal = shot.framing_type
+
+    def mark_shot_ready(self) -> None:
+        shot = self.shot_queue.current()
+        if shot and shot.status == ShotStatus.PREHEATING:
+            shot.status = ShotStatus.READY
+
+    def go_live(self) -> None:
+        shot = self.shot_queue.current()
+        if shot and shot.status == ShotStatus.READY:
+            shot.status = ShotStatus.LIVE
+
+    def complete_shot(self) -> None:
+        shot = self.shot_queue.current()
+        if shot and shot.status == ShotStatus.LIVE:
+            shot.status = ShotStatus.COMPLETED
+            self.targets = []
+            self.intent_mode = IntentMode.HOLD_COMPOSITION
+            self._resolver.reset_tracking()
+
+    # ── Tick — called by TickLoop at 30fps ────────────────────────────────────
+
+    def tick(self, scene: SceneGraph, *, movement_visible: bool = True) -> CameraFrame:
+        now = time.monotonic()
+        dt  = max(0.0, min(now - self._last_tick, 0.1))
+        self._last_tick = now
+
+        # Program/recording-only are always protected. Unknown recording exposure is visible.
+        movement_visible = movement_visible or self.role in (CameraRole.PROGRAM, CameraRole.RECORDING_ONLY)
+        style = self.shooting_style
+        output_transform = self.transform
+        if self.can_operate():
+            self.transform = self._constrain_transform(self.transform)
+            self.prepare_next_shot()
+            primary = self.targets[0] if self.targets else None
+            shot = self.shot_queue.current()
+            style = shot.shooting_style if shot and shot.shooting_style is not None else self.shooting_style
+            if primary and style and style.framing_lock:
+                primary = copy.copy(primary)
+                primary.framing_goal = style.framing_lock
+            desired, self._eval, recommended = self._resolver.resolve(
+                self.transform, primary, self.intent_mode, scene, dt,
+                shot.fov_override if shot and not (style and style.framing_lock) else None)
+            self._update_fallback(recommended)
+            behavior = primary.follow_behavior if primary else FollowBehavior.SOFT_FOLLOW
+            # Missing targets never cause an unplanned dolly move. Keep original intent.
+            if self.fallback != FallbackLevel.NONE:
+                desired = copy.deepcopy(desired)
+                desired.fov = max(desired.fov, self.COVERAGE_FOV)
+            desired = self._constrain_transform(desired)
+            requested_fov = desired.fov
+            rapid = bool(style and not movement_visible and style.acquisition == AcquisitionMode.RAPID
+                         and (shot is None or shot.status in (ShotStatus.QUEUED, ShotStatus.PREHEATING)))
+            if style and movement_visible and not style.visible_zoom:
+                desired = copy.deepcopy(desired)
+                if abs(requested_fov - self.transform.fov) > 2.0:
+                    self._eval.notes.append("visible_zoom_disabled_reframe_off_air")
+                desired.fov = self.transform.fov
+            if style:
+                self.transform = self._constrain_transform(
+                    self._tracker.styled_step(self.transform, desired, style, dt, rapid=rapid))
+            else:
+                self.transform = self._constrain_transform(
+                    self._tracker.step(self.transform, desired, behavior, dt))
+            yaw_error = abs((desired.yaw - self.transform.yaw + 180) % 360 - 180)
+            if (self.fallback == FallbackLevel.NONE and self._eval.overall >= 0.85
+                    and yaw_error <= 2.0 and abs(desired.pitch - self.transform.pitch) <= 2.0
+                    and abs(requested_fov - self.transform.fov) <= 2.0):
+                self.mark_shot_ready()
+            elif shot and shot.status == ShotStatus.READY:
+                shot.status = ShotStatus.PREHEATING
+            output_transform = self.transform
+            if style and style.pan_style == PanStyle.SHAKY and not rapid:
+                # Bounded deterministic handheld motion, never fed back into the tracker.
+                self._shake_phase = (self._shake_phase + dt) % 1000.0
+                t = self._shake_phase
+                a = style.shake_degrees
+                output_transform = self._constrain_transform(CameraTransform(
+                    copy.deepcopy(self.transform.position),
+                    Euler(self.transform.pitch + a * math.sin(t * 11.0),
+                          self.transform.yaw + a * math.sin(t * 7.0 + 0.7),
+                          self.transform.rotation.roll), self.transform.fov))
+
+        self._visible   = [o.object_id for o in scene.query_frustum(output_transform)]
+        self._cue_flags = [oid for oid in self._visible
+                           if (scene.get(oid) and scene.get(oid).cue_armed)]
+
+        return CameraFrame(
+            camera_id      = self.camera_id,
+            role           = self.role,
+            transform      = CameraTransform(
+                Vec3(output_transform.position.x,
+                     output_transform.position.y,
+                     output_transform.position.z),
+                Euler(output_transform.pitch, output_transform.yaw, output_transform.rotation.roll),
+                output_transform.fov,
+            ),
+            visible_objects = list(self._visible),
+            cue_flags       = list(self._cue_flags),
+            evaluation      = self._eval,
+            fallback_level  = self.fallback,
+            intent_mode     = self.intent_mode,
+            operator_mode   = self.operator_mode,
+            parallax        = self._parallax(output_transform),
+            shooting_style  = style,
+            movement_visible = movement_visible,
+        )
+
+    def _update_fallback(self, recommended: FallbackLevel) -> None:
+        if recommended == FallbackLevel.NONE:
+            if (self.fallback != FallbackLevel.NONE and
+                    self._resolver.can_recover(self._eval.overall)):
+                self.fallback    = FallbackLevel.NONE
+        elif recommended != FallbackLevel.NONE:
+            self.fallback = recommended
+
+    def _parallax(self, transform: Optional[CameraTransform] = None) -> dict:
+        t = transform or self.transform
+        return {
+            "ox":    round(-t.yaw   / 45.0 * 0.2, 4),
+            "oy":    round( t.pitch / 30.0 * 0.1, 4),
+            "scale": round(60.0 / max(t.fov, 20.0), 4),
+            "yaw":   round(t.yaw,   2),
+            "pitch": round(t.pitch, 2),
+            "fov":   round(t.fov,   2),
+        }
+
+    @property
+    def location(self) -> str:
+        if self.camera_type == CameraType.VIRTUAL_SCENE:
+            return "studio"
+        proto = self.endpoint.split("://")[0].lower() if "://" in self.endpoint else ""
+        return "studio" if proto in ("ndi", "virtual") else "remote"
+
+    @property
+    def source_id(self) -> str:
+        """Legacy alias used by older recording/camera callers."""
+        return self.camera_id
+
+    def is_online(self) -> bool:
+        return self._online
+
+    def to_dict(self) -> dict:
+        shot = self.shot_queue.current()
+        return {
+            "camera_id":    self.camera_id,
+            "name":         self.name,
+            "type":         self.camera_type.value,
+            "role":         self.role.value,
+            "operator":     self.operator_mode.value,
+            "intent":       self.intent_mode.value,
+            "motion_constraint": self.motion_constraint.value,
+            "shooting_style": self.shooting_style.to_dict() if self.shooting_style else None,
+            "fallback":     self.fallback.value,
+            "online":       self._online,
+            "current_shot": shot.shot_id if shot else None,
+            "shot_count":   len(self.shot_queue),
+            "targets":      [t.target_id for t in self.targets],
+            "evaluation":   self._eval.to_dict(),
+            "transform":    self.transform.to_dict(),
+            "parallax":     self._parallax(),
+            "transport":    self.transport.value,
+            "endpoint":     self.endpoint,
+        }
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Studio event bus
+# ══════════════════════════════════════════════════════════════════════════════
+
+@dataclass
+class StudioEvent:
+    event_type:  str
+    timestamp:   float = field(default_factory=time.time)
+    scene_id:    Optional[str] = None
+    take_number: Optional[int] = None
+    camera_id:   Optional[str] = None
+    payload:     Dict[str, Any] = field(default_factory=dict)
+
+
+class StudioEventBus:
+    """
+    Async pub/sub. All inter-system communication goes here.
+    No module calls another module's methods directly at runtime.
+    """
+
+    def __init__(self) -> None:
+        self._subs: Dict[str, List[Callable]] = {}
+
+    def subscribe(self, event_type: str, handler: Callable) -> None:
+        self._subs.setdefault(event_type, []).append(handler)
+
+    def subscribe_all(self, handler: Callable) -> None:
+        self.subscribe("*", handler)
+
+    async def publish(self, event: StudioEvent) -> None:
+        handlers = self._subs.get(event.event_type, []) + self._subs.get("*", [])
+        for h in handlers:
+            try:
+                r = h(event)
+                if asyncio.iscoroutine(r):
+                    await r
+            except Exception as exc:
+                logger.error("Bus handler error (%s): %s", event.event_type, exc)
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Tick loop  —  30fps heartbeat.  Starts on boot.  Routes read its output.
+# ══════════════════════════════════════════════════════════════════════════════
+
+class TickLoop:
+    """
+    asyncio background task at 30fps.
+    Calls tick() on every camera. Writes to shared frame buffer.
+    Routes and WebSocket handlers read from that buffer.
+    Nothing computes on request. This is the correct architecture.
+    """
+
+    TARGET_FPS = 30.0
+
+    def __init__(self, cameras: Dict[str, CameraNode],
+                 scene: SceneGraph, bus: StudioEventBus) -> None:
+        self._cameras     = cameras
+        self._scene       = scene
+        self._bus         = bus
+        self._running     = False
+        self._task:       Optional[asyncio.Task] = None
+        self._frame_count = 0
+        self._last_frames: Dict[str, CameraFrame] = {}
+        self._publish_task: Optional[asyncio.Task] = None
+
+    async def start(self) -> None:
+        if self._running:
+            return
+        self._running = True
+        self._task    = asyncio.create_task(self._run(), name="camera_tick_loop")
+        logger.info("TickLoop started at %dfps", self.TARGET_FPS)
+
+    async def stop(self) -> None:
+        self._running = False
+        if self._task and not self._task.done():
+            self._task.cancel()
+            try:
+                await self._task
+            except asyncio.CancelledError:
+                pass
+        if self._publish_task is not None:
+            self._publish_task.cancel()
+            try:
+                await self._publish_task
+            except asyncio.CancelledError:
+                pass
+            self._publish_task = None
+        self._task = None
+        logger.info("TickLoop stopped after %d frames", self._frame_count)
+
+    async def _run(self) -> None:
+        interval = 1.0 / self.TARGET_FPS
+        while self._running:
+            t0 = time.perf_counter()
+            self._tick()
+            elapsed = time.perf_counter() - t0
+            await asyncio.sleep(max(0.0, interval - elapsed))
+
+    def _tick(self) -> None:
+        self._frame_count += 1
+        frames: Dict[str, CameraFrame] = {}
+        for cam_id, cam in list(self._cameras.items()):
+            if not cam.is_online():
+                continue
+            try:
+                frames[cam_id] = cam.tick(self._scene)
+            except Exception as exc:
+                logger.error("TickLoop camera %s: %s", cam_id, exc)
+        self._last_frames = frames
+
+        # Publish bus event every 10 frames (3fps for downstream consumers)
+        if (self._frame_count % 10 == 0 and
+                (self._publish_task is None or self._publish_task.done())):
+            pgm_id = next(
+                (cid for cid, c in self._cameras.items()
+                 if c.role == CameraRole.PROGRAM), None)
+            self._publish_task = asyncio.create_task(self._bus.publish(StudioEvent(
+                event_type = "tick:cameras",
+                payload    = {
+                    "frame":   self._frame_count,
+                    "program": pgm_id,
+                    "cameras": {cid: f.parallax for cid, f in frames.items()},
+                },
+            )))
+
+    def last_frame(self, camera_id: str) -> Optional[CameraFrame]:
+        return self._last_frames.get(camera_id)
+
+    def all_frames(self) -> Dict[str, CameraFrame]:
+        return dict(self._last_frames)
+
+    def program_frame(self) -> Optional[CameraFrame]:
+        pgm = next((c for c in self._cameras.values()
+                    if c.role == CameraRole.PROGRAM), None)
+        return self._last_frames.get(pgm.camera_id) if pgm else None
+
+    def parallax_state(self) -> dict:
+        return {cid: f.parallax for cid, f in self._last_frames.items()}
+
+    @property
+    def frame_count(self) -> int:
+        return self._frame_count
+
+    @property
+    def running(self) -> bool:
+        return self._running
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Camera Engine  —  the single public interface
+# ══════════════════════════════════════════════════════════════════════════════
+
+class CameraEngine:
+    """
+    The unified camera system. One engine. One registry. One tick loop.
+    Call await engine.start() after registering all cameras.
+    Call await engine.stop() on shutdown.
+    """
+
+    def __init__(self, scene: Optional[SceneGraph] = None) -> None:
+        self.scene        = scene or SceneGraph()
+        self.bus          = StudioEventBus()
+        self._cameras:    Dict[str, CameraNode] = {}
+        self._program_id: Optional[str]         = None
+        self._preview_id: Optional[str]         = None
+        self.tick_loop    = TickLoop(self._cameras, self.scene, self.bus)
+
+    async def start(self) -> None:
+        await self.tick_loop.start()
+
+    async def stop(self) -> None:
+        await self.tick_loop.stop()
+
+    def register(self, camera: CameraNode) -> None:
+        if camera.camera_id in self._cameras:
+            self.deregister(camera.camera_id)
+        self._cameras[camera.camera_id] = camera
+
+    def deregister(self, camera_id: str) -> None:
+        self._cameras.pop(camera_id, None)
+        self.tick_loop._last_frames.pop(camera_id, None)
+        if self._program_id == camera_id:
+            self._program_id = None
+        if self._preview_id == camera_id:
+            self._preview_id = None
+
+    def get(self, camera_id: str) -> Optional[CameraNode]:
+        return self._cameras.get(camera_id)
+
+    def all_cameras(self) -> List[CameraNode]:
+        return list(self._cameras.values())
+
+    def set_program(self, camera_id: str) -> bool:
+        if camera_id not in self._cameras:
+            return False
+        if self._program_id and self._program_id in self._cameras:
+            self._cameras[self._program_id].assign_role(CameraRole.STANDBY)
+        self._cameras[camera_id].assign_role(CameraRole.PROGRAM)
+        self._program_id = camera_id
+        if self._preview_id == camera_id:
+            self._preview_id = None
+        return True
+
+    def set_preview(self, camera_id: str) -> bool:
+        if camera_id not in self._cameras or camera_id == self._program_id:
+            return False
+        if (self._preview_id and self._preview_id in self._cameras
+                and self._preview_id != camera_id):
+            cam = self._cameras[self._preview_id]
+            if cam.role == CameraRole.PREVIEW:
+                cam.assign_role(CameraRole.STANDBY)
+        self._cameras[camera_id].assign_role(CameraRole.PREVIEW)
+        self._preview_id = camera_id
+        return True
+
+    def take(self) -> bool:
+        if (not self._preview_id or self._preview_id not in self._cameras
+                or not self._cameras[self._preview_id].is_online()
+                or self._preview_id == self._program_id):
+            return False
+        if self._program_id and self._program_id in self._cameras:
+            self._cameras[self._program_id].assign_role(CameraRole.STANDBY)
+            self._cameras[self._program_id].complete_shot()
+        self._cameras[self._preview_id].assign_role(CameraRole.PROGRAM)
+        self._cameras[self._preview_id].go_live()
+        self._program_id = self._preview_id
+        self._preview_id = None
+        return True
+
+    def program_camera(self) -> Optional[CameraNode]:
+        return self._cameras.get(self._program_id) if self._program_id else None
+
+    def preview_camera(self) -> Optional[CameraNode]:
+        return self._cameras.get(self._preview_id) if self._preview_id else None
+
+    def assign_scene(self, scene_id: str, take_number: int,
+                     assignments: Dict[str, List[ShotSpec]]) -> List[str]:
+        assigned: List[str] = []
+        for cam_id, shots in assignments.items():
+            cam = self._cameras.get(cam_id)
+            if cam:
+                cam.load_shot_queue(shots)
+                assigned.append(cam_id)
+        return assigned
+
+    def update_scene_object(self, object_id: str, **kwargs: Any) -> bool:
+        return self.scene.update(object_id, **kwargs)
+
+    def status_dict(self) -> dict:
+        pgm = self.program_camera()
+        pvw = self.preview_camera()
+        return {
+            "program":      pgm.camera_id if pgm else None,
+            "preview":      pvw.camera_id if pvw else None,
+            "tick_count":   self.tick_loop.frame_count,
+            "tick_running": self.tick_loop.running,
+            "cameras":      {cid: cam.to_dict() for cid, cam in self._cameras.items()},
+        }
+
+    # ── Legacy shims ───────────────────────────────────────────────────────────
+    def list_sources(self) -> List[dict]:
+        return [c.to_dict() for c in self._cameras.values()]
+
+    def list_status(self) -> List[dict]:
+        return [{"camera_id": c.camera_id, "online": c.is_online(),
+                 "role": c.role.value, "evaluation": c._eval.to_dict()}
+                for c in self._cameras.values()]
+
+    def get_program_source(self) -> Optional[dict]:
+        c = self.program_camera(); return c.to_dict() if c else None
+
+    def get_preview_source(self) -> Optional[dict]:
+        c = self.preview_camera(); return c.to_dict() if c else None
+
+    def set_program_source(self, camera_id: str) -> bool:
+        return self.set_program(camera_id)
+
+    def set_preview_source(self, camera_id: str) -> bool:
+        return self.set_preview(camera_id)
+
+    def register_source(self, **kwargs: Any) -> None:
+        cam_id = kwargs.get("camera_id") or kwargs.get("source_id", "unknown")
+        pos    = kwargs.get("position", [0.0, 1.7, 5.0])
+        self.register(CameraNode(
+            camera_id   = cam_id,
+            name        = kwargs.get("name", cam_id),
+            camera_type = (CameraType.VIRTUAL_SCENE
+                           if kwargs.get("transport", "virtual") in ("virtual", "voxel_3d")
+                           else CameraType.EXTERNAL_FEED),
+            transport   = CameraTransport(kwargs.get("transport", "virtual")),
+            endpoint    = kwargs.get("endpoint", ""),
+            transform   = CameraTransform(
+                Vec3(pos[0], pos[1], pos[2]), fov=kwargs.get("fov", 60.0)),
+        ))
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Default scene
+# ══════════════════════════════════════════════════════════════════════════════
+
+def _build_default_scene() -> SceneGraph:
+    scene = SceneGraph()
+    scene.register(SceneObject("studio_floor",   "Studio Floor",
+                               Vec3(0,0,0),      Vec3(8,.1,8),   ObjectClass.STATIC))
+    scene.register(SceneObject("broadcast_desk", "Broadcast Desk",
+                               Vec3(0,.8,-1),    Vec3(2,.5,.6),  ObjectClass.LAZY_UPDATE, priority=4))
+    scene.register(SceneObject("back_wall",      "Back Wall",
+                               Vec3(0,2,-4),     Vec3(6,2.5,.2), ObjectClass.STATIC, priority=9))
+    scene.register(SceneObject("slot_pete",      "Pete",
+                               Vec3(-1.8,1.5,.5),Vec3(.4,.9,.3), ObjectClass.DYNAMIC, priority=1))
+    scene.register(SceneObject("slot_host",      "Host",
+                               Vec3(0,1.5,.2),   Vec3(.4,.9,.3), ObjectClass.DYNAMIC, priority=1))
+    scene.register(SceneObject("slot_purfluous", "Sir Purfluous",
+                               Vec3(1.8,1.5,.5), Vec3(.5,.95,.3),ObjectClass.DYNAMIC, priority=1))
+    return scene
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Factory
+# ══════════════════════════════════════════════════════════════════════════════
+
+def create_camera_engine() -> CameraEngine:
+    """
+    Build the default PubCast camera engine.
+    Remember: await engine.start() after this.
+    """
+    engine = CameraEngine(scene=_build_default_scene())
+
+    engine.register(CameraNode("wide_shot",    "Wide Shot",
+        CameraType.VIRTUAL_SCENE, CameraRole.PROGRAM, OperatorMode.AI_OPERATOR,
+        IntentMode.HOLD_WIDE,
+        CameraTransform(Vec3(0,2,6),    Euler(-8,0),   72), CameraTransport.VIRTUAL, "virtual://wide_shot"))
+    engine.register(CameraNode("medium_shot",  "Medium Shot",
+        CameraType.VIRTUAL_SCENE, CameraRole.PREVIEW, OperatorMode.AI_OPERATOR,
+        IntentMode.FOLLOW_SUBJECT,
+        CameraTransform(Vec3(1.8,1.6,3.2), Euler(-3,-18), 50), CameraTransport.VIRTUAL, "virtual://medium_shot"))
+    engine.register(CameraNode("close_up",     "Close Up",
+        CameraType.VIRTUAL_SCENE, CameraRole.STANDBY, OperatorMode.AI_OPERATOR,
+        IntentMode.FOLLOW_SUBJECT,
+        CameraTransform(Vec3(.8,1.5,1.8), Euler(-2,-8),  34), CameraTransport.VIRTUAL, "virtual://close_up"))
+    engine.register(CameraNode("overhead",     "Overhead",
+        CameraType.VIRTUAL_SCENE, CameraRole.STANDBY, OperatorMode.AI_OPERATOR,
+        IntentMode.HOLD_COMPOSITION,
+        CameraTransform(Vec3(0,5.5,1),  Euler(75,0),   85), CameraTransport.VIRTUAL, "virtual://overhead"))
+    engine.register(CameraNode("reaction_shot","Reaction Shot",
+        CameraType.VIRTUAL_SCENE, CameraRole.STANDBY, OperatorMode.AI_OPERATOR,
+        IntentMode.REACTION_COVERAGE,
+        CameraTransform(Vec3(-2.2,1.6,3), Euler(-3,20), 50), CameraTransport.VIRTUAL, "virtual://reaction_shot"))
+    engine.register(CameraNode("cam1_ndi",  "Camera 1 NDI",
+        CameraType.EXTERNAL_FEED, CameraRole.STANDBY, OperatorMode.MANUAL_HUMAN,
+        transport=CameraTransport.NDI, endpoint="ndi://camera-1"))
+    engine.register(CameraNode("cam2_rtmp", "Camera 2 RTMP",
+        CameraType.EXTERNAL_FEED, CameraRole.STANDBY, OperatorMode.MANUAL_HUMAN,
+        transport=CameraTransport.RTMP, endpoint="rtmp://streaming-server/cam2"))
+
+    engine.set_program("wide_shot")
+    engine.set_preview("medium_shot")
+
+    engine.get("medium_shot").set_target("slot_pete",       FollowBehavior.SOFT_FOLLOW)
+    engine.get("close_up").set_target(   "slot_pete",       FollowBehavior.SOFT_FOLLOW)
+    engine.get("reaction_shot").set_target("slot_purfluous", FollowBehavior.SOFT_FOLLOW)
+    engine.get("reaction_shot").intent_mode = IntentMode.REACTION_COVERAGE
+    # Wide safety camera remains locked on its configured composition.
+
+    return engine
+
+
+# Legacy aliases
+StudioCameraEngine     = CameraEngine
+create_studio_cameras  = create_camera_engine
+create_default_cameras = create_camera_engine
```

### d2b16b75b1170cec4a3b76dccada65455e8725ff

Port existing Camera Cadet source from Dec 3: modules/autonomous_camera_operator.py

```diff
@@ -0,0 +1,134 @@
+"""Opt-in operator of existing virtual camera sources, not a switcher.
+
+Caller provides live scene data and verified rotation conventions.
+No startup hook: the host must explicitly schedule tick and close it.
+"""
+from __future__ import annotations
+import logging
+import math
+
+logger = logging.getLogger(__name__)
+from .camera_engine import (
+    CameraNode, CameraTransform, Euler, Vec3, OperatorMode,
+    IntentMode, SceneGraph, ShotSpec, CameraRole, MotionConstraint, ShootingStyle,
+)
+
+class AutonomousCameraOperator:
+    def __init__(self, manager, scene: SceneGraph, *, pitch_sign: int):
+        if pitch_sign not in (-1, 1):
+            raise ValueError("pitch_sign must be explicitly verified")
+        self.manager = manager
+        self.scene = scene
+        self.pitch_sign = pitch_sign
+        self.nodes = {}
+        self._expected = {}
+        self._sources = {}
+
+    @staticmethod
+    def _pose(source):
+        return (tuple(source.position), tuple(source.rotation), source.fov)
+
+    def assign(self, source_id: str, shots: list[ShotSpec], *,
+               mode: OperatorMode = OperatorMode.AI_OPERATOR,
+               shooting_style: ShootingStyle | None = None):
+        source = self.manager.get(source_id)
+        if source is None:
+            raise KeyError(source_id)
+        if source_id in self.nodes:
+            raise ValueError("release existing operator assignment before reassigning")
+        status = self.manager.status(source_id)
+        if status is None or not status.online:
+            raise ValueError("camera must be online")
+        if source.transport.value not in ("virtual", "voxel_3d"):
+            raise ValueError("external camera control requires a dedicated adapter")
+        if mode not in (OperatorMode.AI_OPERATOR, OperatorMode.BOT_OPERATOR,
+                        OperatorMode.SCRIPTED, OperatorMode.AUTONOMOUS_SAFE):
+            raise ValueError("operator mode must be autonomous")
+        if not shots:
+            raise ValueError("explicit shot assignment required")
+        p, r, f = self._pose(source)
+        if len(p) != 3 or len(r) != 3 or not all(math.isfinite(v) for v in (*p, *r, f)) or not 1 <= f <= 179:
+            raise ValueError("invalid canonical camera pose")
+        if any(not isinstance(shot, ShotSpec) for shot in shots):
+            raise TypeError("assignment must contain ShotSpec objects")
+        if len({shot.shot_id for shot in shots}) != len(shots):
+            raise ValueError("duplicate shot IDs")
+        node = CameraNode(source_id, source.name, operator_mode=mode,
+                          intent_mode=IntentMode.HOLD_COMPOSITION,
+                          transform=CameraTransform(Vec3(*p),
+                              Euler(r[0] * self.pitch_sign, r[1], r[2]), f),
+                          motion_constraint=MotionConstraint.STATIONARY_PTZ,
+                          shooting_style=shooting_style or ShootingStyle())
+        node.load_shot_queue(shots)
+        self.nodes[source_id] = node
+        self._expected[source_id] = self._pose(source)
+        self._sources[source_id] = source
+        return node
+
+    def release(self, source_id: str):
+        self.nodes.pop(source_id, None)
+        self._expected.pop(source_id, None)
+        self._sources.pop(source_id, None)
+
+    def close(self):
+        self.nodes.clear()
+        self._expected.clear()
+        self._sources.clear()
+
+    def tick(self, *, unexposed_sources=()):
+        """Synchronously propose poses. Any external pose edit revokes ownership.
+
+        Host must serialize ticks and manual controls on its event loop.
+        Host must explicitly release before manual input, even if pose is unchanged.
+        unexposed_sources must be confirmed absent from Program AND all recording/output paths.
+        Omitted or uncertain exposure is treated as visible; Program is always protected.
+        """
+        frames = {}
+        unexposed_sources = frozenset(unexposed_sources)
+        for source_id, node in list(self.nodes.items()):
+            try:
+                if self.nodes.get(source_id) is not node:
+                    continue
+                source = self.manager.get(source_id)
+                status = self.manager.status(source_id)
+                if (source is None or source is not self._sources[source_id] or
+                        source.transport.value not in ("virtual", "voxel_3d") or
+                        status is None or not status.online or
+                        self._pose(source) != self._expected[source_id]):
+                    self.release(source_id)
+                    continue
+                # Read switching state for each camera, including synchronous callbacks.
+                program = self.manager.get_program_source()
+                preview = self.manager.get_preview_source()
+                if program and program.source_id == source_id:
+                    node.assign_role(CameraRole.PROGRAM)
+                elif preview and preview.source_id == source_id:
+                    node.assign_role(CameraRole.PREVIEW)
+                else:
+                    node.assign_role(CameraRole.STANDBY)
+                frame = node.tick(self.scene, movement_visible=source_id not in unexposed_sources)
+                t = frame.transform
+                expected = (tuple(source.position),
+                            (t.pitch * self.pitch_sign, t.yaw, source.rotation[2]), t.fov)
+                if not all(math.isfinite(v) for v in (*expected[0], *expected[1], expected[2])) or not 1 <= t.fov <= 179:
+                    raise ValueError("invalid operator output")
+                # Recheck before any write: host callbacks may have reclaimed this source.
+                if self.nodes.get(source_id) is not node:
+                    continue
+                if self.manager.get(source_id) is not source or self._pose(source) != self._expected[source_id]:
+                    self.release(source_id)
+                    continue
+                if expected != self._expected[source_id]:
+                    ok = self.manager.update_pose(source_id, rotation=expected[1], fov=t.fov)
+                    if self.nodes.get(source_id) is not node:
+                        continue
+                    if not ok or self.manager.get(source_id) is not source or self._pose(source) != expected:
+                        self.release(source_id)
+                        continue
+                    self._expected[source_id] = expected
+                frames[source_id] = frame
+            except Exception:
+                if self.nodes.get(source_id) is node:
+                    self.release(source_id)
+                logger.exception("Camera operator released %s after failure", source_id)
+        return frames
```

### 55650fe7af85ae95fd33651759be17a289ad16c8

Port existing Camera Cadet source from Dec 3: modules/drone_planning.py

```diff
@@ -0,0 +1,314 @@
+"""Virtual-set planning primitives. No real aircraft, no camera writes.
+
+Point-path/straight-segment validation only. Renderer visibility, rig swept
+volume, permission evaluation, speed/acceleration and approval are separate
+integration gates. A clean result is PROVISIONAL, never flight authorization.
+"""
+from __future__ import annotations
+
+from dataclasses import dataclass
+from enum import Enum
+import math
+
+EPS = 1e-9
+
+
+def _finite(values):
+    return all(math.isfinite(v) for v in values)
+
+
+def _xyz(p):
+    p = tuple(p)
+    if len(p) != 3 or not _finite(p):
+        raise ValueError("expected finite XYZ")
+    return p
+
+
+def _cross(a, b):
+    return a[0] * b[1] - a[1] * b[0]
+
+
+def _sub(a, b):
+    return tuple(x-y for x, y in zip(a, b))
+
+
+def _lerp(a, b, u):
+    return tuple(x+(y-x)*u for x, y in zip(a, b))
+
+
+def _on_edge(p, a, b):
+    return (abs(_cross(_sub(b, a), _sub(p, a))) <= EPS and
+            all(min(x, y)-EPS <= z <= max(x, y)+EPS
+                for x, y, z in zip(a, b, p)))
+
+
+@dataclass(frozen=True)
+class Polygon:
+    """Closed XZ polygon; square-grid selections are rectangular polygons.
+
+    Concavity supported. Holes/multipolygons require separate region support.
+    Caller must supply a simple, non-self-intersecting boundary.
+    """
+    points: tuple
+
+    def __post_init__(self):
+        points = tuple(tuple(p) for p in self.points)
+        if (len(points) < 3 or len(set(points)) != len(points) or
+                any(len(p) != 2 or not _finite(p) for p in points)):
+            raise ValueError("invalid polygon")
+        edges = tuple(zip(points, points[1:]+points[:1]))
+        if abs(sum(_cross(a, b) for a, b in edges)) <= EPS:
+            raise ValueError("degenerate polygon")
+        for i, (a, b) in enumerate(edges):
+            for j, (c, d) in enumerate(edges):
+                if j <= i+1 or (i == 0 and j == len(edges)-1):
+                    continue
+                u, v = _sub(b, a), _sub(d, c)
+                det = _cross(u, v)
+                if abs(det) <= EPS:
+                    if any(_on_edge(p, q, r) for p, q, r in
+                           ((a,c,d),(b,c,d),(c,a,b),(d,a,b))):
+                        raise ValueError("self-intersecting polygon")
+                else:
+                    t = _cross(_sub(c,a),v)/det
+                    s = _cross(_sub(c,a),u)/det
+                    if -EPS <= t <= 1+EPS and -EPS <= s <= 1+EPS:
+                        raise ValueError("self-intersecting polygon")
+        object.__setattr__(self, "points", points)
+
+    def contains(self, p):
+        x, z = p
+        inside = False
+        for a, b in zip(self.points, self.points[1:]+self.points[:1]):
+            if _on_edge(p, a, b):
+                return True
+            if (a[1] > z) != (b[1] > z):
+                if x < a[0]+(z-a[1])*(b[0]-a[0])/(b[1]-a[1]):
+                    inside = not inside
+        return inside
+
+    def cuts(self, a, b):
+        direction = _sub(b, a)
+        for p, q in zip(self.points, self.points[1:]+self.points[:1]):
+            edge = _sub(q, p)
+            denom = _cross(direction, edge)
+            if abs(denom) > EPS:
+                yield _cross(_sub(p, a), edge)/denom
+            else:
+                # Collinear edge endpoints are relevant, including tangencies.
+                length2 = sum(v*v for v in direction)
+                if length2 > EPS:
+                    for v in (p, q):
+                        yield sum(x*y for x,y in zip(_sub(v,a),direction))/length2
+
+
+@dataclass(frozen=True)
+class Sector:
+    """XZ annular wedge. Bearing zero = -Z, increasing toward +X."""
+    center: tuple
+    start: float
+    sweep: float
+    outer: float
+    inner: float = 0.0
+
+    def __post_init__(self):
+        center = tuple(self.center)
+        if (len(center) != 2 or not _finite((*center, self.start, self.sweep,
+                self.inner, self.outer)) or not 0 < self.sweep <= 360 or
+                not 0 <= self.inner < self.outer):
+            raise ValueError("invalid sector")
+        object.__setattr__(self, "center", center)
+
+    def contains(self, p):
+        x, z = _sub(p, self.center)
+        radius = math.hypot(x, z)
+        if radius < self.inner-EPS or radius > self.outer+EPS:
+            return False
+        if radius <= EPS or self.sweep == 360:
+            return True
+        delta = (math.degrees(math.atan2(x,-z))-self.start) % 360
+        return delta <= self.sweep+EPS or delta >= 360-EPS
+
+    def cuts(self, a, b):
+        a = _sub(a, self.center)
+        d = _sub(_sub(b, self.center), a)
+        aa = sum(v*v for v in d)
+        if aa <= EPS:
+            return
+        bb = 2*sum(x*y for x,y in zip(a,d))
+        for radius in (self.inner, self.outer):
+            cc = sum(v*v for v in a)-radius*radius
+            disc = bb*bb-4*aa*cc
+            if disc >= -EPS:
+                root = math.sqrt(max(0,disc))
+                yield (-bb-root)/(2*aa)
+                yield (-bb+root)/(2*aa)
+        for angle in (self.start, self.start+self.sweep):
+            rad = math.radians(angle)
+            ray = (math.sin(rad), -math.cos(rad))
+            denom = _cross(d, ray)
+            if abs(denom) > EPS:
+                yield -_cross(a, ray)/denom
+
+
+class Rule(str, Enum):
+    NO_ENTRY = "no_entry"
+    NO_OPERATE = "no_operate"
+    NO_SHOOT_FROM = "no_shoot_from"
+    NO_SHOOT_IN = "no_shoot_in"
+    NO_VISIBILITY = "no_visibility"
+
+
+@dataclass(frozen=True)
+class Region:
+    region_id: str
+    shape: Polygon | Sector
+    rules: frozenset
+    height: tuple | None = None
+    active: tuple | None = None
+    camera_ids: frozenset = frozenset()
+
+    def __post_init__(self):
+        if not self.region_id or not isinstance(self.shape, (Polygon, Sector)):
+            raise ValueError("invalid region")
+        rules = frozenset(Rule(r) for r in self.rules)
+        if not rules:
+            raise ValueError("region needs a rule")
+        object.__setattr__(self, "rules", rules)
+        object.__setattr__(self, "camera_ids", frozenset(self.camera_ids))
+        for name in ("height", "active"):
+            bounds = getattr(self, name)
+            if bounds is not None:
+                bounds = tuple(bounds)
+                if len(bounds) != 2 or not _finite(bounds) or bounds[0] > bounds[1]:
+                    raise ValueError("invalid "+name)
+                object.__setattr__(self, name, bounds)
+
+    def hits(self, segment):
+        """Test the continuous centerline including boundaries, time and height."""
+        if self.camera_ids and segment.camera_id not in self.camera_ids:
+            return False
+        a,b = segment.start,segment.end
+        cuts = [0.0,1.0,*self.shape.cuts((a[0],a[2]),(b[0],b[2]))]
+        for bounds, start, end in ((self.height,a[1],b[1]),
+                                   (self.active,segment.t0,segment.t1)):
+            if bounds is not None and end != start:
+                cuts.extend((v-start)/(end-start) for v in bounds)
+        cuts = sorted({max(0,min(1,u)) for u in cuts if -EPS <= u <= 1+EPS})
+        probes = cuts+[(x+y)/2 for x,y in zip(cuts,cuts[1:])]
+        for u in probes:
+            x,y,z = _lerp(a,b,u)
+            t = segment.t0+(segment.t1-segment.t0)*u
+            if self.height and not self.height[0]-EPS <= y <= self.height[1]+EPS:
+                continue
+            if self.active and not self.active[0]-EPS <= t <= self.active[1]+EPS:
+                continue
+            if self.shape.contains((x,z)):
+                return True
+        return False
+
+
+@dataclass(frozen=True)
+class Segment:
+    camera_id: str
+    t0: float
+    t1: float
+    start: tuple
+    end: tuple
+    operating: bool = True
+    exposed: bool = True
+
+    def __post_init__(self):
+        if not self.camera_id or not _finite((self.t0,self.t1)) or self.t1 <= self.t0:
+            raise ValueError("invalid segment identity/time")
+        if type(self.operating) is not bool or type(self.exposed) is not bool:
+            raise ValueError("explicit operating/exposure flags required")
+        object.__setattr__(self,"start",_xyz(self.start))
+        object.__setattr__(self,"end",_xyz(self.end))
+
+    def at(self,t):
+        return _lerp(self.start,self.end,(t-self.t0)/(self.t1-self.t0))
+
+
+def closest_distance(a,b):
+    """Exact simultaneous centerline separation for two linear segments."""
+    lo,hi = max(a.t0,b.t0), min(a.t1,b.t1)
+    if hi < lo:
+        return None
+    p = _sub(a.at(lo),b.at(lo))
+    q = _sub(a.at(hi),b.at(hi))
+    d = _sub(q,p)
+    den = sum(v*v for v in d)
+    u = max(0,min(1,-sum(x*y for x,y in zip(p,d))/den)) if den > EPS else 0
+    return math.sqrt(sum(v*v for v in _lerp(p,q,u)))
+
+
+@dataclass(frozen=True)
+class CandidateReview:
+    policy_revision: str
+    crew_revision: str
+    distance: float
+    violations: tuple
+    unresolved: tuple
+
+    @property
+    def status(self):
+        return "blocked" if self.violations else "provisional"
+
+
+def review_candidate(segments, regions, crew_segments, *,
+                     policy_revision, crew_revision, clearance):
+    """Review supplied virtual path; never authorize or execute it."""
+    segments, regions, crew_segments = tuple(segments), tuple(regions), tuple(crew_segments)
+    if (not segments or not policy_revision or not crew_revision or
+            not math.isfinite(clearance) or clearance <= 0):
+        raise ValueError("missing path/revisions/positive clearance")
+    camera = segments[0].camera_id
+    violations = []
+    unresolved = {"renderer_visibility", "swept_rig_volume", "set_geometry",
+                  "motion_limits", "filming_permissions", "director_approval",
+                  "coverage_and_continuity", "positive_operating_zones"}
+    distance = 0.0
+    for i, s in enumerate(segments):
+        if s.camera_id != camera:
+            raise ValueError("candidate must describe one camera")
+        if i and (abs(segments[i-1].t1-s.t0)>EPS or
+                  math.dist(segments[i-1].end,s.start)>EPS):
+            violations.append("discontinuous_path:"+str(i))
+        distance += math.dist(s.start,s.end)
+        for region in regions:
+            if region.camera_ids and camera not in region.camera_ids:
+                continue
+            # View/target restrictions require renderer and subject geometry.
+            if region.rules & {Rule.NO_SHOOT_IN, Rule.NO_VISIBILITY}:
+                unresolved.add("view_policy:"+region.region_id)
+            if not region.hits(s):
+                continue
+            for rule in (Rule.NO_ENTRY, Rule.NO_OPERATE, Rule.NO_SHOOT_FROM):
+                applies = (rule == Rule.NO_ENTRY or
+                           rule == Rule.NO_OPERATE and s.operating or
+                           rule == Rule.NO_SHOOT_FROM and s.exposed)
+                if applies and rule in region.rules:
+                    violations.append(f"{i}:{region.region_id}:{rule.value}")
+        for other in crew_segments:
+            if other.camera_id == camera:
+                continue
+            sep = closest_distance(s,other)
+            if sep is not None and sep <= clearance:
+                violations.append(f"{i}:crew_clearance:{other.camera_id}")
+    return CandidateReview(policy_revision,crew_revision,distance,
+                           tuple(violations),tuple(sorted(unresolved)))
+
+
+def offset_follow_candidate(camera_id, samples, offset):
+    """Generate an unapproved straight-segment candidate from authored XYZ samples.
+
+    Offset is world-relative, not actor-facing. No extrapolation or obstacle
+    detours. Endpoint interpolation is only a candidate, not the actor's true
+    between-sample trajectory or a smooth flight solution.
+    """
+    offset = _xyz(offset)
+    points = [(t,tuple(x+y for x,y in zip(_xyz(p),offset))) for t,p in samples]
+    if len(points)<2:
+        raise ValueError("at least two authored samples required")
+    return tuple(Segment(camera_id,t,u,p,q) for (t,p),(u,q) in zip(points,points[1:]))
```

### edb8245fa76565e408a5fbc93a4da43291f611b5

Port existing Camera Cadet source from Dec 3: tests/test_autonomous_camera_operator_hardening.py

```diff
@@ -0,0 +1,290 @@
+"""Focused regressions for recovered operator and canonical pose boundary."""
+import math
+import unittest
+from types import SimpleNamespace
+from modules.camera_engine import (
+    CameraNode, CameraEngine, CameraTransform, CameraType, Euler, Vec3,
+    OperatorMode, IntentMode, SceneGraph, SceneObject, TargetSpec, ShotSpec,
+    ShotResolver, ShotStatus, FollowBehavior, TargetTracker, FallbackLevel,
+    MotionConstraint, ShotEvaluation, ShootingStyle, PanStyle, AcquisitionMode, CameraRole,
+    TrackingMode, TrackPose, PerformanceTimeline,
+)
+from modules.autonomous_camera_operator import AutonomousCameraOperator
+
+def scene():
+    world = SceneGraph()
+    world.register(SceneObject("actor", "Actor", Vec3(2, 1, 0), Vec3(.4, .9, .3)))
+    return world
+
+class OperatorTests(unittest.TestCase):
+    def test_manual_locked_and_external_cameras_do_not_move(self):
+        for mode, kind in [(OperatorMode.MANUAL_HUMAN, CameraType.VIRTUAL_SCENE),
+                           (OperatorMode.LOCKED_OFF, CameraType.VIRTUAL_SCENE),
+                           (OperatorMode.AI_OPERATOR, CameraType.EXTERNAL_FEED)]:
+            c = CameraNode("a", "a", camera_type=kind, operator_mode=mode)
+            c.set_target("actor")
+            before = c.transform.to_dict()
+            c._last_tick -= .05
+            c.tick(scene())
+            self.assertEqual(c.transform.to_dict(), before)
+
+    def test_stationary_ptz_rejects_translation_and_roll(self):
+        c = CameraNode("ptz", "ptz",
+            transform=CameraTransform(Vec3(1, 2, 3), Euler(0, 0, 7), 60),
+            motion_constraint=MotionConstraint.STATIONARY_PTZ)
+        c.set_target("actor")
+        # Even a future resolver that proposes a dolly move cannot move this mount.
+        c._resolver.resolve = lambda *args: (
+            CameraTransform(Vec3(50, 60, 70), Euler(20, 40, 90), 30),
+            ShotEvaluation(), FallbackLevel.NONE)
+        for _ in range(100):
+            c._last_tick -= 1/30
+            c.tick(scene())
+        self.assertEqual(c.transform.position, Vec3(1, 2, 3))
+        self.assertEqual(c.transform.rotation.roll, 7)
+        self.assertGreater(c.transform.yaw, 0)
+        self.assertGreater(c.transform.pitch, 0)
+        self.assertLess(c.transform.fov, 60)
+
+    def test_stationary_ptz_fallback_retains_mount(self):
+        c = CameraNode("ptz", "ptz",
+            transform=CameraTransform(Vec3(1, 2, 3), Euler(0, 0, 7), 30),
+            motion_constraint=MotionConstraint.STATIONARY_PTZ)
+        c.set_target("absent")
+        c._last_tick -= 1/30
+        c.tick(SceneGraph())
+        self.assertEqual(c.transform.position, Vec3(1, 2, 3))
+        self.assertEqual(c.transform.rotation.roll, 7)
+        self.assertGreater(c.transform.fov, 30)
+
+    def test_rapid_acquisition_vs_deliberate_pan(self):
+        tracker = TargetTracker()
+        a = CameraTransform()
+        b = CameraTransform(rotation=Euler(yaw=90), fov=25)
+        style = ShootingStyle(pan_style=PanStyle.DELIBERATE)
+        slow = tracker.styled_step(a, b, style, .033)
+        rapid = tracker.styled_step(a, b, style, .033, rapid=True)
+        self.assertGreater(rapid.yaw, slow.yaw)
+        self.assertLess(rapid.fov, slow.fov)
+
+    def test_deliberate_pan_and_zoom_share_progress(self):
+        a = CameraTransform()
+        b = CameraTransform(rotation=Euler(yaw=90, pitch=20), fov=25)
+        step = TargetTracker().styled_step(a, b,
+            ShootingStyle(pan_style=PanStyle.DELIBERATE), .033)
+        self.assertAlmostEqual(step.yaw / 90, step.pitch / 20)
+        self.assertAlmostEqual(step.yaw / 90, (60-step.fov) / 35)
+
+    def test_visible_zoom_off_and_program_protection(self):
+        c = CameraNode("a", "a", role=CameraRole.PROGRAM,
+            shooting_style=ShootingStyle(framing_lock="close_up", visible_zoom=False))
+        c.set_target("actor")
+        c._last_tick -= .05
+        frame = c.tick(scene(), movement_visible=False)
+        self.assertTrue(frame.movement_visible)
+        self.assertEqual(frame.transform.fov, 60)
+        c.assign_role(CameraRole.STANDBY)
+        c._last_tick -= .05
+        frame = c.tick(scene(), movement_visible=False)
+        self.assertLess(frame.transform.fov, 60)
+
+    def test_visible_zoom_enabled(self):
+        c = CameraNode("a", "a", role=CameraRole.PROGRAM,
+            shooting_style=ShootingStyle(framing_lock="close_up",
+                pan_style=PanStyle.DELIBERATE, visible_zoom=True))
+        c.set_target("actor")
+        c._last_tick -= .05
+        self.assertLess(c.tick(scene()).transform.fov, 60)
+
+    def test_shaky_cam_is_bounded_and_does_not_drift_mount(self):
+        c = CameraNode("a", "a", intent_mode=IntentMode.HOLD_COMPOSITION,
+            motion_constraint=MotionConstraint.STATIONARY_PTZ,
+            shooting_style=ShootingStyle(pan_style=PanStyle.SHAKY, shake_degrees=.5))
+        base = c.transform.to_dict()
+        for _ in range(60):
+            c._last_tick -= 1/30
+            frame = c.tick(scene())
+            self.assertLessEqual(abs(frame.transform.yaw), .5)
+            self.assertLessEqual(abs(frame.transform.pitch), .5)
+            self.assertEqual(frame.transform.position.to_dict(), base["position"])
+        self.assertEqual(c.transform.to_dict(), base)
+
+    def test_framing_lock_overrides_shot_override(self):
+        c = CameraNode("a", "a", shooting_style=ShootingStyle(framing_lock="close_up"))
+        c.load_shot_queue([ShotSpec("s", "scene", targets=[TargetSpec("actor")],
+            fov_override=100)])
+        c._last_tick -= .05
+        frame = c.tick(scene(), movement_visible=False)
+        self.assertLess(frame.transform.fov, 60)
+
+    def test_authored_lookahead_without_prior_motion(self):
+        world = scene()
+        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
+            "take1", lambda t: TrackPose((2 + (t-2)*4, 1, 0), (0, 45, 0)))})
+        t = CameraTransform()
+        reactive = ShotResolver().resolve(t, TargetSpec("actor",
+            tracking_mode=TrackingMode.REACTIVE), IntentMode.FOLLOW_SUBJECT, world, .03)
+        authored = ShotResolver().resolve(t, TargetSpec("actor",
+            tracking_mode=TrackingMode.CHOREOGRAPHED), IntentMode.FOLLOW_SUBJECT, world, .03)
+        self.assertGreater(authored[0].yaw, reactive[0].yaw)
+        self.assertIn("tracking:choreographed", authored[1].notes)
+        self.assertEqual(world.planned_pose("actor").rotation, (0, 45, 0))
+
+    def test_diverged_or_cleared_track_falls_back(self):
+        world = scene()
+        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
+            "old-take", lambda t: TrackPose((100+t, 1, 0)))})
+        target = TargetSpec("actor", tracking_mode=TrackingMode.CHOREOGRAPHED)
+        t = CameraTransform()
+        for _ in range(2):
+            result = ShotResolver().resolve(t, target, IntentMode.FOLLOW_SUBJECT, world, .03)
+            self.assertIn("tracking:reactive", result[1].notes)
+            self.assertIn("authored_track_unavailable_or_diverged", result[1].notes)
+            world.clear_performance_snapshot()
+
+    def test_track_end_never_extrapolates_authored_pose(self):
+        world = scene()
+        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
+            "take1", lambda t: TrackPose((2, 1, 0)) if t <= 2 else None)})
+        self.assertIsNone(world.planned_pose("actor", .35))
+        result = ShotResolver().resolve(CameraTransform(), TargetSpec("actor"),
+            IntentMode.FOLLOW_SUBJECT, world, .03)
+        self.assertIn("tracking:reactive", result[1].notes)
+
+    def test_close_up_is_tighter(self):
+        resolver = ShotResolver()
+        t = CameraTransform()
+        world = scene()
+        medium = resolver.resolve(t, TargetSpec("actor"), IntentMode.FOLLOW_SUBJECT, world, .03)[0]
+        close = resolver.resolve(t, TargetSpec("actor", "close_up"), IntentMode.FOLLOW_SUBJECT, world, .03)[0]
+        self.assertLess(close.fov, medium.fov)
+
+    def test_exact_overhead_aim_preserves_heading(self):
+        world = SceneGraph()
+        world.register(SceneObject("actor", "Actor", Vec3(0, 0, 0), Vec3(.4, .9, .3)))
+        desired, _, _ = ShotResolver().resolve(
+            CameraTransform(Vec3(0, 5, 0), Euler(yaw=37)), TargetSpec("actor"),
+            IntentMode.FOLLOW_SUBJECT, world, .03)
+        self.assertAlmostEqual(desired.pitch, 90)
+        self.assertAlmostEqual(desired.yaw, 37)
+
+    def test_same_source_cannot_be_preview_and_program(self):
+        e = CameraEngine()
+        e.register(CameraNode("a", "a"))
+        e.set_program("a")
+        self.assertFalse(e.set_preview("a"))
+        self.assertEqual(e.program_camera().role, CameraRole.PROGRAM)
+
+    def test_reassignment_clears_old_target(self):
+        c = CameraNode("a", "a")
+        c.set_target("actor")
+        c.load_shot_queue([ShotSpec("new", "scene")])
+        self.assertFalse(c.targets)
+        self.assertEqual(c.intent_mode, IntentMode.HOLD_COMPOSITION)
+
+    def test_pitch_visibility_and_roll_snapshot(self):
+        world = SceneGraph()
+        world.register(SceneObject("floor", "floor", Vec3(), Vec3(1, .1, 1)))
+        t = CameraTransform(Vec3(0, 5, 0), Euler(90, 0, 12), 60)
+        self.assertIn("floor", [o.object_id for o in world.query_frustum(t)])
+        c = CameraNode("a", "a", operator_mode=OperatorMode.LOCKED_OFF, transform=t)
+        self.assertEqual(c.tick(world).transform.rotation.roll, 12)
+
+    def test_queue_is_copied_and_preserves_target_settings(self):
+        shot = ShotSpec("shot", "scene", targets=[TargetSpec("actor", maintain_headroom=False)])
+        c = CameraNode("a", "a")
+        c.load_shot_queue([shot])
+        c.prepare_next_shot()
+        self.assertEqual(shot.status, ShotStatus.QUEUED)
+        self.assertFalse(c.targets[0].maintain_headroom)
+
+    def test_missing_target_retains_intent_and_recovers(self):
+        c = CameraNode("a", "a")
+        c.set_target("actor")
+        c._last_tick -= .05
+        c.tick(SceneGraph())
+        self.assertNotEqual(c.fallback, FallbackLevel.NONE)
+        self.assertEqual(c.intent_mode, IntentMode.FOLLOW_SUBJECT)
+        world = scene()
+        for _ in range(180):
+            c._last_tick -= 1/30
+            c.tick(world)
+        self.assertEqual(c.fallback, FallbackLevel.NONE)
+
+    def test_removed_preview_cannot_be_taken(self):
+        e = CameraEngine()
+        e.register(CameraNode("a", "a"))
+        e.set_preview("a")
+        e.deregister("a")
+        self.assertFalse(e.take())
+
+    def test_smoothing_time_consistency(self):
+        tracker = TargetTracker()
+        a = CameraTransform()
+        b = CameraTransform(rotation=Euler(yaw=90))
+        one = tracker.step(a, b, FollowBehavior.SOFT_FOLLOW, 1/30)
+        two = tracker.step(tracker.step(a, b, FollowBehavior.SOFT_FOLLOW, 1/60),
+                           b, FollowBehavior.SOFT_FOLLOW, 1/60)
+        self.assertAlmostEqual(one.yaw, two.yaw)
+
+class FakeManager:
+    def __init__(self):
+        self.source = SimpleNamespace(source_id="a", name="a", position=[0, 1, 5],
+            rotation=[0, 0, 0], fov=60, transport=SimpleNamespace(value="virtual"))
+        self.writes = 0
+    def get(self, sid):
+        return self.source if sid == "a" else None
+    def status(self, sid):
+        return SimpleNamespace(online=True)
+    def get_program_source(self):
+        return self.source
+    def get_preview_source(self):
+        return None
+    def update_pose(self, sid, *, rotation, fov):
+        self.source.rotation = list(rotation)
+        self.source.fov = fov
+        self.writes += 1
+        return True
+
+class BoundaryTests(unittest.TestCase):
+    def test_manual_edit_revokes_operator(self):
+        m = FakeManager()
+        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
+        c = op.assign("a", [ShotSpec("s", "scene", targets=[TargetSpec("actor")])])
+        c._last_tick -= .05
+        op.tick()
+        self.assertGreater(m.writes, 0)
+        before = m.writes
+        m.source.rotation = [10, 20, 0]
+        op.tick()
+        self.assertNotIn("a", op.nodes)
+        self.assertEqual(m.writes, before)
+
+    def test_duplicate_assignment_rejected(self):
+        m = FakeManager()
+        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
+        shot = ShotSpec("s", "scene", targets=[TargetSpec("actor")])
+        original = op.assign("a", [shot])
+        with self.assertRaises(ValueError):
+            op.assign("a", [shot])
+        self.assertIs(op.nodes["a"], original)
+
+    def test_status_exception_releases_camera(self):
+        m = FakeManager()
+        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
+        op.assign("a", [ShotSpec("s", "scene")])
+        def broken(sid):
+            raise RuntimeError("status unavailable")
+        m.status = broken
+        self.assertEqual(op.tick(), {})
+        self.assertNotIn("a", op.nodes)
+
+    def test_external_camera_rejected(self):
+        m = FakeManager()
+        m.source.transport.value = "ndi"
+        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
+        with self.assertRaises(ValueError):
+            op.assign("a", [ShotSpec("s", "scene")])
+
+if __name__ == "__main__":
+    unittest.main()
```

### a57949002ac2ad739c227f1e086ea434808ddf42

Port existing Camera Cadet source from Dec 3: tests/test_drone_planning.py

```diff
@@ -0,0 +1,108 @@
+import math
+import unittest
+from modules.drone_planning import (
+    Polygon, Sector, Rule, Region, Segment, closest_distance,
+    review_candidate, offset_follow_candidate,
+)
+
+
+def box(x0=-1,x1=1,z0=-1,z1=1):
+    return Polygon(((x0,z0),(x1,z0),(x1,z1),(x0,z1)))
+
+
+def review(path, regions=(), crew=()):
+    return review_candidate(path, regions, crew, policy_revision="set-v1",
+                            crew_revision="crew-v1", clearance=.25)
+
+
+class GeometryTests(unittest.TestCase):
+    def test_crossing_between_outside_endpoints(self):
+        r = Region("crew",box(),{Rule.NO_ENTRY})
+        s = Segment("drone",0,2,(-2,0,0),(2,0,0),False,False)
+        self.assertTrue(r.hits(s))
+        self.assertEqual(review([s],[r]).status,"blocked")
+
+    def test_altitude_and_time(self):
+        r = Region("crew",box(),{Rule.NO_ENTRY},height=(0,2),active=(4,6))
+        self.assertFalse(r.hits(Segment("drone",4,6,(-2,3,0),(2,3,0))))
+        self.assertFalse(r.hits(Segment("drone",0,2,(-2,1,0),(2,1,0))))
+        self.assertTrue(r.hits(Segment("drone",4,6,(-2,1,0),(2,1,0))))
+
+    def test_wraparound_wedge(self):
+        s = Sector((0,0),340,40,5)
+        self.assertTrue(s.contains((0,-3)))
+        self.assertFalse(s.contains((0,3)))
+        r = Region("wedge",s,{Rule.NO_ENTRY})
+        self.assertTrue(r.hits(Segment("drone",0,1,(-2,0,-3),(2,0,-3))))
+
+    def test_annular_hole_and_tangent(self):
+        r = Region("ring",Sector((0,0),0,360,5,3),{Rule.NO_ENTRY})
+        self.assertFalse(r.hits(Segment("drone",0,1,(-1,0,0),(1,0,0))))
+        self.assertTrue(r.hits(Segment("drone",0,1,(-7,0,5),(7,0,5))))
+
+    def test_concave_polygon(self):
+        p = Polygon(((0,0),(4,0),(4,1),(1,1),(1,4),(0,4)))
+        self.assertTrue(p.contains((.5,3)))
+        self.assertFalse(p.contains((2,2)))
+
+    def test_self_intersection_rejected(self):
+        with self.assertRaises(ValueError):
+            Polygon(((0,0),(3,2),(0,3),(2,0)))
+
+    def test_boundary_is_restricted(self):
+        r = Region("crew",box(),{Rule.NO_ENTRY})
+        self.assertTrue(r.hits(Segment("drone",0,2,(-2,0,1),(2,0,1))))
+
+    def test_scope(self):
+        r = Region("crew",box(),{Rule.NO_ENTRY},camera_ids={"other"})
+        self.assertFalse(r.hits(Segment("drone",0,2,(-2,0,0),(2,0,0))))
+
+
+class PlanningTests(unittest.TestCase):
+    def test_transit_vs_shooting(self):
+        r = Region("crew",box(),{Rule.NO_OPERATE,Rule.NO_SHOOT_FROM})
+        transit = Segment("drone",0,2,(-2,0,0),(2,0,0),False,False)
+        self.assertEqual(review([transit],[r]).status,"provisional")
+        shooting = Segment("drone",0,2,(-2,0,0),(2,0,0))
+        self.assertEqual(len(review([shooting],[r]).violations),2)
+
+    def test_simultaneous_crossing(self):
+        a = Segment("drone",0,2,(-2,0,0),(2,0,0))
+        b = Segment("other",0,2,(0,0,-2),(0,0,2))
+        later = Segment("other",3,5,(0,0,-2),(0,0,2))
+        self.assertAlmostEqual(closest_distance(a,b),0)
+        self.assertIsNone(closest_distance(a,later))
+        self.assertEqual(review([a],crew=[b]).status,"blocked")
+        self.assertEqual(review([a],crew=[later]).status,"provisional")
+
+    def test_protected_view_is_unresolved_not_approved(self):
+        r = Region("protected",box(),{Rule.NO_VISIBILITY})
+        s = Segment("drone",0,1,(-5,0,0),(-4,0,0))
+        result = review([s],[r])
+        self.assertEqual(result.status,"provisional")
+        self.assertIn("view_policy:protected",result.unresolved)
+        self.assertIn("director_approval",result.unresolved)
+
+    def test_offset_candidate_distance_and_continuity(self):
+        path = offset_follow_candidate("drone",[(0,(0,0,0)),(2,(3,0,4)),
+                                                 (3,(3,0,5))],(0,2,1))
+        self.assertEqual(path[0].start,(0,2,1))
+        self.assertEqual(path[0].end,path[1].start)
+        self.assertAlmostEqual(review(path).distance,6)
+
+    def test_gap_is_blocked(self):
+        a = Segment("drone",0,1,(0,0,0),(1,0,0))
+        b = Segment("drone",2,3,(1,0,0),(2,0,0))
+        self.assertEqual(review([a,b]).status,"blocked")
+
+    def test_invalid_time_and_nonfinite(self):
+        with self.assertRaises(ValueError):
+            Segment("drone",1,1,(0,0,0),(1,0,0))
+        with self.assertRaises(ValueError):
+            Segment("drone",0,1,(math.nan,0,0),(1,0,0))
+        with self.assertRaises(ValueError):
+            Sector((0,0),0,0,1)
+
+
+if __name__ == "__main__":
+    unittest.main()
```

### 63d680f7c929757db8eea10176267ab942802dfb

Exercise parallel Camera Cadet against actual canonical CameraManager

```diff
@@ -0,0 +1,81 @@
+"""Exercise the recovered Camera Cadet against December's actual CameraManager."""
+import unittest
+
+from modules.cameras import CameraManager, CameraSource, CameraTransport, CameraPoseEvent, CameraSwitchEvent
+from modules.autonomous_camera_operator import AutonomousCameraOperator
+from modules.camera_engine import SceneGraph, SceneObject, Vec3, ShotSpec, TargetSpec
+
+
+class CanonicalCameraCadetTests(unittest.TestCase):
+    def setUp(self):
+        self.manager = CameraManager()
+        for sid, transport in (("human", CameraTransport.VIRTUAL),
+                               ("cadet", CameraTransport.VOXEL_3D),
+                               ("external", CameraTransport.NDI)):
+            self.manager.register(CameraSource(sid, sid, "set", "test", transport, "",
+                position=[0, 1, 5], rotation=[0, 0, 7]))
+        self.manager.set_program_source("human")
+        self.manager.set_preview_source("cadet")
+        self.events = []
+        self.manager.subscribe(self.events.append)
+        self.scene = SceneGraph()
+        self.scene.register(SceneObject("actor", "Actor", Vec3(2, 1, 0), Vec3(.4, .9, .3)))
+        # Synthetic coordinate sign only. Renderer convention is a separate gate.
+        self.operator = AutonomousCameraOperator(self.manager, self.scene, pitch_sign=1)
+        self.shot = ShotSpec("shot", "scene", targets=[TargetSpec("actor")])
+
+    def tearDown(self):
+        self.operator.close()
+
+    def tick(self, node, count=10):
+        for _ in range(count):
+            node._last_tick -= 1/30
+            self.operator.tick()
+
+    def test_parallel_operation_preserves_program_preview_and_manual_camera(self):
+        node = self.operator.assign("cadet", [self.shot])
+        human = self.manager.get("human")
+        self.manager.update_pose("human", rotation=[3, 11, 7])
+        self.events.clear()
+        self.tick(node)
+        self.assertEqual(self.manager.get_program_source().source_id, "human")
+        self.assertEqual(self.manager.get_preview_source().source_id, "cadet")
+        self.assertEqual(human.rotation, [3, 11, 7])
+        self.assertEqual(self.manager.get("cadet").position, [0, 1, 5])
+        self.assertEqual(self.manager.get("cadet").rotation[2], 7)
+        self.assertTrue(any(isinstance(e, CameraPoseEvent) and e.source_id == "cadet" for e in self.events))
+        self.assertFalse(any(isinstance(e, CameraSwitchEvent) for e in self.events))
+        self.assertEqual(len(self.manager.list_sources()), 3)
+
+    def test_human_take_and_manual_release_are_authoritative(self):
+        node = self.operator.assign("cadet", [self.shot])
+        self.tick(node)
+        self.assertTrue(self.manager.take())
+        self.assertEqual(self.manager.get_program_source().source_id, "cadet")
+        self.tick(node)
+        self.assertEqual(self.manager.get_program_source().source_id, "cadet")
+        self.operator.release("cadet")
+        self.manager.update_pose("cadet", rotation=[10, 20, 7])
+        self.tick(node)
+        self.assertEqual(self.manager.get("cadet").rotation, [10, 20, 7])
+
+    def test_external_edit_releases_assignment_and_external_feed_cannot_be_assigned(self):
+        node = self.operator.assign("cadet", [self.shot])
+        self.tick(node)
+        self.manager.update_pose("cadet", rotation=[12, 40, 7])
+        self.tick(node)
+        self.assertNotIn("cadet", self.operator.nodes)
+        self.assertEqual(self.manager.get("cadet").rotation, [12, 40, 7])
+        with self.assertRaises(ValueError):
+            self.operator.assign("external", [self.shot])
+
+    def test_removed_source_does_not_get_recreated(self):
+        node = self.operator.assign("cadet", [self.shot])
+        self.manager.remove("cadet")
+        self.tick(node)
+        self.assertIsNone(self.manager.get("cadet"))
+        self.assertNotIn("cadet", self.operator.nodes)
+
+
+if __name__ == "__main__":
+    unittest.main()
```

### bfd7bdfa8b0793d8057850b0cd7a1328beff0f4d

Run focused Camera Cadet integration gate on isolated branch

```diff
@@ -0,0 +1,19 @@
+name: Camera Cadet integration gate
+on:
+  push:
+    branches: [camera-cadet-integration-2026-12-04]
+permissions:
+  contents: read
+jobs:
+  parallel-camera:
+    runs-on: ubuntu-latest
+    steps:
+      - uses: actions/checkout@v4
+      - uses: actions/setup-python@v5
+        with:
+          python-version: '3.11'
+      - name: Recovered engine, geometry and canonical authority
+        run: |
+          python -m unittest discover -s tests -p 'test_autonomous_camera_operator_hardening.py' -v
+          python -m unittest discover -s tests -p 'test_drone_planning.py' -v
+          python -m unittest discover -s tests -p 'test_camera_cadet_canonical_manager.py' -v
```

### 7e57057e5e94bf998f6e501cc2ef57875b04c31b

Connect parallel camera authority boundary: modules/cameras.py

```diff
@@ -117,6 +117,7 @@ def __init__(self) -> None:
         self._preview_source: Optional[str] = None
         self._listeners: Dict[int, Callable[[CameraEvent], None]] = {}
         self._next_listener_id = 1
+        self._pose_intent_listeners: Dict[int, Callable[[str, Any], None]] = {}
 
     # Registration and lookup
     def register(self, source: CameraSource) -> None:
@@ -196,10 +197,23 @@ def set_preview_source(self, source_id: str) -> bool:
         self._emit(CameraSwitchEvent("preview", source_id, previous))
         return True
 
-    def update_pose(self, source_id: str, *, position=None, rotation=None, fov=None, focus=None) -> bool:
+    def subscribe_pose_intent(self, callback: Callable[[str, Any], None]) -> int:
+        """Observe a pose command before it writes, including idempotent manual input."""
+        token = self._next_listener_id
+        self._next_listener_id += 1
+        self._pose_intent_listeners[token] = callback
+        return token
+
+    def unsubscribe_pose_intent(self, token: int) -> None:
+        self._pose_intent_listeners.pop(token, None)
+
+    def update_pose(self, source_id: str, *, position=None, rotation=None, fov=None, focus=None, _origin=None) -> bool:
         source = self._sources.get(source_id)
         if source is None:
             return False
+        if any(value is not None for value in (position, rotation, fov, focus)):
+            for callback in tuple(self._pose_intent_listeners.values()):
+                callback(source_id, _origin)
         changed = False
         if position is not None:
             pos = [float(v) for v in position]
```

### fa72ce7c09ac9918a4531e6fad2fad7d96723cde

Connect parallel camera authority boundary: modules/autonomous_camera_operator.py

```diff
@@ -14,12 +14,17 @@
 )
 
 class AutonomousCameraOperator:
-    def __init__(self, manager, scene: SceneGraph, *, pitch_sign: int):
+    def __init__(self, manager, scene: SceneGraph, *, pitch_sign: int, yaw_sign: int = 1, yaw_offset: float = 0.0, pose_writer=None):
         if pitch_sign not in (-1, 1):
             raise ValueError("pitch_sign must be explicitly verified")
         self.manager = manager
         self.scene = scene
+        if yaw_sign not in (-1, 1) or not math.isfinite(yaw_offset):
+            raise ValueError("invalid yaw convention")
         self.pitch_sign = pitch_sign
+        self.yaw_sign = yaw_sign
+        self.yaw_offset = yaw_offset
+        self._pose_writer = pose_writer or manager.update_pose
         self.nodes = {}
         self._expected = {}
         self._sources = {}
@@ -56,7 +61,7 @@ def assign(self, source_id: str, shots: list[ShotSpec], *,
         node = CameraNode(source_id, source.name, operator_mode=mode,
                           intent_mode=IntentMode.HOLD_COMPOSITION,
                           transform=CameraTransform(Vec3(*p),
-                              Euler(r[0] * self.pitch_sign, r[1], r[2]), f),
+                              Euler(r[0] * self.pitch_sign, (r[1] - self.yaw_offset) * self.yaw_sign, r[2]), f),
                           motion_constraint=MotionConstraint.STATIONARY_PTZ,
                           shooting_style=shooting_style or ShootingStyle())
         node.load_shot_queue(shots)
@@ -109,7 +114,7 @@ def tick(self, *, unexposed_sources=()):
                 frame = node.tick(self.scene, movement_visible=source_id not in unexposed_sources)
                 t = frame.transform
                 expected = (tuple(source.position),
-                            (t.pitch * self.pitch_sign, t.yaw, source.rotation[2]), t.fov)
+                            (t.pitch * self.pitch_sign, t.yaw * self.yaw_sign + self.yaw_offset, source.rotation[2]), t.fov)
                 if not all(math.isfinite(v) for v in (*expected[0], *expected[1], expected[2])) or not 1 <= t.fov <= 179:
                     raise ValueError("invalid operator output")
                 # Recheck before any write: host callbacks may have reclaimed this source.
@@ -119,7 +124,7 @@ def tick(self, *, unexposed_sources=()):
                     self.release(source_id)
                     continue
                 if expected != self._expected[source_id]:
-                    ok = self.manager.update_pose(source_id, rotation=expected[1], fov=t.fov)
+                    ok = self._pose_writer(source_id, rotation=expected[1], fov=t.fov)
                     if self.nodes.get(source_id) is not node:
                         continue
                     if not ok or self.manager.get(source_id) is not source or self._pose(source) != expected:
```

### c23515ed3f2b26a69582531cc01128925ef9db41

Mount opt-in Camera Cadet on canonical native rehearsal marks

```diff
@@ -0,0 +1,190 @@
+"""Parallel Camera Cadet runtime: explicit opt-in, authored virtual rehearsal marks only."""
+from __future__ import annotations
+
+import asyncio
+import logging
+import math
+import os
+from typing import Literal
+
+from fastapi import APIRouter, Depends, HTTPException
+from pydantic import BaseModel, ConfigDict, Field
+
+from .autonomous_camera_operator import AutonomousCameraOperator
+from .camera_engine import SceneGraph, SceneObject, Vec3, ShotSpec, TargetSpec, ShootingStyle, PanStyle
+from .route_security import require_role
+
+log = logging.getLogger(__name__)
+
+
+class CadetAssignment(BaseModel):
+    model_config = ConfigDict(extra="forbid")
+    scene_id: str = Field(min_length=1, max_length=128)
+    mark_id: str = Field(min_length=1, max_length=128)
+    framing: Literal["close_up", "medium_shot", "full_shot", "wide_shot"] = "medium_shot"
+    pan_style: Literal["deliberate", "smooth", "whip", "shaky"] = "smooth"
+    visible_zoom: bool = False
+
+
+class CameraCadetRuntime:
+    """Uses the canonical manager, never constructs a second CameraEngine or switcher.
+
+    The first mounted mode is an explicitly assigned stationary virtual rehearsal.
+    Real participant tracking, ground/aerial execution, and automatic exposure
+    decisions require separate authorization and renderer verification.
+    """
+    def __init__(self, cameras, stage, rust, *, enabled=None):
+        self.cameras = cameras
+        self.stage = stage
+        self.rust = rust
+        self.enabled = (os.getenv("PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL") == "1"
+                        if enabled is None else bool(enabled))
+        self._origin = object()
+        self._task = None
+        self._sub = None
+        self._assignments = {}
+        self.operator = AutonomousCameraOperator(
+            cameras, SceneGraph(), pitch_sign=-1, yaw_sign=-1, yaw_offset=180,
+            pose_writer=self._write_pose)
+
+    def _write_pose(self, source_id, **pose):
+        return self.cameras.update_pose(source_id, _origin=self._origin, **pose)
+
+    def _manual_intent(self, source_id, origin):
+        if origin is not self._origin:
+            self.release(source_id)
+
+    def start(self):
+        if self._task is not None and not self._task.done():
+            return
+        if not self.enabled:
+            return
+        if self._sub is None:
+            self._sub = self.cameras.subscribe_pose_intent(self._manual_intent)
+        self._task = asyncio.create_task(self._run())
+
+    async def stop(self):
+        task, self._task = self._task, None
+        if task is not None:
+            task.cancel()
+            await asyncio.gather(task, return_exceptions=True)
+        self.operator.close()
+        self._assignments.clear()
+        self.operator.scene = SceneGraph()
+        if self._sub is not None:
+            self.cameras.unsubscribe_pose_intent(self._sub)
+            self._sub = None
+
+    def release(self, source_id):
+        self.operator.release(source_id)
+        self._assignments.pop(source_id, None)
+
+    def _mark(self, request):
+        manifest = self.stage.scene
+        if manifest is None or manifest.scene_id != request.scene_id:
+            raise ValueError("Load the assigned rehearsal scene first")
+        if manifest.scale_calibration.meters_per_unit != 1.0:
+            raise ValueError("Rehearsal requires metre-calibrated scene coordinates")
+        marks = [m for m in manifest.blocking_marks if m.mark_id == request.mark_id]
+        if len(marks) != 1:
+            raise ValueError("An unambiguous authored blocking mark is required")
+        mark = marks[0]
+        p = tuple(mark.position)
+        if len(p) != 3 or not all(math.isfinite(v) and abs(v) <= 10000 for v in p):
+            raise ValueError("Invalid blocking mark coordinates")
+        return manifest, p
+
+    def assign(self, source_id, request):
+        if not self.enabled or self._task is None or self._task.done():
+            raise RuntimeError("Camera Cadet rehearsal is disabled")
+        if not self.rust.status()["connected"]:
+            raise RuntimeError("Native renderer is not connected")
+        source = self.cameras.get(source_id)
+        if (source is None or source.is_private or source.transport.value != "voxel_3d"
+                or source.endpoint != "rust://" + source_id or not source_id.startswith("rust_cam_")):
+            raise ValueError("Select a public, canonical native Rust camera")
+        if source_id in self._assignments:
+            raise ValueError("Release existing assignment before reassigning")
+        manifest, p = self._mark(request)
+        # The native renderer uses +Z at yaw zero and positive pitch up;
+        # the recovered operator uses -Z at yaw zero and positive pitch down.
+        target = "mark:" + source_id
+        self.operator.scene.register(SceneObject(target, request.mark_id, Vec3(*p), Vec3(.4, .9, .3)))
+        self.operator.assign(source_id, [ShotSpec(target, request.scene_id,
+            targets=[TargetSpec(target, framing_goal=request.framing, maintain_headroom=False)],
+            framing_type=request.framing)], shooting_style=ShootingStyle(
+                pan_style=PanStyle(request.pan_style), visible_zoom=request.visible_zoom))
+        self._assignments[source_id] = (request, manifest, p)
+        return self.status()
+
+    def tick(self):
+        if not self.rust.status()["connected"]:
+            for source_id in tuple(self._assignments):
+                self.release(source_id)
+            return
+        scene = SceneGraph()
+        for source_id, (request, manifest, p) in tuple(self._assignments.items()):
+            try:
+                current, current_p = self._mark(request)
+                source = self.cameras.get(source_id)
+                if (current is not manifest or current_p != p or source is None
+                        or source.is_private):
+                    self.release(source_id)
+                    continue
+                scene.register(SceneObject("mark:" + source_id, request.mark_id,
+                    Vec3(*p), Vec3(.4, .9, .3)))
+            except (TypeError, ValueError, AttributeError):
+                self.release(source_id)
+        self.operator.scene = scene
+        # Existing Rust bridge serializes requests. Do not pile up automatic
+        # pose writes while earlier camera events await that bridge.
+        if getattr(self.rust, "_tasks", None):
+            return
+        self.operator.tick()  # Unknown recording exposure is treated as visible.
+        for source_id in tuple(self._assignments):
+            if source_id not in self.operator.nodes:
+                self.release(source_id)
+
+    async def _run(self):
+        try:
+            while True:
+                try:
+                    if self._assignments:
+                        self.tick()
+                except Exception:
+                    log.exception("Cadet rehearsal suspended")
+                    for source_id in tuple(self._assignments):
+                        self.release(source_id)
+                await asyncio.sleep(.1)
+        finally:
+            self.operator.close()
+            self._assignments.clear()
+
+    def status(self):
+        return {"enabled": self.enabled, "running": self._task is not None and not self._task.done(),
+                "authority": "canonical_camera_manager", "mode": "stationary_ptz_rehearsal",
+                "live_performer_tracking": False, "mobile_execution": False,
+                "assignments": {sid: request.model_dump() for sid, (request, _, _) in self._assignments.items()}}
+
+
+def create_camera_cadet_router(runtime):
+    router = APIRouter(prefix="/api/camera-cadet", tags=["Camera Cadet"])
+    @router.get("/status")
+    async def status(identity=Depends(require_role("owner"))):
+        return runtime.status()
+
+    @router.post("/assign/{source_id}")
+    async def assign(source_id: str, body: CadetAssignment, identity=Depends(require_role("owner"))):
+        try:
+            return runtime.assign(source_id, body)
+        except (ValueError, KeyError) as exc:
+            raise HTTPException(400, str(exc)) from None
+        except RuntimeError as exc:
+            raise HTTPException(409, str(exc)) from None
+
+    @router.post("/release/{source_id}")
+    async def release(source_id: str, identity=Depends(require_role("owner"))):
+        runtime.release(source_id)
+        return runtime.status()
+
+    return router
```

### 14179e2d2db50e717c2819c02968a76bd6d2d828

Wire supplemental Camera Cadet into real Reach startup and shutdown

```diff
@@ -938,6 +938,9 @@ async def lifespan(application: FastAPI):
         rearmed_camera_pool = getattr(application.state, "camera_pool", None)
         if rearmed_camera_pool is not None:
             rearmed_camera_pool.start()
+        rearmed_cadet = getattr(application.state, "camera_cadet", None)
+        if rearmed_cadet is not None:
+            rearmed_cadet.start()
         application.state._pubcast_lifespan_users = 1
         try:
             yield
@@ -950,6 +953,8 @@ async def lifespan(application: FastAPI):
             await _finish_recordings_at_shutdown(application)
             if rearmed_camera_broadcast is not None:
                 await rearmed_camera_broadcast.stop()
+            if rearmed_cadet is not None:
+                await rearmed_cadet.stop()
             if rearmed_camera_pool is not None:
                 rearmed_camera_pool.close()
             if evo_orchestrator is not None:
@@ -1329,6 +1334,12 @@ def _broadcast_performance(message: dict) -> None:
     except Exception as exc:
         logger.warning("[6a] Rust camera Stage-1 transport unavailable: %s", exc)
 
+    from modules.camera_cadet_runtime import CameraCadetRuntime, create_camera_cadet_router
+    camera_cadet = CameraCadetRuntime(cameras, stage_service, rust_camera_runtime)
+    application.state.camera_cadet = camera_cadet
+    application.include_router(create_camera_cadet_router(camera_cadet))
+    camera_cadet.start()
+
     from modules.performance.avatar_adapter import AvatarPerformanceAdapter
     avatar_performance_adapter = AvatarPerformanceAdapter()
     application.state.avatar_performance_adapter = avatar_performance_adapter
@@ -2084,6 +2095,9 @@ def logged_set_program(source_id: str, **how) -> bool:
             await pete_enhanced.shutdown_twin_engine_system()
         except Exception:
             logger.debug("e-PETE shutdown failed", exc_info=True)
+    camera_cadet = getattr(application.state, "camera_cadet", None)
+    if camera_cadet is not None:
+        await camera_cadet.stop()
     rust_camera_runtime = getattr(application.state, "rust_camera_runtime", None)
     camera_pool = getattr(application.state, "camera_pool", None)
     if camera_pool is not None:
```

### 34475194cf4f02f8f12ecbacd4de5adb07d29471

Test mounted rehearsal lifecycle, native axes and idempotent manual release

```diff
@@ -0,0 +1,76 @@
+"""Mounted rehearsal runtime: one canonical camera registry and manual takeover."""
+import unittest
+from types import SimpleNamespace
+
+from modules.cameras import CameraManager, CameraSource, CameraTransport
+from modules.camera_cadet_runtime import CameraCadetRuntime, CadetAssignment
+
+
+class CameraCadetRuntimeTests(unittest.IsolatedAsyncioTestCase):
+    async def asyncSetUp(self):
+        self.manager = CameraManager()
+        for sid, transport, endpoint in (
+            ("human", CameraTransport.VIRTUAL, ""),
+            ("rust_cam_1", CameraTransport.VOXEL_3D, "rust://rust_cam_1"),
+        ):
+            self.manager.register(CameraSource(sid, sid, "set", "", transport, endpoint,
+                position=[0, 1, 5], rotation=[0, 180, 7]))
+        self.manager.set_program_source("human")
+        self.manager.set_preview_source("rust_cam_1")
+        self.manifest = SimpleNamespace(scene_id="set1",
+            scale_calibration=SimpleNamespace(meters_per_unit=1.0),
+            blocking_marks=[SimpleNamespace(mark_id="mark1", position=[2, 2, 0])])
+        self.stage = SimpleNamespace(scene=self.manifest)
+        self.rust = SimpleNamespace(status=lambda: {"connected": True}, _tasks=set())
+        self.runtime = CameraCadetRuntime(self.manager, self.stage, self.rust, enabled=True)
+        self.runtime.start()
+        self.request = CadetAssignment(scene_id="set1", mark_id="mark1")
+
+    async def asyncTearDown(self):
+        await self.runtime.stop()
+
+    def tick(self, count=10):
+        for _ in range(count):
+            for node in self.runtime.operator.nodes.values():
+                node._last_tick -= 1/30
+            self.runtime.tick()
+
+    async def test_parallel_rehearsal_and_native_axes(self):
+        self.runtime.assign("rust_cam_1", self.request)
+        self.tick(20)
+        src = self.manager.get("rust_cam_1")
+        self.assertEqual(src.position, [0, 1, 5])
+        self.assertEqual(src.rotation[2], 7)
+        self.assertGreater(src.rotation[0], 0)  # Target is above camera.
+        self.assertLess(src.rotation[1], 180)  # Native +X target, -Z forward.
+        self.assertEqual(self.manager.get_program_source().source_id, "human")
+        self.assertEqual(self.manager.get_preview_source().source_id, "rust_cam_1")
+
+    async def test_idempotent_manual_command_releases(self):
+        self.runtime.assign("rust_cam_1", self.request)
+        self.tick()
+        source = self.manager.get("rust_cam_1")
+        old = list(source.rotation)
+        self.manager.update_pose(source.source_id, rotation=old)
+        self.assertFalse(self.runtime.status()["assignments"])
+        self.tick()
+        self.assertEqual(source.rotation, old)
+
+    async def test_scene_reload_revokes_assignment(self):
+        self.runtime.assign("rust_cam_1", self.request)
+        self.stage.scene = None
+        self.tick()
+        self.assertFalse(self.runtime.status()["assignments"])
+
+    async def test_disconnected_and_private_sources_are_refused(self):
+        self.manager.get("rust_cam_1").is_private = True
+        with self.assertRaises(ValueError):
+            self.runtime.assign("rust_cam_1", self.request)
+        self.rust.status = lambda: {"connected": False}
+        with self.assertRaises(RuntimeError):
+            self.runtime.assign("rust_cam_1", self.request)
+
+    async def test_disabled_runtime_cannot_assign(self):
+        await self.runtime.stop()
+        with self.assertRaises(RuntimeError):
+            self.runtime.assign("rust_cam_1", self.request)
```

### 221e376477d5143c6a5918639b105b4bf642ec13

Compile and run complete focused Camera Cadet integration gate

```diff
@@ -1,7 +1,7 @@
 name: Camera Cadet integration gate
 on:
   push:
-    branches: [camera-cadet-integration-2026-12-04]
+    branches: [camera-cadet-integration-2026-12-04, main-assembly]
 permissions:
   contents: read
 jobs:
@@ -12,8 +12,13 @@ jobs:
       - uses: actions/setup-python@v5
         with:
           python-version: '3.11'
+      - name: Compile application and camera sources
+        run: python -m compileall -q main.py modules runtime tests/test_camera_cadet_runtime.py tests/test_camera_cadet_canonical_manager.py tests/test_autonomous_camera_operator_hardening.py tests/test_drone_planning.py
+      - name: Install focused runtime dependencies
+        run: python -m pip install fastapi pydantic PyJWT
       - name: Recovered engine, geometry and canonical authority
         run: |
           python -m unittest discover -s tests -p 'test_autonomous_camera_operator_hardening.py' -v
           python -m unittest discover -s tests -p 'test_drone_planning.py' -v
           python -m unittest discover -s tests -p 'test_camera_cadet_canonical_manager.py' -v
+          python -m unittest discover -s tests -p 'test_camera_cadet_runtime.py' -v
```

### 03392387da47a918417852ca6cdc53510bd5cf55

Keep existing studio operational if optional Cadet cannot load

```diff
@@ -1334,11 +1334,16 @@ def _broadcast_performance(message: dict) -> None:
     except Exception as exc:
         logger.warning("[6a] Rust camera Stage-1 transport unavailable: %s", exc)
 
-    from modules.camera_cadet_runtime import CameraCadetRuntime, create_camera_cadet_router
-    camera_cadet = CameraCadetRuntime(cameras, stage_service, rust_camera_runtime)
-    application.state.camera_cadet = camera_cadet
-    application.include_router(create_camera_cadet_router(camera_cadet))
-    camera_cadet.start()
+    # Supplemental camera operator; an optional subsystem must not prevent the
+    # existing human-operated studio from starting.
+    try:
+        from modules.camera_cadet_runtime import CameraCadetRuntime, create_camera_cadet_router
+        camera_cadet = CameraCadetRuntime(cameras, stage_service, rust_camera_runtime)
+        application.state.camera_cadet = camera_cadet
+        application.include_router(create_camera_cadet_router(camera_cadet))
+        camera_cadet.start()
+    except Exception:
+        logger.exception("Camera Cadet unavailable; canonical cameras and switcher remain active")
 
     from modules.performance.avatar_adapter import AvatarPerformanceAdapter
     avatar_performance_adapter = AvatarPerformanceAdapter()
```

### 2f9cdc87fe55347dd9acfd844adff0f136a77b7a

Record actual integration, enablement and unverified build boundaries

```diff
@@ -0,0 +1,14 @@
+# Camera Cadet integration — 2026-12-04
+
+User requirement: Camera Engine v2 is a parallel supplemental operator, not a replacement for CameraManager, existing AutonomousDirector, Program/Preview, capture or recording. Human and automated operators may coexist.
+
+Source: camera-operator-hardening-2026-12-03. Recovered camera engine, adapter, virtual drone planner and original tests selectively ported into a branch based on main-assembly 43c348f5955c9af31c534305b0dc7921ee73216a. No second CameraEngine is instantiated by Reach. The runtime has explicit startup/shutdown including lifespan re-entry, uses existing CameraManager pose writes, and revokes assignment on manual commands even when the value is unchanged. Existing switcher and recording paths remain authoritative. Native Rust yaw/pitch are converted at the operator boundary based on native_frame.rs source; rendered framing remains unverified.
+
+## Mounted first gate
+- Disabled by default; set PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL=1 only for explicit virtual rehearsal after build verification. Existing Rust renderer must be connected separately.
+- Owner-only GET /api/camera-cadet/status, POST /api/camera-cadet/assign/{source_id} (scene_id, mark_id, optional framing, pan_style, visible_zoom), POST /api/camera-cadet/release/{source_id}.
+- Assign an existing public native Rust camera and an authored blocking mark in the loaded metre-calibrated stage. No automated Program cuts, capture start or stop, participant tracking, or aerial/ground movement. Camera assignment does not grant recording consent. No inferred exposure; the runtime treats all output as potentially visible. Scene replacement, private source, manual pose command or disconnected renderer releases ownership. Bounded tick rate with existing bridge backlog check.
+- Ground/aerial geometry planner is ported but not wired to movement. Real performer observation, calibrated scene/render mapping, permissions, shared spatial policy, projected composition, operator UI, footage and Windows/offline acceptance remain required.
+
+## Verification state
+Branch gate attempts 47490434208 and 47490887736 report failure with no executable steps shown; first job log retrieval returned BlobNotFound. Local GitHub checkout fails DNS. These are not passing tests or evidence of a specific code failure. New canonical and runtime tests and a compileall workflow are committed. Do not label the whole system fully installed or enable production use before actual compile, focused tests, rendered frames and 30-minute manual/parallel acceptance. No Rust binary was changed.
```

### 30f89c473ee594e6a2f4806d5bd8535c32e59935

Integrate parallel Camera Cadet into Main Assembly

Integrate supplemental Camera Cadet and native rehearsal runtime

```diff
@@ -0,0 +1,24 @@
+name: Camera Cadet integration gate
+on:
+  push:
+    branches: [camera-cadet-integration-2026-12-04, main-assembly]
+permissions:
+  contents: read
+jobs:
+  parallel-camera:
+    runs-on: ubuntu-latest
+    steps:
+      - uses: actions/checkout@v4
+      - uses: actions/setup-python@v5
+        with:
+          python-version: '3.11'
+      - name: Compile application and camera sources
+        run: python -m compileall -q main.py modules runtime tests/test_camera_cadet_runtime.py tests/test_camera_cadet_canonical_manager.py tests/test_autonomous_camera_operator_hardening.py tests/test_drone_planning.py
+      - name: Install focused runtime dependencies
+        run: python -m pip install fastapi pydantic PyJWT
+      - name: Recovered engine, geometry and canonical authority
+        run: |
+          python -m unittest discover -s tests -p 'test_autonomous_camera_operator_hardening.py' -v
+          python -m unittest discover -s tests -p 'test_drone_planning.py' -v
+          python -m unittest discover -s tests -p 'test_camera_cadet_canonical_manager.py' -v
+          python -m unittest discover -s tests -p 'test_camera_cadet_runtime.py' -v
@@ -0,0 +1,14 @@
+# Camera Cadet integration — 2026-12-04
+
+User requirement: Camera Engine v2 is a parallel supplemental operator, not a replacement for CameraManager, existing AutonomousDirector, Program/Preview, capture or recording. Human and automated operators may coexist.
+
+Source: camera-operator-hardening-2026-12-03. Recovered camera engine, adapter, virtual drone planner and original tests selectively ported into a branch based on main-assembly 43c348f5955c9af31c534305b0dc7921ee73216a. No second CameraEngine is instantiated by Reach. The runtime has explicit startup/shutdown including lifespan re-entry, uses existing CameraManager pose writes, and revokes assignment on manual commands even when the value is unchanged. Existing switcher and recording paths remain authoritative. Native Rust yaw/pitch are converted at the operator boundary based on native_frame.rs source; rendered framing remains unverified.
+
+## Mounted first gate
+- Disabled by default; set PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL=1 only for explicit virtual rehearsal after build verification. Existing Rust renderer must be connected separately.
+- Owner-only GET /api/camera-cadet/status, POST /api/camera-cadet/assign/{source_id} (scene_id, mark_id, optional framing, pan_style, visible_zoom), POST /api/camera-cadet/release/{source_id}.
+- Assign an existing public native Rust camera and an authored blocking mark in the loaded metre-calibrated stage. No automated Program cuts, capture start or stop, participant tracking, or aerial/ground movement. Camera assignment does not grant recording consent. No inferred exposure; the runtime treats all output as potentially visible. Scene replacement, private source, manual pose command or disconnected renderer releases ownership. Bounded tick rate with existing bridge backlog check.
+- Ground/aerial geometry planner is ported but not wired to movement. Real performer observation, calibrated scene/render mapping, permissions, shared spatial policy, projected composition, operator UI, footage and Windows/offline acceptance remain required.
+
+## Verification state
+Branch gate attempts 47490434208 and 47490887736 report failure with no executable steps shown; first job log retrieval returned BlobNotFound. Local GitHub checkout fails DNS. These are not passing tests or evidence of a specific code failure. New canonical and runtime tests and a compileall workflow are committed. Do not label the whole system fully installed or enable production use before actual compile, focused tests, rendered frames and 30-minute manual/parallel acceptance. No Rust binary was changed.
@@ -938,6 +938,9 @@ async def lifespan(application: FastAPI):
         rearmed_camera_pool = getattr(application.state, "camera_pool", None)
         if rearmed_camera_pool is not None:
             rearmed_camera_pool.start()
+        rearmed_cadet = getattr(application.state, "camera_cadet", None)
+        if rearmed_cadet is not None:
+            rearmed_cadet.start()
         application.state._pubcast_lifespan_users = 1
         try:
             yield
@@ -950,6 +953,8 @@ async def lifespan(application: FastAPI):
             await _finish_recordings_at_shutdown(application)
             if rearmed_camera_broadcast is not None:
                 await rearmed_camera_broadcast.stop()
+            if rearmed_cadet is not None:
+                await rearmed_cadet.stop()
             if rearmed_camera_pool is not None:
                 rearmed_camera_pool.close()
             if evo_orchestrator is not None:
@@ -1329,6 +1334,17 @@ def _broadcast_performance(message: dict) -> None:
     except Exception as exc:
         logger.warning("[6a] Rust camera Stage-1 transport unavailable: %s", exc)
 
+    # Supplemental camera operator; an optional subsystem must not prevent the
+    # existing human-operated studio from starting.
+    try:
+        from modules.camera_cadet_runtime import CameraCadetRuntime, create_camera_cadet_router
+        camera_cadet = CameraCadetRuntime(cameras, stage_service, rust_camera_runtime)
+        application.state.camera_cadet = camera_cadet
+        application.include_router(create_camera_cadet_router(camera_cadet))
+        camera_cadet.start()
+    except Exception:
+        logger.exception("Camera Cadet unavailable; canonical cameras and switcher remain active")
+
     from modules.performance.avatar_adapter import AvatarPerformanceAdapter
     avatar_performance_adapter = AvatarPerformanceAdapter()
     application.state.avatar_performance_adapter = avatar_performance_adapter
@@ -2084,6 +2100,9 @@ def logged_set_program(source_id: str, **how) -> bool:
             await pete_enhanced.shutdown_twin_engine_system()
         except Exception:
             logger.debug("e-PETE shutdown failed", exc_info=True)
+    camera_cadet = getattr(application.state, "camera_cadet", None)
+    if camera_cadet is not None:
+        await camera_cadet.stop()
     rust_camera_runtime = getattr(application.state, "rust_camera_runtime", None)
     camera_pool = getattr(application.state, "camera_pool", None)
     if camera_pool is not None:
@@ -0,0 +1,139 @@
+"""Opt-in operator of existing virtual camera sources, not a switcher.
+
+Caller provides live scene data and verified rotation conventions.
+No startup hook: the host must explicitly schedule tick and close it.
+"""
+from __future__ import annotations
+import logging
+import math
+
+logger = logging.getLogger(__name__)
+from .camera_engine import (
+    CameraNode, CameraTransform, Euler, Vec3, OperatorMode,
+    IntentMode, SceneGraph, ShotSpec, CameraRole, MotionConstraint, ShootingStyle,
+)
+
+class AutonomousCameraOperator:
+    def __init__(self, manager, scene: SceneGraph, *, pitch_sign: int, yaw_sign: int = 1, yaw_offset: float = 0.0, pose_writer=None):
+        if pitch_sign not in (-1, 1):
+            raise ValueError("pitch_sign must be explicitly verified")
+        self.manager = manager
+        self.scene = scene
+        if yaw_sign not in (-1, 1) or not math.isfinite(yaw_offset):
+            raise ValueError("invalid yaw convention")
+        self.pitch_sign = pitch_sign
+        self.yaw_sign = yaw_sign
+        self.yaw_offset = yaw_offset
+        self._pose_writer = pose_writer or manager.update_pose
+        self.nodes = {}
+        self._expected = {}
+        self._sources = {}
+
+    @staticmethod
+    def _pose(source):
+        return (tuple(source.position), tuple(source.rotation), source.fov)
+
+    def assign(self, source_id: str, shots: list[ShotSpec], *,
+               mode: OperatorMode = OperatorMode.AI_OPERATOR,
+               shooting_style: ShootingStyle | None = None):
+        source = self.manager.get(source_id)
+        if source is None:
+            raise KeyError(source_id)
+        if source_id in self.nodes:
+            raise ValueError("release existing operator assignment before reassigning")
+        status = self.manager.status(source_id)
+        if status is None or not status.online:
+            raise ValueError("camera must be online")
+        if source.transport.value not in ("virtual", "voxel_3d"):
+            raise ValueError("external camera control requires a dedicated adapter")
+        if mode not in (OperatorMode.AI_OPERATOR, OperatorMode.BOT_OPERATOR,
+                        OperatorMode.SCRIPTED, OperatorMode.AUTONOMOUS_SAFE):
+            raise ValueError("operator mode must be autonomous")
+        if not shots:
+            raise ValueError("explicit shot assignment required")
+        p, r, f = self._pose(source)
+        if len(p) != 3 or len(r) != 3 or not all(math.isfinite(v) for v in (*p, *r, f)) or not 1 <= f <= 179:
+            raise ValueError("invalid canonical camera pose")
+        if any(not isinstance(shot, ShotSpec) for shot in shots):
+            raise TypeError("assignment must contain ShotSpec objects")
+        if len({shot.shot_id for shot in shots}) != len(shots):
+            raise ValueError("duplicate shot IDs")
+        node = CameraNode(source_id, source.name, operator_mode=mode,
+                          intent_mode=IntentMode.HOLD_COMPOSITION,
+                          transform=CameraTransform(Vec3(*p),
+                              Euler(r[0] * self.pitch_sign, (r[1] - self.yaw_offset) * self.yaw_sign, r[2]), f),
+                          motion_constraint=MotionConstraint.STATIONARY_PTZ,
+                          shooting_style=shooting_style or ShootingStyle())
+        node.load_shot_queue(shots)
+        self.nodes[source_id] = node
+        self._expected[source_id] = self._pose(source)
+        self._sources[source_id] = source
+        return node
+
+    def release(self, source_id: str):
+        self.nodes.pop(source_id, None)
+        self._expected.pop(source_id, None)
+        self._sources.pop(source_id, None)
+
+    def close(self):
+        self.nodes.clear()
+        self._expected.clear()
+        self._sources.clear()
+
+    def tick(self, *, unexposed_sources=()):
+        """Synchronously propose poses. Any external pose edit revokes ownership.
+
+        Host must serialize ticks and manual controls on its event loop.
+        Host must explicitly release before manual input, even if pose is unchanged.
+        unexposed_sources must be confirmed absent from Program AND all recording/output paths.
+        Omitted or uncertain exposure is treated as visible; Program is always protected.
+        """
+        frames = {}
+        unexposed_sources = frozenset(unexposed_sources)
+        for source_id, node in list(self.nodes.items()):
+            try:
+                if self.nodes.get(source_id) is not node:
+                    continue
+                source = self.manager.get(source_id)
+                status = self.manager.status(source_id)
+                if (source is None or source is not self._sources[source_id] or
+                        source.transport.value not in ("virtual", "voxel_3d") or
+                        status is None or not status.online or
+                        self._pose(source) != self._expected[source_id]):
+                    self.release(source_id)
+                    continue
+                # Read switching state for each camera, including synchronous callbacks.
+                program = self.manager.get_program_source()
+                preview = self.manager.get_preview_source()
+                if program and program.source_id == source_id:
+                    node.assign_role(CameraRole.PROGRAM)
+                elif preview and preview.source_id == source_id:
+                    node.assign_role(CameraRole.PREVIEW)
+                else:
+                    node.assign_role(CameraRole.STANDBY)
+                frame = node.tick(self.scene, movement_visible=source_id not in unexposed_sources)
+                t = frame.transform
+                expected = (tuple(source.position),
+                            (t.pitch * self.pitch_sign, t.yaw * self.yaw_sign + self.yaw_offset, source.rotation[2]), t.fov)
+                if not all(math.isfinite(v) for v in (*expected[0], *expected[1], expected[2])) or not 1 <= t.fov <= 179:
+                    raise ValueError("invalid operator output")
+                # Recheck before any write: host callbacks may have reclaimed this source.
+                if self.nodes.get(source_id) is not node:
+                    continue
+                if self.manager.get(source_id) is not source or self._pose(source) != self._expected[source_id]:
+                    self.release(source_id)
+                    continue
+                if expected != self._expected[source_id]:
+                    ok = self._pose_writer(source_id, rotation=expected[1], fov=t.fov)
+                    if self.nodes.get(source_id) is not node:
+                        continue
+                    if not ok or self.manager.get(source_id) is not source or self._pose(source) != expected:
+                        self.release(source_id)
+                        continue
+                    self._expected[source_id] = expected
+                frames[source_id] = frame
+            except Exception:
+                if self.nodes.get(source_id) is node:
+                    self.release(source_id)
+                logger.exception("Camera operator released %s after failure", source_id)
+        return frames
@@ -0,0 +1,190 @@
+"""Parallel Camera Cadet runtime: explicit opt-in, authored virtual rehearsal marks only."""
+from __future__ import annotations
+
+import asyncio
+import logging
+import math
+import os
+from typing import Literal
+
+from fastapi import APIRouter, Depends, HTTPException
+from pydantic import BaseModel, ConfigDict, Field
+
+from .autonomous_camera_operator import AutonomousCameraOperator
+from .camera_engine import SceneGraph, SceneObject, Vec3, ShotSpec, TargetSpec, ShootingStyle, PanStyle
+from .route_security import require_role
+
+log = logging.getLogger(__name__)
+
+
+class CadetAssignment(BaseModel):
+    model_config = ConfigDict(extra="forbid")
+    scene_id: str = Field(min_length=1, max_length=128)
+    mark_id: str = Field(min_length=1, max_length=128)
+    framing: Literal["close_up", "medium_shot", "full_shot", "wide_shot"] = "medium_shot"
+    pan_style: Literal["deliberate", "smooth", "whip", "shaky"] = "smooth"
+    visible_zoom: bool = False
+
+
+class CameraCadetRuntime:
+    """Uses the canonical manager, never constructs a second CameraEngine or switcher.
+
+    The first mounted mode is an explicitly assigned stationary virtual rehearsal.
+    Real participant tracking, ground/aerial execution, and automatic exposure
+    decisions require separate authorization and renderer verification.
+    """
+    def __init__(self, cameras, stage, rust, *, enabled=None):
+        self.cameras = cameras
+        self.stage = stage
+        self.rust = rust
+        self.enabled = (os.getenv("PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL") == "1"
+                        if enabled is None else bool(enabled))
+        self._origin = object()
+        self._task = None
+        self._sub = None
+        self._assignments = {}
+        self.operator = AutonomousCameraOperator(
+            cameras, SceneGraph(), pitch_sign=-1, yaw_sign=-1, yaw_offset=180,
+            pose_writer=self._write_pose)
+
+    def _write_pose(self, source_id, **pose):
+        return self.cameras.update_pose(source_id, _origin=self._origin, **pose)
+
+    def _manual_intent(self, source_id, origin):
+        if origin is not self._origin:
+            self.release(source_id)
+
+    def start(self):
+        if self._task is not None and not self._task.done():
+            return
+        if not self.enabled:
+            return
+        if self._sub is None:
+            self._sub = self.cameras.subscribe_pose_intent(self._manual_intent)
+        self._task = asyncio.create_task(self._run())
+
+    async def stop(self):
+        task, self._task = self._task, None
+        if task is not None:
+            task.cancel()
+            await asyncio.gather(task, return_exceptions=True)
+        self.operator.close()
+        self._assignments.clear()
+        self.operator.scene = SceneGraph()
+        if self._sub is not None:
+            self.cameras.unsubscribe_pose_intent(self._sub)
+            self._sub = None
+
+    def release(self, source_id):
+        self.operator.release(source_id)
+        self._assignments.pop(source_id, None)
+
+    def _mark(self, request):
+        manifest = self.stage.scene
+        if manifest is None or manifest.scene_id != request.scene_id:
+            raise ValueError("Load the assigned rehearsal scene first")
+        if manifest.scale_calibration.meters_per_unit != 1.0:
+            raise ValueError("Rehearsal requires metre-calibrated scene coordinates")
+        marks = [m for m in manifest.blocking_marks if m.mark_id == request.mark_id]
+        if len(marks) != 1:
+            raise ValueError("An unambiguous authored blocking mark is required")
+        mark = marks[0]
+        p = tuple(mark.position)
+        if len(p) != 3 or not all(math.isfinite(v) and abs(v) <= 10000 for v in p):
+            raise ValueError("Invalid blocking mark coordinates")
+        return manifest, p
+
+    def assign(self, source_id, request):
+        if not self.enabled or self._task is None or self._task.done():
+            raise RuntimeError("Camera Cadet rehearsal is disabled")
+        if not self.rust.status()["connected"]:
+            raise RuntimeError("Native renderer is not connected")
+        source = self.cameras.get(source_id)
+        if (source is None or source.is_private or source.transport.value != "voxel_3d"
+                or source.endpoint != "rust://" + source_id or not source_id.startswith("rust_cam_")):
+            raise ValueError("Select a public, canonical native Rust camera")
+        if source_id in self._assignments:
+            raise ValueError("Release existing assignment before reassigning")
+        manifest, p = self._mark(request)
+        # The native renderer uses +Z at yaw zero and positive pitch up;
+        # the recovered operator uses -Z at yaw zero and positive pitch down.
+        target = "mark:" + source_id
+        self.operator.scene.register(SceneObject(target, request.mark_id, Vec3(*p), Vec3(.4, .9, .3)))
+        self.operator.assign(source_id, [ShotSpec(target, request.scene_id,
+            targets=[TargetSpec(target, framing_goal=request.framing, maintain_headroom=False)],
+            framing_type=request.framing)], shooting_style=ShootingStyle(
+                pan_style=PanStyle(request.pan_style), visible_zoom=request.visible_zoom))
+        self._assignments[source_id] = (request, manifest, p)
+        return self.status()
+
+    def tick(self):
+        if not self.rust.status()["connected"]:
+            for source_id in tuple(self._assignments):
+                self.release(source_id)
+            return
+        scene = SceneGraph()
+        for source_id, (request, manifest, p) in tuple(self._assignments.items()):
+            try:
+                current, current_p = self._mark(request)
+                source = self.cameras.get(source_id)
+                if (current is not manifest or current_p != p or source is None
+                        or source.is_private):
+                    self.release(source_id)
+                    continue
+                scene.register(SceneObject("mark:" + source_id, request.mark_id,
+                    Vec3(*p), Vec3(.4, .9, .3)))
+            except (TypeError, ValueError, AttributeError):
+                self.release(source_id)
+        self.operator.scene = scene
+        # Existing Rust bridge serializes requests. Do not pile up automatic
+        # pose writes while earlier camera events await that bridge.
+        if getattr(self.rust, "_tasks", None):
+            return
+        self.operator.tick()  # Unknown recording exposure is treated as visible.
+        for source_id in tuple(self._assignments):
+            if source_id not in self.operator.nodes:
+                self.release(source_id)
+
+    async def _run(self):
+        try:
+            while True:
+                try:
+                    if self._assignments:
+                        self.tick()
+                except Exception:
+                    log.exception("Cadet rehearsal suspended")
+                    for source_id in tuple(self._assignments):
+                        self.release(source_id)
+                await asyncio.sleep(.1)
+        finally:
+            self.operator.close()
+            self._assignments.clear()
+
+    def status(self):
+        return {"enabled": self.enabled, "running": self._task is not None and not self._task.done(),
+                "authority": "canonical_camera_manager", "mode": "stationary_ptz_rehearsal",
+                "live_performer_tracking": False, "mobile_execution": False,
+                "assignments": {sid: request.model_dump() for sid, (request, _, _) in self._assignments.items()}}
+
+
+def create_camera_cadet_router(runtime):
+    router = APIRouter(prefix="/api/camera-cadet", tags=["Camera Cadet"])
+    @router.get("/status")
+    async def status(identity=Depends(require_role("owner"))):
+        return runtime.status()
+
+    @router.post("/assign/{source_id}")
+    async def assign(source_id: str, body: CadetAssignment, identity=Depends(require_role("owner"))):
+        try:
+            return runtime.assign(source_id, body)
+        except (ValueError, KeyError) as exc:
+            raise HTTPException(400, str(exc)) from None
+        except RuntimeError as exc:
+            raise HTTPException(409, str(exc)) from None
+
+    @router.post("/release/{source_id}")
+    async def release(source_id: str, identity=Depends(require_role("owner"))):
+        runtime.release(source_id)
+        return runtime.status()
+
+    return router
@@ -0,0 +1,1417 @@
+"""
+modules/camera_engine.py  —  PubCast Unified Camera Engine  v2
+════════════════════════════════════════════════════════════════════════════════
+
+One engine.  Two internal layers.  One registry.  No seam.
+
+Architecture:
+  CameraEngine
+    ├── SceneGraph          world truth — cameras query, never rebuild
+    ├── ShotResolver        translates intent → concrete transform (the smart part)
+    ├── CameraNode          per-camera: role, intent, transform, fallback
+    │     └── TargetTracker smooth interpolation only, no intelligence
+    ├── TickLoop            30fps asyncio background task (starts on boot)
+    └── StudioEventBus      all cross-system communication goes here
+
+Design rules enforced structurally:
+  - A return shot is a VIEW EVENT, not a rebuild event.
+  - Cameras are queries against a known world, not engines of reconstruction.
+  - The tick loop runs; routes serve its last-known state. Nothing computes on request.
+  - Fallback is PROACTIVE: ShotResolver flags degradation before the cut.
+  - EVO subscribes to the bus. EVO never calls engine methods directly.
+
+Coordinate convention:
+  +X right, +Y up, camera at +Z looks toward -Z.
+  Forward vector at yaw=0: (sin(0), 0, -cos(0)) = (0, 0, -1).
+
+Rear View Foresight LLC — Feic Mo Chroí — 2026
+"""
+from __future__ import annotations
+
+import asyncio
+import logging
+import copy
+import math
+import time
+from dataclasses import dataclass, field
+from enum import Enum
+from typing import Any, Callable, Dict, List, Optional, Tuple
+
+logger = logging.getLogger("pubcast.camera")
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Math  (maps 1:1 to glam in Rust)
+# ══════════════════════════════════════════════════════════════════════════════
+
+@dataclass
+class Vec3:
+    x: float = 0.0
+    y: float = 0.0
+    z: float = 0.0
+
+    def __add__(self, o: "Vec3") -> "Vec3":
+        return Vec3(self.x + o.x, self.y + o.y, self.z + o.z)
+
+    def __sub__(self, o: "Vec3") -> "Vec3":
+        return Vec3(self.x - o.x, self.y - o.y, self.z - o.z)
+
+    def __mul__(self, s: float) -> "Vec3":
+        return Vec3(self.x * s, self.y * s, self.z * s)
+
+    def length(self) -> float:
+        return math.sqrt(self.x**2 + self.y**2 + self.z**2)
+
+    def normalized(self) -> "Vec3":
+        l = self.length()
+        return Vec3(self.x / l, self.y / l, self.z / l) if l > 1e-9 else Vec3(0, 0, -1)
+
+    def dot(self, o: "Vec3") -> float:
+        return self.x * o.x + self.y * o.y + self.z * o.z
+
+    def lerp(self, o: "Vec3", t: float) -> "Vec3":
+        t = max(0.0, min(1.0, t))
+        return Vec3(self.x + (o.x - self.x) * t,
+                    self.y + (o.y - self.y) * t,
+                    self.z + (o.z - self.z) * t)
+
+    def to_dict(self) -> dict:
+        return {"x": round(self.x, 4), "y": round(self.y, 4), "z": round(self.z, 4)}
+
+
+@dataclass
+class Euler:
+    pitch: float = 0.0
+    yaw:   float = 0.0
+    roll:  float = 0.0
+
+    def lerp(self, o: "Euler", t: float) -> "Euler":
+        t = max(0.0, min(1.0, t))
+        def _la(a: float, b: float) -> float:
+            d = ((b - a) + 180) % 360 - 180
+            return a + d * t
+        return Euler(_la(self.pitch, o.pitch), _la(self.yaw, o.yaw), _la(self.roll, o.roll))
+
+    def to_dict(self) -> dict:
+        return {"pitch": round(self.pitch, 3),
+                "yaw":   round(self.yaw,   3),
+                "roll":  round(self.roll,  3)}
+
+
+@dataclass
+class CameraTransform:
+    position: Vec3  = field(default_factory=lambda: Vec3(0, 1.7, 5))
+    rotation: Euler = field(default_factory=Euler)
+    fov:      float = 60.0
+
+    def lerp_to(self, o: "CameraTransform", t: float) -> "CameraTransform":
+        t = max(0.0, min(1.0, t))
+        return CameraTransform(
+            self.position.lerp(o.position, t),
+            self.rotation.lerp(o.rotation, t),
+            self.fov + (o.fov - self.fov) * t,
+        )
+
+    @property
+    def yaw(self) -> float:
+        return self.rotation.yaw
+
+    @property
+    def pitch(self) -> float:
+        return self.rotation.pitch
+
+    def to_dict(self) -> dict:
+        return {"position": self.position.to_dict(),
+                "rotation": self.rotation.to_dict(),
+                "fov":      round(self.fov, 2)}
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Scene graph
+# ══════════════════════════════════════════════════════════════════════════════
+
+class ObjectClass(str, Enum):
+    STATIC          = "static"
+    LAZY_UPDATE     = "lazy_update"
+    DYNAMIC         = "dynamic"
+    DESTRUCTIBLE    = "destructible"
+    SAFETY_CRITICAL = "safety_critical"
+
+
+@dataclass
+class SceneObject:
+    object_id:    str
+    name:         str
+    position:     Vec3
+    bounds:       Vec3
+    object_class: ObjectClass = ObjectClass.STATIC
+    is_dirty:     bool = False
+    cue_armed:    bool = False
+    occupied:     bool = False
+    priority:     int  = 5
+
+    def to_dict(self) -> dict:
+        return {"object_id": self.object_id, "name": self.name,
+                "class": self.object_class.value, "position": self.position.to_dict(),
+                "dirty": self.is_dirty, "cue_armed": self.cue_armed,
+                "occupied": self.occupied, "priority": self.priority}
+
+
+@dataclass(frozen=True)
+class TrackPose:
+    """Immutable authored pose on the authoritative performance clock (seconds)."""
+    position: Tuple[float, float, float]
+    rotation: Optional[Tuple[float, float, float]] = None
+
+
+@dataclass(frozen=True)
+class PerformanceTimeline:
+    """Read-only sample interface; host supplies the real animation evaluator.
+
+    sampler must return TrackPose or None outside the authored interval.
+    A path without timing is not a performance timeline.
+    """
+    revision: str
+    sampler: Callable[[float], Optional[TrackPose]]
+
+    def sample(self, seconds: float) -> Optional[TrackPose]:
+        if not math.isfinite(seconds):
+            return None
+        pose = self.sampler(seconds)
+        if pose is None or not isinstance(pose, TrackPose):
+            return None
+        if len(pose.position) != 3 or not all(math.isfinite(v) for v in pose.position):
+            return None
+        if pose.rotation is not None and (len(pose.rotation) != 3 or
+                not all(math.isfinite(v) for v in pose.rotation)):
+            return None
+        return pose
+
+
+class SceneGraph:
+    """
+    The virtual world's source of truth.
+    Cameras QUERY this. They do not UPDATE it.
+    A return shot to the table is a VIEW EVENT, not a table reconstruction.
+    """
+
+    def __init__(self) -> None:
+        self._objects: Dict[str, SceneObject] = {}
+        self._performance_time: Optional[float] = None
+        self._performance_tracks: Dict[str, PerformanceTimeline] = {}
+
+    def set_performance_snapshot(self, seconds: Optional[float],
+                                 tracks: Dict[str, PerformanceTimeline]) -> None:
+        """Host publishes active take time and tracks together each tick.
+
+        Pass None/empty tracks on pause, seek, free roam, or invalid clock.
+        The camera cannot advance the performance clock or change choreography.
+        """
+        if seconds is not None and not math.isfinite(seconds):
+            raise ValueError("performance time must be finite")
+        self._performance_time = seconds
+        self._performance_tracks = dict(tracks) if seconds is not None else {}
+
+    def planned_pose(self, object_id: str, offset_seconds: float = 0.0) -> Optional[TrackPose]:
+        track = self._performance_tracks.get(object_id)
+        if track is None or self._performance_time is None:
+            return None
+        try:
+            return track.sample(self._performance_time + offset_seconds)
+        except Exception:
+            logger.warning("Performance track unavailable for %s", object_id, exc_info=True)
+            return None
+
+    def clear_performance_snapshot(self) -> None:
+        self.set_performance_snapshot(None, {})
+
+    def register(self, obj: SceneObject) -> None:
+        self._objects[obj.object_id] = obj
+
+    def update(self, object_id: str, **kwargs: Any) -> bool:
+        obj = self._objects.get(object_id)
+        if not obj:
+            return False
+        for k, v in kwargs.items():
+            if hasattr(obj, k):
+                setattr(obj, k, v)
+        return True
+
+    def get(self, object_id: str) -> Optional[SceneObject]:
+        return self._objects.get(object_id)
+
+    def all_objects(self) -> List[SceneObject]:
+        return list(self._objects.values())
+
+    def query_frustum(self, transform: CameraTransform,
+                      max_distance: float = 20.0) -> List[SceneObject]:
+        """
+        Objects visible from this transform.
+        Convention: yaw=0 → forward = (0, 0, -1).
+        """
+        visible: List[SceneObject] = []
+        half_fov = math.radians(transform.fov * 0.5) * 1.15
+        yr       = math.radians(transform.yaw)
+        pr       = math.radians(transform.pitch)
+        fw       = Vec3(math.sin(yr) * math.cos(pr), -math.sin(pr),
+                        -math.cos(yr) * math.cos(pr))
+
+        for obj in self._objects.values():
+            to_obj = obj.position - transform.position
+            dist   = to_obj.length()
+            if dist < 0.01 or dist > max_distance:
+                continue
+            dot   = fw.dot(to_obj.normalized())
+            angle = math.acos(max(-1.0, min(1.0, dot)))
+            if angle <= half_fov:
+                visible.append(obj)
+
+        visible.sort(key=lambda o: o.priority)
+        return visible
+
+    def to_dict(self) -> dict:
+        return {oid: obj.to_dict() for oid, obj in self._objects.items()}
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Enumerations
+# ══════════════════════════════════════════════════════════════════════════════
+
+class CameraRole(str, Enum):
+    PROGRAM        = "program"
+    PREVIEW        = "preview"
+    STANDBY        = "standby"
+    ANALYSIS       = "analysis"
+    RECORDING_ONLY = "recording_only"
+
+
+class CameraType(str, Enum):
+    VIRTUAL_SCENE = "virtual_scene"
+    EXTERNAL_FEED = "external_feed"
+
+
+class CameraTransport(str, Enum):
+    VIRTUAL = "virtual"
+    NDI     = "ndi"
+    RTMP    = "rtmp"
+    SRT     = "srt"
+    WEBCAM  = "webcam"
+    FILE    = "file"
+    RTSP    = "rtsp"
+    VOXEL_3D = "voxel_3d"
+
+
+class OperatorMode(str, Enum):
+    MANUAL_HUMAN    = "manual_human"
+    AI_OPERATOR     = "ai_operator"
+    BOT_OPERATOR    = "bot_operator"
+    SCRIPTED        = "scripted"
+    LOCKED_OFF      = "locked_off"
+    AUTONOMOUS_SAFE = "autonomous_safe"
+
+
+class MotionConstraint(str, Enum):
+    UNRESTRICTED = "unrestricted"
+    STATIONARY_PTZ = "stationary_ptz"
+
+
+class PanStyle(str, Enum):
+    DELIBERATE = "deliberate"
+    SMOOTH = "smooth"
+    WHIP = "whip"
+    SHAKY = "shaky"
+
+
+class AcquisitionMode(str, Enum):
+    RAPID = "rapid"
+    STYLED = "styled"
+
+
+@dataclass(frozen=True)
+class ShootingStyle:
+    """Camera defaults; a shot may override these without altering mount restraint."""
+    framing_lock: Optional[str] = None
+    pan_style: PanStyle = PanStyle.SMOOTH
+    acquisition: AcquisitionMode = AcquisitionMode.RAPID
+    visible_zoom: bool = False
+    shake_degrees: float = 0.35
+
+    def __post_init__(self):
+        if self.framing_lock not in (None, "extreme_close_up", "close_up",
+                "medium_close_up", "medium_shot", "full_shot", "wide_shot"):
+            raise ValueError("unsupported framing lock")
+        if not isinstance(self.visible_zoom, bool):
+            raise ValueError("visible_zoom must be boolean")
+        if not math.isfinite(self.shake_degrees) or not 0 <= self.shake_degrees <= 2:
+            raise ValueError("shake_degrees must be between 0 and 2")
+        object.__setattr__(self, "pan_style", PanStyle(self.pan_style))
+        object.__setattr__(self, "acquisition", AcquisitionMode(self.acquisition))
+
+    def to_dict(self) -> dict:
+        return {"framing_lock": self.framing_lock, "pan_style": self.pan_style.value,
+                "acquisition": self.acquisition.value, "visible_zoom": self.visible_zoom,
+                "shake_degrees": self.shake_degrees}
+
+
+class IntentMode(str, Enum):
+    FOLLOW_SUBJECT    = "follow_subject"
+    HOLD_COMPOSITION  = "hold_composition"
+    WATCH_CUE_OBJECT  = "watch_cue_object"
+    PREPARE_NEXT_SHOT = "prepare_next_shot"
+    HOLD_WIDE         = "hold_wide"
+    REACTION_COVERAGE = "reaction_coverage"
+
+
+class FollowBehavior(str, Enum):
+    LOCKED      = "locked"
+    SOFT_FOLLOW = "soft_follow"
+    ANTICIPATE  = "anticipate"
+    DRIFT       = "drift"
+
+
+class TrackingMode(str, Enum):
+    AUTO = "auto"
+    REACTIVE = "reactive"
+    PREDICTIVE = "predictive"
+    CHOREOGRAPHED = "choreographed"
+
+
+class ShotStatus(str, Enum):
+    QUEUED     = "queued"
+    PREHEATING = "preheating"
+    READY      = "ready"
+    LIVE       = "live"
+    COMPLETED  = "completed"
+    BLOCKED    = "blocked"
+    FALLBACK   = "fallback"
+
+
+_FALLBACK_ORDER = ["none", "preserve_intent", "simplified_continuation",
+                   "coverage_preservation", "neutral_hold"]
+
+
+class FallbackLevel(str, Enum):
+    NONE                    = "none"
+    PRESERVE_INTENT         = "preserve_intent"
+    SIMPLIFIED_CONTINUATION = "simplified_continuation"
+    COVERAGE_PRESERVATION   = "coverage_preservation"
+    NEUTRAL_HOLD            = "neutral_hold"
+
+    def worse_than(self, other: "FallbackLevel") -> bool:
+        return _FALLBACK_ORDER.index(self.value) > _FALLBACK_ORDER.index(other.value)
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Shot spec & queue
+# ══════════════════════════════════════════════════════════════════════════════
+
+@dataclass
+class TargetSpec:
+    target_id:         str
+    framing_goal:      str            = "medium_shot"
+    follow_behavior:   FollowBehavior = FollowBehavior.SOFT_FOLLOW
+    maintain_headroom: bool           = True
+    preserve_eyeline:  bool           = True
+    priority:          int            = 1
+    dead_zone_degrees: float          = 0.75
+    anticipation_seconds: float       = 0.35
+    tracking_mode:     TrackingMode   = TrackingMode.AUTO
+    track_tolerance_m: float          = 0.10
+
+
+@dataclass
+class ShotSpec:
+    shot_id:           str
+    scene_id:          str
+    priority:          int              = 10
+    targets:           List[TargetSpec] = field(default_factory=list)
+    framing_type:      str              = "medium_shot"
+    fov_override:      Optional[float]  = None
+    cue_conditions:    List[str]        = field(default_factory=list)
+    fallback_shot_ids: List[str]        = field(default_factory=list)
+    status:            ShotStatus       = ShotStatus.QUEUED
+    shooting_style:    Optional[ShootingStyle] = None
+
+
+class ShotQueue:
+    def __init__(self) -> None:
+        self._shots: List[ShotSpec] = []
+
+    def load(self, shots: List[ShotSpec]) -> None:
+        self._shots = sorted(copy.deepcopy(shots), key=lambda s: s.priority)
+
+    def current(self) -> Optional[ShotSpec]:
+        for s in self._shots:
+            if s.status in (ShotStatus.QUEUED, ShotStatus.PREHEATING,
+                            ShotStatus.READY, ShotStatus.LIVE):
+                return s
+        return None
+
+    def peek_next(self) -> Optional[ShotSpec]:
+        found = False
+        for s in self._shots:
+            if found and s.status == ShotStatus.QUEUED:
+                return s
+            if s.status in (ShotStatus.LIVE, ShotStatus.PREHEATING, ShotStatus.READY):
+                found = True
+        return None
+
+    def clear(self) -> None:
+        self._shots.clear()
+
+    def __len__(self) -> int:
+        return len(self._shots)
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Shot evaluation
+# ══════════════════════════════════════════════════════════════════════════════
+
+@dataclass
+class ShotEvaluation:
+    composition_score: float = 1.0
+    visibility_score:  float = 1.0
+    continuity_score:  float = 1.0
+    stability_score:   float = 1.0
+    overall:           float = 1.0
+    quality:           str   = "excellent"
+    notes:             List[str] = field(default_factory=list)
+
+    def compute(self) -> None:
+        self.overall = (self.composition_score * 0.35 +
+                        self.visibility_score  * 0.35 +
+                        self.continuity_score  * 0.15 +
+                        self.stability_score   * 0.15)
+        if   self.overall >= 0.85: self.quality = "excellent"
+        elif self.overall >= 0.70: self.quality = "good"
+        elif self.overall >= 0.50: self.quality = "acceptable"
+        elif self.overall >= 0.30: self.quality = "degraded"
+        else:                      self.quality = "unusable"
+
+    def to_dict(self) -> dict:
+        return {"composition": round(self.composition_score, 3),
+                "visibility":  round(self.visibility_score,  3),
+                "continuity":  round(self.continuity_score,  3),
+                "stability":   round(self.stability_score,   3),
+                "overall":     round(self.overall,           3),
+                "quality":     self.quality,
+                "notes":       self.notes}
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Shot resolver  —  THE intelligence layer
+# Cameras are not smart. The resolver is smart.
+# ══════════════════════════════════════════════════════════════════════════════
+
+class ShotResolver:
+    """
+    Given a camera's current intent and the scene graph, produce:
+      - A desired CameraTransform to interpolate toward
+      - A ShotEvaluation scoring achievability
+      - A recommended FallbackLevel if the shot is compromised
+
+    This is the correct place for:
+      - Headroom calculation
+      - Anticipation leading
+      - Pre-shot feasibility detection
+      - 180-degree line checking (stub for next sprint)
+
+    Bots and AI operators set intent on the camera.
+    The resolver translates that intent into transform every tick.
+    The camera applies it. Intelligence and motion are decoupled.
+    """
+
+    HEADROOM_OFFSET    = 0.28
+    ANTICIPATION_LEAD  = 0.35
+    RECOVERY_THRESHOLD = 0.82
+
+    def __init__(self) -> None:
+        self._velocity_cache: Dict[str, Vec3] = {}
+        self._last_positions: Dict[str, Vec3] = {}
+
+    def reset_tracking(self) -> None:
+        self._velocity_cache.clear()
+        self._last_positions.clear()
+
+    def resolve(
+        self,
+        current: CameraTransform,
+        target:  Optional[TargetSpec],
+        intent:  IntentMode,
+        scene:   SceneGraph,
+        dt:      float,
+        fov_override: Optional[float] = None,
+    ) -> Tuple[CameraTransform, ShotEvaluation, FallbackLevel]:
+        eval_    = ShotEvaluation()
+        fallback = FallbackLevel.NONE
+
+        if intent in (IntentMode.HOLD_COMPOSITION, IntentMode.HOLD_WIDE):
+            eval_.compute()
+            return current, eval_, fallback
+        if target is None:
+            eval_.visibility_score = 0.0
+            eval_.composition_score = 0.0
+            eval_.notes.append("no_target_assigned")
+            eval_.compute()
+            return current, eval_, FallbackLevel.PRESERVE_INTENT
+
+        obj = scene.get(target.target_id)
+        if obj is None:
+            eval_.visibility_score = 0.0
+            eval_.composition_score = 0.0
+            eval_.notes.append("target_not_in_scene")
+            eval_.compute()
+            return current, eval_, FallbackLevel.PRESERVE_INTENT
+
+        # Target position with headroom
+        look_at = Vec3(
+            obj.position.x,
+            obj.position.y + (self.HEADROOM_OFFSET if target.maintain_headroom else 0.0),
+            obj.position.z,
+        )
+
+        # Velocity estimate for anticipation
+        last = self._last_positions.get(target.target_id)
+        vel  = self._velocity_cache.get(target.target_id, Vec3())
+        if last is not None and dt > 0:
+            raw = (obj.position - last) * (1.0 / dt)
+            vel = vel.lerp(raw, 0.25)
+        self._velocity_cache[target.target_id] = vel
+        self._last_positions[target.target_id] = Vec3(
+            obj.position.x, obj.position.y, obj.position.z)
+
+        mode = TrackingMode(target.tracking_mode)
+        lead = max(0.0, min(1.0, target.anticipation_seconds))
+        planned_now = planned_next = None
+        if mode in (TrackingMode.AUTO, TrackingMode.CHOREOGRAPHED):
+            planned_now = scene.planned_pose(target.target_id)
+            planned_next = scene.planned_pose(target.target_id, lead)
+        # Verify the authored track still matches observed world truth. Never aim at
+        # stale choreography after an interruption or performer deviation.
+        tolerance = max(0.0, min(1.0, target.track_tolerance_m))
+        if (planned_now is not None and planned_next is not None and
+                (Vec3(*planned_now.position) - obj.position).length() <= tolerance):
+            look_at = look_at + (Vec3(*planned_next.position) - Vec3(*planned_now.position))
+            eval_.notes.append("tracking:choreographed")
+        elif mode == TrackingMode.PREDICTIVE or (mode in (TrackingMode.AUTO, TrackingMode.CHOREOGRAPHED)
+                and target.follow_behavior == FollowBehavior.ANTICIPATE):
+            # Bound extrapolation to avoid chasing mocap spikes or teleports.
+            offset = vel * lead
+            if offset.length() > 1.5:
+                offset = offset.normalized() * 1.5
+            look_at = look_at + offset
+            eval_.notes.append("tracking:predictive")
+        else:
+            eval_.notes.append("tracking:reactive")
+        if mode == TrackingMode.CHOREOGRAPHED and "tracking:choreographed" not in eval_.notes:
+            eval_.notes.append("authored_track_unavailable_or_diverged")
+
+        # Desired yaw and pitch
+        dx   = look_at.x - current.position.x
+        dy   = look_at.y - current.position.y
+        dz   = look_at.z - current.position.z
+        dist = math.sqrt(dx**2 + dy**2 + dz**2)
+
+        horiz = math.hypot(dx, dz)
+        # Overhead/underneath: preserve heading when yaw is undefined.
+        if dist < 0.01:
+            eval_.visibility_score = 0.0
+            eval_.composition_score = 0.0
+            eval_.notes.append("target_at_camera")
+            eval_.compute()
+            return current, eval_, FallbackLevel.PRESERVE_INTENT
+        desired_yaw = math.degrees(math.atan2(dx, -dz)) if horiz > 1e-6 else current.yaw
+        desired_pitch = -math.degrees(math.atan2(dy, horiz))
+
+        # Conservative lens-only framing: preserve the operator's mount position.
+        fractions = {"extreme_close_up": 0.28, "close_up": 0.50,
+                     "medium_close_up": 0.75, "medium_shot": 1.0,
+                     "full_shot": 1.5, "wide_shot": 2.2, "wide": 2.2}
+        fraction = fractions.get(target.framing_goal.lower())
+        fov = current.fov
+        if fraction is not None and dist > 0.01:
+            extent = max(abs(obj.bounds.y), abs(obj.bounds.x), 0.05)
+            fov = max(12.0, min(100.0, math.degrees(2 * math.atan2(extent * fraction, dist))))
+        if fov_override is not None and math.isfinite(fov_override) and 1 <= fov_override <= 179:
+            fov = fov_override
+        # Small performer movements should not make a camera hunt constantly.
+        dead_zone = max(0.0, min(5.0, target.dead_zone_degrees))
+        yaw_delta = abs((desired_yaw - current.yaw + 180) % 360 - 180)
+        if yaw_delta <= dead_zone:
+            desired_yaw = current.yaw
+        if abs(desired_pitch - current.pitch) <= dead_zone:
+            desired_pitch = current.pitch
+        if abs(fov - current.fov) < 0.5:
+            fov = current.fov
+        desired_tf = CameraTransform(
+            position=current.position,
+            rotation=Euler(pitch=desired_pitch, yaw=desired_yaw, roll=current.rotation.roll),
+            fov=fov,
+        )
+
+        # Evaluation
+        yaw_err = abs(((desired_yaw - current.yaw) + 180) % 360 - 180)
+        pitch_err = abs(desired_pitch - current.pitch)
+        angular_err = math.hypot(yaw_err, pitch_err)
+        eval_.visibility_score  = (1.0 if dist < 10.0
+                                   else max(0.0, 1.0 - (dist - 10.0) / 8.0))
+        eval_.composition_score = max(0.0, 1.0 - angular_err / 45.0)
+        eval_.continuity_score  = 1.0
+        eval_.stability_score   = 0.8 if target.follow_behavior == FollowBehavior.DRIFT else 1.0
+        eval_.compute()
+
+        if   eval_.quality == "unusable": fallback = FallbackLevel.COVERAGE_PRESERVATION
+        elif eval_.quality == "degraded": fallback = FallbackLevel.PRESERVE_INTENT
+
+        return desired_tf, eval_, fallback
+
+    def can_recover(self, confidence: float) -> bool:
+        return confidence >= self.RECOVERY_THRESHOLD
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Target tracker  —  smooth interpolation only, no intelligence
+# ══════════════════════════════════════════════════════════════════════════════
+
+class TargetTracker:
+    _SPEEDS: Dict[str, float] = {
+        "locked":      0.25,
+        "soft_follow": 0.055,
+        "anticipate":  0.07,
+        "drift":       0.018,
+    }
+
+    def step(self, current: CameraTransform, desired: CameraTransform,
+             behavior: FollowBehavior, dt: float = 1.0 / 30.0) -> CameraTransform:
+        speed = self._SPEEDS.get(behavior.value, 0.055)
+        alpha = 1.0 - (1.0 - speed) ** (max(0.0, min(dt, 0.1)) * 30.0)
+        return current.lerp_to(desired, alpha)
+
+    def styled_step(self, current: CameraTransform, desired: CameraTransform,
+                    style: ShootingStyle, dt: float, *, rapid: bool = False) -> CameraTransform:
+        dt = max(0.0, min(dt, 0.1))
+        # Exponential approach plus a speed cap; same time base for both axes and lens.
+        # Rapid acquisition is for explicitly unexposed virtual cameras only.
+        tau, angular_rate, zoom_rate = {
+            PanStyle.DELIBERATE: (1.1, 22.0, 9.0),
+            PanStyle.SMOOTH: (0.38, 75.0, 35.0),
+            PanStyle.WHIP: (0.08, 500.0, 60.0),
+            PanStyle.SHAKY: (0.30, 100.0, 35.0),
+        }[style.pan_style]
+        if rapid:
+            tau, angular_rate, zoom_rate = 0.035, 900.0, 900.0
+        alpha = -math.expm1(-dt / tau)
+        def delta(a, b):
+            return (b-a+180) % 360 - 180
+        # Share progress across pan, tilt and lens for choreographed moves.
+        # Independent speed limits must not let one axis finish substantially early.
+        if not rapid and style.pan_style in (PanStyle.DELIBERATE, PanStyle.SMOOTH):
+            for distance, rate in (
+                (abs(delta(current.pitch, desired.pitch)), angular_rate),
+                (abs(delta(current.yaw, desired.yaw)), angular_rate),
+                (abs(delta(current.rotation.roll, desired.rotation.roll)), angular_rate),
+                (abs(desired.fov-current.fov), zoom_rate),
+            ):
+                if distance > 1e-9:
+                    alpha = min(alpha, rate*dt/distance)
+        def step(a, b, rate, angular=False):
+            change = delta(a, b) if angular else b-a
+            return a + max(-rate*dt, min(rate*dt, change*alpha))
+        return CameraTransform(current.position.lerp(desired.position, alpha),
+            Euler(step(current.pitch, desired.pitch, angular_rate, True),
+                  step(current.yaw, desired.yaw, angular_rate, True),
+                  step(current.rotation.roll, desired.rotation.roll, angular_rate, True)),
+            step(current.fov, desired.fov, zoom_rate))
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Camera frame  —  one tick of output
+# ══════════════════════════════════════════════════════════════════════════════
+
+@dataclass
+class CameraFrame:
+    camera_id:       str
+    role:            CameraRole
+    transform:       CameraTransform
+    visible_objects: List[str]
+    cue_flags:       List[str]
+    evaluation:      ShotEvaluation
+    fallback_level:  FallbackLevel
+    intent_mode:     IntentMode
+    operator_mode:   OperatorMode
+    parallax:        dict
+    timestamp:       float = field(default_factory=time.time)
+    shooting_style:  Optional[ShootingStyle] = None
+    movement_visible: bool = True
+
+    def to_dict(self) -> dict:
+        return {
+            "shooting_style": self.shooting_style.to_dict() if self.shooting_style else None,
+            "movement_visible": self.movement_visible,
+            "camera_id":       self.camera_id,
+            "role":            self.role.value,
+            "transform":       self.transform.to_dict(),
+            "visible_objects": self.visible_objects,
+            "cue_flags":       self.cue_flags,
+            "evaluation":      self.evaluation.to_dict(),
+            "fallback_level":  self.fallback_level.value,
+            "intent_mode":     self.intent_mode.value,
+            "operator_mode":   self.operator_mode.value,
+            "parallax":        self.parallax,
+            "timestamp":       round(self.timestamp, 3),
+        }
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Camera node
+# ══════════════════════════════════════════════════════════════════════════════
+
+class CameraNode:
+    """
+    One camera in the PubCast studio.
+
+    State lives here. Intelligence lives in ShotResolver.
+    The camera applies the resolver's output through the tracker.
+    """
+
+    COVERAGE_FOV = 68.0
+
+    def __init__(
+        self,
+        camera_id:     str,
+        name:          str,
+        camera_type:   CameraType    = CameraType.VIRTUAL_SCENE,
+        role:          CameraRole    = CameraRole.STANDBY,
+        operator_mode: OperatorMode  = OperatorMode.AUTONOMOUS_SAFE,
+        intent_mode:   IntentMode    = IntentMode.HOLD_WIDE,
+        transform:     Optional[CameraTransform] = None,
+        transport:     CameraTransport = CameraTransport.VIRTUAL,
+        endpoint:      str           = "",
+        *, motion_constraint: MotionConstraint = MotionConstraint.UNRESTRICTED,
+        shooting_style: Optional[ShootingStyle] = None,
+    ) -> None:
+        self.camera_id     = camera_id
+        self.name          = name
+        self.camera_type   = camera_type
+        self.role          = role
+        self.operator_mode = operator_mode
+        self.intent_mode   = intent_mode
+        self.transport     = transport
+        self.endpoint      = endpoint
+
+        self.transform:    CameraTransform = transform or CameraTransform()
+        self.set_motion_constraint(motion_constraint)
+        self.shooting_style = shooting_style
+        self._shake_phase = 0.0
+        self._coverage_tf: CameraTransform = CameraTransform(
+            Vec3(0, 2.2, 5.5), Euler(pitch=-5), self.COVERAGE_FOV)
+
+        self.shot_queue:  ShotQueue       = ShotQueue()
+        self.targets:     List[TargetSpec] = []
+        self.fallback:    FallbackLevel    = FallbackLevel.NONE
+
+        self._resolver:  ShotResolver   = ShotResolver()
+        self._tracker:   TargetTracker  = TargetTracker()
+        self._last_tick: float          = time.monotonic()
+        self._eval:      ShotEvaluation = ShotEvaluation()
+        self._visible:   List[str]      = []
+        self._cue_flags: List[str]      = []
+        self._online:    bool           = True
+
+    def assign_role(self, role: CameraRole) -> None:
+        self.role = role
+
+    def set_motion_constraint(self, constraint: MotionConstraint) -> None:
+        """Explicitly set/re-anchor a mount restraint at the current pose.
+
+        Only a director/host command should call this, never a shot or fallback.
+        """
+        self.motion_constraint = MotionConstraint(constraint)
+        p = self.transform.position
+        self._mount_position = (p.x, p.y, p.z)
+        self._mount_roll = self.transform.rotation.roll
+
+    def _constrain_transform(self, transform: CameraTransform) -> CameraTransform:
+        if self.motion_constraint != MotionConstraint.STATIONARY_PTZ:
+            return transform
+        return CameraTransform(Vec3(*self._mount_position),
+            Euler(transform.pitch, transform.yaw, self._mount_roll), transform.fov)
+
+    def set_shooting_style(self, style: ShootingStyle) -> None:
+        self.shooting_style = style
+        self._shake_phase = 0.0
+
+    def set_operator_mode(self, mode: OperatorMode) -> None:
+        self.operator_mode = mode
+        self._resolver.reset_tracking()
+        self._last_tick = time.monotonic()
+        self.fallback = FallbackLevel.NONE
+
+    def can_operate(self) -> bool:
+        return (self.camera_type == CameraType.VIRTUAL_SCENE and
+                self.operator_mode not in (OperatorMode.MANUAL_HUMAN, OperatorMode.LOCKED_OFF))
+
+    def set_target(self, object_id: Optional[str],
+                   behavior: FollowBehavior = FollowBehavior.SOFT_FOLLOW,
+                   framing: str = "medium_shot") -> None:
+        self._resolver.reset_tracking()
+        if object_id is None:
+            self.targets = []
+            self.intent_mode = IntentMode.HOLD_COMPOSITION
+            return
+        self.targets    = [TargetSpec(object_id, framing, behavior)]
+        self.intent_mode = IntentMode.FOLLOW_SUBJECT
+
+    def load_shot_queue(self, shots: List[ShotSpec]) -> None:
+        self.shot_queue.load(shots)
+        self._resolver.reset_tracking()
+        self.targets = []
+        self.intent_mode = IntentMode.HOLD_COMPOSITION
+        self.fallback = FallbackLevel.NONE
+
+    def prepare_next_shot(self) -> None:
+        shot = self.shot_queue.current()
+        if shot and shot.status == ShotStatus.QUEUED:
+            shot.status = ShotStatus.PREHEATING
+            self._resolver.reset_tracking()
+            self.targets = copy.deepcopy(shot.targets)
+            self.intent_mode = (IntentMode.PREPARE_NEXT_SHOT if self.targets
+                                else IntentMode.HOLD_COMPOSITION)
+            if self.targets and shot.framing_type != "medium_shot":
+                self.targets[0].framing_goal = shot.framing_type
+
+    def mark_shot_ready(self) -> None:
+        shot = self.shot_queue.current()
+        if shot and shot.status == ShotStatus.PREHEATING:
+            shot.status = ShotStatus.READY
+
+    def go_live(self) -> None:
+        shot = self.shot_queue.current()
+        if shot and shot.status == ShotStatus.READY:
+            shot.status = ShotStatus.LIVE
+
+    def complete_shot(self) -> None:
+        shot = self.shot_queue.current()
+        if shot and shot.status == ShotStatus.LIVE:
+            shot.status = ShotStatus.COMPLETED
+            self.targets = []
+            self.intent_mode = IntentMode.HOLD_COMPOSITION
+            self._resolver.reset_tracking()
+
+    # ── Tick — called by TickLoop at 30fps ────────────────────────────────────
+
+    def tick(self, scene: SceneGraph, *, movement_visible: bool = True) -> CameraFrame:
+        now = time.monotonic()
+        dt  = max(0.0, min(now - self._last_tick, 0.1))
+        self._last_tick = now
+
+        # Program/recording-only are always protected. Unknown recording exposure is visible.
+        movement_visible = movement_visible or self.role in (CameraRole.PROGRAM, CameraRole.RECORDING_ONLY)
+        style = self.shooting_style
+        output_transform = self.transform
+        if self.can_operate():
+            self.transform = self._constrain_transform(self.transform)
+            self.prepare_next_shot()
+            primary = self.targets[0] if self.targets else None
+            shot = self.shot_queue.current()
+            style = shot.shooting_style if shot and shot.shooting_style is not None else self.shooting_style
+            if primary and style and style.framing_lock:
+                primary = copy.copy(primary)
+                primary.framing_goal = style.framing_lock
+            desired, self._eval, recommended = self._resolver.resolve(
+                self.transform, primary, self.intent_mode, scene, dt,
+                shot.fov_override if shot and not (style and style.framing_lock) else None)
+            self._update_fallback(recommended)
+            behavior = primary.follow_behavior if primary else FollowBehavior.SOFT_FOLLOW
+            # Missing targets never cause an unplanned dolly move. Keep original intent.
+            if self.fallback != FallbackLevel.NONE:
+                desired = copy.deepcopy(desired)
+                desired.fov = max(desired.fov, self.COVERAGE_FOV)
+            desired = self._constrain_transform(desired)
+            requested_fov = desired.fov
+            rapid = bool(style and not movement_visible and style.acquisition == AcquisitionMode.RAPID
+                         and (shot is None or shot.status in (ShotStatus.QUEUED, ShotStatus.PREHEATING)))
+            if style and movement_visible and not style.visible_zoom:
+                desired = copy.deepcopy(desired)
+                if abs(requested_fov - self.transform.fov) > 2.0:
+                    self._eval.notes.append("visible_zoom_disabled_reframe_off_air")
+                desired.fov = self.transform.fov
+            if style:
+                self.transform = self._constrain_transform(
+                    self._tracker.styled_step(self.transform, desired, style, dt, rapid=rapid))
+            else:
+                self.transform = self._constrain_transform(
+                    self._tracker.step(self.transform, desired, behavior, dt))
+            yaw_error = abs((desired.yaw - self.transform.yaw + 180) % 360 - 180)
+            if (self.fallback == FallbackLevel.NONE and self._eval.overall >= 0.85
+                    and yaw_error <= 2.0 and abs(desired.pitch - self.transform.pitch) <= 2.0
+                    and abs(requested_fov - self.transform.fov) <= 2.0):
+                self.mark_shot_ready()
+            elif shot and shot.status == ShotStatus.READY:
+                shot.status = ShotStatus.PREHEATING
+            output_transform = self.transform
+            if style and style.pan_style == PanStyle.SHAKY and not rapid:
+                # Bounded deterministic handheld motion, never fed back into the tracker.
+                self._shake_phase = (self._shake_phase + dt) % 1000.0
+                t = self._shake_phase
+                a = style.shake_degrees
+                output_transform = self._constrain_transform(CameraTransform(
+                    copy.deepcopy(self.transform.position),
+                    Euler(self.transform.pitch + a * math.sin(t * 11.0),
+                          self.transform.yaw + a * math.sin(t * 7.0 + 0.7),
+                          self.transform.rotation.roll), self.transform.fov))
+
+        self._visible   = [o.object_id for o in scene.query_frustum(output_transform)]
+        self._cue_flags = [oid for oid in self._visible
+                           if (scene.get(oid) and scene.get(oid).cue_armed)]
+
+        return CameraFrame(
+            camera_id      = self.camera_id,
+            role           = self.role,
+            transform      = CameraTransform(
+                Vec3(output_transform.position.x,
+                     output_transform.position.y,
+                     output_transform.position.z),
+                Euler(output_transform.pitch, output_transform.yaw, output_transform.rotation.roll),
+                output_transform.fov,
+            ),
+            visible_objects = list(self._visible),
+            cue_flags       = list(self._cue_flags),
+            evaluation      = self._eval,
+            fallback_level  = self.fallback,
+            intent_mode     = self.intent_mode,
+            operator_mode   = self.operator_mode,
+            parallax        = self._parallax(output_transform),
+            shooting_style  = style,
+            movement_visible = movement_visible,
+        )
+
+    def _update_fallback(self, recommended: FallbackLevel) -> None:
+        if recommended == FallbackLevel.NONE:
+            if (self.fallback != FallbackLevel.NONE and
+                    self._resolver.can_recover(self._eval.overall)):
+                self.fallback    = FallbackLevel.NONE
+        elif recommended != FallbackLevel.NONE:
+            self.fallback = recommended
+
+    def _parallax(self, transform: Optional[CameraTransform] = None) -> dict:
+        t = transform or self.transform
+        return {
+            "ox":    round(-t.yaw   / 45.0 * 0.2, 4),
+            "oy":    round( t.pitch / 30.0 * 0.1, 4),
+            "scale": round(60.0 / max(t.fov, 20.0), 4),
+            "yaw":   round(t.yaw,   2),
+            "pitch": round(t.pitch, 2),
+            "fov":   round(t.fov,   2),
+        }
+
+    @property
+    def location(self) -> str:
+        if self.camera_type == CameraType.VIRTUAL_SCENE:
+            return "studio"
+        proto = self.endpoint.split("://")[0].lower() if "://" in self.endpoint else ""
+        return "studio" if proto in ("ndi", "virtual") else "remote"
+
+    @property
+    def source_id(self) -> str:
+        """Legacy alias used by older recording/camera callers."""
+        return self.camera_id
+
+    def is_online(self) -> bool:
+        return self._online
+
+    def to_dict(self) -> dict:
+        shot = self.shot_queue.current()
+        return {
+            "camera_id":    self.camera_id,
+            "name":         self.name,
+            "type":         self.camera_type.value,
+            "role":         self.role.value,
+            "operator":     self.operator_mode.value,
+            "intent":       self.intent_mode.value,
+            "motion_constraint": self.motion_constraint.value,
+            "shooting_style": self.shooting_style.to_dict() if self.shooting_style else None,
+            "fallback":     self.fallback.value,
+            "online":       self._online,
+            "current_shot": shot.shot_id if shot else None,
+            "shot_count":   len(self.shot_queue),
+            "targets":      [t.target_id for t in self.targets],
+            "evaluation":   self._eval.to_dict(),
+            "transform":    self.transform.to_dict(),
+            "parallax":     self._parallax(),
+            "transport":    self.transport.value,
+            "endpoint":     self.endpoint,
+        }
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Studio event bus
+# ══════════════════════════════════════════════════════════════════════════════
+
+@dataclass
+class StudioEvent:
+    event_type:  str
+    timestamp:   float = field(default_factory=time.time)
+    scene_id:    Optional[str] = None
+    take_number: Optional[int] = None
+    camera_id:   Optional[str] = None
+    payload:     Dict[str, Any] = field(default_factory=dict)
+
+
+class StudioEventBus:
+    """
+    Async pub/sub. All inter-system communication goes here.
+    No module calls another module's methods directly at runtime.
+    """
+
+    def __init__(self) -> None:
+        self._subs: Dict[str, List[Callable]] = {}
+
+    def subscribe(self, event_type: str, handler: Callable) -> None:
+        self._subs.setdefault(event_type, []).append(handler)
+
+    def subscribe_all(self, handler: Callable) -> None:
+        self.subscribe("*", handler)
+
+    async def publish(self, event: StudioEvent) -> None:
+        handlers = self._subs.get(event.event_type, []) + self._subs.get("*", [])
+        for h in handlers:
+            try:
+                r = h(event)
+                if asyncio.iscoroutine(r):
+                    await r
+            except Exception as exc:
+                logger.error("Bus handler error (%s): %s", event.event_type, exc)
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Tick loop  —  30fps heartbeat.  Starts on boot.  Routes read its output.
+# ══════════════════════════════════════════════════════════════════════════════
+
+class TickLoop:
+    """
+    asyncio background task at 30fps.
+    Calls tick() on every camera. Writes to shared frame buffer.
+    Routes and WebSocket handlers read from that buffer.
+    Nothing computes on request. This is the correct architecture.
+    """
+
+    TARGET_FPS = 30.0
+
+    def __init__(self, cameras: Dict[str, CameraNode],
+                 scene: SceneGraph, bus: StudioEventBus) -> None:
+        self._cameras     = cameras
+        self._scene       = scene
+        self._bus         = bus
+        self._running     = False
+        self._task:       Optional[asyncio.Task] = None
+        self._frame_count = 0
+        self._last_frames: Dict[str, CameraFrame] = {}
+        self._publish_task: Optional[asyncio.Task] = None
+
+    async def start(self) -> None:
+        if self._running:
+            return
+        self._running = True
+        self._task    = asyncio.create_task(self._run(), name="camera_tick_loop")
+        logger.info("TickLoop started at %dfps", self.TARGET_FPS)
+
+    async def stop(self) -> None:
+        self._running = False
+        if self._task and not self._task.done():
+            self._task.cancel()
+            try:
+                await self._task
+            except asyncio.CancelledError:
+                pass
+        if self._publish_task is not None:
+            self._publish_task.cancel()
+            try:
+                await self._publish_task
+            except asyncio.CancelledError:
+                pass
+            self._publish_task = None
+        self._task = None
+        logger.info("TickLoop stopped after %d frames", self._frame_count)
+
+    async def _run(self) -> None:
+        interval = 1.0 / self.TARGET_FPS
+        while self._running:
+            t0 = time.perf_counter()
+            self._tick()
+            elapsed = time.perf_counter() - t0
+            await asyncio.sleep(max(0.0, interval - elapsed))
+
+    def _tick(self) -> None:
+        self._frame_count += 1
+        frames: Dict[str, CameraFrame] = {}
+        for cam_id, cam in list(self._cameras.items()):
+            if not cam.is_online():
+                continue
+            try:
+                frames[cam_id] = cam.tick(self._scene)
+            except Exception as exc:
+                logger.error("TickLoop camera %s: %s", cam_id, exc)
+        self._last_frames = frames
+
+        # Publish bus event every 10 frames (3fps for downstream consumers)
+        if (self._frame_count % 10 == 0 and
+                (self._publish_task is None or self._publish_task.done())):
+            pgm_id = next(
+                (cid for cid, c in self._cameras.items()
+                 if c.role == CameraRole.PROGRAM), None)
+            self._publish_task = asyncio.create_task(self._bus.publish(StudioEvent(
+                event_type = "tick:cameras",
+                payload    = {
+                    "frame":   self._frame_count,
+                    "program": pgm_id,
+                    "cameras": {cid: f.parallax for cid, f in frames.items()},
+                },
+            )))
+
+    def last_frame(self, camera_id: str) -> Optional[CameraFrame]:
+        return self._last_frames.get(camera_id)
+
+    def all_frames(self) -> Dict[str, CameraFrame]:
+        return dict(self._last_frames)
+
+    def program_frame(self) -> Optional[CameraFrame]:
+        pgm = next((c for c in self._cameras.values()
+                    if c.role == CameraRole.PROGRAM), None)
+        return self._last_frames.get(pgm.camera_id) if pgm else None
+
+    def parallax_state(self) -> dict:
+        return {cid: f.parallax for cid, f in self._last_frames.items()}
+
+    @property
+    def frame_count(self) -> int:
+        return self._frame_count
+
+    @property
+    def running(self) -> bool:
+        return self._running
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Camera Engine  —  the single public interface
+# ══════════════════════════════════════════════════════════════════════════════
+
+class CameraEngine:
+    """
+    The unified camera system. One engine. One registry. One tick loop.
+    Call await engine.start() after registering all cameras.
+    Call await engine.stop() on shutdown.
+    """
+
+    def __init__(self, scene: Optional[SceneGraph] = None) -> None:
+        self.scene        = scene or SceneGraph()
+        self.bus          = StudioEventBus()
+        self._cameras:    Dict[str, CameraNode] = {}
+        self._program_id: Optional[str]         = None
+        self._preview_id: Optional[str]         = None
+        self.tick_loop    = TickLoop(self._cameras, self.scene, self.bus)
+
+    async def start(self) -> None:
+        await self.tick_loop.start()
+
+    async def stop(self) -> None:
+        await self.tick_loop.stop()
+
+    def register(self, camera: CameraNode) -> None:
+        if camera.camera_id in self._cameras:
+            self.deregister(camera.camera_id)
+        self._cameras[camera.camera_id] = camera
+
+    def deregister(self, camera_id: str) -> None:
+        self._cameras.pop(camera_id, None)
+        self.tick_loop._last_frames.pop(camera_id, None)
+        if self._program_id == camera_id:
+            self._program_id = None
+        if self._preview_id == camera_id:
+            self._preview_id = None
+
+    def get(self, camera_id: str) -> Optional[CameraNode]:
+        return self._cameras.get(camera_id)
+
+    def all_cameras(self) -> List[CameraNode]:
+        return list(self._cameras.values())
+
+    def set_program(self, camera_id: str) -> bool:
+        if camera_id not in self._cameras:
+            return False
+        if self._program_id and self._program_id in self._cameras:
+            self._cameras[self._program_id].assign_role(CameraRole.STANDBY)
+        self._cameras[camera_id].assign_role(CameraRole.PROGRAM)
+        self._program_id = camera_id
+        if self._preview_id == camera_id:
+            self._preview_id = None
+        return True
+
+    def set_preview(self, camera_id: str) -> bool:
+        if camera_id not in self._cameras or camera_id == self._program_id:
+            return False
+        if (self._preview_id and self._preview_id in self._cameras
+                and self._preview_id != camera_id):
+            cam = self._cameras[self._preview_id]
+            if cam.role == CameraRole.PREVIEW:
+                cam.assign_role(CameraRole.STANDBY)
+        self._cameras[camera_id].assign_role(CameraRole.PREVIEW)
+        self._preview_id = camera_id
+        return True
+
+    def take(self) -> bool:
+        if (not self._preview_id or self._preview_id not in self._cameras
+                or not self._cameras[self._preview_id].is_online()
+                or self._preview_id == self._program_id):
+            return False
+        if self._program_id and self._program_id in self._cameras:
+            self._cameras[self._program_id].assign_role(CameraRole.STANDBY)
+            self._cameras[self._program_id].complete_shot()
+        self._cameras[self._preview_id].assign_role(CameraRole.PROGRAM)
+        self._cameras[self._preview_id].go_live()
+        self._program_id = self._preview_id
+        self._preview_id = None
+        return True
+
+    def program_camera(self) -> Optional[CameraNode]:
+        return self._cameras.get(self._program_id) if self._program_id else None
+
+    def preview_camera(self) -> Optional[CameraNode]:
+        return self._cameras.get(self._preview_id) if self._preview_id else None
+
+    def assign_scene(self, scene_id: str, take_number: int,
+                     assignments: Dict[str, List[ShotSpec]]) -> List[str]:
+        assigned: List[str] = []
+        for cam_id, shots in assignments.items():
+            cam = self._cameras.get(cam_id)
+            if cam:
+                cam.load_shot_queue(shots)
+                assigned.append(cam_id)
+        return assigned
+
+    def update_scene_object(self, object_id: str, **kwargs: Any) -> bool:
+        return self.scene.update(object_id, **kwargs)
+
+    def status_dict(self) -> dict:
+        pgm = self.program_camera()
+        pvw = self.preview_camera()
+        return {
+            "program":      pgm.camera_id if pgm else None,
+            "preview":      pvw.camera_id if pvw else None,
+            "tick_count":   self.tick_loop.frame_count,
+            "tick_running": self.tick_loop.running,
+            "cameras":      {cid: cam.to_dict() for cid, cam in self._cameras.items()},
+        }
+
+    # ── Legacy shims ───────────────────────────────────────────────────────────
+    def list_sources(self) -> List[dict]:
+        return [c.to_dict() for c in self._cameras.values()]
+
+    def list_status(self) -> List[dict]:
+        return [{"camera_id": c.camera_id, "online": c.is_online(),
+                 "role": c.role.value, "evaluation": c._eval.to_dict()}
+                for c in self._cameras.values()]
+
+    def get_program_source(self) -> Optional[dict]:
+        c = self.program_camera(); return c.to_dict() if c else None
+
+    def get_preview_source(self) -> Optional[dict]:
+        c = self.preview_camera(); return c.to_dict() if c else None
+
+    def set_program_source(self, camera_id: str) -> bool:
+        return self.set_program(camera_id)
+
+    def set_preview_source(self, camera_id: str) -> bool:
+        return self.set_preview(camera_id)
+
+    def register_source(self, **kwargs: Any) -> None:
+        cam_id = kwargs.get("camera_id") or kwargs.get("source_id", "unknown")
+        pos    = kwargs.get("position", [0.0, 1.7, 5.0])
+        self.register(CameraNode(
+            camera_id   = cam_id,
+            name        = kwargs.get("name", cam_id),
+            camera_type = (CameraType.VIRTUAL_SCENE
+                           if kwargs.get("transport", "virtual") in ("virtual", "voxel_3d")
+                           else CameraType.EXTERNAL_FEED),
+            transport   = CameraTransport(kwargs.get("transport", "virtual")),
+            endpoint    = kwargs.get("endpoint", ""),
+            transform   = CameraTransform(
+                Vec3(pos[0], pos[1], pos[2]), fov=kwargs.get("fov", 60.0)),
+        ))
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Default scene
+# ══════════════════════════════════════════════════════════════════════════════
+
+def _build_default_scene() -> SceneGraph:
+    scene = SceneGraph()
+    scene.register(SceneObject("studio_floor",   "Studio Floor",
+                               Vec3(0,0,0),      Vec3(8,.1,8),   ObjectClass.STATIC))
+    scene.register(SceneObject("broadcast_desk", "Broadcast Desk",
+                               Vec3(0,.8,-1),    Vec3(2,.5,.6),  ObjectClass.LAZY_UPDATE, priority=4))
+    scene.register(SceneObject("back_wall",      "Back Wall",
+                               Vec3(0,2,-4),     Vec3(6,2.5,.2), ObjectClass.STATIC, priority=9))
+    scene.register(SceneObject("slot_pete",      "Pete",
+                               Vec3(-1.8,1.5,.5),Vec3(.4,.9,.3), ObjectClass.DYNAMIC, priority=1))
+    scene.register(SceneObject("slot_host",      "Host",
+                               Vec3(0,1.5,.2),   Vec3(.4,.9,.3), ObjectClass.DYNAMIC, priority=1))
+    scene.register(SceneObject("slot_purfluous", "Sir Purfluous",
+                               Vec3(1.8,1.5,.5), Vec3(.5,.95,.3),ObjectClass.DYNAMIC, priority=1))
+    return scene
+
+
+# ══════════════════════════════════════════════════════════════════════════════
+# Factory
+# ══════════════════════════════════════════════════════════════════════════════
+
+def create_camera_engine() -> CameraEngine:
+    """
+    Build the default PubCast camera engine.
+    Remember: await engine.start() after this.
+    """
+    engine = CameraEngine(scene=_build_default_scene())
+
+    engine.register(CameraNode("wide_shot",    "Wide Shot",
+        CameraType.VIRTUAL_SCENE, CameraRole.PROGRAM, OperatorMode.AI_OPERATOR,
+        IntentMode.HOLD_WIDE,
+        CameraTransform(Vec3(0,2,6),    Euler(-8,0),   72), CameraTransport.VIRTUAL, "virtual://wide_shot"))
+    engine.register(CameraNode("medium_shot",  "Medium Shot",
+        CameraType.VIRTUAL_SCENE, CameraRole.PREVIEW, OperatorMode.AI_OPERATOR,
+        IntentMode.FOLLOW_SUBJECT,
+        CameraTransform(Vec3(1.8,1.6,3.2), Euler(-3,-18), 50), CameraTransport.VIRTUAL, "virtual://medium_shot"))
+    engine.register(CameraNode("close_up",     "Close Up",
+        CameraType.VIRTUAL_SCENE, CameraRole.STANDBY, OperatorMode.AI_OPERATOR,
+        IntentMode.FOLLOW_SUBJECT,
+        CameraTransform(Vec3(.8,1.5,1.8), Euler(-2,-8),  34), CameraTransport.VIRTUAL, "virtual://close_up"))
+    engine.register(CameraNode("overhead",     "Overhead",
+        CameraType.VIRTUAL_SCENE, CameraRole.STANDBY, OperatorMode.AI_OPERATOR,
+        IntentMode.HOLD_COMPOSITION,
+        CameraTransform(Vec3(0,5.5,1),  Euler(75,0),   85), CameraTransport.VIRTUAL, "virtual://overhead"))
+    engine.register(CameraNode("reaction_shot","Reaction Shot",
+        CameraType.VIRTUAL_SCENE, CameraRole.STANDBY, OperatorMode.AI_OPERATOR,
+        IntentMode.REACTION_COVERAGE,
+        CameraTransform(Vec3(-2.2,1.6,3), Euler(-3,20), 50), CameraTransport.VIRTUAL, "virtual://reaction_shot"))
+    engine.register(CameraNode("cam1_ndi",  "Camera 1 NDI",
+        CameraType.EXTERNAL_FEED, CameraRole.STANDBY, OperatorMode.MANUAL_HUMAN,
+        transport=CameraTransport.NDI, endpoint="ndi://camera-1"))
+    engine.register(CameraNode("cam2_rtmp", "Camera 2 RTMP",
+        CameraType.EXTERNAL_FEED, CameraRole.STANDBY, OperatorMode.MANUAL_HUMAN,
+        transport=CameraTransport.RTMP, endpoint="rtmp://streaming-server/cam2"))
+
+    engine.set_program("wide_shot")
+    engine.set_preview("medium_shot")
+
+    engine.get("medium_shot").set_target("slot_pete",       FollowBehavior.SOFT_FOLLOW)
+    engine.get("close_up").set_target(   "slot_pete",       FollowBehavior.SOFT_FOLLOW)
+    engine.get("reaction_shot").set_target("slot_purfluous", FollowBehavior.SOFT_FOLLOW)
+    engine.get("reaction_shot").intent_mode = IntentMode.REACTION_COVERAGE
+    # Wide safety camera remains locked on its configured composition.
+
+    return engine
+
+
+# Legacy aliases
+StudioCameraEngine     = CameraEngine
+create_studio_cameras  = create_camera_engine
+create_default_cameras = create_camera_engine
@@ -117,6 +117,7 @@ def __init__(self) -> None:
         self._preview_source: Optional[str] = None
         self._listeners: Dict[int, Callable[[CameraEvent], None]] = {}
         self._next_listener_id = 1
+        self._pose_intent_listeners: Dict[int, Callable[[str, Any], None]] = {}
 
     # Registration and lookup
     def register(self, source: CameraSource) -> None:
@@ -196,10 +197,23 @@ def set_preview_source(self, source_id: str) -> bool:
         self._emit(CameraSwitchEvent("preview", source_id, previous))
         return True
 
-    def update_pose(self, source_id: str, *, position=None, rotation=None, fov=None, focus=None) -> bool:
+    def subscribe_pose_intent(self, callback: Callable[[str, Any], None]) -> int:
+        """Observe a pose command before it writes, including idempotent manual input."""
+        token = self._next_listener_id
+        self._next_listener_id += 1
+        self._pose_intent_listeners[token] = callback
+        return token
+
+    def unsubscribe_pose_intent(self, token: int) -> None:
+        self._pose_intent_listeners.pop(token, None)
+
+    def update_pose(self, source_id: str, *, position=None, rotation=None, fov=None, focus=None, _origin=None) -> bool:
         source = self._sources.get(source_id)
         if source is None:
             return False
+        if any(value is not None for value in (position, rotation, fov, focus)):
+            for callback in tuple(self._pose_intent_listeners.values()):
+                callback(source_id, _origin)
         changed = False
         if position is not None:
             pos = [float(v) for v in position]
@@ -0,0 +1,314 @@
+"""Virtual-set planning primitives. No real aircraft, no camera writes.
+
+Point-path/straight-segment validation only. Renderer visibility, rig swept
+volume, permission evaluation, speed/acceleration and approval are separate
+integration gates. A clean result is PROVISIONAL, never flight authorization.
+"""
+from __future__ import annotations
+
+from dataclasses import dataclass
+from enum import Enum
+import math
+
+EPS = 1e-9
+
+
+def _finite(values):
+    return all(math.isfinite(v) for v in values)
+
+
+def _xyz(p):
+    p = tuple(p)
+    if len(p) != 3 or not _finite(p):
+        raise ValueError("expected finite XYZ")
+    return p
+
+
+def _cross(a, b):
+    return a[0] * b[1] - a[1] * b[0]
+
+
+def _sub(a, b):
+    return tuple(x-y for x, y in zip(a, b))
+
+
+def _lerp(a, b, u):
+    return tuple(x+(y-x)*u for x, y in zip(a, b))
+
+
+def _on_edge(p, a, b):
+    return (abs(_cross(_sub(b, a), _sub(p, a))) <= EPS and
+            all(min(x, y)-EPS <= z <= max(x, y)+EPS
+                for x, y, z in zip(a, b, p)))
+
+
+@dataclass(frozen=True)
+class Polygon:
+    """Closed XZ polygon; square-grid selections are rectangular polygons.
+
+    Concavity supported. Holes/multipolygons require separate region support.
+    Caller must supply a simple, non-self-intersecting boundary.
+    """
+    points: tuple
+
+    def __post_init__(self):
+        points = tuple(tuple(p) for p in self.points)
+        if (len(points) < 3 or len(set(points)) != len(points) or
+                any(len(p) != 2 or not _finite(p) for p in points)):
+            raise ValueError("invalid polygon")
+        edges = tuple(zip(points, points[1:]+points[:1]))
+        if abs(sum(_cross(a, b) for a, b in edges)) <= EPS:
+            raise ValueError("degenerate polygon")
+        for i, (a, b) in enumerate(edges):
+            for j, (c, d) in enumerate(edges):
+                if j <= i+1 or (i == 0 and j == len(edges)-1):
+                    continue
+                u, v = _sub(b, a), _sub(d, c)
+                det = _cross(u, v)
+                if abs(det) <= EPS:
+                    if any(_on_edge(p, q, r) for p, q, r in
+                           ((a,c,d),(b,c,d),(c,a,b),(d,a,b))):
+                        raise ValueError("self-intersecting polygon")
+                else:
+                    t = _cross(_sub(c,a),v)/det
+                    s = _cross(_sub(c,a),u)/det
+                    if -EPS <= t <= 1+EPS and -EPS <= s <= 1+EPS:
+                        raise ValueError("self-intersecting polygon")
+        object.__setattr__(self, "points", points)
+
+    def contains(self, p):
+        x, z = p
+        inside = False
+        for a, b in zip(self.points, self.points[1:]+self.points[:1]):
+            if _on_edge(p, a, b):
+                return True
+            if (a[1] > z) != (b[1] > z):
+                if x < a[0]+(z-a[1])*(b[0]-a[0])/(b[1]-a[1]):
+                    inside = not inside
+        return inside
+
+    def cuts(self, a, b):
+        direction = _sub(b, a)
+        for p, q in zip(self.points, self.points[1:]+self.points[:1]):
+            edge = _sub(q, p)
+            denom = _cross(direction, edge)
+            if abs(denom) > EPS:
+                yield _cross(_sub(p, a), edge)/denom
+            else:
+                # Collinear edge endpoints are relevant, including tangencies.
+                length2 = sum(v*v for v in direction)
+                if length2 > EPS:
+                    for v in (p, q):
+                        yield sum(x*y for x,y in zip(_sub(v,a),direction))/length2
+
+
+@dataclass(frozen=True)
+class Sector:
+    """XZ annular wedge. Bearing zero = -Z, increasing toward +X."""
+    center: tuple
+    start: float
+    sweep: float
+    outer: float
+    inner: float = 0.0
+
+    def __post_init__(self):
+        center = tuple(self.center)
+        if (len(center) != 2 or not _finite((*center, self.start, self.sweep,
+                self.inner, self.outer)) or not 0 < self.sweep <= 360 or
+                not 0 <= self.inner < self.outer):
+            raise ValueError("invalid sector")
+        object.__setattr__(self, "center", center)
+
+    def contains(self, p):
+        x, z = _sub(p, self.center)
+        radius = math.hypot(x, z)
+        if radius < self.inner-EPS or radius > self.outer+EPS:
+            return False
+        if radius <= EPS or self.sweep == 360:
+            return True
+        delta = (math.degrees(math.atan2(x,-z))-self.start) % 360
+        return delta <= self.sweep+EPS or delta >= 360-EPS
+
+    def cuts(self, a, b):
+        a = _sub(a, self.center)
+        d = _sub(_sub(b, self.center), a)
+        aa = sum(v*v for v in d)
+        if aa <= EPS:
+            return
+        bb = 2*sum(x*y for x,y in zip(a,d))
+        for radius in (self.inner, self.outer):
+            cc = sum(v*v for v in a)-radius*radius
+            disc = bb*bb-4*aa*cc
+            if disc >= -EPS:
+                root = math.sqrt(max(0,disc))
+                yield (-bb-root)/(2*aa)
+                yield (-bb+root)/(2*aa)
+        for angle in (self.start, self.start+self.sweep):
+            rad = math.radians(angle)
+            ray = (math.sin(rad), -math.cos(rad))
+            denom = _cross(d, ray)
+            if abs(denom) > EPS:
+                yield -_cross(a, ray)/denom
+
+
+class Rule(str, Enum):
+    NO_ENTRY = "no_entry"
+    NO_OPERATE = "no_operate"
+    NO_SHOOT_FROM = "no_shoot_from"
+    NO_SHOOT_IN = "no_shoot_in"
+    NO_VISIBILITY = "no_visibility"
+
+
+@dataclass(frozen=True)
+class Region:
+    region_id: str
+    shape: Polygon | Sector
+    rules: frozenset
+    height: tuple | None = None
+    active: tuple | None = None
+    camera_ids: frozenset = frozenset()
+
+    def __post_init__(self):
+        if not self.region_id or not isinstance(self.shape, (Polygon, Sector)):
+            raise ValueError("invalid region")
+        rules = frozenset(Rule(r) for r in self.rules)
+        if not rules:
+            raise ValueError("region needs a rule")
+        object.__setattr__(self, "rules", rules)
+        object.__setattr__(self, "camera_ids", frozenset(self.camera_ids))
+        for name in ("height", "active"):
+            bounds = getattr(self, name)
+            if bounds is not None:
+                bounds = tuple(bounds)
+                if len(bounds) != 2 or not _finite(bounds) or bounds[0] > bounds[1]:
+                    raise ValueError("invalid "+name)
+                object.__setattr__(self, name, bounds)
+
+    def hits(self, segment):
+        """Test the continuous centerline including boundaries, time and height."""
+        if self.camera_ids and segment.camera_id not in self.camera_ids:
+            return False
+        a,b = segment.start,segment.end
+        cuts = [0.0,1.0,*self.shape.cuts((a[0],a[2]),(b[0],b[2]))]
+        for bounds, start, end in ((self.height,a[1],b[1]),
+                                   (self.active,segment.t0,segment.t1)):
+            if bounds is not None and end != start:
+                cuts.extend((v-start)/(end-start) for v in bounds)
+        cuts = sorted({max(0,min(1,u)) for u in cuts if -EPS <= u <= 1+EPS})
+        probes = cuts+[(x+y)/2 for x,y in zip(cuts,cuts[1:])]
+        for u in probes:
+            x,y,z = _lerp(a,b,u)
+            t = segment.t0+(segment.t1-segment.t0)*u
+            if self.height and not self.height[0]-EPS <= y <= self.height[1]+EPS:
+                continue
+            if self.active and not self.active[0]-EPS <= t <= self.active[1]+EPS:
+                continue
+            if self.shape.contains((x,z)):
+                return True
+        return False
+
+
+@dataclass(frozen=True)
+class Segment:
+    camera_id: str
+    t0: float
+    t1: float
+    start: tuple
+    end: tuple
+    operating: bool = True
+    exposed: bool = True
+
+    def __post_init__(self):
+        if not self.camera_id or not _finite((self.t0,self.t1)) or self.t1 <= self.t0:
+            raise ValueError("invalid segment identity/time")
+        if type(self.operating) is not bool or type(self.exposed) is not bool:
+            raise ValueError("explicit operating/exposure flags required")
+        object.__setattr__(self,"start",_xyz(self.start))
+        object.__setattr__(self,"end",_xyz(self.end))
+
+    def at(self,t):
+        return _lerp(self.start,self.end,(t-self.t0)/(self.t1-self.t0))
+
+
+def closest_distance(a,b):
+    """Exact simultaneous centerline separation for two linear segments."""
+    lo,hi = max(a.t0,b.t0), min(a.t1,b.t1)
+    if hi < lo:
+        return None
+    p = _sub(a.at(lo),b.at(lo))
+    q = _sub(a.at(hi),b.at(hi))
+    d = _sub(q,p)
+    den = sum(v*v for v in d)
+    u = max(0,min(1,-sum(x*y for x,y in zip(p,d))/den)) if den > EPS else 0
+    return math.sqrt(sum(v*v for v in _lerp(p,q,u)))
+
+
+@dataclass(frozen=True)
+class CandidateReview:
+    policy_revision: str
+    crew_revision: str
+    distance: float
+    violations: tuple
+    unresolved: tuple
+
+    @property
+    def status(self):
+        return "blocked" if self.violations else "provisional"
+
+
+def review_candidate(segments, regions, crew_segments, *,
+                     policy_revision, crew_revision, clearance):
+    """Review supplied virtual path; never authorize or execute it."""
+    segments, regions, crew_segments = tuple(segments), tuple(regions), tuple(crew_segments)
+    if (not segments or not policy_revision or not crew_revision or
+            not math.isfinite(clearance) or clearance <= 0):
+        raise ValueError("missing path/revisions/positive clearance")
+    camera = segments[0].camera_id
+    violations = []
+    unresolved = {"renderer_visibility", "swept_rig_volume", "set_geometry",
+                  "motion_limits", "filming_permissions", "director_approval",
+                  "coverage_and_continuity", "positive_operating_zones"}
+    distance = 0.0
+    for i, s in enumerate(segments):
+        if s.camera_id != camera:
+            raise ValueError("candidate must describe one camera")
+        if i and (abs(segments[i-1].t1-s.t0)>EPS or
+                  math.dist(segments[i-1].end,s.start)>EPS):
+            violations.append("discontinuous_path:"+str(i))
+        distance += math.dist(s.start,s.end)
+        for region in regions:
+            if region.camera_ids and camera not in region.camera_ids:
+                continue
+            # View/target restrictions require renderer and subject geometry.
+            if region.rules & {Rule.NO_SHOOT_IN, Rule.NO_VISIBILITY}:
+                unresolved.add("view_policy:"+region.region_id)
+            if not region.hits(s):
+                continue
+            for rule in (Rule.NO_ENTRY, Rule.NO_OPERATE, Rule.NO_SHOOT_FROM):
+                applies = (rule == Rule.NO_ENTRY or
+                           rule == Rule.NO_OPERATE and s.operating or
+                           rule == Rule.NO_SHOOT_FROM and s.exposed)
+                if applies and rule in region.rules:
+                    violations.append(f"{i}:{region.region_id}:{rule.value}")
+        for other in crew_segments:
+            if other.camera_id == camera:
+                continue
+            sep = closest_distance(s,other)
+            if sep is not None and sep <= clearance:
+                violations.append(f"{i}:crew_clearance:{other.camera_id}")
+    return CandidateReview(policy_revision,crew_revision,distance,
+                           tuple(violations),tuple(sorted(unresolved)))
+
+
+def offset_follow_candidate(camera_id, samples, offset):
+    """Generate an unapproved straight-segment candidate from authored XYZ samples.
+
+    Offset is world-relative, not actor-facing. No extrapolation or obstacle
+    detours. Endpoint interpolation is only a candidate, not the actor's true
+    between-sample trajectory or a smooth flight solution.
+    """
+    offset = _xyz(offset)
+    points = [(t,tuple(x+y for x,y in zip(_xyz(p),offset))) for t,p in samples]
+    if len(points)<2:
+        raise ValueError("at least two authored samples required")
+    return tuple(Segment(camera_id,t,u,p,q) for (t,p),(u,q) in zip(points,points[1:]))
@@ -0,0 +1,290 @@
+"""Focused regressions for recovered operator and canonical pose boundary."""
+import math
+import unittest
+from types import SimpleNamespace
+from modules.camera_engine import (
+    CameraNode, CameraEngine, CameraTransform, CameraType, Euler, Vec3,
+    OperatorMode, IntentMode, SceneGraph, SceneObject, TargetSpec, ShotSpec,
+    ShotResolver, ShotStatus, FollowBehavior, TargetTracker, FallbackLevel,
+    MotionConstraint, ShotEvaluation, ShootingStyle, PanStyle, AcquisitionMode, CameraRole,
+    TrackingMode, TrackPose, PerformanceTimeline,
+)
+from modules.autonomous_camera_operator import AutonomousCameraOperator
+
+def scene():
+    world = SceneGraph()
+    world.register(SceneObject("actor", "Actor", Vec3(2, 1, 0), Vec3(.4, .9, .3)))
+    return world
+
+class OperatorTests(unittest.TestCase):
+    def test_manual_locked_and_external_cameras_do_not_move(self):
+        for mode, kind in [(OperatorMode.MANUAL_HUMAN, CameraType.VIRTUAL_SCENE),
+                           (OperatorMode.LOCKED_OFF, CameraType.VIRTUAL_SCENE),
+                           (OperatorMode.AI_OPERATOR, CameraType.EXTERNAL_FEED)]:
+            c = CameraNode("a", "a", camera_type=kind, operator_mode=mode)
+            c.set_target("actor")
+            before = c.transform.to_dict()
+            c._last_tick -= .05
+            c.tick(scene())
+            self.assertEqual(c.transform.to_dict(), before)
+
+    def test_stationary_ptz_rejects_translation_and_roll(self):
+        c = CameraNode("ptz", "ptz",
+            transform=CameraTransform(Vec3(1, 2, 3), Euler(0, 0, 7), 60),
+            motion_constraint=MotionConstraint.STATIONARY_PTZ)
+        c.set_target("actor")
+        # Even a future resolver that proposes a dolly move cannot move this mount.
+        c._resolver.resolve = lambda *args: (
+            CameraTransform(Vec3(50, 60, 70), Euler(20, 40, 90), 30),
+            ShotEvaluation(), FallbackLevel.NONE)
+        for _ in range(100):
+            c._last_tick -= 1/30
+            c.tick(scene())
+        self.assertEqual(c.transform.position, Vec3(1, 2, 3))
+        self.assertEqual(c.transform.rotation.roll, 7)
+        self.assertGreater(c.transform.yaw, 0)
+        self.assertGreater(c.transform.pitch, 0)
+        self.assertLess(c.transform.fov, 60)
+
+    def test_stationary_ptz_fallback_retains_mount(self):
+        c = CameraNode("ptz", "ptz",
+            transform=CameraTransform(Vec3(1, 2, 3), Euler(0, 0, 7), 30),
+            motion_constraint=MotionConstraint.STATIONARY_PTZ)
+        c.set_target("absent")
+        c._last_tick -= 1/30
+        c.tick(SceneGraph())
+        self.assertEqual(c.transform.position, Vec3(1, 2, 3))
+        self.assertEqual(c.transform.rotation.roll, 7)
+        self.assertGreater(c.transform.fov, 30)
+
+    def test_rapid_acquisition_vs_deliberate_pan(self):
+        tracker = TargetTracker()
+        a = CameraTransform()
+        b = CameraTransform(rotation=Euler(yaw=90), fov=25)
+        style = ShootingStyle(pan_style=PanStyle.DELIBERATE)
+        slow = tracker.styled_step(a, b, style, .033)
+        rapid = tracker.styled_step(a, b, style, .033, rapid=True)
+        self.assertGreater(rapid.yaw, slow.yaw)
+        self.assertLess(rapid.fov, slow.fov)
+
+    def test_deliberate_pan_and_zoom_share_progress(self):
+        a = CameraTransform()
+        b = CameraTransform(rotation=Euler(yaw=90, pitch=20), fov=25)
+        step = TargetTracker().styled_step(a, b,
+            ShootingStyle(pan_style=PanStyle.DELIBERATE), .033)
+        self.assertAlmostEqual(step.yaw / 90, step.pitch / 20)
+        self.assertAlmostEqual(step.yaw / 90, (60-step.fov) / 35)
+
+    def test_visible_zoom_off_and_program_protection(self):
+        c = CameraNode("a", "a", role=CameraRole.PROGRAM,
+            shooting_style=ShootingStyle(framing_lock="close_up", visible_zoom=False))
+        c.set_target("actor")
+        c._last_tick -= .05
+        frame = c.tick(scene(), movement_visible=False)
+        self.assertTrue(frame.movement_visible)
+        self.assertEqual(frame.transform.fov, 60)
+        c.assign_role(CameraRole.STANDBY)
+        c._last_tick -= .05
+        frame = c.tick(scene(), movement_visible=False)
+        self.assertLess(frame.transform.fov, 60)
+
+    def test_visible_zoom_enabled(self):
+        c = CameraNode("a", "a", role=CameraRole.PROGRAM,
+            shooting_style=ShootingStyle(framing_lock="close_up",
+                pan_style=PanStyle.DELIBERATE, visible_zoom=True))
+        c.set_target("actor")
+        c._last_tick -= .05
+        self.assertLess(c.tick(scene()).transform.fov, 60)
+
+    def test_shaky_cam_is_bounded_and_does_not_drift_mount(self):
+        c = CameraNode("a", "a", intent_mode=IntentMode.HOLD_COMPOSITION,
+            motion_constraint=MotionConstraint.STATIONARY_PTZ,
+            shooting_style=ShootingStyle(pan_style=PanStyle.SHAKY, shake_degrees=.5))
+        base = c.transform.to_dict()
+        for _ in range(60):
+            c._last_tick -= 1/30
+            frame = c.tick(scene())
+            self.assertLessEqual(abs(frame.transform.yaw), .5)
+            self.assertLessEqual(abs(frame.transform.pitch), .5)
+            self.assertEqual(frame.transform.position.to_dict(), base["position"])
+        self.assertEqual(c.transform.to_dict(), base)
+
+    def test_framing_lock_overrides_shot_override(self):
+        c = CameraNode("a", "a", shooting_style=ShootingStyle(framing_lock="close_up"))
+        c.load_shot_queue([ShotSpec("s", "scene", targets=[TargetSpec("actor")],
+            fov_override=100)])
+        c._last_tick -= .05
+        frame = c.tick(scene(), movement_visible=False)
+        self.assertLess(frame.transform.fov, 60)
+
+    def test_authored_lookahead_without_prior_motion(self):
+        world = scene()
+        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
+            "take1", lambda t: TrackPose((2 + (t-2)*4, 1, 0), (0, 45, 0)))})
+        t = CameraTransform()
+        reactive = ShotResolver().resolve(t, TargetSpec("actor",
+            tracking_mode=TrackingMode.REACTIVE), IntentMode.FOLLOW_SUBJECT, world, .03)
+        authored = ShotResolver().resolve(t, TargetSpec("actor",
+            tracking_mode=TrackingMode.CHOREOGRAPHED), IntentMode.FOLLOW_SUBJECT, world, .03)
+        self.assertGreater(authored[0].yaw, reactive[0].yaw)
+        self.assertIn("tracking:choreographed", authored[1].notes)
+        self.assertEqual(world.planned_pose("actor").rotation, (0, 45, 0))
+
+    def test_diverged_or_cleared_track_falls_back(self):
+        world = scene()
+        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
+            "old-take", lambda t: TrackPose((100+t, 1, 0)))})
+        target = TargetSpec("actor", tracking_mode=TrackingMode.CHOREOGRAPHED)
+        t = CameraTransform()
+        for _ in range(2):
+            result = ShotResolver().resolve(t, target, IntentMode.FOLLOW_SUBJECT, world, .03)
+            self.assertIn("tracking:reactive", result[1].notes)
+            self.assertIn("authored_track_unavailable_or_diverged", result[1].notes)
+            world.clear_performance_snapshot()
+
+    def test_track_end_never_extrapolates_authored_pose(self):
+        world = scene()
+        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
+            "take1", lambda t: TrackPose((2, 1, 0)) if t <= 2 else None)})
+        self.assertIsNone(world.planned_pose("actor", .35))
+        result = ShotResolver().resolve(CameraTransform(), TargetSpec("actor"),
+            IntentMode.FOLLOW_SUBJECT, world, .03)
+        self.assertIn("tracking:reactive", result[1].notes)
+
+    def test_close_up_is_tighter(self):
+        resolver = ShotResolver()
+        t = CameraTransform()
+        world = scene()
+        medium = resolver.resolve(t, TargetSpec("actor"), IntentMode.FOLLOW_SUBJECT, world, .03)[0]
+        close = resolver.resolve(t, TargetSpec("actor", "close_up"), IntentMode.FOLLOW_SUBJECT, world, .03)[0]
+        self.assertLess(close.fov, medium.fov)
+
+    def test_exact_overhead_aim_preserves_heading(self):
+        world = SceneGraph()
+        world.register(SceneObject("actor", "Actor", Vec3(0, 0, 0), Vec3(.4, .9, .3)))
+        desired, _, _ = ShotResolver().resolve(
+            CameraTransform(Vec3(0, 5, 0), Euler(yaw=37)), TargetSpec("actor"),
+            IntentMode.FOLLOW_SUBJECT, world, .03)
+        self.assertAlmostEqual(desired.pitch, 90)
+        self.assertAlmostEqual(desired.yaw, 37)
+
+    def test_same_source_cannot_be_preview_and_program(self):
+        e = CameraEngine()
+        e.register(CameraNode("a", "a"))
+        e.set_program("a")
+        self.assertFalse(e.set_preview("a"))
+        self.assertEqual(e.program_camera().role, CameraRole.PROGRAM)
+
+    def test_reassignment_clears_old_target(self):
+        c = CameraNode("a", "a")
+        c.set_target("actor")
+        c.load_shot_queue([ShotSpec("new", "scene")])
+        self.assertFalse(c.targets)
+        self.assertEqual(c.intent_mode, IntentMode.HOLD_COMPOSITION)
+
+    def test_pitch_visibility_and_roll_snapshot(self):
+        world = SceneGraph()
+        world.register(SceneObject("floor", "floor", Vec3(), Vec3(1, .1, 1)))
+        t = CameraTransform(Vec3(0, 5, 0), Euler(90, 0, 12), 60)
+        self.assertIn("floor", [o.object_id for o in world.query_frustum(t)])
+        c = CameraNode("a", "a", operator_mode=OperatorMode.LOCKED_OFF, transform=t)
+        self.assertEqual(c.tick(world).transform.rotation.roll, 12)
+
+    def test_queue_is_copied_and_preserves_target_settings(self):
+        shot = ShotSpec("shot", "scene", targets=[TargetSpec("actor", maintain_headroom=False)])
+        c = CameraNode("a", "a")
+        c.load_shot_queue([shot])
+        c.prepare_next_shot()
+        self.assertEqual(shot.status, ShotStatus.QUEUED)
+        self.assertFalse(c.targets[0].maintain_headroom)
+
+    def test_missing_target_retains_intent_and_recovers(self):
+        c = CameraNode("a", "a")
+        c.set_target("actor")
+        c._last_tick -= .05
+        c.tick(SceneGraph())
+        self.assertNotEqual(c.fallback, FallbackLevel.NONE)
+        self.assertEqual(c.intent_mode, IntentMode.FOLLOW_SUBJECT)
+        world = scene()
+        for _ in range(180):
+            c._last_tick -= 1/30
+            c.tick(world)
+        self.assertEqual(c.fallback, FallbackLevel.NONE)
+
+    def test_removed_preview_cannot_be_taken(self):
+        e = CameraEngine()
+        e.register(CameraNode("a", "a"))
+        e.set_preview("a")
+        e.deregister("a")
+        self.assertFalse(e.take())
+
+    def test_smoothing_time_consistency(self):
+        tracker = TargetTracker()
+        a = CameraTransform()
+        b = CameraTransform(rotation=Euler(yaw=90))
+        one = tracker.step(a, b, FollowBehavior.SOFT_FOLLOW, 1/30)
+        two = tracker.step(tracker.step(a, b, FollowBehavior.SOFT_FOLLOW, 1/60),
+                           b, FollowBehavior.SOFT_FOLLOW, 1/60)
+        self.assertAlmostEqual(one.yaw, two.yaw)
+
+class FakeManager:
+    def __init__(self):
+        self.source = SimpleNamespace(source_id="a", name="a", position=[0, 1, 5],
+            rotation=[0, 0, 0], fov=60, transport=SimpleNamespace(value="virtual"))
+        self.writes = 0
+    def get(self, sid):
+        return self.source if sid == "a" else None
+    def status(self, sid):
+        return SimpleNamespace(online=True)
+    def get_program_source(self):
+        return self.source
+    def get_preview_source(self):
+        return None
+    def update_pose(self, sid, *, rotation, fov):
+        self.source.rotation = list(rotation)
+        self.source.fov = fov
+        self.writes += 1
+        return True
+
+class BoundaryTests(unittest.TestCase):
+    def test_manual_edit_revokes_operator(self):
+        m = FakeManager()
+        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
+        c = op.assign("a", [ShotSpec("s", "scene", targets=[TargetSpec("actor")])])
+        c._last_tick -= .05
+        op.tick()
+        self.assertGreater(m.writes, 0)
+        before = m.writes
+        m.source.rotation = [10, 20, 0]
+        op.tick()
+        self.assertNotIn("a", op.nodes)
+        self.assertEqual(m.writes, before)
+
+    def test_duplicate_assignment_rejected(self):
+        m = FakeManager()
+        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
+        shot = ShotSpec("s", "scene", targets=[TargetSpec("actor")])
+        original = op.assign("a", [shot])
+        with self.assertRaises(ValueError):
+            op.assign("a", [shot])
+        self.assertIs(op.nodes["a"], original)
+
+    def test_status_exception_releases_camera(self):
+        m = FakeManager()
+        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
+        op.assign("a", [ShotSpec("s", "scene")])
+        def broken(sid):
+            raise RuntimeError("status unavailable")
+        m.status = broken
+        self.assertEqual(op.tick(), {})
+        self.assertNotIn("a", op.nodes)
+
+    def test_external_camera_rejected(self):
+        m = FakeManager()
+        m.source.transport.value = "ndi"
+        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
+        with self.assertRaises(ValueError):
+            op.assign("a", [ShotSpec("s", "scene")])
+
+if __name__ == "__main__":
+    unittest.main()
@@ -0,0 +1,81 @@
+"""Exercise the recovered Camera Cadet against December's actual CameraManager."""
+import unittest
+
+from modules.cameras import CameraManager, CameraSource, CameraTransport, CameraPoseEvent, CameraSwitchEvent
+from modules.autonomous_camera_operator import AutonomousCameraOperator
+from modules.camera_engine import SceneGraph, SceneObject, Vec3, ShotSpec, TargetSpec
+
+
+class CanonicalCameraCadetTests(unittest.TestCase):
+    def setUp(self):
+        self.manager = CameraManager()
+        for sid, transport in (("human", CameraTransport.VIRTUAL),
+                               ("cadet", CameraTransport.VOXEL_3D),
+                               ("external", CameraTransport.NDI)):
+            self.manager.register(CameraSource(sid, sid, "set", "test", transport, "",
+                position=[0, 1, 5], rotation=[0, 0, 7]))
+        self.manager.set_program_source("human")
+        self.manager.set_preview_source("cadet")
+        self.events = []
+        self.manager.subscribe(self.events.append)
+        self.scene = SceneGraph()
+        self.scene.register(SceneObject("actor", "Actor", Vec3(2, 1, 0), Vec3(.4, .9, .3)))
+        # Synthetic coordinate sign only. Renderer convention is a separate gate.
+        self.operator = AutonomousCameraOperator(self.manager, self.scene, pitch_sign=1)
+        self.shot = ShotSpec("shot", "scene", targets=[TargetSpec("actor")])
+
+    def tearDown(self):
+        self.operator.close()
+
+    def tick(self, node, count=10):
+        for _ in range(count):
+            node._last_tick -= 1/30
+            self.operator.tick()
+
+    def test_parallel_operation_preserves_program_preview_and_manual_camera(self):
+        node = self.operator.assign("cadet", [self.shot])
+        human = self.manager.get("human")
+        self.manager.update_pose("human", rotation=[3, 11, 7])
+        self.events.clear()
+        self.tick(node)
+        self.assertEqual(self.manager.get_program_source().source_id, "human")
+        self.assertEqual(self.manager.get_preview_source().source_id, "cadet")
+        self.assertEqual(human.rotation, [3, 11, 7])
+        self.assertEqual(self.manager.get("cadet").position, [0, 1, 5])
+        self.assertEqual(self.manager.get("cadet").rotation[2], 7)
+        self.assertTrue(any(isinstance(e, CameraPoseEvent) and e.source_id == "cadet" for e in self.events))
+        self.assertFalse(any(isinstance(e, CameraSwitchEvent) for e in self.events))
+        self.assertEqual(len(self.manager.list_sources()), 3)
+
+    def test_human_take_and_manual_release_are_authoritative(self):
+        node = self.operator.assign("cadet", [self.shot])
+        self.tick(node)
+        self.assertTrue(self.manager.take())
+        self.assertEqual(self.manager.get_program_source().source_id, "cadet")
+        self.tick(node)
+        self.assertEqual(self.manager.get_program_source().source_id, "cadet")
+        self.operator.release("cadet")
+        self.manager.update_pose("cadet", rotation=[10, 20, 7])
+        self.tick(node)
+        self.assertEqual(self.manager.get("cadet").rotation, [10, 20, 7])
+
+    def test_external_edit_releases_assignment_and_external_feed_cannot_be_assigned(self):
+        node = self.operator.assign("cadet", [self.shot])
+        self.tick(node)
+        self.manager.update_pose("cadet", rotation=[12, 40, 7])
+        self.tick(node)
+        self.assertNotIn("cadet", self.operator.nodes)
+        self.assertEqual(self.manager.get("cadet").rotation, [12, 40, 7])
+        with self.assertRaises(ValueError):
+            self.operator.assign("external", [self.shot])
+
+    def test_removed_source_does_not_get_recreated(self):
+        node = self.operator.assign("cadet", [self.shot])
+        self.manager.remove("cadet")
+        self.tick(node)
+        self.assertIsNone(self.manager.get("cadet"))
+        self.assertNotIn("cadet", self.operator.nodes)
+
+
+if __name__ == "__main__":
+    unittest.main()
@@ -0,0 +1,76 @@
+"""Mounted rehearsal runtime: one canonical camera registry and manual takeover."""
+import unittest
+from types import SimpleNamespace
+
+from modules.cameras import CameraManager, CameraSource, CameraTransport
+from modules.camera_cadet_runtime import CameraCadetRuntime, CadetAssignment
+
+
+class CameraCadetRuntimeTests(unittest.IsolatedAsyncioTestCase):
+    async def asyncSetUp(self):
+        self.manager = CameraManager()
+        for sid, transport, endpoint in (
+            ("human", CameraTransport.VIRTUAL, ""),
+            ("rust_cam_1", CameraTransport.VOXEL_3D, "rust://rust_cam_1"),
+        ):
+            self.manager.register(CameraSource(sid, sid, "set", "", transport, endpoint,
+                position=[0, 1, 5], rotation=[0, 180, 7]))
+        self.manager.set_program_source("human")
+        self.manager.set_preview_source("rust_cam_1")
+        self.manifest = SimpleNamespace(scene_id="set1",
+            scale_calibration=SimpleNamespace(meters_per_unit=1.0),
+            blocking_marks=[SimpleNamespace(mark_id="mark1", position=[2, 2, 0])])
+        self.stage = SimpleNamespace(scene=self.manifest)
+        self.rust = SimpleNamespace(status=lambda: {"connected": True}, _tasks=set())
+        self.runtime = CameraCadetRuntime(self.manager, self.stage, self.rust, enabled=True)
+        self.runtime.start()
+        self.request = CadetAssignment(scene_id="set1", mark_id="mark1")
+
+    async def asyncTearDown(self):
+        await self.runtime.stop()
+
+    def tick(self, count=10):
+        for _ in range(count):
+            for node in self.runtime.operator.nodes.values():
+                node._last_tick -= 1/30
+            self.runtime.tick()
+
+    async def test_parallel_rehearsal_and_native_axes(self):
+        self.runtime.assign("rust_cam_1", self.request)
+        self.tick(20)
+        src = self.manager.get("rust_cam_1")
+        self.assertEqual(src.position, [0, 1, 5])
+        self.assertEqual(src.rotation[2], 7)
+        self.assertGreater(src.rotation[0], 0)  # Target is above camera.
+        self.assertLess(src.rotation[1], 180)  # Native +X target, -Z forward.
+        self.assertEqual(self.manager.get_program_source().source_id, "human")
+        self.assertEqual(self.manager.get_preview_source().source_id, "rust_cam_1")
+
+    async def test_idempotent_manual_command_releases(self):
+        self.runtime.assign("rust_cam_1", self.request)
+        self.tick()
+        source = self.manager.get("rust_cam_1")
+        old = list(source.rotation)
+        self.manager.update_pose(source.source_id, rotation=old)
+        self.assertFalse(self.runtime.status()["assignments"])
+        self.tick()
+        self.assertEqual(source.rotation, old)
+
+    async def test_scene_reload_revokes_assignment(self):
+        self.runtime.assign("rust_cam_1", self.request)
+        self.stage.scene = None
+        self.tick()
+        self.assertFalse(self.runtime.status()["assignments"])
+
+    async def test_disconnected_and_private_sources_are_refused(self):
+        self.manager.get("rust_cam_1").is_private = True
+        with self.assertRaises(ValueError):
+            self.runtime.assign("rust_cam_1", self.request)
+        self.rust.status = lambda: {"connected": False}
+        with self.assertRaises(RuntimeError):
+            self.runtime.assign("rust_cam_1", self.request)
+
+    async def test_disabled_runtime_cannot_assign(self):
+        await self.runtime.stop()
+        with self.assertRaises(RuntimeError):
+            self.runtime.assign("rust_cam_1", self.request)
@@ -0,0 +1,108 @@
+import math
+import unittest
+from modules.drone_planning import (
+    Polygon, Sector, Rule, Region, Segment, closest_distance,
+    review_candidate, offset_follow_candidate,
+)
+
+
+def box(x0=-1,x1=1,z0=-1,z1=1):
+    return Polygon(((x0,z0),(x1,z0),(x1,z1),(x0,z1)))
+
+
+def review(path, regions=(), crew=()):
+    return review_candidate(path, regions, crew, policy_revision="set-v1",
+                            crew_revision="crew-v1", clearance=.25)
+
+
+class GeometryTests(unittest.TestCase):
+    def test_crossing_between_outside_endpoints(self):
+        r = Region("crew",box(),{Rule.NO_ENTRY})
+        s = Segment("drone",0,2,(-2,0,0),(2,0,0),False,False)
+        self.assertTrue(r.hits(s))
+        self.assertEqual(review([s],[r]).status,"blocked")
+
+    def test_altitude_and_time(self):
+        r = Region("crew",box(),{Rule.NO_ENTRY},height=(0,2),active=(4,6))
+        self.assertFalse(r.hits(Segment("drone",4,6,(-2,3,0),(2,3,0))))
+        self.assertFalse(r.hits(Segment("drone",0,2,(-2,1,0),(2,1,0))))
+        self.assertTrue(r.hits(Segment("drone",4,6,(-2,1,0),(2,1,0))))
+
+    def test_wraparound_wedge(self):
+        s = Sector((0,0),340,40,5)
+        self.assertTrue(s.contains((0,-3)))
+        self.assertFalse(s.contains((0,3)))
+        r = Region("wedge",s,{Rule.NO_ENTRY})
+        self.assertTrue(r.hits(Segment("drone",0,1,(-2,0,-3),(2,0,-3))))
+
+    def test_annular_hole_and_tangent(self):
+        r = Region("ring",Sector((0,0),0,360,5,3),{Rule.NO_ENTRY})
+        self.assertFalse(r.hits(Segment("drone",0,1,(-1,0,0),(1,0,0))))
+        self.assertTrue(r.hits(Segment("drone",0,1,(-7,0,5),(7,0,5))))
+
+    def test_concave_polygon(self):
+        p = Polygon(((0,0),(4,0),(4,1),(1,1),(1,4),(0,4)))
+        self.assertTrue(p.contains((.5,3)))
+        self.assertFalse(p.contains((2,2)))
+
+    def test_self_intersection_rejected(self):
+        with self.assertRaises(ValueError):
+            Polygon(((0,0),(3,2),(0,3),(2,0)))
+
+    def test_boundary_is_restricted(self):
+        r = Region("crew",box(),{Rule.NO_ENTRY})
+        self.assertTrue(r.hits(Segment("drone",0,2,(-2,0,1),(2,0,1))))
+
+    def test_scope(self):
+        r = Region("crew",box(),{Rule.NO_ENTRY},camera_ids={"other"})
+        self.assertFalse(r.hits(Segment("drone",0,2,(-2,0,0),(2,0,0))))
+
+
+class PlanningTests(unittest.TestCase):
+    def test_transit_vs_shooting(self):
+        r = Region("crew",box(),{Rule.NO_OPERATE,Rule.NO_SHOOT_FROM})
+        transit = Segment("drone",0,2,(-2,0,0),(2,0,0),False,False)
+        self.assertEqual(review([transit],[r]).status,"provisional")
+        shooting = Segment("drone",0,2,(-2,0,0),(2,0,0))
+        self.assertEqual(len(review([shooting],[r]).violations),2)
+
+    def test_simultaneous_crossing(self):
+        a = Segment("drone",0,2,(-2,0,0),(2,0,0))
+        b = Segment("other",0,2,(0,0,-2),(0,0,2))
+        later = Segment("other",3,5,(0,0,-2),(0,0,2))
+        self.assertAlmostEqual(closest_distance(a,b),0)
+        self.assertIsNone(closest_distance(a,later))
+        self.assertEqual(review([a],crew=[b]).status,"blocked")
+        self.assertEqual(review([a],crew=[later]).status,"provisional")
+
+    def test_protected_view_is_unresolved_not_approved(self):
+        r = Region("protected",box(),{Rule.NO_VISIBILITY})
+        s = Segment("drone",0,1,(-5,0,0),(-4,0,0))
+        result = review([s],[r])
+        self.assertEqual(result.status,"provisional")
+        self.assertIn("view_policy:protected",result.unresolved)
+        self.assertIn("director_approval",result.unresolved)
+
+    def test_offset_candidate_distance_and_continuity(self):
+        path = offset_follow_candidate("drone",[(0,(0,0,0)),(2,(3,0,4)),
+                                                 (3,(3,0,5))],(0,2,1))
+        self.assertEqual(path[0].start,(0,2,1))
+        self.assertEqual(path[0].end,path[1].start)
+        self.assertAlmostEqual(review(path).distance,6)
+
+    def test_gap_is_blocked(self):
+        a = Segment("drone",0,1,(0,0,0),(1,0,0))
+        b = Segment("drone",2,3,(1,0,0),(2,0,0))
+        self.assertEqual(review([a,b]).status,"blocked")
+
+    def test_invalid_time_and_nonfinite(self):
+        with self.assertRaises(ValueError):
+            Segment("drone",1,1,(0,0,0),(1,0,0))
+        with self.assertRaises(ValueError):
+            Segment("drone",0,1,(math.nan,0,0),(1,0,0))
+        with self.assertRaises(ValueError):
+            Sector((0,0),0,0,1)
+
+
+if __name__ == "__main__":
+    unittest.main()
```
