"""Mounted rehearsal runtime: one canonical camera registry and manual takeover."""
import unittest
from fastapi import HTTPException
from types import SimpleNamespace

from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.camera_cadet_runtime import CameraCadetRuntime, CadetAssignment, require_authenticated_owner


class CameraCadetRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.manager = CameraManager()
        for sid, transport, endpoint in (
            ("human", CameraTransport.VIRTUAL, ""),
            ("rust_cam_1", CameraTransport.VOXEL_3D, "rust://rust_cam_1"),
        ):
            self.manager.register(CameraSource(sid, sid, "set", "", transport, endpoint,
                position=[0, 1, 5], rotation=[0, 180, 7]))
        self.manager.set_program_source("human")
        self.manager.set_preview_source("rust_cam_1")
        self.manifest = SimpleNamespace(scene_id="set1",
            scale_calibration=SimpleNamespace(meters_per_unit=1.0),
            blocking_marks=[SimpleNamespace(mark_id="mark1", position=[2, 2, 0])])
        self.stage = SimpleNamespace(scene=self.manifest)
        self.rust = SimpleNamespace(cadet_control_ready=lambda sid: True, camera_mirror_busy=lambda: False)
        self.runtime = CameraCadetRuntime(self.manager, self.stage, self.rust, enabled=True)
        self.runtime.start()
        self.request = CadetAssignment(scene_id="set1", mark_id="mark1")

    async def asyncTearDown(self):
        await self.runtime.stop()

    def tick(self, count=10):
        for _ in range(count):
            for node in self.runtime.operator.nodes.values():
                node._last_tick -= 1/30
            self.runtime.tick()

    async def test_parallel_rehearsal_and_native_axes(self):
        self.runtime.assign("rust_cam_1", self.request)
        self.tick(20)
        src = self.manager.get("rust_cam_1")
        self.assertEqual(src.position, [0, 1, 5])
        self.assertEqual(src.rotation[2], 7)
        self.assertGreater(src.rotation[0], 0)  # Target is above camera.
        self.assertLess(src.rotation[1], 180)  # Native +X target, -Z forward.
        self.assertEqual(self.manager.get_program_source().source_id, "human")
        self.assertEqual(self.manager.get_preview_source().source_id, "rust_cam_1")

    async def test_idempotent_manual_command_releases(self):
        self.runtime.assign("rust_cam_1", self.request)
        self.tick()
        source = self.manager.get("rust_cam_1")
        old = list(source.rotation)
        self.manager.update_pose(source.source_id, rotation=old)
        self.assertFalse(self.runtime.status()["assignments"])
        self.tick()
        self.assertEqual(source.rotation, old)

    async def test_scene_reload_revokes_assignment(self):
        self.runtime.assign("rust_cam_1", self.request)
        self.stage.scene = None
        self.tick()
        self.assertFalse(self.runtime.status()["assignments"])

    async def test_disconnected_and_private_sources_are_refused(self):
        self.manager.get("rust_cam_1").is_private = True
        with self.assertRaises(ValueError):
            self.runtime.assign("rust_cam_1", self.request)
        self.rust.cadet_control_ready = lambda sid: False
        with self.assertRaises(RuntimeError):
            self.runtime.assign("rust_cam_1", self.request)

    async def test_disabled_runtime_cannot_assign(self):
        await self.runtime.stop()
        with self.assertRaises(RuntimeError):
            self.runtime.assign("rust_cam_1", self.request)

    async def test_invalid_command_is_atomic_and_does_not_release(self):
        sid = "rust_cam_1"
        self.runtime.assign(sid, self.request)
        src = self.manager.get(sid)
        old = (list(src.position), list(src.rotation), src.fov)
        revision = self.manager.pose_command_revision(sid)
        with self.assertRaises(ValueError):
            self.manager.update_pose(sid, position=[5, 6, 7], fov=999)
        self.assertEqual((src.position, src.rotation, src.fov), old)
        self.assertEqual(self.manager.pose_command_revision(sid), revision)
        self.assertIn(sid, self.runtime.status()["assignments"])

    async def test_lost_renderer_ack_revokes_before_next_pose(self):
        sid = "rust_cam_1"
        self.runtime.assign(sid, self.request)
        self.tick()
        old = list(self.manager.get(sid).rotation)
        self.rust.cadet_control_ready = lambda sid: False
        self.tick()
        self.assertNotIn(sid, self.runtime.status()["assignments"])
        self.assertEqual(self.manager.get(sid).rotation, old)

    async def test_lost_observer_still_revokes_on_manual_generation(self):
        sid = "rust_cam_1"
        self.runtime.assign(sid, self.request)
        self.manager.unsubscribe_pose_intent(self.runtime._sub)
        old = list(self.manager.get(sid).rotation)
        self.manager.update_pose(sid, rotation=old)
        self.tick()
        self.assertNotIn(sid, self.runtime.status()["assignments"])
        self.assertEqual(self.manager.get(sid).rotation, old)

    async def test_owner_dependency_fails_closed_even_in_relaxed_mode(self):
        for identity, code in [({"authenticated": False, "role": "owner"}, 401),
                               ({"authenticated": True, "role": "mod"}, 403)]:
            with self.assertRaises(HTTPException) as exc:
                await require_authenticated_owner(identity)
            self.assertEqual(exc.exception.status_code, code)
        owner = {"authenticated": True, "role": "owner"}
        self.assertEqual(await require_authenticated_owner(owner), owner)

    async def test_restart_releases_all_old_assignments(self):
        self.runtime.assign("rust_cam_1", self.request)
        await self.runtime.stop()
        self.runtime.start()
        self.assertEqual(self.runtime.status()["assignments"], {})
        self.assertTrue(self.runtime.status()["running"])

    async def test_cadet_never_waits_on_renderer_or_other_cameras(self):
        sid = "rust_cam_1"
        self.rust.camera_mirror_busy = lambda *a: True   # even if the bridge reports work in flight
        self.runtime.assign(sid, self.request)
        before = list(self.manager.get(sid).rotation)
        self.manager.update_pose("human", rotation=[9, 9, 9])   # another camera moving
        self.tick(10)
        self.assertNotEqual(self.manager.get(sid).rotation, before)
        self.assertIn(sid, self.runtime.status()["assignments"])


class CameraFollowsAPersonTests(unittest.IsolatedAsyncioTestCase):
    """The plan, step 3: a camera follows a person who moves; lost, it holds, then widens and says so; a hand on the
    camera, a private room or "don't film me" ends it at once."""

    async def asyncSetUp(self):
        self.manager = CameraManager()
        self.manager.register(CameraSource("rust_cam_1", "rust_cam_1", "set", "", CameraTransport.VOXEL_3D,
                                           "rust://rust_cam_1", position=[0, 1.6, 6], rotation=[0, 180, 0]))
        self.manifest = SimpleNamespace(scene_id="set1", scale_calibration=SimpleNamespace(meters_per_unit=1.0),
                                        blocking_marks=[])
        self.stage = SimpleNamespace(scene=self.manifest)
        self.rust = SimpleNamespace(cadet_control_ready=lambda sid: True, camera_mirror_busy=lambda: False)
        self.now = [100.0]
        self.runtime = CameraCadetRuntime(self.manager, self.stage, self.rust, enabled=True, clock=lambda: self.now[0])
        self.runtime.start()
        self.where = ("ok", (2.0, 1.0, 0.0), "")
        self.news = []

    async def asyncTearDown(self):
        await self.runtime.stop()

    def tick(self, count=10, seconds=0.0):
        for _ in range(count):
            self.now[0] += seconds / count
            for node in self.runtime.operator.nodes.values():
                node._last_tick -= 1 / 30
            self.runtime.tick()

    def follow(self):
        return self.runtime.follow("rust_cam_1", "dana", "Dana", lambda: self.where,
                                   notify=lambda sid, what, words: self.news.append((what, words)))

    async def test_the_camera_turns_to_where_the_person_is_now(self):
        self.follow()
        self.tick(30)
        yaw_left = self.manager.get("rust_cam_1").rotation[1]
        self.where = ("ok", (-2.0, 1.0, 0.0), "")           # Dana walks across the stage
        self.tick(60)
        yaw_right = self.manager.get("rust_cam_1").rotation[1]
        self.assertNotAlmostEqual(yaw_left, yaw_right, places=1)
        self.assertEqual(self.runtime.following("rust_cam_1"), "dana")
        status = self.runtime.status()
        self.assertTrue(status["live_performer_tracking"])
        self.assertFalse(status["rendered_picture_checked"])

    async def test_lost_holds_then_widens_and_says_so_found_comes_back(self):
        self.follow()
        self.tick(5)
        self.where = ("lost", None, "Dana can't be seen.")
        self.tick(2, seconds=0.5)
        self.assertEqual([w for w, _ in self.news], ["lost"])
        self.tick(4, seconds=2.0)
        self.assertEqual([w for w, _ in self.news], ["lost", "widened"])
        self.assertGreaterEqual(self.runtime.lost_for("rust_cam_1"), 1.5)
        self.where = ("ok", (1.0, 1.0, 0.0), "")
        self.tick(2)
        self.assertEqual(self.news[-1][0], "found")
        self.assertEqual(self.runtime.lost_for("rust_cam_1"), 0.0)

    async def test_a_hand_on_the_camera_or_a_private_room_ends_it_at_once(self):
        self.follow()
        self.tick(5)
        source = self.manager.get("rust_cam_1")
        self.manager.update_pose(source.source_id, rotation=list(source.rotation))
        self.assertEqual(self.news[-1], ("ended", "Someone moved the camera by hand."))
        self.assertIsNone(self.runtime.following("rust_cam_1"))
        self.follow()
        self.where = ("end", None, "Dana is in a private room.")
        self.tick(1)
        self.assertEqual(self.news[-1], ("ended", "Dana is in a private room."))
        self.assertIsNone(self.runtime.following("rust_cam_1"))

    async def test_nobody_on_the_stage_is_refused_before_the_camera_moves(self):
        self.where = ("lost", None, "Dana isn't on the stage.")
        before = list(self.manager.get("rust_cam_1").rotation)
        with self.assertRaises(ValueError):
            self.follow()
        self.assertEqual(self.manager.get("rust_cam_1").rotation, before)
        self.where = ("ok", (2.0, 1.0, 0.0), "")
        self.follow()
        with self.assertRaises(ValueError):                  # one driver per camera
            self.follow()
