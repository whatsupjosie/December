"""Failure-boundary regressions for the native recording integration.

These tests use controlled sockets/processes to place cancellation and room
changes exactly at awaited boundaries. Real renderer/media tests are separate.
"""
import asyncio
import base64
import hashlib
import io
import json
import random
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules import native_video, studio_camera_preflight
from modules.cameras import CameraManager
from modules.rust_camera_runtime import RustCameraRuntime
from modules.rust_program_recorder import RustProgramRecorder, STREAM_PROTOCOL, black_png


@pytest.fixture(autouse=True)
def clear_provider():
    native_video.clear_provider()
    native_video.set_room_source(None)
    yield
    native_video.clear_provider()
    native_video.set_room_source(None)


@pytest.mark.parametrize("failure", ["cancelled", "handshake"])
@pytest.mark.parametrize("cleanup_fails", [False, True])
def test_failed_connection_after_renderer_launch_releases_owned_process(monkeypatch, failure, cleanup_fails):
    import websockets

    runtime = RustCameraRuntime(CameraManager(), enabled=True, token="test")
    observed = {"attempts": 0, "stopped": False}

    async def scenario():
        connecting = asyncio.Event()

        async def connect(*args, **kwargs):
            observed["attempts"] += 1
            if observed["attempts"] == 1:
                raise OSError("not listening")
            connecting.set()
            if failure == "handshake":
                raise RuntimeError("renderer handshake failed")
            await asyncio.Event().wait()

        async def launch():
            runtime._renderer_process = SimpleNamespace(returncode=None)

        async def stop_renderer():
            observed["stopped"] = True
            runtime._renderer_process = None
            if cleanup_fails:
                raise OSError("renderer cleanup also failed")

        monkeypatch.setattr(websockets, "connect", connect)
        runtime._start_local_renderer = launch
        runtime._stop_local_renderer = stop_renderer
        operation = asyncio.create_task(runtime.start())
        await asyncio.wait_for(connecting.wait(), 1)
        if failure == "cancelled":
            operation.cancel()
        with pytest.raises(asyncio.CancelledError if failure == "cancelled" else RuntimeError) as caught:
            await operation
        if cleanup_fails:
            assert isinstance(caught.value.__cause__, OSError)
        assert observed["stopped"], "the failed start must release the renderer it launched"
        assert runtime._renderer_process is None
        assert runtime._ws is None and runtime._sub is None
        assert runtime.room_on_air()["in_doubt"]

    asyncio.run(scenario())


@pytest.mark.parametrize("close_fails", [False, True])
def test_stalled_encoder_cannot_hold_native_stop_open(tmp_path, monkeypatch, close_fails):
    """A blocked media pipe must reach a bounded terminate/kill/reap sequence."""
    from modules import rust_program_recorder as native

    for name in ("ENCODER_WRITE_TIMEOUT", "ENCODER_FINISH_TIMEOUT", "ENCODER_TERMINATE_TIMEOUT"):
        monkeypatch.setattr(native, name, 0.02, raising=False)
    monkeypatch.setattr(native, "ENCODER_KILL_TIMEOUT", 1.0, raising=False)
    picture = black_png(64, 36)
    runtime = SimpleNamespace(cameras=SimpleNamespace(get_program_source=lambda: SimpleNamespace(source_id="cam")))
    recorder = RustProgramRecorder(runtime, tmp_path)
    summary = {"video": str(tmp_path / "stalled.webm"), "frame_log": str(tmp_path / "stalled.frames.jsonl"),
               "frames_received": 0, "video_frames": 0, "repeated_frames": 0, "black_frames": 0,
               "skipped_frames": 0, "cameras": [], "error": None, "private_frames": 0}

    async def scenario():
        draining, release, ended = asyncio.Event(), asyncio.Event(), asyncio.Event()
        calls = []

        class Encoder:
            pid, returncode = 1, None

            def __init__(self):
                self.stdin = SimpleNamespace(write=lambda data: None, drain=self.drain, close=self.close)

            def close(self):
                calls.append("close")
                if close_fails:
                    raise OSError("pipe close also failed")

            async def drain(self):
                draining.set()
                await release.wait()

            async def wait(self):
                await ended.wait()
                return self.returncode

            def terminate(self):
                calls.append("terminate")

            def kill(self):
                calls.append("kill")
                self.returncode = -9
                ended.set()

        encoder = Encoder()

        async def spawn(*args, **kwargs):
            (tmp_path / "stalled.part.webm").write_bytes(b"retained partial output")
            return encoder

        class Stream:
            async def recv(self):
                return json.dumps({
                    "protocol": STREAM_PROTOCOL, "type": "frame", "seq": 1, "elapsed_ms": 0,
                    "frame": {"base64": base64.b64encode(picture).decode(),
                              "sha256": hashlib.sha256(picture).hexdigest(), "width": 64, "height": 36,
                              "camera_id": "cam", "camera_revision": 1},
                })

            async def close(self):
                calls.append("socket-close")

        monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
        monkeypatch.setattr(native.child_lifetime, "adopt", lambda pid: True)
        recorder._task = asyncio.create_task(recorder._record(Stream(), "ffmpeg", 30, summary))
        await asyncio.wait_for(draining.wait(), 1)
        stopper = asyncio.create_task(recorder.stop())
        try:
            done, _ = await asyncio.wait({stopper}, timeout=0.5)
            assert stopper in done, "a stalled encoder kept stop pending beyond all configured deadlines"
            await stopper
            assert calls == ["socket-close", "close", "terminate", "kill"]
            assert encoder.returncode == -9
            assert summary["state"] == "failed" and "stopped accepting video" in summary["error"]
            assert Path(summary["video"]).name == "stalled.part.webm"
            assert Path(summary["video"]).read_bytes() == b"retained partial output"
            assert (tmp_path / "stalled.json").is_file()
        finally:
            release.set()
            encoder.returncode = encoder.returncode if encoder.returncode is not None else 0
            ended.set()
            await asyncio.gather(stopper, return_exceptions=True)

    asyncio.run(scenario())


@pytest.mark.parametrize("cancellations", [1, 2])
def test_cancelled_stop_still_waits_for_encoder_finalization(tmp_path, monkeypatch, cancellations):
    """A disconnected stop caller cannot cancel the task that owns the encoder."""
    runtime = SimpleNamespace()
    recorder = RustProgramRecorder(runtime, tmp_path)
    summary = {"video": str(tmp_path / "cancel.webm"), "frame_log": str(tmp_path / "cancel.frames.jsonl"),
               "frames_received": 1, "video_frames": 0, "repeated_frames": 0, "black_frames": 0,
               "skipped_frames": 0, "cameras": [], "error": None, "private_frames": 0}

    async def scenario():
        finalizing, release = asyncio.Event(), asyncio.Event()

        class Encoder:
            pid, returncode = 1, None

            def __init__(self):
                self.stdin = SimpleNamespace(close=lambda: None, write=lambda data: None, drain=self.drain)

            async def drain(self):
                pass

            async def wait(self):
                finalizing.set()
                await release.wait()
                self.returncode = 0
                return self.returncode

            def kill(self):
                self.returncode = -9
                release.set()

        encoder = Encoder()

        async def spawn(*args, **kwargs):
            (tmp_path / "cancel.part.webm").write_bytes(b"encoded test output")
            return encoder

        async def close():
            pass

        monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
        monkeypatch.setattr("modules.rust_program_recorder.child_lifetime.adopt", lambda pid: True)
        recorder._stop.set()
        recorder._task = asyncio.create_task(recorder._record(SimpleNamespace(close=close), "ffmpeg", 30, summary))
        stopper = asyncio.create_task(recorder.stop())
        try:
            await asyncio.wait_for(finalizing.wait(), 1)
            for _ in range(cancellations):
                stopper.cancel()
                await asyncio.sleep(0)
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await stopper
            assert encoder.returncode == 0, "cancelled stop must still reap its encoder"
            assert not recorder.status()["recording"]
            assert summary["state"] == "complete"
            assert (tmp_path / "cancel.json").is_file()
        finally:
            release.set()
            if recorder._task is not None:
                await asyncio.gather(recorder._task, return_exceptions=True)

    asyncio.run(scenario())


def test_unreaped_encoder_stays_owned_and_blocks_start_until_a_stop_retry(tmp_path, monkeypatch):
    from modules import rust_program_recorder as native

    for name in ("ENCODER_FINISH_TIMEOUT", "ENCODER_TERMINATE_TIMEOUT", "ENCODER_KILL_TIMEOUT"):
        monkeypatch.setattr(native, name, 0.02)
    runtime = SimpleNamespace(enabled=True, status=lambda: {"connected": True}, stage_info=None, stage_error=None)
    recorder = RustProgramRecorder(runtime, tmp_path, ffmpeg=sys.executable)
    summary = {"video": str(tmp_path / "unreaped.webm"), "frame_log": str(tmp_path / "unreaped.frames.jsonl"),
               "frames_received": 1, "video_frames": 0, "repeated_frames": 0, "black_frames": 0,
               "skipped_frames": 0, "cameras": [], "error": None, "private_frames": 0, "host_permission": False}
    recorder._summary = summary

    async def scenario():
        ended = asyncio.Event()
        calls = []

        class Encoder:
            pid, returncode = 1, None
            can_exit = False

            def __init__(self):
                self.stdin = SimpleNamespace(close=lambda: None, write=lambda data: None, drain=self.drain)

            async def drain(self):
                pass

            async def wait(self):
                await ended.wait()
                return self.returncode

            def terminate(self):
                calls.append("terminate")

            def kill(self):
                calls.append("kill")
                if self.can_exit:
                    self.returncode = -9
                    ended.set()

        encoder = Encoder()

        async def spawn(*args, **kwargs):
            (tmp_path / "unreaped.part.webm").write_bytes(b"preserved incomplete output")
            return encoder

        async def close():
            pass

        monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
        monkeypatch.setattr(native.child_lifetime, "adopt", lambda pid: True)
        recorder._stop.set()
        recorder._task = asyncio.create_task(recorder._record(SimpleNamespace(close=close), "ffmpeg", 30, summary))
        try:
            status = await asyncio.wait_for(recorder.stop(), 1)
            assert status["recording"], "an unreaped encoder must not be reported stopped"
            assert status["encoder_running"] and status["finalization_pending"]
            assert recorder._encoder is encoder
            assert calls == ["terminate", "kill"]
            assert not recorder.allows("never")
            with pytest.raises(RuntimeError, match="finalization|still running"):
                await recorder.start()
            assert summary["state"] == "failed" and "could not be reaped" in summary["error"]
            encoder.can_exit = True
            status = await asyncio.wait_for(recorder.stop(), 1)
            assert calls == ["terminate", "kill", "terminate", "kill"]
            assert not status["recording"] and not status["finalization_pending"]
            assert recorder._encoder is None
            assert summary["state"] == "failed", "reaping an encoder does not repair its failed take"
            assert Path(summary["video"]).read_bytes() == b"preserved incomplete output"
            stored = json.loads((tmp_path / "unreaped.json").read_text())
            assert stored == summary and not stored["encoder_running"]
        finally:
            encoder.returncode = -9
            ended.set()
            if recorder._task is not None:
                await asyncio.gather(recorder._task, return_exceptions=True)

    asyncio.run(scenario())


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs ffmpeg and ffprobe")
def test_cancelled_native_stop_preserves_real_decodable_media(tmp_path, monkeypatch):
    """Real encoder/trailer and independent full decode; the incoming PNGs are synthetic."""
    runtime = SimpleNamespace(cameras=SimpleNamespace(get_program_source=lambda: SimpleNamespace(source_id="cam")))
    recorder = RustProgramRecorder(runtime, tmp_path)
    summary = {"video": str(tmp_path / "cancel-real.webm"),
               "frame_log": str(tmp_path / "cancel-real.frames.jsonl"),
               "frames_received": 0, "video_frames": 0, "repeated_frames": 0, "black_frames": 0,
               "skipped_frames": 0, "cameras": [], "error": None, "private_frames": 0}
    recorder._summary = summary
    picture = black_png(64, 36)
    real_spawn = asyncio.create_subprocess_exec
    spawned = []

    async def scenario():
        finalizing, release = asyncio.Event(), asyncio.Event()

        async def spawn(*args, **kwargs):
            process = await real_spawn(*args, **kwargs)
            original_wait = process.wait

            async def held_wait():
                finalizing.set()
                await release.wait()
                return await original_wait()

            process.wait = held_wait
            spawned.append(process)
            return process

        class Stream:
            sequence = 0
            closed = False

            def __init__(self):
                self.started = time.monotonic()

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
                self.closed = True

        monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
        stream = Stream()
        recorder._task = asyncio.create_task(recorder._record(stream, shutil.which("ffmpeg"), 30, summary))
        try:
            deadline = time.monotonic() + 10
            while summary["frames_received"] < 30 and not recorder._task.done() and time.monotonic() < deadline:
                await asyncio.sleep(0.02)
            assert summary["frames_received"] >= 30, summary
            stopper = asyncio.create_task(recorder.stop())
            await asyncio.wait_for(finalizing.wait(), 5)
            stopper.cancel()
            await asyncio.sleep(0)
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(stopper, 10)
            assert stream.closed and spawned[0].returncode == 0
            assert not recorder.status()["recording"]
        finally:
            release.set()
            recorder._stop.set()
            if recorder._task is not None:
                await asyncio.gather(recorder._task, return_exceptions=True)
            for process in spawned:
                if process.returncode is None:
                    process.kill()
                    await process.wait()

    asyncio.run(scenario())
    assert summary["state"] == "complete" and summary["error"] is None, summary
    stored = json.loads((tmp_path / "cancel-real.json").read_text())
    assert stored == summary
    assert Path(summary["video"]).is_file() and not (tmp_path / "cancel-real.part.webm").exists()
    probe = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                            "-show_entries", "stream=nb_read_frames", "-of", "json", summary["video"]],
                           capture_output=True, text=True, check=True)
    assert int(json.loads(probe.stdout)["streams"][0]["nb_read_frames"]) == summary["video_frames"]
    decoded = subprocess.run(["ffmpeg", "-v", "error", "-i", summary["video"], "-f", "null", "-"],
                             capture_output=True, text=True, check=True)
    assert not decoded.stderr


@pytest.mark.skipif(sys.platform != "linux" or not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
                    reason="needs Linux SIGSTOP, ffmpeg and ffprobe")
def test_stalled_native_encoder_is_killed_and_keeps_real_early_media(tmp_path, monkeypatch):
    """Suspend a real encoder with a full pipe, then prove stop preserves decodable early media."""
    from PIL import Image
    from modules import rust_program_recorder as native

    for name in ("ENCODER_WRITE_TIMEOUT", "ENCODER_FINISH_TIMEOUT", "ENCODER_TERMINATE_TIMEOUT"):
        monkeypatch.setattr(native, name, 0.2)
    monkeypatch.setattr(native, "ENCODER_KILL_TIMEOUT", 2.0)
    noise = Image.frombytes("RGBA", (64, 36), random.Random(17).randbytes(64 * 36 * 4))
    buffer = io.BytesIO()
    noise.save(buffer, format="PNG")
    picture = buffer.getvalue()
    runtime = SimpleNamespace(cameras=SimpleNamespace(get_program_source=lambda: SimpleNamespace(source_id="cam")))
    recorder = RustProgramRecorder(runtime, tmp_path)
    summary = {"video": str(tmp_path / "stalled-real.webm"),
               "frame_log": str(tmp_path / "stalled-real.frames.jsonl"),
               "frames_received": 0, "video_frames": 0, "repeated_frames": 0, "black_frames": 0,
               "skipped_frames": 0, "cameras": [], "error": None, "private_frames": 0}
    recorder._summary = summary
    real_spawn = asyncio.create_subprocess_exec
    spawned = []

    async def scenario():
        async def spawn(*args, **kwargs):
            process = await real_spawn(*args, **kwargs)
            process.stdin.transport.set_write_buffer_limits(high=1, low=0)
            spawned.append(process)
            return process

        class Stream:
            sequence = 0
            closed = False

            def __init__(self):
                self.started = time.monotonic()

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
                self.closed = True

        monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
        stream = Stream()
        recorder._task = asyncio.create_task(recorder._record(stream, shutil.which("ffmpeg"), 30, summary))
        try:
            deadline = time.monotonic() + 10
            while summary["frames_received"] < 75 and not recorder._task.done() and time.monotonic() < deadline:
                await asyncio.sleep(0.02)
            assert summary["frames_received"] >= 75, summary
            encoder = spawned[0]
            encoder.send_signal(signal.SIGSTOP)
            deadline = time.monotonic() + 5
            while (encoder.stdin.transport.get_write_buffer_size() == 0 and not recorder._task.done()
                   and time.monotonic() < deadline):
                await asyncio.sleep(0.005)
            assert encoder.stdin.transport.get_write_buffer_size() > 0, "the real encoder pipe did not stall"
            result = await asyncio.wait_for(recorder.stop(), timeout=5)
            assert stream.closed and encoder.returncode == -signal.SIGKILL
            assert not result["recording"]
        finally:
            for process in spawned:
                if process.returncode is None:
                    process.kill()
                    await process.wait()
            if recorder._task is not None:
                recorder._stop.set()
                await asyncio.gather(recorder._task, return_exceptions=True)

    asyncio.run(scenario())
    assert summary["state"] == "failed" and "stopped accepting video" in summary["error"], summary
    assert Path(summary["video"]).name == "stalled-real.part.webm"
    assert json.loads((tmp_path / "stalled-real.json").read_text()) == summary
    probe = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                            "-show_entries", "stream=nb_read_frames", "-of", "json", summary["video"]],
                           capture_output=True, text=True, check=True)
    assert int(json.loads(probe.stdout)["streams"][0]["nb_read_frames"]) >= 25
    decoded = subprocess.run(["ffmpeg", "-v", "error", "-i", summary["video"], "-f", "null", "-"],
                             capture_output=True, text=True, check=True)
    assert not decoded.stderr


@pytest.mark.parametrize("changed_room", ["private", "uncertain"])
def test_native_start_rechecks_room_after_stream_handshake(tmp_path, monkeypatch, changed_room):
    import websockets

    monkeypatch.setattr(studio_camera_preflight, "machine_report", lambda *a, **k: {
        "issues": [], "warnings": [], "minutes_of_disk": 100,
    })
    monkeypatch.setattr(studio_camera_preflight, "gate_findings", lambda *a: {"pass": True})
    runtime = SimpleNamespace(enabled=True, status=lambda: {"connected": True},
                              url="ws://127.0.0.1:1", token="test", stage_info=None, stage_error=None)
    recorder = RustProgramRecorder(runtime, tmp_path, ffmpeg=sys.executable)
    observed = {"closed": False, "encoder_started": False}

    async def scenario():
        sent, answer = asyncio.Event(), asyncio.Event()

        class Stream:
            async def send(self, raw):
                self.request = json.loads(raw)
                sent.set()

            async def recv(self):
                await answer.wait()
                return json.dumps({"protocol": STREAM_PROTOCOL, "ok": True,
                                   "request_id": self.request["request_id"]})

            async def close(self):
                observed["closed"] = True

        stream = Stream()

        async def connect(*args, **kwargs):
            return stream

        async def record(*args):
            observed["encoder_started"] = True

        monkeypatch.setattr(websockets, "connect", connect)
        recorder._record = record
        operation = asyncio.create_task(recorder.start())
        await asyncio.wait_for(sent.wait(), 1)
        if changed_room == "private":
            runtime.stage_info = {"recording": "never"}
        else:
            runtime.stage_error = "a room change has not been confirmed"
        answer.set()
        try:
            with pytest.raises(RuntimeError, match="never recorded|not known"):
                await operation
            assert observed["closed"]
            assert not observed["encoder_started"]
            assert not recorder.status()["recording"]
            assert list(tmp_path.iterdir()) == []
        finally:
            await recorder.stop()

    asyncio.run(scenario())
