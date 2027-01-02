"""Resolve existing production-approved PubBlock assets for the native stage."""
from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path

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
