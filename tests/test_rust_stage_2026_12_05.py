"""The 2.5D stage: the host's placement matches the World Walker's rules, and the
recording rules for private rooms hold."""
import asyncio
import json
import os
import socket
from pathlib import Path

import pytest

from modules import rust_stage
from modules.cameras import CameraManager
from modules.rust_camera_runtime import RustCameraRuntime
from modules.rust_program_recorder import RustProgramRecorder
from modules.rust_stage import StageDirector, StageError, default_start, recording_rule, sizing_of
from modules.studio_progress import StudioProgressStore

ROOT = Path(__file__).resolve().parents[1]
WORLD = json.loads((ROOT / "static" / "world" / "world.json").read_text(encoding="utf-8"))
ROOMS = {r["id"]: r for r in WORLD["rooms"]}
GREEN = ROOMS["green_room"]["views"][0]


def director(tmp_path, recorder=None):
    runtime = RustCameraRuntime(CameraManager(), enabled=False, token="t")
    return StageDirector(runtime, tmp_path, recorder=recorder)


def test_green_room_matches_the_walker(tmp_path):
    # Read from the World Walker in Chrome on 2026-12-05: pos [642, 579.6], 411.709 px.
    stage, info = director(tmp_path).build({"room": "green_room"})
    assert default_start(GREEN) == pytest.approx([642, 579.6])
    performer = stage["performers"][0]
    assert performer["height_px"] == pytest.approx(411.709, abs=0.01)
    assert [performer["x"], performer["y"]] == pytest.approx([642, 579.6])
    assert info["recording"] == "with_permission" and info["performers"][0]["spot_from"] == "the picture's starting spot"
    assert Path(stage["plate"]).read_bytes().startswith(b"\x89PNG")
    assert Path(performer["model"]).name == "WalkingGirl.glb"


def test_saved_spot_and_size_adjustment_are_used_and_never_rewritten(tmp_path):
    store = StudioProgressStore(tmp_path)
    store.put("josie", {"room": "green_room", "view": "main", "pos": [685, 357],
                        "tune": {"green_room/main": {"mult": 1.5}}})
    before = store.path_for("josie").read_bytes()
    plain, _ = director(tmp_path).build({"room": "green_room", "performers": [{"pos": [685, 357]}]}, "someone-else")
    mine, info = director(tmp_path).build({"room": "green_room"}, "josie")
    assert [mine["performers"][0]["x"], mine["performers"][0]["y"]] == [685, 357]
    assert info["performers"][0]["spot_from"] == "your saved spot" and info["size_adjusted"]
    assert mine["performers"][0]["height_px"] == pytest.approx(plain["performers"][0]["height_px"] * 1.5)
    assert store.path_for("josie").read_bytes() == before


def test_cans_and_camera_adjustments_follow_the_walker():
    cans = {"fromCans": True, "canScale": [{"y": 100, "ppi": 2.0}]}
    assert sizing_of(GREEN, cans) == {"camera": None, "scale": [{"y": 100, "ppi": 2.0}]}
    assert sizing_of(GREEN, {"camera": {"horizon_y": 10, "eye_in": 90}, "mult": 3})["camera"] == {"horizon_y": 10, "eye_in": 30}
    assert sizing_of(GREEN, None)["camera"] == GREEN["camera"]


@pytest.mark.parametrize("request_,words", [
    ({"room": "nowhere"}, "no room"),
    ({"room": "palace_theater"}, "no picture"),
    ({"room": "green_room", "performers": [{"pos": [5, 5]}]}, "not on the floor"),
    ({"room": "green_room", "performers": [{"avatar": "nobody"}]}, "no avatar"),
    ({"room": "green_room", "performers": [{}, {"id": "two"}]}, "give two a spot"),
    ({"room": "green_room", "shots": {"rust_cam_1": "orbit"}}, "wide, medium or close"),
    ({"room": "green_room", "performers": [{"pos": [float("nan"), 500]}]}, "two numbers"),
])
def test_bad_requests_say_why(tmp_path, request_, words):
    with pytest.raises(StageError, match=words):
        director(tmp_path).build(request_)


def test_furniture_blocks_and_covers(tmp_path):
    table = next(o for o in GREEN["occluders"] if o["id"] == "coffee-table")
    xs, ys = zip(*table["footprint"])
    middle = [sum(xs) / len(xs), sum(ys) / len(ys)]
    with pytest.raises(StageError, match="furniture|floor"):
        director(tmp_path).build({"room": "green_room", "performers": [{"pos": middle}]})
    behind, _ = director(tmp_path).build({"room": "green_room", "performers": [{"pos": [864, 496]}]})
    assert table["points"] in behind["performers"][0]["occluders"]


def test_every_room_with_a_floor_can_be_staged(tmp_path):
    stage_director = director(tmp_path)
    for row in stage_director.rooms():
        stage, _ = stage_director.build({"room": row["room"], "view": row["view"]})
        assert stage["performers"][0]["height_px"] > 1, row


def test_recording_rules_hold_even_with_a_looser_privacy_table():
    class Loose:
        def room_policy(self, name):
            return {"recording": "allowed"}

    assert recording_rule(Loose(), ROOMS["dressing_room"]) == "never"
    assert recording_rule(Loose(), ROOMS["green_room"]) == "with_permission"
    assert recording_rule(Loose(), ROOMS["lobby"]) == "allowed"

    class Strict:
        def room_policy(self, name):
            return {"recording": "never" if name == "writers" else "allowed"}

    assert recording_rule(Strict(), ROOMS["writers_room"]) == "never"


def test_recorder_refuses_private_rooms_and_blackens_unknown_ones(tmp_path):
    runtime = RustCameraRuntime(CameraManager(), enabled=False, token="t")
    recorder = RustProgramRecorder(runtime, tmp_path, ffmpeg="ffmpeg")
    runtime.stage_info = {"recording": "never"}
    for permitted in (False, True):
        with pytest.raises(RuntimeError, match="dressing room"):
            asyncio.run(recorder.start(30, host_permission=permitted))
    runtime.stage_info = {"recording": "with_permission"}
    with pytest.raises(RuntimeError, match="permission"):
        asyncio.run(recorder.start(30))

    runtime.stage_rules.update({"a": "allowed", "g": "with_permission", "d": "never"})
    without, given = {"host_permission": False}, {"host_permission": True}
    assert recorder._may_record(None, without) and recorder._may_record("a", without)
    assert not recorder._may_record("g", without) and recorder._may_record("g", given)
    assert not recorder._may_record("d", given) and not recorder._may_record("never-heard-of-it", given)


def test_routes_exist_and_need_a_connected_renderer(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from modules.rust_camera_routes import create_rust_camera_router

    stage_director = director(tmp_path)
    app = FastAPI()
    app.include_router(create_rust_camera_router(stage_director.runtime, None, stage_director))
    client = TestClient(app)
    owner = {"X-Dev-Role": "owner"}
    base = "/api/camera/rust-control/stage"
    assert any(r["room"] == "green_room" for r in client.get(base + "/rooms", headers=owner).json()["rooms"])
    assert client.get(base, headers=owner).json() == {"stage": None, "error": None}
    assert client.post(base, headers=owner, json={"room": "nowhere"}).status_code == 422
    refused = client.post(base, headers=owner, json={"room": "green_room"})
    assert refused.status_code == 503 and "not connected" in refused.json()["detail"]
    assert client.delete(base, headers=owner).status_code == 503


# ── against the real renderer ───────────────────────────────────────────────
RENDERER = os.getenv("PUBCAST_TEST_RENDERER", "")
needs_renderer = pytest.mark.skipif(not (RENDERER and Path(RENDERER).is_file()),
                                    reason="needs PUBCAST_TEST_RENDERER built from this source")


@needs_renderer
def test_real_renderer_draws_the_room_and_keeps_the_old_one_on_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_RENDERER_BINARY", RENDERER)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    async def run():
        cameras = CameraManager()
        runtime = RustCameraRuntime(cameras, url=f"ws://127.0.0.1:{port}", enabled=True, token="t")
        await runtime.start()
        try:
            stage_director = StageDirector(runtime, tmp_path)
            await stage_director.set({"room": "green_room"})
            cameras.set_program_source("rust_cam_1")
            await asyncio.sleep(0.5)
            wide = (await runtime.snapshot())["frame"]
            assert wide["stage"] == runtime.stage_info["id"]
            assert (wide["width"], wide["height"]) == (640, 360)
            cameras.set_program_source("rust_cam_2")
            await asyncio.sleep(0.5)
            assert (await runtime.snapshot())["frame"]["sha256"] != wide["sha256"]

            kept = runtime.stage_info["id"]
            with pytest.raises(RuntimeError, match="no animation named"):
                await stage_director.set({"room": "lobby", "performers": [{"clip": "Moonwalk"}]})
            assert runtime.stage_info["id"] == kept
            assert (await runtime.snapshot())["frame"]["stage"] == kept

            # A restarted renderer gets the room back.
            await runtime.stop()
            await runtime.start()
            assert runtime.stage_error is None
            cameras.set_program_source("rust_cam_1")
            await asyncio.sleep(0.5)
            assert (await runtime.snapshot())["frame"]["stage"] == kept

            await stage_director.clear()
            assert runtime.stage_info is None
        finally:
            await runtime.stop()

    asyncio.run(run())
