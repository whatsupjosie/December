"""Walking girl's animations: the relaxed standing Idle and the Quaternius clips (modules/avatar_likeness/motion_library.py).

Josie's words (2026-12-01): "We need to equip Josie there with a lot more animation, including idle standing. She looks
like she's trying to take a poop standing up."

These tests read the shipped file (static/world/test_avatars/WalkingGirl.glb) and the two bundled CC0 libraries. The
thresholds come from measurements of the real clips (forward kinematics from the stored rotations), and each is
commented with what it was measured against, so a later change that brings back the wide, bowed stance fails here.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import pytest

from modules.avatar_likeness import gltf_io, motion, motion_library, regraft, rerig, retarget
from modules.avatar_likeness.motion import q_mul
from modules.avatar_likeness.retarget import _rotate
from modules.avatar_likeness.skeleton import BONES, REST_DIR

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "recovery" / "2026-10-21" / "avatars" / "retrieved" / "avatar_catalog" / "walking-girl.glb"
SHIPPED = ROOT / "static" / "world" / "test_avatars" / "WalkingGirl.glb"
PREVIOUS = ROOT / "recovery" / "2026-12-01" / "avatars" / "previous" / "WalkingGirl_before_animations_2026-11-30.glb"
FACE_STUDY = ROOT / "static" / "world" / "test_avatars" / "WalkingGirl_FaceStudy.glb"
FACE_STUDY_PREVIOUS = ROOT / "recovery" / "2026-12-01" / "avatars" / "previous" / "WalkingGirl_FaceStudy_before_animations_2026-11-30.glb"
HUSKY = ROOT / "static" / "world" / "test_avatars" / "Husky.glb"
PARENT = dict(BONES)
DOWN = np.array([0.0, -1.0, 0.0])

OLD_CLIPS = ["Idle", "Walk", "Mocap_agree", "Mocap_headShake", "Mocap_idle", "Mocap_run", "Mocap_sad_pose",
             "Mocap_sneak_pose", "Mocap_walk", "Mocap_Wave"]
LOOPS = ["Idle", "Talking", "Walk_Formal", "Walk_Casual", "Jog", "Sprint", "Sit_Idle", "Sit_Talking", "Dance",
         "Arms_Folded", "Talking_Phone", "No", "Walk_Carry", "Jump_Loop", "Crouch_Idle", "Crouch_Walk"]


@pytest.fixture(scope="module")
def clips():
    return {c.name: c for c in gltf_io.read_clips(SHIPPED.read_bytes())}


@pytest.fixture(scope="module")
def previous_clips():
    return {c.name: c for c in gltf_io.read_clips(PREVIOUS.read_bytes())}


def world(clip, joint, k):
    chain, j = [], joint
    while j and j != "Root":
        chain.append(j)
        j = PARENT.get(j)
    q = np.array([0.0, 0.0, 0.0, 1.0])
    for n in reversed(chain):
        if n in clip.rotations:
            q = q_mul(q, clip.rotations[n][k])
    return q


def direction(clip, joint, k):
    return _rotate(world(clip, joint, k), np.asarray(REST_DIR[joint], float))


def angle(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b) / (np.linalg.norm(a) * np.linalg.norm(b))))))


def stance(clip):
    """Largest thigh angle from straight down, between the two thighs, and the largest knee bend, over the clip."""
    n = len(clip.times)
    return {
        "thigh_from_down": max(angle(direction(clip, j, k), DOWN) for j in ("Thigh_L", "Thigh_R") for k in range(n)),
        "legs_apart": max(angle(direction(clip, "Thigh_L", k), direction(clip, "Thigh_R", k)) for k in range(n)),
        "knee_bend": max(angle(direction(clip, t, k), direction(clip, c, k))
                         for t, c in (("Thigh_L", "Calf_L"), ("Thigh_R", "Calf_R")) for k in range(n)),
        "arm_from_down": max(angle(direction(clip, j, k), DOWN) for j in ("UpperArm_L", "UpperArm_R") for k in range(n)),
    }


def seam_degrees(clip):
    worst = 0.0
    for q in clip.rotations.values():
        worst = max(worst, math.degrees(2 * math.acos(min(1.0, abs(float(q[0] @ q[-1]))))))
    return worst


def first_match(names, pattern, skip=None):
    rx = re.compile(pattern, re.I)
    for n in names:
        if rx.search(n) and not (skip and re.match(skip, n, re.I)):
            return n
    return None


# ---- the clips she has, and the names the world looks up --------------------------------------------------------------

def test_she_has_the_old_clips_first_then_the_library_clips_in_order(clips):
    names = list(clips)
    assert names[:len(OLD_CLIPS)] == OLD_CLIPS
    assert names[len(OLD_CLIPS):] == motion_library.clip_names()
    assert len(names) == 36 and len(set(names)) == 36
    assert "Idle_Loop" not in motion_library.CLIPS_1       # her Idle is not the library's athletic stance


def test_the_world_walker_and_the_studio_still_pick_the_same_clips(clips):
    # world_walk_glb.js takes the first match in file order: /walk/i for walking, /idle|stand|breath/i for standing
    names = list(clips)
    assert first_match(names, r"walk") == "Walk"
    assert first_match(names, r"idle|stand|breath") == "Idle"
    # Studio Gesture: pattern "wave|gesture|talk|cheer|nod|react|point|look|greet", never walk/idle/stand clips
    assert first_match(names, r"wave|gesture|talk|cheer|nod|react|point|look|greet", skip=r"^(walk|idle|stand)") == "Mocap_Wave"


def test_the_nine_old_clips_other_than_idle_are_unchanged(clips, previous_clips):
    # the mesh, skeleton and these clips must not move: the only differences are float rounding from a cleaner rest pose
    for name in OLD_CLIPS[1:]:
        a, b = previous_clips[name], clips[name]
        assert a.duration == b.duration and np.array_equal(a.times, b.times)
        for j in a.rotations:
            assert np.allclose(a.rotations[j], b.rotations[j], atol=2e-7), (name, j)
        for j in a.translations:
            assert np.allclose(a.translations[j], b.translations[j], atol=2e-7), (name, j)


def test_mesh_and_atlas_are_identical_to_the_previous_file():
    old, new = PREVIOUS.read_bytes(), SHIPPED.read_bytes()
    a, b = gltf_io.read_mesh(old), gltf_io.read_mesh(new)
    assert a.keys() == b.keys() and all(np.array_equal(a[k], b[k]) for k in a)
    assert gltf_io.read_skeleton(old)["joints"] == gltf_io.read_skeleton(new)["joints"]
    x, y = gltf_io.read_atlas(old), gltf_io.read_atlas(new)       # the 1024 x 1024 RGBA texture, as pixels
    assert x.shape == y.shape == (1024, 1024, 4) and np.array_equal(x, y)


# ---- the standing idle -------------------------------------------------------------------------------------------------

def test_the_idle_is_a_relaxed_stance_not_a_wide_or_a_stiff_one(clips, previous_clips):
    new, old = stance(clips["Idle"]), stance(previous_clips["Idle"])
    # old procedural Idle: legs dead straight and together (0 degrees apart), hands held out: a mannequin.
    assert old["legs_apart"] == pytest.approx(0.0, abs=0.01)
    # Quaternius's own Idle measured 38 degrees apart with knees bent about 27: the look she objected to. Hers measures:
    assert 3.0 <= new["legs_apart"] <= 8.0            # feet about a hip width apart (measured 6.3)
    assert new["thigh_from_down"] <= 6.0              # (measured 4.7)
    assert 4.0 <= new["knee_bend"] <= 12.0            # the unloaded knee goes soft, never a squat (measured 9.0)
    assert 8.0 <= new["arm_from_down"] <= 25.0        # arms hang, not held out (measured 17.4; old was 12 with straight elbows)


def test_the_idle_shifts_weight_and_breathes(clips):
    c = clips["Idle"]
    assert 5.0 <= c.duration <= 8.0 and len(c.times) >= 49
    pelvis_roll = [angle(_rotate(c.rotations["Pelvis"][k], np.array([1.0, 0.0, 0.0])), np.array([1.0, 0.0, 0.0]))
                   for k in range(len(c.times))]
    assert max(pelvis_roll) > 2.0                      # the weight really rolls from one leg to the other
    chest = np.array([angle(direction(c, "Spine_03", k), np.array([0.0, 1.0, 0.0])) for k in range(len(c.times))])
    assert chest.max() - chest.min() > 0.5             # and the chest rises and settles


def test_the_idle_keeps_the_feet_flat_and_the_hips_at_standing_height(clips):
    c = clips["Idle"]
    assert "Pelvis" not in c.translations              # no hip translation: the avatar's own standing height is used
    for k in range(len(c.times)):
        for foot in ("Foot_L", "Foot_R"):
            d = direction(c, foot, k)
            assert abs(math.degrees(math.asin(d[1] / np.linalg.norm(d)))) < 0.1


def test_every_standing_library_clip_stands_on_planted_hip_width_legs(clips):
    for name in motion_library.STAND_CLIPS:
        s = stance(clips[name])
        assert s["legs_apart"] <= 5.5 and s["knee_bend"] <= 0.5 and s["thigh_from_down"] <= 3.0, (name, s)
        assert float(np.ptp(clips[name].translations["Pelvis"][:, 1])) < 1e-6, name    # hips stay at standing height
    assert abs(float(clips["Talking"].translations["Pelvis"][0, 1]) - float(clips["Walk"].translations["Pelvis"][:, 1].max())) < 0.2


def test_stand_relaxed_keeps_the_upper_body_exactly_as_recorded(clips):
    raw = rerig.rerig(SOURCE.read_bytes(), height_m=68 * rerig.INCH_M, name="walking_girl",
                      motion_sources=[rerig.MotionSource(
                          motion_library.LIBRARY_2.read_bytes(), clips={"Idle_FoldArms_Loop": "Arms_Folded"},
                          hips_from_rest=True, offset_joints=motion_library.LIMBS)])
    before = {c.name: c for c in gltf_io.read_clips(raw.glb)}["Arms_Folded"]
    after = clips["Arms_Folded"]
    assert stance(before)["legs_apart"] > 20.0         # as recorded, the legs are wide (the thing being fixed)
    for joint in ("Spine_02", "Neck_01", "Head", "UpperArm_L", "LowerArm_L", "Hand_L", "LowerArm_R", "Hand_R"):
        for k in range(len(after.times)):
            assert abs(float(world(before, joint, k) @ world(after, joint, k))) > 1 - 1e-6, (joint, k)


# ---- loops, sitting, credit --------------------------------------------------------------------------------------------

def test_the_new_idle_loops_exactly_and_the_library_loops_close_within_a_degree_or_so(clips):
    assert seam_degrees(clips["Idle"]) < 0.1
    for name in LOOPS:
        assert seam_degrees(clips[name]) < 1.5, name   # the packs' own loops: measured worst is Walk_Formal at 1.2 degrees


def test_sitting_lowers_the_hips_and_standing_does_not(clips):
    standing = float(clips["Walk"].translations["Pelvis"][:, 1].max())
    assert float(clips["Sit_Idle"].translations["Pelvis"][:, 1].mean()) < 0.7 * standing
    assert float(clips["Sit_Talking"].translations["Pelvis"][:, 1].mean()) < 0.7 * standing
    assert float(clips["Sit_Down"].translations["Pelvis"][0, 1]) > float(clips["Sit_Down"].translations["Pelvis"][-1, 1])
    assert float(clips["Sit_Up"].translations["Pelvis"][0, 1]) < float(clips["Sit_Up"].translations["Pelvis"][-1, 1])


def test_reactions_are_short_one_shots_and_crouching_lowers_the_hips(clips):
    standing = float(clips["Walk"].translations["Pelvis"][:, 1].max())
    for name in ("React_Flinch", "React_Flinch_Head"):
        assert clips[name].duration < 0.5                                   # a flinch, not a loop (recorded 0.33 s and 0.43 s)
    for name in ("Crouch_Idle", "Crouch_Walk"):
        assert float(clips[name].translations["Pelvis"][:, 1].max()) < 0.65 * standing, name
    for name in ("Hit_Knockback", "Push_Loop", "Chest_Open", "Fixing_Kneeling"):   # looked at, rendered, and left out (see motion_library notes)
        assert name not in motion_library.CLIPS_1 and name not in motion_library.CLIPS_2


def test_crouch_clips_have_their_lowest_foot_on_her_standing_level_and_keep_their_motion(clips):
    joints = gltf_io.read_skeleton(SHIPPED.read_bytes())["joints"]
    rest = {j: np.array(v["translation"], float) for j, v in joints.items()}          # her local joint translations, from the file
    standing = float(sum(rest[j][1] for j in ("Root", "Pelvis", "Thigh_L", "Calf_L", "Foot_L")))   # height of her standing foot joint
    assert abs(float(motion.foot_heights(clips["Idle"], rest).min()) - standing) < 1e-3          # her own standing feet
    for name in motion_library.PLANT_CLIPS:
        low = motion.foot_heights(clips[name], rest)
        assert abs(float(low.min()) - standing) < 1e-4, name                  # touches the standing level, not below it
        assert float(low.max()) - standing < 0.08, name                       # a lifted foot lifts a few centimetres, no more (measured 0.003 for Crouch_Idle and 0.030 for Crouch_Walk)


def test_each_library_clip_is_credited_in_the_file():
    doc, _ = gltf_io.read_glb(SHIPPED.read_bytes())
    credits = doc["asset"]["extras"][rerig.EXTRAS_KEY]["motion_credits"]
    assert [c["author"] for c in credits] == ["Quaternius", "Quaternius"]
    assert all(c["license"] == "CC0-1.0" for c in credits)
    assert [n for c in credits for n in c["clips"]] == motion_library.clip_names()
    for name in ("License_UAL1.txt", "License_UAL2.txt"):
        assert "CC0" in (motion_library.HERE / name).read_text(encoding="utf-8")


# ---- the retargeting of the two libraries ------------------------------------------------------------------------------

def test_both_libraries_are_recognised_and_their_limb_offsets_are_small():
    for path, naming in ((motion_library.LIBRARY_1, "rigify"), (motion_library.LIBRARY_2, "unreal")):
        src = retarget.SourceRig(path.read_bytes())
        assert src.naming == naming
        offsets = retarget.source_rest_offsets(src)
        for joint in motion_library.LIMBS:             # near-T rests: measured 0.4 to 4.6 degrees
            assert 2 * math.degrees(math.acos(min(1.0, abs(float(offsets[joint][3]))))) < 6.0, (path.name, joint)
    for path, mapping in ((motion_library.LIBRARY_1, motion_library.CLIPS_1), (motion_library.LIBRARY_2, motion_library.CLIPS_2)):
        assert set(mapping) <= set(retarget.SourceRig(path.read_bytes()).clips), path.name


def test_a_missing_library_clip_is_refused_not_skipped():
    bad = rerig.MotionSource(motion_library.LIBRARY_2.read_bytes(), clips={"No_Such_Clip": "Nope"})
    with pytest.raises(rerig.RerigError):
        rerig.rerig(SOURCE.read_bytes(), height_m=68 * rerig.INCH_M, name="walking_girl", motion_sources=[bad])


def test_make_relaxed_idle_closes_its_loop_and_changes_nothing_else():
    rest, local = motion_library_rest()
    clip = motion.make_relaxed_idle(rest, local, list(local))
    assert clip.name == "Idle" and clip.times[0] == 0.0
    for q in clip.rotations.values():
        assert np.array_equal(q[0], q[-1])
        assert np.allclose(np.linalg.norm(q, axis=1), 1.0, atol=1e-9)


def motion_library_rest():
    from modules.avatar_likeness.skeleton import NAMES, local_translations
    built = rerig.rerig(SOURCE.read_bytes(), height_m=68 * rerig.INCH_M, name="walking_girl", motion_sources=[])
    return built.rest, local_translations(built.rest)


# ---- the Face Study variant keeps her face and gets the same animations ----------------------------------------------

def test_face_study_has_the_same_animations_and_exactly_its_own_face():
    variant, original, before = FACE_STUDY.read_bytes(), SHIPPED.read_bytes(), FACE_STUDY_PREVIOUS.read_bytes()
    a, b, c = gltf_io.read_mesh(variant), gltf_io.read_mesh(before), gltf_io.read_mesh(original)
    assert all(np.array_equal(a[k], b[k]) for k in b)                        # every vertex, normal, weight: as she approved it
    moved = int((np.abs(a["POSITION"] - c["POSITION"]).max(axis=1) > 0).sum())
    assert 100 < moved < 400                                                 # and it is still the edited face (226 vertices)
    assert np.array_equal(gltf_io.read_atlas(variant), gltf_io.read_atlas(before))
    got, want = {c.name: c for c in gltf_io.read_clips(variant)}, {c.name: c for c in gltf_io.read_clips(original)}
    assert list(got) == list(want) and len(got) == 36
    for name in want:
        assert all(np.array_equal(got[name].rotations[j], want[name].rotations[j]) for j in want[name].rotations), name


def test_regraft_changes_only_the_two_vertex_buffers():
    recipient, donor = SHIPPED.read_bytes(), FACE_STUDY_PREVIOUS.read_bytes()
    out = regraft.graft_vertex_data(recipient, donor)
    assert out == FACE_STUDY.read_bytes()                                    # what is shipped is what the tool makes
    assert regraft.graft_vertex_data(recipient, donor) == out                # and it is repeatable
    doc, _ = gltf_io.read_glb(recipient)
    prim = doc["meshes"][0]["primitives"][0]
    spans = [regraft._span(doc, prim["attributes"][n]) for n in ("POSITION", "NORMAL")]
    base = regraft._bin_chunk_start(recipient)
    changed = np.flatnonzero(np.frombuffer(recipient, np.uint8) != np.frombuffer(out, np.uint8))
    assert len(out) == len(recipient) and len(changed) > 0
    assert all(any(base + o <= i < base + o + n for o, n in spans) for i in changed)


def test_regraft_refuses_a_different_mesh_and_a_missing_attribute():
    with pytest.raises(regraft.RegraftError, match="same|attributes|exactly one"):
        regraft.graft_vertex_data(SHIPPED.read_bytes(), HUSKY.read_bytes())
    with pytest.raises(regraft.RegraftError, match="no TANGENT"):
        regraft.graft_vertex_data(SHIPPED.read_bytes(), FACE_STUDY_PREVIOUS.read_bytes(), attributes=("TANGENT",))
