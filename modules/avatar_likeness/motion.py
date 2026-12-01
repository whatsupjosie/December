# PubCast AI — avatar_likeness/motion.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""Motion for a freshly built avatar: the Idle and Walk clips the Studio player looks for, and a retargeter that
carries a recorded clip from another rig onto this one.

Why it is here and not a separate file of canned keyframes: every number depends on the avatar. A toddler's legs
are 0.23 m long and an adult's 0.75 m, so the cadence, the knee bend and the bob scale with the skeleton the picture
produced. The clips are plain rotations on the canonical joints (rest = T-pose, identity rotations), so they play on
any avatar from this package and on the Xbot-style mannequin names the mocap code already uses.

Clip names are the ones ``static/world_walk_glb.js`` matches: /walk/i and /idle|stand|breath/i.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

FPS = 24
Quat = np.ndarray  # (4,) x, y, z, w


def q_axis(axis: Tuple[float, float, float], deg: float) -> Quat:
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    h = math.radians(deg) / 2.0
    return np.array([*(a * math.sin(h)), math.cos(h)])


def q_mul(a: Quat, b: Quat) -> Quat:
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz])


X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
ARM_DOWN_DEG = 78.0           # arms hang a little away from the body so they clear the torso shell
STANCE_ABDUCT_DEG = 2.4       # relaxed standing: each leg turned this far out from the hip, so the feet are about a hip width apart


@dataclass
class Clip:
    name: str
    duration: float
    times: np.ndarray                                   # (T,) seconds
    rotations: Dict[str, np.ndarray] = field(default_factory=dict)      # joint -> (T, 4)
    translations: Dict[str, np.ndarray] = field(default_factory=dict)   # joint -> (T, 3), absolute local translation


def q_from_matrix(m: np.ndarray) -> Quat:
    t = float(np.trace(m))
    if t > 0:
        r = math.sqrt(1.0 + t) * 2
        q = np.array([(m[2, 1] - m[1, 2]) / r, (m[0, 2] - m[2, 0]) / r, (m[1, 0] - m[0, 1]) / r, 0.25 * r])
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        r = math.sqrt(1.0 + m[i, i] - m[j, j] - m[k, k]) * 2
        q = np.zeros(4)
        q[i], q[3] = 0.25 * r, (m[k, j] - m[j, k]) / r
        q[j], q[k] = (m[j, i] + m[i, j]) / r, (m[k, i] + m[i, k]) / r
    return q / np.linalg.norm(q)


def _rest_pose_rotations(joints: List[str], drawn: Optional[Dict[str, Quat]] = None) -> Dict[str, Quat]:
    """The pose clips start from. ``drawn`` is the pose in the picture (so the avatar at rest looks like the artwork);
    without it the arms hang by the sides, which is what a character drawn in a T-pose wants."""
    base = {j: np.array([0.0, 0.0, 0.0, 1.0]) for j in joints}
    if drawn is not None:
        for j, q in drawn.items():
            if j in base:
                base[j] = np.asarray(q, float)
        return base
    base["UpperArm_L"] = q_axis(Z, -ARM_DOWN_DEG)        # +X toward -Y
    base["UpperArm_R"] = q_axis(Z, +ARM_DOWN_DEG)        # -X toward -Y
    return base


def leg_length(rest: Dict[str, np.ndarray]) -> float:
    return float(np.linalg.norm(rest["Thigh_L"] - rest["Calf_L"]) + np.linalg.norm(rest["Calf_L"] - rest["Foot_L"]))


def make_walk(rest: Dict[str, np.ndarray], local: Dict[str, np.ndarray], joints: List[str], drawn: Optional[Dict[str, Quat]] = None) -> Clip:
    leg = leg_length(rest)
    period = float(np.clip(1.05 * math.sqrt(leg / 0.75), 0.6, 1.3))
    n = int(round(period * FPS))
    times = np.arange(n + 1) / FPS * (period / (n / FPS))
    base = _rest_pose_rotations(joints, drawn)
    rot = {j: np.tile(base[j], (n + 1, 1)) for j in joints}
    pelvis_rest = local["Pelvis"].copy()
    trans = {"Pelvis": np.tile(pelvis_rest, (n + 1, 1))}
    for k in range(n + 1):
        t = k / n
        ph = 2 * math.pi * t
        for side, phi in (("L", 0.0), ("R", math.pi)):
            fwd = math.sin(ph + phi)                       # +1 = leg furthest forward
            th = -28.0 * fwd                               # forward swing is a negative turn about X
            knee = 4.0 + 38.0 * max(0.0, math.cos(ph + phi))
            rot[f"Thigh_{side}"][k] = q_mul(q_axis(X, th), base[f"Thigh_{side}"])
            rot[f"Calf_{side}"][k] = q_mul(q_axis(X, knee), base[f"Calf_{side}"])
            rot[f"Foot_{side}"][k] = q_axis(X, -0.6 * (th + knee))
            # a hanging arm swings back (positive turn about X) when the leg on its own side is forward
            rot[f"UpperArm_{side}"][k] = q_mul(q_axis(X, 18.0 * fwd), base[f"UpperArm_{side}"])
            # the elbow bends the forearm forward (+Z): about the bone-local Y, with the sign set by which way the bone points
            bend = 14.0 + 12.0 * max(0.0, -fwd)
            rot[f"LowerArm_{side}"][k] = q_mul(q_axis(Y, -bend if side == "L" else bend), base[f"LowerArm_{side}"])
        rot["Pelvis"][k] = q_mul(q_axis(Y, 5.0 * math.sin(ph)), q_axis(Z, 2.5 * math.sin(ph)))
        rot["Spine_02"][k] = q_axis(Y, -4.0 * math.sin(ph))
        rot["Head"][k] = q_axis(Y, 3.0 * math.sin(ph))
        trans["Pelvis"][k] = pelvis_rest + np.array([0.012 * leg * math.sin(ph), -0.035 * leg * (0.5 + 0.5 * math.cos(2 * ph)), 0.0])
    # the loop closes: last key equals the first
    for j in rot:
        rot[j][-1] = rot[j][0]
    trans["Pelvis"][-1] = trans["Pelvis"][0]
    return Clip("Walk", float(times[-1]), times, rot, trans)


def make_idle(rest: Dict[str, np.ndarray], local: Dict[str, np.ndarray], joints: List[str], drawn: Optional[Dict[str, Quat]] = None) -> Clip:
    period = 4.0
    n = int(period * 12)
    times = np.arange(n + 1) / 12.0
    base = _rest_pose_rotations(joints, drawn)
    rot = {j: np.tile(base[j], (n + 1, 1)) for j in joints}
    for k in range(n + 1):
        ph = 2 * math.pi * k / n
        rot["Spine_03"][k] = q_axis(X, -1.2 * math.sin(ph))
        rot["Spine_01"][k] = q_axis(X, 0.5 * math.sin(ph))
        rot["Head"][k] = q_mul(q_axis(Y, 2.0 * math.sin(ph * 0.5)), q_axis(X, 0.8 * math.sin(ph + 0.6)))
        for side in ("L", "R"):
            rot[f"UpperArm_{side}"][k] = q_mul(q_axis(X, 0.8 * math.sin(ph + 0.4)), base[f"UpperArm_{side}"])
            rot[f"LowerArm_{side}"][k] = q_mul(q_axis(Y, -6.0 if side == "L" else 6.0), base[f"LowerArm_{side}"])
    for j in rot:
        rot[j][-1] = rot[j][0]
    return Clip("Idle", float(times[-1]), times, rot, {})


def _q_conj(q: Quat) -> Quat:
    return np.array([-q[0], -q[1], -q[2], q[3]])


def make_relaxed_idle(rest: Dict[str, np.ndarray], local: Dict[str, np.ndarray], joints: List[str],
                      drawn: Optional[Dict[str, Quat]] = None) -> Clip:
    """A relaxed standing idle for a person, 6 seconds, looping: ``Idle`` for characters that should stand like one.

    ``make_idle`` is a stiff sway around a T-pose-derived stance (legs dead straight and together, arms held a little
    away from the body, elbows nearly straight), which reads as a mannequin. This one stands the way people do:

    * contrapposto: the weight rolls slowly from one leg to the other (the whole loop is one slow shift each way). The
      standing leg is straight, the free leg's knee goes soft, the pelvis rolls a couple of degrees and the shoulders
      roll the other way;
    * the feet stay where they are: each thigh cancels the pelvis's roll and each foot is turned back flat, so
      nothing slides or tilts, and the hips never move off their rest height;
    * feet about a hip width apart, not together and not planted wide;
    * breathing: the chest and collarbones rise and settle every three seconds, and the arms ride on it;
    * arms hang in front of the hips with softly bent elbows and palms toward the thighs, not held out;
    * the head drifts a few degrees and the neck follows a little.

    Every angle is small on purpose; the loop closes exactly (first frame equals last). ``drawn`` is accepted so it can
    stand in for ``make_idle`` and is used only as the arms' starting pose when a picture's own arm pose is given."""
    period, fps = 6.0, 12
    n = int(period * fps)
    times = np.arange(n + 1) / float(fps)
    ident = np.array([0.0, 0.0, 0.0, 1.0])
    base = {j: ident.copy() for j in joints}
    base["UpperArm_L"] = q_axis(Z, -76.0)            # +X toward -Y: 14 degrees off vertical, clear of the hips
    base["UpperArm_R"] = q_axis(Z, +76.0)
    if drawn is not None:
        for j in ("UpperArm_L", "UpperArm_R", "LowerArm_L", "LowerArm_R"):
            if j in drawn:
                base[j] = np.asarray(drawn[j], float)
    rot = {j: np.tile(base[j], (n + 1, 1)) for j in joints}

    def smooth(x: float) -> float:                   # 0..1 with zero slope at both ends
        x = min(1.0, max(0.0, x))
        return x * x * (3 - 2 * x)

    for k in range(n + 1):
        ph = 2 * math.pi * (k % n) / n               # one full loop
        sway = math.sin(ph)                          # + : weight on her left leg (+X)
        breath = math.sin(2 * ph - 0.4)              # every 3 s
        drift = math.sin(ph + 1.1)
        # pelvis: roll toward the standing leg's side up, a little yaw
        roll = 2.8 * sway
        r_pelvis = q_mul(q_axis(Y, 1.4 * math.sin(ph + 0.5)), q_axis(Z, roll))
        rot["Pelvis"][k] = r_pelvis
        # spine: shoulders roll the other way, a quiet counter-yaw, and breathing
        rot["Spine_01"][k] = q_mul(q_axis(Z, -0.55 * roll), q_axis(X, 0.3 * breath))
        rot["Spine_02"][k] = q_mul(q_axis(Y, -0.8 * math.sin(ph + 0.5)), q_mul(q_axis(Z, -0.5 * roll), q_axis(X, -0.7 * breath)))
        rot["Spine_03"][k] = q_mul(q_axis(Z, -0.35 * roll), q_axis(X, -0.9 * breath))
        rot["Neck_01"][k] = q_mul(q_axis(Y, 1.4 * drift), q_axis(Z, 0.5 * roll))
        rot["Head"][k] = q_mul(q_axis(Y, 2.6 * drift), q_mul(q_axis(X, 0.9 * math.sin(ph * 2 + 0.3)), q_axis(Z, 0.8 * math.sin(ph + 2.0) + 0.4 * roll)))
        # collarbones rise with each breath
        rot["Clavicle_L"][k] = q_axis(Z, 0.9 * breath - 0.4 * roll)
        rot["Clavicle_R"][k] = q_axis(Z, -0.9 * breath + 0.4 * roll)
        # arms: forward of the hips, soft elbows, palms toward the thighs; they ride the breath and the shift
        for side, sg, w in (("L", 1.0, sway), ("R", -1.0, -sway)):
            fwd = -4.5 - 1.2 * breath - 0.8 * w      # swing forward of the body (about the side-to-side axis)
            rot[f"UpperArm_{side}"][k] = q_mul(q_axis(X, fwd), q_mul(q_axis(Z, -sg * 0.6 * breath), base[f"UpperArm_{side}"]))
            rot[f"LowerArm_{side}"][k] = q_mul(q_axis(Y, -sg * (20.0 + 1.5 * breath)), base[f"LowerArm_{side}"])
            rot[f"Hand_{side}"][k] = q_mul(q_axis(Y, -sg * 6.0), q_axis(X, sg * 4.0))
        # legs: hip-width stance; the weighted leg is straight, the free leg's knee goes soft
        for side, sg, w in (("L", 1.0, sway), ("R", -1.0, -sway)):    # w > 0: her weight is on this leg
            flex = 9.0 * smooth(max(0.0, -w) * 1.6)  # degrees at the knee: only the unloaded leg softens
            thigh_world = q_mul(q_axis(Z, sg * STANCE_ABDUCT_DEG), q_axis(X, -0.45 * flex))     # feet a hip width apart; free thigh forward
            calf_flex = q_axis(X, flex)               # knee: the shin swings back
            rot[f"Thigh_{side}"][k] = q_mul(_q_conj(r_pelvis), thigh_world)
            rot[f"Calf_{side}"][k] = calf_flex
            rot[f"Foot_{side}"][k] = _q_conj(q_mul(thigh_world, calf_flex))       # the sole stays flat
    for j in rot:
        rot[j][-1] = rot[j][0]
    return Clip("Idle", float(times[-1]), times, rot, {})


def neutral_stance() -> Dict[str, Quat]:
    """Local rotations of the pelvis and legs for standing still like a person: legs straight, a hip width apart, soles
    flat on the floor. The same stance ``make_relaxed_idle`` rocks around."""
    ident = np.array([0.0, 0.0, 0.0, 1.0])
    out: Dict[str, Quat] = {"Pelvis": ident}
    for side, sg in (("L", 1.0), ("R", -1.0)):
        thigh = q_axis(Z, sg * STANCE_ABDUCT_DEG)
        out[f"Thigh_{side}"], out[f"Calf_{side}"], out[f"Foot_{side}"] = thigh, ident.copy(), _q_conj(thigh)
    return out


def stand_relaxed(clip: Clip, local: Dict[str, np.ndarray]) -> Clip:
    """Give a clip in which the character stands in place the relaxed stance's lower body, keeping everything above.

    Recorded idles of a game mannequin stand with the feet wide and the knees bowed out, which on a woman reads as
    squatting. This swaps the pelvis and legs for ``neutral_stance`` (feet planted, hips at their rest height) and
    changes ``Spine_01`` so the spine and everything above it keeps exactly the world orientation the recording gave.
    Only for clips that do not move the legs (talking, folding arms, nodding); a walk or a lunge is left alone."""
    n = len(clip.times)
    stance = neutral_stance()
    pelvis_old, spine_old = clip.rotations["Pelvis"], clip.rotations["Spine_01"]
    clip.rotations["Spine_01"] = np.array([q_mul(_q_conj(stance["Pelvis"]), q_mul(pelvis_old[k], spine_old[k])) for k in range(n)])
    for j, q in stance.items():
        clip.rotations[j] = np.tile(q, (n, 1))
    clip.translations["Pelvis"] = np.tile(np.asarray(local["Pelvis"], float), (n, 1))
    return clip


def _q_rotate(q: Quat, v: np.ndarray) -> np.ndarray:
    u, w = q[:3], q[3]
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


FOOT_JOINTS = ("Foot_L", "Ball_L", "Toe_L", "Foot_R", "Ball_R", "Toe_R")


def foot_heights(clip: Clip, local: Dict[str, np.ndarray]) -> np.ndarray:
    """Height above the floor of the lowest foot joint in every frame, by forward kinematics on this skeleton.

    ``local`` is ``skeleton.local_translations(rest)``; the clip's own translations (the pelvis, normally) replace it."""
    from .skeleton import PARENT   # imported here: skeleton does not import this module, and the name stays out of the public surface
    n = len(clip.times)
    out = np.full(n, np.inf)
    for joint in FOOT_JOINTS:
        chain, j = [], joint
        while j is not None:
            chain.append(j)
            j = PARENT[j]
        chain.reverse()
        for k in range(n):
            pos, rot = np.zeros(3), np.array([0.0, 0.0, 0.0, 1.0])
            for node in chain:
                t = clip.translations[node][k] if node in clip.translations else local[node]
                pos = pos + _q_rotate(rot, np.asarray(t, float))
                if node in clip.rotations:
                    rot = q_mul(rot, clip.rotations[node][k])
            out[k] = min(out[k], pos[1])
    return out


def plant_feet(clip: Clip, local: Dict[str, np.ndarray]) -> Clip:
    """Move a clip up or down as a whole so its lowest foot joint touches the height her standing feet have.

    Retargeting by joint orientation keeps the recorded pose but not the recorded height above the floor (measured: the
    retargeted crouches left her feet about 6 cm up; the cause was not established). One vertical shift of the pelvis (the same for every frame, so
    the motion is untouched) puts the lowest foot of the whole clip at the standing level; during the clip a lifted foot
    stays lifted. Only for clips where the feet are the floor contact (a crouch); a kneel has the knee as contact too and
    cannot be fixed by one shift."""
    from .skeleton import PARENT
    rest_foot = float(sum(local[j][1] for j in _chain_to_root("Foot_L", PARENT)))
    shift = rest_foot - float(foot_heights(clip, local).min())
    pel = np.array(clip.translations["Pelvis"], float)
    pel[:, 1] += shift
    clip.translations["Pelvis"] = pel
    return clip


def _chain_to_root(joint: str, parent: Dict[str, Optional[str]]) -> List[str]:
    out, j = [], joint
    while j is not None:
        out.append(j)
        j = parent[j]
    return out


def default_clips(rest: Dict[str, np.ndarray], local: Dict[str, np.ndarray], joints: List[str], drawn: Optional[Dict[str, Quat]] = None) -> List[Clip]:
    return [make_idle(rest, local, joints, drawn), make_walk(rest, local, joints, drawn)]
