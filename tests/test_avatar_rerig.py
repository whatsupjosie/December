"""Re-rigging a finished character onto the PubCast skeleton (modules/avatar_likeness/rerig.py).

Josie's words (2026-11-30): "the entire point is I want to rig her with one of our skeletons and use our animations in
our world and our system." These tests use the real downloaded model (Walking-girl, CC-BY 4.0, a Sketchfab export with a
numbered Mixamo skeleton, an A-pose, Z-up and centimetre-scale bind space) and the two bundled motion sources.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from modules import avatar_imports
from modules.avatar_likeness import gltf_io, rerig, retarget
from modules.avatar_likeness.motion import q_mul
from modules.avatar_likeness.skeleton import NAMES, REST_DIR, local_translations

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "recovery" / "2026-10-21" / "avatars" / "retrieved" / "avatar_catalog" / "walking-girl.glb"
XBOT = ROOT / "static" / "world" / "test_avatars" / "Xbot.glb"
MAKEHUMAN = ROOT / "static" / "world" / "test_avatars" / "MakeHuman_Female.glb"
SHIPPED = ROOT / "static" / "world" / "test_avatars" / "WalkingGirl.glb"
CREDIT = {"title": "Walking-girl", "author": "7minutes", "license": "CC-BY-4.0"}


@pytest.fixture(scope="module")
def built():
    return rerig.rerig(SOURCE.read_bytes(), height_m=68 * rerig.INCH_M, name="walking_girl", credit=CREDIT,
                       motion_sources=[XBOT.read_bytes(), MAKEHUMAN.read_bytes()])


def test_sketchfab_numbered_mixamo_names_are_read():
    assert rerig.short_name("mixamorig:Spine1_03") == "Spine1"
    assert rerig.short_name("mixamorig:LeftLeg_00") == "LeftLeg"
    assert rerig.short_name("mixamorig:Hips") == "Hips"
    assert rerig.short_name("_rootJoint") == "_rootJoint"


def test_the_result_is_a_pubcast_skeleton_at_the_asked_height_with_our_clips(built):
    skel = gltf_io.read_skeleton(built.glb)
    assert list(skel["joints"]) == list(NAMES)
    measured = avatar_imports.measure_glb(built.glb)
    assert measured["skinned"] and measured["joints"] == len(NAMES)
    assert abs(measured["height_m"] - 68 * rerig.INCH_M) < 0.002 and abs(measured["min_y_m"]) < 1e-4
    clips = set(skel["clips"])
    assert {"Idle", "Walk", "Mocap_Wave", "Mocap_agree", "Mocap_run"} <= clips
    doc, _ = gltf_io.read_glb(built.glb)
    record = doc["asset"]["extras"][rerig.EXTRAS_KEY]
    assert record["credit"] == CREDIT and record["source_credit"]["license"].startswith("CC-BY-4.0")
    assert gltf_io.RECIPE_KEY not in doc["asset"]["extras"]        # never mistaken for a rebuildable picture avatar


def test_every_vertex_and_the_artists_weights_survive(built):
    mesh = gltf_io.read_mesh(built.glb)
    assert len(mesh["POSITION"]) == built.vertex_count == 2418 and len(mesh["indices"]) == built.triangle_count == 3776
    w = mesh["WEIGHTS_0"]
    assert np.allclose(w.sum(axis=1), 1.0, atol=1e-5)
    # fingers, toe ends and the exporter's root were folded into the nearest canonical bone, never dropped
    used = {NAMES[j] for j in np.unique(mesh["JOINTS_0"][w > 0])}
    assert {"Hand_L", "Hand_R", "Head", "Foot_L", "Foot_R", "UpperArm_L", "Thigh_R"} <= used
    assert not used & {"Root", "Ball_L", "Ball_R", "Toe_L", "Toe_R"}
    assert np.isfinite(mesh["POSITION"]).all()


def test_rest_is_the_canonical_t_pose(built):
    rest = built.rest
    pairs = {"UpperArm_L": "LowerArm_L", "LowerArm_L": "Hand_L", "UpperArm_R": "LowerArm_R", "Thigh_L": "Calf_L",
             "Calf_R": "Foot_R", "Spine_01": "Spine_02", "Neck_01": "Head"}
    for bone, child in pairs.items():
        d = rest[child] - rest[bone]
        assert np.allclose(d / np.linalg.norm(d), REST_DIR[bone], atol=1e-6), bone
    # she faces +Z and her left is +X: the left hand is on the +X side
    assert rest["Hand_L"][0] > 0.5 and rest["Hand_R"][0] < -0.5
    # the A-pose arms really were lifted into the T-pose (about 55 degrees), the legs barely moved
    assert 45 < built.largest_turn_deg["UpperArm_L"] < 65 and built.largest_turn_deg["Thigh_L"] < 15


def test_mocap_from_an_a_pose_source_reaches_the_same_arm_direction():
    """MakeHuman rests in an A-pose (upper arm 48 degrees below level). Without the rest offsets, every arm in its clips
    would come out 48 degrees too high on a T-pose avatar. With them, the retargeted upper arm points where the source's
    does at every frame."""
    src = retarget.SourceRig(MAKEHUMAN.read_bytes())
    offsets = retarget.source_rest_offsets(src)
    assert 40 < math.degrees(2 * math.acos(min(1.0, abs(offsets["UpperArm_L"][3])))) < 55
    out = rerig.rerig(SOURCE.read_bytes(), height_m=1.7, motion_sources=[])
    clip = retarget.retarget_clip(src, "Wave", out.rest, local_translations(out.rest), rest_offsets=offsets)
    times, world, _, _ = src.evaluate("Wave")
    a, b = src.index("RightArm"), src.index("RightForeArm")
    child_local = src.rest_pos[b] * np.array(src.nodes[a].get("scale", [1, 1, 1]), float)
    chain = ("Pelvis", "Spine_01", "Spine_02", "Spine_03", "Clavicle_R", "UpperArm_R")
    worst = 0.0
    for k in range(len(times)):
        source_dir = _rotate(world[a][k], child_local)
        source_dir /= np.linalg.norm(source_dir)
        target_world = np.array([0.0, 0.0, 0.0, 1.0])
        for joint in chain:
            target_world = q_mul(target_world, clip.rotations[joint][k])
        target_dir = _rotate(target_world, REST_DIR["UpperArm_R"])
        worst = max(worst, math.degrees(math.acos(float(np.clip(source_dir @ target_dir, -1, 1)))))
    assert worst < 8.0, worst
    # and without the offsets the same arm would be far off, which is the bug the offsets fix
    plain = retarget.retarget_clip(src, "Wave", out.rest, local_translations(out.rest))
    target_world = np.array([0.0, 0.0, 0.0, 1.0])
    for joint in chain:
        target_world = q_mul(target_world, plain.rotations[joint][0])
    source_dir = _rotate(world[a][0], child_local)
    source_dir /= np.linalg.norm(source_dir)
    assert math.degrees(math.acos(float(np.clip(source_dir @ _rotate(target_world, REST_DIR["UpperArm_R"]), -1, 1)))) > 30


def _rotate(q, v):
    u, w = np.asarray(q[:3], float), float(q[3])
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


def test_a_t_pose_source_is_unchanged_by_rest_offsets():
    offsets = retarget.source_rest_offsets(retarget.SourceRig(XBOT.read_bytes()))
    for bone in ("UpperArm_L", "LowerArm_L", "UpperArm_R", "Thigh_L"):
        assert math.degrees(2 * math.acos(min(1.0, abs(offsets[bone][3])))) < 1.0, bone


def test_models_it_cannot_handle_are_refused_with_the_reason():
    with pytest.raises(rerig.RerigError, match="no skeleton"):
        rerig.rerig((ROOT / "recovery" / "2026-10-21" / "avatars" / "retrieved" / "avatar_catalog"
                     / "Lena_Reconstruction_V2.glb").read_bytes(), height_m=1.7)
    with pytest.raises(rerig.RerigError, match="not a Mixamo-style humanoid"):
        rerig.rerig((ROOT / "static" / "world" / "test_avatars" / "Husky.glb").read_bytes(), height_m=0.9)
    with pytest.raises(rerig.RerigError, match="height"):
        rerig.rerig(SOURCE.read_bytes(), height_m=40.0)


@pytest.fixture(scope="module")
def built_as_shipped():
    """What ``tools/avatars/rerig_model.py ... --quaternius --relaxed-idle`` builds (how WalkingGirl.glb is made)."""
    from modules.avatar_likeness import motion_library
    return rerig.rerig(SOURCE.read_bytes(), height_m=68 * rerig.INCH_M, name="walking_girl", credit=CREDIT,
                       motion_sources=[XBOT.read_bytes(), MAKEHUMAN.read_bytes()] + motion_library.motion_sources(),
                       relaxed_idle=True)


def test_the_shipped_file_is_what_the_tool_builds_today(built_as_shipped):
    shipped = SHIPPED.read_bytes()
    assert gltf_io.read_skeleton(shipped) == gltf_io.read_skeleton(built_as_shipped.glb)
    a, b = gltf_io.read_mesh(shipped), gltf_io.read_mesh(built_as_shipped.glb)
    assert np.allclose(a["POSITION"], b["POSITION"], atol=1e-6) and np.array_equal(a["JOINTS_0"], b["JOINTS_0"])
    assert (SHIPPED.parent / "CREDITS.md").read_text(encoding="utf-8").count("7minutes") >= 1
