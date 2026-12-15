"""e-PETE and a renderer that is not running: a few tries with a growing wait, one word to Jeremy, then a quiet look.

Before December 15, 2026, e-PETE "restarted" the renderer on every 2-second health check for as long as PubCast ran,
logging an error and running the emergency protocols each time (seen on a real start on Linux, December 15, 2026).
These tests drive e-PETE's own health check (PeteEnhanced._twin_engine_check_once, the body of its monitoring loop)
on a pretend clock, with Jeremy's real intake on disk.
"""
from __future__ import annotations

import asyncio
import logging
import subprocess
import sys
from pathlib import Path

import pytest

from modules.jeremy_queue import JeremyIntake
from modules.pete_enhanced import PeteEnhanced, TwinEngineHealth
from modules.voxel_webrtc_bridge import VoxelWebRTCBridge


class BridgeStub:
    """The motion bridge on its file fallback, as on a computer where the renderer is not running."""

    def connect(self):
        return True

    def status(self):
        return "emergency"

    def send_command(self, *_args, **_kwargs):
        return True


class HubStub:
    async def broadcast_system_event(self, _payload):
        return None


class RendererStub:
    """Stands in for VoxelWebRTCBridge: whether the renderer answers is set by the test."""

    def __init__(self, available: bool = True, comes_up_on_try: int = 0):
        self.available = available
        self.renderer_binary = Path("bin/ws_renderer")
        self.comes_up_on_try = comes_up_on_try          # 0: never comes up by being started
        self.listening = False                          # a renderer started some other way
        self.connected = False
        self.start_tries = 0
        self.monitoring_started = 0

    async def connect_renderer_websocket(self) -> bool:
        if not self.listening:                          # the real bridge starts the program only when nothing listens
            self.start_tries += 1
            if self.comes_up_on_try and self.start_tries >= self.comes_up_on_try:
                self.listening = True
        self.connected = self.listening and self.available
        return self.connected

    def _port_open(self) -> bool:
        return self.listening

    async def start_frame_monitoring(self):
        self.monitoring_started += 1

    def get_status(self):
        return {"connected": self.connected, "motion_protocol_acknowledged": self.connected,
                "reason": None if self.connected else "renderer websocket not listening on 127.0.0.1:8765",
                "transport": "renderer_websocket", "frames_read": 0, "current_fps": 0.0}


def make_pete(tmp_path: Path, renderer: RendererStub):
    """An e-PETE as main.py makes it, with its health check run by hand on a pretend clock."""
    intake = JeremyIntake(tmp_path / "jeremy.db")
    pete = PeteEnhanced(HubStub(), BridgeStub(), {}, tmp_path, owns_bridge=False)
    pete.webrtc_bridge = renderer
    pete._adaptive_quality_enabled = False
    clock = {"now": 1000.0}
    pete._clock = lambda: clock["now"]
    protocols = []

    async def emergency_protocols(metrics):
        protocols.append(metrics)

    async def to_jeremy(subject, urgency, summary):
        intake.raise_item("e_pete", subject, urgency, summary)

    pete._activate_emergency_protocols = emergency_protocols
    pete.to_jeremy = to_jeremy

    def run_for(seconds: float):
        """Run the 2-second health check for this many pretend seconds."""
        async def go():
            for _ in range(int(seconds / 2.0)):
                await pete._twin_engine_check_once()
                clock["now"] += 2.0
        asyncio.run(go())

    return pete, intake, protocols, run_for


def test_no_renderer_gets_six_tries_then_one_word_to_jeremy_and_quiet(tmp_path, caplog):
    renderer = RendererStub()
    pete, intake, protocols, run_for = make_pete(tmp_path, renderer)
    with caplog.at_level(logging.INFO, logger="pubcast.pete_enhanced"):
        run_for(30 * 60)                                       # half an hour with no renderer
    assert pete._twin_engine_health == TwinEngineHealth.EMERGENCY
    assert renderer.start_tries == len(PeteEnhanced.RENDERER_RETRY_DELAYS_S) == 6   # was 900 in half an hour
    assert pete._rust_engine_restart_count == 6
    assert len(protocols) == 1                                 # the emergency protocols run once, not every check
    (item,) = intake.waiting()                                  # one item in Jeremy's inbox
    assert item["from"] == "E-Pete" and item["urgency"] == "critical"
    assert "6 times" in item["summary"] and "stopped trying" in item["summary"] and "Engine restarts so far: 6." in item["summary"]
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 2                                    # "emergency" once and "stopped trying" once


def test_a_renderer_that_comes_up_later_is_picked_up_and_the_next_emergency_gets_fresh_tries(tmp_path):
    renderer = RendererStub()
    pete, intake, _protocols, run_for = make_pete(tmp_path, renderer)
    run_for(10 * 60)
    assert pete._recovery_gave_up and renderer.start_tries == 6
    renderer.listening = True                                  # someone starts the renderer
    run_for(64)                                                # within one once-a-minute look
    assert pete._twin_engine_health != TwinEngineHealth.EMERGENCY
    assert renderer.start_tries == 6                           # it was found, not started again
    assert renderer.monitoring_started == 1
    assert not pete._recovery_gave_up and pete._recovery_attempts == 0
    renderer.listening = renderer.connected = False            # it goes away again
    run_for(40)
    assert pete._twin_engine_health == TwinEngineHealth.EMERGENCY
    assert renderer.start_tries > 6                            # a new emergency starts its tries again
    assert len(intake.waiting()) == 1                          # still one item for Jeremy, counted again


def test_a_renderer_that_comes_back_on_the_third_try_ends_it_without_bothering_jeremy_again(tmp_path):
    renderer = RendererStub(comes_up_on_try=3)
    pete, intake, _protocols, run_for = make_pete(tmp_path, renderer)
    run_for(5 * 60)
    assert renderer.start_tries == 3
    assert pete._twin_engine_health != TwinEngineHealth.EMERGENCY
    (item,) = intake.waiting()                                 # only the emergency itself, no "stopped trying"
    assert "stopped trying" not in item["summary"]


def test_no_renderer_program_means_no_tries_at_all_and_jeremy_hears_why(tmp_path):
    renderer = RendererStub(available=False)
    pete, intake, _protocols, run_for = make_pete(tmp_path, renderer)
    run_for(10 * 60)
    assert renderer.start_tries == 0
    (item,) = intake.waiting()
    assert "was not found" in item["summary"]


def test_switched_off_renderer_is_not_started(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENABLE_RUST_CAMERA_CONTROL", "0")
    renderer = RendererStub()
    pete, intake, _protocols, run_for = make_pete(tmp_path, renderer)
    run_for(5 * 60)
    assert renderer.start_tries == 0
    assert "switched off" in intake.waiting()[0]["summary"]


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell script as the pretend renderer")
def test_the_bridge_does_not_start_a_second_renderer_while_its_first_is_still_starting(tmp_path):
    """A renderer that is running but not listening yet is waited for rather than joined by another copy."""
    fake = tmp_path / "bin" / "ws_renderer"
    fake.parent.mkdir()
    fake.write_text("#!/bin/sh\nsleep 30\n")             # a renderer that never listens
    fake.chmod(0o755)
    bridge = VoxelWebRTCBridge(renderer_binary=fake, port=1)   # nothing ever listens on port 1
    bridge._process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    bridge._owns_process = True
    first = bridge._process

    async def no_wait(timeout_s: float = 3.0) -> bool:
        return False

    bridge._wait_for_port = no_wait
    try:
        assert asyncio.run(bridge.connect_renderer_websocket()) is False
        assert bridge._process is first                       # no second copy
        first.kill()
        first.wait()
        assert asyncio.run(bridge.connect_renderer_websocket()) is False
        assert bridge._process is not first                   # once it has stopped, a new one is started
    finally:
        for proc in {first, bridge._process}:
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.wait()


class OwnerStub:
    """Stands in for the camera runtime, which owns the renderer process in full PubCast."""

    def __init__(self, renderer: RendererStub, enabled: bool = True, works_on_try: int = 0):
        self.renderer, self.enabled, self.works_on_try = renderer, enabled, works_on_try
        self.starts = 0

    async def start(self):
        self.starts += 1
        if self.works_on_try and self.starts >= self.works_on_try:
            self.renderer.listening = True
            return {"connected": True}
        raise RuntimeError("packaged Rust renderer exited with code 1. The renderer said: no adapter")


def test_in_full_pubcast_the_camera_runtime_starts_the_renderer_and_e_pete_never_starts_a_copy(tmp_path):
    renderer = RendererStub()
    pete, intake, _protocols, run_for = make_pete(tmp_path, renderer)
    owner = OwnerStub(renderer)
    pete.renderer_owner = owner
    run_for(10 * 60)
    assert owner.starts == 6
    assert renderer.start_tries == 0                           # e-PETE's own bridge started nothing
    (item,) = intake.waiting()
    assert "could not start it" in item["summary"] and "no adapter" in item["summary"]
    assert item["summary"].endswith("Engine restarts so far: 6.")         # the whole message fits Jeremy's 400 characters


def test_the_camera_runtime_bringing_it_back_ends_the_emergency(tmp_path):
    renderer = RendererStub()
    pete, _intake, _protocols, run_for = make_pete(tmp_path, renderer)
    owner = OwnerStub(renderer, works_on_try=2)
    pete.renderer_owner = owner
    run_for(60)
    assert owner.starts == 2 and renderer.start_tries == 0
    assert pete._twin_engine_health != TwinEngineHealth.EMERGENCY


def test_a_camera_runtime_that_is_turned_off_is_not_asked(tmp_path):
    renderer = RendererStub()
    pete, intake, _protocols, run_for = make_pete(tmp_path, renderer)
    owner = OwnerStub(renderer, enabled=False)
    pete.renderer_owner = owner
    run_for(5 * 60)
    assert owner.starts == 0 and renderer.start_tries == 0
    assert "turned off" in intake.waiting()[0]["summary"]
