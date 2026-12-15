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
    # Nobody reports the room on air: that is not known, so it is refused.
    with pytest.raises(PermissionError, match="not reported"):
        service._validate_sources(["rust_cam_1"], host_override=True)
    state = {"on_air": None, "in_doubt": None}
    native_video.set_room_source(lambda: state)
    service._validate_sources(["rust_cam_1"], host_override=False)      # confirmed: no room on air
    room = {"room": "dressing_room", "recording": "never"}
    state["on_air"] = room
    with pytest.raises(PermissionError, match="forbidden"):
        service._validate_sources(["rust_cam_1"], host_override=True)
    room.update(room="green_room", recording="with_permission")
    with pytest.raises(PermissionError, match="consent"):
        service._validate_sources(["rust_cam_1"], host_override=False)
    service._validate_sources(["rust_cam_1"], host_override=True)


def test_an_unknown_room_on_air_fails_closed(tmp_path):
    service = _service(tmp_path)
    native_video.set_provider(_reply())
    allowed = {"room": "lobby", "recording": "allowed"}

    def broken():
        raise ConnectionError("renderer gone")

    for source, reason in [
        (broken, "could not be read"),
        (lambda: "lobby", "could not be read"),
        (lambda: {"on_air": allowed, "in_doubt": "the change to dressing_room was not confirmed"}, "set again"),
        (lambda: {"on_air": {"room": "lobby"}, "in_doubt": None}, "no known recording rule"),
        (lambda: {"on_air": {"room": "lobby", "recording": "sometimes"}, "in_doubt": None}, "no known recording rule"),
    ]:
        native_video.set_room_source(source)
        for host in (False, True):
            with pytest.raises(PermissionError, match=reason):
                service._validate_sources(["rust_cam_1"], host_override=host)
    native_video.set_room_source(lambda: {"on_air": allowed, "in_doubt": None})
    service._validate_sources(["rust_cam_1"], host_override=False)


def test_a_room_change_the_renderer_did_not_confirm_is_in_doubt_until_set_again():
    from modules.rust_camera_runtime import RustCameraRuntime, StageRefused
    runtime = RustCameraRuntime(CameraManager(), enabled=True, token="t")
    runtime.status = lambda: {"connected": True}
    lobby, lobby_info = {"id": "lobby"}, {"room": "lobby", "recording": "allowed"}
    dressing, dressing_info = {"id": "dressing_room"}, {"room": "dressing_room", "recording": "never"}
    answers = []

    async def send(action, stage):
        answer = answers.pop(0)
        if answer is not None:
            raise answer

    runtime._send_stage = send
    answers.append(None)
    asyncio.run(runtime.set_stage(lobby, lobby_info))
    assert runtime.room_on_air() == {"on_air": lobby_info, "in_doubt": None}
    # The renderer answered no: it still shows the lobby, so nothing is in doubt.
    answers.append(StageRefused("no such room"))
    with pytest.raises(StageRefused):
        asyncio.run(runtime.set_stage(dressing, dressing_info))
    assert runtime.room_on_air() == {"on_air": lobby_info, "in_doubt": None}
    # No answer: it may now show the dressing room. Recording is refused until a room is confirmed.
    answers.append(RuntimeError("the renderer did not answer the room request: TimeoutError"))
    with pytest.raises(RuntimeError):
        asyncio.run(runtime.set_stage(dressing, dressing_info))
    assert "dressing_room" in runtime.room_on_air()["in_doubt"]
    native_video.set_room_source(runtime.room_on_air)
    with pytest.raises(PermissionError, match="set again"):
        native_video.check_room(host_override=True)
    answers.append(None)
    asyncio.run(runtime.clear_stage())
    assert runtime.room_on_air() == {"on_air": None, "in_doubt": None}
    native_video.check_room(host_override=False)


def test_each_feed_is_tagged_with_its_take_and_the_report_reads_only_that_take(monkeypatch):
    native_video.set_provider(_reply())
    args = native_video.ffmpeg_input("rust://rust_cam_1", _profile("1280x720", "30"), take="claude take/1")
    url = args[args.index("-i") + 1]
    assert url.endswith("&take=claude_take_1")
    feeds = {"finished": [
        {"camera_id": "rust_cam_1", "take": "other_take", "fps": 30, "started_unix": 100.0, "written": 999},
        {"camera_id": "rust_cam_1", "take": "claude_take_1", "fps": 30, "started_unix": 101.0, "written": 60,
         "queued": 60, "max_backlog": 45, "unwritten_at_end": 15, "first_slot_unix": 101.5},
        {"camera_id": "rust_cam_2", "take": "claude_take_1", "fps": 30, "started_unix": 101.0, "written": 7},
    ], "live": []}

    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps(feeds).encode()

    monkeypatch.setattr(native_video.urllib.request, "urlopen", lambda request, timeout: Answer())
    account = native_video.feed_account(args + ["out.mp4"], started_at=0.0)
    assert account["take"] == "claude_take_1" and account["written"] == 60 and len(account["pieces"]) == 1
    assert (account["max_backlog_seconds"], account["unwritten_seconds"]) == (1.5, 0.5)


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
    packaged = ROOT / "bin" / ("ws_renderer.exe" if os.name == "nt" else "ws_renderer")
    for candidate in (os.environ.get("PUBCAST_TEST_RENDERER"), packaged):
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


def _gray_frames(path, size=(64, 36)):
    """Every encoded picture of the file, shrunk to grey, in order."""
    w, h = size
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={w}:{h},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return [out[i:i + w * h] for i in range(0, len(out) - w * h + 1, w * h)]


def _biggest_change(frames):
    """Index of the encoded picture that differs most from the one before it."""
    diffs = [sum(abs(a - b) for a, b in zip(frames[i - 1], frames[i])) for i in range(1, len(frames))]
    return 1 + max(range(len(diffs)), key=diffs.__getitem__)


def _frames(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                          "stream=nb_read_frames,width,height", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)["streams"][0]


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg is not installed")
# 0.35: the delayed-resume case that held this work in parts-assembly (ChatGPT, 2026-12-09): camera 2's
# encoder opens 0.35 s late after the pause. Its files used to come out 12 frames apart.
@pytest.mark.parametrize("resume_delay", [0.0, 0.35])
def test_two_rust_cameras_record_in_step_and_pause_through_the_studio_capture_engine(tmp_path, resume_delay):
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

        # A real picture change before and after the pause checks both pieces.
        # Correct first-piece timing alone cannot establish resumed-camera sync.
        jumps = [None, None]

        async def perform(stop):
            while not stop.is_set():
                now = time.time()
                x = 0.8 if jumps[0] is not None and now >= jumps[0] else -0.8
                if jumps[1] is not None and now >= jumps[1]:
                    x = -0.8
                performer.send({"avatar_id": "test_performer", "timestamp": time.time(),
                                "motion_data": {"Pelvis": {"position": [x, 0.95, 0.0], "rotation": [0, 0, 0, 1]}}})
                await asyncio.sleep(1 / 120)

        async def take():
            stop = asyncio.Event()
            feeding = asyncio.create_task(perform(stop))
            await asyncio.sleep(0.3)
            engine = FFmpegCaptureEngine()
            if resume_delay:
                spawn = engine._spawn

                async def late_second_camera(cmd, source_id, path):
                    if source_id == "rust_cam_2" and ".part" in Path(path).name:
                        await asyncio.sleep(resume_delay)
                    return await spawn(cmd, source_id, path)

                engine._spawn = late_second_camera
            paths = await engine.start("take", sources, profile, tmp_path)
            await asyncio.sleep(1.2)
            jumps[0] = time.time()
            await asyncio.sleep(1.3)
            # A pause ends each camera's piece; a resume opens a new feed, which stop joins back on.
            assert await engine.pause("take") == []
            first_counts = [int(info["nb_read_frames"]) for info in await asyncio.gather(
                *(asyncio.to_thread(_frames, path) for path in paths))]
            await asyncio.sleep(1.0)
            assert await engine.resume("take") == []
            await asyncio.sleep(1.2)
            jumps[1] = time.time()
            await asyncio.sleep(1.3)
            await engine.stop("take")
            stop.set()
            await feeding
            return paths, engine.report("take"), first_counts

        paths, report, first_counts = asyncio.run(take())
        assert len(paths) == 2
        counts = []
        for path in paths:
            info = _frames(path)
            assert (info["width"], info["height"]) == (640, 360)
            counts.append(int(info["nb_read_frames"]))
        accounts = [entry.get("renderer") for entry in report]
        assert all(a and len(a["pieces"]) == 2 and a["black"] == 0 and a["drawn"] > 0 for a in accounts), [(e.get("renderer"), e.get("warnings")) for e in report]
        seen = [[], []]
        joined_second = []
        for path, account, split, count in zip(paths, accounts, first_counts, counts):
            pictures = _gray_frames(path)
            assert len(pictures) == count
            for piece, picture_slice in enumerate((pictures[:split], pictures[split:])):
                # A late camera's piece begins with counted black (missing coverage): look past it for the jump.
                lead = int(account["pieces"][piece].get("missing_at_start") or 0)
                index = lead + _biggest_change(picture_slice[lead:])
                seen[piece].append(account["pieces"][piece]["first_slot_unix"] + index / 30)
                if piece == 1:
                    joined_second.append(account["pieces"][0]["first_slot_unix"] + (split + index) / 30)
        # Persist actual measurements even when a later bound fails. Concatenated
        # files and their individual piece clocks are different measurements.
        (tmp_path / "multicamera-timing.json").write_text(json.dumps({
            "jumps_sent_unix": jumps, "frames": counts, "first_piece_frames": first_counts,
            "observed_jumps_by_piece_unix": seen,
            "second_jump_difference_using_only_first_origin_frames":
                (joined_second[0] - joined_second[1]) * 30,
            "capture_reports": report,
        }, indent=2) + "\n", encoding="utf-8")
        for entry, count in zip(report, counts):
            # The paused second is left out; the rest of the take is all there.
            recorded = entry["wall_seconds"] - entry["paused_seconds"]
            assert abs(count - 30 * recorded) <= 15, (count, recorded)
            assert entry["pieces"] == 2
        # Every start and resume begins all Rust cameras on one shared frame, and every pause and stop ends
        # them on one (2026-12-14), so whole files line up frame for frame, even with a camera that resumed late.
        assert counts[0] == counts[1], (counts, [(e.get("wall_seconds"), e.get("paused_seconds"), [(f.get("written"), f.get("drawn"), f.get("duplicated"), f.get("dropped"), f.get("started_unix"), f.get("first_slot_unix"), f.get("ended_unix")) for f in (e.get("renderer") or {}).get("pieces", [])]) for e in report])
        # Each feed's account belongs to this take, and counts what reached FFmpeg, not just what was queued.
        for account in accounts:
            assert account["take"] == "take"
            for piece in account["pieces"]:
                assert piece["take"] == "take" and piece["written"] <= piece["queued"]
                assert piece["unwritten_at_end"] is not None
        # Each piece's encoded picture index plus its own first clock slot must
        # locate the same real jump. This checks resumed pictures, without
        # claiming that one offset aligns entire concatenated files.
        assert round(abs(joined_second[0] - joined_second[1]) * 30) == 0, (
            "counted from the start of each whole file, the cameras show the second jump on different frames", joined_second)
        missing = [account.get("missing_at_start", 0) for account in accounts]
        if resume_delay:
            # The late camera's missed frames are black, counted and reported; the other camera's are not.
            assert missing[0] == 0 and missing[1] > 0, missing
            assert any("missing coverage" in warning for warning in report[1].get("warnings", [])), report[1].get("warnings")
        for piece, observed in enumerate(seen):
            assert round((observed[0] - observed[1]) * 30) == 0, ("the cameras show the jump on different frames", piece, observed)
            assert 0.0 <= observed[0] - jumps[piece] <= 0.25, ("the jump is not where the clock says", piece, observed, jumps[piece])
        logs = "".join(p.read_text(errors="replace") for p in tmp_path.glob("*.ffmpeg.log"))
        assert token not in logs and native_video.provider().key not in logs
    finally:
        renderer.terminate()
        try:
            renderer.wait(5)
        except subprocess.TimeoutExpired:
            renderer.kill()
        log.close()
