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


LEG_CHAIN = {"Thigh_L": None, "Calf_L": "Thigh_L", "Foot_L": "Calf_L",
             "Thigh_R": None, "Calf_R": "Thigh_R", "Foot_R": "Calf_R"}


@pytest.mark.parametrize("knee,ankle,toe", [
    ((0.10, 0.50, 0.0), (0.10, 0.08, 0.0), (0.10, 0.02, 0.15)),   # standing
    ((0.12, 0.60, 0.30), (0.12, 0.20, 0.25), (0.12, 0.15, 0.40)),  # knee raised, stepping
])
def test_leg_rotations_compose_back_to_what_was_seen(knee, ankle, toe):
    """Added Dec 6 2026: each leg bone runs from its own point to the next (hip to knee is the thigh).

    Before, the thigh was measured from the pelvis centre to the hip and every lower bone by the one above,
    so a standing figure folded its legs up in the recorded studio picture."""
    mirror = lambda p: (-p[0], p[1], p[2])
    seen = {"Pelvis": (0, 0.95, 0), "Thigh_L": (0.10, 0.92, 0), "Thigh_R": (-0.10, 0.92, 0),
            "Calf_L": knee, "Calf_R": mirror(knee), "Foot_L": ankle, "Foot_R": mirror(ankle),
            "Toe_L": toe, "Toe_R": mirror(toe)}
    retargeter = MocapRetargeter(AvatarBinding.create("MANNY"))
    frame = PrecisionMocapFrame.__new__(PrecisionMocapFrame)
    frame.joint_poses = {k: JointPose(np.array(v, dtype=float), Quaternion.identity(), 1.0)
                         for k, v in seen.items()}
    out = retargeter.retarget(frame)
    world = {}
    for name, parent in LEG_CHAIN.items():
        base = world[parent] if parent else Quaternion.identity()
        world[name] = base.multiply(out[name].rotation)
    for side in ("_L", "_R"):
        for bone, start, end in (("Thigh", "Thigh", "Calf"), ("Calf", "Calf", "Foot"), ("Foot", "Foot", "Toe")):
            wanted = np.subtract(seen[end + side], seen[start + side])
            wanted = wanted / np.linalg.norm(wanted)
            got = rotate(world[bone + side], retargeter.binding.rest_directions[bone + side])
            assert math.isclose(float(np.dot(got, wanted)), 1.0, abs_tol=1e-6), (bone + side, got, wanted)
    # A straight standing leg barely turns from the rest pose.
    if knee[2] == 0.0:
        assert 2 * math.degrees(math.acos(min(1.0, abs(out["Thigh_L"].rotation.w)))) < 5


def test_the_performance_route_names_points_the_way_the_retargeter_reads_them():
    """Added Dec 6 2026: /api/performance/avatar/<id>/frame sends tracker words; the performer reads skeleton
    names. Before this, no posted pose turned any bone."""
    from modules.performance.avatar_adapter import AvatarPerformanceAdapter
    adapter = AvatarPerformanceAdapter()
    joints = {"hips": [0, 0.95, 0], "left_shoulder": [0.2, 1.45, 0], "right_shoulder": [-0.2, 1.45, 0],
              "head": [0, 1.68, 0], "left_elbow": [0.45, 1.45, 0], "left_wrist": [0.45, 1.70, 0],
              "left_hip": [0.1, 0.92, 0], "left_knee": [0.1, 0.5, 0], "left_ankle": [0.1, 0.08, 0]}
    frame = adapter.to_precision_frame(adapter.normalize({"joints": joints}, avatar_id="a"))
    assert {"Pelvis", "Spine_03", "Clavicle_L", "Clavicle_R", "Neck_01", "Head", "UpperArm_L", "LowerArm_L",
            "Thigh_L", "Calf_L", "Foot_L"} <= set(frame.joint_poses)
    out = MocapRetargeter(AvatarBinding.create("MANNY")).retarget(frame)
    turned = lambda q: 2 * math.degrees(math.acos(min(1.0, abs(q.w))))
    assert turned(out["LowerArm_L"].rotation) > 80        # forearm raised straight up from a level upper arm
    assert turned(out["Thigh_L"].rotation) < 5            # standing leg
    assert turned(out["Head"].rotation) < 5               # head above the neck
