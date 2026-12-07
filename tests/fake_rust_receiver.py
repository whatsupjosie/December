"""A fake renderer socket that answers the way the real Rust receiver does.

Written 2026-12-06 in the every-system debugging pass. Source of the behaviour it copies:
rust_crate/src/camera_control.rs (control ACKs echo request_id, camera_id and revision; a register or update with a
revision that is not higher than the stored one is refused) and rust_crate/src/ws_renderer.rs (a snapshot answers ok
with stage 3, the Program camera and a frame only when a real render worked; otherwise ok false, stage 2 and an error).

It is a fake socket, not a renderer: it proves what the Python client does with answers of this shape, nothing about
pixels or the GPU.
"""
from __future__ import annotations

import json

from modules.rust_camera_runtime import PROTOCOL, SNAPSHOT_PROTOCOL


class FakeRustReceiver:
    def __init__(self, *, render_works: bool = True, frame_revision_delta: int = 0, ack_camera_identity: bool = True):
        self.sent: list[dict] = []
        self.fleet: dict[str, dict] = {}
        self.render_works = render_works
        self.frame_revision_delta = frame_revision_delta          # make the frame claim a different revision than applied
        self.ack_camera_identity = ack_camera_identity
        self._last: dict | None = None

    async def send(self, text):
        self._last = json.loads(text)
        self.sent.append(self._last)

    async def close(self):
        pass

    async def recv(self):
        request = self._last
        if request["protocol"] == SNAPSHOT_PROTOCOL:
            return json.dumps(self._snapshot(request))
        return json.dumps(self._control(request))

    def _control(self, request):
        ack = {"protocol": PROTOCOL, "request_id": request["request_id"], "ok": True, "stage": 1, "frame_path_proven": False}
        camera_id, revision = request.get("camera_id"), request.get("revision")
        if request["action"] in ("register", "update_pose", "set_mode"):
            old = self.fleet.get(camera_id)
            if old and revision is not None and revision <= old["revision"]:
                return dict(ack, ok=False, camera_id=camera_id, revision=revision, error="stale/non-increasing revision")
            state = old or {"mode": "Donor"}
            if request["action"] == "set_mode":
                state["mode"] = request["mode"]
            state["revision"] = revision
            for key in ("position", "rotation", "fov", "focus"):
                if request.get(key) is not None:
                    state[key] = request[key]
            self.fleet[camera_id] = state
        if self.ack_camera_identity:
            ack.update({k: request[k] for k in ("camera_id", "revision") if k in request})
        return ack

    def _snapshot(self, request):
        base = {"protocol": SNAPSHOT_PROTOCOL, "request_id": request["request_id"]}
        program = next(((cid, st) for cid, st in self.fleet.items() if st["mode"] == "Program"), None)
        if program is None:
            return dict(base, ok=False, stage=2, frame_path_proven=False, error="no Program camera registered")
        camera_id, state = program
        camera = {"camera_id": camera_id, "mode": "Program", "revision": state["revision"]}
        render = {"scene": {"scene_name": "Studio", "objects": []}, "avatars": []}
        if not self.render_works:
            return dict(base, ok=False, stage=2, frame_path_proven=False, camera=camera, render=render,
                        error="native frame render failed: no GPU")
        frame = {"camera_id": camera_id, "camera_revision": state["revision"] + self.frame_revision_delta,
                 "mime": "image/png", "base64": "AA=="}
        return dict(base, ok=True, stage=3, frame_path_proven=True, camera=camera, render=render, frame=frame)
