"""Resolve existing production-approved PubBlock assets for the native stage."""
from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path

from .persistence import write_json
from .pubworld_blocks import Prop
from .voxel_set_contract import normalize_voxel_set

logger = logging.getLogger(__name__)
MAX_CELLS = 12_000
MAX_SOURCE_BYTES = 2_000_000


def _directory(data_dir: Path) -> Path:
    return data_dir / "pubworld" / "voxel_sets"


def load_set(data_dir: Path, asset_id: str) -> tuple[dict, dict]:
    """Return the immutable wire geometry and its receipt identity from the same read."""
    if not isinstance(asset_id, str) or not re.fullmatch(r"[\w-]{1,96}", asset_id):
        raise ValueError("Choose a saved voxel set by its asset ID")
    directory = _directory(data_dir).resolve()
    path = (directory / f"{asset_id}.json").resolve()
    if path.parent != directory or not path.is_file():
        raise ValueError(f"Saved voxel set {asset_id!r} could not be found")
    with path.open("rb") as source:
        raw = source.read(MAX_SOURCE_BYTES + 1)
    return _decode_set(raw, asset_id)


def _decode_set(raw: bytes, asset_id: str) -> tuple[dict, dict]:
    if len(raw) > MAX_SOURCE_BYTES:
        raise ValueError(f"Voxel set {asset_id!r} exceeds the native stage asset size limit")
    payload = json.loads(raw)
    if not isinstance(payload, dict) or payload.get("asset_id") != asset_id:
        raise ValueError("Saved voxel asset ID does not match its file")
    safety = payload.get("safety")
    if (not isinstance(safety, dict) or safety.get("approved_by_user") is not True
            or safety.get("sandbox_only") is not False):
        raise ValueError(f"Voxel set {asset_id!r} requires production approval")
    asset = normalize_voxel_set(payload)
    if asset.get("draft"):
        raise ValueError(f"Voxel set {asset_id!r} is a draft")
    origin = asset["origin"]
    cells = []
    for block in asset["blocks"]:
        metadata = block["metadata"]
        if metadata.get("guide_only") is True or metadata.get("visible_to_program") is False:
            continue
        if metadata.get("image_id"):
            raise ValueError(f"Voxel set {asset_id!r} includes an image-backed surface unsupported by the native renderer")
        color = block["color"]
        if not re.fullmatch(r"#[a-fA-F0-9]{6}", color):
            raise ValueError(f"Voxel set {asset_id!r} has a block without a six-digit RGB color")
        coord = [block[axis] - origin[axis] for axis in "xyz"]
        if any(abs(axis) > 16_384 for axis in coord):
            raise ValueError(f"Voxel set {asset_id!r} exceeds the native stage coordinate limit")
        cells.append([*coord, *bytes.fromhex(color[1:])])
    if not 1 <= len(cells) <= MAX_CELLS:
        raise ValueError(f"A native set needs 1 to {MAX_CELLS:,} visible blocks")
    geometry = json.dumps({"asset_id": asset_id, "source_sha256": hashlib.sha256(raw).hexdigest(),
                           "subdivision": asset["measurement"]["subdivision"], "cells": cells},
                          separators=(",", ":"), ensure_ascii=False)
    receipt = {"asset_id": asset_id, "revision": hashlib.sha256(geometry.encode()).hexdigest(),
               "block_count": len(cells)}
    return {"geometry": geometry, "revision": receipt["revision"]}, {**receipt, "name": asset["name"]}


def builder_candidate(prop: Prop, actor: str) -> tuple[dict, dict, list]:
    """Prepare the exact solids and provenance an owner can approve for Program."""
    if not 1 <= len(prop.blocks) <= MAX_CELLS:
        raise ValueError(f"A native set needs 1 to {MAX_CELLS:,} blocks")
    if prop.retired_at is not None or prop.visual_patch_approved or prop.measured_mesh_approved:
        raise ValueError("This prop cannot be published through Scene Builder")
    if prop.links or prop.variants or prop.active_variant or prop.tracker_ids:
        raise ValueError("Native Builder sets must have fixed geometry without links, variants or trackers")
    if any(block.kind != "cube" or block.texture or block.uv_scale for block in prop.blocks):
        raise ValueError("Native Builder sets require solid, untextured cubes")

    source = prop.model_dump_json().encode("utf-8")
    source_digest = hashlib.sha256(source).hexdigest()
    asset_id = f"builder-{prop.prop_id}-{source_digest[:24]}"
    payload = normalize_voxel_set({
        "asset_id": asset_id,
        "name": prop.label,
        "origin": dict.fromkeys("xyz", 0),
        "blocks": [block.model_dump() for block in prop.blocks],
        "safety": {"approved_by_user": True, "sandbox_only": False},
    })
    payload["builder_approval"] = {"prop_id": prop.prop_id, "prop_sha256": source_digest, "approved_by": actor}
    raw = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    wire, info = _decode_set(raw, asset_id)
    return payload, info, json.loads(wire["geometry"])["cells"]


def publish_builder_set(data_dir: Path, candidate: dict, expected: dict) -> dict:
    """Publish once, preserving an existing copy and any subsequent revocation."""
    asset_id = expected["asset_id"]
    try:
        write_json(_directory(data_dir) / f"{asset_id}.json", candidate, overwrite=False)
    except FileExistsError:
        pass
    _, info = load_set(data_dir, asset_id)
    if info != expected:
        raise ValueError("This approved asset already exists with different content")
    return info


def list_sets(data_dir: Path) -> list[dict]:
    options = []
    for path in sorted(_directory(data_dir).glob("*.json")):
        try:
            _, info = load_set(data_dir, path.stem)
        except (ValueError, OSError, OverflowError) as exc:
            logger.debug("Voxel set %s is unavailable to the native stage: %s", path.name, exc)
            continue
        options.append(info)
    return options
