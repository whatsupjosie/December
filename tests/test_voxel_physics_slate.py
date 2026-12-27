"""Saved VoxelStudio physics settings and take-reset invariants."""
from __future__ import annotations

import json

import pytest

from modules.physics_environment import EnvironmentConfig
from modules.voxel_studio import SceneObjectInstance, SlateData, VoxelStudio


@pytest.fixture
def studio(tmp_path):
    return VoxelStudio(tmp_path)


def test_slate_detaches_camera_and_light_inputs(studio):
    studio.create_scene("snapshot isolation")
    cameras = [{"name": "camera A", "position": [1, 2, 3]}]
    lights = [{"name": "key", "color": [1.0, 0.5, 0.25]}]
    slate = studio.slate("test director", cameras=cameras, lights=lights)

    cameras[0]["position"][0] = 99
    lights[0]["color"][0] = 0

    assert slate.cameras[0]["position"] == [1, 2, 3]
    assert slate.lights[0]["color"] == [1.0, 0.5, 0.25]


def test_slate_serialization_detaches_nested_state(studio):
    studio.create_scene("snapshot export")
    slate = studio.slate(
        "test director",
        cameras=[{"position": [1, 2, 3]}],
        lights=[{"color": [1.0, 0.5, 0.25]}],
    )
    exported = slate.to_dict()
    reconstructed = SlateData.from_dict(exported)
    exported["cameras"][0]["position"][0] = 99
    exported["lights"][0]["color"][0] = 0

    for snapshot in (slate, reconstructed):
        assert snapshot.cameras[0]["position"] == [1, 2, 3]
        assert snapshot.lights[0]["color"] == [1.0, 0.5, 0.25]


def test_reset_removes_previous_cut_snapshot(studio):
    scene = studio.create_scene("reset continuity")
    studio.slate("test director")
    studio.action()
    studio.cut()
    assert scene.cut_state is not None

    studio.reset_to_take_1()

    assert scene.cut_state is None
    assert scene.action_time is None and scene.cut_time is None
    assert scene.journey == []
    assert not scene.is_action and not scene.is_cut


def test_failed_slate_publication_leaves_scene_editable(studio, tmp_path):
    scene = studio.create_scene("interrupted slate")
    # A real filesystem error at the final destination, without changing
    # any persistence implementation or replacing it with a fake writer.
    destination = tmp_path / "scenes" / scene.scene_id / "slate_1.json"
    destination.mkdir(parents=True)

    with pytest.raises(OSError):
        studio.slate("test director")

    assert not scene.is_slated
    assert destination.is_dir()
    assert list(destination.parent.iterdir()) == [destination]


@pytest.mark.parametrize("field", ["instance", "camera", "light"])
def test_nonfinite_slate_state_is_rejected_before_publication(studio, tmp_path, field):
    scene = studio.create_scene("finite saved baseline")
    instance = SceneObjectInstance(object_id="chair", world_position=(1, 2, 3))
    scene.live_instances.append(instance)
    cameras = [{"position": [1.0, 2.0, 3.0]}]
    lights = [{"intensity": 1.0}]
    if field == "instance":
        instance.world_position = (float("nan"), 2.0, 3.0)
    elif field == "camera":
        cameras[0]["position"][0] = float("inf")
    else:
        lights[0]["intensity"] = float("nan")

    with pytest.raises(ValueError):
        studio.slate("director", cameras=cameras, lights=lights)

    assert not scene.is_slated
    assert not (tmp_path / "scenes" / scene.scene_id / "slate_1.json").exists()
    instance.world_position = (1, 2, 3)
    studio.slate("director", cameras=[], lights=[])
    studio.action()
    assert studio.cut()["instances"][0]["world_position"] == [1, 2, 3]


def test_invalid_scene_identity_cannot_publish_a_slate_outside_its_store(studio, tmp_path):
    scene = studio.create_scene("preserve identity boundary")
    scene.scene_id = "../outside"

    with pytest.raises(ValueError, match="scene identity"):
        studio.slate("director")

    assert not scene.is_slated
    assert not (tmp_path / "outside" / "slate_1.json").exists()


def test_new_scene_uses_earth_environment(studio):
    scene = studio.create_scene("ordinary Earth")
    assert scene.environment.gravity_m_s2 == 9.80665
    assert scene.environment.physics_mode == "realistic"
    assert scene.environment.exaggeration_multiplier == 1.0


def test_environment_survives_slate_cut_reset_and_restart(studio, tmp_path):
    scene = studio.create_scene("café — theatrical take")
    environment = EnvironmentConfig(
        1.62, 0.0, 1.25, -2.0,
        physics_mode="freeplay", exaggeration_multiplier=2.5,
    )
    studio.set_environment(environment)
    scene.live_instances.append(SceneObjectInstance(
        instance_id="chair-instance", object_id="chair-source",
        world_position=(1, 2, 3), tags=["keep"],
    ))
    slate = studio.slate("test director")
    slate_path = tmp_path / "scenes" / scene.scene_id / "slate_1.json"
    original_slate_bytes = slate_path.read_bytes()
    saved_environment = json.loads(original_slate_bytes)["environment"]
    assert saved_environment["schema_version"] == 1
    assert saved_environment["gravity_m_s2"] == 1.62
    assert saved_environment["units"] == {"length": "m", "mass": "kg", "time": "s", "up_axis": "y"}

    studio.action()
    cut = studio.cut()
    assert cut["environment"] == saved_environment
    cut_path = slate_path.with_name("cut_1.json")
    assert json.loads(cut_path.read_text(encoding="utf-8"))["environment"] == saved_environment

    # The public session must enforce the same freeze as the setup method.
    with pytest.raises(RuntimeError, match="slated"):
        scene.environment = EnvironmentConfig(gravity_m_s2=0.0)
    scene.live_instances[0].world_position = (50, 50, 50)
    scene.live_instances[0].tags.append("changed")
    scene.fragments["chair-instance"] = [{"fragment_id": "debris"}]
    cut["environment"]["gravity_m_s2"] = -9.8
    assert slate.environment.gravity_m_s2 == 1.62
    assert slate.instances[0].tags == ["keep"]

    studio.reset_to_take_1()
    assert scene.environment == environment
    assert scene.live_instances[0].world_position == (1, 2, 3)
    assert scene.live_instances[0].tags == ["keep"]
    assert scene.fragments == {}
    assert scene.cut_state is None
    assert slate_path.read_bytes() == original_slate_bytes
    scene.live_instances[0].tags.append("changed after reset")
    assert slate.instances[0].tags == ["keep"]

    reopened_studio = VoxelStudio(tmp_path)
    reopened = reopened_studio.load_scene(scene.scene_id)
    assert reopened is not None
    assert reopened.scene_name == "café — theatrical take"
    assert reopened.environment == environment
    assert reopened.environment.gravity_m_s2 == 1.62
    assert reopened.environment.air_drag == 0.0
    assert reopened.environment.physics_mode == "freeplay"
    assert reopened.environment.exaggeration_multiplier == 2.5
    assert reopened.live_instances[0].tags == ["keep"]
    reopened.live_instances[0].tags.append("changed after load")
    assert reopened.slate.instances[0].tags == ["keep"]
    assert reopened_studio.status()["active_scene"]["environment"] == saved_environment


def test_old_slate_without_environment_uses_documented_default(studio, tmp_path):
    # This is a pre-environment document, independent of the new serializer.
    payload = {
        "slate_id": "old-slate", "scene_id": "old-scene",
        "scene_name": "old scene", "take": 1, "timestamp": 0.0,
        "instances": [], "cameras": [], "lights": [],
    }
    path = tmp_path / "scenes" / "old-scene" / "slate_1.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    before = path.read_bytes()

    loaded = studio.load_scene("old-scene")

    assert loaded is not None
    assert loaded.environment.gravity_m_s2 == 9.80665
    assert loaded.environment.physics_mode == "realistic"
    assert loaded.environment.exaggeration_multiplier == 1.0
    assert loaded.environment == loaded.slate.environment
    with pytest.raises(RuntimeError, match="slated"):
        loaded.environment = EnvironmentConfig(0)
    loaded.slate.environment = EnvironmentConfig(0)
    loaded.slate = None
    studio.reset_to_take_1()
    assert loaded.environment.gravity_m_s2 == 9.80665
    assert loaded.slate.environment == loaded.environment
    assert path.read_bytes() == before


@pytest.mark.parametrize(("field", "invalid"), [
    ("schema_version", 999),
    ("model_version", "unknown_model"),
    ("gravity_m_s2", float("nan")),
    ("units", {"length": "cm"}),
    (None, None),
    (None, {}),
])
def test_invalid_saved_environment_preserves_current_scene(studio, tmp_path, field, invalid):
    original = studio.create_scene("saved scene")
    studio.slate("test director")
    path = tmp_path / "scenes" / original.scene_id / "slate_1.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    if field is None:
        payload["environment"] = invalid
    else:
        payload["environment"][field] = invalid
    path.write_text(json.dumps(payload), encoding="utf-8")

    current = studio.create_scene("keep this scene")
    studio.set_environment(EnvironmentConfig(gravity_m_s2=0.0))
    with pytest.raises(ValueError):
        studio.load_scene(original.scene_id)

    assert studio.current_scene is current
    assert current.environment.gravity_m_s2 == 0.0
    assert not current.is_slated


@pytest.mark.parametrize("phase", ["slated", "rolling", "cut", "reset"])
def test_environment_setup_cannot_rewrite_a_slated_take(studio, tmp_path, phase):
    scene = studio.create_scene("fixed setup")
    studio.slate("test director")
    path = tmp_path / "scenes" / scene.scene_id / "slate_1.json"
    original_bytes = path.read_bytes()
    if phase in ("rolling", "cut", "reset"):
        studio.action()
    if phase in ("cut", "reset"):
        studio.cut()
    if phase == "reset":
        studio.reset_to_take_1()

    with pytest.raises(RuntimeError, match="already slated"):
        studio.set_environment(EnvironmentConfig(gravity_m_s2=0.0))

    assert scene.environment.gravity_m_s2 == 9.80665
    assert path.read_bytes() == original_bytes
    new_scene = studio.create_scene("new setup")
    studio.set_environment(EnvironmentConfig(gravity_m_s2=0.0))
    assert new_scene.environment.gravity_m_s2 == 0.0


def test_environment_setup_requires_active_scene_and_validated_value(studio):
    with pytest.raises(RuntimeError, match="No active scene"):
        studio.set_environment(EnvironmentConfig())
    scene = studio.create_scene("valid settings only")
    with pytest.raises(TypeError, match="EnvironmentConfig"):
        studio.set_environment({"gravity_m_s2": 0.0})
    assert scene.environment.gravity_m_s2 == 9.80665


def test_returned_slate_mutation_cannot_change_reset_or_restart(studio, tmp_path):
    scene = studio.create_scene("protected published snapshot")
    original_environment = EnvironmentConfig(gravity_m_s2=1.62)
    studio.set_environment(original_environment)
    scene.live_instances.append(SceneObjectInstance(
        instance_id="chair", object_id="chair", world_position=(1, 2, 3), tags=["keep"],
    ))
    slate = studio.slate("test director", cameras=[{"position": [1, 2, 3]}])
    path = tmp_path / "scenes" / scene.scene_id / "slate_1.json"
    original_bytes = path.read_bytes()
    # SlateData remains an editable data-transfer object, so consumers may
    # change their view. That must not change the published reset authority.
    slate.environment = EnvironmentConfig(gravity_m_s2=0.0)
    slate.instances[0].world_position = (99, 99, 99)
    slate.instances[0].tags.append("reader changed it")
    slate.cameras[0]["position"][0] = 99
    slate.take = 99

    studio.reset_to_take_1()

    assert scene.environment == original_environment
    assert scene.live_instances[0].world_position == (1, 2, 3)
    assert scene.live_instances[0].tags == ["keep"]
    assert scene.slate.cameras[0]["position"] == [1, 2, 3]
    assert scene.slate.take == 1
    assert path.read_bytes() == original_bytes
    reopened = VoxelStudio(tmp_path).load_scene(scene.scene_id)
    assert reopened.environment == scene.environment
    assert reopened.live_instances[0].to_dict() == scene.live_instances[0].to_dict()


@pytest.mark.parametrize("replacement", [None, SlateData(take=99, environment=EnvironmentConfig(0))])
def test_rebinding_public_slate_cannot_unfreeze_or_replace_published_state(studio, tmp_path, replacement):
    scene = studio.create_scene("published setup survives public rebinding")
    studio.set_environment(EnvironmentConfig(gravity_m_s2=1.62))
    studio.slate("test director")
    path = tmp_path / "scenes" / scene.scene_id / "slate_1.json"
    original_bytes = path.read_bytes()
    scene.slate = replacement

    assert scene.is_slated
    with pytest.raises(RuntimeError, match="slated"):
        studio.set_environment(EnvironmentConfig(0))
    with pytest.raises(RuntimeError, match="slated"):
        scene.environment = EnvironmentConfig(0)
    with pytest.raises(RuntimeError, match="slated"):
        studio.slate("different director")

    studio.action()
    cut = studio.cut()
    assert cut["take"] == 1
    assert cut["environment"]["gravity_m_s2"] == 1.62
    assert (path.parent / "cut_1.json").is_file()
    assert not (path.parent / "cut_99.json").exists()
    studio.reset_to_take_1()
    assert scene.slate.take == 1
    assert scene.environment.gravity_m_s2 == 1.62
    assert path.read_bytes() == original_bytes


def test_direct_session_environment_assignment_is_validated_and_then_frozen(studio):
    scene = studio.create_scene("direct setup compatibility")
    with pytest.raises(TypeError, match="EnvironmentConfig"):
        scene.environment = {"gravity_m_s2": 0.0}
    environment = EnvironmentConfig(gravity_m_s2=0.0)
    scene.environment = environment
    studio.slate("test director")
    scene.environment = EnvironmentConfig(gravity_m_s2=0.0)  # Equal settings are harmless.
    with pytest.raises(RuntimeError, match="slated"):
        scene.environment = EnvironmentConfig()
    with pytest.raises(AttributeError):
        del scene.environment
    assert scene.environment == environment


def test_failed_publication_does_not_freeze_direct_environment_setup(studio, tmp_path):
    scene = studio.create_scene("retryable setup")
    destination = tmp_path / "scenes" / scene.scene_id / "slate_1.json"
    destination.mkdir(parents=True)
    with pytest.raises(OSError):
        studio.slate("test director")
    assert not scene.is_slated
    scene.environment = EnvironmentConfig(gravity_m_s2=0.0)
    assert scene.environment.gravity_m_s2 == 0.0
    destination.rmdir()
    studio.slate("test director")
    assert scene.is_slated
    assert json.loads(destination.read_text(encoding="utf-8"))["environment"]["gravity_m_s2"] == 0.0
    with pytest.raises(RuntimeError, match="slated"):
        scene.environment = EnvironmentConfig()


def test_loaded_snapshot_keeps_environment_authority_after_public_rebinding(studio, tmp_path):
    scene = studio.create_scene("loaded authority")
    studio.set_environment(EnvironmentConfig(gravity_m_s2=-3.0))
    studio.slate("test director")
    reopened_studio = VoxelStudio(tmp_path)
    loaded = reopened_studio.load_scene(scene.scene_id)
    with pytest.raises(RuntimeError, match="slated"):
        loaded.environment = EnvironmentConfig(0)
    loaded.slate.environment = EnvironmentConfig(0)
    loaded.slate = None
    reopened_studio.reset_to_take_1()
    assert loaded.environment.gravity_m_s2 == -3.0
    assert loaded.slate.environment.gravity_m_s2 == -3.0
