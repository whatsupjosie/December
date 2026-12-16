"""Order-owned framing against the canonical runtime and camera manager.

The Rust readiness signal is a test fixture, not a live renderer acceptance test.
"""
import asyncio
from types import SimpleNamespace

import pytest

from modules.camera_cadet_runtime import CameraCadetRuntime, CadetAssignment
from modules.cameras import CameraSource, CameraTransport
from modules.cricket_cadets import DONE, FAILED, LET_GO, RUNNING, STOPPED, WAITING_FOR_CUE, read_lines
from tests.test_cricket_cadets import Rig, settle

SID = "rust_cam_1"
FRAME = "frame rust_cam_1 set1 mark1"

def setup(tmp_path):
    rig = Rig(tmp_path)
    rig.cameras.register(CameraSource(SID, SID, "set", "", CameraTransport.VOXEL_3D,
                                      "rust://" + SID, position=[0, 1, 5], rotation=[0, 180, 0]))
    stage = SimpleNamespace(scene=SimpleNamespace(scene_id="set1",
        scale_calibration=SimpleNamespace(meters_per_unit=1.0),
        blocking_marks=[SimpleNamespace(mark_id="mark1", position=[2, 2, 0])]))
    rust = SimpleNamespace(cadet_control_ready=lambda sid: True)
    runtime = CameraCadetRuntime(rig.cameras, stage, rust, enabled=True)
    runtime.start()
    rig.corps.frame = lambda sid, body, *, notify: runtime.assign_for_order(sid, CadetAssignment(**body), notify=notify)
    rig.corps.let_go_camera = runtime.release
    rig.corps.follower = runtime
    rig.corps.put_on("Pip", "switcher", "owner")
    return rig, runtime

async def assigned(runtime):
    for _ in range(200):
        if SID in runtime.status()["assignments"]:
            return
        await asyncio.sleep(.005)
    raise AssertionError("The framing assignment did not start")

def submit(rig, text):
    return rig.corps.give("Pip", "owner", read_lines(text), {}, 1, True)

async def clean(rig, runtime):
    await rig.corps.stop_all()
    await runtime.stop()

def test_frame_only_order_is_active_and_stop_releases_it(tmp_path):
    async def run():
        rig, runtime = setup(tmp_path)
        try:
            order = submit(rig, FRAME)
            await assigned(runtime)
            assert rig.corps.order(order["id"])["state"] == RUNNING
            rig.corps.halt("Pip", "owner")
            assert not runtime.status()["assignments"]
            assert rig.corps.order(order["id"])["state"] == STOPPED
        finally:
            await clean(rig, runtime)
    asyncio.run(run())

def test_manual_pose_takeover_revokes_frame_parent_order(tmp_path):
    async def run():
        rig, runtime = setup(tmp_path)
        try:
            order = submit(rig, FRAME + "\ncue")
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            src = rig.cameras.get(SID)
            assert rig.cameras.update_pose(SID, rotation=list(src.rotation))
            assert not runtime.status()["assignments"]
            assert rig.corps.order(order["id"])["state"] == LET_GO
        finally:
            await clean(rig, runtime)
    asyncio.run(run())

@pytest.mark.parametrize("fault", ["scene", "runtime"])
def test_frame_revocation_from_runtime_stops_parent_order(tmp_path, fault):
    async def run():
        rig, runtime = setup(tmp_path)
        try:
            order = submit(rig, FRAME + "\ncue")
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            if fault == "scene":
                runtime.stage.scene = None
                runtime.tick()
            else:
                await runtime.stop()
            assert not runtime.status()["assignments"]
            assert rig.corps.order(order["id"])["state"] == FAILED
        finally:
            await clean(rig, runtime)
    asyncio.run(run())

def test_failure_after_frame_releases_owned_camera(tmp_path):
    async def run():
        rig, runtime = setup(tmp_path)
        try:
            rig.refuse = ("cam_b", "injected refusal")
            submit(rig, FRAME + "\ntake cam_b")
            await settle(rig.corps, "Pip", {FAILED})
            assert not runtime.status()["assignments"]
        finally:
            await clean(rig, runtime)
    asyncio.run(run())

def test_explicit_release_finishes_and_unowned_release_is_refused(tmp_path):
    async def run():
        rig, runtime = setup(tmp_path)
        try:
            submit(rig, FRAME + "\nlet go " + SID)
            await settle(rig.corps, "Pip", {DONE})
            assert not runtime.status()["assignments"]
            runtime.assign(SID, CadetAssignment(scene_id="set1", mark_id="mark1"))
            submit(rig, "let go " + SID)
            await settle(rig.corps, "Pip", {FAILED})
            assert SID in runtime.status()["assignments"]
        finally:
            await clean(rig, runtime)
    asyncio.run(run())

def test_stale_frame_handle_cannot_release_new_standalone_assignment(tmp_path):
    async def run():
        rig, runtime = setup(tmp_path)
        try:
            request = CadetAssignment(scene_id="set1", mark_id="mark1")
            events = []
            release = runtime.assign_for_order(SID, request, notify=lambda *args: events.append(args))
            src = rig.cameras.get(SID)
            rig.cameras.update_pose(SID, rotation=list(src.rotation))
            assert len(events) == 1
            runtime.assign(SID, request)
            assert release("old cleanup") is False
            assert SID in runtime.status()["assignments"]
        finally:
            await clean(rig, runtime)
    asyncio.run(run())
