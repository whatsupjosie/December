from __future__ import annotations
import base64
import binascii
import hashlib
from fastapi import APIRouter, Body, Depends, HTTPException, Response
from .auth import role_gte
from .native_voxel_stage import list_sets
from .route_security import require_role
from .rust_stage import StageError

def _require_voxel_operator(identity: dict) -> None:
    if not identity.get("authenticated"):
        raise HTTPException(401, "Sign in to control the native voxel set")
    if not role_gte(identity.get("role", "guest"), "mod"):
        raise HTTPException(403, "Moderator role required for native voxel control")


def create_rust_camera_router(runtime, recorder=None, stage=None):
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
        headers = {
            "Cache-Control":"no-store",
            "X-PubCast-Frame-Path":"native-rust-gpu-readback",
            "X-PubCast-Camera-Id":str(native.get("camera_id") or ""),
            "X-PubCast-Camera-Revision":str(native.get("camera_revision") or ""),
            "X-PubCast-Frame-Sha256":digest,
        }
        if native.get("stage"):
            headers["X-PubCast-Native-Stage"] = native["stage"]
        if native.get("voxel"):
            headers["X-PubCast-Voxel-Revision"] = native["voxel"]["revision"]
        return Response(payload, media_type="image/png", headers=headers)
    if recorder is not None:
        @r.get("/recording")
        async def recording_status(identity=Depends(require_role("crew"))):
            return recorder.status()
        @r.post("/recording/start")
        async def recording_start(fps: int = 30, host_permission: bool = False,
                                  identity=Depends(require_role("mod"))):
            try:
                return await recorder.start(fps, host_permission=host_permission)
            except ValueError as exc:
                raise HTTPException(status_code=422,detail=str(exc)) from exc
            except (RuntimeError, OSError) as exc:
                raise HTTPException(status_code=503,detail=str(exc)) from exc
        @r.post("/recording/stop")
        async def recording_stop(identity=Depends(require_role("mod"))):
            return await recorder.stop()
    if stage is not None:
        @r.get("/stage/rooms")
        async def stage_rooms(identity=Depends(require_role("crew"))):
            return {"rooms": stage.rooms()}
        @r.get("/stage/voxel-sets")
        def voxel_sets(identity=Depends(require_role("mod"))):
            _require_voxel_operator(identity)
            return {"sets": list_sets(stage.data_dir)}
        @r.get("/stage")
        async def stage_status(identity=Depends(require_role("crew"))):
            return stage.status()
        @r.post("/stage")
        async def stage_set(request: dict = Body(...), identity=Depends(require_role("mod"))):
            if request.get("voxel_asset") is not None or runtime.voxel_control_required():
                _require_voxel_operator(identity)
            owner = str(identity.get("user_id") or identity.get("sub") or "local").strip() or "local"
            try:
                return await stage.set(request, owner)
            except StageError as exc:
                raise HTTPException(status_code=422,detail=str(exc)) from exc
            except (RuntimeError, OSError) as exc:
                raise HTTPException(status_code=503,detail=str(exc)) from exc
        @r.delete("/stage")
        async def stage_clear(identity=Depends(require_role("mod"))):
            if runtime.voxel_control_required():
                _require_voxel_operator(identity)
            try:
                return await stage.clear()
            except StageError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            except (RuntimeError, OSError) as exc:
                raise HTTPException(status_code=503,detail=str(exc)) from exc
    return r
