"""Vision system works with the room's own cameras (piece 19).

The vision routes now run on modules/vision.py. These tests check what the
older pubcast_vision_integration.py could not do: see the room's cameras,
refuse a camera that does not exist, move the room's Program when the vision
system switches, and keep capturing frames while a broadcast is on.
"""
from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.cameras import create_default_cameras
from modules.pubcast_vision_routes import create_vision_router
from modules.vision import PubcastVisionManager, StreamQuality


def _manager(tmp_path: Path):
    cams = create_default_cameras()
    return cams, PubcastVisionManager(camera_manager=cams, data_dir=tmp_path)


def test_vision_sees_the_room_cameras(tmp_path):
    cams, vm = _manager(tmp_path)
    room = {source.source_id for source in cams.list_sources()}
    assert room and set(vm.vision_cameras) == room
    assert vm.primary_camera == cams.get_program_source().source_id
    status = vm.get_all_cameras_status()
    assert status["camera_count"] == len(room)
    assert "frames_captured" in status and "broadcasts_started" in status


def test_switch_moves_room_program_and_refuses_unknown(tmp_path):
    cams, vm = _manager(tmp_path)
    app = FastAPI()
    app.include_router(create_vision_router(vm))
    client = TestClient(app)
    before = cams.get_program_source().source_id
    other = next(cid for cid in vm.vision_cameras if cid != before)

    r = client.post("/api/vision/broadcast/camera/switch", json={"camera_id": "nope"})
    assert r.status_code == 404
    assert cams.get_program_source().source_id == before

    r = client.post("/api/vision/broadcast/camera/switch", json={"camera_id": other})
    assert r.status_code == 200
    assert cams.get_program_source().source_id == other
    assert vm.primary_camera == other


def test_registered_camera_joins_the_room(tmp_path):
    cams, vm = _manager(tmp_path)
    ok = asyncio.run(vm.register_vision_camera({"camera_id": "cam_test", "position_z": -4.0}))
    assert ok
    assert cams.get("cam_test") is not None
    assert "cam_test" in vm.vision_cameras


def test_broadcast_keeps_capturing_until_stopped(tmp_path):
    cams, vm = _manager(tmp_path)
    vm.update_scene_objects([{"id": "pete", "type": "avatar", "x": 0, "y": 1.6, "z": 0}])

    async def run():
        vm.start_broadcast(StreamQuality.HIGH)
        start = vm.frames_captured
        await asyncio.sleep(0.6)
        during = vm.frames_captured - start
        vm.stop_broadcast()
        await asyncio.sleep(0)
        stopped_at = vm.frames_captured
        await asyncio.sleep(0.4)
        return during, vm.frames_captured - stopped_at

    during, after = asyncio.run(run())
    assert during > 0
    assert after == 0
    assert vm.is_broadcasting is False


def test_screen_position_follows_camera_aim(tmp_path):
    cams, vm = _manager(tmp_path)
    bot = next(iter(vm.vision_cameras.values()))
    bot.position.x, bot.position.y, bot.position.z = 0.0, 0.0, 0.0
    bot.rotation.x, bot.rotation.y = 0.0, 30.0
    import math
    target = {"id": "pete", "type": "avatar", "x": math.sin(math.radians(30)) * 5,
              "y": 0.0, "z": math.cos(math.radians(30)) * 5}
    visible = bot.capture_visible_objects([target])
    assert len(visible) == 1
    sx, sy = visible[0].screen_position
    assert abs(sx) < 1e-6 and abs(sy) < 1e-6
