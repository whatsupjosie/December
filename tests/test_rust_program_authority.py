"""Canonical native Program regressions; the socket emulates v1, not a GPU."""
import asyncio
import json
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.rust_camera_runtime import RustCameraRuntime, SNAPSHOT_PROTOCOL


class V1Socket:
    """Model the installed receiver's per-ID modes, including its duplicate-mode weakness."""
    def __init__(self):
        self.cameras = {}
        self.commands = []
        self.last = None
        self.closed = False
        self.snapshot_calls = 0
        self.snapshot_entered = asyncio.Event()
        self.snapshot_gate = None
        self.frame_override = {}
        self.reject_action = None
        self.max_programs = 0
        self.max_previews = 0

    async def send(self, text):
        self.last = json.loads(text)

    async def recv(self):
        req = self.last
        result = {"protocol": req["protocol"], "request_id": req["request_id"], "ok": True}
        if req["protocol"] == SNAPSHOT_PROTOCOL:
            self.snapshot_calls += 1
            self.snapshot_entered.set()
            if self.snapshot_gate is not None:
                await self.snapshot_gate.wait()
            program = next(((sid, c) for sid, c in self.cameras.items()
                            if c["mode"] == "Program"), None)
            if program is None:
                return json.dumps(dict(result, ok=False, error="no Program camera registered"))
            sid, c = program
            # Synthetic metadata only: no actual PNG or GPU proof is generated.
            frame = dict(camera_id=sid, camera_revision=c["revision"], **{})
            frame.update(self.frame_override)
            return json.dumps(dict(result, stage=3, frame_path_proven=True,
                camera=dict(camera_id=sid, mode=c["mode"], revision=c["revision"]), frame=frame))
        action = req["action"]
        if action == "key":
            # This legacy receiver deliberately has no raw camera-video service.
            return json.dumps(dict(result, ok=False, error="unsupported action"))
        self.commands.append(dict(req))
        if action == "hello":
            return json.dumps(result)
        sid, rev = req["camera_id"], req["revision"]
        result.update(camera_id=sid, revision=rev)
        previous = self.cameras.get(sid)
        if action == self.reject_action or (previous is not None and rev <= previous["revision"]):
            return json.dumps(dict(result, ok=False, error="rejected"))
        if action == "register":
            self.cameras[sid] = {"mode": "Donor", "revision": rev}
        elif previous is None:
            return json.dumps(dict(result, ok=False, error="camera not registered"))
        elif action == "set_mode":
            previous.update(mode=req["mode"], revision=rev)
        elif action == "update_pose":
            previous.update(revision=rev)
        else:
            return json.dumps(dict(result, ok=False, error="unsupported action"))
        self.cameras[sid].update({key: req[key] for key in ("position", "rotation", "fov", "focus") if key in req})
        self.max_programs = max(self.max_programs, sum(c["mode"] == "Program" for c in self.cameras.values()))
        self.max_previews = max(self.max_previews, sum(c["mode"] == "Preview" for c in self.cameras.values()))
        return json.dumps(result)

    async def close(self):
        self.closed = True


class NativeProgramAuthorityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.manager = CameraManager()
        self.manager.register(CameraSource("human", "Human", "set", "", CameraTransport.NDI, "ndi://human"))
        self.runtime = RustCameraRuntime(self.manager, token="test", enabled=True)
        self.a, self.b = "rust_cam_1", "rust_cam_2"
        self.manager.set_program_source(self.a)
        self.manager.set_preview_source(self.b)
        self.socket = V1Socket()
        await self.connect()

    async def connect(self):
        socket = self.socket

        class Connection:
            # websockets.connect supports both await and async-with. The control
            # connection and optional video probe must have separate sockets.
            def __await__(self):
                async def open_control():
                    return socket
                return open_control().__await__()

            async def __aenter__(self):
                self.probe = V1Socket()
                return self.probe

            async def __aexit__(self, *exc):
                await self.probe.close()

        def connect(url, **_options):
            return Connection()
        with patch.dict(sys.modules, {"websockets": SimpleNamespace(connect=connect)}):
            await self.runtime.start()

    async def asyncTearDown(self):
        await self.runtime.stop()

    async def flush(self):
        while self.runtime._tasks:
            await asyncio.gather(*tuple(self.runtime._tasks))
            await asyncio.sleep(0)

    def ids(self, mode):
        return {sid for sid, c in self.socket.cameras.items() if c["mode"] == mode}

    async def test_startup_reconciles_existing_program_and_preview(self):
        self.assertEqual(self.ids("Program"), {self.a})
        self.assertEqual(self.ids("Preview"), {self.b})
        self.assertFalse(self.runtime.status()["frame_path_proven"])
        frame = await self.runtime.snapshot()
        self.assertEqual(frame["frame"]["camera_id"], self.a)

    async def test_direct_program_cut_demotes_old_native_camera(self):
        self.manager.set_program_source(self.b)
        await self.flush()
        self.assertEqual(self.ids("Program"), {self.b})
        self.assertEqual(self.ids("Donor"), {self.a})
        self.assertEqual(self.ids("Preview"), set())
        self.assertEqual(self.socket.max_programs, 1)
        self.assertEqual((await self.runtime.snapshot())["frame"]["camera_id"], self.b)

    async def test_take_swaps_native_roles_without_duplicate_modes(self):
        self.assertTrue(self.manager.take())
        await self.flush()
        self.assertEqual(self.ids("Program"), {self.b})
        self.assertEqual(self.ids("Preview"), {self.a})
        self.assertEqual((self.socket.max_programs, self.socket.max_previews), (1, 1))

    async def test_non_native_program_demotes_native_and_rejects_snapshot(self):
        await self.runtime.snapshot()
        self.manager.set_program_source("human")
        await self.flush()
        self.assertEqual(self.ids("Program"), set())
        self.assertEqual(self.ids("Preview"), {self.b})
        calls = self.socket.snapshot_calls
        with self.assertRaisesRegex(RuntimeError, "not a native camera"):
            await self.runtime.snapshot()
        self.assertEqual(self.socket.snapshot_calls, calls)
        self.assertFalse(self.runtime.status()["frame_path_proven"])

    async def test_removed_program_invalidates_cached_proof_and_demotes_on_snapshot(self):
        await self.runtime.snapshot()
        self.assertTrue(self.runtime.status()["frame_path_proven"])
        self.manager.remove(self.a)
        self.assertFalse(self.runtime.status()["frame_path_proven"])
        with self.assertRaisesRegex(RuntimeError, "not a native camera"):
            await self.runtime.snapshot()
        self.assertEqual(self.ids("Program"), set())
        self.assertEqual(self.socket.cameras[self.a]["mode"], "Donor")

    async def test_same_camera_in_both_buses_stays_program(self):
        self.manager.set_preview_source(self.a)
        await self.flush()
        self.assertEqual(self.ids("Program"), {self.a})
        self.assertEqual(self.ids("Preview"), set())
        self.assertEqual((await self.runtime.snapshot())["frame"]["camera_id"], self.a)

    async def test_rapid_cuts_reconcile_latest_canonical_selection(self):
        for sid in [self.b, self.a, "human", self.b, self.a]:
            self.manager.set_program_source(sid)
        frame = await self.runtime.snapshot()
        await self.flush()
        self.assertEqual(frame["frame"]["camera_id"], self.a)
        self.assertEqual(self.ids("Program"), {self.a})
        self.assertEqual(self.socket.max_programs, 1)

    async def test_pose_update_invalidates_old_proof_and_snapshot_uses_latest_revision(self):
        old = await self.runtime.snapshot()
        self.manager.update_pose(self.a, rotation=[1, 190, 3], fov=42, focus=4)
        self.assertFalse(self.runtime.status()["frame_path_proven"])
        frame = await self.runtime.snapshot()
        await self.flush()
        self.assertGreater(frame["frame"]["camera_revision"], old["frame"]["camera_revision"])
        self.assertEqual(self.socket.cameras[self.a]["rotation"], [1, 190, 3])
        self.assertEqual(self.socket.cameras[self.a]["fov"], 42)
        self.assertEqual(self.socket.cameras[self.a]["focus"], 4)

    async def test_snapshot_rejects_wrong_frame_id_or_revision(self):
        for override in [{"camera_id": self.b}, {"camera_revision": 1}]:
            self.socket.frame_override = override
            with self.assertRaisesRegex(RuntimeError, "identity or revision"):
                await self.runtime.snapshot()
            self.assertIsNone(self.runtime.last_snapshot)
            self.assertFalse(self.runtime.status()["frame_path_proven"])
        self.socket.frame_override = {}
        self.assertEqual((await self.runtime.snapshot())["frame"]["camera_id"], self.a)

    async def test_cut_away_and_back_during_readback_rejects_old_epoch(self):
        self.socket.snapshot_gate = asyncio.Event()
        task = asyncio.create_task(self.runtime.snapshot())
        await asyncio.wait_for(self.socket.snapshot_entered.wait(), timeout=1)
        self.manager.set_program_source(self.b)
        self.manager.set_program_source(self.a)
        self.socket.snapshot_gate.set()
        with self.assertRaisesRegex(RuntimeError, "changed during native frame readback"):
            await task
        await self.flush()
        self.assertFalse(self.runtime.status()["frame_path_proven"])
        self.assertEqual((await self.runtime.snapshot())["frame"]["camera_id"], self.a)

    async def test_rejected_demotion_fails_closed(self):
        await self.runtime.snapshot()
        self.socket.reject_action = "set_mode"
        self.manager.set_program_source(self.b)
        await self.flush()
        self.assertIsNotNone(self.runtime.status()["camera_control_fault"])
        self.assertFalse(self.runtime.status()["frame_path_proven"])
        with self.assertRaisesRegex(RuntimeError, "unavailable or unhealthy"):
            await self.runtime.snapshot()

    async def test_reconnect_reconciles_known_slots(self):
        self.manager.set_program_source(self.b)
        await self.flush()
        await self.runtime.stop()
        self.manager.set_program_source(self.a)
        await self.connect()
        self.assertEqual(self.ids("Program"), {self.a})
        self.assertEqual(self.ids("Preview"), {self.b})
        self.assertEqual((await self.runtime.snapshot())["frame"]["camera_id"], self.a)
