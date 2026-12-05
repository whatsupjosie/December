import asyncio
import base64
import hashlib
import json

from modules.rust_camera_routes import create_rust_camera_router
from modules.rust_camera_runtime import PROTOCOL, RustCameraRuntime, SNAPSHOT_PROTOCOL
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
    # Answers modelled on the v1 renderer (camera_control.rs acks echo camera_id and revision;
    # ws_renderer.rs stage 3 snapshots name the Program camera and the revision the frame used).
    class Socket:
        def __init__(self):
            self.sent = []
            self.cameras = {}
        async def send(self, text):
            self.sent.append(json.loads(text))
        async def recv(self):
            request = self.sent[-1]
            if request["protocol"] == PROTOCOL:
                held = self.cameras.setdefault(request["camera_id"], {"mode": "Donor"})
                held["revision"] = request["revision"]
                if request["action"] == "set_mode":
                    held["mode"] = request["mode"]
                return json.dumps({"protocol": PROTOCOL, "request_id": request["request_id"], "ok": True,
                                   "stage": 1, "frame_path_proven": False,
                                   "camera_id": request["camera_id"], "revision": request["revision"]})
            camera_id, held = next((cid, c) for cid, c in self.cameras.items() if c["mode"] == "Program")
            return json.dumps({
                "protocol": SNAPSHOT_PROTOCOL,
                "request_id": request["request_id"],
                "ok": True,
                "stage": 3,
                "frame_path_proven": True,
                "camera": {"camera_id": camera_id, "mode": "Program", "revision": held["revision"]},
                "render": {"scene": {"scene_name": "Studio", "objects": []}, "avatars": []},
                "frame": {"mime": "image/png", "base64": "AA==", "camera_id": camera_id,
                          "camera_revision": held["revision"]},
            })
        async def close(self):
            pass

    async def scenario():
        cameras = CameraManager()
        runtime = RustCameraRuntime(cameras, enabled=True, token="t")
        runtime._ws = Socket()
        before = runtime.status()
        cameras.set_program_source("rust_cam_1")
        async with runtime._state_lock:          # what the mirror does on a cut
            await runtime._reconcile_cameras()
        await runtime.snapshot()
        return before, runtime.status()

    before, status = asyncio.run(scenario())
    assert before["frame_path_proven"] is False and before["stage"] == 1
    assert status["stage"] == 3
    assert status["frame_path_proven"] is True
    assert status["scene_queue_proven"] is True
