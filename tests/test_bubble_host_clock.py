"""The mounted choreography owner advances Bubble once for a resolved scene frame.

Ingress, reads and attention do not represent elapsed time. These tests exercise
the existing host route, the real controller and the promoted spatial engine.
"""
from __future__ import annotations

import copy
import math
from threading import Event

import pytest

from modules import bubble_routes
from modules.bubble_stack import BonePresence, BubbleGridConfig, BubbleStack, ObjectPresence
from modules.bubble_stack_pikpc.core import OrderEvent, OrderEventType, Vec3
from modules.bubble_stack_pikpc.engine import BubbleStackEngine


def configured(room="frame-clock"):
    stack = BubbleStack(BubbleGridConfig(room, dimensions=(4, 3, 4)))
    stack.set_ai_presence(["jeremy"])
    return stack


def test_ingress_population_attention_and_reads_do_not_advance_scene_time():
    stack = configured()
    for index in range(12):
        actor = f"actor-{index}"
        stack.set_ai_presence(["jeremy", actor])
        stack.ingest_skeleton_frame(actor, [BonePresence(actor, "root", (1, 1, 1))])
        stack.ingest_object(ObjectPresence(f"prop-{index}", "prop", (2, 1, 1)))
        stack.build_stat()
        stack.build_ai_context()
        stack._pikpc_engine.query_point(Vec3(100 + index, 0, 0))
    assert stack._pikpc_engine.time_seconds == 0.0
    result = stack.tick(.125)
    assert result.dt == .125
    assert result.time_seconds == .125
    assert len(result.object_reports) == 24
    stack._pikpc_engine.apply_external_event(
        OrderEvent(OrderEventType.CAMERA_ATTENTION, Vec3(1, 1, 1), 1.0)
    )
    stack.build_ai_context()
    assert stack._pikpc_engine.time_seconds == .125


def test_sleep_pause_and_reconfigure_do_not_invent_elapsed_time():
    stack = configured()
    stack.ingest_skeleton_frame("pete", [BonePresence("pete", "root", (1, 1, 1))])
    stack.tick(.2)
    stack.set_ai_presence([])
    stack.ingest_skeleton_frame("pete", [BonePresence("pete", "root", (2, 1, 1))])
    assert stack.tick(3.0) is None
    assert stack._pikpc_engine.time_seconds == .2
    stack.set_ai_presence(["jeremy"])
    assert stack._pikpc_engine.time_seconds == .2
    result = stack.tick(.3)
    assert result.time_seconds == .5
    assert result.object_reports["bone:pete:root"].center == (2, 1, 1)
    stack.configure(BubbleGridConfig("new-scene", dimensions=(4, 3, 4)))
    assert stack._pikpc_engine.time_seconds == 0
    assert not stack._pikpc_engine.objects


@pytest.mark.parametrize("dt", [True, 0.0, -1.0, float("nan"), float("inf")])
def test_bad_tick_preserves_pending_frame_and_engine_state(dt):
    stack = configured()
    stack.ingest_object(ObjectPresence("p", "prop", (1, 1, 1)))
    before = copy.deepcopy((stack._pikpc_frame_objects, stack._events))
    with pytest.raises(ValueError):
        stack.tick(dt)
    assert (stack._pikpc_frame_objects, stack._events) == before
    assert stack._pikpc_engine.time_seconds == 0
    assert not stack._pikpc_engine.objects
    assert stack.pikpc_active


def test_scene_clock_overflow_fails_before_mutation_and_small_dt_is_not_inflated():
    engine = BubbleStackEngine()
    assert engine.step([], dt=1e-12).time_seconds == 1e-12
    engine.step([], dt=1e308)
    before = (engine.time_seconds, engine.snapshots(False), list(engine.last_events))
    with pytest.raises(ValueError, match="time"):
        engine.step([], dt=1e308)
    assert (engine.time_seconds, engine.snapshots(False), engine.last_events) == before
    assert math.isfinite(engine.time_seconds)


def test_invalid_second_actor_cannot_half_apply_a_choreography_frame(monkeypatch):
    stack = configured()
    monkeypatch.setitem(bubble_routes._stacks, stack.room_id, stack)
    before = copy.deepcopy((stack._pikpc_frame_objects, stack._events))
    payload = {"room": stack.room_id, "avatars": [
        {"id": "pete", "position": [1, 1, 1]},
        {"id": "other", "position": [1, float("inf"), 1]},
    ]}
    with pytest.raises(ValueError):
        bubble_routes.consume_choreography_frame(stack.room_id, payload, .1)
    assert (stack._pikpc_frame_objects, stack._events) == before
    assert not stack._last_actor_bubbles
    assert stack._pikpc_engine.time_seconds == 0


def test_mounted_choreography_uses_one_clock_and_the_same_resolved_pose(client, main_module, monkeypatch):
    room = "host-bubble-frame-contract"
    stack = configured(room)
    monkeypatch.setitem(bubble_routes._stacks, room, stack)
    frames = []
    ticks = []
    completed = Event()
    original_step = stack._pikpc_engine.step

    def observe_step(objects, dt=None):
        result = original_step(objects, dt)
        ticks.append(result)
        return result

    monkeypatch.setattr(stack._pikpc_engine, "step", observe_step)

    def observe(_kind, _room, message):
        payload = message.get("payload") or {}
        if payload.get("room") != room:
            return
        if message.get("type") == "choreo_frame":
            frames.append(copy.deepcopy(payload))
        if message.get("type") in {"choreo_complete", "choreo_error"}:
            completed.set()

    observer = main_module.hub.add_event_observer(observe)
    constraints = main_module.choreo_controller.get_constraints()
    try:
        response = client.post("/api/choreo/start", json={
            "room": room,
            "constraints": {"enabled": False},
            "avatars": [{"id": f"a-{i}"} for i in range(4)],
            "steps": [{"avatar_id": f"a-{i}", "animation_type": "move", "duration": .13,
                       "target_position": [1.0 + .1 * i, .5, 0.0]} for i in range(4)],
        })
        assert response.status_code == 200, response.text
        assert completed.wait(3), "mounted scene did not complete"
        assert main_module.choreo_controller.status()["last_error"] is None
        assert len(frames) >= 2
        assert len(ticks) == len(frames), "each complete scene must advance once, regardless of actor count"
        assert ticks[-1].time_seconds == pytest.approx(frames[-1]["time"])
        for frame, tick in zip(frames, ticks):
            assert frame["scene_time_seconds"] == pytest.approx(tick.time_seconds)
            for avatar in frame["avatars"]:
                assert tick.object_reports[f"bone:{avatar['id']}:root"].center == pytest.approx(avatar["position"])

        final_time = stack._pikpc_engine.time_seconds
        client.post("/api/choreo/stop")
        client.get(f"/api/bubble-stack/{room}/status")
        client.post(f"/api/bubble-stack/{room}/skeleton-frame", json={
            "actor_id": "extra", "bones": {"root": [1, 1, 1]},
        })
        assert stack._pikpc_engine.time_seconds == final_time

        # A new authored sequence keeps the room clock; it cannot reset or add
        # the stopped wall time. Only its own frame deltas are accumulated.
        completed.clear()
        previous_frames = len(frames)
        response = client.post("/api/choreo/start", json={
            "room": room, "constraints": {"enabled": False},
            "steps": [{"avatar_id": "a-0", "animation_type": "move", "duration": .08,
                       "target_position": [2.0, .5, 0.0]}],
        })
        assert response.status_code == 200, response.text
        assert completed.wait(3)
        assert len(frames) > previous_frames
        assert stack._pikpc_engine.time_seconds == pytest.approx(final_time + frames[-1]["time"])
    finally:
        client.post("/api/choreo/stop")
        client.post("/api/choreo/constraints", json=constraints)
        main_module.hub.remove_event_observer(observer)
