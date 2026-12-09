"""The 2.5D stage: the host's placement matches the World Walker's rules, and the
recording rules for private rooms hold."""
import asyncio
import json
import os
import socket
from pathlib import Path

import pytest

from modules import native_video, rust_stage
from modules.cameras import CameraManager
from modules.rust_camera_runtime import RustCameraRuntime
from modules.rust_program_recorder import RustProgramRecorder
from modules.rust_stage import StageDirector, StageError, default_start, recording_rule, sizing_of
from modules.studio_progress import StudioProgressStore

ROOT = Path(__file__).resolve().parents[1]
WORLD = json.loads((ROOT / "static" / "world" / "world.json").read_text(encoding="utf-8"))
ROOMS = {r["id"]: r for r in WORLD["rooms"]}
GREEN = ROOMS["green_room"]["views"][0]


@pytest.fixture(autouse=True)
def _reset_native_video():
    native_video.clear_provider()
    native_video.set_room_source(None)
    yield
    native_video.clear_provider()
    native_video.set_room_source(None)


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
    runtime.stage_error = None  # the following room policies stand for confirmed renderer acknowledgements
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


@pytest.mark.parametrize("action", ["set", "clear"])
def test_new_take_is_refused_while_the_renderer_changes_rooms(action):
    """The old room must not authorize raw camera recording while its replacement is unconfirmed."""
    runtime = RustCameraRuntime(CameraManager(), enabled=True, token="t")
    runtime.status = lambda: {"connected": True}
    runtime.stage_info = {"room": "lobby", "recording": "allowed"}

    async def scenario():
        sent, answer = asyncio.Event(), asyncio.Event()

        async def send(*args):
            sent.set()
            await answer.wait()

        runtime._send_stage = send
        operation = (runtime.set_stage({"id": "private"}, {"room": "dressing_room", "recording": "never"})
                     if action == "set" else runtime.clear_stage())
        task = asyncio.create_task(operation)
        try:
            await asyncio.wait_for(sent.wait(), 1)
            with pytest.raises(PermissionError, match="not confirmed"):
                native_video.check_room(host_override=True)
        finally:
            answer.set()
            await task
        assert runtime.stage_error is None

    asyncio.run(scenario())


@pytest.mark.parametrize("action", ["set", "clear"])
@pytest.mark.parametrize("previous_doubt", [None, "an earlier room change was not confirmed"])
def test_definite_room_refusal_restores_the_previous_certainty(action, previous_doubt):
    from modules.rust_camera_runtime import StageRefused

    runtime = RustCameraRuntime(CameraManager(), enabled=True, token="t")
    runtime.status = lambda: {"connected": True}
    previous = {"room": "lobby", "recording": "allowed"}
    runtime.stage_info, runtime.stage_error = previous, previous_doubt

    async def refuse(*args):
        assert "not confirmed" in runtime.stage_error
        raise StageRefused("the room was rejected")

    runtime._send_stage = refuse
    operation = (runtime.set_stage({"id": "private"}, {"room": "dressing_room", "recording": "never"})
                 if action == "set" else runtime.clear_stage())
    with pytest.raises(StageRefused):
        asyncio.run(operation)
    assert runtime.stage_info is previous
    assert runtime.stage_error == previous_doubt


@pytest.mark.parametrize("second_action", ["set", "clear"])
def test_overlapping_room_changes_are_refused_without_clearing_pending_doubt(second_action):
    runtime = RustCameraRuntime(CameraManager(), enabled=True, token="t")
    runtime.status = lambda: {"connected": True}
    stage, info = {"id": "lobby"}, {"room": "lobby", "recording": "allowed"}

    async def scenario():
        sent, answer = asyncio.Event(), asyncio.Event()
        requests = []

        async def send(action, change):
            requests.append((action, change))
            sent.set()
            await answer.wait()

        runtime._send_stage = send
        original = asyncio.create_task(runtime.set_stage(stage, info))
        try:
            await asyncio.wait_for(sent.wait(), 1)
            with pytest.raises(RuntimeError, match="in progress"):
                if second_action == "set":
                    await runtime.set_stage({"id": "private"}, {"room": "dressing_room", "recording": "never"})
                else:
                    await runtime.clear_stage()
            assert requests == [("set", stage)]
            with pytest.raises(PermissionError, match="not confirmed"):
                native_video.check_room(host_override=True)
        finally:
            answer.set()
            await original
        assert runtime.stage_info is info and runtime.stage_error is None

    asyncio.run(scenario())


def test_cancelled_room_change_keeps_recording_refused_until_reconfirmed():
    runtime = RustCameraRuntime(CameraManager(), enabled=True, token="t")
    runtime.status = lambda: {"connected": True}
    runtime.stage_info = {"room": "lobby", "recording": "allowed"}

    async def scenario():
        sent = asyncio.Event()

        async def no_answer(*args):
            sent.set()
            await asyncio.Event().wait()

        runtime._send_stage = no_answer
        operation = asyncio.create_task(runtime.set_stage(
            {"id": "private"}, {"room": "dressing_room", "recording": "never"}))
        await asyncio.wait_for(sent.wait(), 1)
        operation.cancel()
        with pytest.raises(asyncio.CancelledError):
            await operation
        with pytest.raises(PermissionError, match="not confirmed"):
            native_video.check_room(host_override=True)

        async def confirmed(*args):
            pass

        runtime._send_stage = confirmed
        await runtime.set_stage({"id": "lobby"}, {"room": "lobby", "recording": "allowed"})
        native_video.check_room(host_override=False)

    asyncio.run(scenario())


@pytest.mark.parametrize("state", ["countdown", "active", "paused"])
def test_shared_rust_take_keeps_room_privacy_until_it_stops(tmp_path, state):
    from types import SimpleNamespace
    from modules.cameras import CameraSource, CameraTransport

    runtime = RustCameraRuntime(CameraManager(), enabled=False, token="t")
    runtime.cameras.register(CameraSource("rust", "Rust", "lobby", "", CameraTransport.VOXEL_3D, "rust://rust"))
    session = SimpleNamespace(state=state, sources=["rust"], host_override=False, session_id="take")
    recording = SimpleNamespace(cameras=runtime.cameras, list_sessions=lambda: [session])
    stage = StageDirector(runtime, tmp_path, recording=recording)
    assert stage._rust_take_refusing("never") == "take"
    assert stage._rust_take_refusing("with_permission") == "take"
    session.host_override = True
    assert stage._rust_take_refusing("with_permission") is None
    assert stage._rust_take_refusing("never") == "take"
    session.state = "stopped"
    assert stage._rust_take_refusing("never") is None


@pytest.mark.parametrize("cancelled", [False, True])
def test_runtime_stop_releases_every_resource_when_recorder_finalization_fails(cancelled):
    from types import SimpleNamespace

    cameras = CameraManager()
    runtime = RustCameraRuntime(cameras, enabled=True, token="t")
    observed = {"socket_closed": False, "renderer_stopped": False}
    failure = asyncio.CancelledError("recording stop cancelled") if cancelled else OSError("summary storage failed")

    async def scenario():
        async def fail():
            raise failure

        async def close():
            observed["socket_closed"] = True

        async def stop_renderer():
            observed["renderer_stopped"] = True

        runtime.recorder = SimpleNamespace(stop=fail)
        runtime._ws = SimpleNamespace(close=close)
        runtime._sub = cameras.subscribe(runtime._on_camera_event)
        runtime._stop_local_renderer = stop_renderer
        task = asyncio.create_task(asyncio.Event().wait())
        runtime._tasks.add(task)
        runtime._reconciler, runtime._mirror_dirty = task, True
        with pytest.raises(type(failure)) as caught:
            await runtime.stop()
        assert caught.value is failure
        assert observed == {"socket_closed": True, "renderer_stopped": True}
        assert runtime._sub is None and runtime._ws is None
        assert runtime._reconciler is None and not runtime._mirror_dirty
        assert task.cancelled()

    asyncio.run(scenario())


@pytest.mark.parametrize("connection", ["existing", "fresh", "restore"])
def test_connection_does_not_treat_an_unconfirmed_room_as_blank(tmp_path, monkeypatch, connection):
    from types import SimpleNamespace
    import websockets
    from modules.recording import RecordingService

    runtime = RustCameraRuntime(CameraManager(), enabled=True, token="t")
    actions, connections = [], []
    if connection == "restore":
        runtime._stage = {"id": "known"}
        runtime.stage_info = {"room": "lobby", "recording": "allowed"}

    async def close():
        pass

    async def connect(*args, **kwargs):
        connections.append(True)
        if connection == "fresh" and len(connections) == 1:
            raise OSError("no renderer yet")
        return SimpleNamespace(close=close)

    async def launch():
        runtime._renderer_process = SimpleNamespace(returncode=None)

    async def stop_renderer():
        runtime._renderer_process = None

    async def hello(*args):
        return {"ok": True}

    async def reconcile():
        pass

    async def open_video():
        native_video.set_provider({"ok": True, "host": "127.0.0.1", "port": 12345,
                                   "key": "k" * 64, "header": "x-pubcast-video-key"})
        # A key is merely transport access. It does not confirm what room is being drawn.
        with pytest.raises(PermissionError, match="not.*confirmed"):
            native_video.check_room(host_override=True)

    async def stage(action, value):
        actions.append(action)
        with pytest.raises(PermissionError, match="not.*confirmed"):
            native_video.check_room(host_override=True)

    monkeypatch.setattr(websockets, "connect", connect)
    runtime._start_local_renderer, runtime._stop_local_renderer = launch, stop_renderer
    runtime._request, runtime._reconcile_cameras = hello, reconcile
    runtime._open_video, runtime._send_stage = open_video, stage

    async def scenario():
        try:
            await runtime.start()
            if connection == "existing":
                assert actions == [], "attaching must not clear someone else's room"
                service = RecordingService(base_dir=tmp_path, cameras=runtime.cameras)
                with pytest.raises(PermissionError, match="not.*confirmed"):
                    service._validate_sources(["rust_cam_1"], host_override=True)
                with pytest.raises(RuntimeError, match="not known"):
                    await RustProgramRecorder(runtime, tmp_path).start()
                await runtime.clear_stage()
                assert actions == ["clear"]
            else:
                assert actions == (["set"] if connection == "restore" else [])
            native_video.check_room(host_override=False)
        finally:
            await runtime.stop()

    asyncio.run(scenario())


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
    status = client.get(base, headers=owner).json()
    assert status["stage"] is None and "not been confirmed" in status["error"]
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


@needs_renderer
def test_attaching_to_an_existing_private_stage_keeps_it_private_and_untouched(tmp_path, monkeypatch):
    from modules.recording import RecordingService

    monkeypatch.setenv("PUBCAST_RENDERER_BINARY", RENDERER)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with socket.socket() as video_listener:
        video_listener.bind(("127.0.0.1", 0))
        video_port = video_listener.getsockname()[1]
    monkeypatch.setenv("PUBCAST_VIDEO_PORT", str(video_port))

    async def scenario():
        owner = RustCameraRuntime(CameraManager(), url=f"ws://127.0.0.1:{port}", enabled=True, token="test-attach")
        attached = None
        try:
            await owner.start()
            await StageDirector(owner, tmp_path / "owner").set({"room": "dressing_room"})
            private_stage = owner.stage_info["id"]
            owner.cameras.set_program_source("rust_cam_1")
            if owner._tasks:
                await asyncio.gather(*tuple(owner._tasks))

            attached = RustCameraRuntime(CameraManager(), url=owner.url, enabled=True, token=owner.token)
            attached.cameras.set_program_source("rust_cam_1")
            await attached.start()
            assert attached.status()["connected"] and not attached.status()["renderer_process_owned"]
            assert native_video.available(), "the key is available, but it does not authorize this room"
            frame = (await attached.snapshot())["frame"]
            assert frame["stage"] == private_stage, "attachment must preserve the already running renderer's room"

            recording = RecordingService(base_dir=tmp_path / "attached", cameras=attached.cameras)
            with pytest.raises(PermissionError, match="not.*confirmed"):
                recording.start_session("refused", ["rust_cam_1"], profile_id="broadcast_mp4",
                                        operator="test", host_override=True, countdown_seconds=0)
            assert not recording.list_sessions()
            with pytest.raises(RuntimeError, match="not known"):
                await RustProgramRecorder(attached, tmp_path / "program").start(host_permission=True)

            # An explicit operator action confirms the new scene; an attachment must never do this silently.
            await attached.clear_stage()
            recording._validate_sources(["rust_cam_1"], host_override=False)
        finally:
            if attached is not None:
                await attached.stop()
            await owner.stop()

    asyncio.run(scenario())
