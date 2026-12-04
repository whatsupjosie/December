import base64
import hashlib
import json
import socket

import pytest

from modules.cameras import CameraManager
from modules.rust_camera_runtime import RustCameraRuntime


pytestmark = pytest.mark.asyncio


def _free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


async def test_launcher_starts_packaged_renderer_and_reads_program_pixels(monkeypatch):
    port = _free_port()
    monkeypatch.setenv("PUBCAST_AUTO_START_RUST_RENDERER", "1")
    cameras = CameraManager()
    runtime = RustCameraRuntime(cameras, url=f"ws://127.0.0.1:{port}", token="launcher-proof", enabled=True)
    try:
        await runtime.start()
        assert runtime.status()["renderer_process_owned"] is True
        assert cameras.set_program_source("rust_cam_1")
        assert cameras.set_preview_source("rust_cam_2")
        if runtime._tasks:
            await __import__("asyncio").gather(*list(runtime._tasks))

        import websockets
        async with websockets.connect(runtime.url) as performer:
            await performer.send(json.dumps({
                "avatar_id": "launcher_walker",
                "timestamp": 1.0,
                "motion_data": {
                    "Pelvis": {"position": [0, 1.2, 0], "rotation": [0, 0, 0, 1],
                               "mesh": None, "shape_type": None, "confidence": 1.0},
                },
            }))
            assert json.loads(await performer.recv())["ok"] is True

        result = await runtime.snapshot()
        frame = result["frame"]
        payload = base64.b64decode(frame["base64"], validate=True)
        assert result["stage"] == 3 and result["frame_path_proven"] is True
        assert frame["camera_id"] == "rust_cam_1"
        assert frame["instance_count"] == 71
        assert payload.startswith(b"\x89PNG\r\n\x1a\n")
        assert hashlib.sha256(payload).hexdigest() == frame["sha256"]
    finally:
        await runtime.stop()
    assert runtime.status()["renderer_process_owned"] is False
