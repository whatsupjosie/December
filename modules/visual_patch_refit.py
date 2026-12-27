"""Derive a separate live-resolution patch from a saved finer preview."""
import hashlib
import json
import time

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .pubworld_blocks import Block, create_prop
from .visual_patch_proposals import Measurement, PropFitRequest, propose_visual_patch
from .visual_patch_voxel_adapter import needs_remeasurement


class Refit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_updated_at: float = Field(allow_inf_nan=False)
    performer_height: Measurement
    prop_height: Measurement
    prop_width: Measurement
    prop_depth: Measurement
    approve_digest: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")


def refit(data_dir, source, body, actor, max_blocks):
    if not source.visual_patch_approved or source.retired_at is not None:
        raise HTTPException(409, "Select an active approved preview")
    if source.updated_at != body.expected_updated_at:
        raise HTTPException(409, "Reload the changed source before measuring again")
    overlays = [v for v in source.variants if v.get("variant_id") == "adaptive_overlay"]
    if len(overlays) != 1 or not needs_remeasurement(overlays):
        raise HTTPException(422, "Select one finer adaptive preview")
    overlay = overlays[0]
    required = {str(zone.get("kind")) for key in ("clearance_zones", "subtractive_cutouts")
                for zone in (overlay.get(key) or []) if isinstance(zone, dict)}
    dimensions = body.model_dump(exclude={"expected_updated_at", "approve_digest"})
    try:
        request = PropFitRequest(
            patch_kind="adaptive_extension", scene_id=source.scene_id,
            performer_id=overlay.get("performer_id"), object_id=overlay.get("object_id"),
            object_type=overlay.get("object_type"), repair_effort="live",
            tail_clearance="tail_clearance" in required,
            wing_clearance=bool(required & {"wing_clearance_l", "wing_clearance_r"}),
            **dimensions,
        )
    except ValidationError as exc:
        raise HTTPException(422, "Saved fit details cannot be reused. Start a new fit.") from exc
    result = propose_visual_patch(request, actor)
    preview = result["preview"]
    if not preview:
        raise HTTPException(422, result["message"])
    preview["blocks"] = [Block(**block).model_dump() for block in preview["blocks"]]
    variant = preview["variants"][0]
    if not required.issubset({z.get("kind") for z in variant["subtractive_cutouts"]}):
        raise HTTPException(422, "This fit would lose a required clearance. Check the measurements.")
    if variant["voxel_budget"].get("dimensions_capped") or not 0 < len(preview["blocks"]) <= max_blocks:
        raise HTTPException(422, "Live resolution cannot represent this fit within the production budget.")
    preview["label"] = ("Live fit · " + source.label)[:64]
    variant["refit"] = {"source_prop_id": source.prop_id, "source_updated_at": source.updated_at}
    # Solver IDs and timestamps are generated anew on each call.
    reviewed = {key: variant[key] for key in ("anchor", "offset", "voxel_size", "refit", "subtractive_cutouts")}
    reviewed.update(measurements_m=dimensions, blocks=preview["blocks"], label=preview["label"])
    digest = hashlib.sha256(json.dumps(reviewed, sort_keys=True, allow_nan=False).encode()).hexdigest()
    if body.approve_digest is None:
        return {"preview": preview, "digest": digest, "message": result["message"]}
    if body.approve_digest != digest:
        raise HTTPException(409, "Fit changed. Preview the new geometry before approving.")
    variant["approval"] = {"state": "approved", "approved_at": time.time()}
    return {"prop": create_prop(data_dir, **preview, visual_patch_approved=True)}
