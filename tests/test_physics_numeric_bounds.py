"""Numeric-range and per-call isolation checks for the physics foundation."""
import asyncio
import math

import pytest

from modules.physics_environment import EnvironmentConfig
from modules.scene_contract import Engine, RigidMaterial, Scene, SceneObject


@pytest.mark.parametrize("field", ["gravity_m_s2", "air_drag", "floor_y", "table_surface_y", "exaggeration_multiplier"])
def test_oversized_integer_is_a_configuration_validation_error(field):
    environment = EnvironmentConfig(physics_mode="freeplay")
    with pytest.raises(ValueError, match="finite number"):
        environment.with_overrides(**{field: 10**1000})
    assert environment.gravity_m_s2 == 9.80665
    assert environment.exaggeration_multiplier == 1.0


def test_oversized_trajectory_input_is_a_validation_error():
    environment = EnvironmentConfig()
    with pytest.raises(ValueError, match="finite number"):
        environment.trajectory_state((0, 0, 0), (0, 0, 0), 10**1000)


def test_finite_high_speed_scan_respects_existing_sample_budget():
    scene = Scene()
    samples = []

    class ObservedTarget(SceneObject):
        def aabb_contains_point(self, point):
            samples.append(tuple(point))
            return super().aabb_contains_point(point)

    scene.add(SceneObject("source", (0, 1, 0), (.1, .1, .1), RigidMaterial(1)))
    scene.add(ObservedTarget("target", (2, 1, 0), (.1, .1, .1), RigidMaterial(1)))
    engine = Engine(environment=EnvironmentConfig(0, 0))
    engine.bind_scene(scene)

    result = asyncio.run(engine.predict_secondary_contacts("source", (0, 1, 0), (1e200, 0, 0), .5))

    assert result == []
    assert len(samples) == 2000
    assert all(math.isfinite(value) for point in samples for value in point)


def test_unrepresentable_speed_is_rejected_before_sampling():
    scene = Scene()
    scene.add(SceneObject("source", (0, 1, 0), (.1, .1, .1), RigidMaterial(1)))
    scene.add(SceneObject("target", (2, 1, 0), (.1, .1, .1), RigidMaterial(1)))
    engine = Engine(environment=EnvironmentConfig(0, 0))
    engine.bind_scene(scene)
    with pytest.raises(ValueError, match="finite numeric range"):
        asyncio.run(engine.predict_secondary_contacts("source", (0, 1, 0), (1.7e308, 1.7e308, 1.7e308), .01))


def test_large_representable_contact_speed_and_normal_remain_finite():
    scene = Scene()
    scene.add(SceneObject("source", (0, 1, 0), (.1, .1, .1), RigidMaterial(1)))
    scene.add(SceneObject("target", (0, 1, 0), (1e160, 1, 1), RigidMaterial(1)))
    engine = Engine(environment=EnvironmentConfig(0, 0))
    engine.bind_scene(scene)

    contacts = asyncio.run(engine.predict_secondary_contacts("source", (0, 1, 0), (1e160, 0, 0), .5))

    assert len(contacts) == 1
    assert contacts[0].relative_velocity == pytest.approx(1e160)
    assert contacts[0].contact_normal == pytest.approx((1, 0, 0))


def test_unrepresentable_relative_contact_speed_is_rejected():
    scene = Scene()
    scene.add(SceneObject("source", (0, 1, 0), (.1, .1, .1), RigidMaterial(1)))
    scene.add(SceneObject("target", (0, 1, 0), (1e308, 1, 1), RigidMaterial(1),
                          velocity=(-1e308, 0, 0)))
    engine = Engine(environment=EnvironmentConfig(0, 0))
    engine.bind_scene(scene)

    with pytest.raises(ValueError, match="finite numeric range"):
        asyncio.run(engine.predict_secondary_contacts("source", (0, 1, 0), (1e308, 0, 0), .5))


def test_large_finite_budget_only_integrates_the_existing_prediction_horizon():
    scene = Scene()
    scene.add(SceneObject("source", (0, 2, 0), (.1, .1, .1), RigidMaterial(1)))
    scene.add(SceneObject("target", (0, 1, 0), (.1, .1, .1), RigidMaterial(1)))
    engine = Engine(environment=EnvironmentConfig(air_drag=0))
    engine.bind_scene(scene)

    contacts = asyncio.run(engine.predict_secondary_contacts("source", (0, 2, 0), (0, 0, 0), 1e200))

    assert len(contacts) == 1
    assert 0 < contacts[0].timestamp <= .9
    assert math.isfinite(contacts[0].relative_velocity)


@pytest.mark.parametrize("budget", [float("inf"), float("-inf"), float("nan"), 10**1000, True, ".5"])
def test_invalid_prediction_budget_is_rejected(budget):
    with pytest.raises(ValueError, match="time_budget must be a finite number"):
        asyncio.run(Engine().predict_secondary_contacts("source", (0, 0, 0), (0, 0, 0), budget))


def test_per_call_environment_is_consumed_without_changing_engine():
    scene = Scene()
    scene.add(SceneObject("source", (0, 2, 0), (.1, .1, .1), RigidMaterial(1)))
    scene.add(SceneObject("target", (0, 1, 0), (.1, .1, .1), RigidMaterial(1)))
    setup = EnvironmentConfig(0, 0)
    engine = Engine(environment=setup)
    engine.bind_scene(scene)

    override_contacts = asyncio.run(engine.predict_secondary_contacts(
        "source", (0, 2, 0), (0, 0, 0), .6,
        environment=EnvironmentConfig(air_drag=0),
    ))
    default_contacts = asyncio.run(engine.predict_secondary_contacts("source", (0, 2, 0), (0, 0, 0), .6))

    assert len(override_contacts) == 1
    assert override_contacts[0].relative_velocity == pytest.approx(9.80665 * override_contacts[0].timestamp)
    assert default_contacts == []
    assert engine.environment == setup


def test_invalid_per_call_environment_does_not_change_engine():
    engine = Engine()
    original = engine.environment
    with pytest.raises(ValueError, match="EnvironmentConfig"):
        asyncio.run(engine.predict_secondary_contacts(
            "source", (0, 2, 0), (0, 0, 0), .6,
            environment={"gravity_m_s2": 0},
        ))
    assert engine.environment is original
