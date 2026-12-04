import asyncio
import base64
import hashlib
import json

from modules.rust_camera_routes import create_rust_camera_router
from modules.rust_camera_runtime import RustCameraRuntime, SNAPSHOT_PROTOCOL
from modules.cameras import CameraManager


PNG = b"\x89PNG\r\n\x1a\nverified-native-frame"


class _Runtime:
    async def snapshot(self):
        return {
            "ok": True,
            "stage": 3,
            "frame_path_proven": True,
            "frame": {
                "mime": "image/png",
                "base64": base64.b64encode(PNG).decode("ascii"),
                "sha256": hashlib.sha256(PNG).hexdigest(),
                "camera_id": "rust_cam_2",
                "camera_revision": 42,
            },
        }

    def status(self):
        return {}


def _endpoint(path):
    router = create_rust_camera_router(_Runtime())
    return next(route.endpoint for route in router.routes if route.path == path)


def test_verified_native_frame_route_returns_checked_png_and_headers():
    response = asyncio.run(_endpoint("/api/camera/rust-control/frame")(identity={"role": "crew"}))
    assert response.body == PNG
    assert response.media_type == "image/png"
    assert response.headers["x-pubcast-frame-path"] == "native-rust-gpu-readback"
    assert response.headers["x-pubcast-camera-id"] == "rust_cam_2"


def test_runtime_only_claims_frame_after_stage_three_payload():
    class Socket:
        sent = []
        async def send(self, text):
            self.sent.append(json.loads(text))
        async def recv(self):
            request = self.sent[-1]
            return json.dumps({
                "protocol": SNAPSHOT_PROTOCOL,
                "request_id": request["request_id"],
                "ok": True,
                "stage": 3,
                "frame_path_proven": True,
                "render": {"scene": {"scene_name": "Studio", "objects": []}, "avatars": []},
                "frame": {"mime": "image/png", "base64": "AA=="},
            })

    async def scenario():
        runtime = RustCameraRuntime(CameraManager(), enabled=True, token="t")
        runtime._ws = Socket()
        await runtime.snapshot()
        return runtime.status()

    status = asyncio.run(scenario())
    assert status["stage"] == 3
    assert status["frame_path_proven"] is True
    assert status["scene_queue_proven"] is True
