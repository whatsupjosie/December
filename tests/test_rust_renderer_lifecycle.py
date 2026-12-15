"""The real renderer process: who can reach it, what happens when it or its host dies.

These start bin/ws_renderer (or PUBCAST_RENDERER_BINARY). Nothing here is faked.
"""
import asyncio
import os
import signal
import socket
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from modules.cameras import CameraManager
from modules.rust_camera_runtime import RustCameraRuntime

pytestmark = pytest.mark.asyncio
ROOT = Path(__file__).resolve().parents[1]


def _free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def _accepts(host, port):
    try:
        with socket.create_connection((host, port), timeout=3):
            return True
    except OSError:
        return False


async def _until(check, seconds=40.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        await asyncio.sleep(0.1)
    return False


@pytest.fixture
def renderer_env(monkeypatch, tmp_path):
    monkeypatch.setenv("PUBCAST_AUTO_START_RUST_RENDERER", "1")
    monkeypatch.setenv("PUBCAST_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("PUBCAST_WS_BIND", raising=False)
    return tmp_path


def _runtime(port):
    cameras = CameraManager()
    return cameras, RustCameraRuntime(cameras, url=f"ws://127.0.0.1:{port}", token="lifecycle", enabled=True)


async def _program_shot(cameras, runtime):
    """Cut to a camera, send one performer joint, read the frame back."""
    import json
    import websockets
    assert cameras.set_program_source("rust_cam_1")
    while runtime._tasks:
        await asyncio.gather(*list(runtime._tasks))
    async with websockets.connect(runtime.url) as performer:
        await performer.send(json.dumps({"avatar_id": "walker", "timestamp": 1.0, "motion_data": {
            "Pelvis": {"position": [0, 1.2, 0], "rotation": [0, 0, 0, 1], "confidence": 1.0}}}))
        await performer.recv()
    return await runtime.snapshot()


async def test_renderer_listens_to_this_computer_only(renderer_env):
    port = _free_port()
    _, runtime = _runtime(port)
    try:
        await runtime.start()
        assert _accepts("127.0.0.1", port)
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("192.0.2.1", 9))  # no packet is sent; it names our network address
            outward = probe.getsockname()[0]
        except OSError:
            pytest.skip("this machine has no network address besides itself")
        finally:
            probe.close()
        if outward.startswith("127."):
            pytest.skip("this machine has no network address besides itself")
        assert not _accepts(outward, port), f"renderer is reachable at {outward}"
    finally:
        await runtime.stop()


async def test_a_killed_renderer_comes_back_and_draws_again(renderer_env):
    cameras, runtime = _runtime(_free_port())
    try:
        await runtime.start()
        first = await _program_shot(cameras, runtime)
        dead = runtime._renderer_process
        dead.kill()
        assert await _until(lambda: runtime._renderer_process not in (None, dead) and runtime._healthy())
        again = await _program_shot(cameras, runtime)
        assert again["stage"] == 3
        assert again["frame"]["sha256"] == first["frame"]["sha256"]
        assert runtime.status()["renderer_restarts"] == 1
    finally:
        await runtime.stop()


async def test_a_renderer_that_keeps_dying_is_left_down(renderer_env):
    _, runtime = _runtime(_free_port())
    try:
        await runtime.start()
        for _ in range(5):
            process = runtime._renderer_process
            process.kill()
            assert await _until(lambda: runtime._renderer_process not in (None, process) and runtime._healthy())
        runtime._renderer_process.kill()
        assert await _until(lambda: "failed 5 times" in (runtime.status()["last_error"] or ""))
        await asyncio.sleep(1.0)
        assert not runtime.status()["renderer_process_owned"] or runtime._renderer_process.returncode is not None
    finally:
        await runtime.stop()


async def test_stop_shuts_the_renderer_down_and_it_stays_down(renderer_env):
    port = _free_port()
    _, runtime = _runtime(port)
    await runtime.start()
    process = runtime._renderer_process
    await runtime.stop()
    assert process.returncode == 0, "it should close itself when asked, not be killed"
    await asyncio.sleep(1.0)
    assert runtime._renderer_process is None and not _accepts("127.0.0.1", port)


async def test_a_start_that_fails_says_why(renderer_env, monkeypatch):
    monkeypatch.setenv("PUBCAST_RENDER_ADAPTER", "no-such-card")
    _, runtime = _runtime(_free_port())
    with pytest.raises(RuntimeError, match="no graphics adapter named like 'no-such-card'"):
        await runtime.start()
    assert "no-such-card" in (renderer_env / "logs" / "ws_renderer.log").read_text(errors="replace")
    await runtime.stop()


async def test_killing_the_host_leaves_no_renderer_behind(renderer_env, tmp_path):
    port = _free_port()
    host = tmp_path / "host.py"
    host.write_text(textwrap.dedent(f"""
        import asyncio, sys
        sys.path.insert(0, {str(ROOT)!r})
        from modules.cameras import CameraManager
        from modules.rust_camera_runtime import RustCameraRuntime
        async def main():
            runtime = RustCameraRuntime(CameraManager(), url="ws://127.0.0.1:{port}", token="orphan", enabled=True)
            await runtime.start()
            print("ready", flush=True)
            await asyncio.sleep(600)
        asyncio.run(main())
    """))
    child = subprocess.Popen([sys.executable, str(host)], stdout=subprocess.PIPE, env=os.environ.copy(), text=True)
    try:
        assert child.stdout.readline().strip() == "ready"
        assert _accepts("127.0.0.1", port)
    finally:
        child.kill()   # no clean-up code runs in the host
        child.wait(timeout=20)
        child.stdout.close()
    assert await _until(lambda: not _accepts("127.0.0.1", port), 20.0), "the renderer outlived its host"


async def test_a_dropped_connection_is_repaired_at_the_next_shot(renderer_env):
    cameras, runtime = _runtime(_free_port())
    try:
        await runtime.start()
        first = await _program_shot(cameras, runtime)
        process = runtime._renderer_process
        await runtime._ws.close()          # the link breaks; the renderer itself is fine
        with pytest.raises(RuntimeError):
            await runtime.snapshot()
        again = await runtime.snapshot()   # nothing is resent: the renderer kept it all
        assert runtime._renderer_process is process
        assert again["frame"]["sha256"] == first["frame"]["sha256"]
    finally:
        await runtime.stop()


@pytest.mark.skipif(not hasattr(signal, "SIGSTOP"), reason="needs a way to freeze a process")
async def test_a_frozen_renderer_is_replaced(renderer_env):
    cameras, runtime = _runtime(_free_port())
    try:
        await runtime.start()
        first = await _program_shot(cameras, runtime)
        frozen = runtime._renderer_process
        os.kill(frozen.pid, signal.SIGSTOP)
        with pytest.raises(RuntimeError):
            await runtime.snapshot()
        # The next shot replaces it. The new one starts with no performers yet.
        with pytest.raises(RuntimeError, match="no drawable objects"):
            await runtime.snapshot()
        again = await _program_shot(cameras, runtime)
        assert runtime._renderer_process is not frozen and frozen.returncode is not None
        assert again["frame"]["sha256"] == first["frame"]["sha256"]
    finally:
        await runtime.stop()


async def test_it_turns_itself_on_when_the_renderer_is_here(renderer_env, monkeypatch):
    monkeypatch.delenv("PUBCAST_ENABLE_RUST_CAMERA_CONTROL", raising=False)
    monkeypatch.delenv("PUBCAST_CAMERA_CONTROL_TOKEN", raising=False)
    cameras = CameraManager()
    runtime = RustCameraRuntime(cameras, url=f"ws://127.0.0.1:{_free_port()}")
    assert runtime.enabled and len(runtime.token) == 64
    try:
        await runtime.start()
        assert (await _program_shot(cameras, runtime))["stage"] == 3
    finally:
        await runtime.stop()


@pytest.mark.parametrize("name, value", [
    ("PUBCAST_ENABLE_RUST_CAMERA_CONTROL", "0"),
    ("PUBCAST_RENDERER_BINARY", "no-such-renderer"),
    ("PUBCAST_AUTO_START_RUST_RENDERER", "0"),
    ("PUBCAST_RUST_CAMERA_CONTROL_URL", "ws://192.0.2.7:8765"),
])
async def test_it_stays_off_when_it_should(renderer_env, monkeypatch, name, value):
    monkeypatch.delenv("PUBCAST_ENABLE_RUST_CAMERA_CONTROL", raising=False)
    monkeypatch.delenv("PUBCAST_CAMERA_CONTROL_TOKEN", raising=False)
    monkeypatch.setenv(name, value)
    runtime = RustCameraRuntime(CameraManager())
    assert not runtime.enabled
    await runtime.start()
    assert runtime.status()["renderer_process_owned"] is False
