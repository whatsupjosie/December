"""Resolve existing production-approved PubBlock assets for the native stage."""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field, StrictBool

from .persistence import write_json
from .pubworld_blocks import Prop
from .voxel_set_contract import PUB_BLOCK_METERS, normalize_voxel_set

logger = logging.getLogger(__name__)
MAX_CELLS = 12_000
MAX_SOURCE_BYTES = 2_000_000
MAX_STAGE_COORD = 16_384
Coordinate = Annotated[float, Field(strict=True, allow_inf_nan=False)]


class BuilderPlacement(BaseModel):
    instance_id: str = Field(min_length=1, max_length=128)
    asset_id: str = Field(min_length=1, max_length=128)
    position: tuple[Coordinate, Coordinate, Coordinate] = (0, 0, 0)
    rotation: tuple[Coordinate, Coordinate, Coordinate] = (0, 0, 0)
    scale: tuple[Coordinate, Coordinate, Coordinate] = (1, 1, 1)
    visible: StrictBool = True


class BuilderSceneLayout(BaseModel):
    scene_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=128)
    instances: list[BuilderPlacement] = Field(min_length=1, max_length=1000)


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
        if any(abs(axis) > MAX_STAGE_COORD for axis in coord):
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


def _builder_blocks(prop: Prop) -> tuple[list[dict], str]:
    if not 1 <= len(prop.blocks) <= MAX_CELLS:
        raise ValueError(f"A native set needs 1 to {MAX_CELLS:,} blocks")
    if prop.retired_at is not None or prop.visual_patch_approved or prop.measured_mesh_approved:
        raise ValueError("This prop cannot be published through Scene Builder")
    if prop.links or prop.variants or prop.active_variant or prop.tracker_ids:
        raise ValueError("Native Builder sets must have fixed geometry without links, variants or trackers")
    if any(block.kind != "cube" or block.texture or block.uv_scale for block in prop.blocks):
        raise ValueError("Native Builder sets require solid, untextured cubes")

    source = prop.model_dump_json().encode("utf-8")
    return [block.model_dump() for block in prop.blocks], hashlib.sha256(source).hexdigest()


def _builder_asset(asset_id: str, name: str, blocks: list[dict], provenance: dict) -> tuple[dict, dict, list]:
    payload = normalize_voxel_set({
        "asset_id": asset_id,
        "name": name,
        "origin": dict.fromkeys("xyz", 0),
        "blocks": blocks,
        "safety": {"approved_by_user": True, "sandbox_only": False},
    })
    payload["builder_approval"] = provenance
    raw = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    wire, info = _decode_set(raw, asset_id)
    return payload, info, json.loads(wire["geometry"])["cells"]


def builder_candidate(prop: Prop, actor: str) -> tuple[dict, dict, list]:
    """Prepare the exact solids and provenance an owner can approve for Program."""
    blocks, digest = _builder_blocks(prop)
    return _builder_asset(f"builder-{prop.prop_id}-{digest[:24]}", prop.label, blocks,
                          {"prop_id": prop.prop_id, "prop_sha256": digest, "approved_by": actor})


def _placement_origin(position: tuple[float, float, float]) -> tuple[int, int, int]:
    if any(not math.isfinite(meters) or abs(meters) > MAX_STAGE_COORD * PUB_BLOCK_METERS for meters in position):
        raise ValueError("A scene placement is outside the native stage coordinate limit")
    origin = tuple(round(meters / PUB_BLOCK_METERS) for meters in position)
    if any(not math.isclose(meters, cells * PUB_BLOCK_METERS, rel_tol=0, abs_tol=1e-7)
           for meters, cells in zip(position, origin)):
        raise ValueError("Place each visible prop on the ten-inch PubBlock grid")
    return origin


def builder_scene_candidate(scene: BuilderSceneLayout, actor: str,
                            read_prop: Callable[[str], Prop]) -> tuple[dict, dict, list]:
    """Compose fixed scene geometry using persisted props and authored placements."""
    if len({item.instance_id for item in scene.instances}) != len(scene.instances):
        raise ValueError("Each scene instance needs a unique ID")
    sources = {}
    coordinates = set()
    blocks = []
    for item in scene.instances:
        if not item.visible:
            continue
        match = re.fullmatch(r"voxel_set_(prp_[a-f0-9]{10})", item.asset_id)
        if match is None:
            raise ValueError(f"Visible instance {item.instance_id!r} needs a saved Builder voxel prop")
        prop_id = match[1]
        if prop_id not in sources:
            sources[prop_id] = _builder_blocks(read_prop(prop_id))
        source_blocks, _ = sources[prop_id]
        if len(blocks) + len(source_blocks) > MAX_CELLS:
            raise ValueError(f"A native set needs 1 to {MAX_CELLS:,} visible blocks")
        pitch, yaw, roll = item.rotation
        if (pitch != 0 or roll != 0 or not math.isfinite(yaw) or yaw % 90 != 0
                or item.scale != (1, 1, 1)):
            raise ValueError("Use quarter turns around Y at original scale for visible native props")
        dx, dy, dz = _placement_origin(item.position)
        turns = int((yaw % 360) / 90)
        for block in source_blocks:
            x, z = block["x"], block["z"]
            x, z = ((x, z), (z, -x), (-x, -z), (-z, x))[turns]
            xyz = (x + dx, block["y"] + dy, z + dz)
            if xyz in coordinates:
                raise ValueError(f"Visible props overlap at PubBlock {xyz}. Move one of the props and review again.")
            coordinates.add(xyz)
            blocks.append({**block, **dict(zip("xyz", xyz))})
    if not blocks:
        raise ValueError("Add at least one visible Builder voxel prop to the scene")
    provenance = {"scene": scene.model_dump(mode="json"), "approved_by": actor,
                  "prop_sha256": {prop_id: digest for prop_id, (_, digest) in sources.items()}}
    identity = json.dumps(provenance, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    asset_id = "builder-scene-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:32]
    return _builder_asset(asset_id, scene.name, blocks, provenance)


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
