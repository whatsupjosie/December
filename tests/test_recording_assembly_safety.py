"""Recording admission and safety using existing non-native camera paths.

Tool/disk/process inputs are controlled here. Actual media verification remains
in the capture and mode lifecycle tests; these cases do not open a microphone.
"""
from __future__ import annotations

import asyncio
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules import capture
from modules import studio_camera_preflight as preflight
from modules.audio_input_spec import parse_audio_input
from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.recording import create_recording_service

Usage = namedtuple("Usage", "total used free")


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.delenv("PUBCAST_FFMPEG", raising=False)
    monkeypatch.delenv("PUBCAST_FFPROBE", raising=False)
    monkeypatch.setattr(preflight.shutil, "which", lambda name: "/test-bin/" + str(name))
    monkeypatch.setattr(preflight.shutil, "disk_usage", lambda path: Usage(2**40, 0, 2**40))
    cameras = CameraManager()
    cameras.register(CameraSource(
        source_id="virtual_camera", name="Virtual fixture", location="pubworld", description="",
        transport=CameraTransport.VIRTUAL, endpoint="virtual://fixture", audio_enabled=False,
    ))
    cameras.set_program_source("virtual_camera")
    return create_recording_service(tmp_path, cameras)


def test_rounding_capacity_never_allows_less_than_two_minutes(service, monkeypatch):
    # The broadcast profile is 50 Mbps picture plus 320 kbps sound. Its display
    # rounds 1.96 minutes to 2.0, but the gate still owes the full two minutes.
    bytes_per_minute = (50_000_000 + 320_000) * 1.25 / 8 * 60
    available = int(bytes_per_minute * 1.96)
    monkeypatch.setattr(preflight.shutil, "disk_usage", lambda path: Usage(available, 0, available))
    report = preflight.recording_preflight(
        service.cameras, service, sources=["virtual_camera"], mode="camcorder",
    )
    assert any(item["code"] == "disk_full" for item in report["issues"])
    assert report["gate"]["pass"] is False
    with pytest.raises(preflight.PreflightRefusal):
        service.start_session(
            "nearly_enough", ["virtual_camera"], profile_id="broadcast_mp4", operator="test", countdown_seconds=0,
        )
    assert service.list_sessions() == []
    assert not (service.recordings_dir / "nearly_enough").exists()


def test_virtual_data_only_take_without_sound_does_not_require_an_encoder(service, monkeypatch):
    monkeypatch.setattr(preflight.shutil, "which", lambda name: None)
    report = preflight.recording_preflight(
        service.cameras, service, sources=["virtual_camera"], mode="data_only",
    )
    assert report["machine"]["outputs"] == []
    assert report["machine"]["encodes"] is False
    assert report["gate"]["pass"] is True
    assert report["ready"] is True, report["issues"]
    session = service.start_session(
        "virtual_data", ["virtual_camera"], profile_id="broadcast_mp4", operator="test",
        countdown_seconds=0, mode="data_only",
    )
    assert session.mode == "data_only"


@pytest.mark.parametrize("transport,audio_enabled,stems", [
    (CameraTransport.SRT, True, 1), (CameraTransport.SRT, False, 0),
    (CameraTransport.VIRTUAL, True, 0), (CameraTransport.WEBCAM, True, 0),
])
def test_sound_budget_matches_actual_transport_and_audio_flag(service, transport, audio_enabled, stems):
    camera = service.cameras.get("virtual_camera")
    camera.transport, camera.audio_enabled = transport, audio_enabled
    outputs = preflight._outputs(service, "data_only", [camera.source_id], "broadcast_mp4")
    assert len(outputs) == stems
    assert all(item["output"].endswith("sound (audio_only)") for item in outputs)


@pytest.mark.parametrize("transition", ["activate", "resume"])
def test_activation_and_resume_recheck_changed_room_policy(service, transition):
    session = service.start_session(
        "policy_transition", ["virtual_camera"], profile_id="broadcast_mp4", operator="test",
        countdown_seconds=5 if transition == "activate" else 0,
    )
    if transition == "resume":
        service.pause_session(session.session_id, True)
    previous = session.state
    metadata = service.recordings_dir / session.session_id / (session.session_id + ".json")
    previous_bytes = metadata.read_bytes()
    service.configure_room_privacy({"pubworld": {"recording": "never"}})
    with pytest.raises(PermissionError, match="forbidden"):
        if transition == "activate":
            service.activate_session(session.session_id)
        else:
            service.pause_session(session.session_id, False)
    assert session.state == previous
    assert metadata.read_bytes() == previous_bytes


def test_resume_endpoint_rechecks_permission_before_reopening_media(service, monkeypatch):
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
    session = service.start_session(
        "policy_resume", ["virtual_camera"], profile_id="broadcast_mp4", operator="test", countdown_seconds=0,
    )
    service.pause_session(session.session_id, True)
    router = create_production_router(service.cameras, service, None)
    endpoint = next(route.endpoint for route in router.routes if route.path == "/api/recording/{session_id}/pause")
    service.configure_room_privacy({"pubworld": {"recording": "never"}})

    async def body():
        return {"paused": False}

    with pytest.raises(HTTPException) as refusal:
        asyncio.run(endpoint(session.session_id, SimpleNamespace(json=body), {"user_id": "test-director"}))
    assert refusal.value.status_code == 409
    assert "forbidden" in str(refusal.value.detail)
    assert changes == []
    assert session.state.value == "paused"


def test_native_pose_only_refusal_is_preserved_at_admission_and_capture(service, monkeypatch, tmp_path):
    camera = CameraSource("pose_only", "Pose only", "pubworld", "", CameraTransport.VOXEL_3D,
                          "rust://pose_only", audio_enabled=False)
    service.cameras.register(camera)
    report = preflight.recording_preflight(service.cameras, service, sources=[camera.source_id])
    assert not report["ready"]
    assert any(issue["code"] == "native_media_unavailable" for issue in report["camera_reports"][0]["issues"])
    with pytest.raises(ValueError, match="camera video is not connected"):
        service.start_session("native_refused", [camera.source_id], profile_id="broadcast_mp4",
                              operator="test", host_override=True, countdown_seconds=0)

    engine = capture.FFmpegCaptureEngine()
    opened = []

    async def forbidden_spawn(*args):
        opened.append(args)
        raise AssertionError("an encoder started before the later source was validated")

    monkeypatch.setattr(engine, "_spawn", forbidden_spawn)
    with pytest.raises(ValueError, match="camera video is not connected"):
        asyncio.run(engine.start("refused_capture", [service.cameras.get("virtual_camera"), camera],
                                 service.get_profile("broadcast_mp4"), tmp_path))
    assert opened == []
    assert not engine.is_capturing("refused_capture")


def test_virtual_main_camera_take_budgets_program_picture_without_phantom_sound(service):
    report = preflight.recording_preflight(
        service.cameras, service, sources=["virtual_camera"], mode="main_camera",
    )
    assert [output["output"] for output in report["machine"]["outputs"]] == ["program (broadcast_mp4)"]
    assert report["machine"]["encodes"] is True
    assert report["ready"] is True, report["issues"]


def test_requested_microphone_is_gated_before_reserving_virtual_data_take(service, monkeypatch):
    from fastapi import HTTPException
    from modules.production_routes import create_production_router

    monkeypatch.setattr(preflight.shutil, "which", lambda name: None)
    router = create_production_router(service.cameras, service, None)
    endpoint = next(route.endpoint for route in router.routes if route.path == "/api/recording/start")

    async def body():
        return {
            "session_id": "virtual_data_with_microphone", "sources": ["virtual_camera"],
            "mode": "data_only", "audio_input": "alsa:default", "countdown_seconds": 5,
        }

    # A countdown exercises reservation without opening a microphone.
    # The requested sound still needs an encoder before this take may be reserved.
    with pytest.raises(HTTPException) as refusal:
        asyncio.run(endpoint(
            SimpleNamespace(json=body, headers={}),
            {"user_id": "test-director", "role": "mod", "authenticated": True},
        ))
    assert refusal.value.status_code == 409
    assert "no_ffmpeg" in {item["code"] for item in refusal.value.detail["refusals"]}
    assert service.list_sessions() == []
    assert not (service.recordings_dir / "virtual_data_with_microphone").exists()


@pytest.mark.parametrize("audio_input,encodes", [("", False), ("alsa:default", True)])
def test_preflight_route_counts_only_the_requested_microphone_for_virtual_data(
    service, monkeypatch, audio_input, encodes,
):
    from modules.production_routes import create_production_router

    monkeypatch.setattr(preflight.shutil, "which", lambda name: None)
    router = create_production_router(service.cameras, service, None)
    endpoint = next(route.endpoint for route in router.routes if route.path == "/api/recording/preflight")

    async def body():
        return {"sources": ["virtual_camera"], "mode": "data_only", "audio_input": audio_input}

    report = asyncio.run(endpoint(SimpleNamespace(json=body, headers={}), {"user_id": "test-director"}))
    assert report["machine"]["encodes"] is encodes
    assert report["ready"] is (not encodes), report["issues"]
    assert report["gate"]["pass"] is (not encodes)
    assert report["machine"]["outputs"] == (
        [{"output": "microphone (audio_only)", "bps": 1_000_000}] if encodes else []
    )
    assert {item["code"] for item in report["gate"]["refusals"]} == ({"no_ffmpeg"} if encodes else set())
    assert service.list_sessions() == []


def test_requested_microphone_disk_capacity_is_gated_before_reserving_virtual_data_take(
    service, monkeypatch,
):
    # The default lossless sound stem is budgeted at 1 Mbps plus the 25% disk
    # margin. A picture-free take still needs the full two minutes for this mic.
    microphone = parse_audio_input("alsa:default")
    bytes_per_minute = 1_000_000 * 1.25 / 8 * 60
    available = int(bytes_per_minute * 1.9)
    monkeypatch.setattr(preflight.shutil, "disk_usage", lambda path: Usage(available, 0, available))
    report = preflight.recording_preflight(
        service.cameras, service, sources=["virtual_camera"], mode="data_only",
        audio_input=microphone,
    )
    assert report["machine"]["estimated_bytes_per_minute"] == bytes_per_minute
    assert report["machine"]["minutes_of_disk"] == pytest.approx(1.9)
    assert report["gate"]["pass"] is False
    assert {item["code"] for item in report["gate"]["refusals"]} == {"disk_full"}
    with pytest.raises(preflight.PreflightRefusal):
        service.start_session(
            "virtual_mic_disk_short", ["virtual_camera"], profile_id="broadcast_mp4", operator="test",
            countdown_seconds=5, mode="data_only", audio_input=microphone,
        )
    assert service.list_sessions() == []
    assert not (service.recordings_dir / "virtual_mic_disk_short").exists()


@pytest.mark.parametrize("mode,extra_bps", [("main_camera", 1_000_000), ("camcorder", 0)])
def test_microphone_stem_budget_matches_the_selected_recording_mode(service, mode, extra_bps):
    # Main-camera mode writes a separate microphone stem; camcorder embeds the
    # microphone in its already-budgeted camera output instead of another file.
    common = {"sources": ["virtual_camera"], "mode": mode}
    without_mic = preflight.recording_preflight(service.cameras, service, **common)
    with_mic = preflight.recording_preflight(
        service.cameras, service, **common, audio_input=parse_audio_input("alsa:default"),
    )
    before = without_mic["machine"]
    after = with_mic["machine"]
    assert sum(output["bps"] for output in after["outputs"]) - sum(
        output["bps"] for output in before["outputs"]
    ) == extra_bps
    assert after["estimated_bytes_per_minute"] - before["estimated_bytes_per_minute"] == extra_bps * 1.25 / 8 * 60
    assert len(after["outputs"]) == len(before["outputs"]) + (1 if extra_bps else 0)
    assert with_mic["ready"] is True, with_mic["issues"]


def test_virtual_preflight_recognizes_explicit_encoder_tools_outside_path(service, tmp_path, monkeypatch):
    for name in ("ffmpeg", "ffprobe"):
        tool = tmp_path / name
        tool.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        tool.chmod(0o700)
        monkeypatch.setenv("PUBCAST_" + name.upper(), str(tool))
    monkeypatch.setattr(preflight.shutil, "which", lambda name: str(name) if Path(name).is_file() else None)
    report = preflight.recording_preflight(
        service.cameras, service, sources=["virtual_camera"], mode="camcorder",
    )
    assert report["machine"]["ffmpeg"] == str(tmp_path / "ffmpeg")
    assert report["machine"]["ffprobe"] == str(tmp_path / "ffprobe")
    assert report["ready"] is True, report["issues"]
