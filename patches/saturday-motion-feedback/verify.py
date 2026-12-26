"""Exercise Saturday's unmodified animation-feedback path in its own process."""

import argparse
from pathlib import Path
import sys
import unittest


def verify(pubcast_root: Path) -> int:
    source = Path(__file__).resolve().parent / "source" / "runtime"
    if not (pubcast_root / "modules" / "avatar_skeleton_system.py").is_file():
        raise ValueError("--pubcast-root must point to a December checkout")
    sys.path[:0] = [str(source), str(pubcast_root)]

    from modules.avatar_skeleton_system import create_standard_skeleton
    from spine.event_bus import EventBus
    from spine.performer_registry import PerformerRegistry
    from spine.performers.animation_authority import AnimationAuthority
    from spine.performers.animation_runtime import AnimationRuntime
    from spine.performers.motion_feedback import MotionFeedbackCoordinator
    from spine.performers.visual_patch import VisualPatchCoordinator

    class OriginalPath(unittest.TestCase):
        def setUp(self):
            self.bus = EventBus()
            self.performers = PerformerRegistry(self.bus, bind_default_skeleton=False)
            self.player = AnimationRuntime(self.performers, AnimationAuthority(), self.bus)
            self.feedback = MotionFeedbackCoordinator(self.bus)
            self.patches = VisualPatchCoordinator(self.bus)
            self.feedback.start()
            self.patches.start()
            self.addCleanup(self.feedback.stop)
            self.addCleanup(self.patches.stop)

        def play(self, rig):
            actor = self.performers.spawn_performer("sample", "Sample performer", [0, 0, 0], "stage",
                                                    avatar_skeleton=rig)
            pose = self.player.apply_animation(actor.performer_id, "fall_down", 0.5)
            self.assertTrue(pose)
            self.assertEqual(actor.skeleton_pose, pose)
            events = self.bus.history()
            produced = [event["data"] for event in events if event["source"] == "animation_runtime"]
            self.assertEqual(len(produced), 1)
            return produced[0]["retarget_report"], [event["event_type"] for event in events]

        def test_clean_rig_updates_pose_without_feedback(self):
            report, topics = self.play(create_standard_skeleton())
            self.assertEqual(report["risk_level"], "good")
            self.assertGreater(report["applied_joint_count"], 0)
            self.assertNotIn("motion:feedback", topics)
            self.assertIsNone(self.patches.last_patch)

        def test_constrained_rig_produces_feedback_and_a_temporary_patch_request(self):
            rig = create_standard_skeleton()
            for joint in rig.joints.values():
                joint.locked_axes = ["x", "y", "z"]
            report, topics = self.play(rig)
            self.assertGreaterEqual(len(report["clamped_channels"]), 3)
            self.assertIn("many_channels_clamped", report["warnings"])
            self.assertIn("avoid_forcing_joint_limits", self.feedback.last_feedback.compensation_hints)
            self.assertEqual(self.feedback.last_feedback.compatibility_score, report["compatibility_score"])
            self.assertIn("avatar:compensation_hint", topics)
            self.assertIn("avatar:visual_patch_bake_requested", topics)
            self.assertEqual(self.patches.last_patch.performer_id, "sample")
            self.assertEqual(self.patches.last_patch.mesh_policy, "temporary_overlay")

        def test_rig_absence_generates_guidance_and_stop_unsubscribes(self):
            report, topics = self.play(None)
            self.assertIn("no_target_skeleton", report["warnings"])
            self.assertIn("delay_until_avatar_skeleton_ready", self.feedback.last_feedback.compensation_hints)
            self.assertIn("jeremy:stage_direction", topics)
            self.feedback.stop()
            first_count = topics.count("motion:feedback")
            self.player.apply_animation("sample", "fall_down", 0.75)
            self.assertEqual(sum(e["event_type"] == "motion:feedback" for e in self.bus.history()), first_count)

    tests = unittest.defaultTestLoader.loadTestsFromTestCase(OriginalPath)
    return int(not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pubcast-root", type=Path, required=True)
    raise SystemExit(verify(parser.parse_args().pubcast_root.resolve()))
