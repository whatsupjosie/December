"""Protected live stage authority cannot be downgraded by an older frame shape."""
import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from modules.auth import create_access_token
from modules.performance_capture import PerformanceAuthority, create_performance_router


def headers(user, role="mod"):
    return {"Authorization": "Bearer " + create_access_token({"sub": user, "role": role})}


def scene(*, controlled=False, position=.5):
    value = {"package": "interview", "performers": [
        {"id": "actor", "avatar": "female", "position": [position, position]}]}
    if controlled:
        value["influence"] = {"enabled": True}
    return value


def mounted(tmp_path):
    recorded = []
    authority = PerformanceAuthority(storage_path=tmp_path / "baseline.json",
                                     record=lambda *_args, **_kwargs: recorded.append(True) or 1)
    app = FastAPI()
    app.include_router(create_performance_router(
        authority, authorize_control=lambda identity: identity["user_id"] in {"director", "delegate"}))
    return app, authority, recorded


def send(client, route, frame, caller):
    if route == "frame":
        return client.put("/api/performance/frame", json=frame, headers=caller)
    return client.post("/api/performance/frames", json={"frames": [frame]}, headers=caller)


@pytest.mark.parametrize("route", ["frame", "frames"])
@pytest.mark.parametrize("enforcement", ["0", "1"])
def test_existing_controlled_stage_cannot_be_replaced_through_legacy_frame_shape(tmp_path, monkeypatch, route, enforcement):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", enforcement)
    outsider = {} if enforcement == "0" else headers("other-moderator")
    expected_denial = 401 if enforcement == "0" else 403
    app, authority, recorded = mounted(tmp_path)
    with TestClient(app) as client:
        # Existing ordinary legacy stages retain their intentional compatibility.
        first = send(client, route, scene(), outsider)
        assert first.status_code == 200, first.text
        protected = send(client, route, scene(controlled=True), headers("director"))
        assert protected.status_code == 200, protected.text
        before = authority.state()
        recorded_before = len(recorded)
        assert before["generation"] == before["revision"] == 0
        assert before["baseline"]["available"] is False
        denied = send(client, route, scene(position=.1), outsider)
        assert denied.status_code == expected_denial, denied.text
        assert authority.state()["stage"] == before["stage"]
        assert authority.state()["sequence"] == before["sequence"]
        assert len(recorded) == recorded_before
        # An authorized director can remove Influence without relinquishing the
        # live authority to the next unauthenticated/undelegated old-format frame.
        ordinary = send(client, route, scene(position=.4), headers("director"))
        assert ordinary.status_code == 200, ordinary.text
        assert "influence" not in authority.state()["stage"]
        after_director = authority.state()
        assert send(client, route, scene(position=.2), outsider).status_code == expected_denial
        assert authority.state()["stage"] == after_director["stage"]
        assert send(client, route, scene(position=.3), headers("delegate", "viewer")).status_code == 200


@pytest.mark.parametrize("route", ["frame", "frames"])
def test_denied_or_stale_controlled_inputs_do_not_claim_an_ordinary_stage(tmp_path, monkeypatch, route):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "0")
    app, authority, _ = mounted(tmp_path)
    with TestClient(app) as client:
        denied = send(client, route, scene(controlled=True), {})
        assert denied.status_code == 401
        assert authority.state()["stage"] is None
        stale = {**scene(controlled=True), "expected_generation": 9, "expected_revision": 9}
        assert send(client, route, stale, headers("director")).status_code == 409
        assert authority.state()["stage"] is None
        assert send(client, route, scene(), {}).status_code == 200


def test_failed_batch_does_not_partially_enable_controlled_authority(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "0")
    app, authority, recorded = mounted(tmp_path)
    frames = [
        {**scene(controlled=True), "client_ms": 1.0},
        {**scene(controlled=True), "client_ms": 2.0, "expected_generation": 4, "expected_revision": 4},
    ]
    with TestClient(app) as client:
        denied = client.post("/api/performance/frames", json={"frames": frames}, headers=headers("director"))
        assert denied.status_code == 409
        assert authority.state()["stage"] is None and not recorded
        assert client.put("/api/performance/frame", json=scene()).status_code == 200


def test_reentering_the_same_mounted_authority_retains_its_control_boundary(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "0")
    app, authority, _ = mounted(tmp_path)
    with TestClient(app) as client:
        assert client.put("/api/performance/frame", json=scene(controlled=True), headers=headers("director")).status_code == 200
    before = authority.state()
    with TestClient(app) as client:
        assert client.put("/api/performance/frame", json=scene(position=.1)).status_code == 401
        assert authority.state()["stage"] == before["stage"]
        assert client.put("/api/performance/frame", json=scene(position=.2), headers=headers("director")).status_code == 200
