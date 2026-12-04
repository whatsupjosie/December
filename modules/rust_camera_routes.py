from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from .route_security import require_role

def create_rust_camera_router(runtime):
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
    return r
