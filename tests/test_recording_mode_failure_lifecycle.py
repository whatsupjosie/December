"""Mode failure ownership with controlled encoder boundaries, not media acceptance.

Real session storage, route stop/PANIC, and artifact registration are exercised.
The engine writes small PCM fixtures directly; no FFmpeg, renderer or network runs.
"""
import asyncio
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import wave

from fastapi import HTTPException
import pytest

from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.production_routes import create_production_router
from modules.recording import RecordingState, create_recording_service
from modules.recording_modes import ModeFinalizationError, ModeTake, RecordingModeController


class ControlledEngine:
    available = True

    def __init__(self):
        self.live = set()
        self.paths = {}
        self.start_errors = set()
        self.stop_errors = {}
        self.stop_calls = []

    def _open(self, key, path):
        with wave.open(str(path), "wb") as output:
            output.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            output.writeframes(b"\x12\x00" * 80)
        self.paths[key] = path
        self.live.add(key)
        if key in self.start_errors:
            raise OSError("fixture: startup failed after retaining partial media")
        return [path]

    async def start(self, key, sources, profile, folder, **kwargs):
        return self._open(key, folder / (sources[0].source_id + ".wav"))

    async def start_audio_input(self, key, audio_input, profile, folder, *, name):
        return self._open(key, folder / (name + ".wav"))

    async def stop(self, key):
        self.stop_calls.append(key)
        failure = self.stop_errors.pop(key, None)
        if failure == "exception":
            raise RuntimeError("fixture: encoder did not stop")
        if failure == "still_running":
            return []
        self.live.discard(key)
        return [self.paths[key]] if key in self.paths else []

    def is_capturing(self, key):
        return key in self.live

    def startup_failures(self, key):
        return []

    def report(self, key):
        path = self.paths.get(key)
        return ([{"source_id": path.stem, "output_file": path.name, "returncode": 0,
                  "encoded_seconds": 0.01, "warnings": []}] if path else [])


def setup_mode(tmp_path, monkeypatch, *, kind="sound", names=("sound",), router=False):
    cameras = CameraManager()
    for name in names if kind != "microphone" else ():
        cameras.register(CameraSource(
            source_id=name, name=name, location="pubworld", description="controlled encoder fixture",
            transport=CameraTransport.RTSP, endpoint="rtsp://unused/" + name,
            audio_enabled=kind != "program"))
    if kind == "program":
        cameras.set_program_source(names[0])
    recording = create_recording_service(tmp_path, cameras)
    session = recording.start_session(
        "failure_take", [camera.source_id for camera in cameras.list_sources()], profile_id="broadcast_mp4",
        operator="fixture", countdown_seconds=0, mode="main_camera" if kind == "program" else "data_only",
        record_data=True)
    engine = ControlledEngine()
    # Segment/media inspection is another explicit controlled boundary here.
    monkeypatch.setattr("modules.recording_modes.probe_media",
                        lambda _path: {"duration": 0.01, "audio": True, "video": False})
    monkeypatch.setattr(ModeTake, "_render_program",
                        lambda _take, _profile: {"state": "failed", "error": "controlled assembly boundary"})
    microphone = SimpleNamespace(describe=lambda: "fixture microphone") if kind == "microphone" else None
    if router:
        monkeypatch.setattr("modules.capture.FFmpegCaptureEngine", lambda: engine)
        owner = create_production_router(cameras, recording, None)
        controller = owner.recording_modes
    else:
        controller = RecordingModeController(cameras=cameras, recording=recording, capture_engine=engine)
        owner = None
    return recording, session, engine, controller, microphone, owner


def test_a_failed_sound_start_waits_for_its_sibling_before_stop(tmp_path, monkeypatch):
    async def scenario():
        recording, session, engine, controller, _, _ = setup_mode(tmp_path, monkeypatch, names=("bad", "late"))
        entered, release = asyncio.Event(), asyncio.Event()
        original = engine.start

        async def start(key, *args, **kwargs):
            if key.endswith("~bad"):
                raise OSError("fixture: first source cannot start")
            entered.set()
            await release.wait()
            return await original(key, *args, **kwargs)

        monkeypatch.setattr(engine, "start", start)
        starting = asyncio.create_task(controller.begin(session))
        try:
            await entered.wait()
            for _ in range(6):
                await asyncio.sleep(0)
            assert not starting.done(), "a failed sibling detached a still-running source start"
        finally:
            release.set()
            await starting
            artifacts = await controller.end(session.session_id)
        assert not engine.live
        assert session.session_id + "~sound~late" in engine.stop_calls
        assert len(artifacts) == len(recording.get_session(session.session_id).artifacts) == 1

    asyncio.run(scenario())


def test_a_failed_program_start_waits_for_its_sound_job(tmp_path, monkeypatch):
    async def scenario():
        _, session, _, controller, _, _ = setup_mode(tmp_path, monkeypatch, kind="program")
        entered, release = asyncio.Event(), asyncio.Event()

        async def broken_program(_take):
            raise OSError("fixture: program failed")

        async def slow_sound(_take):
            entered.set()
            await release.wait()
            return []

        monkeypatch.setattr(ModeTake, "_start_program", broken_program)
        monkeypatch.setattr(ModeTake, "_start_sound", slow_sound)
        starting = asyncio.create_task(controller.begin(session))
        try:
            await entered.wait()
            for _ in range(6):
                await asyncio.sleep(0)
            assert not starting.done(), "picture failure detached the still-running sound startup"
        finally:
            release.set()
            await starting
            await controller.end(session.session_id)

    asyncio.run(scenario())


@pytest.mark.parametrize("kind", ["sound", "microphone", "program"])
def test_failed_start_retains_its_partial_encoder_key_and_media(tmp_path, monkeypatch, kind):
    async def scenario():
        recording, session, engine, controller, microphone, _ = setup_mode(tmp_path, monkeypatch, kind=kind)
        suffix = {"sound": "~sound~sound", "microphone": "~microphone", "program": "~pgm0001"}[kind]
        key = session.session_id + suffix
        engine.start_errors.add(key)
        await controller.begin(session, audio_input=microphone)
        original = engine.paths[key].read_bytes()
        artifacts = await controller.end(session.session_id)
        assert not engine.live, "the failed start's retained process key was forgotten"
        assert engine.stop_calls == [key]
        assert len(artifacts) == len(recording.get_session(session.session_id).artifacts) == 1
        assert Path(artifacts[0]["file_path"]).read_bytes() == original

    asyncio.run(scenario())


@pytest.mark.parametrize("kind", ["sound", "microphone", "program"])
@pytest.mark.parametrize("failure", ["exception", "still_running"])
def test_failed_mode_stop_preserves_ownership_for_retry(tmp_path, monkeypatch, kind, failure):
    async def scenario():
        recording, session, engine, controller, microphone, _ = setup_mode(tmp_path, monkeypatch, kind=kind)
        await controller.begin(session, audio_input=microphone)
        key, = engine.live
        engine.stop_errors[key] = failure
        with pytest.raises(ModeFinalizationError):
            await controller.end(session.session_id)
        assert session.session_id in controller._takes
        assert session.session_id not in controller._finished
        assert key in engine.live
        artifacts = await controller.end(session.session_id)
        assert not engine.live and engine.stop_calls == [key, key]
        assert session.session_id not in controller._takes
        assert len(artifacts) == len(recording.get_session(session.session_id).artifacts) == 1

    asyncio.run(scenario())


def test_mode_artifact_registration_failure_retries_only_pending_media(tmp_path, monkeypatch):
    async def scenario():
        recording, session, engine, controller, _, _ = setup_mode(tmp_path, monkeypatch, names=("a", "b"))
        await controller.begin(session)
        originals = {path: path.read_bytes() for path in engine.paths.values()}
        register = recording.register_artifact
        attempts = Counter()

        def flaky_registration(session_id, path, **kwargs):
            attempts[path.name] += 1
            if path.name == "sound_b.wav" and attempts[path.name] == 1:
                raise OSError("fixture: artifact metadata disk write failed")
            return register(session_id, path, **kwargs)

        monkeypatch.setattr(recording, "register_artifact", flaky_registration)
        with pytest.raises(ModeFinalizationError):
            await controller.end(session.session_id)
        assert not engine.live and len(session.artifacts) == 1
        assert session.session_id in controller._takes
        artifacts = await controller.end(session.session_id)
        assert len(artifacts) == 1 and len(session.artifacts) == 2
        assert attempts == {"sound_a.wav": 1, "sound_b.wav": 2}
        assert len(engine.stop_calls) == 2, "retry restarted source finalization instead of registering kept media"
        assert all(path.read_bytes() == content for path, content in originals.items())

    asyncio.run(scenario())


def test_one_failed_stop_keeps_the_finished_siblings_media_for_retry(tmp_path, monkeypatch):
    async def scenario():
        _, session, engine, controller, _, _ = setup_mode(tmp_path, monkeypatch, names=("a", "b"))
        await controller.begin(session)
        failed_key = session.session_id + "~sound~a"
        completed_key = session.session_id + "~sound~b"
        original = engine.paths[completed_key].read_bytes()
        engine.stop_errors[failed_key] = "exception"
        with pytest.raises(ModeFinalizationError):
            await controller.end(session.session_id)
        assert engine.live == {failed_key}, "one stop failure prevented the other source from stopping"
        assert Counter(engine.stop_calls) == {failed_key: 1, completed_key: 1}
        artifacts = await controller.end(session.session_id)
        assert not engine.live and len(artifacts) == len(session.artifacts) == 2
        assert Counter(engine.stop_calls) == {failed_key: 2, completed_key: 1}
        assert engine.paths[completed_key].read_bytes() == original

    asyncio.run(scenario())


@pytest.mark.parametrize("entry_point", ["stop", "panic"])
def test_failed_mode_finalization_keeps_route_active_then_retries(tmp_path, monkeypatch, entry_point):
    async def scenario():
        _, session, engine, _, _, router = setup_mode(tmp_path, monkeypatch, router=True)
        await router.begin_take(session)
        key, = engine.live
        engine.stop_errors[key] = "exception"
        path = "/api/recording/{session_id}/stop" if entry_point == "stop" else "/api/production/panic"
        endpoint = next(route.endpoint for route in router.routes if route.path == path)

        async def invoke():
            return await (endpoint(session.session_id, identity={"user_id": "fixture"}) if entry_point == "stop"
                          else endpoint(identity={"user_id": "fixture"}))

        if entry_point == "stop":
            with pytest.raises(HTTPException) as error:
                await invoke()
            assert error.value.status_code == 409
        else:
            result = await invoke()
            assert not result["ok"] and result["capture_errors"] and not result["sessions_stopped"]
        assert session.state == RecordingState.ACTIVE and key in engine.live
        await invoke()
        assert session.state == RecordingState.STOPPED and not engine.live
        assert len(session.artifacts) == 1 and engine.stop_calls == [key, key]

    asyncio.run(scenario())


def test_background_program_stop_failure_keeps_the_segment_retryable(tmp_path, monkeypatch):
    async def scenario():
        _, session, engine, controller, _, _ = setup_mode(tmp_path, monkeypatch, kind="program")
        await controller.begin(session)
        take = controller._takes[session.session_id]
        segment, = take.segments.values()
        engine.stop_errors[segment.key] = "exception"
        take._close_later(segment.index)
        await take._closes_finished()
        assert segment.state == "closing", "a failed background stop claimed the live encoder was stopped"
        artifacts = await controller.end(session.session_id)
        assert not engine.live and engine.stop_calls == [segment.key, segment.key]
        assert len(artifacts) == 1

    asyncio.run(scenario())


def test_failed_program_start_uses_reserved_output_without_touching_an_existing_file(tmp_path, monkeypatch):
    async def scenario():
        recording, session, engine, controller, _, _ = setup_mode(tmp_path, monkeypatch, kind="program")
        folder = recording._session_dir(session.session_id)
        predicted = folder / "program_0001_sound.mp4"
        original = b"previous original must remain untouched"
        predicted.write_bytes(original)
        actual = folder / "program_0001_sound-2.mp4"
        key = session.session_id + "~pgm0001"
        engine.start_errors.add(key)

        async def interrupted_start(start_key, *args, **kwargs):
            return engine._open(start_key, actual)

        monkeypatch.setattr(engine, "start", interrupted_start)
        await controller.begin(session)
        partial = actual.read_bytes()
        segment, = controller._takes[session.session_id].segments.values()
        artifacts = await controller.end(session.session_id)
        assert predicted.read_bytes() == original
        assert actual.read_bytes() == partial and not engine.live
        assert len(artifacts) == 1 and Path(artifacts[0]["file_path"]) == actual
        assert segment.file == actual, "predicted filename selected an unrelated preserved original"
        assert segment.report["output_file"] == actual.name
        saved = json.loads((folder / "recording_mode.json").read_text())
        assert saved["program"]["segments"][0]["file"] == actual.name

    asyncio.run(scenario())


def test_stop_closes_scene_before_encoder_drain_and_retries_failed_metadata(tmp_path, monkeypatch):
    from modules import recording_modes as modes

    async def scenario():
        recording, session, engine, controller, mic, _ = setup_mode(tmp_path, monkeypatch, kind="microphone")
        await controller.begin(session, audio_input=mic)
        take = controller._takes[session.session_id]
        stop = engine.stop

        async def drain(key):
            assert take.data.closed
            assert not take.data.record("after.stop", {})
            return await stop(key)

        monkeypatch.setattr(engine, "stop", drain)
        write = modes.write_json

        def full_disk(path, value):
            if path.name == modes.MODE_RECORD_FILE:
                raise OSError("disk full")
            return write(path, value)

        monkeypatch.setattr(modes, "write_json", full_disk)
        with pytest.raises(ModeFinalizationError, match="disk full"):
            await controller.end(session.session_id)
        assert not engine.live
        monkeypatch.setattr(modes, "write_json", write)
        await controller.end(session.session_id)
        assert len(engine.stop_calls) == len(session.artifacts) == 1
        saved = json.loads((take.dir / modes.MODE_RECORD_FILE).read_text())
        assert saved["state"] == "stopped" and saved["microphone"]["file"] == "microphone.wav"
    asyncio.run(scenario())


def test_failed_microphone_is_named_on_the_session_after_restart(tmp_path, monkeypatch):
    async def scenario():
        recording, session, engine, controller, mic, _ = setup_mode(tmp_path, monkeypatch, kind="microphone")
        await controller.begin(session, audio_input=mic)
        monkeypatch.setattr(engine, "report", lambda key: [{"failed": True, "error": "input disconnected"}])
        await controller.end(session.session_id)
        recording.stop_session(session.session_id)
        reopened = create_recording_service(tmp_path, recording.cameras)
        errors = reopened.get_session(session.session_id).capture_errors
        assert errors == [{"source_id": "microphone", "phase": "stop", "error": "input disconnected"}]
        assert session.artifacts[0].file_path.exists()
    asyncio.run(scenario())
