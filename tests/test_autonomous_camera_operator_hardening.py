"""Focused regressions for recovered operator and canonical pose boundary."""
import math
import unittest
from types import SimpleNamespace
from modules.camera_engine import (
    CameraNode, CameraEngine, CameraTransform, CameraType, Euler, Vec3,
    OperatorMode, IntentMode, SceneGraph, SceneObject, TargetSpec, ShotSpec,
    ShotResolver, ShotStatus, FollowBehavior, TargetTracker, FallbackLevel,
    MotionConstraint, ShotEvaluation, ShootingStyle, PanStyle, AcquisitionMode, CameraRole,
    TrackingMode, TrackPose, PerformanceTimeline,
)
from modules.autonomous_camera_operator import AutonomousCameraOperator

def scene():
    world = SceneGraph()
    world.register(SceneObject("actor", "Actor", Vec3(2, 1, 0), Vec3(.4, .9, .3)))
    return world

class OperatorTests(unittest.TestCase):
    def test_manual_locked_and_external_cameras_do_not_move(self):
        for mode, kind in [(OperatorMode.MANUAL_HUMAN, CameraType.VIRTUAL_SCENE),
                           (OperatorMode.LOCKED_OFF, CameraType.VIRTUAL_SCENE),
                           (OperatorMode.AI_OPERATOR, CameraType.EXTERNAL_FEED)]:
            c = CameraNode("a", "a", camera_type=kind, operator_mode=mode)
            c.set_target("actor")
            before = c.transform.to_dict()
            c._last_tick -= .05
            c.tick(scene())
            self.assertEqual(c.transform.to_dict(), before)

    def test_stationary_ptz_rejects_translation_and_roll(self):
        c = CameraNode("ptz", "ptz",
            transform=CameraTransform(Vec3(1, 2, 3), Euler(0, 0, 7), 60),
            motion_constraint=MotionConstraint.STATIONARY_PTZ)
        c.set_target("actor")
        # Even a future resolver that proposes a dolly move cannot move this mount.
        c._resolver.resolve = lambda *args: (
            CameraTransform(Vec3(50, 60, 70), Euler(20, 40, 90), 30),
            ShotEvaluation(), FallbackLevel.NONE)
        for _ in range(100):
            c._last_tick -= 1/30
            c.tick(scene())
        self.assertEqual(c.transform.position, Vec3(1, 2, 3))
        self.assertEqual(c.transform.rotation.roll, 7)
        self.assertGreater(c.transform.yaw, 0)
        self.assertGreater(c.transform.pitch, 0)
        self.assertLess(c.transform.fov, 60)

    def test_stationary_ptz_fallback_retains_mount(self):
        c = CameraNode("ptz", "ptz",
            transform=CameraTransform(Vec3(1, 2, 3), Euler(0, 0, 7), 30),
            motion_constraint=MotionConstraint.STATIONARY_PTZ)
        c.set_target("absent")
        c._last_tick -= 1/30
        c.tick(SceneGraph())
        self.assertEqual(c.transform.position, Vec3(1, 2, 3))
        self.assertEqual(c.transform.rotation.roll, 7)
        self.assertGreater(c.transform.fov, 30)

    def test_rapid_acquisition_vs_deliberate_pan(self):
        tracker = TargetTracker()
        a = CameraTransform()
        b = CameraTransform(rotation=Euler(yaw=90), fov=25)
        style = ShootingStyle(pan_style=PanStyle.DELIBERATE)
        slow = tracker.styled_step(a, b, style, .033)
        rapid = tracker.styled_step(a, b, style, .033, rapid=True)
        self.assertGreater(rapid.yaw, slow.yaw)
        self.assertLess(rapid.fov, slow.fov)

    def test_deliberate_pan_and_zoom_share_progress(self):
        a = CameraTransform()
        b = CameraTransform(rotation=Euler(yaw=90, pitch=20), fov=25)
        step = TargetTracker().styled_step(a, b,
            ShootingStyle(pan_style=PanStyle.DELIBERATE), .033)
        self.assertAlmostEqual(step.yaw / 90, step.pitch / 20)
        self.assertAlmostEqual(step.yaw / 90, (60-step.fov) / 35)

    def test_visible_zoom_off_and_program_protection(self):
        c = CameraNode("a", "a", role=CameraRole.PROGRAM,
            shooting_style=ShootingStyle(framing_lock="close_up", visible_zoom=False))
        c.set_target("actor")
        c._last_tick -= .05
        frame = c.tick(scene(), movement_visible=False)
        self.assertTrue(frame.movement_visible)
        self.assertEqual(frame.transform.fov, 60)
        c.assign_role(CameraRole.STANDBY)
        c._last_tick -= .05
        frame = c.tick(scene(), movement_visible=False)
        self.assertLess(frame.transform.fov, 60)

    def test_visible_zoom_enabled(self):
        c = CameraNode("a", "a", role=CameraRole.PROGRAM,
            shooting_style=ShootingStyle(framing_lock="close_up",
                pan_style=PanStyle.DELIBERATE, visible_zoom=True))
        c.set_target("actor")
        c._last_tick -= .05
        self.assertLess(c.tick(scene()).transform.fov, 60)

    def test_shaky_cam_is_bounded_and_does_not_drift_mount(self):
        c = CameraNode("a", "a", intent_mode=IntentMode.HOLD_COMPOSITION,
            motion_constraint=MotionConstraint.STATIONARY_PTZ,
            shooting_style=ShootingStyle(pan_style=PanStyle.SHAKY, shake_degrees=.5))
        base = c.transform.to_dict()
        for _ in range(60):
            c._last_tick -= 1/30
            frame = c.tick(scene())
            self.assertLessEqual(abs(frame.transform.yaw), .5)
            self.assertLessEqual(abs(frame.transform.pitch), .5)
            self.assertEqual(frame.transform.position.to_dict(), base["position"])
        self.assertEqual(c.transform.to_dict(), base)

    def test_framing_lock_overrides_shot_override(self):
        c = CameraNode("a", "a", shooting_style=ShootingStyle(framing_lock="close_up"))
        c.load_shot_queue([ShotSpec("s", "scene", targets=[TargetSpec("actor")],
            fov_override=100)])
        c._last_tick -= .05
        frame = c.tick(scene(), movement_visible=False)
        self.assertLess(frame.transform.fov, 60)

    def test_authored_lookahead_without_prior_motion(self):
        world = scene()
        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
            "take1", lambda t: TrackPose((2 + (t-2)*4, 1, 0), (0, 45, 0)))})
        t = CameraTransform()
        reactive = ShotResolver().resolve(t, TargetSpec("actor",
            tracking_mode=TrackingMode.REACTIVE), IntentMode.FOLLOW_SUBJECT, world, .03)
        authored = ShotResolver().resolve(t, TargetSpec("actor",
            tracking_mode=TrackingMode.CHOREOGRAPHED), IntentMode.FOLLOW_SUBJECT, world, .03)
        self.assertGreater(authored[0].yaw, reactive[0].yaw)
        self.assertIn("tracking:choreographed", authored[1].notes)
        self.assertEqual(world.planned_pose("actor").rotation, (0, 45, 0))

    def test_diverged_or_cleared_track_falls_back(self):
        world = scene()
        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
            "old-take", lambda t: TrackPose((100+t, 1, 0)))})
        target = TargetSpec("actor", tracking_mode=TrackingMode.CHOREOGRAPHED)
        t = CameraTransform()
        for _ in range(2):
            result = ShotResolver().resolve(t, target, IntentMode.FOLLOW_SUBJECT, world, .03)
            self.assertIn("tracking:reactive", result[1].notes)
            self.assertIn("authored_track_unavailable_or_diverged", result[1].notes)
            world.clear_performance_snapshot()

    def test_track_end_never_extrapolates_authored_pose(self):
        world = scene()
        world.set_performance_snapshot(2.0, {"actor": PerformanceTimeline(
            "take1", lambda t: TrackPose((2, 1, 0)) if t <= 2 else None)})
        self.assertIsNone(world.planned_pose("actor", .35))
        result = ShotResolver().resolve(CameraTransform(), TargetSpec("actor"),
            IntentMode.FOLLOW_SUBJECT, world, .03)
        self.assertIn("tracking:reactive", result[1].notes)

    def test_close_up_is_tighter(self):
        resolver = ShotResolver()
        t = CameraTransform()
        world = scene()
        medium = resolver.resolve(t, TargetSpec("actor"), IntentMode.FOLLOW_SUBJECT, world, .03)[0]
        close = resolver.resolve(t, TargetSpec("actor", "close_up"), IntentMode.FOLLOW_SUBJECT, world, .03)[0]
        self.assertLess(close.fov, medium.fov)

    def test_exact_overhead_aim_preserves_heading(self):
        world = SceneGraph()
        world.register(SceneObject("actor", "Actor", Vec3(0, 0, 0), Vec3(.4, .9, .3)))
        desired, _, _ = ShotResolver().resolve(
            CameraTransform(Vec3(0, 5, 0), Euler(yaw=37)), TargetSpec("actor"),
            IntentMode.FOLLOW_SUBJECT, world, .03)
        self.assertAlmostEqual(desired.pitch, 90)
        self.assertAlmostEqual(desired.yaw, 37)

    def test_same_source_cannot_be_preview_and_program(self):
        e = CameraEngine()
        e.register(CameraNode("a", "a"))
        e.set_program("a")
        self.assertFalse(e.set_preview("a"))
        self.assertEqual(e.program_camera().role, CameraRole.PROGRAM)

    def test_reassignment_clears_old_target(self):
        c = CameraNode("a", "a")
        c.set_target("actor")
        c.load_shot_queue([ShotSpec("new", "scene")])
        self.assertFalse(c.targets)
        self.assertEqual(c.intent_mode, IntentMode.HOLD_COMPOSITION)

    def test_pitch_visibility_and_roll_snapshot(self):
        world = SceneGraph()
        world.register(SceneObject("floor", "floor", Vec3(), Vec3(1, .1, 1)))
        t = CameraTransform(Vec3(0, 5, 0), Euler(90, 0, 12), 60)
        self.assertIn("floor", [o.object_id for o in world.query_frustum(t)])
        c = CameraNode("a", "a", operator_mode=OperatorMode.LOCKED_OFF, transform=t)
        self.assertEqual(c.tick(world).transform.rotation.roll, 12)

    def test_queue_is_copied_and_preserves_target_settings(self):
        shot = ShotSpec("shot", "scene", targets=[TargetSpec("actor", maintain_headroom=False)])
        c = CameraNode("a", "a")
        c.load_shot_queue([shot])
        c.prepare_next_shot()
        self.assertEqual(shot.status, ShotStatus.QUEUED)
        self.assertFalse(c.targets[0].maintain_headroom)

    def test_missing_target_retains_intent_and_recovers(self):
        c = CameraNode("a", "a")
        c.set_target("actor")
        c._last_tick -= .05
        c.tick(SceneGraph())
        self.assertNotEqual(c.fallback, FallbackLevel.NONE)
        self.assertEqual(c.intent_mode, IntentMode.FOLLOW_SUBJECT)
        world = scene()
        for _ in range(180):
            c._last_tick -= 1/30
            c.tick(world)
        self.assertEqual(c.fallback, FallbackLevel.NONE)

    def test_removed_preview_cannot_be_taken(self):
        e = CameraEngine()
        e.register(CameraNode("a", "a"))
        e.set_preview("a")
        e.deregister("a")
        self.assertFalse(e.take())

    def test_smoothing_time_consistency(self):
        tracker = TargetTracker()
        a = CameraTransform()
        b = CameraTransform(rotation=Euler(yaw=90))
        one = tracker.step(a, b, FollowBehavior.SOFT_FOLLOW, 1/30)
        two = tracker.step(tracker.step(a, b, FollowBehavior.SOFT_FOLLOW, 1/60),
                           b, FollowBehavior.SOFT_FOLLOW, 1/60)
        self.assertAlmostEqual(one.yaw, two.yaw)

class FakeManager:
    def __init__(self):
        self.source = SimpleNamespace(source_id="a", name="a", position=[0, 1, 5],
            rotation=[0, 0, 0], fov=60, transport=SimpleNamespace(value="virtual"))
        self.writes = 0
    def get(self, sid):
        return self.source if sid == "a" else None
    def status(self, sid):
        return SimpleNamespace(online=True)
    def get_program_source(self):
        return self.source
    def get_preview_source(self):
        return None
    def update_pose(self, sid, *, rotation, fov):
        self.source.rotation = list(rotation)
        self.source.fov = fov
        self.writes += 1
        return True

class BoundaryTests(unittest.TestCase):
    def test_manual_edit_revokes_operator(self):
        m = FakeManager()
        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
        c = op.assign("a", [ShotSpec("s", "scene", targets=[TargetSpec("actor")])])
        c._last_tick -= .05
        op.tick()
        self.assertGreater(m.writes, 0)
        before = m.writes
        m.source.rotation = [10, 20, 0]
        op.tick()
        self.assertNotIn("a", op.nodes)
        self.assertEqual(m.writes, before)

    def test_duplicate_assignment_rejected(self):
        m = FakeManager()
        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
        shot = ShotSpec("s", "scene", targets=[TargetSpec("actor")])
        original = op.assign("a", [shot])
        with self.assertRaises(ValueError):
            op.assign("a", [shot])
        self.assertIs(op.nodes["a"], original)

    def test_status_exception_releases_camera(self):
        m = FakeManager()
        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
        op.assign("a", [ShotSpec("s", "scene")])
        def broken(sid):
            raise RuntimeError("status unavailable")
        m.status = broken
        self.assertEqual(op.tick(), {})
        self.assertNotIn("a", op.nodes)

    def test_external_camera_rejected(self):
        m = FakeManager()
        m.source.transport.value = "ndi"
        op = AutonomousCameraOperator(m, scene(), pitch_sign=1)
        with self.assertRaises(ValueError):
            op.assign("a", [ShotSpec("s", "scene")])

if __name__ == "__main__":
    unittest.main()
