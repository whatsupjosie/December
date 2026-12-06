"""Rust camera video into the studio's recorder (modules/native_video.py, rust_crate/src/camera_video.rs).

The unit tests need nothing but Python. The end-to-end test runs the real renderer binary and the real
FFmpegCaptureEngine, and is skipped where either is missing; it uses a tiny standard-library WebSocket client
so it does not depend on the studio's packages.

Added 2026-12-06 by Claude Opus 5.5 (AI, Anthropic), branch claude/studio-multicam-recording-2026-12-06.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules import native_video
from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.capture import FFmpegCaptureEngine, _build_ffmpeg_input
from modules.recording import EncodingProfile, ContainerFormat, RecordingService

ROOT = Path(__file__).resolve().parents[1]
KEY = "k" * 64


def _reply(**changes):
    reply = {"protocol": native_video.PROTOCOL, "ok": True, "key": KEY, "host": "127.0.0.1", "port": 18999,
             "header": "x-pubcast-video-key", "max_fps": 120, "max_width": 3840, "max_height": 2160}
    reply.update(changes)
    return reply


@pytest.fixture(autouse=True)
def _no_provider():
    native_video.clear_provider()
    native_video.set_room_source(None)
    yield
    native_video.clear_provider()
    native_video.set_room_source(None)


def _profile(resolution, frame_rate, **kw):
    return SimpleNamespace(resolution=resolution, frame_rate=frame_rate, is_audio_only=kw.get("audio_only", False))


def test_a_rust_camera_is_refused_with_a_reason_until_the_renderer_video_is_connected():
    with pytest.raises(ValueError, match="not connected"):
        _build_ffmpeg_input("voxel_3d", "rust://rust_cam_1", _profile("1920x1080", "30"))


def test_the_profile_sets_the_drawn_size_and_rate():
    native_video.set_provider(_reply())
    args = _build_ffmpeg_input("voxel_3d", "rust://rust_cam_2", _profile("1920x1080", "59.94"))
    assert args[args.index("-video_size") + 1] == "1920x1080"
    assert args[args.index("-framerate") + 1] == "60"          # 59.94 is drawn at 60; FFmpeg's -r sets 59.94
    assert args[-1] == "http://127.0.0.1:18999/video/rust_cam_2?width=1920&height=1080&fps=60"
    args = native_video.ffmpeg_input("rust://a", _profile("3840x2160", "60"))
    assert args[args.index("-video_size") + 1] == "3840x2160"
    args = native_video.ffmpeg_input("rust://a", _profile("1281x721", "24000/1001"))
    assert args[args.index("-video_size") + 1] == "1280x720" and args[args.index("-framerate") + 1] == "24"
    args = native_video.ffmpeg_input("rust://a", None)
    assert args[args.index("-video_size") + 1] == "1920x1080" and args[args.index("-framerate") + 1] == "30"


def test_impossible_requests_are_refused():
    native_video.set_provider(_reply(max_fps=120))
    with pytest.raises(ValueError, match="picture only"):
        native_video.ffmpeg_input("rust://a", _profile(None, None, audio_only=True))
    with pytest.raises(ValueError, match="at most"):
        native_video.ffmpeg_input("rust://a", _profile("7680x4320", "30"))
    with pytest.raises(ValueError, match="frames a second"):
        native_video.ffmpeg_input("rust://a", _profile("640x360", "240"))
    with pytest.raises(ValueError, match="not a Rust camera id"):
        native_video.ffmpeg_input("rust://a/../b", _profile("640x360", "30"))


def test_the_renderer_answer_must_be_local_and_well_formed():
    with pytest.raises(ValueError, match="127.0.0.1"):
        native_video.set_provider(_reply(host="0.0.0.0"))
    with pytest.raises(ValueError, match="malformed"):
        native_video.set_provider(_reply(key="short"))
    with pytest.raises(ValueError, match="malformed"):
        native_video.set_provider(_reply(header="x-a\r\nx-b"))
    with pytest.raises(ValueError, match="unauthorized"):
        native_video.set_provider({"ok": False, "error": "unauthorized"})
    assert not native_video.available()


def test_the_key_never_reaches_a_log_and_a_resume_gets_the_current_one():
    native_video.set_provider(_reply())
    cmd = ["ffmpeg"] + native_video.ffmpeg_input("rust://c", _profile("640x360", "30")) + ["out.mp4"]
    assert KEY in " ".join(cmd)
    assert KEY not in " ".join(native_video.redact(cmd))
    assert native_video.uses_native(cmd)
    native_video.set_provider(_reply(key="n" * 64, port=19001))
    fresh = native_video.refresh(cmd)
    assert "n" * 64 in " ".join(fresh) and KEY not in " ".join(fresh)
    assert "http://127.0.0.1:19001/video/c?width=640&height=360&fps=30" in fresh


def _service(tmp_path):
    cameras = CameraManager()
    cameras.register(CameraSource(source_id="rust_cam_1", name="Rust 1", location="pubworld", description="",
                                  transport=CameraTransport.VOXEL_3D, endpoint="rust://rust_cam_1"))
    return RecordingService(base_dir=tmp_path, cameras=cameras)


def test_recording_accepts_a_rust_camera_once_connected_and_keeps_room_privacy(tmp_path):
    service = _service(tmp_path)
    with pytest.raises(ValueError, match="cannot be recorded yet"):
        service._validate_sources(["rust_cam_1"], host_override=False)
    native_video.set_provider(_reply())
    service._validate_sources(["rust_cam_1"], host_override=False)
    room = {"room": "dressing_room", "recording": "never"}
    native_video.set_room_source(lambda: room)
    with pytest.raises(PermissionError, match="forbidden"):
        service._validate_sources(["rust_cam_1"], host_override=True)
    room.update(room="green_room", recording="with_permission")
    with pytest.raises(PermissionError, match="consent"):
        service._validate_sources(["rust_cam_1"], host_override=False)
    service._validate_sources(["rust_cam_1"], host_override=True)


def test_preflight_says_a_connected_rust_camera_is_recordable():
    from modules.studio_camera_preflight import camera_visibility_report
    camera = CameraSource(source_id="rust_cam_1", name="Rust 1", location="pubworld", description="",
                          transport=CameraTransport.VOXEL_3D, endpoint="rust://rust_cam_1")
    before = camera_visibility_report(camera)
    assert not before["recordable"] and before["confidence"] == "control_only"
    native_video.set_provider(_reply())
    after = camera_visibility_report(camera)
    assert after["recordable"] and after["confidence"] == "native_video"


# ── End to end: the real renderer and the real capture engine ───────────────────────────────────

def _renderer_binary():
    for candidate in (os.environ.get("PUBCAST_TEST_RENDERER"), ROOT / "bin" / "ws_renderer"):
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


class _WS:
    """Text frames only; enough to register cameras and ask for the video key."""

    def __init__(self, port):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=20)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET / HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            head += self.s.recv(1)
        assert b" 101 " in head

    def _read(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.s.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("closed")
            buf += chunk
        return buf

    def send(self, message):
        data, mask = json.dumps(message).encode(), os.urandom(4)
        n = len(data)
        head = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n))
        self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def ask(self, message):
        self.send(message)
        _, b1 = self._read(2)
        n = b1 & 0x7F
        n = struct.unpack(">H", self._read(2))[0] if n == 126 else struct.unpack(">Q", self._read(8))[0] if n == 127 else n
        return json.loads(self._read(n))


def _free_port_pair():
    for _ in range(50):
        with socket.socket() as a:
            a.bind(("127.0.0.1", 0))
            port = a.getsockname()[1]
        if port < 65000:
            try:
                with socket.socket() as b:
                    b.bind(("127.0.0.1", port + 1))
                return port
            except OSError:
                continue
    pytest.skip("no free pair of ports")


def _frames(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                          "stream=nb_read_frames,width,height", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)["streams"][0]


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg is not installed")
def test_two_rust_cameras_record_in_step_and_pause_through_the_studio_capture_engine(tmp_path):
    binary = _renderer_binary()
    if binary is None:
        pytest.skip("no ws_renderer binary built with camera video (set PUBCAST_TEST_RENDERER)")
    port, token = _free_port_pair(), "test-" + os.urandom(8).hex()
    env = dict(os.environ, PUBCAST_WS_PORT=str(port), PUBCAST_VIDEO_PORT=str(port + 1),
               PUBCAST_CAMERA_CONTROL_TOKEN=token)
    log = open(tmp_path / "renderer.log", "wb")
    renderer = subprocess.Popen([binary], env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(200):
            try:
                ws = _WS(port)
                break
            except OSError:
                time.sleep(0.05)
        else:
            pytest.fail("the renderer did not open its socket")
        control = {"protocol": "pubcast.camera.control.v1", "token": token}
        for revision, (cid, x) in enumerate((("rust_cam_1", 0.0), ("rust_cam_2", 2.5)), start=1):
            ack = ws.ask(dict(control, request_id=cid, action="register", camera_id=cid, revision=revision,
                              position=[x, 1.65, 4.0], rotation=[0, 180, 0], fov=50, focus=5))
            assert ack["ok"], ack
        reply = ws.ask({"protocol": native_video.PROTOCOL, "token": token, "request_id": "k", "action": "key"})
        native_video.set_provider(reply)
        sources = [CameraSource(source_id=cid, name=cid, location="pubworld", description="",
                                transport=CameraTransport.VOXEL_3D, endpoint=f"rust://{cid}", audio_enabled=False)
                   for cid in ("rust_cam_1", "rust_cam_2")]
        profile = EncodingProfile(profile_id="t", name="t", container=ContainerFormat.MP4, video_codec="h264",
                                  audio_codec=None, video_bitrate="4Mbps", audio_bitrate=None,
                                  resolution="640x360", frame_rate="30")

        # A performer, as AvatarPerformerManager sends one: without anyone on stage there is nothing to draw,
        # and the renderer says so by sending black pictures with the reason.
        performer = _WS(port)

        async def perform(stop):
            started = time.time()
            while not stop.is_set():
                x = 0.8 * ((time.time() - started) % 2.0 - 1.0)
                performer.send({"avatar_id": "test_performer", "timestamp": time.time(),
                                "motion_data": {"Pelvis": {"position": [x, 0.95, 0.0], "rotation": [0, 0, 0, 1]}}})
                await asyncio.sleep(1 / 60)

        async def take():
            stop = asyncio.Event()
            feeding = asyncio.create_task(perform(stop))
            await asyncio.sleep(0.3)
            engine = FFmpegCaptureEngine()
            paths = await engine.start("take", sources, profile, tmp_path)
            await asyncio.sleep(2.5)
            # A pause ends each camera's piece; a resume opens a new feed, which stop joins back on.
            assert await engine.pause("take") == []
            await asyncio.sleep(1.0)
            assert await engine.resume("take") == []
            await asyncio.sleep(2.5)
            await engine.stop("take")
            stop.set()
            await feeding
            return paths, engine.report("take")

        paths, report = asyncio.run(take())
        assert len(paths) == 2
        counts = []
        for path in paths:
            info = _frames(path)
            assert (info["width"], info["height"]) == (640, 360)
            counts.append(int(info["nb_read_frames"]))
        for entry, count in zip(report, counts):
            # The paused second is left out; the rest of the take is all there.
            recorded = entry["wall_seconds"] - entry["paused_seconds"]
            assert abs(count - 30 * recorded) <= 15, (count, recorded)
            assert entry["pieces"] == 2
        # Each camera has its own encoder, started and stopped one after the other, so under load the two files
        # can differ by a few frames (5 of ~190 seen once in four full runs, Dec 6 2026). Each piece's first
        # picture time is in the take report for lining them up.
        assert abs(counts[0] - counts[1]) <= 6, (counts, [(e.get("wall_seconds"), e.get("paused_seconds"), [(f.get("written"), f.get("drawn"), f.get("duplicated"), f.get("dropped"), f.get("started_unix"), f.get("first_slot_unix"), f.get("ended_unix")) for f in (e.get("renderer") or {}).get("pieces", [])]) for e in report])
        accounts = [entry.get("renderer") for entry in report]
        assert all(a and len(a["pieces"]) == 2 and a["black"] == 0 and a["drawn"] > 0 for a in accounts), [(e.get("renderer"), e.get("warnings")) for e in report]
        logs = "".join(p.read_text(errors="replace") for p in tmp_path.glob("*.ffmpeg.log"))
        assert token not in logs and native_video.provider().key not in logs
    finally:
        renderer.terminate()
        try:
            renderer.wait(5)
        except subprocess.TimeoutExpired:
            renderer.kill()
        log.close()
