# PubCast AI — avatar_likeness/rerig.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""Re-rig a finished 3D character onto the canonical PubCast skeleton, so it plays our animations and takes our mocap.

Why: a downloaded or bought character arrives with its own skeleton (usually Mixamo's), its own rest pose (usually an
A-pose) and its own units. PubCast's motion, mocap retargeting and the Studio all speak one skeleton
(``skeleton.BONES``: T-pose rest, identity rest rotations, +Y up, the character facing +Z, metres). Josie's words for
the job (2026-11-30): "the entire point is I want to rig her with one of our skeletons and use our animations in our
world and our system."

Method, start to finish:

1. Read the source skin in its bind space (vertex positions and each joint's bind matrix, the inverse of its inverse
   bind matrix). That is the pose the source artist painted the weights in, so vertices and joints agree exactly.
2. Find the axes from the skeleton itself, not from the file's node transforms (exporters disagree about Y-up versus
   Z-up and about scale): up is hips to head, the character's left is right arm to left arm, forward is their cross
   product. Scale so the standing height is the height asked for, feet on the floor, pelvis over the origin.
3. Map every source joint to a canonical bone: the named Mixamo joints through ``retarget.MIXAMO_MAP`` (Sketchfab's
   numbered copies such as ``mixamorig:Spine1_03`` included); fingers, toe ends, head-top and anything else fold into
   their nearest mapped ancestor. The artist's own weights are kept and summed per canonical bone (top four kept).
4. Lay out the canonical T-pose from the source's own bone lengths (the same rules ``skeleton.fit`` uses for a
   picture), then carry every vertex into it with linear blend skinning: each bone's vertices turn about that bone's
   joint so the bone points along its canonical rest direction, then move to the canonical joint. Feet are moved, not
   turned, exactly as the picture pipeline does, so soles stay flat.
5. Write one glTF with the canonical joint names, the model's own texture and UVs, our Idle and Walk
   (``motion.default_clips``) and, when a recorded source is given, its clips retargeted as ``Mocap_<name>``.
   Where the model came from, its licence and its author go in ``asset.extras.pubcast_rerig`` so the credit travels
   with the file.

Limits, stated plainly: one textured material (a model with several is refused with the reason); no face shapes are
added or kept (a talking mouth needs ``vis_open_ah`` and is separate work); turning an A-pose arm up to the T-pose
with the artist's weights can pinch the armpit a little, which a render check shows; finger bones are folded into
the hand, so fingers do not move independently.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from . import deps, gltf_io, motion, retarget
from .skeleton import BONES, DEFORM, NAMES, REST_DIR, local_translations

EXTRAS_KEY = "pubcast_rerig"
INCH_M = 0.0254
NO_ROTATION = ("Foot_L", "Foot_R")
KEEP_HEAD = ("Neck_01", "Head")
# canonical bone -> the Mixamo short name of the joint at its far end, used to measure its length and direction
MAIN_CHILD = {"Pelvis": "Spine_01", "Spine_01": "Spine_02", "Spine_02": "Spine_03", "Spine_03": "Neck_01", "Neck_01": "Head",
              "Clavicle_L": "UpperArm_L", "UpperArm_L": "LowerArm_L", "LowerArm_L": "Hand_L",
              "Clavicle_R": "UpperArm_R", "UpperArm_R": "LowerArm_R", "LowerArm_R": "Hand_R",
              "Thigh_L": "Calf_L", "Calf_L": "Foot_L", "Thigh_R": "Calf_R", "Calf_R": "Foot_R"}
# end points for bones with no canonical child, first match wins; the fallback is a fraction of the height
END_JOINTS = {"Head": ("HeadTop_End",), "Hand_L": ("LeftHandMiddle4", "LeftHandMiddle1"),
              "Hand_R": ("RightHandMiddle4", "RightHandMiddle1")}
REQUIRED = tuple(b for b in retarget.MIXAMO_MAP if b not in ("Ball_L", "Ball_R"))
_SHORT = re.compile(r"^(?:mixamorig\d*:?)?(.*?)(?:_\d+)?$")


class RerigError(ValueError):
    """The model cannot be put on the PubCast skeleton; the message says why in plain words."""


def short_name(node_name: str) -> str:
    """``mixamorig:Spine1_03`` -> ``Spine1``; ``mixamorig:LeftLeg_00`` -> ``LeftLeg``; other names pass through."""
    m = _SHORT.match(node_name or "")
    return m.group(1) if m else (node_name or "")


@dataclass
class MotionSource:
    """A recorded animation file and which of its clips to take, for ``rerig(motion_sources=...)``.

    A bare ``bytes`` in that list means ``MotionSource(data)``: every clip, as ``Mocap_<name>``, as before.

    ``clips`` maps a clip of the file to the name it gets on the avatar (None takes every clip as ``Mocap_<name>``).
    ``replace_defaults`` lets a mapped name that is one of our own procedural clips (``Idle``) take that clip's place,
    in the same position, instead of being skipped; the walker and the Studio pick ``Idle`` by name. ``hips_from_rest``
    measures hip height from the source's standing pose (see ``retarget.retarget_clip``). ``offset_joints`` limits the
    A-pose correction to those canonical joints (None: every joint the source differs on). ``stand_clips`` names result
    clips in which the character stands in place; they get ``motion.stand_relaxed``'s planted, hip-width legs in place of
    the recording's wide stance. ``plant_clips`` names result clips whose feet are the floor contact (a crouch); each is
    shifted vertically as a whole so its lowest foot touches the height her standing feet have (``motion.plant_feet``).
    ``credit`` goes into the file
    next to the model's own credit, with the clip names it supplied."""
    data: bytes
    clips: Optional[Dict[str, str]] = None
    replace_defaults: bool = False
    hips_from_rest: bool = False
    offset_joints: Optional[Tuple[str, ...]] = None
    stand_clips: Tuple[str, ...] = ()
    plant_clips: Tuple[str, ...] = ()
    credit: Optional[Dict[str, str]] = None


@dataclass
class Rerigged:
    glb: bytes
    height_m: float
    rest: Dict[str, np.ndarray]
    vertex_count: int
    triangle_count: int
    folded: Dict[str, str] = field(default_factory=dict)     # source joint -> canonical bone it was folded into
    largest_turn_deg: Dict[str, float] = field(default_factory=dict)
    clips: List[str] = field(default_factory=list)
    report: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------------------------------------- reading

def _array(doc: Dict[str, Any], binb: bytes, index: int) -> np.ndarray:
    """An accessor as a float or int array, honouring byte strides, normalised integers and sparse-free layouts."""
    acc = doc["accessors"][index]
    if "sparse" in acc:
        raise RerigError("the model uses sparse accessors, which this importer does not read")
    view = doc["bufferViews"][acc["bufferView"]]
    dtype = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[acc["componentType"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[acc["type"]]
    item = np.dtype(dtype).itemsize * width
    stride = view.get("byteStride") or item
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    count = acc["count"]
    raw = np.frombuffer(binb, dtype=np.uint8, count=(count - 1) * stride + item, offset=start)
    rows = np.lib.stride_tricks.as_strided(raw, shape=(count, item), strides=(stride, 1))
    out = np.ascontiguousarray(rows).view(dtype).reshape(count, width)
    if acc.get("normalized"):
        out = out.astype(np.float64) / float(np.iinfo(dtype).max)
    return out if width > 1 else out.reshape(-1)


def _texture_rgba(doc: Dict[str, Any], binb: bytes, material: Dict[str, Any]) -> np.ndarray:
    Image = deps.require("PIL.Image", "Pillow")
    tex = (material.get("pbrMetallicRoughness") or {}).get("baseColorTexture")
    factor = np.array((material.get("pbrMetallicRoughness") or {}).get("baseColorFactor", [1, 1, 1, 1]), float)
    if tex is None:
        # an untextured model: a 4x4 swatch of its base colour keeps the writer's one-texture layout
        rgba = np.tile((np.clip(factor, 0, 1) * 255).astype(np.uint8), (4, 4, 1))
        return rgba
    image = doc["images"][doc["textures"][tex["index"]]["source"]]
    if "bufferView" not in image:
        raise RerigError("the model's texture is a separate file; pack it into the GLB first")
    view = doc["bufferViews"][image["bufferView"]]
    raw = binb[view.get("byteOffset", 0): view.get("byteOffset", 0) + view["byteLength"]]
    rgba = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA")).astype(np.float64)
    rgba[..., :3] *= np.clip(factor[:3], 0, 1)
    # the source material is opaque; the writer uses alpha masking, so make every texel solid
    rgba[..., 3] = 255
    return rgba.astype(np.uint8)


def _read(glb: bytes) -> Dict[str, Any]:
    doc, binb = gltf_io.read_glb(glb)
    if not doc.get("skins"):
        raise RerigError("the model has no skeleton (no skin); rig it first, or build it from a picture instead")
    skin = doc["skins"][0]
    skinned = [n for n in doc["nodes"] if "mesh" in n and n.get("skin") == 0]
    if not skinned:
        raise RerigError("no mesh in the model is attached to its skeleton")
    prims = [p for n in skinned for p in doc["meshes"][n["mesh"]]["primitives"]]
    materials = {p.get("material") for p in prims}
    pos, uv, joints, weights, faces = [], [], [], [], []
    base = 0
    for p in prims:
        a = p["attributes"]
        for need in ("POSITION", "JOINTS_0", "WEIGHTS_0"):
            if need not in a:
                raise RerigError(f"a mesh part has no {need}, so it is not skinned to the skeleton")
        if p.get("mode", 4) != 4:
            raise RerigError("the model has a mesh part that is not triangles")
        P = _array(doc, binb, a["POSITION"]).astype(np.float64)
        pos.append(P)
        uv.append(_array(doc, binb, a["TEXCOORD_0"]).astype(np.float64) if "TEXCOORD_0" in a else np.zeros((len(P), 2)))
        joints.append(_array(doc, binb, a["JOINTS_0"]).astype(np.int64))
        weights.append(_array(doc, binb, a["WEIGHTS_0"]).astype(np.float64))
        idx = _array(doc, binb, p["indices"]).astype(np.int64).reshape(-1, 3) if "indices" in p else np.arange(len(P)).reshape(-1, 3)
        faces.append(idx + base)
        base += len(P)
    ibm = _array(doc, binb, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    bind = np.linalg.inv(ibm)
    nodes = doc["nodes"]
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    names = [nodes[j].get("name", f"joint{j}") for j in skin["joints"]]
    skin_parent = {}
    for k, j in enumerate(skin["joints"]):
        p = parent.get(j)
        while p is not None and p not in skin["joints"]:
            p = parent.get(p)
        skin_parent[k] = skin["joints"].index(p) if p is not None else None
    mat_index = next(iter(materials))
    material = doc["materials"][mat_index] if mat_index is not None and doc.get("materials") else {}
    if len(materials) > 1:
        # checked after the skeleton (in rerig) so a non-humanoid is told the more basic reason first
        material = {}
    tex = (material.get("pbrMetallicRoughness") or {}).get("baseColorTexture")
    wrap_repeat = False
    if tex is not None:
        sampler = doc["textures"][tex["index"]].get("sampler")
        if sampler is not None:
            smp = doc["samplers"][sampler]
            wrap_repeat = smp.get("wrapS", 10497) == 10497 or smp.get("wrapT", 10497) == 10497
        else:
            wrap_repeat = True
    return {"doc": doc, "pos": np.concatenate(pos), "uv": np.concatenate(uv), "joints": np.concatenate(joints),
            "weights": np.concatenate(weights), "faces": np.concatenate(faces), "bind": bind, "names": names,
            "skin_parent": skin_parent, "atlas": _texture_rgba(doc, binb, material), "wrap_repeat": wrap_repeat,
            "material_count": len(materials),
            "credit": dict((doc.get("asset") or {}).get("extras") or {})}


# ------------------------------------------------------------------------------------------------------ the mapping

def _canonical_of(src: Dict[str, Any]) -> Tuple[Dict[int, str], Dict[str, int], Dict[str, str]]:
    """(source joint -> canonical deform bone that takes its weights, canonical bone -> source joint, folded report)."""
    reverse = {mix: canon for canon, mix in retarget.MIXAMO_MAP.items()}
    shorts = [short_name(n) for n in src["names"]]
    found: Dict[str, int] = {}
    for k, s in enumerate(shorts):
        canon = reverse.get(s)
        if canon is not None and canon not in found:
            found[canon] = k
    missing = [retarget.MIXAMO_MAP[b] for b in REQUIRED if b not in found]
    if missing:
        raise RerigError("the skeleton is not a Mixamo-style humanoid; it has no joint named " + ", ".join(missing[:6])
                         + (" ..." if len(missing) > 6 else ""))
    deform = set(DEFORM)
    weight_bone: Dict[int, str] = {}
    folded: Dict[str, str] = {}
    for k in range(len(shorts)):
        j: Optional[int] = k
        while j is not None:
            canon = reverse.get(shorts[j])
            if canon is not None and found.get(canon) == j:
                if canon not in deform:                       # Ball/Toe carry no weights: their vertices go to the foot
                    canon = "Foot_" + canon[-1]
                weight_bone[k] = canon
                break
            j = src["skin_parent"].get(j)
        if k not in weight_bone:
            weight_bone[k] = "Pelvis"                         # joints above the hips (an exporter's root) move with the pelvis
        if reverse.get(shorts[k]) is None or found.get(reverse[shorts[k]]) != k:
            folded[src["names"][k]] = weight_bone[k]
    return weight_bone, found, folded


def _frame(P: Dict[str, np.ndarray]) -> np.ndarray:
    up = P["Head"] - P["Pelvis"]
    up /= np.linalg.norm(up)
    left = P["UpperArm_L"] - P["UpperArm_R"]
    left = left - (left @ up) * up
    if np.linalg.norm(left) < 1e-9:
        raise RerigError("the left and right arms are in the same place, so the model's left cannot be found")
    left /= np.linalg.norm(left)
    fwd = np.cross(left, up)
    return np.stack([left, up, fwd])                         # rows: bind-space vector -> PubCast axes


def _arc(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), float(a @ b)
    if c > 1 - 1e-9:
        return np.eye(3)
    if c < -1 + 1e-9:
        axis = np.cross(a, [0.0, 0.0, 1.0]) if abs(a[2]) < 0.9 else np.cross(a, [1.0, 0.0, 0.0])
        axis /= np.linalg.norm(axis)
        return 2 * np.outer(axis, axis) - np.eye(3)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx * (1.0 / (1.0 + c))


# -------------------------------------------------------------------------------------------------------- the build

def rerig(glb: bytes, *, height_m: float, name: str = "avatar", credit: Optional[Dict[str, Any]] = None,
          motion_sources: Optional[List[Any]] = None, lit: bool = True, relaxed_idle: bool = False) -> Rerigged:
    """Put a Mixamo-rigged GLB on the PubCast skeleton. ``height_m`` is the standing height to scale to.

    ``motion_sources``: recorded GLBs whose clips are retargeted onto the result, as ``bytes`` (every clip as
    ``Mocap_<name>``) or as a ``MotionSource`` (chosen clips under chosen names). Mixamo, Unreal-style and Rigify bone
    names are understood (``retarget.NAMINGS``); T-pose and A-pose sources both work (``retarget.source_rest_offsets``).
    A clip name seen twice keeps the first, unless the ``MotionSource`` says its clip replaces a default one.

    ``relaxed_idle``: use ``motion.make_relaxed_idle`` (weight shift, soft knees and elbows, breathing) as ``Idle`` instead
    of the stiff T-pose-derived ``motion.make_idle``."""
    if not (0.15 <= height_m <= 6.1):
        raise RerigError("height must be between 0.15 m and 6.1 m")
    src = _read(glb)
    weight_bone, found, folded = _canonical_of(src)
    if src["material_count"] > 1:
        raise RerigError(f"the model uses {src['material_count']} materials; this importer keeps one textured material")
    bind_pos = {k: src["bind"][k][:3, 3] for k in range(len(src["names"]))}
    shorts = [short_name(n) for n in src["names"]]

    # axes and scale, from the skeleton
    P0 = {canon: bind_pos[k] for canon, k in found.items()}
    M = _frame(P0)
    V = src["pos"] @ M.T
    lo, hi = V[:, 1].min(), V[:, 1].max()
    s = height_m / max(1e-12, hi - lo)
    pelvis = P0["Pelvis"] @ M.T
    offset = np.array([-pelvis[0], -lo, -pelvis[2]])
    V = (V + offset) * s
    to_pc = lambda x: (x @ M.T + offset) * s                 # noqa: E731 - bind point -> PubCast metres
    D = {canon: to_pc(bind_pos[k]) for canon, k in found.items()}          # the joints as the model stands
    D["Root"] = np.array([0.0, 0.0, 0.0])

    # the artist's weights, summed per canonical bone, top four kept
    J, W = src["joints"], src["weights"]
    W = W / np.maximum(W.sum(axis=1, keepdims=True), 1e-12)
    index = {n: i for i, n in enumerate(NAMES)}
    canon_of_joint = np.array([index[weight_bone[k]] for k in range(len(src["names"]))])
    dense = np.zeros((len(V), len(NAMES)))
    for c in range(4):
        np.add.at(dense, (np.arange(len(V)), canon_of_joint[J[:, c]]), W[:, c])
    top = np.argsort(-dense, axis=1)[:, :4]
    tw = np.take_along_axis(dense, top, axis=1)
    tw = tw / np.maximum(tw.sum(axis=1, keepdims=True), 1e-12)
    owner = top[:, 0]                                           # the bone that moves each vertex most

    def joint_point(options: Tuple[str, ...], start: np.ndarray, expect: np.ndarray) -> Optional[np.ndarray]:
        """A named end joint, but only if its bind matrix is real. Exporters often leave leaf joints (HeadTop_End,
        finger and toe tips) with an identity bind matrix, which puts them at the origin: such a point is refused
        when it is too close to the bone or lies behind the way the bone should point."""
        for k, sn in enumerate(shorts):
            if sn in options:
                pt = to_pc(bind_pos[k])
                d = pt - start
                if np.linalg.norm(d) > 0.01 * height_m and float(d @ expect) > 0.3 * np.linalg.norm(d):
                    return pt
        return None

    def mesh_tip(bone: str, start: np.ndarray, direction: np.ndarray) -> np.ndarray:
        """The farthest point of the bone's own vertices along ``direction`` (the top of the head, a fingertip)."""
        own = V[owner == index[bone]]
        if not len(own):
            return start + direction * 0.06 * height_m
        reach = (own - start) @ direction
        return start + direction * float(reach.max())

    ends: Dict[str, np.ndarray] = {}
    up_dir = D["Head"] - D["Neck_01"]
    up_dir /= max(1e-12, np.linalg.norm(up_dir))
    ends["Head"] = joint_point(END_JOINTS["Head"], D["Head"], up_dir)
    if ends["Head"] is None:
        ends["Head"] = mesh_tip("Head", D["Head"], up_dir)
    for side in ("L", "R"):
        forearm = D[f"Hand_{side}"] - D[f"LowerArm_{side}"]
        forearm /= max(1e-12, np.linalg.norm(forearm))
        tip = joint_point(END_JOINTS[f"Hand_{side}"], D[f"Hand_{side}"], forearm)
        ends[f"Hand_{side}"] = tip if tip is not None else mesh_tip(f"Hand_{side}", D[f"Hand_{side}"], forearm)
    fwd = np.array([0.0, 0.0, 1.0])
    for side in ("L", "R"):
        if f"Ball_{side}" not in D or float((D[f"Ball_{side}"] - D[f"Foot_{side}"]) @ fwd) <= 0:
            D[f"Ball_{side}"] = D[f"Foot_{side}"] + fwd * 0.05 * height_m
        toe = joint_point(("LeftToe_End",) if side == "L" else ("RightToe_End",), D[f"Ball_{side}"], fwd)
        D[f"Toe_{side}"] = toe if toe is not None else mesh_tip(f"Foot_{side}", D[f"Ball_{side}"], fwd)

    # bone lengths, then the canonical T-pose laid out by the same rules as skeleton.fit
    L: Dict[str, float] = {b: max(0.005, float(np.linalg.norm(D[c] - D[b]))) for b, c in MAIN_CHILD.items()}
    for b, e in ends.items():
        L[b] = max(0.005, float(np.linalg.norm(e - D[b])))
    for side in ("L", "R"):
        foot_len = max(0.03, float(np.linalg.norm((D[f"Toe_{side}"] - D[f"Foot_{side}"])[[0, 2]])))
        L[f"Foot_{side}"], L[f"Ball_{side}"] = 0.6 * foot_len, 0.4 * foot_len
    R: Dict[str, np.ndarray] = {"Root": np.zeros(3), "Pelvis": np.array([0.0, D["Pelvis"][1], 0.0])}
    for joint, parent in BONES:
        if parent is None or joint == "Pelvis":
            continue
        side = 1.0 if joint.endswith("_L") else -1.0
        if joint in ("Spine_01", "Spine_02", "Spine_03", "Neck_01", "Head"):
            R[joint] = R[parent] + REST_DIR[parent] * L[parent]
        elif joint.startswith("Clavicle"):
            R[joint] = np.array([side * abs(D[joint][0]), D["UpperArm_" + joint[-1]][1], 0.0])
        elif joint.startswith("UpperArm"):
            R[joint] = np.array([side * abs(D[joint][0]), R["Clavicle_" + joint[-1]][1], 0.0])
        elif joint.startswith("Thigh"):
            R[joint] = np.array([side * abs(D[joint][0]), R["Pelvis"][1], 0.0])
        else:
            R[joint] = R[parent] + REST_DIR[parent] * L[parent]

    # each deform bone's turn from the model's pose into the T-pose
    turn: Dict[str, np.ndarray] = {}
    largest: Dict[str, float] = {}
    for bone in DEFORM:
        if bone in NO_ROTATION:
            turn[bone] = np.eye(3)
            continue
        if bone in KEEP_HEAD:
            continue                                          # set after the spine, below
        tip = D[MAIN_CHILD[bone]] if bone in MAIN_CHILD else ends[bone]
        d = tip - D[bone]
        turn[bone] = np.eye(3) if np.linalg.norm(d) < 1e-9 else _arc(d, REST_DIR[bone])
        largest[bone] = round(float(np.degrees(np.arccos(np.clip((np.trace(turn[bone]) - 1) / 2, -1, 1)))), 1)
    for bone in KEEP_HEAD:
        # A neck leans forward in any natural pose; straightening it would tip the face up to the ceiling. The neck and
        # head turn with the chest instead, so the face keeps the angle the artist gave it.
        turn[bone] = turn["Spine_03"]
        largest[bone] = largest["Spine_03"]

    # linear blend skinning into the T-pose
    baked = np.zeros_like(V)
    for c in range(4):
        for bi in np.unique(top[:, c]):
            bone = NAMES[bi]
            sel = (top[:, c] == bi) & (tw[:, c] > 0)
            if not sel.any() or bone not in turn:
                continue
            baked[sel] += tw[sel, c:c + 1] * (R[bone] + (V[sel] - D[bone]) @ turn[bone].T)
    shift = -float(baked[:, 1].min())
    baked[:, 1] += shift
    rest = {n: (v.copy() if n == "Root" else v + np.array([0.0, shift, 0.0])) for n, v in R.items()}
    # Straightening the spine and lifting the arms changes the standing height a little (about 1 % on a typical
    # model); scale once more so the avatar is exactly the height asked for, as avatar_imports requires.
    fix = height_m / max(1e-12, float(baked[:, 1].max()))
    baked *= fix
    rest = {n: v * fix for n, v in rest.items()}
    local = local_translations(rest)
    ibm = np.tile(np.eye(4, dtype=np.float32), (len(NAMES), 1, 1))
    for n in NAMES:
        ibm[index[n], :3, 3] = -rest[n]

    clips = motion.default_clips(rest, local, list(NAMES))
    if relaxed_idle:
        clips[[c.name for c in clips].index("Idle")] = motion.make_relaxed_idle(rest, local, list(NAMES))
    taken = {c.name for c in clips}
    defaults = {c.name for c in clips}
    motion_credits: List[Dict[str, Any]] = []
    for item in motion_sources or []:
        ms = item if isinstance(item, MotionSource) else MotionSource(item)
        source = retarget.SourceRig(ms.data)
        offsets = retarget.source_rest_offsets(source)
        if ms.offset_joints is not None:
            offsets = {j: q for j, q in offsets.items() if j in ms.offset_joints}
        wanted = ms.clips if ms.clips is not None else {c: "Mocap_" + re.sub(r"[^A-Za-z0-9_]+", "_", c) for c in sorted(source.clips)}
        supplied: List[str] = []
        for clip, clip_name in wanted.items():
            if clip not in source.clips:
                raise RerigError(f"the motion source has no clip named {clip!r}")
            if clip_name in taken and not (ms.replace_defaults and clip_name in defaults):
                continue
            made = retarget.retarget_clip(source, clip, rest, local, name=clip_name, rest_offsets=offsets,
                                          hips_from_rest=ms.hips_from_rest)
            if clip_name in ms.stand_clips:
                made = motion.stand_relaxed(made, local)
            if clip_name in ms.plant_clips:
                made = motion.plant_feet(made, local)
            if clip_name in defaults:
                clips[[c.name for c in clips].index(clip_name)] = made
                defaults.discard(clip_name)
            else:
                clips.append(made)
            taken.add(clip_name)
            supplied.append(clip_name)
        if ms.credit and supplied:
            motion_credits.append({**ms.credit, "clips": supplied})

    measured = float(baked[:, 1].max() - baked[:, 1].min())
    record = {"kind": "rerigged_model", "clips": [c.name for c in clips], "skeleton": "PubCast canonical (modules/avatar_likeness/skeleton.py)",
              "height_m": round(measured, 4), "source_credit": src["credit"], "credit": dict(credit or {}),
              "folded_joints": len(folded), "converter": "modules/avatar_likeness/rerig.py"}
    if motion_credits:
        record["motion_credits"] = motion_credits
    out = gltf_io.write_glb(baked.astype(np.float32), src["uv"].astype(np.float32), src["faces"].astype(np.int64),
                            top.astype(np.uint16), tw.astype(np.float32), local, ibm, src["atlas"], clips, record,
                            name=name, unlit=not lit, extras_key=EXTRAS_KEY, wrap_repeat=src["wrap_repeat"])
    return Rerigged(glb=out, height_m=measured, rest=rest, vertex_count=len(baked), triangle_count=len(src["faces"]),
                    folded=folded, largest_turn_deg=largest, clips=[c.name for c in clips],
                    report={"scale": s, "axes_rows_left_up_forward": M.round(4).tolist(), "floor_shift_m": round(shift, 4)})


__all__ = ["rerig", "Rerigged", "MotionSource", "RerigError", "short_name", "EXTRAS_KEY"]
