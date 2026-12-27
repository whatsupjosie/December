"""Elapsed-time constraints on the actual server choreography controller.

The controller receives a requested transform before limiting it. A zero-time
update must therefore retain the last accepted transform, not accept the request.
"""
from __future__ import annotations

import asyncio
import math

import pytest

from modules.choreography_controller import AvatarSim, ChoreoController


def controller_with_avatar():
    controller = ChoreoController(hub=None)
    avatar = AvatarSim(id="timing")
    controller._avatars = [avatar]
    return controller, avatar


def snapshot(avatar):
    return {avatar.id: {"position": list(avatar.position), "rotation": list(avatar.rotation)}}


@pytest.mark.parametrize("hz", [30, 60, 144, 240])
def test_small_motion_and_turn_rates_are_independent_of_update_frequency(hz):
    controller, avatar = controller_with_avatar()
    controller.set_constraints({
        "max_horizontal_speed": 0.05,
        "max_vertical_speed": 0.04,
        "max_turn_rate_deg": 0.03,
    })
    for _ in range(hz):
        previous = snapshot(avatar)
        avatar.position = [1.0, 1.0, 1.0]
        avatar.rotation = [0.0, 90.0, 0.0]
        controller._apply_constraints(previous, 1.0 / hz)

    assert avatar.position == pytest.approx([0.05 / math.sqrt(2), 0.04, 0.05 / math.sqrt(2)])
    assert avatar.rotation == pytest.approx([0.0, 0.03, 0.0])


@pytest.mark.parametrize("dt", [0.0, -0.1, float("nan"), float("inf"), -float("inf")])
def test_invalid_or_nonpositive_elapsed_time_preserves_the_last_accepted_transform(dt):
    controller, avatar = controller_with_avatar()
    avatar.position = [0.1, 0.2, -0.1]
    avatar.rotation = [4.0, 5.0, 6.0]
    previous = snapshot(avatar)
    avatar.position = [1.0, 1.0, 1.0]
    avatar.rotation = [40.0, 60.0, 40.0]
    controller._apply_constraints(previous, dt)
    assert avatar.position == previous[avatar.id]["position"]
    assert avatar.rotation == previous[avatar.id]["rotation"]


@pytest.mark.parametrize("dt", [0.0, float("nan"), 0.1])
def test_disabled_constraints_continue_to_leave_the_requested_transform_alone(dt):
    controller, avatar = controller_with_avatar()
    controller.set_constraints({"enabled": False})
    previous = snapshot(avatar)
    avatar.position = [9.0, 9.0, 9.0]
    avatar.rotation = [80.0, 200.0, 80.0]
    controller._apply_constraints(previous, dt)
    assert avatar.position == [9.0, 9.0, 9.0]
    assert avatar.rotation == [80.0, 200.0, 80.0]


@pytest.mark.parametrize("dt", [0.0, float("nan"), 0.1])
def test_first_frame_still_applies_authored_hard_bounds(dt):
    controller, avatar = controller_with_avatar()
    avatar.position = [9.0, 9.0, 9.0]
    controller._apply_constraints({}, dt)
    assert avatar.position == [2.4, 1.8, 2.0]


@pytest.mark.parametrize("target", [[1.0, 1.0, 1.0], [5e-10, 0.0, 0.0]])
def test_zero_rate_limits_allow_no_creep_even_for_subnanounit_requests(target):
    controller, avatar = controller_with_avatar()
    controller.set_constraints({
        "max_horizontal_speed": 0.0,
        "max_vertical_speed": 0.0,
        "max_turn_rate_deg": 0.0,
    })
    previous = snapshot(avatar)
    avatar.position = list(target)
    avatar.rotation = [0.0, 20.0, 0.0]
    controller._apply_constraints(previous, 0.1)
    assert avatar.position == [0.0, 0.0, 0.0]
    assert avatar.rotation == [0.0, 0.0, 0.0]


def test_a_small_elapsed_interval_gets_only_its_proportional_motion_budget():
    controller, avatar = controller_with_avatar()
    controller.set_constraints({
        "max_horizontal_speed": 0.1,
        "max_vertical_speed": 0.2,
        "max_turn_rate_deg": 0.3,
    })
    previous = snapshot(avatar)
    avatar.position = [1.0, 1.0, 0.0]
    avatar.rotation = [0.0, 90.0, 0.0]
    controller._apply_constraints(previous, 0.001)
    assert avatar.position == pytest.approx([0.0001, 0.0002, 0.0])
    assert avatar.rotation == pytest.approx([0.0, 0.0003, 0.0])


def test_requests_inside_the_motion_budget_are_not_amplified():
    controller, avatar = controller_with_avatar()
    previous = snapshot(avatar)
    avatar.position = [0.001, 0.002, -0.001]
    avatar.rotation = [0.0, 0.003, 0.0]
    controller._apply_constraints(previous, 0.1)
    assert avatar.position == pytest.approx([0.001, 0.002, -0.001])
    assert avatar.rotation == pytest.approx([0.0, 0.003, 0.0])


def test_shortest_turn_across_angle_wrap_keeps_the_authored_rate():
    controller, avatar = controller_with_avatar()
    controller.set_constraints({"max_turn_rate_deg": 10.0})
    avatar.rotation = [0.0, 170.0, 0.0]
    for expected in [180.0, 190.0, 190.0]:
        previous = snapshot(avatar)
        avatar.rotation = [0.0, -170.0, 0.0]
        controller._apply_constraints(previous, 1.0)
        assert avatar.rotation[1] == pytest.approx(expected)


class PlaybackHub:
    def __init__(self):
        self.events = []

    async def broadcast_system_event(self, event):
        self.events.append(event)


@pytest.mark.asyncio
@pytest.mark.parametrize("constraints,step,blocked_limit", [
    ({"max_horizontal_speed": 0.0},
     {"animation_type": "walk", "target_position": [.03, 0.0, 0.0]},
     "max_horizontal_speed"),
    ({"max_vertical_speed": 0.0},
     {"animation_type": "walk", "target_position": [0.0, .03, 0.0]},
     "max_vertical_speed"),
    ({"max_turn_rate_deg": 0.0},
     {"animation_type": "turn", "target_rotation": [0.0, .3, 0.0]},
     "max_turn_rate_deg"),
    ({"max_horizontal_speed": -1.0},
     {"animation_type": "walk", "target_position": [.03, 0.0, 0.0]},
     "max_horizontal_speed"),
    # Combined position error must use the same tolerance as completion.
    ({"max_horizontal_speed": 0.0, "max_vertical_speed": 0.0},
     {"animation_type": "walk", "target_position": [8e-7, 8e-7, 0.0]},
     "max_horizontal_speed"),
])
async def test_playback_reports_a_blocked_final_pose_instead_of_settling_forever(
    constraints, step, blocked_limit
):
    hub = PlaybackHub()
    controller = ChoreoController(hub, tick_hz=60)
    await controller.start(
        room="zero-rate-review", avatars=[{"id": "timing"}],
        steps=[{"avatar_id": "timing", "start_time": .04, "duration": .001, **step}],
        constraints=constraints,
    )
    try:
        # Exercise the actual runtime and asynchronous completion loop, not only
        # the transform limiter. A frozen coordinate cannot settle by waiting.
        await asyncio.wait_for(asyncio.shield(controller._task), timeout=.5)
        assert not controller.status()["running"]
        assert all(step.completed for step in controller._choreo.steps)
        assert controller._avatars[0].position == [0.0, 0.0, 0.0]
        assert controller._avatars[0].rotation == [0.0, 0.0, 0.0]
        errors = [event for event in hub.events if event["type"] == "choreo_error"]
        assert len(errors) == 1
        assert errors[0]["payload"]["room"] == "zero-rate-review"
        assert "blocked" in errors[0]["payload"]["error"]
        assert blocked_limit in errors[0]["payload"]["error"]
        assert controller.status()["last_error"] == errors[0]["payload"]["error"]
        assert not any(event["type"] == "choreo_complete" for event in hub.events)
    finally:
        controller._running = False
        await controller.stop()
    assert hub.events[-1]["type"] == "choreo_stop"


@pytest.mark.asyncio
async def test_zero_limits_for_already_satisfied_dimensions_allow_completion():
    hub = PlaybackHub()
    controller = ChoreoController(hub, tick_hz=60)
    await controller.start(
        room="reachable-review", avatars=[{"id": "timing"}],
        steps=[{"avatar_id": "timing", "animation_type": "walk", "start_time": .04,
                "duration": .001, "target_position": [.03, 0.0, 0.0]}],
        constraints={"max_vertical_speed": 0.0, "max_turn_rate_deg": 0.0},
    )
    try:
        await asyncio.wait_for(asyncio.shield(controller._task), timeout=.5)
        assert controller._avatars[0].position == pytest.approx([.03, 0.0, 0.0])
        assert not controller.status()["running"]
        assert controller.status()["last_error"] is None
        assert sum(event["type"] == "choreo_complete" for event in hub.events) == 1
        assert not any(event["type"] == "choreo_error" for event in hub.events)
    finally:
        controller._running = False
        await controller.stop()


@pytest.mark.asyncio
async def test_blocked_playback_can_restart_after_the_limit_is_changed():
    hub = PlaybackHub()
    controller = ChoreoController(hub, tick_hz=60)
    steps = [{"avatar_id": "timing", "animation_type": "walk", "start_time": .04,
              "duration": .001, "target_position": [.03, 0.0, 0.0]}]
    try:
        await controller.start(room="retry-review", avatars=[{"id": "timing"}],
                               steps=steps, constraints={"max_horizontal_speed": 0.0})
        await asyncio.wait_for(asyncio.shield(controller._task), timeout=.5)
        assert controller.status()["last_error"]
        await controller.start(room="retry-review", avatars=[{"id": "timing"}],
                               steps=steps, constraints={"max_horizontal_speed": 2.2})
        await asyncio.wait_for(asyncio.shield(controller._task), timeout=.5)
        assert controller.status()["last_error"] is None
        assert controller._avatars[0].position == pytest.approx([.03, 0.0, 0.0])
        assert sum(event["type"] == "choreo_error" for event in hub.events) == 1
        assert sum(event["type"] == "choreo_complete" for event in hub.events) == 1
    finally:
        controller._running = False
        await controller.stop()
