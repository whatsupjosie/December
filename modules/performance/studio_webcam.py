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
    def __init__(self, create_capture=open_capture):
        self._create_capture = create_capture
        self._lock = asyncio.Lock()
        self._capture = None
        self._owner = None
        self._session = None
        self._watchdog = None
        self._last_poll = 0.0
        self._frame_lock = threading.Lock()
        self._received = 0.0
        self._frame = None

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
            self._frame = None
            capture = None
            try:
                capture = await asyncio.to_thread(self._create_capture, camera_index)
                capture.add_frame_callback(self._receive)
                await asyncio.to_thread(capture.start)
            except (ImportError, AttributeError):
                raise HTTPException(503, "Install the Studio webcam tracking dependencies on the PubCast computer.")
            except Exception:
                if capture is not None:
                    await asyncio.to_thread(capture.stop)
                logger.exception("Studio webcam initialization failed")
                raise HTTPException(503, "The webcam tracker could not initialize.")
            self._capture = capture
            self._owner = owner
            self._session = secrets.token_urlsafe(24)
            self._last_poll = time.monotonic()
            self._watchdog = asyncio.create_task(self._expire())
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

    async def _close(self):
        if self._watchdog is not None and self._watchdog is not asyncio.current_task():
            self._watchdog.cancel()
        self._watchdog = None
        try:
            if self._capture is not None:
                await asyncio.to_thread(self._capture.stop)
        finally:
            self._capture = self._owner = self._session = None
            with self._frame_lock:
                self._frame = None

    async def _expire(self):
        while True:
            await asyncio.sleep(1)
            async with self._lock:
                if time.monotonic() - self._last_poll >= LEASE_SECONDS:
                    await self._close()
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
