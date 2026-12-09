"""Full-host native recording acceptance with real Rust pixels and FFmpeg media.

This uses the actual FastAPI lifespan and authenticated routes in an isolated
subprocess, the packaged renderer (or PUBCAST_TEST_RENDERER), and a generated
performer pose stream. It proves server capture/stop/PANIC and media read-back;
it is not a browser, physical-camera, microphone, or long-take acceptance test.
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
HOST_SCENARIO = r"""
import json
import os
import secrets
import threading
import time
from pathlib import Path

import psutil
from fastapi.testclient import TestClient
from websockets.sync.client import connect

import main
from modules.recording import ContainerFormat, EncodingProfile, create_recording_service

data_root = Path(os.environ['PUBCAST_DATA_DIR'])
performer_stop = threading.Event()
performer_errors = []

def encoders():
    found = []
    for process in psutil.process_iter(['pid', 'cmdline']):
        try:
            command = process.info['cmdline'] or []
            if (command and Path(command[0]).name.lower() in ('ffmpeg', 'ffmpeg.exe')
                    and any(str(data_root) in argument for argument in command)):
                found.append(process.info['pid'])
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return found

def perform():
    try:
        with connect(os.environ['PUBCAST_RUST_CAMERA_CONTROL_URL'], open_timeout=10) as ws:
            step = 0
            while not performer_stop.is_set():
                step += 1
                ws.send(json.dumps({
                    'avatar_id': 'native_host_fixture', 'timestamp': time.time(),
                    'motion_data': {'Pelvis': {
                        'position': [((step % 40) - 20) / 40, 1.2, 0.0],
                        'rotation': [0, 0, 0, 1], 'confidence': 1.0,
                    }},
                }))
                ack = json.loads(ws.recv(timeout=5))
                assert ack.get('ok') is True, ack
                performer_stop.wait(1 / 30)
    except BaseException as exc:
        performer_errors.append(f'{type(exc).__name__}: {exc}')

def response_json(response):
    assert response.status_code == 200, (response.status_code, response.text)
    return response.json()

def wait_for(predicate, label, timeout=20):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        assert not performer_errors, performer_errors
        last = predicate()
        if last:
            return last
        time.sleep(0.05)
    raise AssertionError(f'timed out waiting for {label}: {last!r}')

result = {}
with TestClient(main.app) as client:
    assert client.get('/api/camera/rust-control/recording').status_code == 401
    assert client.post('/api/camera/rust-control/recording/start').status_code == 401
    assert client.post('/api/production/panic').status_code == 401
    assert client.post('/api/recording/start', json={'countdown_seconds': 0}).status_code == 401

    password = secrets.token_urlsafe(24)
    setup = client.post('/api/auth/setup', json={
        'username': 'native_fixture_owner', 'password': password, 'confirm_password': password,
    })
    assert setup.status_code in (200, 201), setup.text
    login = response_json(client.post('/api/auth/login', json={
        'username': 'native_fixture_owner', 'password': password,
    }))
    client.headers.update({'Authorization': 'Bearer ' + login['access_token']})
    status = response_json(client.get('/api/camera/rust-control/status'))
    assert status['connected'] and status['renderer_process_owned'], status
    renderer_pid = main.app.state.rust_camera_runtime._renderer_process.pid

    main.recording.register_profile(EncodingProfile(
        profile_id='native_host_fixture', name='Native host regression fixture',
        container=ContainerFormat.MP4, video_codec='h264', audio_codec=None,
        video_bitrate='4Mbps', audio_bitrate=None, resolution='640x360', frame_rate='30',
    ))
    response_json(client.post('/api/cameras/switch', json={
        'target': 'program', 'source_id': 'rust_cam_1',
    }))
    performer = threading.Thread(target=perform, name='native-host-performer', daemon=True)
    performer.start()
    try:
        def native_picture():
            response = client.get('/api/camera/rust-control/snapshot')
            if response.status_code != 200:
                return False
            body = response.json()
            return (body.get('frame_path_proven') is True
                    and body.get('frame', {}).get('camera_id') == 'rust_cam_1')

        wait_for(native_picture, 'actual native Program read-back')
        started = response_json(client.post('/api/camera/rust-control/recording/start?fps=30'))
        assert started['recording'], started

        def native_has_frames():
            status = response_json(client.get('/api/camera/rust-control/recording'))
            assert status['recording'], status
            return status if status['take']['frames_received'] >= 30 else False

        wait_for(native_has_frames, 'a second of real native Program frames')
        result['native_encoder_pids'] = encoders()
        assert result['native_encoder_pids'], 'the native recorder never started FFmpeg'
        panic = response_json(client.post('/api/production/panic'))
        assert panic['ok'] and not panic['capture_errors'], panic
        stopped = response_json(client.get('/api/camera/rust-control/recording'))
        assert stopped['recording'] is False, 'production PANIC left native Program recording'
        assert stopped['take']['state'] == 'complete', stopped
        assert stopped['take']['audio'] is False, stopped
        assert stopped['take']['frames_received'] >= 30, stopped
        assert not encoders(), 'an FFmpeg process outlived the PANIC response'
        result['native'] = stopped['take']
        result['panic'] = panic

        session_id = 'native_host_camcorder'
        started = response_json(client.post('/api/recording/start', json={
            'session_id': session_id, 'mode': 'camcorder',
            'sources': ['rust_cam_1', 'rust_cam_2'], 'profile_id': 'native_host_fixture',
            'countdown_seconds': 0, 'record_data': True,
        }))
        assert started['state'] == 'active' and len(started['capture_paths']) == 2, started
        assert not started.get('capture_errors'), started
        assert 'preflight' in started, 'the shared take bypassed the machine gate'
        result['shared_encoder_pids'] = encoders()
        assert len(result['shared_encoder_pids']) == 2, result['shared_encoder_pids']
        time.sleep(2)  # Accumulate real media; content is independently decoded below.
        stopped = response_json(client.post(f'/api/recording/{session_id}/stop'))
        assert stopped['state'] == 'stopped', stopped
        assert not stopped.get('capture_errors'), stopped
        videos = [item for item in stopped['artifacts'] if item['format'] == 'mp4']
        assert len(videos) == 2 and all(not item.get('synthetic') for item in videos), videos
        report = stopped['capture_report']
        assert {entry['source_id'] for entry in report} == {'rust_cam_1', 'rust_cam_2'}, report
        for entry in report:
            account = entry['renderer']
            assert account['take'] == session_id and account['drawn'] > 0, entry
            assert account['black'] == 0, entry
        assert not encoders(), 'an FFmpeg process outlived the shared stop response'
        assert 'capture_report.json' in stopped['data_files'], stopped
        timing_file = Path(videos[0]['file_path']).parent / 'capture_report.json'
        persisted = json.loads(timing_file.read_text())
        assert persisted['sources'] == report, 'native piece clocks were not kept with their media'
        assert {entry['output_file'] for entry in report} == {item['name'] for item in videos}
        reloaded = create_recording_service(main.recording.base_dir, main.cameras)
        assert reloaded.capture_report(session_id) == report, 'native clocks disappeared after reload'
        result['shared'] = stopped
    finally:
        performer_stop.set()
        performer.join(timeout=10)
        assert not performer.is_alive(), 'the test performer did not stop'
        assert not performer_errors, performer_errors

assert not encoders(), 'host shutdown left a capture encoder behind'
assert not psutil.pid_exists(renderer_pid), 'host shutdown left its Rust renderer behind'
print('NATIVE_HOST_RESULT ' + json.dumps(result))
"""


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


def _ports():
    with socket.socket() as control, socket.socket() as video:
        control.bind(("127.0.0.1", 0))
        video.bind(("127.0.0.1", 0))
        return control.getsockname()[1], video.getsockname()[1]


def _decode_video(path: Path) -> dict:
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=30, check=True,
    )
    streams = json.loads(probe.stdout)["streams"]
    assert len(streams) == 1 and streams[0]["codec_type"] == "video", streams
    video = streams[0]
    assert (video["width"], video["height"]) == (640, 360), video
    assert int(video["nb_read_frames"]) >= 20, video
    decoded = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-f", "null", "-"],
        capture_output=True, text=True, timeout=30,
    )
    assert decoded.returncode == 0 and not decoded.stderr.strip(), decoded.stderr
    picture = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-frames:v", "1",
         "-vf", "scale=32:18", "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"],
        capture_output=True, timeout=30, check=True,
    ).stdout
    assert len(picture) == 32 * 18 and max(picture) - min(picture) > 8, "recorded picture is flat"
    return video


def _run_host(scenario: str, tmp_path: Path, log_name: str):
    binary = Path(os.environ.get("PUBCAST_TEST_RENDERER") or (
        ROOT / "bin" / ("ws_renderer.exe" if os.name == "nt" else "ws_renderer")))
    if not binary.is_file() or not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("needs a native ws_renderer binary, ffmpeg and ffprobe")
    control_port, video_port = _ports()
    env = dict(os.environ,
        PUBCAST_DATA_DIR=str(tmp_path / "data"), PUBCAST_ASSETS_DIR=str(tmp_path / "assets"),
        PUBCAST_ENFORCE_AUTH="1", PUBCAST_JWT_SECRET=secrets.token_urlsafe(48),
        PUBCAST_ENABLE_RUST_CAMERA_CONTROL="1", PUBCAST_AUTO_START_RUST_RENDERER="1",
        PUBCAST_CAMERA_CONTROL_TOKEN=secrets.token_hex(32), PUBCAST_RENDERER_BINARY=str(binary.resolve()),
        PUBCAST_RUST_CAMERA_CONTROL_URL=f"ws://127.0.0.1:{control_port}", PUBCAST_VIDEO_PORT=str(video_port),
    )
    run = subprocess.run([sys.executable, "-c", scenario], cwd=ROOT, env=env,
                         capture_output=True, text=True, timeout=180)
    (tmp_path / f"{log_name}.stdout.log").write_text(run.stdout, encoding="utf-8")
    (tmp_path / f"{log_name}.stderr.log").write_text(run.stderr, encoding="utf-8")
    assert run.returncode == 0, run.stderr[-8000:] + run.stdout[-3000:]
    return run


def test_authenticated_host_records_native_cameras_and_panic_stops_native_program(tmp_path):
    run = _run_host(HOST_SCENARIO, tmp_path, "native-host")
    lines = [line for line in run.stdout.splitlines() if line.startswith("NATIVE_HOST_RESULT ")]
    assert len(lines) == 1, run.stdout[-3000:]
    result = json.loads(lines[0].split(" ", 1)[1])
    native_path = Path(result["native"]["video"])
    paths = [native_path] + [Path(item["file_path"]) for item in result["shared"]["artifacts"]
                            if item["format"] == "mp4"]
    for path in paths:
        assert path.resolve().is_relative_to(tmp_path.resolve()), path
        info = _decode_video(path)
        if path == native_path:
            assert int(info["nb_read_frames"]) == result["native"]["video_frames"]
    saved = json.loads(native_path.with_suffix(".json").read_text(encoding="utf-8"))
    assert saved["state"] == "complete" and saved["video_frames"] == result["native"]["video_frames"]
    (tmp_path / "native-host-result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


def test_reentered_host_reconnects_the_existing_performer_to_the_live_renderer(tmp_path):
    run = _run_host(LIFESPAN_SCENARIO, tmp_path, "lifespan-host")
    lines = [line for line in run.stdout.splitlines() if line.startswith("LIFESPAN_HOST_RESULT ")]
    assert len(lines) == 1, run.stdout[-3000:]
    result = json.loads(lines[0].split(" ", 1)[1])
    assert result["same_manager"] and result["same_performer"] and result["native_frame_after_restart"]
    (tmp_path / "lifespan-host-result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
