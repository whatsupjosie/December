"""The converter's rotations are applied by the skeleton on top of each parent.
Turning them back into world directions must give the directions that were seen."""
import math

import numpy as np
import pytest

from modules.avatar_performer import (AvatarBinding, JointPose, MocapRetargeter, PrecisionMocapFrame,
                                      Quaternion)

CHAIN = {"Clavicle_L": None, "UpperArm_L": "Clavicle_L", "LowerArm_L": "UpperArm_L",
         "Clavicle_R": None, "UpperArm_R": "Clavicle_R", "LowerArm_R": "UpperArm_R"}


def rotate(q: Quaternion, v) -> np.ndarray:
    u = np.array([q.x, q.y, q.z])
    v = np.asarray(v, dtype=float)
    return v + 2 * np.cross(u, np.cross(u, v) + q.w * v)


@pytest.mark.parametrize("elbow,wrist", [
    ((0.18, 1.15, 0.0), (0.18, 0.90, 0.0)),      # hanging straight down
    ((0.43, 1.45, 0.0), (0.43, 1.70, 0.0)),      # out, forearm up
    ((0.30, 1.20, 0.10), (0.20, 1.20, 0.35)),    # bent forward
])
def test_arm_rotations_compose_back_to_what_was_seen(elbow, wrist):
    mirror = lambda p: (-p[0], p[1], p[2])
    seen = {"Pelvis": (0, 1.0, 0), "Spine_03": (0, 1.45, 0),
            "Clavicle_L": (0.18, 1.45, 0), "Clavicle_R": (-0.18, 1.45, 0),
            "UpperArm_L": elbow, "UpperArm_R": mirror(elbow),
            "LowerArm_L": wrist, "LowerArm_R": mirror(wrist)}
    retargeter = MocapRetargeter(AvatarBinding.create("MANNY"))
    frame = PrecisionMocapFrame.__new__(PrecisionMocapFrame)
    frame.joint_poses = {k: JointPose(np.array(v, dtype=float), Quaternion.identity(), 1.0)
                         for k, v in seen.items()}
    out = retargeter.retarget(frame)

    world = {}
    for name, parent in CHAIN.items():
        base = world[parent] if parent else Quaternion.identity()
        world[name] = base.multiply(out[name].rotation)
    for side in ("_L", "_R"):
        for bone, start, end in (("UpperArm", "Clavicle", "UpperArm"), ("LowerArm", "UpperArm", "LowerArm")):
            wanted = np.subtract(seen[end + side], seen[start + side])
            wanted = wanted / np.linalg.norm(wanted)
            got = rotate(world[bone + side], retargeter.binding.rest_directions[bone + side])
            assert math.isclose(float(np.dot(got, wanted)), 1.0, abs_tol=1e-6), (bone + side, got, wanted)


def test_finger_parents():
    parent = MocapRetargeter._parent_of
    assert parent("Index_01_L") == "Hand_L" and parent("Index_03_R") == "Index_02_R"
    assert parent("Hand_R") == "LowerArm_R" and parent("Thigh_L") == "Pelvis" and parent("Clavicle_L") == "Spine_03"
    assert parent("Head") == "Neck_01" and parent("Pelvis") is None
