"""Execution receipts are infrastructure evidence, not a Jeremy ability test."""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.pub_manager_authority import PubManagerAuthorityStore, create_pub_manager_control_router
from modules.pub_manager_recovery import interpret_execution_result


def _request(store: PubManagerAuthorityStore) -> dict:
    row = store.create_request(
        action="emergency_save", requested_by="owner", urgency="critical",
        evidence={"severity": 0.8, "confidence": 0.95, "data_loss_risk": True},
    )
    assert row["approved"] is True
    return row


def _observation(operation_id="operation-1", action_id="emergency_save", **changes) -> dict:
    return {
        "operation_id": operation_id, "action_id": action_id, "verified": True,
        "condition": "Saved file can be read with this request ID.", "observer": "file_owner",
        "observed_at": time.time(), "evidence": {"request_id": operation_id}, **changes,
    }


def _interpret(result, **kwargs) -> dict:
    return interpret_execution_result(result, operation_id="operation-1", action_id="emergency_save", **kwargs)


@pytest.mark.parametrize("result", [None, True, {"ok": True}, {"saved": True}, {"status": {"ok": False}}])
def test_a_normal_return_does_not_verify_an_effect(result):
    outcome = _interpret(result)
    assert outcome["state"] == "completed"
    assert outcome["ok"] is True
    assert outcome["goal_verified"] is None
    assert outcome["postcondition"]["status"] == "unverified"


@pytest.mark.parametrize("result", [
    False,
    {"ok": False, "error": "save_failed"},
    {"executor": "studio_control", "result": {"ok": False, "error": "save_failed"}},
    {"ok": False, "postcondition": _observation()},
])
def test_explicit_downstream_failure_cannot_be_promoted_by_returning(result):
    outcome = _interpret(result)
    assert outcome["state"] == "failed"
    assert outcome["ok"] is False
    assert outcome["goal_verified"] is None
    assert outcome["result"] == result


@pytest.mark.parametrize("state", ["accepted", "dispatched", "uncertain"])
def test_acknowledgment_is_not_completion(state):
    outcome = _interpret({"ok": True, "execution_state": state, "postcondition": _observation()})
    assert outcome["state"] == state
    assert outcome["ok"] is False
    assert outcome["goal_verified"] is None
    assert outcome["reconciliation_required"] is True


def test_wrapped_queue_acceptance_is_not_completed_by_its_adapter():
    outcome = _interpret({"executor": "studio_control", "result": {"execution_state": "accepted", "ok": True}})
    assert outcome["state"] == "accepted"
    assert outcome["ok"] is False
    assert outcome["goal_verified"] is None


@pytest.mark.parametrize("verified", [True, False])
def test_correlated_owner_observation_distinguishes_verified_and_not_met(verified):
    outcome = _interpret({"postcondition": _observation(verified=verified)})
    assert outcome["goal_verified"] is verified
    assert outcome["state"] == ("completed" if verified else "failed")
    assert outcome["postcondition"]["status"] == ("verified" if verified else "not_met")


@pytest.mark.parametrize("changes", [
    {"operation_id": "another-operation"}, {"action_id": "stop_recording"},
    {"verified": "true"}, {"observer": ""}, {"condition": ""}, {"evidence": {}},
    {"observed_at": float("nan")}, {"observed_at": float("inf")},
    {"observed_at": 10 ** 1000},
    {"observed_at": True}, {"observed_at": 0}, {"observed_at": time.time() + 3600},
])
def test_incomplete_or_unbound_observation_cannot_verify_an_effect(changes):
    outcome = _interpret({"postcondition": _observation(**changes)})
    assert outcome["goal_verified"] is None
    assert outcome["postcondition"]["status"] == "unverified"


def test_old_observation_and_invalid_execution_state_are_not_success():
    outcome = _interpret({"postcondition": _observation(observed_at=time.time() - 10)}, not_before=time.time())
    assert outcome["goal_verified"] is None
    outcome = _interpret({"execution_state": "probably_done"})
    assert outcome["state"] == "uncertain"
    assert outcome["ok"] is False


@pytest.mark.asyncio
async def test_store_persists_dispatch_before_effect_and_correlated_observation_after(tmp_path: Path):
    written = tmp_path / "saved.json"
    observed_during_call = []

    def executor(row):
        durable = json.loads(store._path(row["request_id"]).read_text(encoding="utf-8"))
        observed_during_call.append(durable["execution"]["state"])
        written.write_text(json.dumps({"request_id": row["request_id"]}), encoding="utf-8")
        observed = json.loads(written.read_text(encoding="utf-8"))
        return {
            "path": str(written),
            "postcondition": _observation(
                operation_id=row["request_id"], verified=observed["request_id"] == row["request_id"],
                evidence=observed,
            ),
        }

    store = PubManagerAuthorityStore(tmp_path, executor=executor)
    row = _request(store)
    completed = await store.execute_decision(row["request_id"], actor="owner")
    restarted = PubManagerAuthorityStore(tmp_path)
    persisted = restarted.get(row["request_id"])
    assert observed_during_call == ["dispatched"]
    assert persisted == completed
    assert persisted["execution"]["goal_verified"] is True
    assert [item["state"] for item in persisted["execution"]["history"]] == ["accepted", "dispatched", "completed"]
    with pytest.raises(PermissionError):
        await restarted.execute_decision(row["request_id"])


@pytest.mark.asyncio
async def test_explicit_failure_survives_store_reload_and_cannot_be_reexecuted(tmp_path: Path):
    result = {"executor": "studio_control", "result": {"ok": False, "error": "disk_full"}}
    store = PubManagerAuthorityStore(tmp_path, executor=lambda row: result)
    row = _request(store)
    failed = await store.execute_decision(row["request_id"])
    assert failed["status"] == "execution_failed"
    assert failed["execution"]["ok"] is False
    assert failed["execution"]["result"] == result
    restarted = PubManagerAuthorityStore(tmp_path)
    assert restarted.get(row["request_id"]) == failed
    with pytest.raises(PermissionError):
        await restarted.execute_decision(row["request_id"])


@pytest.mark.asyncio
async def test_reported_queue_acceptance_remains_pending_on_restart(tmp_path: Path):
    store = PubManagerAuthorityStore(tmp_path, executor=lambda row: {"execution_state": "accepted", "job_id": "job-1"})
    row = _request(store)
    pending = await store.execute_decision(row["request_id"])
    assert pending["status"] == "consumed"
    assert pending["executed_at"] is None
    restarted = PubManagerAuthorityStore(tmp_path)
    assert restarted.get(row["request_id"])["execution"]["reconciliation_required"] is True
    with pytest.raises(PermissionError):
        await restarted.execute_decision(row["request_id"])


@pytest.mark.asyncio
async def test_cancel_after_dispatch_is_durable_uncertainty_with_no_replay(tmp_path: Path):
    entered = asyncio.Event()

    async def executor(row):
        entered.set()
        await asyncio.Event().wait()

    store = PubManagerAuthorityStore(tmp_path, executor=executor)
    row = _request(store)
    task = asyncio.create_task(store.execute_decision(row["request_id"]))
    await entered.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    restarted = PubManagerAuthorityStore(tmp_path)
    persisted = restarted.get(row["request_id"])
    assert persisted["status"] == "execution_uncertain"
    assert persisted["execution"]["state"] == "uncertain"
    assert persisted["execution"]["goal_verified"] is None
    assert persisted["execution"]["reconciliation_required"] is True
    with pytest.raises(PermissionError):
        await restarted.execute_decision(row["request_id"])
    with pytest.raises(ValueError):
        restarted.decide(row["request_id"], approved=True, reviewer="owner")


@pytest.mark.asyncio
async def test_receipt_write_failure_does_not_replace_cancellation(tmp_path: Path, monkeypatch):
    from modules import pub_manager_authority

    entered = asyncio.Event()

    async def executor(row):
        entered.set()
        await asyncio.Event().wait()

    store = PubManagerAuthorityStore(tmp_path, executor=executor)
    row = _request(store)
    task = asyncio.create_task(store.execute_decision(row["request_id"]))
    await entered.wait()
    write_receipt = pub_manager_authority._atomic_write

    def fail_uncertain_receipt(path, payload):
        if payload.get("execution", {}).get("state") == "uncertain":
            raise OSError("receipt disk unavailable")
        write_receipt(path, payload)

    monkeypatch.setattr(pub_manager_authority, "_atomic_write", fail_uncertain_receipt)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert task.cancelled()
    restarted = PubManagerAuthorityStore(tmp_path)
    persisted = restarted.get(row["request_id"])
    assert persisted["execution"]["state"] == "dispatched"
    assert persisted["execution"]["reconciliation_required"] is True
    with pytest.raises(PermissionError):
        await restarted.execute_decision(row["request_id"])


@pytest.mark.asyncio
@pytest.mark.parametrize("receipt_failure", [False, True])
async def test_exception_after_a_real_effect_does_not_claim_nothing_happened(tmp_path: Path, monkeypatch, receipt_failure):
    from modules import pub_manager_authority

    written = tmp_path / "effect.txt"

    def executor(row):
        written.write_text(row["request_id"], encoding="utf-8")
        raise RuntimeError("reply lost after writing")

    store = PubManagerAuthorityStore(tmp_path, executor=executor)
    row = _request(store)
    if receipt_failure:
        write_receipt = pub_manager_authority._atomic_write

        def fail_uncertain_receipt(path, payload):
            if payload.get("execution", {}).get("state") == "uncertain":
                raise OSError("receipt disk unavailable")
            write_receipt(path, payload)

        monkeypatch.setattr(pub_manager_authority, "_atomic_write", fail_uncertain_receipt)
    with pytest.raises(RuntimeError, match="reply lost"):
        await store.execute_decision(row["request_id"])
    assert written.read_text(encoding="utf-8") == row["request_id"]
    persisted = PubManagerAuthorityStore(tmp_path).get(row["request_id"])
    assert persisted["execution"]["state"] == ("dispatched" if receipt_failure else "uncertain")
    assert persisted["execution"]["goal_verified"] is None


@pytest.mark.asyncio
async def test_receipt_serialization_failure_keeps_dispatch_for_reconciliation(tmp_path: Path):
    store = PubManagerAuthorityStore(tmp_path, executor=lambda row: {"not_json": object()})
    row = _request(store)
    with pytest.raises(TypeError):
        await store.execute_decision(row["request_id"])
    restarted = PubManagerAuthorityStore(tmp_path)
    persisted = restarted.get(row["request_id"])
    assert persisted["execution"]["state"] == "dispatched"
    assert persisted["execution"]["reconciliation_required"] is True
    with pytest.raises(PermissionError):
        await restarted.execute_decision(row["request_id"])


@pytest.mark.asyncio
async def test_process_loss_after_dispatch_preserves_receipt_without_replay(tmp_path: Path):
    script = """
import asyncio, os, sys
from pathlib import Path
from modules.pub_manager_authority import PubManagerAuthorityStore
root = Path(sys.argv[1])
def executor(row):
    (root / 'effect.txt').write_text(row['request_id'], encoding='utf-8')
    os._exit(23)
store = PubManagerAuthorityStore(root, executor=executor)
row = store.create_request(action='emergency_save', requested_by='owner', urgency='critical',
    evidence={'severity': 0.8, 'confidence': 0.95, 'data_loss_risk': True})
asyncio.run(store.execute_decision(row['request_id']))
"""
    process = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path)],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=20,
    )
    assert process.returncode == 23, process.stderr
    restarted = PubManagerAuthorityStore(tmp_path)
    persisted, = restarted.list()
    assert (tmp_path / "effect.txt").read_text(encoding="utf-8") == persisted["request_id"]
    assert persisted["execution"]["state"] == "dispatched"
    assert persisted["execution"]["reconciliation_required"] is True
    assert persisted["execution"]["goal_verified"] is None
    with pytest.raises(PermissionError):
        await restarted.execute_decision(persisted["request_id"])


@pytest.mark.parametrize("legacy_status,legacy_execution,expected", [
    ("consumed", None, "uncertain"),
    ("executed", {"ok": True, "result": {"saved": True}, "error": ""}, "completed"),
    ("executed", {"ok": True, "result": {"ok": False}, "error": ""}, "failed"),
])
def test_legacy_receipts_are_read_conservatively_without_rewriting(tmp_path, legacy_status, legacy_execution, expected):
    store = PubManagerAuthorityStore(tmp_path)
    row = _request(store)
    row.update(status=legacy_status, consumed_at=time.time(), execution=legacy_execution)
    path = store._path(row["request_id"])
    original = json.dumps(row)
    path.write_text(original, encoding="utf-8")
    loaded = PubManagerAuthorityStore(tmp_path).get(row["request_id"])
    assert loaded["execution"]["state"] == expected
    assert loaded["execution"]["goal_verified"] is None
    assert path.read_text(encoding="utf-8") == original


def test_result_cannot_be_recorded_for_an_unconsumed_grant(tmp_path):
    store = PubManagerAuthorityStore(tmp_path)
    row = _request(store)
    with pytest.raises(PermissionError):
        store.mark_execution_result(row["request_id"], ok=True, result={"saved": True})


@pytest.mark.parametrize("result,expected_ok,expected_state", [
    ({"ok": False, "error": "save_failed"}, False, "failed"),
    ({"execution_state": "accepted", "job_id": "job-1"}, False, "accepted"),
    ({"saved": True}, True, "completed"),
])
@pytest.mark.parametrize("immediate", [True, False])
def test_mounted_control_routes_do_not_wrap_failure_or_acceptance_in_success(tmp_path, monkeypatch, result, expected_ok, expected_state, immediate):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "0")
    store = PubManagerAuthorityStore(tmp_path, executor=lambda row: result)
    app = FastAPI()
    app.include_router(create_pub_manager_control_router(store))
    with TestClient(app) as client:
        response = client.post(
            "/api/pubmanager/decisions", headers={"X-Client-Id": "owner"},
            json={"action": "emergency_save", "urgency": "critical",
                  "evidence": {"severity": 0.8, "confidence": 0.95, "data_loss_risk": True},
                  "execute_immediately": immediate},
        )
        assert response.status_code == 200, response.text
        if not immediate:
            request_id = response.json()["decision"]["request_id"]
            response = client.post(f"/api/pubmanager/decisions/{request_id}/execute", headers={"X-Client-Id": "owner"}, json={})
        assert response.status_code == 200, response.text
        body = response.json()
    assert body["ok"] is expected_ok
    assert body["execution_state"] == expected_state
    assert body["goal_verified"] is None
    assert body["decision"]["consumed_by"] == "owner"
    if immediate:
        assert body["executed"] is (expected_state == "completed")
