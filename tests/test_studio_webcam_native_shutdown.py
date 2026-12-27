"""Run the native capture's real shutdown against held workers and model failures.

The optional cv2/MediaPipe imports are substituted to load the class without
hardware. Its stop/is_running implementation and the worker threads are real;
this does not exercise camera drivers or tracking inference.
"""
from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
import sys
from threading import Event, Thread
import time
from types import ModuleType

from fastapi import HTTPException
import pytest

from modules.performance.studio_webcam import StudioWebcam


@pytest.fixture
def native_capture(monkeypatch):
    # A separate module identity keeps these optional-import stand-ins out of
    # real tracking tests, even when all tests share one Python interpreter.
    for name in ("cv2", "mediapipe"):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    name = "modules._webcam_native_shutdown_under_test"
    path = Path(__file__).resolve().parents[1] / "modules/mocap_precision.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    capture = module.MocapPrecisionCapture.__new__(module.MocapPrecisionCapture)
    capture._stop_event = Event()
    capture._cap_thread = capture._proc_thread = None
    capture._face_task = capture._holistic = None
    capture._start_time = time.monotonic()
    capture._frame_count = capture._proc_count = 0
    return capture


class Model:
    def __init__(self, fail_once=False):
        self.close_calls = 0
        self.fail_once = fail_once

    def close(self):
        self.close_calls += 1
        if self.fail_once and self.close_calls == 1:
            raise RuntimeError("native model close failed")


def owned_bridge(capture):
    bridge = StudioWebcam()
    # Startup/cancellation is covered separately. Here the bridge holds the
    # actual native owner at the beginning of a stop request.
    bridge._capture, bridge._owner, bridge._session = capture, "director", "session"
    return bridge


@pytest.mark.parametrize("worker_attribute", ["_cap_thread", "_proc_thread"])
def test_native_stop_waits_for_worker_before_models_and_admission_are_released(native_capture, worker_attribute):
    async def scenario():
        capture = native_capture
        release = Event()
        worker = Thread(target=release.wait, name="held-webcam-worker", daemon=True)
        setattr(capture, worker_attribute, worker)
        face, holistic = Model(), Model()
        capture._face_task, capture._holistic = face, holistic
        worker.start()
        bridge = owned_bridge(capture)
        try:
            with pytest.raises(HTTPException) as error:
                await bridge.stop("director", "session")
            assert error.value.status_code == 503
            assert capture.is_running is False, "The stop flag alone must not imply completed shutdown"
            assert worker.is_alive()
            assert face.close_calls == holistic.close_calls == 0, "Model closed underneath a live native worker"
            assert bridge._capture is capture
            with pytest.raises(HTTPException) as blocked:
                bridge.assert_scene_data_available()
            assert blocked.value.status_code == 409

            release.set()
            worker.join(timeout=2)
            assert not worker.is_alive()
            await bridge.stop("director", "session")
            assert bridge._capture is None
            assert face.close_calls == holistic.close_calls == 1
            bridge.assert_scene_data_available()
            capture.stop()
            assert face.close_calls == holistic.close_calls == 1, "Confirmed native close must stay idempotent"
        finally:
            release.set()
            worker.join(timeout=2)
            await bridge.close()
            capture.stop()

    asyncio.run(scenario())


def test_native_model_cleanup_failure_retains_remaining_resources_for_retry(native_capture):
    async def scenario():
        capture = native_capture
        face, holistic = Model(), Model(fail_once=True)
        capture._face_task, capture._holistic = face, holistic
        bridge = owned_bridge(capture)
        try:
            with pytest.raises(HTTPException) as error:
                await bridge.stop("director", "session")
            assert error.value.status_code == 503
            assert bridge._capture is capture
            assert capture._face_task is None and capture._holistic is holistic
            with pytest.raises(HTTPException):
                bridge.assert_scene_data_available()
            await bridge.stop("director", "session")
            assert bridge._capture is None
            assert face.close_calls == 1 and holistic.close_calls == 2
            bridge.assert_scene_data_available()
            capture.stop()
            assert face.close_calls == 1 and holistic.close_calls == 2
        finally:
            await bridge.close()
            capture.stop()

    asyncio.run(scenario())
