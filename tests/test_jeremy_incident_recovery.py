"""Incident revision, automatic closure and history through the mounted Cricket router."""
from concurrent.futures import ThreadPoolExecutor
import asyncio
import sqlite3

from tests.test_jeremy_pending_intake import setup  # noqa: F401
from modules.jeremy_cases import JeremyCases
from modules.jeremy_queue import JeremyIntake
from modules.cricket_line import recover_intake_results


def test_duplicate_reports_keep_the_revision_across_intake_connections(setup):
    _, intake, _, path, _ = setup
    other = JeremyIntake(intake.path)

    def raise_duplicate(index):
        owner = intake if index % 2 else other
        return owner.raise_item("e_pete", "test fault", "critical", "test observation")

    with ThreadPoolExecutor(max_workers=6) as pool:
        reports = list(pool.map(raise_duplicate, range(18)))
    item_id = path.rsplit("/", 1)[1]
    assert {report["id"] for report in reports} == {item_id}
    assert {report["revision"] for report in reports} == {1}
    assert other.get(item_id)["times"] == 19


def test_report_between_result_and_intake_write_keeps_new_revision_open(setup, monkeypatch):
    client, intake, cases, path, _ = setup
    original = intake.done

    def report_first(*args):
        intake.raise_item("e_pete", "test fault", "critical", "observation changed during closure")
        return original(*args)

    monkeypatch.setattr(intake, "done", report_first)
    body = {"course": "Repair", "result": "green"}
    first = client.post(path + "/tried", json={**body, "revision": 1})
    assert first.status_code == 200
    assert first.json()["kept_open"]
    assert first.json()["item"]["revision"] == 2
    assert client.post(path + "/tried", json=body).status_code == 409
    assert client.post(path + "/tried", json={**body, "revision": 1}).status_code == 409
    monkeypatch.setattr(intake, "done", original)
    repaired = client.post(path + "/tried", json={**body, "revision": 2})
    assert repaired.status_code == 200
    assert not repaired.json()["kept_open"]
    case = cases.find("intake", path.rsplit("/", 1)[1])
    assert [attempt["intake_revision"] for attempt in case["tries"]] == [1, 2]


def test_settling_old_attempt_attributes_result_without_closing_new_revision(setup):
    client, intake, cases, path, identity = setup
    assert client.post(path + "/tried", json={"course": "Check", "result": "unknown"}).status_code == 200
    item = intake.raise_item("e_pete", "test fault", "critical", "new evidence")
    identity["user_id"] = "second-owner"
    outcome = client.post(path + "/settle", json={"try": 1, "result": "green"})
    assert outcome.status_code == 200
    assert outcome.json()["kept_open"]
    case = cases.find("intake", item["id"])
    assert case["tries"][0]["by"] == "owner"
    assert case["tries"][0]["settled_by"] == "second-owner"
    assert case["status"] == "open"


def test_reversed_completed_attempt_recovers_after_store_reentry(setup):
    client, intake, cases, path, _ = setup
    first = client.post(path + "/tried", json={"course": "Repair", "result": "green"}).json()
    item_id = first["item"]["id"]
    assert first["item"]["done_try"] == first["tried"]["id"]
    cases.undone(first["tried"]["id"], "owner", "Reversed after closure")
    restored_cases = JeremyCases(cases.path)
    restored_intake = JeremyIntake(intake.path)
    assert restored_intake.get(item_id)["status"] == "done"
    recovered = restored_cases.reconcile_intake(restored_intake, restored_intake.get(item_id))
    assert (recovered["status"], recovered["revision"], recovered["done_try"]) == ("waiting", 2, None)
    assert restored_cases.reconcile_intake(restored_intake, recovered) == recovered
    new = client.post(path + "/tried", json={"course": "Second repair", "result": "green", "revision": 2})
    assert new.status_code == 200
    attempts = restored_cases.find("intake", item_id)["tries"]
    assert len(attempts) == 2 and attempts[0]["undone"] is not None


def test_unbound_legacy_green_remains_history_without_blocking_new_attempt(setup):
    client, intake, cases, path, _ = setup
    item_id = path.rsplit("/", 1)[1]
    case = cases.open_case("intake", item_id, "fault")
    legacy = cases.record_try(case["id"], "Old repair", "green")
    with sqlite3.connect(cases.path) as connection:
        connection.execute("UPDATE cases SET closing_try = NULL WHERE id = ?", (case["id"],))
    assert client.get("/api/cricket/jeremy").status_code == 200
    assert intake.get(item_id)["status"] == "waiting"
    assert client.post(path + "/tried", json={"course": "Old repair", "result": "green"}).status_code == 409
    repair = client.post(path + "/tried", json={"course": "New repair", "result": "green", "revision": 1})
    assert repair.status_code == 200
    assert intake.get(item_id)["status"] == "done"
    assert cases.find("intake", item_id)["tries"][0]["id"] == legacy["id"]


def test_reversal_never_reopens_manual_resolution_or_duplicates_a_successor(setup):
    client, intake, cases, path, _ = setup
    prior = client.post(path + "/tried", json={"course": "Repair", "result": "green"}).json()
    successor = intake.raise_item("e_pete", "test fault", "critical", "fault returned")
    response = client.post(path + "/undone", json={"try": 1})
    assert response.status_code == 200
    assert [item["id"] for item in intake.waiting()] == [successor["id"]]
    assert client.post(f"/api/cricket/jeremy/{successor['id']}/done", json={"outcome": "Owner reviewed"}).status_code == 200
    assert client.get("/api/cricket/jeremy").status_code == 200
    assert not intake.waiting()
    assert cases.find("intake", prior["item"]["id"])["tries"][0]["undone"] is not None


def test_interrupted_case_note_is_delivered_on_restart_without_replaying_the_repair(setup):
    _, intake, cases, path, _ = setup
    item_id = path.rsplit("/", 1)[1]
    case = cases.open_case("intake", item_id, "fault")
    recorded = cases.record_try(case["id"], "Repair", "green", by="owner", intake_revision=1)
    missed = []

    async def fail_once(text, item):
        missed.append((text, item["done_try"]))
        raise OSError("case note temporarily unavailable")

    asyncio.run(recover_intake_results(cases, intake, fail_once))
    assert intake.get(item_id)["status"] == "done"
    assert cases.pending_intakes() == [item_id]
    restarted = JeremyCases(cases.path)
    saved = []

    async def save(text, item):
        restarted.close(case["id"], text, closing_try=item["done_try"])
        saved.append((text, item["done_try"]))

    for _ in range(2):
        asyncio.run(recover_intake_results(restarted, JeremyIntake(intake.path), save))
    assert saved == missed
    assert restarted.pending_intakes() == []
    assert [attempt["id"] for attempt in restarted.find("intake", item_id)["tries"]] == [recorded["id"]]


def test_same_operation_is_recorded_once_when_requests_arrive_together(setup):
    client, _, cases, path, _ = setup
    body = {"course": "Investigate noise", "result": "red", "revision": 1, "operation_id": "repair-1"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: client.post(path + "/tried", json=body), range(2)))
    assert all(response.status_code == 200 for response in responses)
    assert len({response.json()["tried"]["id"] for response in responses}) == 1
    assert len(cases.find("intake", path.rsplit("/", 1)[1])["tries"]) == 1


def test_conflicting_operation_id_is_refused_but_old_receipt_is_available(setup):
    client, intake, cases, path, _ = setup
    first = {"course": "Restart", "result": "red", "revision": 1, "operation_id": "repair-1", "action": "custom-A"}
    assert client.post(path + "/tried", json=first).status_code == 200
    assert client.post(path + "/tried", json={**first, "action": " custom-A "}).status_code == 200
    assert client.post(path + "/tried", json={**first, "action": "custom-a"}).status_code == 409
    item = intake.raise_item("e_pete", "test fault", "critical", "changed evidence")
    replay = client.post(path + "/tried", json=first)
    assert replay.status_code == 200
    assert replay.json()["item"]["revision"] == 2 and replay.json()["kept_open"]
    assert replay.json()["tried"]["intake_revision"] == 1
    assert len(cases.find("intake", item["id"])["tries"]) == 1


def test_recording_a_pending_receipt_does_not_duplicate_it_after_settlement(setup):
    client, _, cases, path, _ = setup
    body = {"course": "Inspect relay", "result": "unknown", "revision": 1, "operation_id": "same-pending"}
    first = client.post(path + "/tried", json=body)
    assert first.status_code == 200
    assert client.post(path + "/settle", json={"try": 1, "result": "green"}).status_code == 200
    retry = client.post(path + "/tried", json=body)
    assert retry.status_code == 200 and not retry.json()["kept_open"]
    assert retry.json()["tried"]["id"] == first.json()["tried"]["id"]
    assert len(cases.find("intake", path.rsplit("/", 1)[1])["tries"]) == 1
