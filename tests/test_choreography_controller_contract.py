from __future__ import annotations

import asyncio
import time
from threading import Event
from types import SimpleNamespace

from modules import choreography_runtime
from modules.choreography_controller import AvatarSim, ChoreoController


class _FakeHub:
    def __init__(self) -> None:
        self.events = []

    async def broadcast_system_event(self, event):
        self.events.append(event)


def test_mounted_rehearsal_progresses_when_wall_clock_moves_back(client, main_module, monkeypatch):
    room = "rehearsal-clock-contract"
    events = []
    completed = Event()

    def observe(_kind, _room, message):
        if (message.get("payload") or {}).get("room") == room:
            events.append(message)
            if message.get("type") == "choreo_complete":
                completed.set()

    times = iter([60.0])
    monkeypatch.setattr(choreography_runtime, "time", SimpleNamespace(
        time=lambda: next(times, 40.0),
        monotonic=time.monotonic,
    ))
    observer = main_module.hub.add_event_observer(observe)
    constraints = main_module.choreo_controller.get_constraints()
    try:
        response = client.post("/api/choreo/start", json={
            "room": room,
            "constraints": {"enabled": False},
            "steps": [{"avatar_id": "pete", "animation_type": "walk", "duration": .15,
                       "target_position": [1.0, 0.0, 0.0]}],
        })
        assert response.status_code == 200, response.text
        assert completed.wait(2), "the rehearsal did not finish after the wall-clock adjustment"
        frames = [event["payload"] for event in events if event["type"] == "choreo_frame"]
        assert len(frames) >= 2
        assert 0 <= frames[0]["time"] < frames[-1]["time"]
        assert frames[-1]["avatars"][0]["position"] == [1.0, 0.0, 0.0]
        assert sum(event["type"] == "avatar_action_cue" for event in events) == 1
    finally:
        client.post("/api/choreo/stop")
        client.post("/api/choreo/constraints", json=constraints)
        main_module.hub.remove_event_observer(observer)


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
