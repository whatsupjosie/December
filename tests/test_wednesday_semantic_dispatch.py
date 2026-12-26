"""Regression checks for atomic semantic publication under bounded recursion."""
import pytest

from modules.evo.event_bus import EventBus
from modules.evo.evo_integration import EVOOrchestrator
from modules.evo.mutation import StateMutationRequest
from modules.evo.semantic_runtime import SemanticRuntime
from modules.evo.vdi_engine import VDISignals


def proposal(value):
    return StateMutationRequest(source="director", role="director", path="scene.pacing", value=value)


def test_recursion_rejection_cannot_commit_unannounced_revision():
    bus = EventBus(max_dispatch_depth=1)
    runtime = SemanticRuntime(event_bus=bus)
    seen = []
    subscription = bus.subscribe("semantic.updated", lambda _: runtime.apply([proposal(0.9)]))
    bus.subscribe("semantic.updated", lambda event: seen.append(event.payload["revision"]))
    first = runtime.apply([proposal(0.7)])
    assert len(first.dispatch.failures) == 1
    assert "recursion limit" in first.dispatch.failures[0].message
    assert runtime.snapshot() is first.state
    assert runtime.snapshot().scene.pacing == 0.7
    assert seen == [1]
    # A subsequent legitimate write is still accepted, without revision holes.
    bus.unsubscribe(subscription)
    second = runtime.apply([proposal(0.9)])
    assert second.state.revision == 2
    assert seen == [1, 2]


def test_noop_at_depth_limit_still_returns_existing_snapshot():
    bus = EventBus(max_dispatch_depth=1)
    runtime = SemanticRuntime(event_bus=bus)
    results = []
    bus.subscribe("semantic.updated", lambda _: results.append(runtime.apply([proposal(0.7)])))
    first = runtime.apply([proposal(0.7)])
    assert first.dispatch.failures == ()
    assert len(results) == 1
    assert not results[0].changed
    assert results[0].state is first.state
    assert results[0].dispatch is None


@pytest.mark.asyncio
async def test_real_tick_keeps_published_revision_when_observer_exhausts_budget():
    bus = EventBus(max_dispatch_depth=1)
    runtime = SemanticRuntime(event_bus=bus)
    seen = []
    bus.subscribe("semantic.updated", lambda _: runtime.apply([proposal(0.9)]))
    bus.subscribe("semantic.updated", lambda event: seen.append(event.payload["revision"]))
    evo = EVOOrchestrator(semantic_runtime=runtime)
    tick = await evo.tick("A real performance tick.", additional_signals=VDISignals(audience_engagement=0.8))
    assert seen == [1]
    assert evo.get_semantic_state() is tick.semantic_state
    assert evo.get_status()["semantic_revision"] == tick.synthesis_params.semantic_revision == 1
    assert "<speak>" in tick.ssml_text
