"""Native renderer control-plane regressions: acknowledgement is not frame proof."""
import asyncio
import json
import unittest

from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.rust_camera_runtime import RustCameraRuntime


class EchoSocket:
    def __init__(self):
        self.last = {}
        self.reject = False
        self.wrong_camera = False
        self.wrong_request = False
        self.closed = False
        self.sent = []

    async def send(self, text):
        self.last = json.loads(text)
        self.sent.append(self.last)

    async def recv(self):
        req = self.last
        return json.dumps(dict(protocol=req["protocol"],
            request_id="wrong" if self.wrong_request else req["request_id"],
            camera_id="wrong" if self.wrong_camera else req.get("camera_id"),
            revision=req.get("revision"), ok=not self.reject))

    async def close(self):
        self.closed = True


class RendererControlGateTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.manager = CameraManager()
        self.runtime = RustCameraRuntime(self.manager, token="test", enabled=True)
        self.socket = EchoSocket()
        self.runtime._ws = self.socket
        self.runtime._sub = self.manager.subscribe(self.runtime._on_camera_event)
        self.source = self.manager.get("rust_cam_1")

    async def asyncTearDown(self):
        await self.runtime.stop()

    async def test_connection_alone_is_not_registration(self):
        self.assertFalse(self.runtime.cadet_control_ready(self.source.source_id))
        ack = await self.runtime._register(self.source)
        self.assertTrue(ack["ok"])
        self.assertTrue(self.runtime.cadet_control_ready(self.source.source_id))
        self.assertFalse(self.runtime.status()["frame_path_proven"])

    async def test_rejected_command_disables_cadet_control(self):
        await self.runtime._register(self.source)
        self.socket.reject = True
        ack = await self.runtime._request("update_pose",
            camera_id=self.source.source_id, revision=self.runtime._revision())
        self.assertFalse(ack["ok"])
        self.assertFalse(self.runtime.cadet_control_ready(self.source.source_id))

    async def test_wrong_camera_ack_never_registers(self):
        self.socket.wrong_camera = True
        ack = await self.runtime._register(self.source)
        self.assertFalse(ack["ok"])
        self.assertFalse(self.runtime.cadet_control_ready(self.source.source_id))

    async def test_mismatched_request_closes_and_invalidates_socket(self):
        await self.runtime._register(self.source)
        self.socket.wrong_request = True
        with self.assertRaises(RuntimeError):
            await self.runtime._request("status")
        self.assertTrue(self.socket.closed)
        self.assertFalse(self.runtime.cadet_control_ready(self.source.source_id))

    async def test_cancellation_during_receive_discards_ambiguous_socket(self):
        await self.runtime._register(self.source)
        waiting = asyncio.Event()
        async def blocked():
            waiting.set()
            await asyncio.Future()
        self.socket.recv = blocked
        task = asyncio.create_task(self.runtime._request("status"))
        await asyncio.wait_for(waiting.wait(), timeout=1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(self.socket.closed)
        self.assertFalse(self.runtime.cadet_control_ready(self.source.source_id))


class NewestStateMirrorTests(unittest.IsolatedAsyncioTestCase):
    """The renderer keeps only the latest state per camera, so only the latest is ever sent."""

    async def asyncSetUp(self):
        self.manager = CameraManager()
        self.manager.register(CameraSource("human", "Human", "set", "", CameraTransport.VIRTUAL, "virtual://human"))
        self.runtime = RustCameraRuntime(self.manager, token="test", enabled=True)
        self.socket = EchoSocket()
        self.runtime._ws = self.socket
        self.runtime._sub = self.manager.subscribe(self.runtime._on_camera_event)
        async with self.runtime._state_lock:        # what start() does: register the fleet
            await self.runtime._reconcile_cameras()
        self.socket.sent.clear()

    async def asyncTearDown(self):
        await self.runtime.stop()

    async def drain(self):
        while self.runtime._tasks:
            await asyncio.gather(*list(self.runtime._tasks))

    def sent(self, action, camera_id="rust_cam_1"):
        return [m for m in self.socket.sent if m["action"] == action and m.get("camera_id") == camera_id]

    async def test_burst_of_moves_sends_only_the_newest_pose(self):
        for step in range(30):
            self.manager.update_pose("rust_cam_1", rotation=[0, 180 - step, 0])
        self.assertEqual(len(self.runtime._tasks), 1)   # one sender, not thirty queued orders
        await self.drain()
        poses = self.sent("update_pose")
        self.assertLessEqual(len(poses), 2)
        self.assertEqual(poses[-1]["rotation"], [0, 151, 0])
        revisions = [m["revision"] for m in self.socket.sent]
        self.assertEqual(revisions, sorted(revisions))  # the receiver rejects non-increasing revisions

    async def test_three_hundred_rapid_moves_leave_at_most_one_waiting_task(self):
        """The plan's own measure (START_HERE/CRICKET_CADETS_PLAN_2026-12-13.md, step 1b)."""
        most = 0
        for step in range(300):
            self.manager.update_pose("rust_cam_1", rotation=[0, (step % 90) + 1, 0])
            most = max(most, len(self.runtime._tasks))
        self.assertLessEqual(most, 1)
        await self.drain()
        self.assertEqual(self.sent("update_pose")[-1]["rotation"], [0, 30, 0])   # step 299: the newest

    async def test_cut_away_tells_the_old_program_camera(self):
        self.manager.set_program_source("rust_cam_1")
        await self.drain()
        self.assertEqual(self.sent("set_mode")[-1]["mode"], "Program")
        self.manager.set_program_source("human")
        await self.drain()
        self.assertEqual(self.sent("set_mode")[-1]["mode"], "Donor")

    async def test_take_reports_both_rust_cameras_current_modes(self):
        self.manager.set_program_source("rust_cam_1")
        self.manager.set_preview_source("rust_cam_2")
        await self.drain()
        self.manager.take()
        await self.drain()
        self.assertEqual(self.sent("set_mode")[-1]["mode"], "Preview")
        self.assertEqual(self.sent("set_mode", "rust_cam_2")[-1]["mode"], "Program")

    async def test_non_rust_cameras_create_no_renderer_work(self):
        self.manager.update_pose("human", rotation=[1, 2, 3])
        self.assertFalse(self.runtime._tasks)
        self.assertFalse(self.runtime.camera_mirror_busy())

    async def test_a_cut_during_a_pose_send_is_not_lost(self):
        self.manager.update_pose("rust_cam_1", fov=40)
        await asyncio.sleep(0)                       # sender is now mid-send
        self.manager.set_program_source("rust_cam_1")
        await self.drain()
        last = self.socket.sent[-1]
        self.assertEqual((last["action"], last["mode"], last["fov"]), ("set_mode", "Program", 40))
        self.assertFalse(self.runtime.camera_mirror_busy())
