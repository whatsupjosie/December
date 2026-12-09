"""A canceled request must not detach a mode's picture/sound startup from stop."""
import asyncio
import math
import shutil
import struct
import subprocess
import wave

import pytest

from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.production_routes import create_production_router
from modules.recording import RecordingState, create_recording_service


@pytest.mark.parametrize("cancel_request", [False, True])
def test_stop_waits_for_the_whole_mode_start_before_finalizing(tmp_path, monkeypatch, cancel_request):
    async def scenario():
        cameras = CameraManager()
        recording = create_recording_service(tmp_path, cameras)
        session = recording.start_session(
            "mode_start", [], profile_id="broadcast_mp4", operator="fixture", countdown_seconds=0,
            mode="data_only", record_data=True,
        )
        router = create_production_router(cameras, recording, None)
        entered = asyncio.Event()
        release = asyncio.Event()
        completed = asyncio.Event()
        ended = asyncio.Event()
        canceled = []

        async def begin(_session, **kwargs):
            entered.set()
            try:
                await release.wait()
                completed.set()
                return []
            except asyncio.CancelledError:
                canceled.append(True)
                raise

        async def end(_session_id):
            assert completed.is_set(), "mode stop raced past its unfinished media start"
            ended.set()
            return []

        monkeypatch.setattr(router.recording_modes, "begin", begin)
        monkeypatch.setattr(router.recording_modes, "end", end)
        request = asyncio.create_task(router.begin_take(session))
        await entered.wait()
        if cancel_request:
            request.cancel()
            await asyncio.gather(request, return_exceptions=True)
            assert not canceled, "request cancellation canceled the mode's owned media start"
        stopping = asyncio.create_task(router.shutdown_captures())
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert not ended.is_set(), "stop finalized mode before start returned its outputs"
        release.set()
        await asyncio.wait_for(stopping, timeout=2)
        await asyncio.gather(request, return_exceptions=True)
        assert completed.is_set() and ended.is_set()
        assert session.state == RecordingState.STOPPED

    asyncio.run(scenario())


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
                    reason="real mode-media regression requires FFmpeg and ffprobe")
def test_canceled_mode_request_still_registers_and_decodes_its_started_sound(tmp_path, monkeypatch):
    source = tmp_path / "fixture.wav"
    with wave.open(str(source), "wb") as output:
        output.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        output.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(2 * math.pi * 440 * i / 16000)))
                                    for i in range(16000 * 4)))

    async def scenario():
        cameras = CameraManager()
        cameras.register(CameraSource(
            source_id="tone", name="Synthetic tone file", location="pubworld", description="test fixture",
            transport=CameraTransport.FILE, endpoint=str(source), audio_enabled=True,
        ))
        recording = create_recording_service(tmp_path / "data", cameras)
        session = recording.start_session(
            "mode_sound", ["tone"], profile_id="broadcast_mp4", operator="fixture",
            countdown_seconds=0, mode="data_only", record_data=True,
        )
        router = create_production_router(cameras, recording, None)
        engine = router.recording_modes.capture_engine
        spawn = engine._spawn
        opened = asyncio.Event()
        release = asyncio.Event()
        children = []

        async def delayed_return(*args):
            child = await spawn(*args)
            assert child is not None
            children.append(child)
            opened.set()
            await release.wait()
            return child

        monkeypatch.setattr(engine, "_spawn", delayed_return)
        request = asyncio.create_task(router.begin_take(session))
        try:
            await asyncio.wait_for(opened.wait(), timeout=10)
            request.cancel()
            await asyncio.gather(request, return_exceptions=True)
            # The owned start must finish recording its output key before stop.
            release.set()
            await asyncio.sleep(0.6)
            stopped, artifacts, _ = await asyncio.wait_for(router.end_take(session.session_id), timeout=15)
            assert stopped.state == RecordingState.STOPPED
            sounds = [item for item in artifacts if item["format"] == "wav"]
            assert len(sounds) == 1 and sounds[0]["size_bytes"] > 1000, artifacts
            assert all(child.proc.returncode is not None for child in children)
            assert engine.active_sessions() == []
            return sounds[0]["file_path"]
        finally:
            release.set()
            await router.shutdown_captures()
            await engine.shutdown()

    path = asyncio.run(scenario())
    decoded = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "null", "-"],
                             capture_output=True, timeout=20)
    assert decoded.returncode == 0 and not decoded.stderr, decoded.stderr.decode(errors="replace")
