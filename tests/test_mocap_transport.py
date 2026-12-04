"""Exercise the mounted mocap transport with local UDP and WebSocket sources."""
from types import SimpleNamespace

from runtime.spine.performers.mocap_diagnostics import diagnose_mocap_skeleton_boundary
from tests.host_lifespan_helpers import run_isolated_host


def test_skeleton_diagnostics_distinguish_empty_input_and_missing_targets():
    rig = SimpleNamespace(joints={"root": None})
    mapping = {"hips": "root", "head": "head"}
    assert diagnose_mocap_skeleton_boundary(rig, [], mapping) == {
        "mapped": [], "missing_skeleton_targets": [], "unmapped_incoming": [],
    }
    assert diagnose_mocap_skeleton_boundary(rig, ["hips", "head", "extra"], mapping) == {
        "mapped": ["hips"], "missing_skeleton_targets": ["head"], "unmapped_incoming": ["extra"],
    }


def test_mounted_mocap_requires_a_ready_source_and_closes_receivers(tmp_path):
    run_isolated_host(r"""
import asyncio
import json
import os
import socket
import time

from fastapi.testclient import TestClient
from websockets.asyncio.server import serve

import main
from modules.auth import create_access_token

os.environ["PUBCAST_ENFORCE_AUTH"] = "1"
headers = {"Authorization": "Bearer " + create_access_token({"sub": "director", "role": "mod"})}
viewer = {"Authorization": "Bearer " + create_access_token({"sub": "viewer", "role": "viewer"})}
start = "/api/mocap/start"
stop = "/api/mocap/stop"
status = "/api/mocap/status"
frame = json.dumps({
    "rigId": "test-rig",
    "joints": {name: {"x": 0, "y": 0, "z": 0} for name in ("hips", "left_elbow", "extra")},
}).encode()

def wait_for_state(client, want):
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        state = client.get(status).json()
        if state["status"] == want:
            return state
        time.sleep(.03)
    raise AssertionError(state)

# For a quiet, ready source, handshake success is distinct from receipt of joints.
with TestClient(main.app) as client, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as occupied:
        occupied.bind(("127.0.0.1", 0))
        port = occupied.getsockname()[1]
        address = {"source_url": f"udp://127.0.0.1:{port}"}
        assert client.post(start, json=address).status_code == 401
        assert client.post(start, json=address, headers=viewer).status_code == 403
        assert client.post(start, json=address, headers=headers).status_code == 503
        assert client.get(status).json()["status"] == "error"
    opened = client.post(start, json=address, headers=headers)
    assert opened.status_code == 200, opened.text
    assert opened.json()["status"]["status"] == "connected"
    assert opened.json()["status"]["joint_coverage"] is None
    sender.sendto(frame, ("127.0.0.1", port))
    state = wait_for_state(client, "streaming")
    assert state["joint_coverage"] == {"mapped": 2, "unmapped": 1}
    assert state["capabilities"]["hub_broadcast"]
    assert not state["capabilities"]["avatar_sink"] and not state["capabilities"]["render_sink"]
    assert not state["recording_started"]
    stopped = client.post(stop, headers=headers).json()["status"]
    assert stopped["joint_coverage"] is None and stopped["status"] == "disconnected"

    async def ws_fixture():
        release = asyncio.Event()
        close = asyncio.Event()

        async def publish(connection):
            await release.wait()
            await connection.send(frame.decode())
            await close.wait()

        server = await serve(publish, "127.0.0.1", 0)
        return server, release, close

    server, release, close = client.portal.call(ws_fixture)
    try:
        ws_port = server.sockets[0].getsockname()[1]
        url = {"source_url": f"ws://127.0.0.1:{ws_port}"}
        assert client.post(start, json=url, headers=headers).json()["status"]["status"] == "connected"
        client.portal.call(release.set)
        assert wait_for_state(client, "streaming")["joint_coverage"] == {"mapped": 2, "unmapped": 1}
        client.portal.call(close.set)
        closed = wait_for_state(client, "disconnected")
        assert closed["joint_coverage"] is None and closed["rig_id"] is None
    finally:
        client.portal.call(close.set)
        client.portal.call(server.close)
        client.portal.call(server.wait_closed)

    # Lifespan shutdown also releases a still-open receiver.
    assert client.post(start, json=address, headers=headers).status_code == 200
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as reopened:
    reopened.bind(("127.0.0.1", port))
""", tmp_path)
