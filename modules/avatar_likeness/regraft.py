# PubCast AI — avatar_likeness/regraft.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""Put one GLB's vertex positions and normals into another GLB that has the same mesh, keeping everything else.

Why: ``WalkingGirl_FaceStudy.glb`` is Josie's preferred edit of the Walking girl's face. It was made by moving vertices
of ``WalkingGirl.glb`` (handoffs/installed/WALKING_GIRL_FACE_STUDY_2026-11-30.md: the only bytes that differ are in the
POSITION and NORMAL buffers). When the original gets new animations (2026-12-01), the variant has to get the same ones
without its face being touched or rebuilt. Rebuilding it from the source model would lose the edit; this takes the
rebuilt original and lays the variant's own vertex data over it.

What it guarantees, and refuses otherwise (``RegraftError``):

* the recipient and donor have the same vertex count and the same indices, UVs, joints and weights, byte for byte, so each
  donor vertex is the same vertex of the same mesh;
* the POSITION and NORMAL accessors describe the same shape in both (type, count, component type, bounds), so the
  recipient's JSON stays valid as it is;
* nothing outside those two buffers' bytes in the recipient changes: animations, skin, textures, credits and the JSON
  chunk are the recipient's own.
"""
from __future__ import annotations

import struct
from typing import Any, Dict, List, Sequence, Tuple

from . import gltf_io

_JSON, _BIN = 0x4E4F534A, 0x004E4942


class RegraftError(ValueError):
    """The two files do not have the same mesh, or the vertex data cannot be laid over without rewriting the file."""


def _bin_chunk_start(data: bytes) -> int:
    """Offset in ``data`` of the first byte of the BIN chunk's payload."""
    magic, version, length = struct.unpack_from("<III", data, 0)
    off = 12
    while off + 8 <= min(len(data), length):
        clen, ctype = struct.unpack_from("<II", data, off)
        if ctype == _BIN:
            return off + 8
        off += 8 + clen
    raise RegraftError("GLB has no binary chunk")


def _primitive(doc: Dict[str, Any], who: str) -> Dict[str, Any]:
    meshes = doc.get("meshes") or []
    if len(meshes) != 1 or len(meshes[0].get("primitives", [])) != 1:
        raise RegraftError(f"{who} must have exactly one mesh with one primitive")
    return meshes[0]["primitives"][0]


def _span(doc: Dict[str, Any], index: int) -> Tuple[int, int]:
    """(offset inside the binary chunk, byte length) of an accessor's data; refuses interleaved or sparse data."""
    acc = doc["accessors"][index]
    if "sparse" in acc:
        raise RegraftError("sparse accessors are not supported")
    view = doc["bufferViews"][acc["bufferView"]]
    if view.get("byteStride"):
        raise RegraftError("interleaved vertex data is not supported")
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[acc["type"]] * {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}[acc["componentType"]]
    return view.get("byteOffset", 0) + acc.get("byteOffset", 0), acc["count"] * width


def graft_vertex_data(recipient: bytes, donor: bytes, attributes: Sequence[str] = ("POSITION", "NORMAL")) -> bytes:
    """``recipient`` with the donor's ``attributes`` (default POSITION and NORMAL) in place of its own."""
    rdoc, rbin = gltf_io.read_glb(recipient)
    ddoc, dbin = gltf_io.read_glb(donor)
    rprim, dprim = _primitive(rdoc, "the recipient"), _primitive(ddoc, "the donor")
    if set(rprim["attributes"]) != set(dprim["attributes"]) or rprim.get("indices") is None or dprim.get("indices") is None:
        raise RegraftError("the two meshes do not carry the same vertex attributes")
    wanted = list(attributes)
    for name in wanted:
        if name not in rprim["attributes"]:
            raise RegraftError(f"the mesh has no {name} attribute")
    # everything that is not being replaced must already be identical, so a donor vertex is the recipient's same vertex
    rest: List[Tuple[str, int, int]] = [(n, rprim["attributes"][n], dprim["attributes"][n])
                                        for n in rprim["attributes"] if n not in wanted]
    rest.append(("indices", rprim["indices"], dprim["indices"]))
    for name, ri, di in rest:
        ro, rl = _span(rdoc, ri)
        do, dl = _span(ddoc, di)
        if rdoc["accessors"][ri]["count"] != ddoc["accessors"][di]["count"] or rbin[ro:ro + rl] != dbin[do:do + dl]:
            raise RegraftError(f"{name} differs between the two files: they are not the same mesh")
    out = bytearray(recipient)
    base = _bin_chunk_start(recipient)
    for name in wanted:
        ri, di = rprim["attributes"][name], dprim["attributes"][name]
        if rdoc["accessors"][ri] != ddoc["accessors"][di]:
            raise RegraftError(f"{name} is described differently (type, count or bounds), which would need the JSON rewritten")
        ro, rl = _span(rdoc, ri)
        do, dl = _span(ddoc, di)
        if rl != dl:
            raise RegraftError(f"{name} has a different size in the two files")
        out[base + ro: base + ro + rl] = dbin[do:do + dl]
    result = bytes(out)
    check_doc, check_bin = gltf_io.read_glb(result)
    if check_doc != rdoc or len(check_bin) != len(rbin) or len(result) != len(recipient):
        raise RegraftError("the result does not keep the recipient's structure")          # cannot happen; guarded anyway
    return result


__all__ = ["graft_vertex_data", "RegraftError"]
