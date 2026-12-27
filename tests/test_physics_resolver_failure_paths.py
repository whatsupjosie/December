"""Failure, concurrency and numerical boundaries of the real chain resolver.

Backend subclasses below inject faults at awaits. Successful contact propagation
uses the production Scene/Engine/Builder and deformation estimator.
"""
import asyncio
import json
import math

import numpy as np
import pytest

from modules.physics_environment import EnvironmentConfig
from modules.scene_contract import Builder, ChainConfig, Contact, Engine, RigidMaterial, Scene, SceneObject
from modules.streaming_chain_resolver import ChainImpact, StreamingChainResolver, spawn_chain_from_contact


class EmptyGeometry:
    async def fetch_geometry(self, object_id):
        return []


def make_scene(depth=1):
    scene = Scene(chain=ChainConfig(depth_limit=depth))
    scene.add(SceneObject("prop", (0, 2, 0), (.1, .1, .1), RigidMaterial(1)))
    return scene


def make_root(force=(2., 0., 0.), speed=2.):
    return ChainImpact(0, "source", "prop", 1, 1, np.array([0., 2., 0.]),
                       np.array([1., 0., 0.]), np.array(force), math.hypot(*force), speed)


def make_contact():
    return Contact("source", "prop", contact_point=(0, 2, 0),
                   contact_normal=(1, 0, 0), force_vector=(2, 0, 0), relative_velocity=2)


def test_predictor_error_does_not_publish_partial_velocity_or_state():
    class FailedPredictor(Engine):
        async def predict_secondary_contacts(self, *args, **kwargs):
            raise RuntimeError("predictor failed")

    scene, state = make_scene(), {"prop": "original", "other": "preserved"}
    with pytest.raises(RuntimeError, match="predictor failed"):
        asyncio.run(StreamingChainResolver(FailedPredictor(), EmptyGeometry(), scene,
                                           shared_state=state).resolve_and_stream(make_root()))
    assert state == {"prop": "original", "other": "preserved"}
    np.testing.assert_array_equal(scene.objects["prop"].velocity, [0, 0, 0])


def test_later_geometry_error_does_not_publish_the_first_contact():
    class FailedSecondGeometry:
        async def fetch_geometry(self, object_id):
            if object_id == "wall":
                raise RuntimeError("wall geometry failed")
            return []

    scene, state = make_scene(depth=2), {"prop": "original"}
    scene.add(SceneObject("wall", (1, 2, 0), (.1, .1, .1), RigidMaterial(1), ("static",)))
    engine = Engine(environment=EnvironmentConfig(0, 0))
    with pytest.raises(RuntimeError, match="wall geometry failed"):
        asyncio.run(StreamingChainResolver(engine, FailedSecondGeometry(), scene,
                                           shared_state=state).resolve_and_stream(make_root()))
    assert state == {"prop": "original"}
    np.testing.assert_array_equal(scene.objects["prop"].velocity, [0, 0, 0])


def test_spawn_binding_failure_leaves_no_active_placeholder():
    # Only legacy adapters bind during resolver construction. The canonical
    # Engine receives a per-call scene and must retain its existing default.
    class FailedBinding:
        def bind_scene(self, scene):
            raise RuntimeError("bind failed")

    active = {"other": object()}
    before = dict(active)
    with pytest.raises(RuntimeError, match="bind failed"):
        asyncio.run(spawn_chain_from_contact(make_contact(), make_scene(), FailedBinding(),
                                            EmptyGeometry(), active))
    assert active == before


def test_spawn_cancellation_discards_staged_changes_and_releases_registration():
    async def run():
        entered, release = asyncio.Event(), asyncio.Event()

        class PausedPredictor(Engine):
            async def predict_secondary_contacts(self, *args, **kwargs):
                entered.set()
                await release.wait()
                return []

        scene, state, active = make_scene(), {"prop": "original"}, {}
        cid = await spawn_chain_from_contact(make_contact(), scene, PausedPredictor(),
                                             EmptyGeometry(), active, shared_state=state)
        task = active[cid]
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await asyncio.sleep(0)  # Run the registered done callback.
        assert active == {}
        assert state == {"prop": "original"}
        np.testing.assert_array_equal(scene.objects["prop"].velocity, [0, 0, 0])

    asyncio.run(run())


def test_failed_older_task_does_not_remove_a_newer_same_id_registration():
    async def run():
        first_entered, second_entered = asyncio.Event(), asyncio.Event()
        release_first, release_second = asyncio.Event(), asyncio.Event()

        class PausedPredictor(Engine):
            calls = 0

            async def predict_secondary_contacts(self, *args, **kwargs):
                self.calls += 1
                if self.calls == 1:
                    first_entered.set()
                    await release_first.wait()
                    raise RuntimeError("first failed")
                second_entered.set()
                await release_second.wait()
                return []

        scene, active, engine = make_scene(), {}, PausedPredictor()
        cid = await spawn_chain_from_contact(make_contact(), scene, engine, EmptyGeometry(), active)
        first = active[cid]
        await first_entered.wait()
        assert await spawn_chain_from_contact(make_contact(), scene, engine, EmptyGeometry(), active) == cid
        second = active[cid]
        await second_entered.wait()
        release_first.set()
        with pytest.raises(RuntimeError, match="first failed"):
            await first
        await asyncio.sleep(0)
        try:
            assert active.get(cid) is second
        finally:
            second.cancel()
            with pytest.raises(asyncio.CancelledError):
                await second
            await asyncio.sleep(0)
        assert active == {}

    asyncio.run(run())


@pytest.mark.parametrize("changed", ["velocity", "position", "mass", "state", "replacement"])
def test_concurrent_affected_input_change_is_preserved_and_reported(changed):
    async def run():
        scene, state = make_scene(), {"prop": "original"}
        original = scene.objects["prop"]
        entered, release = asyncio.Event(), asyncio.Event()

        class PausedGeometry:
            async def fetch_geometry(self, object_id):
                entered.set()
                await release.wait()
                return []

        task = asyncio.create_task(StreamingChainResolver(Engine(), PausedGeometry(), scene,
                                                         shared_state=state).resolve_and_stream(make_root()))
        await entered.wait()
        if changed == "velocity":
            original.velocity[:] = [7, 8, 9]
        elif changed == "position":
            original.position[:] = [4, 5, 6]
        elif changed == "mass":
            original.rigid.mass = 9
        elif changed == "state":
            state["prop"] = "newer state"
        else:
            scene.objects["prop"] = SceneObject("prop", (8, 9, 10), (.2, .2, .2), RigidMaterial(3))
        release.set()
        with pytest.raises(RuntimeError, match="changed during chain resolution"):
            await task
        assert state == {"prop": "newer state" if changed == "state" else "original"}
        np.testing.assert_array_equal(original.velocity, [7, 8, 9] if changed == "velocity" else [0, 0, 0])
        if changed == "replacement":
            np.testing.assert_array_equal(scene.objects["prop"].velocity, [0, 0, 0])
            assert scene.objects["prop"] is not original

    asyncio.run(run())


def test_unrelated_concurrent_changes_are_not_rolled_back():
    scene, state = make_scene(), {"prop": "original", "other": "original"}
    scene.add(SceneObject("other", (-5, 2, 0), (.1, .1, .1), RigidMaterial(1)))

    class ChangingGeometry:
        async def fetch_geometry(self, object_id):
            state["other"] = "newer state"
            scene.objects["other"].velocity[:] = [7, 8, 9]
            return []

    asyncio.run(StreamingChainResolver(Engine(), ChangingGeometry(), scene,
                                       shared_state=state).resolve_and_stream(make_root()))
    assert state == {"prop": "intact", "other": "newer state"}
    np.testing.assert_array_equal(scene.objects["other"].velocity, [7, 8, 9])
    np.testing.assert_array_equal(scene.objects["prop"].velocity, [2, 0, 0])


def test_extreme_multiplier_with_finite_energy_does_not_publish_nan():
    scene, state = make_scene(), {}
    env = EnvironmentConfig(0, 0, physics_mode="freeplay", exaggeration_multiplier=1e308)
    chain = asyncio.run(StreamingChainResolver(Engine(environment=env), EmptyGeometry(), scene,
                                               shared_state=state).resolve_and_stream(
        make_root(force=(1., 1., 1.), speed=1)))
    assert math.isfinite(chain.initial_energy_joules)
    assert chain.initial_energy_joules == pytest.approx(5e307)
    launch = scene.objects["prop"].velocity
    assert np.isfinite(launch).all()
    assert math.hypot(*launch) == pytest.approx(1e154)
    assert state == {"prop": "intact"}


def test_unrepresentable_launch_energy_fails_before_fetch_or_mutation():
    class CountingGeometry:
        calls = 0

        async def fetch_geometry(self, object_id):
            self.calls += 1
            return []

    scene, state, builder = make_scene(), {"prop": "original"}, CountingGeometry()
    with pytest.raises(ValueError, match="finite numeric range"):
        asyncio.run(StreamingChainResolver(Engine(), builder, scene,
                                           shared_state=state).resolve_and_stream(
            make_root(force=(1e200, 0., 0.), speed=1)))
    assert builder.calls == 0
    assert state == {"prop": "original"}
    np.testing.assert_array_equal(scene.objects["prop"].velocity, [0, 0, 0])


def test_nonfinite_deformation_is_rejected_without_publishing():
    class OneBlockGeometry:
        async def fetch_geometry(self, object_id):
            return [{"id": "one", "pos": [0, 2, 0], "extent": [.05, .05, .05]}]

    scene, state = make_scene(), {"prop": "original"}
    env = EnvironmentConfig(0, 0, physics_mode="freeplay", exaggeration_multiplier=1e308)
    with pytest.raises(ValueError, match="finite numeric range"):
        asyncio.run(StreamingChainResolver(Engine(environment=env), OneBlockGeometry(), scene,
                                           shared_state=state).resolve_and_stream(
            make_root(force=(1., 1., 1.), speed=1)))
    assert state == {"prop": "original"}
    np.testing.assert_array_equal(scene.objects["prop"].velocity, [0, 0, 0])


def test_successful_spawn_propagates_then_publishes_and_cleans_up():
    async def run():
        scene, state, active = make_scene(depth=2), {}, {}
        scene.add(SceneObject("wall", (1, 2, 0), (.1, .1, .1), RigidMaterial(1), ("static",)))
        engine = Engine(environment=EnvironmentConfig(0, 0))
        cid = await spawn_chain_from_contact(make_contact(), scene, engine, Builder(), active,
                                             shared_state=state)
        task = active[cid]
        chain = await task
        await asyncio.sleep(0)
        assert active == {}
        assert len(chain.levels) == 2
        assert set(chain.objects_affected) == {"prop", "wall"}
        assert set(state) == {"prop", "wall"}
        assert chain.levels[1].object_states_after["wall"]["is_static"]
        np.testing.assert_array_equal(scene.objects["wall"].velocity, [0, 0, 0])
        assert np.isfinite(scene.objects["prop"].velocity).all()
        assert 0 <= chain.remaining_energy_joules <= chain.initial_energy_joules

    asyncio.run(run())


def test_per_call_scene_override_uses_local_velocity_without_rebinding():
    bound, snapshot = make_scene(), make_scene()
    snapshot.add(SceneObject("wall", (1, 2, 0), (.1, .1, .1), RigidMaterial(1),
                             velocity=(1, 0, 0)))
    engine = Engine(environment=EnvironmentConfig(0, 0))
    engine.bind_scene(bound)
    contacts = asyncio.run(engine.predict_secondary_contacts("prop", (0, 2, 0), (2, 0, 0), 1,
                                                             scene=snapshot))
    assert len(contacts) == 1
    assert contacts[0].target_id == "wall"
    assert contacts[0].relative_velocity == pytest.approx(1)
    assert engine._scene is bound
    assert asyncio.run(engine.predict_secondary_contacts("prop", (0, 2, 0), (2, 0, 0), 1)) == []


def test_invalid_per_call_scene_is_rejected():
    with pytest.raises(ValueError, match="scene must be a Scene"):
        asyncio.run(Engine().predict_secondary_contacts("prop", (0, 2, 0), (2, 0, 0), 1,
                                                       scene={}))


def test_resolver_passes_staged_inputs_without_publishing_during_prediction():
    scene, state = make_scene(), {"prop": "original"}

    class ObservingEngine(Engine):
        async def predict_secondary_contacts(self, *args, **kwargs):
            staged = kwargs["scene"]
            assert staged is not scene
            assert staged.objects["prop"].rigid is not scene.objects["prop"].rigid
            np.testing.assert_array_equal(staged.objects["prop"].velocity, [2, 0, 0])
            np.testing.assert_array_equal(scene.objects["prop"].velocity, [0, 0, 0])
            assert state == {"prop": "original"}
            return await super().predict_secondary_contacts(*args, **kwargs)

    asyncio.run(StreamingChainResolver(ObservingEngine(), EmptyGeometry(), scene,
                                       shared_state=state).resolve_and_stream(make_root()))
    assert state == {"prop": "intact"}
    np.testing.assert_array_equal(scene.objects["prop"].velocity, [2, 0, 0])


def test_read_only_legacy_predictor_keeps_its_four_argument_signature():
    class LegacyPredictor:
        calls = 0

        async def predict_secondary_contacts(self, source_id, position, velocity, time_budget):
            self.calls += 1
            assert source_id == "prop"
            np.testing.assert_array_equal(velocity, [2, 0, 0])
            return []

    scene, engine = make_scene(), LegacyPredictor()
    asyncio.run(StreamingChainResolver(engine, EmptyGeometry(), scene).resolve_and_stream(make_root()))
    assert engine.calls == 1
    np.testing.assert_array_equal(scene.objects["prop"].velocity, [2, 0, 0])


def test_invalid_contact_fails_before_registering_a_task():
    contact, active = make_contact(), {}
    contact.force_vector = (float("nan"), 0, 0)
    with pytest.raises(ValueError, match="finite"):
        asyncio.run(spawn_chain_from_contact(contact, make_scene(), Engine(), EmptyGeometry(), active))
    assert active == {}


def test_chain_uses_its_config_snapshot_and_preserves_later_configuration():
    scene = make_scene(depth=2)
    scene.add(SceneObject("wall", (1, 2, 0), (.1, .1, .1), RigidMaterial(1), ("static",)))

    class ChangingGeometry:
        async def fetch_geometry(self, object_id):
            scene.chain.max_chain_duration = 0
            scene.chain.depth_limit = 0
            return []

    chain = asyncio.run(StreamingChainResolver(Engine(environment=EnvironmentConfig(0, 0)),
                                               ChangingGeometry(), scene).resolve_and_stream(make_root()))
    assert len(chain.levels) == 2
    assert "wall" in chain.objects_affected
    assert scene.chain.depth_limit == 0
    assert scene.chain.max_chain_duration == 0


def test_real_builder_geometry_reaches_deformation_and_commits_finite_results(tmp_path):
    prop_dir = tmp_path / "pubworld" / "props"
    prop_dir.mkdir(parents=True)
    (prop_dir / "prop.json").write_text(json.dumps({"blocks": [
        {"x": 0, "y": 25, "z": 0, "kind": "cube"},
        {"x": 1, "y": 25, "z": 0, "kind": "cube"},
    ]}), encoding="utf-8")
    scene, state = make_scene(), {}
    scene.objects["prop"].structural_material = "plastic"
    chain = asyncio.run(StreamingChainResolver(Engine(environment=EnvironmentConfig(0, 0)),
                                               Builder(props_dir=tmp_path), scene,
                                               shared_state=state).resolve_and_stream(
        make_root(force=(200., 0., 0.), speed=200)))
    result = chain.levels[0].object_states_after["prop"]
    assert result["affected_blocks"] > 0
    assert 0 <= result["severity"] <= 1
    assert state["prop"] == result["deformation_state"]
    assert np.isfinite(scene.objects["prop"].velocity).all()
    assert 0 <= chain.remaining_energy_joules <= chain.initial_energy_joules
