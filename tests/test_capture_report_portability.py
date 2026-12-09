"""Capture timing must survive the real session store and portable export.

The capture engine is a controlled completed-source boundary; persistence,
artifact registration, restart, export and import use the real implementations.
"""
import asyncio
import hashlib
import json
import wave
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from modules.cameras import create_default_cameras
from modules.production_routes import CaptureNotFinished, create_production_router
from modules.recording import ContainerFormat, RecordingState, create_recording_service


def take_with_completed_capture(tmp_path, monkeypatch, session_id="timed_take"):
    service = create_recording_service(tmp_path / "host", create_default_cameras())
    session = service.start_session(session_id, ["wide_shot"], profile_id="audio_only",
                                    operator="fixture", countdown_seconds=0, record_data=False)
    media = service._session_dir(session_id) / "wide_shot.wav"
    with wave.open(str(media), "wb") as output:
        output.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        output.writeframes(b"\x12\x00" * 8000)
    reports = [{"source_id": "wide_shot", "output_file": media.name, "media_seconds": 1.0,
                "returncode": 0, "warnings": [], "timing": [
                    {"piece": 1, "file": media.name, "media_seconds": 1.0,
                     "start": 1000.125, "end": 1001.125, "anchored": True}],
                "renderer": {"take": session_id, "pieces": [
                    {"first_slot_unix": 1000.1, "fps": 30, "written": 30}]}}]

    class Engine:
        available = True
        active = True
        stop_calls = 0

        def is_capturing(self, _session_id):
            return self.active

        async def stop(self, _session_id):
            self.stop_calls += 1
            self.active = False
            return [media]

        def report(self, _session_id):
            return reports

    engine = Engine()
    monkeypatch.setattr("modules.capture.FFmpegCaptureEngine", lambda: engine)
    router = create_production_router(service.cameras, service, None)
    return service, session, media, reports, engine, router


@pytest.mark.parametrize("session_id", ["timed_take", "capture_report"])
def test_timing_survives_stop_restart_and_portable_export(tmp_path, monkeypatch, session_id):
    service, session, media, reports, _, router = take_with_completed_capture(tmp_path, monkeypatch, session_id)
    original = media.read_bytes()
    asyncio.run(router.end_take(session_id))
    restored = create_recording_service(service.base_dir, create_default_cameras())
    saved_session = restored.get_session(session_id)
    report_name = "capture_report.data.json" if session_id == "capture_report" else "capture_report.json"
    assert report_name in saved_session.data_files, "stop discarded its capture-clock and native feed evidence"
    payload = json.loads((media.parent / report_name).read_text())
    assert payload["schema"] == "pubcast-capture-report/1"
    assert payload["sources"] == reports
    assert restored.capture_report(session_id) == reports
    assert saved_session.state == RecordingState.STOPPED
    monkeypatch.setattr(restored, "_find_ffmpeg", lambda: None)
    archive = restored.export_session(session_id, container=ContainerFormat.WAV)
    with ZipFile(archive) as bundle:
        archived_report = bundle.read("data/" + report_name)
        assert json.loads(archived_report)["sources"] == reports
        manifest = json.loads(bundle.read("EXPORT_MANIFEST.json"))
        assert manifest["files"]["data/" + report_name]["sha256"] == hashlib.sha256(archived_report).hexdigest()
    destination = create_recording_service(tmp_path / "other_host", create_default_cameras())
    imported = destination.import_session(archive)
    assert destination.capture_report(imported.session_id) == reports
    # Import prefixes physical media filenames; metadata retains the original
    # artifact name that links the preserved report to that media and its hash.
    assert imported.artifacts[0].name == reports[0]["output_file"]
    assert imported.artifacts[0].file_path.read_bytes() == original
    assert media.read_bytes() == original


def test_failed_timing_write_keeps_media_pending_for_the_next_stop(tmp_path, monkeypatch):
    service, session, media, reports, engine, router = take_with_completed_capture(tmp_path, monkeypatch)
    from modules import recording as recording_module
    write = recording_module.write_json
    fail_once = [True]

    def write_report(path, value):
        if Path(path).name == "capture_report.json" and fail_once[0]:
            fail_once[0] = False
            raise OSError("fixture: timing disk write failed")
        return write(path, value)

    monkeypatch.setattr(recording_module, "write_json", write_report)
    with pytest.raises(CaptureNotFinished, match="timing"):
        asyncio.run(router.end_take(session.session_id))
    assert session.state == RecordingState.ACTIVE
    assert media.is_file() and not session.artifacts
    stopped, artifacts, _ = asyncio.run(router.end_take(session.session_id))
    assert stopped.state == RecordingState.STOPPED and len(artifacts) == 1
    assert engine.stop_calls == 1, "retry should register preserved media without another encoder stop"
    assert service.capture_report(session.session_id) == reports


def test_capture_report_does_not_replace_an_unrelated_file(tmp_path, monkeypatch):
    service, session, media, _, _, router = take_with_completed_capture(tmp_path, monkeypatch)
    unrelated = media.parent / "capture_report.json"
    original = b'{"owner_data":"keep this original"}'
    unrelated.write_bytes(original)
    with pytest.raises(CaptureNotFinished, match="timing"):
        asyncio.run(router.end_take(session.session_id))
    assert unrelated.read_bytes() == original
    assert session.state == RecordingState.ACTIVE


def test_failed_attachment_metadata_write_does_not_claim_success_in_memory(tmp_path, monkeypatch):
    service, session, media, reports, _, _ = take_with_completed_capture(tmp_path, monkeypatch)
    metadata = media.parent / (session.session_id + ".json")
    original_metadata = metadata.read_bytes()
    original_updated = session.updated_at

    def cannot_commit(_session):
        raise OSError("fixture: session metadata disk write failed")

    monkeypatch.setattr(service, "_write_metadata", cannot_commit)
    with pytest.raises(OSError, match="metadata disk write"):
        service.write_capture_report(session.session_id, reports)
    assert session.data_files == [], "memory claims data attachment that never reached session metadata"
    assert session.updated_at == original_updated
    assert metadata.read_bytes() == original_metadata
    assert (media.parent / "capture_report.json").is_file(), "the recoverable timing file must remain"


def test_capture_report_rejects_a_symlink_without_touching_its_target(tmp_path, monkeypatch):
    service, session, media, _, _, router = take_with_completed_capture(tmp_path, monkeypatch)
    original = tmp_path / "outside.json"
    original.write_bytes(b"preserve outside file")
    link = media.parent / "capture_report.json"
    link.symlink_to(original)
    with pytest.raises(CaptureNotFinished, match="timing"):
        asyncio.run(router.end_take(session.session_id))
    assert link.is_symlink() and original.read_bytes() == b"preserve outside file"


@pytest.mark.parametrize("failure", ["encoder", "timing"])
def test_panic_keeps_failed_finalization_pending_and_retries(tmp_path, monkeypatch, failure):
    service, session, media, _, engine, router = take_with_completed_capture(tmp_path, monkeypatch)
    panic = next(route.endpoint for route in router.routes if route.path == "/api/production/panic")
    if failure == "encoder":
        original = engine.stop

        async def cannot_stop(_session_id):
            raise RuntimeError("fixture: encoder has not stopped")

        monkeypatch.setattr(engine, "stop", cannot_stop)
        restore = lambda: monkeypatch.setattr(engine, "stop", original)
    else:
        original = service.write_capture_report

        def cannot_save(_session_id, reports):
            raise OSError("fixture: timing disk write failed")

        monkeypatch.setattr(service, "write_capture_report", cannot_save)
        restore = lambda: monkeypatch.setattr(service, "write_capture_report", original)

    result = asyncio.run(panic({"user_id": "fixture"}))
    assert not result["ok"] and result["capture_errors"]
    assert result["sessions_stopped"] == []
    assert session.state == RecordingState.ACTIVE, "failed finalization must remain retryable, not claim stopped"
    assert engine.active is (failure == "encoder")
    assert media.is_file()
    restore()
    result = asyncio.run(panic({"user_id": "fixture"}))
    assert result["ok"] and not result["capture_errors"]
    assert result["sessions_stopped"] == [session.session_id]
    assert session.state == RecordingState.STOPPED and not engine.active
    assert len(session.artifacts) == 1


@pytest.mark.parametrize("entry_point", ["stop", "studio_action"])
def test_both_stop_entry_points_restore_saved_reports_after_restart(tmp_path, monkeypatch, entry_point):
    service, session, _, reports, engine, router = take_with_completed_capture(tmp_path, monkeypatch)
    asyncio.run(router.end_take(session.session_id))
    restored = create_recording_service(service.base_dir, create_default_cameras())
    monkeypatch.setattr(engine, "report", lambda _session_id: [])
    restarted = create_production_router(restored.cameras, restored, None)

    async def request_json():
        return {"session_id": session.session_id, "confirm": True}

    if entry_point == "stop":
        endpoint = next(route.endpoint for route in restarted.routes if route.path == "/api/recording/{session_id}/stop")
        result = asyncio.run(endpoint(session.session_id, identity={"user_id": "fixture"}))
    else:
        endpoint = next(route.endpoint for route in restarted.routes if route.path == "/api/studio/actions/{action_id}")
        response = asyncio.run(endpoint("recording.stop", SimpleNamespace(json=request_json),
                                        identity={"user_id": "fixture"}))
        assert response["ok"]
        result = response["result"]
    assert result["capture_report"] == reports
