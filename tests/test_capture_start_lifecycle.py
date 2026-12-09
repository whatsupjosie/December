"""Interrupted start keeps ownership of encoders and of their partial recordings.

These are controlled process-boundary tests, not media acceptance: process creation,
process exit and ffprobe results are substituted. The capture engine's startup,
termination, reporting and subsequent stop paths execute normally.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules import capture


class ControlledProcess:
    def __init__(self):
        self.returncode = None
        self.stdin = None
        self.wait_calls = 0
        self.stopping = asyncio.Event()
        self.release = None
        self.fail_once = False

    async def wait(self):
        self.wait_calls += 1
        self.stopping.set()
        if self.fail_once:
            self.fail_once = False
            raise RuntimeError("injected stop failure")
        if self.release is not None:
            await self.release.wait()
        self.returncode = 0
        return 0


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.setattr(capture, "_ffmpeg_bin", lambda: "controlled-ffmpeg")
    monkeypatch.setattr(capture, "_probe", lambda _: {"duration": 1.0, "streams": ["audio"]})
    return capture.FFmpegCaptureEngine()


def profile():
    return SimpleNamespace(container=SimpleNamespace(value="wav"), video_codec=None,
                           is_audio_only=True, audio_codec="pcm_s16le", audio_bitrate=None)


def source(name):
    return SimpleNamespace(source_id=name, transport=SimpleNamespace(value="file"), endpoint="tone.wav")


def handle(name: str, path: Path, command, process: ControlledProcess):
    path.write_bytes(b"partial media fixture; no real encoder was run")
    return capture._CaptureProcess(name, path, process, cmd=command)


@pytest.mark.parametrize("failure", [asyncio.CancelledError, RuntimeError])
def test_later_spawn_failure_stops_earlier_encoder_and_keeps_its_output(engine, tmp_path, monkeypatch, failure):
    async def run():
        process = ControlledProcess()

        async def spawn(command, name, path):
            if name == "second":
                raise failure("injected later-spawn interruption")
            return handle(name, path, command, process)

        monkeypatch.setattr(engine, "_spawn", spawn)
        first_source = source("first")
        first_source.transport.value = "virtual"
        with pytest.raises(failure, match="injected later-spawn interruption"):
            await engine.start("take", [first_source, source("second")], profile(), tmp_path)
        assert process.returncode == 0, "the earlier encoder survived the interrupted start"
        assert engine.is_capturing("take"), "the partial output still needs normal take finalization"
        assert engine.synthetic_outputs("take") == [tmp_path / "first.wav"]
        cp = engine._active["take"][0]
        finished_at = cp.stopped_at
        assert await engine.stop("take") == [tmp_path / "first.wav"]
        assert cp.stopped_at == finished_at, "registering an already-ended file extended its capture window"
        assert not engine.is_capturing("take")
        assert engine.report("take")[0]["output_file"] == "first.wav"
        assert engine.report("take")[0]["media_seconds"] == 1.0

    asyncio.run(run())


@pytest.mark.parametrize("microphone", [False, True])
def test_cancel_during_startup_check_finishes_encoder_and_keeps_file(engine, tmp_path, monkeypatch, microphone):
    async def run():
        process = ControlledProcess()
        opened = asyncio.Event()

        async def spawn(command, name, path):
            cp = handle(name, path, command, process)
            opened.set()
            return cp

        monkeypatch.setattr(engine, "_spawn", spawn)
        monkeypatch.setattr(capture, "_STARTUP_CHECK_SECONDS", 60)
        if microphone:
            mic = SimpleNamespace(ffmpeg_args=lambda: ["-f", "lavfi", "-i", "sine=frequency=440"])
            operation = engine.start_audio_input("take", mic, profile(), tmp_path)
            expected = tmp_path / "microphone.wav"
        else:
            operation = engine.start("take", [source("first")], profile(), tmp_path)
            expected = tmp_path / "first.wav"
        starting = asyncio.create_task(operation)
        await opened.wait()
        starting.cancel("startup request cancelled")
        with pytest.raises(asyncio.CancelledError, match="startup request cancelled"):
            await starting
        assert process.returncode == 0
        assert await engine.stop("take") == [expected]
        assert not engine.is_capturing("take")

    asyncio.run(run())


def test_repeated_cancellation_waits_for_cleanup_and_preserves_original_error(engine, tmp_path, monkeypatch):
    async def run():
        process = ControlledProcess()
        process.release = asyncio.Event()

        async def spawn(command, name, path):
            if name == "second":
                raise RuntimeError("original spawn failure")
            return handle(name, path, command, process)

        monkeypatch.setattr(engine, "_spawn", spawn)
        starting = asyncio.create_task(engine.start("take", [source("first"), source("second")], profile(), tmp_path))
        try:
            await asyncio.wait_for(process.stopping.wait(), timeout=1)
            starting.cancel("cancel during cleanup")
            await asyncio.sleep(0)
            assert not starting.done()
            process.release.set()
            with pytest.raises(RuntimeError, match="original spawn failure"):
                await starting
            assert process.returncode == 0
            assert await engine.stop("take") == [tmp_path / "first.wav"]
        finally:
            process.release.set()
            if not starting.done():
                starting.cancel()
            await asyncio.gather(starting, return_exceptions=True)

    asyncio.run(run())


def test_failed_abort_cleanup_keeps_encoder_owned_for_next_stop(engine, tmp_path, monkeypatch, caplog):
    async def run():
        process = ControlledProcess()
        process.fail_once = True

        async def spawn(command, name, path):
            if name == "second":
                raise RuntimeError("original spawn failure")
            return handle(name, path, command, process)

        monkeypatch.setattr(engine, "_spawn", spawn)
        with pytest.raises(RuntimeError, match="original spawn failure"):
            await engine.start("take", [source("first"), source("second")], profile(), tmp_path)
        assert process.returncode is None
        assert engine.is_capturing("take")
        assert "injected stop failure" in caplog.text
        assert await engine.stop("take") == [tmp_path / "first.wav"]
        assert process.returncode == 0
        assert process.wait_calls == 2
        assert not engine.is_capturing("take")

    asyncio.run(run())
