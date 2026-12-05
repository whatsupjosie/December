"""Exercise the recovered Camera Cadet against December's actual CameraManager."""
import unittest

from modules.cameras import CameraManager, CameraSource, CameraTransport, CameraPoseEvent, CameraSwitchEvent
from modules.autonomous_camera_operator import AutonomousCameraOperator
from modules.camera_engine import SceneGraph, SceneObject, Vec3, ShotSpec, TargetSpec


class CanonicalCameraCadetTests(unittest.TestCase):
    def setUp(self):
        self.manager = CameraManager()
        for sid, transport in (("human", CameraTransport.VIRTUAL),
                               ("cadet", CameraTransport.VOXEL_3D),
                               ("external", CameraTransport.NDI)):
            self.manager.register(CameraSource(sid, sid, "set", "test", transport, "",
                position=[0, 1, 5], rotation=[0, 0, 7]))
        self.manager.set_program_source("human")
        self.manager.set_preview_source("cadet")
        self.events = []
        self.manager.subscribe(self.events.append)
        self.scene = SceneGraph()
        self.scene.register(SceneObject("actor", "Actor", Vec3(2, 1, 0), Vec3(.4, .9, .3)))
        # Synthetic coordinate sign only. Renderer convention is a separate gate.
        self.operator = AutonomousCameraOperator(self.manager, self.scene, pitch_sign=1)
        self.shot = ShotSpec("shot", "scene", targets=[TargetSpec("actor")])

    def tearDown(self):
        self.operator.close()

    def tick(self, node, count=10):
        for _ in range(count):
            node._last_tick -= 1/30
            self.operator.tick()

    def test_parallel_operation_preserves_program_preview_and_manual_camera(self):
        node = self.operator.assign("cadet", [self.shot])
        human = self.manager.get("human")
        self.manager.update_pose("human", rotation=[3, 11, 7])
        self.events.clear()
        self.tick(node)
        self.assertEqual(self.manager.get_program_source().source_id, "human")
        self.assertEqual(self.manager.get_preview_source().source_id, "cadet")
        self.assertEqual(human.rotation, [3, 11, 7])
        self.assertEqual(self.manager.get("cadet").position, [0, 1, 5])
        self.assertEqual(self.manager.get("cadet").rotation[2], 7)
        self.assertTrue(any(isinstance(e, CameraPoseEvent) and e.source_id == "cadet" for e in self.events))
        self.assertFalse(any(isinstance(e, CameraSwitchEvent) for e in self.events))
        self.assertEqual(len(self.manager.list_sources()), 3)

    def test_human_take_and_manual_release_are_authoritative(self):
        node = self.operator.assign("cadet", [self.shot])
        self.tick(node)
        self.assertTrue(self.manager.take())
        self.assertEqual(self.manager.get_program_source().source_id, "cadet")
        self.tick(node)
        self.assertEqual(self.manager.get_program_source().source_id, "cadet")
        self.operator.release("cadet")
        self.manager.update_pose("cadet", rotation=[10, 20, 7])
        self.tick(node)
        self.assertEqual(self.manager.get("cadet").rotation, [10, 20, 7])

    def test_external_edit_releases_assignment_and_external_feed_cannot_be_assigned(self):
        node = self.operator.assign("cadet", [self.shot])
        self.tick(node)
        self.manager.update_pose("cadet", rotation=[12, 40, 7])
        self.tick(node)
        self.assertNotIn("cadet", self.operator.nodes)
        self.assertEqual(self.manager.get("cadet").rotation, [12, 40, 7])
        with self.assertRaises(ValueError):
            self.operator.assign("external", [self.shot])

    def test_removed_source_does_not_get_recreated(self):
        node = self.operator.assign("cadet", [self.shot])
        self.manager.remove("cadet")
        self.tick(node)
        self.assertIsNone(self.manager.get("cadet"))
        self.assertNotIn("cadet", self.operator.nodes)


if __name__ == "__main__":
    unittest.main()
