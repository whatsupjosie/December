"""One host webcam session feeding the Studio's existing GLB compositor."""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
import os
import math
import secrets
import threading
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from modules.route_security import require_role

logger = logging.getLogger(__name__)
LEASE_SECONDS = 10.0


def face_model_path():
    """The optional learned face model (a MediaPipe Face Landmarker .task file on this computer), or None.

    Set PUBCAST_FACE_MODEL to the file's path to use it. It reads the face's blendshapes directly; without it, or if
    the file is missing or will not load, the face is read from landmark geometry as before. Nothing is downloaded."""
    raw = os.environ.get("PUBCAST_FACE_MODEL", "").strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    if not path.is_file():
        logger.warning("PUBCAST_FACE_MODEL is set but %s is not a file; reading the face from geometry", path)
        return None
    return str(path)


def open_capture(camera_index):
    # The optional native capture stack only loads when the operator asks for it.
    from modules.mocap_precision import CaptureConfig, MocapPrecisionCapture

    return MocapPrecisionCapture(CaptureConfig(
        camera_index=camera_index, target_fps=24, capture_width=640,
        capture_height=480, model_complexity=1, enable_hands=False,
        face_model_path=face_model_path(),
    ))


class WebcamRequest(BaseModel):
    camera_index: int = Field(default=0, ge=0, le=31)


class StudioWebcam:
    def __init__(self, create_capture=open_capture, *, scene_data_active=None):
        self._create_capture = create_capture
        self._scene_data_active = scene_data_active
        self._lock = asyncio.Lock()
        self._capture = None
        self._owner = None
        self._session = None
        self._watchdog = None
        self._native_task = None
        self._last_poll = 0.0
        self._frame_lock = threading.Lock()
        self._received = 0.0
        self._frame = None

    def assert_scene_data_available(self):
        # Startup holds the lifecycle lock before its first await, so a take
        # cannot begin while native capture is opening but not assigned yet.
        if self._capture is not None or self._lock.locked():
            raise HTTPException(409, "Live Studio webcam body and face motion is not stored in replayable scene data. "
                                     "Stop the webcam performance before starting a scene-data take, or record local Program video.")

    async def _run_native(self, function, *args, cancelled):
        """Drain owned native work even when its HTTP request is cancelled.

        Cancelling an asyncio waiter cannot stop a worker thread. The caller
        retains the lifecycle lock, then honors cancellation after cleanup.
        """
        task = asyncio.create_task(asyncio.to_thread(function, *args))
        self._native_task = task
        try:
            while True:
                try:
                    return await asyncio.shield(task)
                except asyncio.CancelledError:
                    cancelled[0] = True
                    if task.done():
                        return task.result()
        finally:
            self._native_task = None

    def _ensure_watchdog(self, *, retry=False):
        if retry:
            self._last_poll = time.monotonic() - LEASE_SECONDS
        if self._watchdog is None or self._watchdog.done():
            self._watchdog = asyncio.create_task(self._expire(), name="studio-webcam-lease")

    def _receive(self, frame):
        # Each joint is [x, y, z, confidence, in_image]. in_image is 1 only when the
        # tracker saw the joint inside the webcam picture; the Studio drives a limb
        # only when both of its ends are seen.
        in_image = getattr(frame, "joints_in_image", None) or {}
        joints = {}
        for name, pose in frame.joint_poses.items():
            point = pose.position.tolist()
            if all(math.isfinite(value) for value in (*point, pose.confidence)):
                joints[name] = [*point, float(pose.confidence), 1 if in_image.get(name) else 0]
        blendshapes = {
            name: float(weight) for name, weight in frame.blendshapes.items()
            if math.isfinite(weight)
        }
        with self._frame_lock:
            self._received = time.monotonic()
            self._frame = {"sequence": frame.frame_index, "joints": joints, "face": blendshapes}

    async def start(self, owner, camera_index):
        async with self._lock:
            if self._capture is not None:
                raise HTTPException(409, "Stop the active Studio webcam session first.")
            if self._scene_data_active is not None and self._scene_data_active():
                raise HTTPException(409, "Stop the active scene-data take before starting Studio webcam performance. "
                                         "Webcam body and face motion can be captured by local Program video, but is not yet replayable scene data.")
            self._frame = None
            cancelled = [False]
            failure = None
            try:
                self._capture = await self._run_native(self._create_capture, camera_index, cancelled=cancelled)
                if not cancelled[0]:
                    self._capture.add_frame_callback(self._receive)
                    await self._run_native(self._capture.start, cancelled=cancelled)
            except (Exception, asyncio.CancelledError) as exc:
                failure = exc
            if failure is not None or cancelled[0]:
                try:
                    await self._close(cancelled=cancelled)
                except HTTPException as exc:
                    if cancelled[0]:
                        raise asyncio.CancelledError() from exc
                    raise HTTPException(503, "Webcam initialization failed and its native cleanup is still pending. "
                                             "The host will retry stopping it; scene-data recording remains unavailable.") from exc
                if cancelled[0]:
                    raise asyncio.CancelledError()
                if isinstance(failure, (ImportError, AttributeError)):
                    raise HTTPException(503, "Install the Studio webcam tracking dependencies on the PubCast computer.") from failure
                logger.error("Studio webcam initialization failed",
                             exc_info=(type(failure), failure, failure.__traceback__))
                raise HTTPException(503, "The webcam tracker could not initialize.") from failure
            self._owner = owner
            self._session = secrets.token_urlsafe(24)
            self._last_poll = time.monotonic()
            self._ensure_watchdog()
            return {"session": self._session}

    def _authorize(self, owner, session):
        if self._capture is None or self._owner != owner or self._session != session:
            raise HTTPException(404, "Studio webcam session is closed.")

    async def latest(self, owner, session):
        async with self._lock:
            self._authorize(owner, session)
            self._last_poll = time.monotonic()
            if not self._capture.is_running:
                await self._close()
                raise HTTPException(503, "The PubCast computer could not read that webcam.")
            with self._frame_lock:
                frame = self._frame if self._last_poll - self._received < 0.8 else None
            return {"frame": frame}

    async def stop(self, owner, session):
        async with self._lock:
            self._authorize(owner, session)
            await self._close()

    async def close(self):
        async with self._lock:
            await self._close()

    async def _close(self, *, cancelled=None):
        owns_cancellation = cancelled is None
        cancelled = [False] if cancelled is None else cancelled
        try:
            if self._capture is not None:
                await self._run_native(self._capture.stop, cancelled=cancelled)
                if self._capture.is_running:
                    raise RuntimeError("Native webcam capture is still running after stop")
        except (Exception, asyncio.CancelledError) as exc:
            # An unconfirmed stop must keep both its capture handle and the
            # scene-data exclusion. A start failure may have no received session
            # token, so the existing lease owner also retries cleanup itself.
            self._ensure_watchdog(retry=True)
            logger.error("Studio webcam stop is unconfirmed; capture retained for retry",
                         exc_info=(type(exc), exc, exc.__traceback__))
            if owns_cancellation and cancelled[0]:
                raise asyncio.CancelledError() from exc
            raise HTTPException(503, "The webcam could not be confirmed stopped. Retry stopping it; "
                                     "the host also retries automatically and keeps scene-data recording blocked.") from exc
        if self._watchdog is not None and self._watchdog is not asyncio.current_task():
            self._watchdog.cancel()
        self._watchdog = None
        self._capture = self._owner = self._session = None
        with self._frame_lock:
            self._frame = None
        if owns_cancellation and cancelled[0]:
            raise asyncio.CancelledError()

    async def _expire(self):
        while True:
            await asyncio.sleep(1)
            async with self._lock:
                if time.monotonic() - self._last_poll >= LEASE_SECONDS:
                    try:
                        await self._close()
                    except HTTPException:
                        continue
                    return


def create_studio_webcam_router():
    router = APIRouter(prefix="/api/performance/studio-webcam", tags=["Studio webcam"])

    def owner(identity):
        if not identity["authenticated"] or identity["role"] not in {"mod", "admin", "owner"}:
            raise HTTPException(403, "Sign in as a Studio operator to use the host webcam.")
        return identity["user_id"]

    @router.post("")
    async def start(body: WebcamRequest, request: Request, identity=Depends(require_role("mod"))):
        return await request.app.state.studio_webcam.start(owner(identity), body.camera_index)

    @router.get("/{session}")
    async def latest(session: str, request: Request, identity=Depends(require_role("mod"))):
        return await request.app.state.studio_webcam.latest(owner(identity), session)

    @router.delete("/{session}")
    async def stop(session: str, request: Request, identity=Depends(require_role("mod"))):
        await request.app.state.studio_webcam.stop(owner(identity), session)
        return {"ok": True}

    return router
