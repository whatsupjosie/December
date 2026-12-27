"""Deterministic host-clock faults, without changing the event loop's own time."""
import asyncio
import json
import time
from types import SimpleNamespace

import pytest

from modules import production_clock as clock
from modules.recording_modes import ModeTake, RecordingModeController
from modules.recording_pipeline import ServerRecordingSession
from modules.timeline import EventType, TimelineDefinition, TimelineEvent, TimelinePlayer


@pytest.mark.asyncio
async def test_clock_correction_and_pause_leave_edit_list_aligned(tmp_path, monkeypatch):
    host = 100.0
    monkeypatch.setattr(clock, "now", lambda: host)
    camera = SimpleNamespace(get_program_source=lambda: None, get_preview_source=lambda: None)
    controller = SimpleNamespace(recording=SimpleNamespace(_session_dir=lambda sid: tmp_path),
                                 cameras=camera, capture_engine=None, _witness=lambda *a, **k: None)
    take = ModeTake(controller, SimpleNamespace(session_id="clock", mode="data_only"))
    controller._takes = {"clock": take}
    pipeline = ServerRecordingSession("clock", tmp_path)
    pipeline.bind_take(take.active_seconds, lambda: take.state == "recording")
    try:
        host += 2
        pipeline.record_marker("before")
        await take.set_paused(True)
        host += 7200
        monkeypatch.setattr(time, "time", lambda: take.utc_origin - 86400)
        pipeline.record_marker("paused")
        assert RecordingModeController.live_timing(controller, "clock") == {
            "active_seconds": 2, "take_age_seconds": 7202}
        await take.set_paused(False)
        host += .5
        pipeline.record_camera_switch("one", "two")
        monkeypatch.setattr(time, "time", lambda: take.utc_origin + 86400)
        host += .5
        take.stopped_at = clock.media_time()
        host += 10
        assert clock.host_time(take.stopped_at) == pytest.approx(7303)
    finally:
        pipeline.stop()
    saved = json.loads((tmp_path / "clock/session.json").read_text())
    assert saved["duration"] == 3
    assert [m["t"] for m in saved["markers"]] == [2]
    assert saved["cameras"][0]["t"] == 2.5
    assert "00:00:02:15" in pipeline.export_edl()


@pytest.mark.asyncio
async def test_late_ticks_keep_phase_and_seek_cancels_stale_cues(monkeypatch):
    host = 100.0
    monkeypatch.setattr(clock, "now", lambda: host)
    player = TimelinePlayer(tick_rate=0)
    assert not player.load_timeline(TimelineDefinition("loop", duration=1, loop=True, events=[
        TimelineEvent(.25, EventType.CAMERA, label="first"),
        TimelineEvent(.75, EventType.CAMERA, label="last"),
    ]))
    calls = []
    async def handler(event):
        calls.append(event.label)
        if len(calls) == 3:
            player.seek(.125)

    player.register_handler(EventType.CAMERA, handler)
    await player.start()
    try:
        host += 3.125
        await asyncio.sleep(0)
        assert player.elapsed == pytest.approx(.125)
        assert calls == ["first", "last"]
        host += .875
        await asyncio.sleep(0)
        assert calls == ["first", "last", "first"]
        assert player.elapsed == pytest.approx(.125)
    finally:
        await player.stop()
