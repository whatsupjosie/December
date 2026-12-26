"""Place an approved PubWorld voxel asset on a 2.5D production set."""
import hashlib
import json
import math
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi import Path as PathParameter
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from .persistence import read_json, write_json
from .pubworld_blocks import Prop, get_prop, list_props
from .route_security import require_role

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


class PlacementChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    placement: Placement | None


def _requires_remeasurement(prop: Prop) -> bool:
    """Do not promote a planned finer repair before its donor quality gate."""
    for variant in prop.variants:
        if variant.get("variant_id") != "adaptive_overlay":
            continue
        for key in ("quality_assurance", "repair_effort"):
            policy = variant.get(key)
            if isinstance(policy, dict) and policy.get("requires_remeasure_before_bake") is True:
                return True
    return False


def _validate_production_prop(prop: Prop) -> None:
    if not prop.visual_patch_approved:
        raise HTTPException(422, "Select an approved Visual Patch Kit prop")
    if _requires_remeasurement(prop):
        raise HTTPException(422, "Remeasure this finer adaptive preview before mesh export or production placement")
    if not 0 < len(prop.blocks) <= MAX_BLOCKS:
        raise HTTPException(422, f"A production prop must have 1 to {MAX_BLOCKS} voxels")



def _geometry(prop: Prop, placement: Placement) -> dict:
    _validate_production_prop(prop)
    blocks = [{"x": block.x, "y": block.y, "z": block.z, "color": block.color} for block in prop.blocks]
    geometry_digest = hashlib.sha256(json.dumps(blocks, separators=(",", ":")).encode()).hexdigest()
    return {
        **placement.model_dump(),
        "label": prop.label,
        "blocks": blocks,
        "block_count": len(blocks),
        "geometry_sha256": geometry_digest,
    }


def create_voxel_placement_router(data_dir: Path) -> APIRouter:
    router = APIRouter(prefix="/api/studio25d/voxel-props", tags=["2.5D Voxel Props"])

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
        return {"props": [
            {"prop_id": prop.prop_id, "label": prop.label}
            for prop in list_props(data_dir)
            if prop.visual_patch_approved and not _requires_remeasurement(prop) and 0 < len(prop.blocks) <= MAX_BLOCKS
        ]}

    @router.get("/assets/{prop_id}/glb")
    def download_prop(prop_id: Annotated[str, PathParameter(pattern=PROP_ID)], identity: dict = Depends(require_role("mod"))):
        try:
            prop = get_prop(data_dir, prop_id)
        except FileNotFoundError as exc:
            raise HTTPException(404, "Approved voxel prop not found") from exc
        _validate_production_prop(prop)
        from .voxel_studio import bake_colored_blocks

        overlay = next((variant for variant in prop.variants
                        if variant.get("variant_id") in {"live_overlay", "adaptive_overlay"}), {})
        value = overlay.get("voxel_size", 0.035)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 < value <= 8:
            raise HTTPException(422, "The approved voxel prop has an invalid block size")
        blob = bake_colored_blocks(prop.blocks, prop.label, value)
        return Response(blob, media_type="model/gltf-binary",
                        headers={"Content-Disposition": f'attachment; filename="{prop_id}.glb"'})

    @router.get("/{package}")
    def read_placement(package: Package, identity: dict = Depends(require_role("mod"))):
        row = read_json(placement_path(package))
        placement = Placement.model_validate(row["placement"]) if row.get("placement") else None
        return {"placement": resolve(placement) if placement else None}

    @router.put("/{package}")
    def save_placement(package: Package, body: PlacementChange, identity: dict = Depends(require_role("mod"))):
        geometry = resolve(body.placement) if body.placement else None
        write_json(placement_path(package), body.model_dump())
        return {"placement": geometry}

    return router
