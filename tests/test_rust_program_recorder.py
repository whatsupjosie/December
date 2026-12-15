"""Native Program recorder against the real Rust renderer and real ffmpeg.

Set PUBCAST_TEST_RENDERER to a ws_renderer built from the current source:
    cargo build --release --manifest-path rust_crate/Cargo.toml --bin ws_renderer
The tests skip, rather than pretend, when it or ffmpeg is absent.
"""
import asyncio
import base64
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.rust_camera_runtime import RustCameraRuntime
from modules.rust_program_recorder import RustProgramRecorder


@pytest.fixture(autouse=True)
def _reset_native_video():
    from modules import native_video
    native_video.clear_provider()
    native_video.set_room_source(None)
    yield
    native_video.clear_provider()
    native_video.set_room_source(None)

RENDERER = os.getenv("PUBCAST_TEST_RENDERER", "")
needs_real = pytest.mark.skipif(
    not (RENDERER and Path(RENDERER).is_file() and shutil.which("ffmpeg") and shutil.which("ffprobe")),
    reason="needs PUBCAST_TEST_RENDERER, ffmpeg and ffprobe")


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def _perform(runtime, stop):
    """Stream a walking pelvis, as a live performer would. Without one the native
    renderer has nothing to draw and honestly reports a gap."""
    import websockets
    async with websockets.connect(runtime.url) as ws:
        step = 0
        while not stop.is_set():
            step += 1
            bone = {"position": [((step % 40) - 20) / 40, 1.4, 0.0], "rotation": [0, 0, 0, 1], "confidence": 1.0}
            await ws.send(json.dumps({"avatar_id": "walker", "timestamp": step / 30, "motion_data": {"Pelvis": bone}}))
            await ws.recv()
            await asyncio.sleep(1 / 30)


async def _runtime(monkeypatch, binary):
    monkeypatch.setenv("PUBCAST_RENDERER_BINARY", binary)
    cameras = CameraManager()
    runtime = RustCameraRuntime(cameras, url=f"ws://127.0.0.1:{_free_port()}", enabled=True, token="t")
    await runtime.start()
    return cameras, runtime


def _decoded_frames(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                          "-show_entries", "stream=nb_read_frames,width,height", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)["streams"][0]


@needs_real
def test_records_continuous_program_through_cuts_and_a_gap(tmp_path, monkeypatch):
    async def scenario():
        cameras, runtime = await _runtime(monkeypatch, RENDERER)
        cameras.register(CameraSource(source_id="webcam", name="Webcam", location="x",
                                      description="not native", transport=CameraTransport.WEBCAM, endpoint="0"))
        recorder = RustProgramRecorder(runtime, tmp_path)
        runtime.recorder = recorder
        stop = asyncio.Event()
        performer = asyncio.create_task(_perform(runtime, stop))
        try:
            cameras.set_program_source("rust_cam_1")
            await asyncio.sleep(0.3)
            await recorder.start(30)
            with pytest.raises(RuntimeError, match="already running"):
                await recorder.start(30)
            await asyncio.sleep(1.5)
            cameras.set_program_source("rust_cam_2")
            await asyncio.sleep(1.5)
            cameras.set_program_source("webcam")          # no native Program
            await asyncio.sleep(1.0)
            cameras.set_program_source("rust_cam_1")
            await asyncio.sleep(1.0)
            return (await recorder.stop())["take"]
        finally:
            stop.set()
            await asyncio.gather(performer, return_exceptions=True)
            await runtime.stop()

    take = asyncio.run(scenario())
    assert take["state"] == "complete", take
    info = _decoded_frames(take["video"])
    assert (info["width"], info["height"]) == (640, 360)
    assert int(info["nb_read_frames"]) == take["video_frames"]
    assert 130 <= take["video_frames"] <= 165          # about five seconds at 30 fps
    assert take["cameras"] == ["rust_cam_1", "rust_cam_2"]
    assert take["frames_received"] >= 90               # new pictures, not one held still
    assert take["black_frames"] >= 20                  # the second without a native Program
    log = [json.loads(line) for line in Path(take["frame_log"]).read_text().splitlines()]
    frames = [e for e in log if e["type"] == "frame"]
    assert any(e["type"] == "gap" for e in log)
    assert [e["elapsed_ms"] for e in log] == sorted(e["elapsed_ms"] for e in log)
    order = [e["camera_id"] for i, e in enumerate(frames) if i == 0 or frames[i - 1]["camera_id"] != e["camera_id"]]
    assert order == ["rust_cam_1", "rust_cam_2", "rust_cam_1"]


@needs_real
def test_renderer_dying_mid_take_keeps_a_playable_file_and_says_so(tmp_path, monkeypatch):
    async def scenario():
        cameras, runtime = await _runtime(monkeypatch, RENDERER)
        recorder = RustProgramRecorder(runtime, tmp_path)
        stop = asyncio.Event()
        performer = asyncio.create_task(_perform(runtime, stop))
        try:
            cameras.set_program_source("rust_cam_1")
            await asyncio.sleep(0.3)
            await recorder.start(30)
            await asyncio.sleep(1.0)
            runtime._renderer_process.kill()
            await asyncio.sleep(1.0)
            return (await recorder.stop())["take"]
        finally:
            stop.set()
            await asyncio.gather(performer, return_exceptions=True)
            await runtime.stop()

    take = asyncio.run(scenario())
    assert take["state"] == "ended_early" and take["error"], json.dumps(take)
    assert int(_decoded_frames(take["video"])["nb_read_frames"]) > 15


@needs_real
def test_stream_requires_the_token(tmp_path, monkeypatch):
    async def scenario():
        _, runtime = await _runtime(monkeypatch, RENDERER)
        recorder = RustProgramRecorder(runtime, tmp_path)
        try:
            runtime.token = "wrong"
            with pytest.raises(RuntimeError, match="unauthorized"):
                await recorder.start(30)
        finally:
            await runtime.stop()

    asyncio.run(scenario())
    assert not list(tmp_path.glob("*.webm"))


def test_refuses_without_ffmpeg_or_renderer(tmp_path, monkeypatch):
    runtime = RustCameraRuntime(CameraManager(), enabled=True, token="t")
    runtime.stage_error = None  # isolate missing tools/connection from the independent unconfirmed-room refusal
    monkeypatch.setattr("modules.rust_program_recorder.shutil.which", lambda name: None)
    with pytest.raises(RuntimeError, match="ffmpeg"):
        asyncio.run(RustProgramRecorder(runtime, tmp_path).start())
    with pytest.raises(RuntimeError, match="not connected"):
        asyncio.run(RustProgramRecorder(runtime, tmp_path, ffmpeg="ffmpeg").start())
    with pytest.raises(ValueError):
        asyncio.run(RustProgramRecorder(runtime, tmp_path).start(0))


def test_native_start_checks_writable_storage_before_opening_a_stream(tmp_path, monkeypatch):
    from modules import studio_camera_preflight
    import websockets

    attempted = []

    async def connect(*args, **kwargs):
        attempted.append(True)
        raise RuntimeError("the renderer was reached before the storage gate")

    def failed_sync(fd):
        raise OSError("storage cannot persist this take")

    monkeypatch.setattr(websockets, "connect", connect)
    monkeypatch.setattr(studio_camera_preflight.os, "fsync", failed_sync)
    runtime = SimpleNamespace(enabled=True, status=lambda: {"connected": True},
                              url="ws://127.0.0.1:1", token="t", stage_info=None, stage_error=None)
    recorder = RustProgramRecorder(runtime, tmp_path, ffmpeg=sys.executable)
    with pytest.raises(studio_camera_preflight.PreflightRefusal, match="cannot be written"):
        asyncio.run(recorder.start())
    assert not attempted
    assert not recorder.status()["recording"]
    assert not list(tmp_path.glob("*.webm"))


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs ffmpeg and ffprobe")
def test_killed_native_encoder_keeps_decodable_early_video(tmp_path, monkeypatch):
    """Real FFmpeg with generated PNG input; this does not exercise the Rust renderer or GPU."""
    from modules import child_lifetime
    from modules.rust_program_recorder import STREAM_PROTOCOL, black_png

    picture = black_png(64, 36)
    runtime = SimpleNamespace(cameras=SimpleNamespace(get_program_source=lambda: SimpleNamespace(source_id="cam")))
    recorder = RustProgramRecorder(runtime, tmp_path)
    summary = {
        "video": str(tmp_path / "early.webm"), "frame_log": str(tmp_path / "early.frames.jsonl"),
        "frames_received": 0, "video_frames": 0, "repeated_frames": 0, "black_frames": 0,
        "skipped_frames": 0, "cameras": [], "error": None, "host_permission": False, "private_frames": 0,
    }
    spawned, adopted = [], []
    real_spawn, real_adopt = asyncio.create_subprocess_exec, child_lifetime.adopt

    async def spawn(*args, **kwargs):
        process = await real_spawn(*args, **kwargs)
        spawned.append(process)
        return process

    def adopt(pid):
        adopted.append(pid)
        return real_adopt(pid)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    monkeypatch.setattr(child_lifetime, "adopt", adopt)

    class PictureStream:
        def __init__(self):
            self.started, self.sequence = time.monotonic(), 0

        async def recv(self):
            await asyncio.sleep(1 / 30)
            self.sequence += 1
            return json.dumps({
                "protocol": STREAM_PROTOCOL, "type": "frame", "seq": self.sequence,
                "elapsed_ms": (time.monotonic() - self.started) * 1000,
                "frame": {"base64": base64.b64encode(picture).decode(),
                          "sha256": hashlib.sha256(picture).hexdigest(), "width": 64, "height": 36,
                          "camera_id": "cam", "camera_revision": 1},
            })

        async def close(self):
            pass

    async def scenario():
        task = asyncio.create_task(recorder._record(PictureStream(), shutil.which("ffmpeg"), 30, summary))
        try:
            deadline = time.monotonic() + 15
            while summary["frames_received"] < 75 and not task.done() and time.monotonic() < deadline:
                await asyncio.sleep(0.02)
            assert summary["frames_received"] >= 75, summary
            spawned[0].kill()
            await asyncio.wait_for(task, 10)
        finally:
            if spawned and spawned[0].returncode is None:
                spawned[0].kill()
                await spawned[0].wait()
            if not task.done():
                recorder._stop.set()
                await asyncio.wait_for(task, 10)

    asyncio.run(scenario())
    assert summary["state"] == "failed" and summary["error"], summary
    assert int(_decoded_frames(summary["video"])["nb_read_frames"]) >= 25
    assert adopted == [spawned[0].pid]


@needs_real
def test_shutting_down_mid_take_finishes_the_file(tmp_path, monkeypatch):
    async def scenario():
        cameras, runtime = await _runtime(monkeypatch, RENDERER)
        recorder = RustProgramRecorder(runtime, tmp_path)
        runtime.recorder = recorder
        stop = asyncio.Event()
        performer = asyncio.create_task(_perform(runtime, stop))
        try:
            cameras.set_program_source("rust_cam_1")
            await asyncio.sleep(0.3)
            await recorder.start(30)
            await asyncio.sleep(1.0)
            await runtime.stop()                 # what PubCast does on exit
            return recorder.status()
        finally:
            stop.set()
            await asyncio.gather(performer, return_exceptions=True)
            await runtime.stop()

    status = asyncio.run(scenario())
    assert status["recording"] is False and status["take"]["state"] == "complete", json.dumps(status)
    assert int(_decoded_frames(status["take"]["video"])["nb_read_frames"]) > 15
