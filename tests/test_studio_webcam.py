"""Studio webcam session ownership and stale-pose regression coverage."""
import time
from types import SimpleNamespace

import numpy as np

from modules.auth import create_access_token


class Capture:
    def __init__(self):
        self.is_running = False

    def add_frame_callback(self, callback):
        self.deliver = callback

    def start(self):
        self.is_running = True

    def stop(self):
        self.is_running = False


def auth(user, role):
    return {"Authorization": "Bearer " + create_access_token({"sub": user, "role": role})}


def test_studio_webcam_routes_fence_owner_and_clear_stale_pose(client, main_module, monkeypatch):
    capture = Capture()
    bridge = main_module.app.state.studio_webcam
    monkeypatch.setattr(bridge, "_create_capture", lambda _: capture)
    endpoint = "/api/performance/studio-webcam"
    owner = auth("camera-host", "owner")
    guest = auth("camera-guest", "guest")
    other = auth("another-host", "owner")

    assert client.post(endpoint, headers=guest, json={}).status_code == 403
    start = client.post(endpoint, headers=owner, json={"camera_index": 1})
    assert start.status_code == 200
    path = f"{endpoint}/{start.json()['session']}"
    try:
        assert client.get(path, headers=other).status_code == 404
        assert client.get(path, headers=owner).json() == {"frame": None}
        assert client.post(endpoint, headers=owner, json={}).status_code == 409
        point = SimpleNamespace(position=np.array([0, 1, 2]), confidence=0.8)
        capture.deliver(SimpleNamespace(frame_index=7, joint_poses={"Head": point, "Foot_L": point},
                                        joints_in_image={"Head": True, "Foot_L": False},
                                        blendshapes={"jawOpen": 0.6}))
        assert client.get(path, headers=owner).json() == {
            "frame": {"sequence": 7, "joints": {"Head": [0, 1, 2, .8, 1], "Foot_L": [0, 1, 2, .8, 0]},
                      "face": {"jawOpen": .6}}
        }
        with bridge._frame_lock:
            bridge._received = time.monotonic() - 2
        assert client.get(path, headers=owner).json() == {"frame": None}
    finally:
        assert client.delete(path, headers=owner).status_code == 200
    assert capture.is_running is False
    assert client.get(path, headers=owner).status_code == 404
