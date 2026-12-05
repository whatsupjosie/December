"""Native renderer control-plane regressions: acknowledgement is not frame proof."""
import asyncio
import json
import unittest

from modules.cameras import CameraManager
from modules.rust_camera_runtime import RustCameraRuntime


class EchoSocket:
    def __init__(self):
        self.last = {}
        self.reject = False
        self.wrong_camera = False
        self.wrong_request = False
        self.closed = False

    async def send(self, text):
        self.last = json.loads(text)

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
