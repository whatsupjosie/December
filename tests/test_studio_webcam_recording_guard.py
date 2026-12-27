"""Real-host admission checks for live webcam motion absent from the replay schema.

Only the optional native webcam hardware is substituted. The host, authentication,
recording routes, session files and re-entrant lifespan are the real implementation.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


def _exercise_host():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from fastapi import HTTPException
    from fastapi.testclient import TestClient
    import main
    from modules.auth import create_access_token

    class Capture:
        is_running = False

        def add_frame_callback(self, callback):
            self.callback = callback

        def start(self):
            self.is_running = True

        def stop(self):
            self.is_running = False

    result = {"forward": {}, "reverse": {}}
    webcam_url = "/api/performance/studio-webcam"
    headers = {"Authorization": "Bearer " + create_access_token({"sub": "guard-director", "role": "owner"})}

    def start_recording(client, session_id, mode="data_only", record_data=True):
        return client.post("/api/recording/start", headers=headers, json={
            "session_id": session_id, "mode": mode, "record_data": record_data,
            "sources": ["wide_shot"], "countdown_seconds": 5,
        })

    def stop_webcam(client, response):
        if response.status_code == 200:
            stopped = client.delete(webcam_url + "/" + response.json()["session"], headers=headers)
            assert stopped.status_code == 200, stopped.text

    with TestClient(main.app) as client:
        main.cameras.set_program_source("wide_shot")
        bridge = main.app.state.studio_webcam
        bridge._create_capture = lambda _: Capture()
        opened = client.post(webcam_url, headers=headers, json={})
        assert opened.status_code == 200, opened.text
        for mode in ("data_only", "main_camera", "camcorder"):
            session_id = "blocked_webcam_" + mode
            response = start_recording(client, session_id, mode)
            result["forward"][mode] = {
                "status": response.status_code, "body": response.json(),
                "reserved": (main.recording.recordings_dir / session_id).exists(),
            }
            if response.status_code == 200:
                client.post(f"/api/recording/{session_id}/stop", headers=headers)
        video = start_recording(client, "webcam_video_only", "camcorder", record_data=False)
        result["video_only"] = video.status_code
        if video.status_code == 200:
            client.post("/api/recording/webcam_video_only/stop", headers=headers)
        stop_webcam(client, opened)

        countdown = start_recording(client, "guard_scene_take")
        assert countdown.status_code == 200, countdown.text
        for phase in ("countdown", "active", "paused"):
            if phase == "active":
                activated = client.post("/api/recording/guard_scene_take/activate", headers=headers)
                assert activated.status_code == 200, activated.text
            elif phase == "paused":
                paused = client.post("/api/recording/guard_scene_take/pause", headers=headers, json={"paused": True})
                assert paused.status_code == 200, paused.text
            response = client.post(webcam_url, headers=headers, json={})
            result["reverse"][phase] = {"status": response.status_code, "body": response.json()}
            stop_webcam(client, response)
        stopped = client.post("/api/recording/guard_scene_take/stop", headers=headers)
        assert stopped.status_code == 200, stopped.text

        # The native startup awaits a worker thread. Admission must already be
        # closed while that startup is in progress, before a capture is assigned.
        entered, release = Event(), Event()

        class HeldCapture(Capture):
            def start(self):
                entered.set()
                assert release.wait(timeout=10)
                super().start()

        bridge._create_capture = lambda _: HeldCapture()
        with ThreadPoolExecutor(max_workers=1) as workers:
            opening = workers.submit(client.post, webcam_url, headers=headers, json={})
            assert entered.wait(timeout=10)
            try:
                response = start_recording(client, "blocked_during_webcam_start")
                result["during_start"] = {
                    "status": response.status_code,
                    "reserved": (main.recording.recordings_dir / "blocked_during_webcam_start").exists(),
                }
                if response.status_code == 200:
                    client.post("/api/recording/blocked_during_webcam_start/stop", headers=headers)
            finally:
                release.set()
            opened = opening.result(timeout=10)
        assert opened.status_code == 200, opened.text
        stop_webcam(client, opened)

        # Once startup fails, the same owner must release admission for retry.
        def unavailable(_index):
            raise ImportError("optional webcam dependency unavailable")

        bridge._create_capture = unavailable
        failed = client.post(webcam_url, headers=headers, json={})
        assert failed.status_code == 503, failed.text
        retry = start_recording(client, "after_webcam_start_failure")
        result["after_failure"] = retry.status_code
        if retry.status_code == 200:
            client.post("/api/recording/after_webcam_start_failure/stop", headers=headers)

    # The host reuses its recording owner but replaces its webcam owner on re-entry.
    with TestClient(main.app) as client:
        bridge = main.app.state.studio_webcam
        bridge._create_capture = lambda _: Capture()
        opened = client.post(webcam_url, headers=headers, json={})
        assert opened.status_code == 200, opened.text
        response = start_recording(client, "blocked_after_reentry")
        result["reentry"] = response.status_code
        if response.status_code == 200:
            client.post("/api/recording/blocked_after_reentry/stop", headers=headers)
        stop_webcam(client, opened)

    class ShutdownCapture(Capture):
        allow_stop = False

        def stop(self):
            if not self.allow_stop:
                raise RuntimeError("native device has not confirmed its shutdown")
            super().stop()

    capture = ShutdownCapture()
    cleanup_calls = []
    finish_recordings = main._finish_recordings_at_shutdown

    async def observe_remaining_cleanup(application):
        cleanup_calls.append(True)
        await finish_recordings(application)

    main._finish_recordings_at_shutdown = observe_remaining_cleanup
    try:
        try:
            with TestClient(main.app) as client:
                prior_owner = main.app.state.studio_webcam
                prior_owner._create_capture = lambda _: capture
                opened = client.post(webcam_url, headers=headers, json={})
                assert opened.status_code == 200, opened.text
        except Exception:
            pass  # The old implementation abandoned all later service cleanup.
    finally:
        main._finish_recordings_at_shutdown = finish_recordings
    result["remaining_shutdown_cleanup"] = bool(cleanup_calls)
    result["unconfirmed_owner_retained"] = main.app.state.studio_webcam is prior_owner and prior_owner._capture is capture
    try:
        with TestClient(main.app):
            result["unconfirmed_reentry_refused"] = False
    except Exception as error:
        result["unconfirmed_reentry_refused"] = isinstance(error, HTTPException) and error.status_code == 503
    result["same_owner_after_refusal"] = main.app.state.studio_webcam is prior_owner
    try:
        main.recording.scene_data_start_check()
        result["guard_after_refusal"] = False
    except HTTPException:
        result["guard_after_refusal"] = True

    capture.allow_stop = True
    result["fresh_owner_after_confirmed_stop"] = False
    result["recording_after_confirmed_shutdown"] = None
    if result["unconfirmed_reentry_refused"]:
        with TestClient(main.app) as client:
            result["fresh_owner_after_confirmed_stop"] = main.app.state.studio_webcam is not prior_owner and not capture.is_running
            retried = start_recording(client, "after_confirmed_native_shutdown")
            result["recording_after_confirmed_shutdown"] = retried.status_code
            if retried.status_code == 200:
                client.post("/api/recording/after_confirmed_native_shutdown/stop", headers=headers)
    capture.stop()
    print("RESULT " + json.dumps(result))


@pytest.fixture(scope="module")
def host_result(tmp_path_factory):
    root = Path(__file__).resolve().parents[1]
    work = tmp_path_factory.mktemp("webcam_recording_guard")
    env = dict(os.environ)
    env.update(PUBCAST_DATA_DIR=str(work / "data"), PUBCAST_ASSETS_DIR=str(work / "assets"),
               PUBCAST_ENFORCE_AUTH="1", PUBCAST_JWT_SECRET="isolated-webcam-recording-guard-test-secret")
    script = "import runpy; runpy.run_path('tests/test_studio_webcam_recording_guard.py')['_exercise_host']()"
    done = subprocess.run([sys.executable, "-c", script], cwd=root, env=env,
                          capture_output=True, text=True, timeout=300)
    lines = [line for line in done.stdout.splitlines() if line.startswith("RESULT ")]
    assert done.returncode == 0 and lines, done.stdout[-8000:] + done.stderr[-8000:]
    return json.loads(lines[-1][7:])


def test_host_refuses_scene_data_takes_during_live_webcam_before_reserving_files(host_result):
    for mode, result in host_result["forward"].items():
        assert result["status"] == 409, (mode, result)
        assert "webcam" in str(result["body"]).lower()
        assert result["reserved"] is False


def test_host_refuses_webcam_during_countdown_active_and_paused_scene_data(host_result):
    for phase, result in host_result["reverse"].items():
        assert result["status"] == 409, (phase, result)
        assert "scene" in str(result["body"]).lower()


def test_host_fences_pending_webcam_start_and_rewires_the_current_owner_after_reentry(host_result):
    assert host_result["during_start"] == {"status": 409, "reserved": False}
    assert host_result["reentry"] == 409


def test_video_only_and_retry_after_failed_webcam_start_remain_available(host_result):
    assert host_result["video_only"] == 200
    assert host_result["after_failure"] == 200


def test_reentry_preserves_unconfirmed_owner_and_finishes_other_service_cleanup(host_result):
    assert host_result["remaining_shutdown_cleanup"] is True
    assert host_result["unconfirmed_owner_retained"] is True
    assert host_result["unconfirmed_reentry_refused"] is True
    assert host_result["same_owner_after_refusal"] is True
    assert host_result["guard_after_refusal"] is True
    assert host_result["fresh_owner_after_confirmed_stop"] is True
    assert host_result["recording_after_confirmed_shutdown"] == 200
