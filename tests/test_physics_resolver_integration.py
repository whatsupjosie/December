"""Recovered transaction behavior alongside the newer scene/time contracts."""
import asyncio
import math

import numpy as np
import pytest

from modules.physics_environment import EnvironmentConfig
from modules.scene_contract import Builder, ChainConfig, Contact, Engine, RigidMaterial, Scene, SceneObject
from modules.streaming_chain_resolver import ChainImpact, StreamingChainResolver, spawn_chain_from_contact


def make_scene(wall="wall", wall_x=1.0, depth=2):
    scene = Scene(chain=ChainConfig(depth_limit=depth))
    scene.add(SceneObject("prop", (0, 2, 0), (.1, .1, .1), RigidMaterial(1)))
    scene.add(SceneObject(wall, (wall_x, 2, 0), (.1, .1, .1), RigidMaterial(1), ("static",)))
    return scene


def make_root(timestamp=100.0):
    return ChainImpact(timestamp, "source", "prop", 1, 1, np.array([0., 2., 0.]),
                       np.array([1., 0., 0.]), np.array([2., 0., 0.]), 2, 2)


def test_two_concurrent_canonical_resolvers_use_staged_scenes_without_rebinding():
    async def run():
        first, second, default = make_scene("first_wall", .8), make_scene("second_wall", 1.2), make_scene("default_wall", .3)
        entered = 0
        both_entered = asyncio.Event()

        class PausedBuilder(Builder):
            async def fetch_geometry(self, object_id):
                nonlocal entered
                if object_id == "prop":
                    entered += 1
                    if entered == 2:
                        both_entered.set()
                    await both_entered.wait()
                return []

        class ObservingEngine(Engine):
            bind_calls = 0
            observed_scenes = []

            def bind_scene(self, scene):
                self.bind_calls += 1
                super().bind_scene(scene)

            async def predict_secondary_contacts(self, *args, **kwargs):
                staged = kwargs["scene"]
                assert staged is not first and staged is not second and staged is not default
                self.observed_scenes.append(set(staged.objects))
                assert self._scene is default
                return await super().predict_secondary_contacts(*args, **kwargs)

        engine = ObservingEngine(environment=EnvironmentConfig(0, 0))
        engine.bind_scene(default)
        states = [{}, {}]
        chains = await asyncio.gather(
            StreamingChainResolver(engine, PausedBuilder(), first, shared_state=states[0]).resolve_and_stream(make_root(100)),
            StreamingChainResolver(engine, PausedBuilder(), second, shared_state=states[1]).resolve_and_stream(make_root(200)),
        )
        assert engine.bind_calls == 1 and engine._scene is default
        assert len(engine.observed_scenes) == 2
        assert {frozenset(ids) for ids in engine.observed_scenes} == {
            frozenset({"prop", "first_wall"}), frozenset({"prop", "second_wall"})}
        for chain, state, wall, start in zip(chains, states, ("first_wall", "second_wall"), (100, 200)):
            assert set(chain.objects_affected) == {"prop", wall}
            assert set(state) == {"prop", wall}
            assert len(chain.levels) == 2 and start < chain.levels[1].timestamp <= start + .9
        assert np.array_equal(default.objects["prop"].velocity, np.zeros(3))

    asyncio.run(run())


def test_canonical_spawn_does_not_call_a_legacy_binding_hook_or_leave_registration():
    class CanonicalEngine(Engine):
        def bind_scene(self, scene):
            raise AssertionError("canonical resolution must not rebind a shared default")

    async def run():
        scene, active = make_scene(), {}
        contact = Contact("source", "prop", timestamp=100, contact_point=(0, 2, 0),
                          contact_normal=(1, 0, 0), force_vector=(2, 0, 0), relative_velocity=2)
        engine = CanonicalEngine(environment=EnvironmentConfig(0, 0))
        cid = await spawn_chain_from_contact(contact, scene, engine, Builder(), active)
        chain = await active[cid]
        await asyncio.sleep(0)
        assert active == {} and set(chain.objects_affected) == {"prop", "wall"}
        assert not hasattr(engine, "_scene")

    asyncio.run(run())


def test_environment_api_names_share_one_snapshot():
    environment = EnvironmentConfig(0, 0, physics_mode="freeplay", exaggeration_multiplier=4)
    chain = asyncio.run(StreamingChainResolver(Engine(environment=environment), Builder(), make_scene()).resolve_and_stream(make_root()))
    assert chain.environment is chain.environment_metadata
    assert chain.environment_metadata == environment.to_dict()
    assert chain.initial_energy_joules == pytest.approx(8)


def test_secondary_times_accumulate_across_launches_without_resetting_duration_budget():
    scene = Scene(chain=ChainConfig(depth_limit=3, max_chain_duration=1))
    for object_id, x in (("prop", 0), ("middle", 1), ("end", 2)):
        scene.add(SceneObject(object_id, (x, 2, 0), (.1, .1, .1), RigidMaterial(1),
                              ("static",) if object_id == "end" else ()))

    class KnownContacts(Engine):
        budgets = []

        async def predict_secondary_contacts(self, source_id, position, velocity, time_budget, **kwargs):
            self.budgets.append(time_budget)
            target, elapsed = {"prop": ("middle", .2), "middle": ("end", .3)}[source_id]
            return [Contact(source_id, target, timestamp=elapsed, attacker_mass=1,
                            contact_point=(1 if target == "middle" else 2, 2, 0),
                            contact_normal=(1, 0, 0), force_vector=(2, 0, 0), relative_velocity=2)]

    root = make_root(100)
    root.relative_velocity = 10
    engine = KnownContacts(environment=EnvironmentConfig(0, 0))
    chain = asyncio.run(StreamingChainResolver(engine, Builder(), scene).resolve_and_stream(root))
    assert [level.timestamp for level in chain.levels] == pytest.approx([100, 100.2, 100.5])
    assert engine.budgets == pytest.approx([1, .8])
    assert set(chain.objects_affected) == {"prop", "middle", "end"}


def test_secondary_timestamp_overflow_aborts_the_whole_staged_chain():
    class UnrepresentableTime(Engine):
        async def predict_secondary_contacts(self, *args, **kwargs):
            return [Contact("prop", "wall", timestamp=1.7e308, attacker_mass=1,
                            contact_point=(1, 2, 0), contact_normal=(1, 0, 0),
                            force_vector=(2, 0, 0), relative_velocity=2)]

    scene, state = make_scene(), {"prop": "original"}
    with pytest.raises(ValueError, match="secondary timestamp exceeds finite numeric range"):
        asyncio.run(StreamingChainResolver(UnrepresentableTime(), Builder(), scene,
                                           shared_state=state).resolve_and_stream(make_root(1.7e308)))
    assert state == {"prop": "original"}
    assert all(np.array_equal(obj.velocity, np.zeros(3)) for obj in scene.objects.values())


@pytest.mark.parametrize("field", ["attacker_mass", "target_mass", "duration"])
def test_existing_positive_contact_contract_survives_the_transaction_merge(field):
    root = make_root()
    setattr(root, field, 0)
    with pytest.raises(ValueError, match=field + " must be positive"):
        root.validate()
    with pytest.raises(ValueError, match=field + " must be positive"):
        asyncio.run(StreamingChainResolver(Engine(), Builder(), make_scene()).resolve_and_stream(root))


def test_caller_contact_mutation_after_await_does_not_rewrite_the_pinned_impact():
    root = make_root()

    class ChangingBuilder(Builder):
        async def fetch_geometry(self, object_id):
            root.force_vector[:] = [math.inf, 0, 0]
            root.timestamp = 900
            return []

    chain = asyncio.run(StreamingChainResolver(Engine(environment=EnvironmentConfig(0, 0)),
                                               ChangingBuilder(), make_scene()).resolve_and_stream(root))
    assert chain.root_impact is not root and chain.root_impact.timestamp == 100
    np.testing.assert_array_equal(chain.root_impact.force_vector, [2, 0, 0])
    assert len(chain.levels) == 2 and 100 < chain.levels[1].timestamp < 101
