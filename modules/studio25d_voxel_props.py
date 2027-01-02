"""Place an approved PubWorld voxel asset on a 2.5D production set."""
import hashlib
import json
import time
from threading import Lock
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi import Path as PathParameter
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .persistence import read_json, write_json
from .pubworld_blocks import Prop, get_prop, list_props, save_prop
from .route_security import require_role
from .visual_patch_refit import Refit, refit
from .visual_patch_voxel_adapter import PatchGeometryError, needs_remeasurement, patch_voxel_size

Package = Annotated[str, PathParameter(pattern=r"^[a-z][a-z0-9_]{1,39}$")]
PROP_ID = r"^prp_[a-f0-9]{10}$"
MAX_BLOCKS = 2048


class Placement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prop_id: str = Field(pattern=PROP_ID)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    size: float = Field(ge=0.02, le=0.5)
    angle: float = Field(ge=-180, le=180)
    attach_on_contact: StrictBool = False
    grip: Literal["left_hand", "right_hand"] | None = None


class PlacementChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    placement: Placement | None
    retire_previous: str | None = Field(default=None, pattern=PROP_ID)


class RetirementChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    retired: StrictBool
    expected_updated_at: float = Field(allow_inf_nan=False)


def _requires_remeasurement(prop: Prop) -> bool:
    return not prop.measured_mesh_approved and needs_remeasurement(prop.variants)


def _validate_production_prop(prop: Prop) -> float:
    if prop.retired_at is not None:
        raise HTTPException(409, "Restore this patch before exporting or placing it")
    if not prop.visual_patch_approved:
        raise HTTPException(422, "Select an approved Visual Patch Kit prop")
    if _requires_remeasurement(prop):
        raise HTTPException(422, "Remeasure this finer adaptive preview before mesh export or production placement")
    if not 0 < len(prop.blocks) <= MAX_BLOCKS:
        raise HTTPException(422, f"A production prop must have 1 to {MAX_BLOCKS} voxels")
    if any("variant_id" in variant and not isinstance(variant["variant_id"], str) for variant in prop.variants):
        raise HTTPException(422, "The approved voxel prop has an invalid overlay identity")
    if prop.measured_mesh_approved and len({(block.x, block.y, block.z) for block in prop.blocks}) != len(prop.blocks):
        raise HTTPException(422, "The approved voxel prop contains duplicate cells")
    overlay = next((variant for variant in prop.variants
                    if variant.get("variant_id") in {"live_overlay", "adaptive_overlay"}), {})
    try:
        return patch_voxel_size(overlay)
    except PatchGeometryError as exc:
        raise HTTPException(422, str(exc)) from exc


def _attachment(prop: Prop) -> dict:
    overlay = next((v for v in prop.variants if v.get("variant_id") == "adaptive_overlay"), {})
    performer = overlay.get("performer_id")
    if overlay.get("temporary") is True and isinstance(performer, str) and 1 <= len(performer) <= 80:
        refit_details = overlay.get("refit")
        height = overlay.get("contact_surface_height_m", 0)
        if isinstance(refit_details, dict):
            height = refit_details.get("attachment_height_m", height)
        if not isinstance(height, (int, float)) or isinstance(height, bool) or not 0 <= height <= 8:
            height = 0
        quality = overlay.get("quality_assurance")
        seat = isinstance(quality, dict) and quality.get("kind") == "seat_build_up"
        return {"attachment_performer_id": performer, "attachment_height_m": float(height),
                **({"attachment_pose": "seat"} if seat else {})}
    return {}


def _grip_target(prop: Prop) -> dict:
    for variant in prop.variants:
        performer = variant.get("performer_id")
        if (variant.get("variant_id") == "live_overlay" and variant.get("temporary") is True
                and isinstance(performer, str) and 1 <= len(performer.strip()) <= 80):
            return {"grip_performer_id": performer}
    return {}


def _geometry(prop: Prop, placement: Placement) -> dict:
    _validate_production_prop(prop)
    attachment = _attachment(prop) if placement.attach_on_contact else {}
    if placement.grip:
        target = _grip_target(prop)
        if not placement.attach_on_contact or not target or attachment:
            raise HTTPException(422, "Select an approved performer overlay and enable contact for hand attachment.")
        attachment = {"attachment_performer_id": target["grip_performer_id"],
                      "attachment_pose": placement.grip, "attachment_height_m": 0}
    if placement.attach_on_contact and not attachment:
        raise HTTPException(422, "Choose an adaptive fit or select a hand for a temporary performer overlay.")
    blocks = [{"x": block.x, "y": block.y, "z": block.z, "color": block.color} for block in prop.blocks]
    geometry_digest = hashlib.sha256(json.dumps(blocks, separators=(",", ":")).encode()).hexdigest()
    return {
        **placement.model_dump(exclude_none=True),
        "label": prop.label,
        **attachment,
        "blocks": blocks,
        "block_count": len(blocks),
        "geometry_sha256": geometry_digest,
    }


def create_voxel_placement_router(data_dir: Path) -> APIRouter:
    router = APIRouter(prefix="/api/studio25d/voxel-props", tags=["2.5D Voxel Props"])

    placement_lock = Lock()

    def placement_path(package: str) -> Path:
        return data_dir / "studio25d" / "voxel_placements" / f"{package}.json"

    def resolve(placement: Placement) -> dict:
        try:
            prop = get_prop(data_dir, placement.prop_id)
        except FileNotFoundError as exc:
            raise HTTPException(422, "The placed voxel prop is missing. Choose another prop or clear the placement.") from exc
        return _geometry(prop, placement)

    @router.get("/assets")
    def assets(identity: dict = Depends(require_role("mod"))):
        ready = []
        for prop in list_props(data_dir):
            try:
                _validate_production_prop(prop)
            except HTTPException:
                continue
            ready.append({"prop_id": prop.prop_id, "label": prop.label, **_attachment(prop), **_grip_target(prop)})
        return {"props": ready}

    @router.post("/assets/{prop_id}/refit")
    def refit_patch(prop_id: Annotated[str, PathParameter(pattern=PROP_ID)], body: Refit,
                    identity: dict = Depends(require_role("mod"))):
        with placement_lock:
            try:
                source = get_prop(data_dir, prop_id)
            except FileNotFoundError as exc:
                raise HTTPException(404, "Preview not found") from exc
            return refit(data_dir, source, body, identity["user_id"], MAX_BLOCKS)

    @router.post("/assets/{prop_id}/retirement")
    def retire(prop_id: Annotated[str, PathParameter(pattern=PROP_ID)], body: RetirementChange,
               identity: dict = Depends(require_role("mod"))):
        with placement_lock:
            try:
                prop = get_prop(data_dir, prop_id)
            except FileNotFoundError as exc:
                raise HTTPException(404, "Patch not found") from exc
            if not prop.visual_patch_approved:
                raise HTTPException(422, "Select an approved Visual Patch Kit prop")
            if (prop.retired_at is not None) == body.retired:
                return {"prop": prop}
            if body.expected_updated_at != prop.updated_at:
                raise HTTPException(409, "Patch changed. Reload saved patches before trying again.")
            if body.retired:
                for path in placement_path("studio").parent.glob("*.json"):
                    if (read_json(path).get("placement") or {}).get("prop_id") == prop_id:
                        raise HTTPException(409, f"Clear or replace this prop on {path.stem} first.")
            prop.updated_at = time.time()
            prop.retired_at = prop.updated_at if body.retired else None
            return {"prop": save_prop(data_dir, prop)}

    @router.get("/assets/{prop_id}/glb")
    def download_prop(prop_id: Annotated[str, PathParameter(pattern=PROP_ID)], identity: dict = Depends(require_role("mod"))):
        try:
            prop = get_prop(data_dir, prop_id)
        except FileNotFoundError as exc:
            raise HTTPException(404, "Approved voxel prop not found") from exc
        block_size = _validate_production_prop(prop)
        from .voxel_studio import bake_colored_blocks

        blob = bake_colored_blocks(prop.blocks, prop.label, block_size, exposed_only=prop.measured_mesh_approved)
        return Response(blob, media_type="model/gltf-binary",
                        headers={"Content-Disposition": f'attachment; filename="{prop_id}.glb"'})

    @router.get("/{package}")
    def read_placement(package: Package, identity: dict = Depends(require_role("mod"))):
        row = read_json(placement_path(package))
        placement = Placement.model_validate(row["placement"]) if row.get("placement") else None
        return {"placement": resolve(placement) if placement else None}

    @router.put("/{package}")
    def save_placement(package: Package, body: PlacementChange, identity: dict = Depends(require_role("mod"))):
        with placement_lock:
            geometry = resolve(body.placement) if body.placement else None
            previous = None
            if body.retire_previous:
                old = read_json(placement_path(package)).get("placement") or {}
                if old.get("prop_id") != body.retire_previous or not old.get("attach_on_contact"):
                    raise HTTPException(409, "Attachment changed. Refresh this set first.")
                if body.placement and body.placement.prop_id == body.retire_previous:
                    raise HTTPException(422, "Replace or clear this attachment before retiring it.")
                try:
                    previous = get_prop(data_dir, body.retire_previous)
                except FileNotFoundError as exc:
                    raise HTTPException(409, "The previous asset was removed. Refresh this set.") from exc
                if not previous.visual_patch_approved or not (_attachment(previous) or _grip_target(previous)):
                    raise HTTPException(422, "Only temporary performer attachments can retire on replacement.")
                for path in placement_path(package).parent.glob("*.json"):
                    if path != placement_path(package) and (read_json(path).get("placement") or {}).get("prop_id") == previous.prop_id:
                        previous = None
                        break
            write_json(placement_path(package), body.model_dump(exclude={"retire_previous"}))
            result = {"placement": geometry}
            if body.retire_previous:
                result["retirement"] = "Kept the attachment because another set uses it."
            if previous:
                previous.retired_at = previous.updated_at = time.time()
                try:
                    save_prop(data_dir, previous)
                    result["retired"] = True
                    result["retirement"] = "Retired the previous attachment. Restore it in Saved patches."
                except OSError:
                    result["retirement"] = "Placement saved. Retirement failed. Retry in Saved patches."
            return result

    return router
