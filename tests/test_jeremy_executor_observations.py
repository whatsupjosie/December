"""Main adapters with real owner stores; metadata checks do not prove media output.

Recording sessions below are seeded metadata fixtures. No recording/capture is
claimed. Studio failure uses its actual save implementation and a blocked path.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from modules.cameras import CameraManager
from modules.performance_manager import PerformanceManager
from modules.pub_manager_authority import PubManagerAuthorityStore
from modules.recording import RecordingService, RecordingSession, RecordingState
from modules.studio_control import StudioControl


@pytest.fixture
def host(monkeypatch, tmp_path):
    import main

    monkeypatch.setattr(main, "DATA_DIR", tmp_path)
    for name in ("studio_control", "performance_manager", "inference", "recording", "hub"):
        monkeypatch.setattr(main, name, None)
    return main


async def _execute(host, root: Path, action: str):
    store = PubManagerAuthorityStore(root, executor=host._execute_pub_manager_engineering_action)
    row = store.create_request(
        action=action, requested_by="owner", urgency="critical",
        evidence={"severity": 0.8, "confidence": 0.95, "data_loss_risk": True},
    )
    assert row["approved"] is True
    completed = await store.execute_decision(row["request_id"], actor="owner")
    assert PubManagerAuthorityStore(root).get(row["request_id"]) == completed
    return completed


def _seed_metadata(service: RecordingService, session_id: str, state: RecordingState):
    session = RecordingSession(session_id=session_id, state=state, sources=[],
                               profile_id="metadata-fixture", operator="owner")
    service._sessions[session_id] = session
    service._write_metadata(session)
    return session


@pytest.mark.asyncio
async def test_real_performance_profile_is_observed_and_survives_reload(host, monkeypatch, tmp_path):
    monkeypatch.delenv("PUBCAST_PERF_PROFILE", raising=False)
    policy = tmp_path / "policy.json"
    state = tmp_path / "profile.json"
    owner = PerformanceManager(policy, state)
    owner.set_profile("high")
    monkeypatch.setattr(host, "performance_manager", owner)

    completed = await _execute(host, tmp_path / "authority", "reduce_performance")
    outcome = completed["execution"]
    assert outcome["state"] == "completed" and outcome["goal_verified"] is True
    assert outcome["postcondition"]["evidence"] == {"active_profile": "low"}
    assert outcome["postcondition"]["operation_id"] == completed["request_id"]
    assert "frame rate was not measured" in outcome["postcondition"]["condition"]
    assert json.loads(state.read_text(encoding="utf-8"))["active_profile"] == "low"
    assert PerformanceManager(policy, state).active_profile == "low"


@pytest.mark.asyncio
async def test_recording_stop_verifies_only_addressed_metadata_and_preserves_paused_scope(host, monkeypatch, tmp_path):
    owner = RecordingService(tmp_path / "recording", CameraManager())
    for session_id, state in (("active-take", RecordingState.ACTIVE),
                              ("countdown-take", RecordingState.COUNTDOWN),
                              ("paused-take", RecordingState.PAUSED)):
        _seed_metadata(owner, session_id, state)
    monkeypatch.setattr(host, "recording", owner)

    completed = await _execute(host, tmp_path / "authority", "stop_recording")
    outcome = completed["execution"]
    assert outcome["goal_verified"] is True
    assert set(outcome["result"]["stopped_sessions"]) == {"active-take", "countdown-take"}
    assert outcome["postcondition"]["evidence"] == {
        "target_count": 2, "states": {"active-take": "stopped", "countdown-take": "stopped"},
    }
    assert "playable media and browser capture were not verified" in outcome["postcondition"]["condition"]
    for session_id in ("active-take", "countdown-take"):
        saved = json.loads((owner.recordings_dir / session_id / f"{session_id}.json").read_text(encoding="utf-8"))
        assert saved["state"] == "stopped"
        assert owner.get_session(session_id).state == RecordingState.STOPPED
    assert owner.get_session("paused-take").state == RecordingState.PAUSED


@pytest.mark.asyncio
@pytest.mark.parametrize("paused_only", [False, True])
async def test_no_active_targets_is_an_unverified_noop(host, monkeypatch, tmp_path, paused_only):
    owner = RecordingService(tmp_path / "recording", CameraManager())
    if paused_only:
        _seed_metadata(owner, "paused-take", RecordingState.PAUSED)
    monkeypatch.setattr(host, "recording", owner)
    completed = await _execute(host, tmp_path / "authority", "stop_recording")
    assert completed["execution"]["state"] == "completed"
    assert completed["execution"]["goal_verified"] is None
    assert completed["execution"]["result"]["stopped_sessions"] == []
    assert "no stop was performed" in completed["execution"]["result"]["scope"]


@pytest.mark.asyncio
async def test_recording_without_required_owner_methods_cannot_verify_success(host, monkeypatch):
    monkeypatch.setattr(host, "recording", object())
    with pytest.raises(RuntimeError, match="cannot inspect"):
        await host._execute_pub_manager_engineering_action({"action": "stop_recording", "request_id": "operation-1"})


@pytest.mark.asyncio
async def test_unaddressable_active_recording_is_refused_before_stopping_anything(host, monkeypatch):
    calls = []
    owner = SimpleNamespace(
        list_sessions=lambda: [{"state": "active", "session_id": "addressable"}, {"state": "active"}],
        get_session=lambda session_id: None,
        stop_session=lambda session_id: calls.append(session_id),
    )
    monkeypatch.setattr(host, "recording", owner)
    with pytest.raises(RuntimeError, match="no addressable session identity"):
        await host._execute_pub_manager_engineering_action({"action": "stop_recording", "request_id": "operation-1"})
    assert calls == []


@pytest.mark.asyncio
async def test_fallback_snapshot_bytes_do_not_verify_a_full_studio_save(host, tmp_path):
    completed = await _execute(host, tmp_path / "authority", "emergency_save")
    outcome = completed["execution"]
    result = outcome["result"]
    payload = json.loads(Path(result["path"]).read_bytes())
    assert payload["request_id"] == completed["request_id"]
    assert payload["kind"] == "pub_manager_runtime_snapshot"
    assert result["fallback"] is True and result["snapshot_readback_matches"] is True
    assert "full studio save was unavailable" in result["scope"]
    assert outcome["state"] == "completed"
    assert outcome["goal_verified"] is None


@pytest.mark.asyncio
async def test_fallback_readback_mismatch_is_explicit_failure(host, monkeypatch, tmp_path):
    write_json = host.write_json

    def write_different_bytes(path, payload):
        write_json(path, {**payload, "request_id": "different-operation"})

    monkeypatch.setattr(host, "write_json", write_different_bytes)
    completed = await _execute(host, tmp_path / "authority", "emergency_save")
    outcome = completed["execution"]
    assert outcome["result"]["snapshot_readback_matches"] is False
    assert outcome["state"] == "failed"
    assert outcome["ok"] is False
    assert outcome["goal_verified"] is None


@pytest.mark.asyncio
async def test_actual_studio_save_failure_survives_main_wrapper_and_authority_receipt(host, monkeypatch, tmp_path):
    studio_dir = tmp_path / "studio"
    studio_dir.mkdir()
    owner = StudioControl(hub=None, pete=None, data_dir=studio_dir)
    blocked = studio_dir / "blocked-path"
    blocked.write_text("A file blocks the directory required for this save.", encoding="utf-8")
    owner._emergency_save_dir = blocked
    monkeypatch.setattr(host, "studio_control", owner)

    completed = await _execute(host, tmp_path / "authority", "emergency_save")
    outcome = completed["execution"]
    assert outcome["result"]["executor"] == "studio_control"
    assert outcome["result"]["result"]["ok"] is False
    assert outcome["state"] == "failed" and outcome["ok"] is False
    assert outcome["goal_verified"] is None


def test_real_recovery_route_preserves_missing_manifest_failure(host, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "0")
    client = TestClient(host.app, raise_server_exceptions=False)
    try:
        response = client.post("/api/pub-manager/action", headers={"X-Client-Id": "owner"},
                               json={"action_id": "assets.check_manifest"})
    finally:
        client.close()
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is False
    assert body["execution"]["ok"] is False
    assert body["outcome"]["state"] == "failed"
    assert body["outcome"]["operation_id"].startswith("recovery-")
    assert body["goal_verified"] is False


def test_recovery_readback_exception_preserves_operation_correlation(host, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "0")

    def write_unreadable_report(path, payload):
        path.write_text("{unreadable", encoding="utf-8")

    monkeypatch.setattr(host, "write_json", write_unreadable_report)
    client = TestClient(host.app, raise_server_exceptions=False)
    try:
        response = client.post("/api/pub-manager/action", headers={"X-Client-Id": "owner"},
                               json={"action_id": "issue.export"})
    finally:
        client.close()
    assert response.status_code == 500
    body = response.json()
    assert body["ok"] is False
    assert body["outcome"]["state"] == "uncertain"
    assert body["outcome"]["operation_id"].startswith("recovery-")
    assert body["outcome"]["reconciliation_required"] is True
    assert body["goal_verified"] is None
