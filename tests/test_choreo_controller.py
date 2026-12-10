# PubCast AI — test_choreo_controller.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
from __future__ import annotations

import asyncio

import pytest

from modules.choreography_controller import AvatarSim, ChoreoController


class _FakeHub:
    def __init__(self) -> None:
        self.events = []

    async def broadcast_system_event(self, event):
        self.events.append(event)


def test_cue_action_emits_event():
    hub = _FakeHub()
    controller = ChoreoController(hub, tick_hz=20)

    async def _run():
        payload = await controller.cue_action(
            room="studio",
            avatar_id="pete",
            action="walk",
            intensity=1.2,
            duration=1.8,
        )
        return payload

    payload = asyncio.run(_run())
    assert payload["action"] == "walk"
    assert payload["avatar_id"] == "pete"
    assert hub.events
    assert hub.events[-1]["type"] == "avatar_action_cue"


def test_unknown_action_rejected():
    hub = _FakeHub()
    controller = ChoreoController(hub)

    async def _run():
        try:
            await controller.cue_action(room="studio", avatar_id="pete", action="moonwalk_rocket")
        except ValueError as exc:
            return str(exc)
        return ""

    err = asyncio.run(_run())
    assert "Unknown action" in err


def test_motion_constraints_bound_position():
    hub = _FakeHub()
    controller = ChoreoController(hub)
    avatar = AvatarSim(id="pete", position=[0.0, 0.0, 0.0], rotation=[0.0, 0.0, 0.0])
    controller._avatars = [avatar]
    previous = {"pete": {"position": [0.0, 0.0, 0.0], "rotation": [0.0, 0.0, 0.0]}}
    avatar.position = [9.0, 9.0, 9.0]
    avatar.rotation = [0.0, 720.0, 0.0]

    controller._apply_constraints(previous, dt=0.1)

    c = controller.get_constraints()
    assert c["x_min"] <= avatar.position[0] <= c["x_max"]
    assert c["y_min"] <= avatar.position[1] <= c["y_max"]
    assert c["z_min"] <= avatar.position[2] <= c["z_max"]
    assert abs(avatar.rotation[1]) <= c["max_turn_rate_deg"] * 0.1 + 1e-6


def test_constraints_can_be_disabled():
    hub = _FakeHub()
    controller = ChoreoController(hub)
    controller.set_constraints({"enabled": False})
    avatar = AvatarSim(id="pete", position=[0.0, 0.0, 0.0], rotation=[0.0, 0.0, 0.0])
    controller._avatars = [avatar]
    previous = {"pete": {"position": [0.0, 0.0, 0.0], "rotation": [0.0, 0.0, 0.0]}}
    avatar.position = [9.0, 9.0, 9.0]
    avatar.rotation = [0.0, 720.0, 0.0]

    controller._apply_constraints(previous, dt=0.1)

    assert avatar.position == [9.0, 9.0, 9.0]
    assert avatar.rotation == [0.0, 720.0, 0.0]



def test_playback_finishes_steps_and_emits_each_scheduled_cue_once():
    hub = _FakeHub()
    controller = ChoreoController(hub, tick_hz=60)

    async def run():
        await controller.start(
            room="studio",
            avatars=[{"id": "pete", "position": [-1, 0, 0]}],
            steps=[
                {"avatar_id": "pete", "animation_type": "walk", "start_time": 0,
                 "duration": 0.15, "target_position": [0, 0, 0]},
                {"avatar_id": "pete", "animation_type": "walk", "start_time": 0.15,
                 "duration": 0.15, "target_position": [1, 0, 0]},
            ],
            constraints={"enabled": False},
        )
        await asyncio.wait_for(controller._task, timeout=2)

    asyncio.run(run())
    cues = [event for event in hub.events if event["type"] == "avatar_action_cue"]
    assert [(cue["payload"]["avatar_id"], cue["payload"]["action"]) for cue in cues] == [
        ("pete", "walk"), ("pete", "walk")
    ]
    frames = [event["payload"] for event in hub.events if event["type"] == "choreo_frame"]
    positions = [frame["avatars"][0]["position"][0] for frame in frames]
    assert positions == sorted(positions)
    assert positions[-1] == 1
    assert hub.events[-1]["type"] == "choreo_complete"
    assert not controller.status()["running"]


@pytest.mark.asyncio
async def test_constrained_cue_reaches_bounded_target_before_reporting_completion():
    class Hub:
        def __init__(self):
            self.frames = []
            self.complete = asyncio.Event()

        async def broadcast_system_event(self, event):
            if event["type"] == "choreo_frame":
                frame = event["payload"]["avatars"][0]
                self.frames.append((frame["position"][0], frame["rotation"][1]))
            elif event["type"] == "choreo_complete":
                self.complete.set()

    hub = Hub()
    controller = ChoreoController(hub)
    await controller.start(
        room="stage", avatars=[{"id": "pete"}],
        steps=[
            {"avatar_id": "pete", "animation_type": "walk", "start_time": .04,
             "duration": .001, "target_position": [1.0, 0.0, 0.0]},
            {"avatar_id": "pete", "animation_type": "turn", "start_time": .04,
             "duration": .001, "target_rotation": [0.0, 18.0, 0.0]},
        ],
        tick_hz=40, constraints={"enabled": True, "x_max": .12, "max_horizontal_speed": .5,
                                 "max_turn_rate_deg": 60},
    )
    try:
        await asyncio.wait_for(hub.complete.wait(), timeout=2)
        assert hub.frames[-1] == pytest.approx((.12, 18.0))
        assert any(0 < position < .12 for position, _ in hub.frames)
        assert any(0 < angle < 18 for _, angle in hub.frames)
    finally:
        await controller.stop()
