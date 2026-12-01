# PubCast AI — avatar_likeness/motion_library.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""Recorded animation PubCast takes for its people: the clips, the names they get, and where they came from.

Josie, 2026-12-01, about Walking girl: "We need to equip Josie there with a lot more animation, including idle standing.
She looks like she's trying to take a poop standing up." The procedural ``Idle`` from ``motion.default_clips`` is a stiff
T-pose-derived sway. ``Idle`` is replaced by ``motion.make_relaxed_idle`` (see the notes below for why the library's own
idle was not used), and this module takes talking, folded arms, sitting, walking, jogging, dancing and more from
Quaternius's Universal Animation Library (CC0, public domain) and retargets them onto the canonical skeleton with
``rerig.MotionSource``.

Why these and not all 89: the Standard packs are game-oriented (swords, pistols, spells, swimming, zombies, farming).
Only clips that make sense for a woman in a studio, a bar or a podcast are taken, each under a plain name. Clips that
need a prop or a surface that PubCast does not draw (a rail to lean on, a wall to push) and one whose pose is
unflattering without a floor under it (``LayToIdle`` ends with the legs apart) were looked at and left out; see
``handoffs/installed/WALKING_GIRL_ANIMATIONS_2026-12-01.md``.

Method notes, each checked by rendering the source mannequin and the result side by side at the same moments:

* Both packs rest in a near T-pose under a root turned -90 degrees about X; ``retarget.SourceRig`` reads their bone names
  (``retarget.NAMINGS``) and ``source_rest_offsets`` measures how far each bone's rest direction differs from the
  canonical T-pose.
* The A-pose correction is applied to the limbs only (``LIMBS``). On the trunk and shoulders the packs' bones are cut
  differently from ours (the pelvis bone leans 14 degrees, the clavicles 38), so correcting there bent the shoulders
  and left a hand poking out of a pair of folded arms; with limbs only the arms cross cleanly and the torso stands up.
* Her ``Idle`` is not from the library. Quaternius's idle is an athletic ready stance (thighs about 38 degrees apart, knees
  bent, head forward), which on her reads as squatting. ``Idle`` is ``motion.make_relaxed_idle``, written for her skeleton
  (``rerig.rerig(relaxed_idle=True)``), and the library's standing clips keep their upper body but stand on that idle's
  planted legs (``STAND_CLIPS``, ``motion.stand_relaxed``).
* Looked at and left out on purpose (2026-12-01, second pass; each rendered against its source): ``Hit_Knockback`` is a
  fall onto the back, not a stagger; ``Push_Loop`` leans on a wall PubCast does not draw; ``Chest_Open`` bends over a
  chest PubCast does not draw; ``Fixing_Kneeling`` retargets with its knee on the floor (knee joint at 0.00 m) while the
  rear toe is 0.05 m below it and the front foot is 0.05 m above her standing level, which one vertical shift cannot
  fix (that would need leg IK). The rest of the packs are combat, swimming, farming, driving, zombies and spells.
* Hip height is measured from the standing pose (``hips_from_rest``), so a soft-kneed idle keeps its feet on the floor
  and the sitting clips keep the hips at seat height.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from .rerig import MotionSource

HERE = Path(__file__).resolve().parent / "motion_sources" / "quaternius"
LIBRARY_1 = HERE / "AnimationLibrary_Godot_Standard.glb"     # Rigify-named deform bones (DEF-hips ...)
LIBRARY_2 = HERE / "UAL2_Standard.glb"                       # Unreal-style names (pelvis, upperarm_l ...)

# source clip -> the name it gets on the avatar. (Her ``Idle`` is not among them: see the notes at the top.)
CLIPS_1: Dict[str, str] = {
    "Idle_Talking_Loop": "Talking",
    "Walk_Formal_Loop": "Walk_Formal",
    "Walk_Loop": "Walk_Casual",
    "Jog_Fwd_Loop": "Jog",
    "Sprint_Loop": "Sprint",
    "Sitting_Enter": "Sit_Down",
    "Sitting_Idle_Loop": "Sit_Idle",
    "Sitting_Talking_Loop": "Sit_Talking",
    "Sitting_Exit": "Sit_Up",
    "Dance_Loop": "Dance",
    "Interact": "Interact",
    "PickUp_Table": "Pick_Up",
    "Jump_Start": "Jump_Start",
    "Jump_Loop": "Jump_Loop",
    "Jump_Land": "Jump_Land",
    "Hit_Chest": "React_Flinch",
    "Hit_Head": "React_Flinch_Head",
    "Crouch_Idle_Loop": "Crouch_Idle",
    "Crouch_Fwd_Loop": "Crouch_Walk",
}
CLIPS_2: Dict[str, str] = {
    "Idle_FoldArms_Loop": "Arms_Folded",
    "Idle_TalkingPhone_Loop": "Talking_Phone",
    "Yes": "Yes",
    "Idle_No_Loop": "No",
    "Walk_Carry_Loop": "Walk_Carry",
    "Consume": "Consume",
    "OverhandThrow": "Throw",
}

# clips in which she stands in place: they get the planted, hip-width legs of ``motion.neutral_stance`` (see the notes)
PLANT_CLIPS = ("Crouch_Idle", "Crouch_Walk")   # feet are the floor contact; shifted so the lowest foot touches her standing level
STAND_CLIPS = ("Talking", "Arms_Folded", "Talking_Phone", "Yes", "No", "Consume", "Interact",
               "React_Flinch", "React_Flinch_Head")

# the joints whose rest direction really differs between a source in an A-pose and our T-pose (see the notes)
LIMBS = ("UpperArm_L", "UpperArm_R", "LowerArm_L", "LowerArm_R", "Hand_L", "Hand_R",
         "Thigh_L", "Thigh_R", "Calf_L", "Calf_R")

CREDIT_1 = {"title": "Universal Animation Library [Standard]", "author": "Quaternius", "license": "CC0-1.0",
            "url": "https://quaternius.itch.io/universal-animation-library"}
CREDIT_2 = {"title": "Universal Animation Library 2 [Standard]", "author": "Quaternius", "license": "CC0-1.0",
            "url": "https://quaternius.itch.io/universal-animation-library-2"}


def motion_sources() -> List[MotionSource]:
    """The two libraries as ``rerig.MotionSource`` entries, ready for ``rerig.rerig(motion_sources=...)``."""
    return [MotionSource(LIBRARY_1.read_bytes(), clips=dict(CLIPS_1), replace_defaults=True, hips_from_rest=True,
                         offset_joints=LIMBS, stand_clips=STAND_CLIPS, plant_clips=PLANT_CLIPS, credit=dict(CREDIT_1)),
            MotionSource(LIBRARY_2.read_bytes(), clips=dict(CLIPS_2), replace_defaults=True, hips_from_rest=True,
                         offset_joints=LIMBS, stand_clips=STAND_CLIPS, plant_clips=PLANT_CLIPS, credit=dict(CREDIT_2))]


def clip_names() -> List[str]:
    """Every name the libraries add, in the order they are added."""
    return list(CLIPS_1.values()) + list(CLIPS_2.values())


__all__ = ["motion_sources", "clip_names", "CLIPS_1", "CLIPS_2", "LIMBS", "STAND_CLIPS", "LIBRARY_1", "LIBRARY_2", "CREDIT_1", "CREDIT_2"]
