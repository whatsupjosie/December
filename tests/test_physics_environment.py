"""Analytical and cross-consumer checks for the physical environment contract."""
from dataclasses import FrozenInstanceError
import asyncio
import json
import math

import numpy as np
import pytest

from modules.physics_environment import EnvironmentConfig, STANDARD_EARTH_GRAVITY_M_S2
from modules.bubble_stack_pikpc.sandbox import (
    EnvironmentConfig as SandboxEnvironment, KineticIntent, PubBlockSandbox, SandboxAction,
)
from modules.bubble_stack_pikpc.core import Vec3
from modules.scene_contract import Engine, Scene, SceneObject, RigidMaterial, ChainConfig, Builder
from modules.streaming_chain_resolver import ChainImpact, StreamingChainResolver


def test_existing_sandbox_import_is_the_shared_type_and_default_is_earth():
    assert SandboxEnvironment is EnvironmentConfig
    env = EnvironmentConfig()
    assert env.gravity_m_s2 == STANDARD_EARTH_GRAVITY_M_S2 == 9.80665
    assert env.physics_mode == "realistic"
    assert env.exaggeration_multiplier == 1
    assert EnvironmentConfig(0, 0, 2, -1).floor_y == -1
    with pytest.raises(FrozenInstanceError):
        env.gravity_m_s2 = 0


def test_no_drag_free_fall_matches_analytical_solution():
    position, velocity = EnvironmentConfig(air_drag=0).trajectory_state((3, 10, -2), (2, 0, 4), 1)
    assert position == pytest.approx((5, 10 - 9.80665 / 2, 2))
    assert velocity == pytest.approx((2, -9.80665, 4))


@pytest.mark.parametrize("gravity", [0, -9.80665, 1.62, 20])
def test_custom_gravity_is_consumed(gravity):
    position, velocity = EnvironmentConfig(gravity, 0).trajectory_state((0, 3, 0), (1, 2, 0), 2)
    assert position == pytest.approx((2, 7 - 2 * gravity, 0))
    assert velocity == pytest.approx((1, 2 - 2 * gravity, 0))


@pytest.mark.parametrize("drag", [0, 1e-320, 1e-12, 0.02, 1, 1e6])
def test_trajectory_is_independent_of_frame_partition(drag):
    env = EnvironmentConfig(air_drag=drag)
    initial_position, initial_velocity = (1, 9, 3), (2, -1, 4)
    whole = env.trajectory_state(initial_position, initial_velocity, 1)
    position, velocity = initial_position, initial_velocity
    for _ in range(240):
        position, velocity = env.trajectory_state(position, velocity, 1 / 240)
    assert position == pytest.approx(whole[0], rel=2e-10, abs=2e-10)
    assert velocity == pytest.approx(whole[1], rel=2e-10, abs=2e-10)


def test_damping_matches_exponential_decay_and_does_not_reverse_travel():
    env = EnvironmentConfig(gravity_m_s2=0, air_drag=2)
    position, velocity = env.trajectory_state((0, 0, 0), (5, 5, 5), 3)
    assert velocity == pytest.approx([5 * math.exp(-6)] * 3)
    assert position == pytest.approx([5 * (1 - math.exp(-6)) / 2] * 3)
    assert all(0 < p < 2.5 for p in position)


@pytest.mark.parametrize("change", [
    {"gravity_m_s2": float("nan")}, {"air_drag": float("inf")}, {"floor_y": True},
    {"table_surface_y": "1"}, {"air_drag": -1}, {"exaggeration_multiplier": 0},
    {"physics_mode": "magic"}, {"physics_mode": "realistic", "exaggeration_multiplier": 3},
])
def test_invalid_configuration_is_rejected_without_changing_original(change):
    original = EnvironmentConfig()
    before = original.to_dict()
    with pytest.raises(ValueError):
        original.with_overrides(**change)
    assert original.to_dict() == before


def test_snapshot_roundtrip_is_strict_and_keeps_explicit_zero():
    env = EnvironmentConfig(0, 0, physics_mode="freeplay", exaggeration_multiplier=4)
    payload = json.loads(json.dumps(env.to_dict(), allow_nan=False))
    assert EnvironmentConfig.from_dict(payload) == env
    for key, value in [("schema_version", True), ("schema_version", 9), ("model_version", "future"),
                       ("baseline", "different"), ("units", {"length": "inches"})]:
        with pytest.raises(ValueError):
            EnvironmentConfig.from_dict({**payload, key: value})
    for bad in [{}, {**payload, "typo_gravity": 3}, {k: v for k, v in payload.items() if k != "air_drag"}]:
        with pytest.raises(ValueError):
            EnvironmentConfig.from_dict(bad)
    with pytest.raises(ValueError):
        env.with_overrides(typo_gravity=3)


@pytest.mark.parametrize("position,velocity,elapsed", [
    ((1, 2), (0, 0, 0), 1), ((0, 0, 0), (1, float("inf"), 1), 1),
    ((0, 0, 0), (0, 0, 0), -1), ((0, 0, 0), (0, 0, 0), float("nan")),
    ((0, 0, 0), (0, 0, 0), True),
])
def test_invalid_trajectory_is_rejected(position, velocity, elapsed):
    with pytest.raises(ValueError):
        EnvironmentConfig().trajectory_state(position, velocity, elapsed)


def test_sandbox_samples_use_the_same_environment_math():
    env = EnvironmentConfig(gravity_m_s2=-3, air_drag=0.4)
    sandbox = PubBlockSandbox(environment=env)
    intent = KineticIntent(SandboxAction.THROW_CUP, "hand", "cup", Vec3(1, 3, 2), Vec3(1, 2, 0), 0.2, "test")
    initial = sandbox._initial_cup_velocity(intent).as_tuple()
    samples = sandbox._projectile_samples(intent, steps=8)
    for i, point in enumerate(samples, 1):
        expected, _ = env.trajectory_state(intent.contact_point.as_tuple(), initial, 0.92 * i / 8)
        assert point.as_tuple() == pytest.approx(expected)
    assert sandbox.load_still(settle_frames=0).as_dict()["environment"] == env.to_dict()


def test_sandbox_theatrical_mode_changes_the_consumed_intent_and_records_settings():
    ordinary = PubBlockSandbox()
    environment = EnvironmentConfig(physics_mode="freeplay", exaggeration_multiplier=4)
    theatrical = PubBlockSandbox(environment=environment)
    force = Vec3(.4, .2, .1)
    first = ordinary.perform_cup_interaction(SandboxAction.THROW_CUP, force)
    second = theatrical.perform_cup_interaction(SandboxAction.THROW_CUP, force)
    assert second.intent.force_vector.as_tuple() == pytest.approx(tuple(2 * v for v in first.intent.force_vector.as_tuple()))
    assert second.intent.force_newtons == pytest.approx(2 * first.intent.force_newtons)
    assert second.applied_force_newtons == round(2 * first.intent.force_newtons, 4)
    assert second.environment == environment.to_dict()
    assert first.actor_profile == second.actor_profile


def test_contact_prediction_uses_custom_gravity_and_arrival_velocity():
    scene = Scene()
    scene.add(SceneObject("falling", (0, 2, 0), (.1, .1, .1), RigidMaterial(1)))
    scene.add(SceneObject("target", (0, 1, 0), (.1, .1, .1), RigidMaterial(1)))
    engine = Engine(environment=EnvironmentConfig(air_drag=0))
    engine.bind_scene(scene)
    contacts = asyncio.run(engine.predict_secondary_contacts("falling", (0, 2, 0), (0, 0, 0), .6))
    assert len(contacts) == 1
    assert contacts[0].target_id == "target"
    assert contacts[0].relative_velocity == pytest.approx(9.80665 * contacts[0].timestamp)
    engine.gravity = 0
    assert asyncio.run(engine.predict_secondary_contacts("falling", (0, 2, 0), (0, 0, 0), .6)) == []
    assert engine.environment.gravity_m_s2 == 0
    assert engine.air_drag == 0


@pytest.mark.parametrize("steps", [0, -1, True, 1.2, 2001])
def test_predictor_work_budget_is_validated(steps):
    with pytest.raises(ValueError):
        Engine(steps=steps)


def test_theatrical_energy_setting_changes_real_chain_launch_once():
    def resolve(multiplier):
        scene = Scene(chain=ChainConfig(depth_limit=1))
        scene.add(SceneObject("source", (0, 1, 0), (.1, .1, .1), RigidMaterial(1)))
        scene.add(SceneObject("prop", (1, 1, 0), (.1, .1, .1), RigidMaterial(1)))
        root = ChainImpact(0, "source", "prop", 1, 1, np.array([1., 1., 0.]),
                           np.array([1., 0., 0.]), np.array([2., 0., 0.]), 2, 2)
        env = EnvironmentConfig(physics_mode="freeplay", exaggeration_multiplier=multiplier)
        return asyncio.run(StreamingChainResolver(Engine(environment=env), Builder(), scene).resolve_and_stream(root))
    normal, heightened = resolve(1), resolve(4)
    assert heightened.initial_energy_joules == pytest.approx(normal.initial_energy_joules * 4)
    assert heightened.levels[0].object_states_after["prop"]["launch_velocity"] == pytest.approx(
        np.array(normal.levels[0].object_states_after["prop"]["launch_velocity"]) * 2)
    assert heightened.remaining_energy_joules >= 0


def test_chain_keeps_its_environment_if_settings_change_during_geometry_fetch():
    scene = Scene(chain=ChainConfig(depth_limit=2))
    scene.add(SceneObject("source", (-5, 2, 0), (.1, .1, .1), RigidMaterial(1)))
    scene.add(SceneObject("prop", (0, 2, 0), (.1, .1, .1), RigidMaterial(1)))
    scene.add(SceneObject("destination", (1, 2, 0), (.1, .1, .1), RigidMaterial(1), ("static",)))
    engine = Engine(environment=EnvironmentConfig(0, 0))

    class ChangingBuilder(Builder):
        async def fetch_geometry(self, prop_id):
            geometry = await super().fetch_geometry(prop_id)
            engine.gravity = 100
            return geometry

    root = ChainImpact(0, "source", "prop", 1, 1, np.array([0., 2., 0.]),
                       np.array([1., 0., 0.]), np.array([2., 0., 0.]), 2, 2)
    chain = asyncio.run(StreamingChainResolver(engine, ChangingBuilder(), scene).resolve_and_stream(root))
    assert "destination" in chain.objects_affected
    assert chain.environment["gravity_m_s2"] == 0
    assert engine.gravity == 100  # The snapshot does not overwrite a later setup.


def test_predictor_failure_is_not_reported_as_a_successful_empty_collision():
    class FailingEngine(Engine):
        async def predict_secondary_contacts(self, *args, **kwargs):
            raise RuntimeError("predictor unavailable")

    scene = Scene(chain=ChainConfig(depth_limit=1))
    scene.add(SceneObject("prop", (0, 2, 0), (.1, .1, .1), RigidMaterial(1)))
    root = ChainImpact(0, "source", "prop", 1, 1, np.array([0., 2., 0.]),
                       np.array([1., 0., 0.]), np.array([2., 0., 0.]), 2, 2)
    with pytest.raises(RuntimeError, match="predictor unavailable"):
        asyncio.run(StreamingChainResolver(FailingEngine(), Builder(), scene).resolve_and_stream(root))


def test_unsupported_root_energy_is_rejected_before_scene_mutation():
    scene = Scene()
    scene.add(SceneObject("prop", (0, 2, 0), (.1, .1, .1), RigidMaterial(1)))
    state = {}
    root = ChainImpact(0, "source", "prop", 1, 1, np.array([0., 2., 0.]),
                       np.array([1., 0., 0.]), np.array([2., 0., 0.]), 2, 2)
    env = EnvironmentConfig(physics_mode="freeplay", exaggeration_multiplier=1e308)
    with pytest.raises(ValueError, match="finite numeric range"):
        asyncio.run(StreamingChainResolver(Engine(environment=env), Builder(), scene, shared_state=state).resolve_and_stream(root))
    assert state == {}
    assert list(scene.objects["prop"].velocity) == [0, 0, 0]
