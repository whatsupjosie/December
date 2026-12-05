from __future__ import annotations
import base64
import binascii
import hashlib
from fastapi import APIRouter, Depends, HTTPException, Response
from .route_security import require_role

def create_rust_camera_router(runtime, recorder=None):
    r=APIRouter(prefix="/api/camera/rust-control",tags=["Rust Camera Control"])
    @r.get("/status")
    async def status(identity=Depends(require_role("crew"))):
        return runtime.status()
    @r.get("/snapshot")
    async def snapshot(identity=Depends(require_role("crew"))):
        try:
            return await runtime.snapshot()
        except RuntimeError as exc:
            raise HTTPException(status_code=503,detail=str(exc)) from exc
    @r.get("/frame")
    async def frame(identity=Depends(require_role("crew"))):
        """Return only a verified GPU-read PNG for the Studio confidence monitor."""
        try:
            result=await runtime.snapshot()
        except RuntimeError as exc:
            raise HTTPException(status_code=503,detail=str(exc)) from exc
        native=result.get("frame") if isinstance(result,dict) else None
        if not (result.get("stage") == 3 and result.get("frame_path_proven") is True and isinstance(native,dict)):
            raise HTTPException(status_code=503,detail="native frame readback is not proven")
        if native.get("mime") != "image/png":
            raise HTTPException(status_code=502,detail="native renderer returned an unsupported frame format")
        try:
            payload=base64.b64decode(native.get("base64", ""),validate=True)
        except (binascii.Error,ValueError,TypeError) as exc:
            raise HTTPException(status_code=502,detail="native renderer returned invalid frame bytes") from exc
        if not payload or len(payload)>1_000_000 or not payload.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(status_code=502,detail="native renderer returned an invalid PNG")
        digest=hashlib.sha256(payload).hexdigest()
        if native.get("sha256") != digest:
            raise HTTPException(status_code=502,detail="native frame checksum mismatch")
        return Response(payload,media_type="image/png",headers={
            "Cache-Control":"no-store",
            "X-PubCast-Frame-Path":"native-rust-gpu-readback",
            "X-PubCast-Camera-Id":str(native.get("camera_id") or ""),
            "X-PubCast-Camera-Revision":str(native.get("camera_revision") or ""),
            "X-PubCast-Frame-Sha256":digest,
        })
    if recorder is not None:
        @r.get("/recording")
        async def recording_status(identity=Depends(require_role("crew"))):
            return recorder.status()
        @r.post("/recording/start")
        async def recording_start(fps: int = 30, identity=Depends(require_role("mod"))):
            try:
                return await recorder.start(fps)
            except ValueError as exc:
                raise HTTPException(status_code=422,detail=str(exc)) from exc
            except (RuntimeError, OSError) as exc:
                raise HTTPException(status_code=503,detail=str(exc)) from exc
        @r.post("/recording/stop")
        async def recording_stop(identity=Depends(require_role("mod"))):
            return await recorder.stop()
    return r
