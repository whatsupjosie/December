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

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from modules.route_security import require_role
from modules.media_intake import (
    accepted_formats_manifest,
    classify_filename,
    destination_for_upload,
    save_upload_file,
)


def _resolve_base_dir(recording: Optional[Any], base_dir: Optional[Path]) -> Path:
    if base_dir is not None:
        return Path(base_dir)
    if recording is not None and hasattr(recording, "base_dir"):
        return Path(recording.base_dir)
    # The configured data folder (PUBCAST_DATA_DIR), not whatever folder the program was started from. Before this,
    # uploads landed in ./data/media_intake next to the code even when the data folder was set elsewhere.
    from modules.appconfig import settings
    return Path(settings.data_dir)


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
        file: UploadFile = File(...),
        identity: Dict[str, Any] = Depends(require_role("mod")),
    ) -> Dict[str, Any]:
        """Accept one practical media/code asset and store it by classified kind (staff only).

        Before 2026-12-06 this had no sign-in check, so anyone could write files of up to 256 MB, code
        included, into the host's data folder.
        """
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

        root = _resolve_base_dir(recording, base_dir)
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

    return router


__all__ = ["create_media_intake_router"]
