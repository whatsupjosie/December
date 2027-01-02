#!/usr/bin/env python3
"""
voxel_studio.py — PubWorld Voxel Studio
════════════════════════════════════════════════════════════════════════════════
Rear View Foresight LLC · Feic Mo Chroí™

One module. Everything voxel-production needs:

  ┌─ PRIMITIVES ──────────────────────────────────────────────────────────────┐
  │  4 shapes × 3 sizes × 8 rotations  →  the complete voxel vocabulary      │
  │  cube / wedge / corner_outer / corner_inner  @  1.0 / 0.5 / 0.25         │
  │  LOD levels: LOW · LOW_MED · MED · MED_HIGH · HIGH                        │
  └───────────────────────────────────────────────────────────────────────────┘

  ┌─ AUTHORED OBJECTS ────────────────────────────────────────────────────────┐
  │  VoxelObject  =  list of placed VoxelPrimitives  +  pivot groups          │
  │  Source JSON  =  permanent editable record (the "source code")            │
  │  Baker        =  welds primitives into a single GLB per group             │
  └───────────────────────────────────────────────────────────────────────────┘

  ┌─ DESTRUCTION ─────────────────────────────────────────────────────────────┐
  │  DestructionProfile  →  detonation type / force / radius / seed           │
  │  Explode  =  un-bake object into fragment primitives + fire physics       │
  │  Reset    =  despawn fragments, respawn intact object from SLATE          │
  └───────────────────────────────────────────────────────────────────────────┘

  ┌─ SCENE STATE (SLATE / JOURNEY / CUT) ────────────────────────────────────┐
  │  SLATE   =  full scene snapshot written before Take 1. Immutable.        │
  │  JOURNEY =  ordered event log from Action to Cut.                        │
  │  CUT     =  scene state at the moment Cut is called.                     │
  │  One scene in memory at a time. Completely isolated.                     │
  └───────────────────────────────────────────────────────────────────────────┘

Architecture note:
  This module is self-contained.  It does NOT know about clips, timecodes,
  picture lock, or the editorial layer.  Those live in pubcast_editorial.py
  (not yet built).  This module hands clean SLATE/JOURNEY/CUT data upward
  and receives nothing back.

Usage:
    studio = VoxelStudio(data_dir=Path("data/voxel_studio"))
    scene  = studio.create_scene("throne_room")
    studio.slate(scene.scene_id, director="Josie", take=1)
    # ... place objects, arm destructions, call action ...
    studio.cut(scene.scene_id)
"""

from __future__ import annotations

import json
import logging
import math
import os
import random
import re
import struct
import time
import uuid
from copy import deepcopy
from dataclasses import dataclass, field, asdict
from enum import Enum
from functools import wraps
from pathlib import Path
from threading import RLock
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .persistence import write_json
from .physics_environment import EnvironmentConfig

logger = logging.getLogger("pubcast.voxel_studio")

# Smallest solid cube above the float32 face-normal threshold in _compute_normals.
MIN_COLORED_BLOCK_METERS = 0.000032


# ══════════════════════════════════════════════════════════════════════════════
# CONSTANTS & ENUMS
# ══════════════════════════════════════════════════════════════════════════════

class VoxelShape(str, Enum):
    CUBE         = "cube"
    WEDGE        = "wedge"
    CORNER_OUTER = "corner_outer"
    CORNER_INNER = "corner_inner"

class VoxelSize(float, Enum):
    FULL    = 1.0
    HALF    = 0.5
    QUARTER = 0.25

class LODLevel(str, Enum):
    """
    Authoring LOD levels — these are constraints on what shapes/sizes are
    available while building.  They are NOT render states.  A baked object
    does not carry a LOD level.
    """
    LOW      = "low"        # cube_1p0 only
    LOW_MED  = "low_med"    # cube_1p0 + cube_0p5
    MED      = "med"        # cube_0p5 + wedge_0p5
    MED_HIGH = "med_high"   # all 0p5 shapes + all 0p25 shapes (no 0p25 corners)
    HIGH     = "high"       # all 12 primitives

# Which (shape, size) pairs are available at each LOD level
LOD_PALETTE: Dict[LODLevel, List[Tuple[VoxelShape, VoxelSize]]] = {
    LODLevel.LOW: [
        (VoxelShape.CUBE, VoxelSize.FULL),
    ],
    LODLevel.LOW_MED: [
        (VoxelShape.CUBE, VoxelSize.FULL),
        (VoxelShape.CUBE, VoxelSize.HALF),
    ],
    LODLevel.MED: [
        (VoxelShape.CUBE,  VoxelSize.HALF),
        (VoxelShape.WEDGE, VoxelSize.HALF),
    ],
    LODLevel.MED_HIGH: [
        (VoxelShape.CUBE,         VoxelSize.HALF),
        (VoxelShape.WEDGE,        VoxelSize.HALF),
        (VoxelShape.CORNER_OUTER, VoxelSize.HALF),
        (VoxelShape.CORNER_INNER, VoxelSize.HALF),
        (VoxelShape.CUBE,         VoxelSize.QUARTER),
        (VoxelShape.WEDGE,        VoxelSize.QUARTER),
    ],
    LODLevel.HIGH: [
        (VoxelShape.CUBE,         VoxelSize.FULL),
        (VoxelShape.CUBE,         VoxelSize.HALF),
        (VoxelShape.CUBE,         VoxelSize.QUARTER),
        (VoxelShape.WEDGE,        VoxelSize.FULL),
        (VoxelShape.WEDGE,        VoxelSize.HALF),
        (VoxelShape.WEDGE,        VoxelSize.QUARTER),
        (VoxelShape.CORNER_OUTER, VoxelSize.FULL),
        (VoxelShape.CORNER_OUTER, VoxelSize.HALF),
        (VoxelShape.CORNER_OUTER, VoxelSize.QUARTER),
        (VoxelShape.CORNER_INNER, VoxelSize.FULL),
        (VoxelShape.CORNER_INNER, VoxelSize.HALF),
        (VoxelShape.CORNER_INNER, VoxelSize.QUARTER),
    ],
}

class DetonationType(str, Enum):
    BLAST_WAVE  = "blast_wave"   # radial impulse from a point
    IMPACT      = "impact"       # directional impulse from a surface strike
    CHAIN       = "chain"        # fragments from this detonation trigger adjacent bombs
    IMPLOSION   = "implosion"    # inward collapse — fragments travel toward the centre
    DISINTEGRATE= "disintegrate" # fragments dissolve in place, no physics throw

class FragmentBehavior(str, Enum):
    TUMBLE      = "tumble"       # full 6DOF tumbling
    SCATTER     = "scatter"      # mostly translational, minimal rotation
    DRIFT       = "drift"        # slow float, low gravity multiplier
    SHATTER     = "shatter"      # high velocity, no bounce, embed on contact


# ══════════════════════════════════════════════════════════════════════════════
# GEOMETRY ENGINE
# ══════════════════════════════════════════════════════════════════════════════

def _compute_normals(
    verts: np.ndarray,
    faces: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Flat normals — hard edges, voxel aesthetic.  Returns (verts, normals, faces)."""
    fv, fn, ff = [], [], []
    idx = 0
    for face in faces:
        v0, v1, v2 = verts[face[0]], verts[face[1]], verts[face[2]]
        n = np.cross(v1 - v0, v2 - v0)
        mag = np.linalg.norm(n)
        if mag < 1e-9:
            continue
        n /= mag
        for v in (v0, v1, v2):
            fv.append(v)
            fn.append(n)
        ff.append([idx, idx + 1, idx + 2])
        idx += 3
    return (
        np.array(fv, dtype=np.float32),
        np.array(fn, dtype=np.float32),
        np.array(ff, dtype=np.uint32),
    )


def _shape_verts_faces(shape: VoxelShape) -> Tuple[np.ndarray, np.ndarray]:
    """Return unit-scale (size=1.0) vertex and face arrays for a shape."""
    if shape == VoxelShape.CUBE:
        v = np.array([
            [0,0,0],[1,0,0],[1,1,0],[0,1,0],
            [0,0,1],[1,0,1],[1,1,1],[0,1,1],
        ], dtype=float)
        f = np.array([
            [0,2,1],[0,3,2],  # front  Z=0
            [4,5,6],[4,6,7],  # back   Z=1
            [0,1,5],[0,5,4],  # bottom Y=0
            [3,7,6],[3,6,2],  # top    Y=1
            [0,4,7],[0,7,3],  # left   X=0
            [1,2,6],[1,6,5],  # right  X=1
        ], dtype=int)

    elif shape == VoxelShape.WEDGE:
        # Triangular prism — ramp from Y=1 (X=0) down to Y=0 (X=1)
        v = np.array([
            [0,0,0],[1,0,0],[0,1,0],  # front triangle
            [0,0,1],[1,0,1],[0,1,1],  # back  triangle
        ], dtype=float)
        f = np.array([
            [0,1,2],          # front tri
            [3,5,4],          # back  tri
            [0,1,4],[0,4,3],  # bottom
            [0,2,5],[0,5,3],  # left  (tall face)
            [2,1,4],[2,4,5],  # slope
        ], dtype=int)

    elif shape == VoxelShape.CORNER_OUTER:
        # Pyramid — square base Y=0, single apex at (0,1,0)
        v = np.array([
            [0,0,0],[1,0,0],[1,0,1],[0,0,1],
            [0,1,0],
        ], dtype=float)
        f = np.array([
            [0,2,1],[0,3,2],  # base
            [0,1,4],          # front slope
            [1,2,4],          # right slope
            [2,3,4],          # back  slope
            [3,0,4],          # left  slope
        ], dtype=int)

    elif shape == VoxelShape.CORNER_INNER:
        # Cube with (1,1,1) corner sliced off diagonally
        v = np.array([
            [0,0,0],[1,0,0],[1,0,1],[0,0,1],  # base ring
            [0,1,0],[1,1,0],[0,1,1],           # top — (1,1,1) absent
        ], dtype=float)
        f = np.array([
            [0,1,2],[0,2,3],  # bottom
            [0,5,1],[0,4,5],  # front  Z=0
            [0,3,6],[0,6,4],  # left   X=0
            [3,2,6],          # back   (partial)
            [1,5,2],          # right  (partial)
            [4,6,5],          # top    (partial L-shape)
            [5,6,2],          # diagonal cut face
        ], dtype=int)

    else:
        raise ValueError(f"Unknown shape: {shape}")

    return v, f


def build_primitive_geometry(
    shape: VoxelShape,
    size:  float,
    rotation_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Return (verts, normals, faces) for a primitive at the requested size
    and rotation.  Rotation is (rx, ry, rz) in degrees, applied Y→X→Z.
    Verts are float32, faces are uint32.
    """
    v_raw, f_raw = _shape_verts_faces(shape)
    v_scaled = (v_raw * size).astype(np.float32)

    # Centre the verts for rotation, then restore
    cx, cy, cz = size / 2, size / 2, size / 2
    v_centred = v_scaled - np.array([cx, cy, cz], dtype=np.float32)

    rx, ry, rz = (math.radians(a) for a in rotation_deg)

    def rot_y(pts, a):
        c, s = math.cos(a), math.sin(a)
        R = np.array([[c,0,s],[0,1,0],[-s,0,c]], dtype=np.float32)
        return pts @ R.T

    def rot_x(pts, a):
        c, s = math.cos(a), math.sin(a)
        R = np.array([[1,0,0],[0,c,-s],[0,s,c]], dtype=np.float32)
        return pts @ R.T

    def rot_z(pts, a):
        c, s = math.cos(a), math.sin(a)
        R = np.array([[c,-s,0],[s,c,0],[0,0,1]], dtype=np.float32)
        return pts @ R.T

    v_rot = rot_z(rot_x(rot_y(v_centred, ry), rx), rz)
    v_final = v_rot + np.array([cx, cy, cz], dtype=np.float32)

    verts, normals, faces = _compute_normals(v_final, f_raw)
    return verts, normals, faces


def _publish_glb(path: Path, data: bytes) -> None:
    """Publish a complete bake while keeping any previous GLB readable."""
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    stream = temporary.open("xb")
    try:
        with stream as writer:
            writer.write(data)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def pack_glb(verts: np.ndarray, normals: np.ndarray,
             faces: np.ndarray, name: str, *, colors: Optional[np.ndarray] = None) -> bytes:
    """Pack geometry into a minimal valid GLB (glTF 2.0 binary)."""

    def pad4(b: bytes, padding: bytes = b"\x00") -> bytes:
        r = len(b) % 4
        return b + padding * ((4 - r) % 4)

    pos_b  = pad4(verts.tobytes())
    nrm_b  = pad4(normals.tobytes())
    idx_b  = pad4(faces.flatten().tobytes())
    off1, off2 = len(pos_b), len(pos_b) + len(nrm_b)
    bin_data = pos_b + nrm_b + idx_b

    bmin = verts.min(axis=0).tolist()
    bmax = verts.max(axis=0).tolist()

    gltf: Dict[str, Any] = {
        "asset": {"version": "2.0",
                  "generator": "PubWorld VoxelStudio 1.0 — Rear View Foresight"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes":  [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": [{
            "attributes": {"POSITION": 0, "NORMAL": 1},
            "indices": 2, "mode": 4,
        }]}],
        "accessors": [
            {"bufferView": 0, "byteOffset": 0, "componentType": 5126,
             "count": len(verts),   "type": "VEC3",   "min": bmin, "max": bmax},
            {"bufferView": 1, "byteOffset": 0, "componentType": 5126,
             "count": len(normals), "type": "VEC3"},
            {"bufferView": 2, "byteOffset": 0, "componentType": 5125,
             "count": int(faces.size), "type": "SCALAR"},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0,    "byteLength": len(pos_b),  "target": 34962},
            {"buffer": 0, "byteOffset": off1, "byteLength": len(nrm_b),  "target": 34962},
            {"buffer": 0, "byteOffset": off2, "byteLength": len(idx_b),  "target": 34963},
        ],
        "buffers": [{"byteLength": len(bin_data)}],
        "materials": [{"name": "voxel_default",
                       "pbrMetallicRoughness": {
                           "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                           "metallicFactor": 0.0, "roughnessFactor": 0.6},
                       "doubleSided": False}],
    }

    if colors is not None:
        color_bytes = pad4(np.asarray(colors, dtype='<f4').tobytes())
        gltf['bufferViews'].append({'buffer': 0, 'byteOffset': len(bin_data), 'byteLength': len(color_bytes), 'target': 34962})
        gltf['accessors'].append({'bufferView': 3, 'componentType': 5126, 'count': len(verts), 'type': 'VEC3'})
        gltf['meshes'][0]['primitives'][0]['attributes']['COLOR_0'] = 3
        gltf['meshes'][0]['primitives'][0]['material'] = 0
        bin_data += color_bytes
        gltf['buffers'][0]['byteLength'] = len(bin_data)

    j_bytes  = pad4(json.dumps(gltf, separators=(",", ":")).encode(), b" ")
    j_chunk  = struct.pack("<II", len(j_bytes), 0x4E4F534A) + j_bytes
    bin_chunk= struct.pack("<II", len(bin_data), 0x004E4942) + bin_data
    total    = 12 + len(j_chunk) + len(bin_chunk)
    return struct.pack("<III", 0x46546C67, 2, total) + j_chunk + bin_chunk


def bake_colored_blocks(blocks, name: str, unit_meters: float, *, exposed_only: bool = False) -> bytes:
    """Turn a PubWorld block grid into a colored mesh using the native cube geometry."""
    if not math.isfinite(unit_meters) or unit_meters < MIN_COLORED_BLOCK_METERS:
        raise ValueError("Block size is too small for colored voxel mesh geometry")
    cube, normals, faces = build_primitive_geometry(VoxelShape.CUBE, unit_meters)
    positions, colors = [], []
    if exposed_only:
        occupied = {(block.x, block.y, block.z) for block in blocks}
        if len(occupied) != len(blocks):
            raise ValueError("Cannot bake a voxel grid with duplicate cells")
        directions = np.rint(normals).astype(int)
    for block in blocks:
        positions.append(cube + np.array([block.x, block.y, block.z], dtype=np.float32) * unit_meters)
        hex_color = (block.color or "").removeprefix("#")
        if len(hex_color) == 3:
            hex_color = "".join(channel * 2 for channel in hex_color)
        try:
            color = bytes.fromhex(hex_color)
        except ValueError:
            color = b""
        srgb = np.array(list(color) if len(color) == 3 else [136, 136, 136], dtype=np.float32) / 255
        colors.append(np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4))
    count = len(positions)
    if exposed_only:
        vertices, surface_normals, surface_colors = [], [], []
        for block, block_vertices, color in zip(blocks, positions, colors):
            # Each native face is two triangles with flat normals and its own vertices.
            mask = [((block.x + dx, block.y + dy, block.z + dz) not in occupied)
                    for dx, dy, dz in directions]
            vertices.append(block_vertices[mask])
            surface_normals.append(normals[mask])
            surface_colors.append(np.tile(color, (sum(mask), 1)))
        vertices = np.concatenate(vertices)
        triangles = np.arange(len(vertices), dtype=np.uint32).reshape(-1, 3)
        return pack_glb(vertices, np.concatenate(surface_normals), triangles, name,
                        colors=np.concatenate(surface_colors))
    return pack_glb(
        np.concatenate(positions), np.tile(normals, (count, 1)),
        (faces[None, :, :] + (np.arange(count, dtype=np.uint32) * len(cube))[:, None, None]).reshape(-1, 3),
        name, colors=np.repeat(colors, len(cube), axis=0),
    )


# ══════════════════════════════════════════════════════════════════════════════
# DATA MODELS
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class VoxelPrimitive:
    """
    One placed primitive in an authored object.
    Position and rotation are object-local, not world-space.
    """
    primitive_id: str                          = field(default_factory=lambda: str(uuid.uuid4())[:8])
    shape:        VoxelShape                   = VoxelShape.CUBE
    size:         float                        = 1.0
    position:     Tuple[float, float, float]   = (0.0, 0.0, 0.0)
    rotation_deg: Tuple[float, float, float]   = (0.0, 0.0, 0.0)
    group:        Optional[str]                = None   # pivot group name
    material_hint:Optional[str]               = None   # e.g. "wood", "metal", "stone"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "primitive_id":  self.primitive_id,
            "shape":         self.shape.value,
            "size":          self.size,
            "position":      list(self.position),
            "rotation_deg":  list(self.rotation_deg),
            "group":         self.group,
            "material_hint": self.material_hint,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "VoxelPrimitive":
        return cls(
            primitive_id  = d.get("primitive_id", str(uuid.uuid4())[:8]),
            shape         = VoxelShape(d["shape"]),
            size          = float(d["size"]),
            position      = tuple(d["position"]),       # type: ignore[arg-type]
            rotation_deg  = tuple(d["rotation_deg"]),   # type: ignore[arg-type]
            group         = d.get("group"),
            material_hint = d.get("material_hint"),
        )


@dataclass
class PivotGroup:
    """A named cluster of primitives that bakes as a separate named submesh."""
    name:      str
    pivot:     Tuple[float, float, float] = (0.0, 0.0, 0.0)  # local-space pivot point
    is_bone:   bool = False     # True if this group will have a motion tracker
    axis_hint: Optional[str] = None  # "hinge_x", "hinge_y", "hinge_z", "ball"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name":      self.name,
            "pivot":     list(self.pivot),
            "is_bone":   self.is_bone,
            "axis_hint": self.axis_hint,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "PivotGroup":
        return cls(
            name      = d["name"],
            pivot     = tuple(d["pivot"]),  # type: ignore[arg-type]
            is_bone   = d.get("is_bone", False),
            axis_hint = d.get("axis_hint"),
        )


@dataclass
class DestructionProfile:
    """
    How this object blows up.
    Stored on the object — armed per scene instance.
    The seed makes a detonation exactly reproducible for matched cuts.
    """
    detonation_type:     DetonationType    = DetonationType.BLAST_WAVE
    force:               float             = 10.0      # arbitrary units
    radius:              float             = 5.0       # world units
    fragment_behavior:   FragmentBehavior  = FragmentBehavior.TUMBLE
    debris_persistence:  float             = 8.0       # seconds before fragments vanish
    chain_threshold:     float             = 3.0       # force needed to trigger chain
    seed:                Optional[int]     = None      # None = random each time

    def to_dict(self) -> Dict[str, Any]:
        return {
            "detonation_type":    self.detonation_type.value,
            "force":              self.force,
            "radius":             self.radius,
            "fragment_behavior":  self.fragment_behavior.value,
            "debris_persistence": self.debris_persistence,
            "chain_threshold":    self.chain_threshold,
            "seed":               self.seed,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "DestructionProfile":
        return cls(
            detonation_type   = DetonationType(d.get("detonation_type", "blast_wave")),
            force             = float(d.get("force", 10.0)),
            radius            = float(d.get("radius", 5.0)),
            fragment_behavior = FragmentBehavior(d.get("fragment_behavior", "tumble")),
            debris_persistence= float(d.get("debris_persistence", 8.0)),
            chain_threshold   = float(d.get("chain_threshold", 3.0)),
            seed              = d.get("seed"),
        )


@dataclass
class VoxelObject:
    """
    An authored voxel object.  This is the permanent editable source record.

    A baked GLB can be generated from this at any time.  The baked file is
    an output artifact — this dataclass is the source of truth.

    authored_lod is informational only — it records the highest LOD level
    used during authoring so you know what you built with.
    Different primitives on the same object can freely mix shapes and sizes.
    """
    object_id:    str                         = field(default_factory=lambda: str(uuid.uuid4()))
    name:         str                         = "unnamed_object"
    authored_lod: LODLevel                    = LODLevel.HIGH
    primitives:   List[VoxelPrimitive]        = field(default_factory=list)
    pivot_groups: List[PivotGroup]            = field(default_factory=list)
    destruction:  Optional[DestructionProfile]= None
    tags:         List[str]                   = field(default_factory=list)
    created_at:   float                       = field(default_factory=time.time)
    notes:        str                         = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "object_id":    self.object_id,
            "name":         self.name,
            "authored_lod": self.authored_lod.value,
            "primitives":   [p.to_dict()  for p in self.primitives],
            "pivot_groups": [g.to_dict()  for g in self.pivot_groups],
            "destruction":  self.destruction.to_dict() if self.destruction else None,
            "tags":         self.tags,
            "created_at":   self.created_at,
            "notes":        self.notes,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "VoxelObject":
        return cls(
            object_id    = d.get("object_id",    str(uuid.uuid4())),
            name         = d.get("name",         "unnamed_object"),
            authored_lod = LODLevel(d.get("authored_lod", "high")),
            primitives   = [VoxelPrimitive.from_dict(p) for p in d.get("primitives", [])],
            pivot_groups = [PivotGroup.from_dict(g)     for g in d.get("pivot_groups", [])],
            destruction  = DestructionProfile.from_dict(d["destruction"]) if d.get("destruction") else None,
            tags         = d.get("tags", []),
            created_at   = d.get("created_at", time.time()),
            notes        = d.get("notes", ""),
        )

    # ── primitive helpers ────────────────────────────────────────────────────

    def add_primitive(self, prim: VoxelPrimitive) -> None:
        self.primitives.append(prim)

    def remove_primitive(self, primitive_id: str) -> bool:
        before = len(self.primitives)
        self.primitives = [p for p in self.primitives if p.primitive_id != primitive_id]
        return len(self.primitives) < before

    def primitives_in_group(self, group_name: str) -> List[VoxelPrimitive]:
        return [p for p in self.primitives if p.group == group_name]

    def effective_lod(self) -> LODLevel:
        """Derive the actual highest LOD used from the primitive list."""
        for level in (LODLevel.HIGH, LODLevel.MED_HIGH, LODLevel.MED,
                      LODLevel.LOW_MED, LODLevel.LOW):
            palette = LOD_PALETTE[level]
            if any((p.shape, p.size) in [(s.value, sz.value) for s, sz in palette]
                   for p in self.primitives):
                return level
        return LODLevel.LOW


# ══════════════════════════════════════════════════════════════════════════════
# BAKER
# ══════════════════════════════════════════════════════════════════════════════

class VoxelBaker:
    """
    Bakes a VoxelObject into one or more GLB files.

    Baking strategy:
    - Primitives with NO group → merged into one "body" mesh.
    - Primitives WITH a group  → merged within their group, kept as a separate
      named submesh in the GLB.  Ready for rigging / motion tracker attachment.
    - All vertex welding happens within a group (shared edge between two adjacent
      primitives merges their vertices).  Groups do not weld with each other.
    - Normals are always flat (hard edges — voxel aesthetic).

    Output: a single GLB with one mesh node per group + one for the body.
    """

    # Weld tolerance — vertices within this distance are merged
    WELD_EPS: float = 1e-4

    def bake(
        self,
        obj: VoxelObject,
        world_position: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> bytes:
        """
        Bake obj into a GLB.  world_position offsets all geometry.
        Returns the raw GLB bytes.
        """
        # Gather all groups (None = body)
        group_names: List[Optional[str]] = [None]
        for pg in obj.pivot_groups:
            group_names.append(pg.name)

        all_verts_out:   List[np.ndarray] = []
        all_normals_out: List[np.ndarray] = []
        all_faces_out:   List[np.ndarray] = []
        index_offset = 0

        for group in group_names:
            prims = obj.primitives_in_group(group) if group else [
                p for p in obj.primitives if p.group is None
            ]
            if not prims:
                continue

            group_verts:   List[np.ndarray] = []
            group_normals: List[np.ndarray] = []
            group_faces:   List[np.ndarray] = []
            vert_count = 0

            for prim in prims:
                v, n, f = build_primitive_geometry(
                    prim.shape, prim.size, prim.rotation_deg
                )
                # Translate to object-local position
                px, py, pz = prim.position
                v = v + np.array([px, py, pz], dtype=np.float32)
                group_verts.append(v)
                group_normals.append(n)
                group_faces.append(f + vert_count)
                vert_count += len(v)

            if not group_verts:
                continue

            gv = np.concatenate(group_verts)
            gn = np.concatenate(group_normals)
            gf = np.concatenate(group_faces)

            # Translate to world position
            wx, wy, wz = world_position
            gv = gv + np.array([wx, wy, wz], dtype=np.float32)

            all_verts_out.append(gv)
            all_normals_out.append(gn)
            all_faces_out.append(gf + index_offset)
            index_offset += len(gv)

        if not all_verts_out:
            raise ValueError(f"VoxelObject '{obj.name}' has no primitives to bake.")

        verts   = np.concatenate(all_verts_out).astype(np.float32)
        normals = np.concatenate(all_normals_out).astype(np.float32)
        faces   = np.concatenate(all_faces_out).astype(np.uint32)

        return pack_glb(verts, normals, faces, obj.name)

    def bake_to_file(
        self,
        obj: VoxelObject,
        output_dir: Path,
        world_position: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> Path:
        """Bake and write to output_dir/<object_id>.glb. Returns the path."""
        glb = self.bake(obj, world_position)
        out = output_dir / f"{obj.object_id}.glb"
        _publish_glb(out, glb)
        logger.info("Baked '%s' → %s  (%d bytes)", obj.name, out, len(glb))
        return out


# ══════════════════════════════════════════════════════════════════════════════
# SCENE INSTANCE
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class SceneObjectInstance:
    """
    A placed instance of a VoxelObject within a scene.
    Each instance can be destroyed independently.
    """
    instance_id:    str                         = field(default_factory=lambda: str(uuid.uuid4())[:8])
    object_id:      str                         = ""
    object_name:    str                         = ""
    world_position: Tuple[float, float, float]  = (0.0, 0.0, 0.0)
    world_rotation: Tuple[float, float, float]  = (0.0, 0.0, 0.0)
    destruction:    Optional[DestructionProfile]= None  # override object default if set
    is_destructible:bool                        = False
    tags:           List[str]                   = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "instance_id":    self.instance_id,
            "object_id":      self.object_id,
            "object_name":    self.object_name,
            "world_position": list(self.world_position),
            "world_rotation": list(self.world_rotation),
            "destruction":    self.destruction.to_dict() if self.destruction else None,
            "is_destructible":self.is_destructible,
            "tags":           self.tags,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SceneObjectInstance":
        return cls(
            instance_id    = d.get("instance_id",    str(uuid.uuid4())[:8]),
            object_id      = d["object_id"],
            object_name    = d.get("object_name", ""),
            world_position = tuple(d.get("world_position", [0,0,0])),  # type: ignore
            world_rotation = tuple(d.get("world_rotation", [0,0,0])),  # type: ignore
            destruction    = DestructionProfile.from_dict(d["destruction"]) if d.get("destruction") else None,
            is_destructible= d.get("is_destructible", False),
            tags           = d.get("tags", []),
        )


# ══════════════════════════════════════════════════════════════════════════════
# SLATE / JOURNEY / CUT
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class SlateData:
    """
    The clapperboard data, written once before Take 1.
    Contains the authored scene state — objects, positions, lights, cameras
    and the versioned physical environment. It does not capture a live solver.
    This public data-transfer object is editable. SceneSession protects a
    serialized copy of the published record as the authority for Reset.
    """
    slate_id:     str                           = field(default_factory=lambda: str(uuid.uuid4())[:12])
    scene_id:     str                           = ""
    scene_name:   str                           = ""
    take:         int                           = 1
    director:     str                           = ""
    timestamp:    float                         = field(default_factory=time.time)
    instances:    List[SceneObjectInstance]     = field(default_factory=list)
    # Cameras, lights etc. stored as opaque dicts (extended later)
    cameras:      List[Dict[str, Any]]          = field(default_factory=list)
    lights:       List[Dict[str, Any]]          = field(default_factory=list)
    notes:        str                           = ""
    environment:  EnvironmentConfig            = field(default_factory=EnvironmentConfig)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "slate_id":   self.slate_id,
            "scene_id":   self.scene_id,
            "scene_name": self.scene_name,
            "take":       self.take,
            "director":   self.director,
            "timestamp":  self.timestamp,
            "instances":  [deepcopy(i.to_dict()) for i in self.instances],
            "cameras":    deepcopy(self.cameras),
            "lights":     deepcopy(self.lights),
            "notes":      self.notes,
            "environment": self.environment.to_dict(),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SlateData":
        return cls(
            slate_id   = d["slate_id"],
            scene_id   = d["scene_id"],
            scene_name = d["scene_name"],
            take       = d["take"],
            director   = d.get("director", ""),
            timestamp  = d["timestamp"],
            instances  = [SceneObjectInstance.from_dict(deepcopy(i)) for i in d.get("instances", [])],
            cameras    = deepcopy(d.get("cameras", [])),
            lights     = deepcopy(d.get("lights", [])),
            notes      = d.get("notes", ""),
            # Compatibility policy for old slates: apply the Earth defaults.
            # A present but malformed snapshot must not fall back silently
            # and alter the meaning of a saved take.
            environment = EnvironmentConfig.from_dict(d["environment"])
                          if "environment" in d else EnvironmentConfig(),
        )


@dataclass
class JourneyEvent:
    """
    One event in the journey between Action and Cut.
    Each event is a timestamped fact — something that happened.
    """
    event_id:   str            = field(default_factory=lambda: str(uuid.uuid4())[:8])
    t:          float          = field(default_factory=time.time)  # scene-relative seconds
    event_type: str            = ""      # "detonation", "move", "camera_cut", etc.
    payload:    Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"event_id": self.event_id, "t": self.t,
                "event_type": self.event_type, "payload": self.payload}

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "JourneyEvent":
        return cls(event_id=d["event_id"], t=d["t"],
                   event_type=d["event_type"], payload=d.get("payload", {}))


@dataclass
class SceneSession:
    """
    The live scene. One exists in memory at a time.
    Keeps a protected published Slate, an editable Slate view, live mutable
    state and a growing journey log. Physical settings freeze at publication.
    """
    scene_id:    str                       = field(default_factory=lambda: str(uuid.uuid4()))
    scene_name:  str                       = "untitled_scene"
    slate:       Optional[SlateData]       = None          # Public view, not reset authority
    journey:     List[JourneyEvent]        = field(default_factory=list)
    cut_state:   Optional[Dict[str, Any]]  = None          # None until Cut is called
    action_time: Optional[float]           = None          # wall-clock time of Action
    cut_time:    Optional[float]           = None          # wall-clock time of Cut
    # Live instance state (may differ from SLATE after detonations / moves)
    live_instances: List[SceneObjectInstance] = field(default_factory=list)
    # Fragment state: instance_id → list of fragment dicts
    fragments:   Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    environment: EnvironmentConfig              = field(default_factory=EnvironmentConfig)
    _slate_snapshot_json: Optional[str] = field(default=None, init=False, repr=False, compare=False)
    _take_record_json: Optional[str] = field(default=None, init=False, repr=False, compare=False)
    _take_start_json: Optional[str] = field(default=None, init=False, repr=False, compare=False)
    _operation_lock: Any = field(default_factory=RLock, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.slate is not None:
            self._capture_slate(self.slate)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "environment":
            if not isinstance(value, EnvironmentConfig):
                raise TypeError("environment must be an EnvironmentConfig")
            if (self.__dict__.get("_slate_snapshot_json") is not None
                    and value != self.__dict__.get("environment")):
                raise RuntimeError("The scene is already slated; create a fresh scene to change its environment.")
        object.__setattr__(self, name, value)

    def __delattr__(self, name: str) -> None:
        if name == "environment":
            raise AttributeError("A scene requires an environment; assign a validated setup before slating.")
        object.__delattr__(self, name)

    def _capture_slate(self, slate: SlateData, serialized: Optional[str] = None) -> SlateData:
        """Seal a successfully published or loaded record, independently of its view."""
        if self._slate_snapshot_json is not None:
            raise RuntimeError("The scene is already slated.")
        record = serialized if serialized is not None else json.dumps(slate.to_dict(), ensure_ascii=False, allow_nan=False)
        published = SlateData.from_dict(json.loads(record))
        self.environment = published.environment
        self.slate = published
        self._slate_snapshot_json = record
        return published

    def _published_slate(self) -> Optional[SlateData]:
        """Return a detached view of the captured record, never its mutable authority."""
        if self._slate_snapshot_json is None:
            return None
        return SlateData.from_dict(json.loads(self._slate_snapshot_json))

    @property
    def is_slated(self) -> bool:
        return self._slate_snapshot_json is not None or self.slate is not None

    @property
    def is_action(self) -> bool:
        return self.action_time is not None and self.cut_time is None and not self.cut_pending

    @property
    def is_cut(self) -> bool:
        return self.cut_time is not None

    @property
    def recording_id(self) -> Optional[str]:
        return json.loads(self._take_record_json)["recording_id"] if self._take_record_json else None

    @property
    def cut_pending(self) -> bool:
        return bool(self._take_record_json and json.loads(self._take_record_json)["phase"] == "finalizing")

    def _t(self) -> float:
        """Scene-relative time in seconds. 0.0 before Action."""
        if self.action_time is None:
            return 0.0
        return time.time() - self.action_time

    def log_event(self, event_type: str, **payload: Any) -> JourneyEvent:
        with self._operation_lock:
            if self.cut_pending:
                raise RuntimeError("Cut is awaiting persistence; retry cut() before recording more events.")
            if self.is_cut:
                raise RuntimeError("Cut is complete; reset or start another Action before recording more events.")
            evt = JourneyEvent(t=self._t(), event_type=event_type, payload=payload)
            self.journey.append(evt)
            return evt


# ══════════════════════════════════════════════════════════════════════════════
# DESTRUCTION ENGINE
# ══════════════════════════════════════════════════════════════════════════════

class DestructionEngine:
    """
    Un-bakes an object back into its primitive components and fires each one
    as a physics fragment away from the detonation point.

    Physics here is deterministic given a seed — it does NOT run a real
    physics simulation.  It computes initial velocity + angular velocity
    per fragment at detonation time.  What happens to fragments after that
    is the renderer's problem.

    Reset to Take 1: despawn all fragments for an instance, restore the
    intact object from the SLATE.
    """

    def detonate(
        self,
        instance:   SceneObjectInstance,
        obj:        VoxelObject,
        blast_origin: Tuple[float, float, float],
        profile:    Optional[DestructionProfile] = None,
    ) -> List[Dict[str, Any]]:
        """
        Detonate an object.  Returns a list of fragment dicts, one per primitive.
        Each fragment carries its initial world position, velocity, and angular
        velocity.  The caller (scene manager / hub broadcast) distributes these
        to clients.

        Fragment dict keys:
            fragment_id, object_id, instance_id,
            shape, size, rotation_deg, world_position,
            velocity [vx,vy,vz], angular_velocity [ax,ay,az],
            material_hint, debris_persistence
        """
        dp = profile or instance.destruction or obj.destruction
        if dp is None:
            dp = DestructionProfile()  # safe defaults

        seed = dp.seed if dp.seed is not None else random.randint(0, 2**31)
        rng  = random.Random(seed)

        ox, oy, oz = blast_origin
        ix, iy, iz = instance.world_position
        fragments  = []

        for prim in obj.primitives:
            # World position of this primitive
            px = ix + prim.position[0]
            py = iy + prim.position[1]
            pz = iz + prim.position[2]

            # Direction from blast origin to fragment centre
            dx, dy, dz = px - ox, py - oy, pz - oz
            dist = math.sqrt(dx*dx + dy*dy + dz*dz) or 0.001

            # Force falls off with inverse square of distance (clamped)
            falloff  = min(1.0, (dp.radius / max(dist, 0.1)) ** 2)
            speed    = dp.force * falloff

            if dp.detonation_type == DetonationType.IMPLOSION:
                dx, dy, dz = -dx, -dy, -dz  # inward

            if dp.detonation_type == DetonationType.DISINTEGRATE:
                vx, vy, vz = 0.0, 0.0, 0.0
            else:
                # Normalise direction + jitter
                jx = rng.uniform(-0.2, 0.2)
                jy = rng.uniform( 0.0, 0.4)   # bias upward
                jz = rng.uniform(-0.2, 0.2)
                mag = math.sqrt((dx+jx)**2 + (dy+jy)**2 + (dz+jz)**2) or 1.0
                vx  = ((dx+jx) / mag) * speed
                vy  = ((dy+jy) / mag) * speed
                vz  = ((dz+jz) / mag) * speed

            ax = rng.uniform(-1.0, 1.0) * speed * 0.5
            ay = rng.uniform(-1.0, 1.0) * speed * 0.5
            az = rng.uniform(-1.0, 1.0) * speed * 0.5

            fragments.append({
                "fragment_id":       f"{instance.instance_id}_{prim.primitive_id}",
                "object_id":         obj.object_id,
                "instance_id":       instance.instance_id,
                "shape":             prim.shape.value,
                "size":              prim.size,
                "rotation_deg":      list(prim.rotation_deg),
                "world_position":    [px, py, pz],
                "velocity":          [vx, vy, vz],
                "angular_velocity":  [ax, ay, az],
                "material_hint":     prim.material_hint,
                "debris_persistence":dp.debris_persistence,
                "seed":              seed,
            })

        logger.info(
            "💥 Detonated '%s' (type=%s, force=%.1f) → %d fragments (seed=%d)",
            obj.name, dp.detonation_type.value, dp.force, len(fragments), seed
        )
        return fragments


# ══════════════════════════════════════════════════════════════════════════════
# MAIN VOXEL STUDIO
# ══════════════════════════════════════════════════════════════════════════════

def _scene_operation(method):
    """Serialize lifecycle calls on this existing scene owner, including retries."""
    @wraps(method)
    def call(self, *args, **kwargs):
        with self._scene_lock:
            return method(self, *args, **kwargs)
    return call


class VoxelStudio:
    """
    Top-level manager.  One instance per application.
    One SceneSession in memory at a time.

    Directory layout under data_dir:
        objects/    — VoxelObject JSON source files (permanent)
        bakes/      — baked GLB outputs (re-generatable)
        scenes/     — per-scene subdirectories
            <scene_id>/
                slate_<take>.json
                journey_<take>.json
                cut_<take>.json
                takes/<recording_id>/record.json — authoritative attempt/finalization
                journey_<take>_<recording_id>.json — subsequent attempts
                cut_<take>_<recording_id>.json
        primitives/ — pre-baked primitive GLBs (generated once at startup)
    """

    def __init__(self, data_dir: Path) -> None:
        self.data_dir    = data_dir
        self._obj_dir    = data_dir / "objects"
        self._bake_dir   = data_dir / "bakes"
        self._scene_dir  = data_dir / "scenes"
        self._prim_dir   = data_dir / "primitives"
        self._filler_dir = data_dir / "filler"       # Filler Cream per object (filler_cream.FillerStore)
        self._objects:   Dict[str, VoxelObject]  = {}
        self._session:   Optional[SceneSession]  = None
        self._scene_lock = RLock()
        self._baker      = VoxelBaker()
        self._destructor = DestructionEngine()

        for d in (self._obj_dir, self._bake_dir, self._scene_dir, self._prim_dir, self._filler_dir):
            d.mkdir(parents=True, exist_ok=True)

        self._load_objects()
        self._generate_primitives_if_missing()
        logger.info("VoxelStudio initialised at %s  (%d objects loaded)",
                    data_dir, len(self._objects))

    # ── Object library ───────────────────────────────────────────────────────

    def _load_objects(self) -> None:
        for p in self._obj_dir.glob("*.json"):
            try:
                obj = VoxelObject.from_dict(json.loads(p.read_text(encoding="utf-8")))
                self._objects[obj.object_id] = obj
            except Exception as exc:
                logger.warning("Could not load object %s: %s", p.name, exc)

    def save_object(self, obj: VoxelObject) -> Path:
        """Persist a VoxelObject to disk.  Returns the path written."""
        path = self._obj_dir / f"{obj.object_id}.json"
        write_json(path, obj.to_dict())
        self._objects[obj.object_id] = obj
        logger.info("Saved object '%s' → %s", obj.name, path.name)
        return path

    def get_object(self, object_id: str) -> Optional[VoxelObject]:
        return self._objects.get(object_id)

    def list_objects(self) -> List[VoxelObject]:
        return list(self._objects.values())

    def delete_object(self, object_id: str) -> bool:
        obj = self._objects.pop(object_id, None)
        if obj:
            p = self._obj_dir / f"{object_id}.json"
            p.unlink(missing_ok=True)
            (self._bake_dir / f"{object_id}.glb").unlink(missing_ok=True)
            (self._filler_dir / f"{object_id}.json").unlink(missing_ok=True)
            logger.info("Deleted object '%s'", obj.name)
            return True
        return False

    # ── Baker ─────────────────────────────────────────────────────────────────

    def bake_object(
        self,
        object_id: str,
        world_position: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> Optional[Path]:
        """Bake to bakes/<object_id>.glb. If the object has Filler Cream, stale
        layers are regenerated first and baked in; if any can't be, this raises
        filler_cream.FillerCreamError rather than baking without them."""
        obj = self.get_object(object_id)
        if obj is None:
            logger.error("bake_object: unknown object_id '%s'", object_id)
            return None
        path = self._filler_dir / f"{object_id}.json"
        if not path.exists():
            return self._baker.bake_to_file(obj, self._bake_dir, world_position)
        from .filler_cream import FillerStore
        store = FillerStore.load(path)
        glb, report = store.bake(obj, world_position)
        if report:
            store.save(path)                      # keep the regenerated cream
            logger.info("Filler Cream regenerated for '%s': %s", obj.name, sorted(report))
        out = self._bake_dir / f"{obj.object_id}.glb"
        _publish_glb(out, glb)
        logger.info("Baked '%s' with Filler Cream → %s  (%d bytes)", obj.name, out, len(glb))
        return out

    # ── Filler Cream ──────────────────────────────────────────────────────────

    def apply_filler(self, object_id: str, name: str, selection: Any,
                     annotations: Optional[Dict[str, Dict[str, Any]]] = None) -> Any:
        """Apply (or replace) the cream layer ``name`` on an object. ``annotations``
        (primitive_id -> surface_id / tags / fidelity) replace the stored marks
        when given. Returns the new filler_cream.FillerLayer."""
        from .filler_cream import FillerCreamError, FillerStore
        obj = self.get_object(object_id)
        if obj is None:
            raise FillerCreamError(f"unknown object_id '{object_id}'")
        path = self._filler_dir / f"{object_id}.json"
        store = FillerStore.load(path)
        if annotations is not None:
            store.annotations = {k: dict(v) for k, v in annotations.items()}
        pieces, _ = store.pieces(obj)
        layer = store.layers.apply(name, pieces, selection)
        store.save(path)
        return layer

    def remove_filler(self, object_id: str, name: str) -> bool:
        from .filler_cream import FillerStore
        path = self._filler_dir / f"{object_id}.json"
        store = FillerStore.load(path)
        removed = store.layers.remove(name)
        if removed:
            store.save(path)
        return removed

    def filler_status(self, object_id: str) -> Dict[str, str]:
        """{layer name: "current" | "stale"} for an object's cream."""
        from .filler_cream import FillerStore
        obj = self.get_object(object_id)
        path = self._filler_dir / f"{object_id}.json"
        if obj is None or not path.exists():
            return {}
        store = FillerStore.load(path)
        pieces, _ = store.pieces(obj)
        stale = set(store.layers.stale(pieces))
        return {k: ("stale" if k in stale else "current")
                for k in sorted(store.to_dict()["layers"]["layers"])}

    def bake_all(self) -> int:
        """Bake every loaded object (with its Filler Cream). Returns count of successes."""
        ok = 0
        for obj in list(self._objects.values()):
            try:
                self.bake_object(obj.object_id)
                ok += 1
            except Exception as exc:
                logger.warning("Bake failed for '%s': %s", obj.name, exc)
        return ok

    # ── Primitive GLB library ────────────────────────────────────────────────

    def _generate_primitives_if_missing(self) -> None:
        """Pre-bake all 12 primitive GLBs into primitives/ if not present."""
        generated = 0
        for shape in VoxelShape:
            for size in VoxelSize:
                name = f"{shape.value}_{str(size.value).replace('.','p')}"
                path = self._prim_dir / f"{name}.glb"
                if path.exists():
                    continue
                try:
                    v, n, f = build_primitive_geometry(shape, size.value)
                    _publish_glb(path, pack_glb(v, n, f, name))
                    generated += 1
                except Exception as exc:
                    logger.warning("Could not generate primitive %s: %s", name, exc)
        if generated:
            logger.info("Generated %d primitive GLBs → %s", generated, self._prim_dir)

    def list_primitives(self) -> List[Dict[str, Any]]:
        """Return catalogue of all available primitive GLBs."""
        result = []
        for shape in VoxelShape:
            for size in VoxelSize:
                name = f"{shape.value}_{str(size.value).replace('.','p')}"
                path = self._prim_dir / f"{name}.glb"
                lods = [lod.value for lod, palette in LOD_PALETTE.items()
                        if (shape, size) in palette]
                result.append({
                    "name":      name,
                    "shape":     shape.value,
                    "size":      size.value,
                    "file":      str(path),
                    "exists":    path.exists(),
                    "lod_levels":lods,
                    "file_bytes":path.stat().st_size if path.exists() else 0,
                })
        return result

    def get_lod_palette(self, lod: LODLevel) -> List[Dict[str, Any]]:
        """Return the primitives available at a given LOD level."""
        return [
            {"shape": s.value, "size": sz.value}
            for s, sz in LOD_PALETTE[lod]
        ]

    # ── Scene management ─────────────────────────────────────────────────────

    @_scene_operation
    def create_scene(self, name: str) -> SceneSession:
        """
        Unload any existing scene and create a fresh one.
        One scene in memory at a time — this is deliberate.
        """
        if self._session is not None:
            self._finish_current_attempt()
            logger.info("Unloading scene '%s' to load '%s'",
                        self._session.scene_name, name)
        self._session = SceneSession(scene_name=name, _operation_lock=self._scene_lock)
        logger.info("Scene created: '%s' (%s)", name, self._session.scene_id)
        return self._session

    @_scene_operation
    def load_scene(self, scene_id: str, take: int = 1, *,
                   recording_id: Optional[str] = None) -> Optional[SceneSession]:
        """Load the baseline, recovering one pending Cut when present.

        An explicit recording_id selects a pending or completed attempt. A
        recording interrupted before Cut is retained as an interrupted record;
        this method does not pretend its in-memory performance was persisted.
        """
        scene_dir = self._scene_path(scene_id)
        selected = None
        if recording_id is not None:
            selected = self._read_take_record(scene_id, recording_id)
            take = selected["baseline_take"]
        self._check_baseline_take(take)
        slate_path = scene_dir / f"slate_{take}.json"
        if not slate_path.exists():
            logger.error("No slate found: %s", slate_path)
            return None

        slate = SlateData.from_dict(json.loads(slate_path.read_text(encoding="utf-8")))
        if slate.scene_id != scene_id or slate.take != take:
            raise ValueError("Saved slate identity does not match its scene and baseline.")
        if selected is None:
            pending = [record for record in self._take_records(scene_id)
                       if record["baseline_slate_id"] == slate.slate_id and record["phase"] == "finalizing"]
            if len(pending) > 1:
                raise RuntimeError("Several Cuts need recovery; select their recording_id explicitly.")
            selected = pending[0] if pending else None
        if selected is not None:
            if selected["baseline_slate_id"] != slate.slate_id:
                raise ValueError("Recording belongs to a different published baseline.")
            if selected["phase"] == "recording":
                raise RuntimeError("This recording stopped before Cut; its incomplete record is preserved.")
        session = SceneSession(
            scene_id    = scene_id,
            scene_name  = slate.scene_name,
            slate       = slate,
            live_instances = [SceneObjectInstance.from_dict(deepcopy(i.to_dict()))
                               for i in slate.instances],
            environment = slate.environment,
            _operation_lock = self._scene_lock,
        )
        if selected is not None:
            self._restore_take_view(session, selected)
        self._finish_current_attempt()
        self._session = session
        logger.info("Loaded scene '%s' take %d", slate.scene_name, take)
        return session

    @property
    def current_scene(self) -> Optional[SceneSession]:
        return self._session

    @staticmethod
    def _check_baseline_take(take: int) -> None:
        if type(take) is not int or take < 1:
            raise ValueError("Baseline take must be a positive integer.")

    def _scene_path(self, scene_id: str) -> Path:
        if not isinstance(scene_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", scene_id):
            raise ValueError("Invalid scene identity.")
        path = self._scene_dir / scene_id
        if not path.resolve().is_relative_to(self._scene_dir.resolve()):
            raise ValueError("Scene path leaves the configured scene directory.")
        return path

    def _take_path(self, scene_id: str, recording_id: str) -> Path:
        if not isinstance(recording_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", recording_id):
            raise ValueError("A recording ID must contain 8–128 letters, digits, underscores or hyphens.")
        path = self._scene_path(scene_id) / "takes" / recording_id / "record.json"
        if not path.resolve().is_relative_to(self._scene_path(scene_id).resolve()):
            raise ValueError("Recording path leaves its scene directory.")
        return path

    def _read_take_record(self, scene_id: str, recording_id: str) -> Dict[str, Any]:
        record = json.loads(self._take_path(scene_id, recording_id).read_text(encoding="utf-8"))
        return self._validate_take_record(record, scene_id, recording_id)

    def _validate_take_record(self, record: Dict[str, Any], scene_id: str,
                              recording_id: str) -> Dict[str, Any]:
        """Use the same acceptance rules before publication and during recovery."""
        if (not isinstance(record, dict) or record.get("schema") != "pubcast.voxel-take.v1"
                or record.get("scene_id") != scene_id or record.get("recording_id") != recording_id
                or record.get("phase") not in {"recording", "finalizing", "complete"}):
            raise ValueError("Invalid voxel take record or identity.")
        self._check_baseline_take(record.get("baseline_take"))
        if not isinstance(record.get("baseline_slate_id"), str) or not record["baseline_slate_id"]:
            raise ValueError("Recording has no published baseline identity.")
        if (type(record.get("take")) not in (str, int) or not str(record["take"]).strip()
                or len(str(record["take"])) > 180):
            raise ValueError("Recording has an invalid production take label.")
        if (type(record.get("action_time")) not in (int, float)
                or not math.isfinite(record["action_time"])):
            raise ValueError("Recording has an invalid start time.")
        baseline = record["baseline_take"]
        exports = record.get("exports")
        if not isinstance(exports, dict) or set(exports) != {"cut", "journey"}:
            raise ValueError("Recording has invalid export paths.")
        for kind in ("cut", "journey"):
            if exports[kind] not in {f"{kind}_{baseline}.json", f"{kind}_{baseline}_{recording_id}.json"}:
                raise ValueError("Recording export path does not belong to this attempt.")
        if not isinstance(record.get("journey"), list):
            raise ValueError("Recording journey must be a list.")
        for event in record["journey"]:
            if (not isinstance(event, dict) or not isinstance(event.get("event_id"), str)
                    or not isinstance(event.get("event_type"), str) or not isinstance(event.get("payload"), dict)
                    or type(event.get("t")) not in (int, float) or not math.isfinite(event["t"])):
                raise ValueError("Recording contains an invalid journey event.")
        if record["phase"] != "recording":
            cut = record.get("cut")
            if (not isinstance(cut, dict) or cut.get("recording_id") != recording_id
                    or cut.get("scene_id") != scene_id or cut.get("baseline_take") != baseline
                    or cut.get("take") != record["take"]
                    or cut.get("event_count") != len(record["journey"])
                    or cut.get("action_time") != record["action_time"]):
                raise ValueError("Cut does not match its recording.")
            if any(type(cut.get(key)) not in (int, float) or not math.isfinite(cut[key])
                   for key in ("cut_time", "duration_s")) or cut["duration_s"] < 0:
                raise ValueError("Cut has invalid timing.")
            if (not record["journey"] or record["journey"][-1]["event_type"] != "cut"
                    or record["journey"][-1]["t"] != cut["duration_s"]):
                raise ValueError("Cut is missing its final recorded event.")
            EnvironmentConfig.from_dict(cut.get("environment"))
            if not isinstance(cut.get("instances"), list) or not isinstance(cut.get("fragments"), dict):
                raise ValueError("Cut has invalid scene state.")
        # Reject non-finite values anywhere in the stored state, including nested
        # geometry and event payloads, before restoring or publishing it.
        json.dumps(record, allow_nan=False)
        return record

    def _take_records(self, scene_id: str) -> List[Dict[str, Any]]:
        return [self._read_take_record(scene_id, path.parent.name)
                for path in sorted((self._scene_path(scene_id) / "takes").glob("*/record.json"))]

    @_scene_operation
    def list_takes(self, scene_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return this scene's attempt records, without assigning production take numbers.

        Legacy cut/journey files stay untouched. New records carry their export
        filenames and any production recording identity supplied to action().
        """
        if scene_id is None:
            slate = self._session._published_slate() if self._session else None
            if slate is None:
                return []
            scene_id = slate.scene_id
        return self._take_records(scene_id)

    @_scene_operation
    def get_take(self, recording_id: str, scene_id: Optional[str] = None) -> Dict[str, Any]:
        """Read a detached recording, including its frozen journey and final state."""
        if scene_id is None:
            slate = self._session._published_slate() if self._session else None
            if slate is None:
                raise RuntimeError("No published scene; supply scene_id.")
            scene_id = slate.scene_id
        return self._read_take_record(scene_id, recording_id)

    @staticmethod
    def _restore_take_view(session: SceneSession, record: Dict[str, Any], *, restore_live: bool = True) -> None:
        serialized = json.dumps(record, ensure_ascii=False, allow_nan=False)
        detached = json.loads(serialized)
        cut = detached["cut"]
        if EnvironmentConfig.from_dict(cut["environment"]) != session.environment:
            raise ValueError("Cut environment does not match its published baseline.")
        if restore_live:
            instances = [SceneObjectInstance.from_dict(instance) for instance in cut["instances"]]
            session.live_instances = instances
            session.fragments = deepcopy(cut["fragments"])
        session.action_time = record["action_time"]
        session.cut_time = cut["cut_time"] if record["phase"] == "complete" else None
        session.cut_state = deepcopy(cut) if record["phase"] == "complete" else None
        session.journey = [JourneyEvent.from_dict(event) for event in detached["journey"]]
        session._take_record_json = serialized
        session._take_start_json = None

    def _finish_current_attempt(self) -> None:
        if self._session is not None and (self._session.is_action or self._session.cut_pending):
            self.cut()

    @_scene_operation
    def set_environment(self, environment: EnvironmentConfig) -> None:
        """Set physical assumptions before slating the current scene.

        These settings are saved for reset and reload. This scene manager does
        not run a physics solver or change the renderer. A slated take keeps
        its environment; create a fresh scene to choose a different setup.
        """
        if self._session is None:
            raise RuntimeError("No active scene — call create_scene() first.")
        if self._session.is_slated:
            raise RuntimeError("The scene is already slated; create a fresh scene to change its environment.")
        if not isinstance(environment, EnvironmentConfig):
            raise TypeError("environment must be an EnvironmentConfig")
        self._session.environment = environment

    @_scene_operation
    def place_object(
        self,
        object_id:      str,
        world_position: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        world_rotation: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        is_destructible:bool = False,
        destruction_override: Optional[DestructionProfile] = None,
        tags: Optional[List[str]] = None,
    ) -> Optional[SceneObjectInstance]:
        """Place a VoxelObject instance in the current scene."""
        if self._session is None:
            logger.error("place_object: no active scene")
            return None
        obj = self.get_object(object_id)
        if obj is None:
            logger.error("place_object: unknown object '%s'", object_id)
            return None

        inst = SceneObjectInstance(
            object_id       = object_id,
            object_name     = obj.name,
            world_position  = world_position,
            world_rotation  = world_rotation,
            is_destructible = is_destructible,
            destruction     = destruction_override,
            tags            = tags or [],
        )
        self._session.live_instances.append(inst)
        logger.debug("Placed '%s' at %s", obj.name, world_position)
        return inst

    # ── Slate / Action / Cut ─────────────────────────────────────────────────

    @_scene_operation
    def slate(
        self,
        director: str,
        take:     int  = 1,
        notes:    str  = "",
        cameras:  Optional[List[Dict[str, Any]]] = None,
        lights:   Optional[List[Dict[str, Any]]] = None,
    ) -> SlateData:
        """
        Write the clapperboard.  Freezes the current scene state.
        Must be called before action().  Cannot be called twice for the same take.
        """
        if self._session is None:
            raise RuntimeError("No active scene — call create_scene() first.")
        self._check_baseline_take(take)
        if self._session.is_slated:
            raise RuntimeError(
                f"Scene '{self._session.scene_name}' is already slated for take {take}. "
                "Call create_scene() to start a fresh take."
            )

        slate = SlateData(
            scene_id   = self._session.scene_id,
            scene_name = self._session.scene_name,
            take       = take,
            director   = director,
            instances  = [SceneObjectInstance.from_dict(deepcopy(i.to_dict()))
                          for i in self._session.live_instances],
            cameras    = deepcopy(cameras) if cameras is not None else [],
            lights     = deepcopy(lights) if lights is not None else [],
            notes      = notes,
            environment = self._session.environment,
        )

        # Publish before freezing the session. An interrupted write must leave
        # the scene editable rather than claim that an unsaved slate exists.
        sd = self._scene_path(self._session.scene_id)
        payload = slate.to_dict()
        serialized = json.dumps(payload, ensure_ascii=False, allow_nan=False)
        write_json(sd / f"slate_{take}.json", payload)
        published_slate = self._session._capture_slate(slate, serialized)
        logger.info("🎬 SLATE — '%s' Take %d  Director: %s  (%d objects)",
                    self._session.scene_name, take, director,
                    len(self._session.live_instances))
        return published_slate

    @_scene_operation
    def action(self, *, recording_id: Optional[str] = None,
               take: Optional[Any] = None) -> float:
        """Start a distinct attempt; return its wall-clock start time.

        The production recorder/slate may supply its recording_id and take
        label. Otherwise a unique local recording ID is used; the published
        baseline's take label is retained, not incremented by a rival counter.
        """
        if self._session is None:
            raise RuntimeError("No active scene.")
        slate = self._session._published_slate()
        if slate is None:
            raise RuntimeError("Slate before calling action().")
        if self._session.cut_pending:
            raise RuntimeError("Cut is awaiting persistence; retry cut() before another Action.")
        if self._session.is_action:
            raise RuntimeError("Already rolling.")
        if take is None:
            take = slate.take
        if type(take) not in (str, int) or not str(take).strip() or len(str(take)) > 180:
            raise ValueError("Production take must be an integer or a nonempty label up to 180 characters.")
        rid = uuid.uuid4().hex if recording_id is None else recording_id
        record_path = self._take_path(slate.scene_id, rid)
        # Exclusive directory creation prevents ID reuse, even across processes.
        record_path.parent.mkdir(parents=True, exist_ok=False)
        try:
            scene_dir = self._scene_path(slate.scene_id)
            suffix = f"_{rid}"
            try:
                # Reserve the old filenames once. A crash during reservation may
                # leave an unused marker; it can never make another writer clobber
                # existing history. Later attempts use their unique identity.
                (scene_dir / f".legacy_take_{slate.take}").mkdir()
            except FileExistsError:
                pass
            else:
                if not any((scene_dir / f"{kind}_{slate.take}.json").exists() for kind in ("cut", "journey")):
                    suffix = ""
            started = time.time()
            record = {
                "schema": "pubcast.voxel-take.v1", "recording_id": rid,
                "scene_id": slate.scene_id, "baseline_slate_id": slate.slate_id,
                "baseline_take": slate.take, "take": take, "phase": "recording",
                "action_time": started,
                "exports": {kind: f"{kind}_{slate.take}{suffix}.json" for kind in ("cut", "journey")},
                "journey": [JourneyEvent(t=0.0, event_type="action").to_dict()], "cut": None,
            }
            serialized = json.dumps(record, ensure_ascii=False, allow_nan=False)
            write_json(record_path, json.loads(serialized))
        except Exception:
            # This directory was created exclusively by this attempt. Remove
            # only that empty reservation if publication never reached disk,
            # allowing an upstream recorder to retry the same ID. An existing
            # record (including an uncertain successful write) is preserved.
            try:
                record_path.parent.rmdir()
            except OSError:
                pass
            raise
        self._session.action_time = started
        self._session.cut_time = None
        self._session.cut_state = None
        self._session.journey = [JourneyEvent.from_dict(event) for event in json.loads(serialized)["journey"]]
        self._session._take_record_json = serialized
        self._session._take_start_json = serialized
        logger.info("▶  ACTION — '%s'", self._session.scene_name)
        return self._session.action_time

    @_scene_operation
    def cut(self) -> Dict[str, Any]:
        """
        Freeze once, durably publish the attempt, and return a detached summary.

        record.json owns the complete frozen payload and finalization phase.
        The separate journey/cut files are compatibility exports. Any failed
        write remains retryable from the same payload, including after restart
        once the finalizing record has reached disk. Repeated successful Cut
        returns the same result without adding events or extending duration.
        """
        if self._session is None:
            raise RuntimeError("No active scene.")
        if self._session._take_record_json is None:
            raise RuntimeError("Cannot cut before action().")
        published_slate = self._session._published_slate()
        if published_slate is None:
            raise RuntimeError("No published slate for this scene.")
        record = json.loads(self._session._take_record_json)
        if record["phase"] == "complete":
            return deepcopy(record["cut"])
        if record["phase"] == "recording":
            stopped = time.time()
            duration = max(0.0, stopped - record["action_time"])
            journey = [event.to_dict() for event in self._session.journey]
            journey.append(JourneyEvent(t=duration, event_type="cut").to_dict())
            record.update(phase="finalizing", journey=journey, cut={
                "recording_id": record["recording_id"],
                "scene_id": published_slate.scene_id,
                "scene_name": published_slate.scene_name,
                "baseline_take": published_slate.take, "take": record["take"],
                "action_time": record["action_time"], "cut_time": stopped,
                "duration_s": duration,
                "instances": [instance.to_dict() for instance in self._session.live_instances],
                "fragments": self._session.fragments,
                "event_count": len(journey),
                "environment": published_slate.environment.to_dict(),
            })
            # Serialization succeeds before any lifecycle state changes. The
            # immutable string, not the mutable public scene, owns every retry.
            serialized = json.dumps(record, ensure_ascii=False, allow_nan=False)
            record = self._validate_take_record(json.loads(serialized), record["scene_id"], record["recording_id"])
            self._session._take_record_json = serialized
            self._session.journey = [JourneyEvent.from_dict(event) for event in record["journey"]]

        path = self._take_path(record["scene_id"], record["recording_id"])
        stored = self._read_take_record(record["scene_id"], record["recording_id"])
        if stored["phase"] in {"finalizing", "complete"}:
            expected = {**record, "phase": stored["phase"]}
            if stored != expected:
                raise RuntimeError("The saved recording changed; its existing contents were preserved.")
            if stored["phase"] == "complete":
                self._restore_take_view(self._session, stored, restore_live=False)
                return deepcopy(stored["cut"])
        else:
            if self._session._take_start_json is None or stored != json.loads(self._session._take_start_json):
                raise RuntimeError("The saved recording changed; its existing contents were preserved.")
            write_json(path, record)
        scene_dir = self._scene_path(record["scene_id"])
        for kind in ("journey", "cut"):
            destination = scene_dir / record["exports"][kind]
            if not destination.resolve().is_relative_to(scene_dir.resolve()):
                raise ValueError("Recording export leaves its scene directory.")
            payload = record[kind]
            if destination.exists():
                if json.loads(destination.read_text(encoding="utf-8")) != payload:
                    raise RuntimeError(f"Existing {kind} export differs; history was preserved.")
            else:
                write_json(destination, payload)
        completed = {**record, "phase": "complete"}
        write_json(path, completed)
        self._restore_take_view(self._session, completed, restore_live=False)
        logger.info("✂  CUT — '%s' Take %s  (%.1fs)",
                    published_slate.scene_name, record["take"], record["cut"]["duration_s"])
        return deepcopy(record["cut"])

    @_scene_operation
    def reset_to_take_1(self) -> None:
        """
        Despawn all fragments, restore instances and environment from SLATE.
        This is Reset to Take 1.  Does NOT re-write the SLATE.
        """
        if self._session is None:
            raise RuntimeError("No slated scene to reset.")
        slate = self._session._published_slate()
        if slate is None:
            raise RuntimeError("No slated scene to reset.")
        self._finish_current_attempt()

        # Prepare the restore before changing live state. Public SlateData
        # fields may have been edited or the public view rebound by a reader.
        restored_instances = [
            SceneObjectInstance.from_dict(deepcopy(i.to_dict()))
            for i in slate.instances
        ]

        # Clear fragments
        self._session.fragments.clear()

        # Restore the published record and a fresh public view of it.
        self._session.live_instances = restored_instances
        self._session.environment = slate.environment
        self._session.slate = slate

        # Reset action/cut clock so a new take can begin
        self._session.action_time = None
        self._session.cut_time    = None
        self._session.cut_state   = None
        self._session.journey.clear()
        self._session._take_record_json = None
        self._session._take_start_json = None

        logger.info("⏮  Reset to Take 1 — '%s'", self._session.scene_name)

    # ── Destruction ──────────────────────────────────────────────────────────

    @_scene_operation
    def detonate(
        self,
        instance_id:  str,
        blast_origin: Optional[Tuple[float, float, float]] = None,
        seed_override:Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Detonate a scene instance.
        Logs the event (with seed) to the journey for reproducibility.
        Returns fragment list for broadcast to clients.
        """
        if self._session is None:
            raise RuntimeError("No active scene.")

        inst = next((i for i in self._session.live_instances
                     if i.instance_id == instance_id), None)
        if inst is None:
            raise ValueError(f"Instance '{instance_id}' not in scene.")

        obj = self.get_object(inst.object_id)
        if obj is None:
            raise ValueError(f"Object '{inst.object_id}' not in library.")

        origin = blast_origin or inst.world_position
        profile = inst.destruction or obj.destruction or DestructionProfile()
        if seed_override is not None:
            profile = DestructionProfile(**{**profile.to_dict(), "seed": seed_override})

        fragments = self._destructor.detonate(inst, obj, origin, profile)

        # Validate and append the fact before changing live fragments. Both use
        # the same owner lock as Cut, including direct SceneSession.log_event().
        self._session.log_event(
            "detonation",
            instance_id   = instance_id,
            object_name   = obj.name,
            blast_origin  = list(origin),
            detonation_type=profile.detonation_type.value,
            force         = profile.force,
            radius        = profile.radius,
            seed          = fragments[0]["seed"] if fragments else None,
            fragment_count= len(fragments),
        )
        self._session.fragments[instance_id] = fragments
        return fragments

    # ── Status & catalogue ───────────────────────────────────────────────────

    def status(self) -> Dict[str, Any]:
        """Return a full status snapshot for the API."""
        sess = self._session
        return {
            "objects_loaded":     len(self._objects),
            "primitives_ready":   len(list(self._prim_dir.glob("*.glb"))),
            "active_scene":       {
                "scene_id":   sess.scene_id   if sess else None,
                "scene_name": sess.scene_name if sess else None,
                "is_slated":  sess.is_slated  if sess else False,
                "is_action":  sess.is_action  if sess else False,
                "is_cut":     sess.is_cut     if sess else False,
                "recording_id": sess.recording_id,
                "cut_pending": sess.cut_pending,
                "instances":  len(sess.live_instances) if sess else 0,
                "fragments":  sum(len(v) for v in sess.fragments.values()) if sess else 0,
                "events":     len(sess.journey) if sess else 0,
                "environment": sess.environment.to_dict(),
            } if sess else None,
        }
