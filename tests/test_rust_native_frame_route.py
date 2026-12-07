import asyncio
import base64
import hashlib
import json

from modules.rust_camera_routes import create_rust_camera_router
from modules.rust_camera_runtime import RustCameraRuntime, SNAPSHOT_PROTOCOL
from tests.fake_rust_receiver import FakeRustReceiver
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


def _snapshot_status(receiver):
    async def scenario():
        cameras = CameraManager()
        runtime = RustCameraRuntime(cameras, enabled=True, token="t")
        runtime._sub = cameras.subscribe(runtime._on_camera_event)       # what start() does
        runtime._ws = receiver
        cameras.set_program_source("rust_cam_1")
        await asyncio.gather(*list(runtime._tasks))
        try:
            await runtime.snapshot()
            error = None
        except RuntimeError as exc:
            error = str(exc)
        return runtime.status(), error
    return asyncio.run(scenario())


def test_runtime_only_claims_frame_after_stage_three_payload():
    # Updated 2026-12-06: the client now needs a native Program camera that the receiver acknowledged, and a frame that
    # names that camera and revision. FakeRustReceiver answers the way rust_crate/src/ws_renderer.rs does.
    status, error = _snapshot_status(FakeRustReceiver())
    assert error is None
    assert status["stage"] == 3
    assert status["frame_path_proven"] is True
    assert status["scene_queue_proven"] is True


def test_a_frame_that_names_another_revision_is_refused_and_never_claimed():
    status, error = _snapshot_status(FakeRustReceiver(frame_revision_delta=-1))
    assert error and "does not match canonical Program" in error
    assert status["frame_path_proven"] is False and status["stage"] != 3


def test_a_receiver_that_does_not_echo_the_camera_is_not_trusted_as_control():
    status, error = _snapshot_status(FakeRustReceiver(ack_camera_identity=False))
    assert error
    assert status["frame_path_proven"] is False and status["stage"] != 3
