"""
modules/media_intake_routes.py — upload endpoints for PubCast media intake.

Mounted through production_routes so the current app can accept practical studio
assets without main.py surgery.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile

from modules.route_security import require_role
from modules.clip_check_routes import add_clip_check_routes

from modules.route_security import require_role
from modules.media_intake import (
    accepted_formats_manifest,
    classify_filename,
    destination_for_upload,
    save_upload_file,
)


def _resolve_base_dir(recording: Optional[Any], base_dir: Optional[Path], app_state: Optional[Any] = None) -> Path:
    if base_dir is not None:
        return Path(base_dir)
    if recording is not None and hasattr(recording, "base_dir"):
        return Path(recording.base_dir)
    # The host's own data folder (main.py sets app.state.data_dir from --data-dir), not ./data of
    # whatever folder the host was started from.
    state_dir = getattr(app_state, "data_dir", None) if app_state is not None else None
    if state_dir:
        return Path(state_dir)
    return Path("data")


def create_media_intake_router(
    *,
    recording: Optional[Any] = None,
    base_dir: Optional[Path] = None,
) -> APIRouter:
    router = APIRouter(prefix="/api/media", tags=["Media Intake"])

    @router.get("/intake/formats")
    async def media_intake_formats() -> Dict[str, Any]:
        """Return the file extensions PubCast will accept into media intake."""
        return accepted_formats_manifest()

    @router.post("/intake")
    async def media_intake_upload(
        request: Request,
        file: UploadFile = File(...),
        identity: Dict[str, Any] = Depends(require_role("crew")),
    ) -> Dict[str, Any]:
        """Accept one practical media/code asset and store it by classified kind."""
        original_name = file.filename or "upload"
        fmt = classify_filename(original_name)
        if fmt is None:
            raise HTTPException(
                status_code=415,
                detail={
                    "error": "unsupported_file_type",
                    "filename": original_name,
                    "accepted_extensions": accepted_formats_manifest()["accepted_extensions"],
                },
            )

        root = _resolve_base_dir(recording, base_dir, request.app.state)
        destination = destination_for_upload(root, original_name, fmt)
        size_bytes = await save_upload_file(file, destination)

        manifest = {
            "status": "ok",
            "filename": original_name,
            "stored_name": destination.name,
            "kind": fmt.kind,
            "extension": fmt.extension,
            "label": fmt.label,
            "notes": fmt.notes,
            "size_bytes": size_bytes,
            "stored_path": destination.as_posix(),
            "received_at": time.time(),
            "content_type": file.content_type,
        }
        manifest_path = destination.with_suffix(destination.suffix + ".pubcast.json")
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        manifest["manifest_path"] = manifest_path.as_posix()
        return manifest

    add_clip_check_routes(router, lambda request: _resolve_base_dir(recording, base_dir, request.app.state))
    return router


__all__ = ["create_media_intake_router"]
