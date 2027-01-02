"""Failure and concurrency checks for the real Cricket outbox and Jeeves incident store."""
import asyncio
import json
import time
from threading import Event

import pytest

from modules.cricket_line import CricketLine
from modules.jeeves import bridge_observation
from modules.jeeves_maintenance import IncidentChanged, Maintenance
from modules.jeremy_cases import JeremyCases


SCOPE = "a" * 24


def audio_both_working(scope):
    assert scope == SCOPE
    return {symptom: {"state": "working", "evidence": "Test meter observation", "sampled": time.time()}
            for symptom in ("program_meter", "host_meter")}


@pytest.mark.asyncio
async def test_outbox_and_escalation_survive_failed_delivery(tmp_path):
    line = CricketLine(tmp_path / "line.db")
    cases = JeremyCases(tmp_path / "cases.db")
    report = line.open("guest", "Guest", "maintenance", "private words",
                       request_id="r-meter", maintenance_symptom="program_meter", maintenance_scope=SCOPE)["report"]
    assert not report["maintenance_delivered"]
    probes = {"program_audio": audio_both_working}
    calls = []

    async def temporarily_unavailable(incident_id, priority, evidence):
        calls.append(incident_id)
        assert "private words" not in str(evidence)
        raise OSError("Intake unavailable")

    service = Maintenance(cases, probes, escalate=temporarily_unavailable)
    # Simulate a delivery interrupted after the incident commit and before acknowledging the line.
    incident_id = await service.accept(report["id"], "program_meter", SCOPE, report["created"])
    report = CricketLine(line.path).undelivered_maintenance()[0]
    assert report["maintenance_symptom"] == "program_meter"
    del service

    reopened = Maintenance(JeremyCases(cases.path), probes, escalate=temporarily_unavailable)
    await reopened.recover(CricketLine(line.path))
    assert line.undelivered_maintenance() == []
    row = reopened.get(incident_id)
    assert row["closed"] is None and len(row["reports"]) == len(row["checkpoints"]) == 1

    handed = await reopened.act(incident_id, row["revision"], "escalate", "owner")
    assert handed["escalation"] == "escalate" and handed["closed"] is None
    assert calls == [incident_id]

    async def available(ref, _, evidence):
        calls.append(ref)
        assert set(evidence["symptoms"]) == {"program_meter"}
        return "J-actual-intake"

    recovered = Maintenance(JeremyCases(cases.path), probes, escalate=available)
    await recovered.recover(line)
    await recovered.recover(line)
    assert calls == [incident_id, incident_id]
    assert recovered.get(incident_id)["escalation"] == "escalated"


@pytest.mark.asyncio
async def test_new_symptom_during_verification_invalidates_the_result(tmp_path, monkeypatch):
    service = Maintenance(JeremyCases(tmp_path / "cases.db"), {"program_audio": audio_both_working})
    incident_id = await service.accept("C-original", "program_meter", SCOPE, time.time())
    running, unblock = Event(), Event()

    from modules import jeeves_maintenance

    async def slow_sample(probes, target, scope):
        running.set()
        assert await asyncio.to_thread(unblock.wait, 10)
        return audio_both_working(scope)

    monkeypatch.setattr(jeeves_maintenance, "inspect_maintenance", slow_sample)
    task = asyncio.create_task(service.act(incident_id, service.get(incident_id)["revision"], "verify", "owner"))
    try:
        assert await asyncio.to_thread(running.wait, 10)
        assert await asyncio.to_thread(service._accept, "C-new", "host_meter", SCOPE, time.time()) == incident_id
    finally:
        unblock.set()
    with pytest.raises(IncidentChanged):
        await task
    assert service.get(incident_id)["closed"] is None
    await service.initial_check()
    row = service.get(incident_id)
    assert row["symptoms"] == ["host_meter", "program_meter"]
    assert not any(point["action"] == "verify" for point in row["checkpoints"])


@pytest.mark.asyncio
async def test_verified_closure_before_retry_supersedes_an_unsent_escalation(tmp_path):
    attempts = []

    async def unavailable(ref, _, evidence):
        attempts.append(ref)
        raise OSError("Intake unavailable")

    cases = JeremyCases(tmp_path / "cases.db")
    service = Maintenance(cases, {"program_audio": audio_both_working}, escalate=unavailable)
    incident_id = await service.accept("C-audio", "program_meter", SCOPE, time.time())
    row = service.get(incident_id)
    row = await service.act(incident_id, row["revision"], "escalate", "owner")
    assert row["escalation"] == "escalate"
    row = await service.act(incident_id, row["revision"], "verify", "owner")
    assert row["closed"] is not None
    await service.deliver_escalations()
    assert attempts == [incident_id]
    assert service.get(incident_id)["escalation"] == "escalation_superseded"


def test_bridge_queue_status_cannot_verify_live_transport():
    class FileFallback:
        def health(self):
            return {"bridge_status": "emergency", "bridge_operational": True, "bridge_connected": False}

    evidence = bridge_observation(FileFallback())
    assert evidence["bridge_primary"]["state"] == "failing"
    assert evidence["bridge_fallback"]["state"] == "unverified"


@pytest.mark.asyncio
async def test_native_bridge_rejects_a_status_reply_for_another_request(monkeypatch):
    import websockets
    from modules import native_video
    from modules.cameras import CameraManager
    from modules.jeeves import native_bridge_observation
    from modules.rust_camera_runtime import PROTOCOL, RustCameraRuntime

    class StaleStatus:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        async def send(self, payload):
            request = json.loads(payload)
            assert request["action"] == "status" and request["request_id"] != "earlier"

        async def recv(self):
            return json.dumps({"protocol": PROTOCOL, "request_id": "earlier", "stage": 1,
                               "frame_path_proven": False, "ok": True})

    monkeypatch.setattr(websockets, "connect", lambda *_, **__: StaleStatus())
    monkeypatch.setattr(native_video, "set_room_source", lambda _source: None)
    runtime = RustCameraRuntime(CameraManager(), enabled=True, token="test")
    evidence = await native_bridge_observation(runtime)
    assert evidence["bridge_native"]["state"] == "unverified"
