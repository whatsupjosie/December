"""Recovered chain consumer uses the shared environment and reports failures.

This is a component contract. No test here claims the currently unmounted
StreamingChainResolver is a production Voxel simulation owner.
"""
import asyncio
import copy

import numpy as np
import pytest

from modules.physics_environment import EnvironmentConfig
from modules.scene_contract import Builder, Engine, RigidMaterial, Scene, SceneObject
from modules.streaming_chain_resolver import ChainImpact, StreamingChainResolver


def scene_and_root(timestamp=100.0):
    scene = Scene()
    scene.add(SceneObject("hand", (-1, 1, 0), (.05, .05, .05), RigidMaterial(1)))
    scene.add(SceneObject("prop", (0, 1, 0), (.05, .05, .05), RigidMaterial(1)))
    scene.add(SceneObject("wall", (.8, 1, 0), (.06, .06, .06), RigidMaterial(10), ("static",)))
    root = ChainImpact(timestamp, "hand", "prop", 1.0, 1.0,
                       np.array([0.0, 1.0, 0.0]), np.array([1.0, 0.0, 0.0]),
                       np.array([2.0, 0.0, 0.0]), 2.0, 2.0)
    return scene, root


def test_resolver_does_not_rebind_a_shared_engine_default_scene():
    scene, _ = scene_and_root()
    engine = Engine(environment=EnvironmentConfig(0, 0))
    previous_scene = Scene()
    engine.bind_scene(previous_scene)
    StreamingChainResolver(engine, Builder(), scene)
    assert engine._scene is previous_scene


def test_chain_pins_environment_across_await_and_offsets_contact_time():
    scene, root = scene_and_root()
    original = EnvironmentConfig(0, 0)
    engine = Engine(environment=original)

    class ConcurrentEditBuilder(Builder):
        async def fetch_geometry(self, prop_id):
            engine.environment = original.with_overrides(gravity_m_s2=100)
            await asyncio.sleep(0)
            return await super().fetch_geometry(prop_id)

    chain = asyncio.run(StreamingChainResolver(engine, ConcurrentEditBuilder(), scene).resolve_and_stream(root))
    assert len(chain.levels) >= 2, "the snapshot's zero-gravity path should hit the wall"
    assert chain.levels[1].impacts[0].target_id == "wall"
    assert root.timestamp < chain.levels[1].timestamp <= root.timestamp + .9
    assert chain.environment_metadata == original.to_dict()
    assert engine.environment.gravity_m_s2 == 100
    assert not hasattr(engine, "_scene"), "per-call scene must not become another request's default"


def test_environment_changes_actual_chain_contact_not_only_metadata():
    hit_scene, hit_root = scene_and_root()
    miss_scene, miss_root = scene_and_root()
    hit = asyncio.run(StreamingChainResolver(Engine(environment=EnvironmentConfig(0, 0)), Builder(), hit_scene).resolve_and_stream(hit_root))
    miss = asyncio.run(StreamingChainResolver(Engine(environment=EnvironmentConfig(100, 0)), Builder(), miss_scene).resolve_and_stream(miss_root))
    assert "wall" in hit.objects_affected
    assert "wall" not in miss.objects_affected
    assert len(hit.levels) > len(miss.levels)


def test_invalid_trajectory_fails_before_live_launch_or_shared_state_mutation():
    scene, root = scene_and_root()
    root.contact_point[1] = -1.7e308
    engine = Engine(environment=EnvironmentConfig(1.7e308, 0))
    state = {"existing": "intact"}
    before = copy.deepcopy(state)
    velocities = {oid: obj.velocity.copy() for oid, obj in scene.objects.items()}
    with pytest.raises(ValueError, match="finite numeric range"):
        asyncio.run(StreamingChainResolver(engine, Builder(), scene, shared_state=state).resolve_and_stream(root))
    assert state == before
    assert all(np.array_equal(obj.velocity, velocities[oid]) for oid, obj in scene.objects.items())


@pytest.mark.parametrize("field", ["force_vector", "contact_point", "contact_normal"])
def test_nonfinite_contact_is_rejected_before_geometry_or_mutation(field):
    scene, root = scene_and_root()
    getattr(root, field)[0] = float("inf")
    state = {}
    with pytest.raises(ValueError, match="finite"):
        asyncio.run(StreamingChainResolver(Engine(), Builder(), scene, shared_state=state).resolve_and_stream(root))
    assert state == {}
    assert all(np.array_equal(obj.velocity, np.zeros(3)) for obj in scene.objects.values())
