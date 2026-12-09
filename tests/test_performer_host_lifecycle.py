"""Real-host performer re-entry through the target's existing renderer/control path.

The original packaged renderer is used explicitly. This test checks real snapshot
pixels after sender replacement; it does not enable native video recording.
"""
import json
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

LIFESPAN_SCENARIO = r"""
import json
import time

from fastapi.testclient import TestClient

import main
from modules.auth import create_access_token

headers = {'Authorization': 'Bearer ' + create_access_token({'sub': 'lifespan_fixture', 'role': 'mod'})}

def connected(manager, phase):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if manager._running and manager._streamer and manager._streamer._connected:
            return
        time.sleep(0.05)
    raise AssertionError(f'{phase} lifespan performer did not reconnect: '
                         f'running={manager._running}, '
                         f'connected={manager._streamer._connected}, '
                         f'closed={manager._streamer._closed}')

with TestClient(main.app) as first:
    manager = main.app.state.avatar_performer_manager
    connected(manager, 'first')
    performer = manager.create_performer('lifespan_fixture')
    first_streamer = manager._streamer
    assert performer.streamer is first_streamer and not first_streamer._closed
    response = first.post('/api/cameras/switch', headers=headers,
                          json={'target': 'program', 'source_id': 'rust_cam_1'})
    assert response.status_code == 200, response.text
    first.portal.call(performer.feed_dropout)

assert not manager._running and first_streamer._closed and not first_streamer._connected
assert not main.app.state.rust_camera_runtime.status()['connected']
with TestClient(main.app) as second:
    assert main.app.state.avatar_performer_manager is manager
    assert manager.get_performer('lifespan_fixture') is performer
    connected(manager, 'second')
    assert performer.streamer is manager._streamer, 'the registered performer kept its closed streamer'
    assert not performer.streamer._closed and performer.streamer._connected
    second.portal.call(performer.feed_dropout)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        response = second.get('/api/camera/rust-control/snapshot', headers=headers)
        if response.status_code == 200 and response.json().get('frame_path_proven'):
            frame = response.json()['frame']
            break
        time.sleep(0.05)
    else:
        raise AssertionError('restarted performer produced no native frame: ' + response.text)
    assert frame['camera_id'] == 'rust_cam_1' and frame['instance_count'] > 0, frame
    assert not performer.streamer._buf, 'the restarted performer buffered instead of sending'

assert not manager._running and manager._streamer._closed and not manager._streamer._connected
assert not main.app.state.rust_camera_runtime.status()['connected']
print('LIFESPAN_HOST_RESULT ' + json.dumps({'same_manager': True, 'same_performer': True,
      'streamer_replaced': manager._streamer is not first_streamer, 'native_frame_after_restart': True,
      'camera_id': frame['camera_id'], 'instance_count': frame['instance_count']}))
"""


def test_reentered_host_reconnects_existing_performer_using_packaged_pose_renderer(tmp_path):
    binary = ROOT / "bin" / ("ws_renderer.exe" if os.name == "nt" else "ws_renderer")
    if not binary.is_file():
        pytest.skip("needs the target branch's packaged renderer")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    env = dict(os.environ,
        PUBCAST_DATA_DIR=str(tmp_path / "data"), PUBCAST_ASSETS_DIR=str(tmp_path / "assets"),
        PUBCAST_ENFORCE_AUTH="1", PUBCAST_JWT_SECRET=secrets.token_urlsafe(48),
        PUBCAST_ENABLE_RUST_CAMERA_CONTROL="1", PUBCAST_AUTO_START_RUST_RENDERER="1",
        PUBCAST_CAMERA_CONTROL_TOKEN=secrets.token_hex(32), PUBCAST_RENDERER_BINARY=str(binary.resolve()),
        PUBCAST_RUST_CAMERA_CONTROL_URL=f"ws://127.0.0.1:{port}",
    )
    run = subprocess.run([sys.executable, "-c", LIFESPAN_SCENARIO], cwd=ROOT, env=env,
                         capture_output=True, text=True, timeout=180)
    (tmp_path / "performer-host.stdout.log").write_text(run.stdout, encoding="utf-8")
    (tmp_path / "performer-host.stderr.log").write_text(run.stderr, encoding="utf-8")
    assert run.returncode == 0, run.stderr[-8000:] + run.stdout[-3000:]
    lines = [line for line in run.stdout.splitlines() if line.startswith("LIFESPAN_HOST_RESULT ")]
    assert len(lines) == 1, run.stdout[-3000:]
    result = json.loads(lines[0].split(" ", 1)[1])
    assert result["same_manager"] and result["same_performer"] and result["native_frame_after_restart"]
    (tmp_path / "performer-host-result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
