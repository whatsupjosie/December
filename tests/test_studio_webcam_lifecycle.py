"""Owned native webcam work must finish before cancellation releases admission."""
from __future__ import annotations

import asyncio
from threading import Event

from fastapi import HTTPException
import pytest

from modules.performance.studio_webcam import StudioWebcam


class Capture:
    def __init__(self):
        self.is_running = False
        self.stop_calls = 0

    def add_frame_callback(self, callback):
        self.callback = callback

    def start(self):
        self.is_running = True

    def stop(self):
        self.stop_calls += 1
        self.is_running = False


@pytest.mark.parametrize("held_phase", ["construct", "start"])
def test_cancelled_start_keeps_admission_closed_until_native_work_and_cleanup_finish(held_phase):
    async def scenario():
        entered, release, finished = Event(), Event(), Event()

        class HeldCapture(Capture):
            def start(self):
                if held_phase == "start":
                    entered.set()
                    assert release.wait(timeout=5)
                super().start()
                finished.set()

        capture = HeldCapture()

        def construct(_index):
            if held_phase == "construct":
                entered.set()
                assert release.wait(timeout=5)
                finished.set()
            return capture

        bridge = StudioWebcam(construct)
        pending = asyncio.create_task(bridge.start("director", 0))
        assert await asyncio.to_thread(entered.wait, 5)
        pending.cancel()
        await asyncio.sleep(0)
        pending.cancel()  # A second disconnected-request cancellation cannot detach cleanup.
        await asyncio.sleep(0)
        try:
            with pytest.raises(HTTPException) as error:
                bridge.assert_scene_data_available()
            assert error.value.status_code == 409
            assert capture.stop_calls == 0, "Stop raced with native startup"
        finally:
            release.set()
            assert await asyncio.to_thread(finished.wait, 5)
            outcome = await asyncio.gather(pending, return_exceptions=True)
        try:
            assert isinstance(outcome[0], asyncio.CancelledError)
            assert capture.stop_calls == 1 and not capture.is_running
            bridge.assert_scene_data_available()
            assert bridge._capture is None
        finally:
            await bridge.close()
            Capture.stop(capture)

    asyncio.run(scenario())


@pytest.mark.parametrize("failure", [ImportError, AttributeError, RuntimeError])
def test_partly_started_capture_is_closed_for_every_start_failure(failure):
    async def scenario():
        class FailedCapture(Capture):
            def start(self):
                super().start()
                raise failure("native initialization failed after opening")

        capture = FailedCapture()
        bridge = StudioWebcam(lambda _: capture)
        try:
            with pytest.raises(HTTPException) as error:
                await bridge.start("director", 0)
            assert error.value.status_code == 503
            assert capture.stop_calls == 1 and not capture.is_running
            bridge.assert_scene_data_available()
            assert bridge._capture is None
        finally:
            await bridge.close()
            Capture.stop(capture)

    asyncio.run(scenario())


@pytest.mark.parametrize("unconfirmed_stop", ["raises", "still_running"])
def test_failed_stop_keeps_its_owner_and_can_be_retried(unconfirmed_stop):
    async def scenario():
        class RetryCapture(Capture):
            def stop(self):
                self.stop_calls += 1
                if self.stop_calls == 1:
                    if unconfirmed_stop == "raises":
                        raise RuntimeError("native stop failed")
                    return  # A return alone is not confirmation that capture stopped.
                self.is_running = False

        capture = RetryCapture()
        bridge = StudioWebcam(lambda _: capture)
        opened = await bridge.start("director", 0)
        try:
            with pytest.raises((HTTPException, RuntimeError)):
                await bridge.stop("director", opened["session"])
            assert bridge._capture is capture and capture.is_running
            with pytest.raises(HTTPException) as error:
                bridge.assert_scene_data_available()
            assert error.value.status_code == 409
            await bridge.stop("director", opened["session"])
            assert capture.stop_calls == 2 and not capture.is_running
            bridge.assert_scene_data_available()
        finally:
            await bridge.close()

    asyncio.run(scenario())


def test_cancelled_stop_keeps_admission_closed_until_native_stop_finishes():
    async def scenario():
        entered, release = Event(), Event()

        class HeldStop(Capture):
            def stop(self):
                entered.set()
                assert release.wait(timeout=5)
                super().stop()

        capture = HeldStop()
        bridge = StudioWebcam(lambda _: capture)
        opened = await bridge.start("director", 0)
        stopping = asyncio.create_task(bridge.stop("director", opened["session"]))
        assert await asyncio.to_thread(entered.wait, 5)
        stopping.cancel()
        await asyncio.sleep(0)
        try:
            with pytest.raises(HTTPException):
                bridge.assert_scene_data_available()
            assert bridge._capture is capture and capture.is_running
        finally:
            release.set()
            outcome = await asyncio.gather(stopping, return_exceptions=True)
        assert isinstance(outcome[0], asyncio.CancelledError)
        assert capture.stop_calls == 1 and not capture.is_running
        assert bridge._capture is None
        bridge.assert_scene_data_available()
        await bridge.close()

    asyncio.run(scenario())


def test_failed_cleanup_before_session_receipt_remains_owned_and_retries_automatically():
    async def scenario():
        stopped = Event()

        class RetryCapture(Capture):
            def start(self):
                super().start()
                raise AttributeError("native dependency failed after opening")

            def stop(self):
                self.stop_calls += 1
                if self.stop_calls == 1:
                    raise RuntimeError("first cleanup failed")
                self.is_running = False
                stopped.set()

        capture = RetryCapture()
        bridge = StudioWebcam(lambda _: capture)
        try:
            with pytest.raises(HTTPException) as error:
                await bridge.start("director", 0)
            assert error.value.status_code == 503
            assert bridge._capture is capture and capture.is_running
            with pytest.raises(HTTPException):
                bridge.assert_scene_data_available()
            assert await asyncio.to_thread(stopped.wait, 3), "Unreceived session had no cleanup retry owner"
            # The native stop signals just before the event-loop commit.
            await asyncio.sleep(0)
            await bridge.close()
            assert bridge._capture is None and not capture.is_running
            bridge.assert_scene_data_available()
        finally:
            await bridge.close()
            Capture.stop(capture)

    asyncio.run(scenario())
