"""Behavior at the boundary between the capture-safety and native-camera branches.

The launch test substitutes only process creation and its progress stream: it tests
command construction, clock interpretation, ownership hooks, and public reporting,
not rendered pictures. Real renderer/FFmpeg acceptance lives in
test_native_video_recording.py and test_recording_faults_e2e.py.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules import capture, child_lifetime, native_video
from modules import studio_camera_preflight as preflight
from modules.audio_input_spec import parse_audio_input
from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.recording import ContainerFormat, EncodingProfile, create_recording_service


KEY = "reconciliation-private-video-key-" + "a" * 32
Usage = namedtuple("Usage", "total used free")


@pytest.fixture
def native_service(tmp_path, monkeypatch):
    monkeypatch.delenv("PUBCAST_FFMPEG", raising=False)
    monkeypatch.delenv("PUBCAST_FFPROBE", raising=False)
    native_video.clear_provider()
    native_video.set_provider({
        "ok": True,
        "host": "127.0.0.1",
        "port": 18999,
        "header": "x-pubcast-video-key",
        "key": KEY,
        "max_fps": 60,
        "max_width": 3840,
        "max_height": 2160,
    })
    native_video.set_room_source(lambda: {"on_air": None, "in_doubt": None})
    # Gate tests should not depend on this machine's optional tools or free disk.
    monkeypatch.setattr(preflight.shutil, "which", lambda name: "/test-bin/" + str(name))
    monkeypatch.setattr(preflight.shutil, "disk_usage", lambda path: Usage(2**40, 0, 2**40))
    cameras = CameraManager()
    cameras.register(CameraSource(
        source_id="rust_cam_1", name="Native camera", location="pubworld", description="",
        transport=CameraTransport.VOXEL_3D, endpoint="rust://rust_cam_1", audio_enabled=False,
    ))
    cameras.set_program_source("rust_cam_1")
    service = create_recording_service(tmp_path, cameras)
    try:
        yield service
    finally:
        native_video.clear_provider()
        native_video.set_room_source(None)


@pytest.mark.parametrize("failure", ["no_ffmpeg", "not_writable", "disk_full"])
def test_native_take_cannot_bypass_machine_gate_even_with_host_override(
    native_service, monkeypatch, failure,
):
    if failure == "no_ffmpeg":
        monkeypatch.setattr(preflight.shutil, "which", lambda name: None)
    elif failure == "disk_full":
        monkeypatch.setattr(preflight.shutil, "disk_usage", lambda path: Usage(1000, 0, 1000))
    else:
        real_open = open

        def unwritable_probe(path, *args, **kwargs):
            if ".preflight-" in str(path):
                raise PermissionError("test recordings folder is read-only")
            return real_open(path, *args, **kwargs)

        monkeypatch.setattr("builtins.open", unwritable_probe)

    with pytest.raises(preflight.PreflightRefusal) as refusal:
        native_service.start_session(
            "refused_native", ["rust_cam_1"], profile_id="broadcast_mp4", operator="test",
            host_override=True, countdown_seconds=0,
        )
    assert failure in {item["code"] for item in refusal.value.report["gate"]["refusals"]}
    assert native_service.list_sessions() == []
    assert not (native_service.recordings_dir / "refused_native").exists()
    assert not list(native_service.recordings_dir.glob(".preflight-*"))


def test_rounding_capacity_never_allows_less_than_two_minutes(native_service, monkeypatch):
    # The broadcast profile is 50 Mbps picture plus 320 kbps sound. Its display
    # rounds 1.96 minutes to 2.0, but the gate still owes the full two minutes.
    bytes_per_minute = (50_000_000 + 320_000) * 1.25 / 8 * 60
    available = int(bytes_per_minute * 1.96)
    monkeypatch.setattr(preflight.shutil, "disk_usage", lambda path: Usage(available, 0, available))
    report = preflight.recording_preflight(
        native_service.cameras, native_service, sources=["rust_cam_1"], mode="camcorder",
    )
    assert any(item["code"] == "disk_full" for item in report["issues"])
    assert report["gate"]["pass"] is False
    with pytest.raises(preflight.PreflightRefusal):
        native_service.start_session(
            "nearly_enough", ["rust_cam_1"], profile_id="broadcast_mp4", operator="test", countdown_seconds=0,
        )
    assert native_service.list_sessions() == []
    assert not (native_service.recordings_dir / "nearly_enough").exists()


def test_native_data_only_take_without_sound_does_not_require_an_encoder(native_service, monkeypatch):
    monkeypatch.setattr(preflight.shutil, "which", lambda name: None)
    report = preflight.recording_preflight(
        native_service.cameras, native_service, sources=["rust_cam_1"], mode="data_only",
    )
    assert report["machine"]["outputs"] == []
    assert report["machine"]["encodes"] is False
    assert report["gate"]["pass"] is True
    assert report["ready"] is True, report["issues"]
    session = native_service.start_session(
        "native_data", ["rust_cam_1"], profile_id="broadcast_mp4", operator="test",
        countdown_seconds=0, mode="data_only",
    )
    assert session.mode == "data_only"


def test_native_main_camera_take_budgets_program_picture_without_phantom_sound(native_service):
    report = preflight.recording_preflight(
        native_service.cameras, native_service, sources=["rust_cam_1"], mode="main_camera",
    )
    assert [output["output"] for output in report["machine"]["outputs"]] == ["program (broadcast_mp4)"]
    assert report["machine"]["encodes"] is True
    assert report["ready"] is True, report["issues"]


def test_requested_microphone_is_gated_before_reserving_native_data_take(native_service, monkeypatch):
    from fastapi import HTTPException
    from modules.production_routes import create_production_router

    monkeypatch.setattr(preflight.shutil, "which", lambda name: None)
    router = create_production_router(native_service.cameras, native_service, None)
    endpoint = next(route.endpoint for route in router.routes if route.path == "/api/recording/start")

    async def body():
        return {
            "session_id": "native_data_with_microphone", "sources": ["rust_cam_1"],
            "mode": "data_only", "audio_input": "alsa:default", "countdown_seconds": 5,
        }

    # A countdown exercises reservation without opening a microphone or renderer.
    # The requested sound still needs an encoder before this take may be reserved.
    with pytest.raises(HTTPException) as refusal:
        asyncio.run(endpoint(
            SimpleNamespace(json=body, headers={}),
            {"user_id": "test-director", "role": "mod", "authenticated": True},
        ))
    assert refusal.value.status_code == 409
    assert "no_ffmpeg" in {item["code"] for item in refusal.value.detail["refusals"]}
    assert native_service.list_sessions() == []
    assert not (native_service.recordings_dir / "native_data_with_microphone").exists()


@pytest.mark.parametrize("audio_input,encodes", [("", False), ("alsa:default", True)])
def test_preflight_route_counts_only_the_requested_microphone_for_native_data(
    native_service, monkeypatch, audio_input, encodes,
):
    from modules.production_routes import create_production_router

    monkeypatch.setattr(preflight.shutil, "which", lambda name: None)
    router = create_production_router(native_service.cameras, native_service, None)
    endpoint = next(route.endpoint for route in router.routes if route.path == "/api/recording/preflight")

    async def body():
        return {"sources": ["rust_cam_1"], "mode": "data_only", "audio_input": audio_input}

    report = asyncio.run(endpoint(SimpleNamespace(json=body, headers={}), {"user_id": "test-director"}))
    assert report["machine"]["encodes"] is encodes
    assert report["ready"] is (not encodes), report["issues"]
    assert report["gate"]["pass"] is (not encodes)
    assert report["machine"]["outputs"] == (
        [{"output": "microphone (audio_only)", "bps": 1_000_000}] if encodes else []
    )
    assert {item["code"] for item in report["gate"]["refusals"]} == ({"no_ffmpeg"} if encodes else set())
    assert native_service.list_sessions() == []


def test_requested_microphone_disk_capacity_is_gated_before_reserving_native_data_take(
    native_service, monkeypatch,
):
    # The default lossless sound stem is budgeted at 1 Mbps plus the 25% disk
    # margin. A picture-free take still needs the full two minutes for this mic.
    microphone = parse_audio_input("alsa:default")
    bytes_per_minute = 1_000_000 * 1.25 / 8 * 60
    available = int(bytes_per_minute * 1.9)
    monkeypatch.setattr(preflight.shutil, "disk_usage", lambda path: Usage(available, 0, available))
    report = preflight.recording_preflight(
        native_service.cameras, native_service, sources=["rust_cam_1"], mode="data_only",
        audio_input=microphone,
    )
    assert report["machine"]["estimated_bytes_per_minute"] == bytes_per_minute
    assert report["machine"]["minutes_of_disk"] == pytest.approx(1.9)
    assert report["gate"]["pass"] is False
    assert {item["code"] for item in report["gate"]["refusals"]} == {"disk_full"}
    with pytest.raises(preflight.PreflightRefusal):
        native_service.start_session(
            "native_mic_disk_short", ["rust_cam_1"], profile_id="broadcast_mp4", operator="test",
            countdown_seconds=5, mode="data_only", audio_input=microphone,
        )
    assert native_service.list_sessions() == []
    assert not (native_service.recordings_dir / "native_mic_disk_short").exists()


@pytest.mark.parametrize("mode,extra_bps", [("main_camera", 1_000_000), ("camcorder", 0)])
def test_microphone_stem_budget_matches_the_selected_recording_mode(native_service, mode, extra_bps):
    # Main-camera mode writes a separate microphone stem; camcorder embeds the
    # microphone in its already-budgeted camera output instead of another file.
    common = {"sources": ["rust_cam_1"], "mode": mode}
    without_mic = preflight.recording_preflight(native_service.cameras, native_service, **common)
    with_mic = preflight.recording_preflight(
        native_service.cameras, native_service, **common, audio_input=parse_audio_input("alsa:default"),
    )
    before = without_mic["machine"]
    after = with_mic["machine"]
    assert sum(output["bps"] for output in after["outputs"]) - sum(
        output["bps"] for output in before["outputs"]
    ) == extra_bps
    assert after["estimated_bytes_per_minute"] - before["estimated_bytes_per_minute"] == extra_bps * 1.25 / 8 * 60
    assert len(after["outputs"]) == len(before["outputs"]) + (1 if extra_bps else 0)
    assert with_mic["ready"] is True, with_mic["issues"]


def test_native_preflight_recognizes_explicit_encoder_tools_outside_path(native_service, tmp_path, monkeypatch):
    for name in ("ffmpeg", "ffprobe"):
        tool = tmp_path / name
        tool.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        tool.chmod(0o700)
        monkeypatch.setenv("PUBCAST_" + name.upper(), str(tool))
    monkeypatch.setattr(preflight.shutil, "which", lambda name: str(name) if Path(name).is_file() else None)
    report = preflight.recording_preflight(
        native_service.cameras, native_service, sources=["rust_cam_1"], mode="camcorder",
    )
    assert report["machine"]["ffmpeg"] == str(tmp_path / "ffmpeg")
    assert report["machine"]["ffprobe"] == str(tmp_path / "ffprobe")
    assert report["ready"] is True, report["issues"]


@pytest.mark.parametrize("state,override,reason", [
    ({"on_air": {"room": "dressing_room", "recording": "never"}, "in_doubt": None}, True, "forbidden"),
    ({"on_air": {"room": "green_room", "recording": "with_permission"}, "in_doubt": None}, False, "consent"),
    ({"on_air": {"room": "lobby", "recording": "allowed"}, "in_doubt": "room change timed out"}, True, "set again"),
    ({"on_air": {"room": "unknown"}, "in_doubt": None}, True, "known recording rule"),
])
def test_preflight_and_start_agree_on_the_native_room_actually_on_air(
    native_service, state, override, reason,
):
    # The camera registry says public PubWorld; its renderer can be showing a
    # different room. A healthy machine cannot turn that into permission.
    native_video.set_room_source(lambda: state)
    report = preflight.recording_preflight(
        native_service.cameras, native_service, sources=["rust_cam_1"], mode="camcorder",
        host_override=override,
    )
    assert report["gate"]["pass"] is True
    assert report["ready"] is False
    assert any(reason in item["message"] for item in report["issues"]), report["issues"]
    with pytest.raises(PermissionError, match=reason):
        native_service.start_session(
            "private_native", ["rust_cam_1"], profile_id="broadcast_mp4", operator="test",
            host_override=override, countdown_seconds=0,
        )
    assert native_service.list_sessions() == []
    assert not (native_service.recordings_dir / "private_native").exists()


def test_native_launch_keeps_the_shared_clock_crash_safety_and_child_ownership(
    native_service, tmp_path, monkeypatch, caplog,
):
    """A native feed goes through the same protected launch path as other media.

    Simulated progress describes buffered content from before process spawn,
    which must retain that earlier clock origin after the native merge.
    """
    launches, adopted = [], []
    monkeypatch.setattr(capture, "_ffmpeg_bin", lambda: "ffmpeg")
    monkeypatch.setattr(capture, "_STARTUP_CHECK_SECONDS", 0)
    monkeypatch.setattr(capture.time, "time", lambda: 1000.0)
    monkeypatch.setattr(child_lifetime, "spawn_kwargs", lambda: {"start_new_session": True})
    monkeypatch.setattr(child_lifetime, "adopt", lambda pid: adopted.append(pid))
    caplog.set_level(logging.INFO, logger="modules.capture")

    async def create_process(*command, **kwargs):
        stream = asyncio.StreamReader()
        stream.feed_data(b"out_time_us=100000\nprogress=continue\nout_time_us=400000\nprogress=end\n")
        stream.feed_eof()
        process = SimpleNamespace(pid=700 + len(launches), stdout=stream, returncode=None)
        launches.append((command, kwargs, process))
        return process

    monkeypatch.setattr(capture.asyncio, "create_subprocess_exec", create_process)
    profile = EncodingProfile(
        profile_id="reconciliation", name="Native test", container=ContainerFormat.MP4,
        video_codec="h264", audio_codec=None, video_bitrate="1Mbps", audio_bitrate=None,
        resolution="640x360", frame_rate="30",
    )

    async def run():
        engine = capture.FFmpegCaptureEngine()
        paths = await engine.start("merged_take", [native_service.cameras.get("rust_cam_1")], profile, tmp_path)
        process = engine._active["merged_take"][0]
        await process.clock.task
        return paths, process, engine.live_report("merged_take")

    paths, process, public_report = asyncio.run(run())
    assert len(paths) == 1 and len(launches) == 1
    command, kwargs, child = launches[0]
    assert adopted == [child.pid]
    assert kwargs["start_new_session"] is True
    assert command[command.index("-stats_period") + 1] == "0.05"
    assert "+frag_keyframe+empty_moov+default_base_moof" in command
    assert command[command.index("-frag_duration") + 1] == "1000000"
    assert command[command.index("-video_size") + 1] == "640x360"
    # Every Rust camera of the take begins on one shared frame, START_LEAD_SECONDS after the start (2026-12-14).
    assert (f"http://127.0.0.1:18999/video/rust_cam_1?width=640&height=360&fps=30&take=merged_take"
            f"&start={1000.0 + capture.native_video.START_LEAD_SECONDS:.6f}") in command
    assert KEY in command[command.index("-headers") + 1]
    assert process.clock.reports == 2
    assert process.clock.content_start == pytest.approx(999.6)
    assert KEY not in caplog.text
    assert KEY not in json.dumps(public_report)


def test_invalid_later_native_source_never_leaves_an_earlier_encoder_running(
    native_service, tmp_path, monkeypatch,
):
    launches = []

    async def spawn(command, source_id, path):
        launches.append(source_id)
        return None

    monkeypatch.setattr(capture, "_ffmpeg_bin", lambda: "ffmpeg")
    # This ordinary source accepts the output size. The native source is later
    # in the list and rejects it, after the old start loop launched source one.
    regular = CameraSource(
        source_id="ordinary", name="Ordinary", location="pubworld", description="",
        transport=CameraTransport.VIRTUAL, endpoint="virtual://ordinary",
    )
    profile = EncodingProfile(
        profile_id="too_large", name="Unsupported native size", container=ContainerFormat.MP4,
        video_codec="h264", audio_codec=None, video_bitrate="1Mbps", audio_bitrate=None,
        resolution="7680x4320", frame_rate="30",
    )
    engine = capture.FFmpegCaptureEngine()
    # Bind the spy to this instance so its signature is exactly the capture hook.
    monkeypatch.setattr(engine, "_spawn", spawn)
    with pytest.raises(ValueError, match="at most"):
        asyncio.run(engine.start(
            "mixed_take", [regular, native_service.cameras.get("rust_cam_1")], profile, tmp_path,
        ))
    assert launches == []
    assert not engine.is_capturing("mixed_take")


class _NativeStopProbe:
    """Recorder substitute for direct production endpoint orchestration tests."""

    def __init__(self, outcome="complete"):
        self.outcome = outcome
        self.recording = True
        self.stop_calls = 0
        self.take = {"take": "native_take", "state": "recording", "error": None}

    def status(self):
        return {"recording": self.recording, "take": dict(self.take)}

    async def stop(self):
        self.stop_calls += 1
        if self.outcome == "exception":
            raise RuntimeError("native encoder refused to stop")
        if self.outcome != "still_running":
            self.recording = False
        state = "recording" if self.recording else self.outcome
        self.take.update(state=state, error=None if state == "complete" else "native capture incomplete")
        return self.status()


def _router_for_native_stop(service, native):
    from modules.production_routes import create_production_router

    class Hub:
        def __init__(self):
            self.state = {}
            self.events = []

        def update_production_state(self, update):
            self.state.update(update)

        async def broadcast_system_event(self, event):
            self.events.append(event)

    hub = Hub()
    router = create_production_router(service.cameras, service, hub, native_recorder=lambda: native)
    panic = next(route.endpoint for route in router.routes if route.path == "/api/production/panic")
    return router, panic, hub


def test_panic_finishes_standalone_native_recording_and_cues_black(native_service):
    native = _NativeStopProbe()
    router, panic, hub = _router_for_native_stop(native_service, native)
    result = asyncio.run(panic({"user_id": "test-director"}))
    assert native.stop_calls == 1 and not native.recording
    assert result["ok"] is True and result["capture_errors"] == []
    assert result["audio_muted"] is True and result["blackout_cued"] is True
    assert hub.state["blackout"] is True and hub.state["on_air"] is False
    assert hub.events[-1]["type"] == "production_panic"


@pytest.mark.parametrize("outcome", ["exception", "still_running", "failed", "ended_early"])
def test_panic_reports_native_stop_failure_instead_of_a_false_success(native_service, outcome):
    native = _NativeStopProbe(outcome)
    router, panic, hub = _router_for_native_stop(native_service, native)
    result = asyncio.run(panic({"user_id": "test-director"}))
    assert native.stop_calls == 1
    assert result["ok"] is False
    assert result["capture_errors"]
    assert all(item["error"] for item in result["capture_errors"])
    assert result["audio_muted"] is True and hub.state["blackout"] is True


def test_shutdown_uses_the_same_native_capture_stop_path(native_service):
    native = _NativeStopProbe()
    router, panic, hub = _router_for_native_stop(native_service, native)
    asyncio.run(router.shutdown_captures())
    assert native.stop_calls == 1 and not native.recording


@pytest.mark.parametrize("transition", ["activate", "resume"])
def test_native_activation_and_resume_recheck_room_before_committing_state(native_service, transition):
    session = native_service.start_session(
        "native_transition", ["rust_cam_1"], profile_id="broadcast_mp4", operator="test",
        host_override=True, countdown_seconds=5 if transition == "activate" else 0,
    )
    if transition == "resume":
        native_service.pause_session(session.session_id, True)
    previous = session.state
    metadata = native_service.recordings_dir / session.session_id / (session.session_id + ".json")
    previous_bytes = metadata.read_bytes()
    native_video.set_room_source(lambda: {"on_air": None, "in_doubt": "renderer room was not confirmed on reconnect"})

    with pytest.raises(PermissionError, match="set again"):
        if transition == "activate":
            native_service.activate_session(session.session_id)
        else:
            native_service.pause_session(session.session_id, False)
    assert session.state == previous
    assert metadata.read_bytes() == previous_bytes


def test_native_resume_endpoint_refuses_unknown_room_before_starting_media(native_service, monkeypatch):
    from fastapi import HTTPException
    from modules.production_routes import create_production_router

    changes = []

    class Capture:
        available = True

        def is_capturing(self, session_id):
            return True

        async def set_paused(self, session_id, paused):
            changes.append((session_id, paused))
            return []

    monkeypatch.setattr(capture, "FFmpegCaptureEngine", Capture)
    session = native_service.start_session(
        "native_pause", ["rust_cam_1"], profile_id="broadcast_mp4", operator="test", countdown_seconds=0,
    )
    native_service.pause_session(session.session_id, True)
    router = create_production_router(native_service.cameras, native_service, None)
    endpoint = next(route.endpoint for route in router.routes if route.path == "/api/recording/{session_id}/pause")
    native_video.set_room_source(lambda: {"on_air": None, "in_doubt": "renderer room was not confirmed on reconnect"})

    async def body():
        return {"paused": False}

    with pytest.raises(HTTPException) as refusal:
        asyncio.run(endpoint(session.session_id, SimpleNamespace(json=body), {"user_id": "test-director"}))
    assert refusal.value.status_code == 409
    assert "set again" in str(refusal.value.detail)
    assert changes == []
    assert session.state.value == "paused"
