"""Independent assembled-host checks of Jeremy's supporting architecture.

These use the actual main lifespan, signed identities, endpoints, intake and
SQLite stores in disposable data folders. No model talent is evaluated.
Written by GPT-6 Astra Pro (AI, OpenAI), 2026-12-17.
"""
from tests.host_lifespan_helpers import run_isolated_host


def test_current_case_evidence_reaches_the_real_owner_desk(tmp_path):
    run_isolated_host(r'''
import os
os.environ["PUBCAST_BUILD"] = "desk-check"
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules import jeremy_cases as memory
import main

with TestClient(main.app) as client:
    cases, intake = main.jeremy_cases, main.jeremy_intake
    item = intake.raise_item("e_pete", "synthetic audio fault", "important", "fixture")
    situation = memory.situation_for_intake(item)
    detail = memory.detail_for_intake(item)

    memory._BUILD = "older-code"
    for number in range(10):
        case = cases.open_case("intake", f"old-{number}", situation, detail=detail,
                               incident_source="independent-host-incident", incident_ref=f"old-{number}")
        cases.record_try(case["id"], "Older procedure", memory.GREEN, by="fixture")
    memory._BUILD = "desk-check"
    for number in range(3):
        case = cases.open_case("intake", f"negative-{number}", situation, detail=detail,
                               incident_source="independent-host-incident", incident_ref=f"negative-{number}")
        cases.record_try(case["id"], "Older procedure", memory.RED, by="fixture")
        case = cases.open_case("intake", f"current-{number}", situation, detail=detail,
                               incident_source="independent-host-incident", incident_ref=f"current-{number}")
        cases.record_try(case["id"], "Current procedure", memory.GREEN, by="fixture")
    owner = {"Authorization": "Bearer " + create_access_token({"sub": "owner-fixture", "role": "owner"})}
    guest = {"Authorization": "Bearer " + create_access_token({"sub": "guest-fixture", "role": "guest"})}
    assert client.get("/api/cricket/jeremy", headers=guest).status_code == 403
    response = client.get("/api/cricket/jeremy", headers=owner)
    assert response.status_code == 200, response.text
    observed = next(row for row in response.json()["items"] if row["id"] == item["id"])
    result = observed["suggest"]
    assert result["courses"][0]["course"] == "Current procedure"
    assert result["next"]["course"] == "Current procedure"
    prior = next(row for row in result["courses"] if row["course"] == "Older procedure")
    assert prior["worked"] == 10
    assert prior["current_evidence"]["failed"] == 3
    assert prior["current_evidence"]["worked"] == 0
''', tmp_path)


def test_intake_recovery_runs_at_startup_and_without_an_open_desk(tmp_path):
    run_isolated_host(r'''
import time
from starlette.testclient import TestClient
import main

def await_status(item_id, expected):
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if main.jeremy_intake.get(item_id)["status"] == expected:
            return
        time.sleep(0.1)
    raise AssertionError(main.jeremy_intake.get(item_id))

with TestClient(main.app):
    intake, cases = main.jeremy_intake, main.jeremy_cases
    item = intake.raise_item("e_pete", "restart fixture", "important", "fixture observation")
    case = cases.open_case("intake", item["id"], "restart fixture")
    original = cases.record_try(case["id"], "fixture repair", "green", by="owner", intake_revision=item["revision"])
    assert intake.get(item["id"])["status"] == "waiting"

with TestClient(main.app):
    intake, cases = main.jeremy_intake, main.jeremy_cases
    assert intake.get(item["id"])["done_try"] == original["id"]
    assert cases.find("intake", item["id"])["summary"]
    assert item["id"] not in cases.pending_intakes()
    orphan = intake.raise_item("e_pete", "missed first look", "important", "unlinked observation")
    cases.undone(original["id"], "owner", "fixture reversal")
    await_status(item["id"], "waiting")
    revised = intake.get(item["id"])
    subsequent = cases.record_try(case["id"], "new repair", "green", by="owner", intake_revision=revised["revision"])
    await_status(item["id"], "done")
    assert intake.get(item["id"])["done_try"] == subsequent["id"]
    assert len(cases.find("intake", item["id"])["tries"]) == 2
    assert cases.find("intake", orphan["id"])["tries"] == []
    assert intake.get(orphan["id"])["status"] == "waiting"
''', tmp_path)


def test_owner_protocol_revision_and_context_contract_survive_two_lifespans(tmp_path):
    run_isolated_host(r'''
import json
import os
import sqlite3
from starlette.testclient import TestClient
import main
from modules.auth import create_access_token

def headers(role, person):
    token = create_access_token({"sub": person, "role": role})
    return {"Authorization": "Bearer " + token}

owner = headers("owner", "construction-owner")
moderator = headers("mod", "construction-moderator")
forged = {"X-Client-Id": "construction-owner", "X-Dev-Role": "owner"}
topic = "construction_fixture_protocol"
scope = "global"
first_text = "  First line stays exact.\nSecond line: café, symbols <> &.\n\n  Last line.  "
extra_text = "Supplement line one.\n\tKeep the tab and trailing space. "
create = {"topic": topic, "scope": scope, "operation": "establish", "content": first_text,
          "expected_revision": 0, "source": "owner:forged-source"}

with TestClient(main.app) as client:
    for enforce_auth in ("0", "1"):
        os.environ["PUBCAST_ENFORCE_AUTH"] = enforce_auth
        for path in ("/api/jeremy/operating-context", "/api/jeremy/protocols"):
            assert client.get(path).status_code == 401, (enforce_auth, path)
            assert client.get(path, headers=forged).status_code == 401, (enforce_auth, path)
            assert client.get(path, headers=moderator).status_code == 403, (enforce_auth, path)
        assert client.post("/api/jeremy/protocols", json=create).status_code == 401
        assert client.post("/api/jeremy/protocols", json=create, headers=forged).status_code == 401
        assert client.post("/api/jeremy/protocols", json=create, headers=moderator).status_code == 403

    response = client.get("/api/jeremy/operating-context", headers=owner)
    assert response.status_code == 200, response.text
    context = response.json()["context"]
    assert context["authorization"] == "recheck_at_execution"
    assert context["scope"] == "whole_copy_operational"
    assert context["build_id"] is None
    assert len(context["snapshot_id"]) == 32 and context["observed_at"] > 0
    assert context["systems"] and all(row["output_verified"] is None for row in context["systems"])
    systems = {row["system"]: row for row in context["systems"]}
    assert systems["room_conductor"]["initialized"] is True
    assert systems["room_conductor"]["available"] is None
    assert systems["room_conductor"]["reason"] == "state_read"
    assert "not verified" in response.json()["summary"]
    assert "construction-owner" not in json.dumps(context)

    empty = client.get("/api/jeremy/protocols", params={"topic": topic, "scope": scope}, headers=owner).json()
    assert empty["view"]["revision"] == 0 and empty["history"] == []
    first = client.post("/api/jeremy/protocols", json=create, headers=owner)
    assert first.status_code == 200, first.text
    first = first.json()
    first_id = first["entry_id"]
    assert first["view"]["status"] == "active" and first["view"]["content"] == first_text
    assert first["view"]["active_ids"] == [first_id]
    extra = {"topic": topic, "scope": scope, "operation": "supplement", "content": extra_text,
             "expected_revision": first["view"]["revision"], "target_ids": [first_id]}
    second = client.post("/api/jeremy/protocols", json=extra, headers=owner)
    assert second.status_code == 200, second.text
    second = second.json()
    assert second["view"]["content"] == first_text + "\n\n" + extra_text
    assert second["view"]["active_ids"] == [first_id, second["entry_id"]]

    stale = client.post("/api/jeremy/protocols", json=extra, headers=owner)
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["current_revision"] == second["view"]["revision"]
    stored = client.get("/api/jeremy/protocols", params={"topic": topic}, headers=owner).json()
    history = stored["history"]
    assert len(history) == 2
    assert [row["content"] for row in history] == [first_text, extra_text]
    assert all(row["source"] == "owner:construction-owner" for row in history)
    assert [row["operation"] for row in history] == ["establish", "supplement"]
    for invalid_operation in ([], {}):
        malformed = client.post("/api/jeremy/protocols", json={**extra, "operation": invalid_operation},
                                headers=owner)
        assert malformed.status_code == 400, malformed.text
    database = main.DATA_DIR / "system" / "system_memory.db"

assert main.app.state.system_memory._conn is None
with sqlite3.connect(database) as db:
    rows = db.execute("SELECT content FROM system_memory WHERE topic=? ORDER BY id", (topic,)).fetchall()
assert [row[0] for row in rows] == [first_text, extra_text]

with TestClient(main.app) as client:
    restored = client.get("/api/jeremy/protocols", params={"topic": topic}, headers=owner)
    assert restored.status_code == 200, restored.text
    restored = restored.json()
    assert restored["history"] == history
    assert restored["view"]["content"] == first_text + "\n\n" + extra_text
    assert restored["view"]["revision"] == second["view"]["revision"]
    context_again = client.get("/api/jeremy/operating-context", headers=owner).json()["context"]
    assert context_again["snapshot_id"] != context["snapshot_id"]
    assert all(row["output_verified"] is None for row in context_again["systems"])
assert main.app.state.system_memory._conn is None
''', tmp_path)


def test_actual_e_pete_first_look_keeps_original_context_on_duplicate_and_restart(tmp_path):
    run_isolated_host(r'''
import json
import sqlite3
from starlette.testclient import TestClient
import main
from modules.jeremy_queue import JeremyIntake

subject = "Construction fixture initial system observation"
marker = "INTEGRATION_PAYLOAD_MUST_NOT_APPEAR_IN_OPERATING_CONTEXT"
with TestClient(main.app) as client:
    client.portal.call(main._e_pete_to_jeremy, subject, "critical", marker)
    matches = [item for item in main.jeremy_intake.items() if item["subject"] == subject]
    assert len(matches) == 1
    first = matches[0]
    original = first["operating_context"]
    assert original and original["authorization"] == "recheck_at_execution"
    assert marker not in json.dumps(original)
    assert "not verified" in first["check"]
    assert first["times"] == 1
    intake_path = main.jeremy_intake.path
    before_count = next(row["facts"]["watcher_count"] for row in original["systems"]
                        if row["system"] == "room_conductor")

    # Change actual scheduler state, so an overwritten snapshot would be detectable.
    client.portal.call(main.app.state.room_conductor.watch_room, "construction-context-room")
    later = client.portal.call(main._jeremy_operating_context)
    later_count = next(row["facts"]["watcher_count"] for row in later["systems"]
                       if row["system"] == "room_conductor")
    assert later_count == before_count + 1
    client.portal.call(main._e_pete_to_jeremy, subject, "critical", "A changed repeat of the fixture report")
    repeat = main.jeremy_intake.get(first["id"])
    assert repeat["times"] == 2
    assert repeat["operating_context"] == original

with sqlite3.connect(intake_path) as db:
    raw = db.execute("SELECT operating_context FROM intake WHERE id=?", (first["id"],)).fetchone()[0]
assert json.loads(raw) == original
assert JeremyIntake(intake_path).get(first["id"])["operating_context"] == original

with TestClient(main.app) as client:
    restored = main.jeremy_intake.get(first["id"])
    assert restored["operating_context"] == original
    client.portal.call(main._e_pete_to_jeremy, subject, "critical", "The same issue after restart")
    assert main.jeremy_intake.get(first["id"])["operating_context"] == original
    assert main.jeremy_intake.get(first["id"])["times"] == 3
''', tmp_path)


def test_recovery_manifest_goal_uses_real_readback_and_correlated_observation(tmp_path):
    run_isolated_host(r'''
import json
import os
from starlette.testclient import TestClient
import main
from modules.auth import create_access_token

os.environ["PUBCAST_ENFORCE_AUTH"] = "1"
token = create_access_token({"sub": "manifest-owner", "role": "owner"})
headers = {"Authorization": "Bearer " + token}
action = {"action_id": "assets.check_manifest"}

def assert_correlated(result, verified):
    outcome = result["outcome"]
    observation = result["execution"]["postcondition"]
    assert outcome["operation_id"] == observation["operation_id"]
    assert outcome["action_id"] == observation["action_id"] == action["action_id"]
    assert outcome["postcondition"]["operation_id"] == observation["operation_id"]
    assert outcome["postcondition"]["action_id"] == observation["action_id"]
    assert result["goal_verified"] is verified
    assert outcome["goal_verified"] is verified
    assert observation["verified"] is verified
    assert outcome["postcondition"]["verified"] is verified
    assert observation["observer"] == "filesystem_readback"
    assert observation["observed_at"] > 0
    assert result["actor"] == "manifest-owner"

with TestClient(main.app) as client:
    manifest = main.DATA_DIR / "avatars" / "manifest.json"
    assert not manifest.exists(), "The missing-manifest fixture must really be absent"
    denied = client.post("/api/pub-manager/action", json=action)
    assert denied.status_code == 401
    missing = client.post("/api/pub-manager/action", json=action, headers=headers)
    assert missing.status_code == 200, missing.text
    missing = missing.json()
    assert missing["ok"] is False and missing["outcome"]["state"] == "failed"
    assert missing["execution"]["error"] == "manifest_missing"
    assert_correlated(missing, False)

    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({"construction_fixture": {"label": "Only manifest parsing is checked"}}))
    present = client.post("/api/pub-manager/action", json=action, headers=headers)
    assert present.status_code == 200, present.text
    present = present.json()
    assert present["ok"] is True and present["outcome"]["state"] == "completed"
    assert present["execution"]["entries"] == 1
    assert_correlated(present, True)
    assert present["outcome"]["operation_id"] != missing["outcome"]["operation_id"]
    assert "not rendered" in present["outcome"]["postcondition"]["condition"]
''', tmp_path)


def test_operating_context_observes_a_conductor_currently_shutting_down(tmp_path):
    run_isolated_host(r'''
import asyncio
from starlette.testclient import TestClient
import main

with TestClient(main.app) as client:
    async def observe_shutdown():
        conductor = main.app.state.room_conductor
        started, finishing, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        async def owned_work():
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                finishing.set()
                await release.wait()
        work = conductor._spawn(owned_work())
        await asyncio.wait_for(started.wait(), timeout=1)
        shutdown = asyncio.create_task(conductor.shutdown())
        try:
            await asyncio.wait_for(finishing.wait(), timeout=1)
            assert conductor._stopping and not work.done()
            context = main._jeremy_operating_context()
        finally:
            release.set()
            await shutdown
        return next(row for row in context["systems"] if row["system"] == "room_conductor")
    row = client.portal.call(observe_shutdown)
    assert row["initialized"] is False, row
    assert row["available"] is False
    assert row["output_verified"] is None
''', tmp_path)
