"""Real SQLite and mounted routes: reports are not incidents, contexts are historical.

Fixtures explicitly attest independent occurrences. No assertion or threshold in
the existing acceptance suites is relaxed by the new provenance contract.
"""
import sqlite3

import pytest

from modules import jeremy_cases as jc, jeremy_curiosity as curiosity
from modules.jeremy_queue import JeremyIntake
from tests.test_jeremy_pending_intake import setup
from tests.test_jeremy_conductor_evidence import conductor, starter, SITUATION, COURSE


@pytest.fixture(autouse=True)
def running_build(monkeypatch):
    monkeypatch.setattr(jc, "_BUILD", "provenance-build")


@pytest.fixture
def memory(tmp_path):
    now = [1_800_000_000.0]
    return jc.JeremyCases(tmp_path / "cases.db", lambda: now[0]), now


def observe(cases, report, incident="", *, detail="", result=jc.GREEN, action="", course="Restart the engine"):
    case = cases.open_case("observer", report, "e_pete: twin engine health", detail=detail,
                           incident_source="engine-observation" if incident else "", incident_ref=incident)
    attempt = cases.record_try(case["id"], course, result, "Recorded observation", "owner", action=action)
    return case, attempt


def current(cases, **kwargs):
    return cases.odds("e_pete: twin engine health", **kwargs)["courses"][0]["current_evidence"]


def test_unlinked_reports_are_preserved_without_invented_independence(memory):
    cases, _ = memory
    for report in ("intake-copy", "monitor-copy", "cricket-copy"):
        observe(cases, report)
    result = cases.odds("e_pete: twin engine health")["courses"][0]
    assert result["worked"] == 3
    assert result["current_evidence"]["known_incidents"] == 0
    assert result["current_evidence"]["excluded"] == {"incident identity not established": 3}
    assert cases.check(result)["do"] == "check first"


def test_copied_reports_count_once_and_distinct_identical_occurrences_count_separately(memory):
    cases, _ = memory
    for report in ("intake-copy", "monitor-copy", "cricket-copy"):
        observe(cases, report, "outage-one")
    assert current(cases)["known_incidents"] == 1
    assert current(cases)["observed_chance"] == .667
    for incident in ("outage-two", "outage-three"):
        observe(cases, incident, incident)
    assert current(cases)["known_incidents"] == 3
    assert current(cases)["observed_chance"] == .8
    reopened = jc.JeremyCases(cases.path, cases.clock)
    assert current(reopened) == current(cases)
    assert len(reopened.find("observer", "monitor-copy")["reports"]) == 1


def test_context_filter_cannot_hide_contradictory_reports_of_one_incident(memory):
    cases, _ = memory
    renderer = "renderer shader timeout compositor black framebuffer"
    microphone = "microphone capture crackle input buffer overflow"
    observe(cases, "renderer-report", "same", detail=renderer)
    observe(cases, "microphone-report", "same", detail=microphone, result=jc.RED)
    for detail in (renderer, microphone):
        assert current(cases, detail=detail)["known_incidents"] == 0
        assert "conflicting incident contexts" in current(cases, detail=detail)["excluded"]


def test_indexed_exact_lookup_keeps_conflicts_from_other_situations(memory):
    cases, _ = memory
    for ref, title, result in (("one", "Renderer black framebuffer", jc.GREEN),
                               ("two", "Microphone capture overflows", jc.RED)):
        case = cases.open_case("observer", ref, title, incident_source="engine", incident_ref="one-outage")
        cases.record_try(case["id"], "Restart service", result, by="owner")
    for title in ("Renderer black framebuffer", "Microphone capture overflows"):
        course = cases.odds(title, exact=True)["courses"][0]
        assert course["current_evidence"]["known_incidents"] == 0
        assert course["chance"] == .5
        assert "conflicting incident contexts" in course["current_evidence"]["excluded"]


def test_repeated_reports_do_not_change_probability_ranking_or_confidence(memory):
    cases, _ = memory
    observe(cases, "first", "same", course="First method")
    for ref in ("second-a", "second-b"):
        observe(cases, ref, ref, course="Second method")
    before = cases.odds("e_pete: twin engine health")["courses"]
    for n in range(12):
        observe(cases, f"copy-{n}", "same", course="First method")
    after = cases.odds("e_pete: twin engine health")["courses"]
    assert [(c["course"], c["chance"], c["current_evidence"]) for c in after] == [
        (c["course"], c["chance"], c["current_evidence"]) for c in before]
    copied = next(c for c in after if c["course"] == "First method")
    assert copied["worked"] == 13
    assert "historical attempt reports" in copied["said"]
    assert "only 1 result" in copied["how_sure"]


@pytest.mark.parametrize("boundary", ["stale", "future", "reversed", "contradiction"])
def test_copied_report_cannot_refresh_or_hide_disqualified_incident(memory, boundary):
    cases, now = memory
    _, original = observe(cases, "original", "same")
    if boundary == "stale":
        now[0] += (jc.STALE_DAYS + 1) * 86400
    elif boundary == "future":
        now[0] -= 60
    elif boundary == "reversed":
        cases.undone(original["id"], "owner")
    observe(cases, "copy", "same", result=jc.RED if boundary == "contradiction" else jc.GREEN)
    assert current(cases)["known_incidents"] == 0


def test_editing_live_description_cannot_recast_attempts_and_correction_is_append_only(memory):
    cases, _ = memory
    before = "renderer shader timeout compositor black framebuffer"
    after = "microphone capture crackle input buffer overflow"
    records = [observe(cases, str(n), str(n), detail=before) for n in range(3)]
    assert not cases.odds("e_pete: twin engine health", detail=after)["courses"]
    original = records[0][1]["original_evidence"]
    for n in range(3):
        cases.open_case("observer", str(n), "e_pete: twin engine health", detail=after)
    assert not cases.odds("e_pete: twin engine health", detail=after)["courses"]
    assert current(cases, detail=before)["known_incidents"] == 3
    assert cases.find("observer", "0")["tries"][0]["original_evidence"] == original
    corrected = cases.correct_evidence(records[0][1]["id"], by="owner", reason="Original observation was misfiled",
        expected=0, situation="e_pete: twin engine health", detail=after)
    assert corrected["correction"] > 0
    assert current(cases, detail=after)["known_incidents"] == 1
    assert current(cases, detail=before)["known_incidents"] == 2
    with pytest.raises(jc.NotYet, match="changed"):
        cases.correct_evidence(records[0][1]["id"], by="owner", reason="stale edit", expected=0)
    reopened = jc.JeremyCases(cases.path, cases.clock)
    kept = reopened.find("observer", "0")["tries"][0]
    assert kept["original_evidence"] == original
    assert len(kept["evidence"]["corrections"]) == 1
    with reopened._db() as db, pytest.raises(sqlite3.IntegrityError, match="immutable"):
        db.execute("UPDATE case_tries SET evidence_context='' WHERE id=?", (records[0][1]["id"],))


def test_procedure_revision_does_not_borrow_old_successes(memory):
    cases, _ = memory
    for n in range(3):
        observe(cases, str(n), str(n), action="invite")
    assert current(cases)["known_incidents"] == 3
    cases.describe_course("Restart the engine", action="mute_user")
    assert current(cases)["known_incidents"] == 0
    assert current(cases)["excluded"] == {"procedure revision differs": 3}
    for n in range(3, 6):
        observe(cases, str(n), str(n), action="mute_user")
    assert current(cases)["known_incidents"] == 3


def test_additive_legacy_migration_does_not_invent_context_procedure_or_incident(tmp_path):
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as db:
        db.executescript(jc._SCHEMA)
        db.execute("INSERT INTO cases(id,source,ref,situation,created) VALUES('old','intake','old','Engine failed',100)")
        db.execute("INSERT INTO case_tries(case_id,n,course,course_key,result,at) VALUES('old',1,'Repair','repair','green',101)")
    cases = jc.JeremyCases(path, lambda: 200)
    original = cases.find("intake", "old")["tries"][0]
    assert original["original_evidence"]["context"] is None
    assert original["original_evidence"]["procedure"] is None
    assert original["original_evidence"]["incident_ref"] == ""
    cases.open_case("intake", "old", "Engine failed", detail="New microphone observation")
    assert cases.odds("Engine failed")["courses"] == []
    assert cases.odds("Engine failed")["unattributed_history"] == 1
    cases.correct_evidence(original["id"], by="owner", reason="Recovered an original observation", expected=0,
                           incident_source="engine", incident_ref="old", situation="Engine failed", detail="Original renderer failure")
    reopened = jc.JeremyCases(path, lambda: 200)
    assert reopened.find("intake", "old")["tries"][0]["original_evidence"] == original["original_evidence"]
    with reopened._db() as db:
        kept = db.execute("SELECT * FROM case_tries WHERE id=?", (original["id"],)).fetchone()
    assert (kept["course"], kept["result"], kept["at"], kept["build"], kept["procedure_revision"]) == ("Repair", "green", 101, "", "")
    assert reopened.odds("Engine failed")["courses"][0]["current_evidence"]["known_incidents"] == 0


def test_actual_intake_retransmission_and_distinct_occurrences_survive_restart(tmp_path):
    intake = JeremyIntake(tmp_path / "intake.db")
    first = intake.raise_item("e_pete", "Twin health", "critical", "same words", "report-one",
                              incident_source="engine", incident_ref="event-one")
    for report in ("report-two", "report-three"):
        again = intake.raise_item("e_pete", "Twin health", "critical", "same words", report,
                                   incident_source="engine", incident_ref="event-one")
        assert again["id"] == first["id"]
    assert len(again["reports"]) == 3
    intake.done(first["id"], "owner", "Repair")
    restarted = JeremyIntake(intake.path)
    assert restarted.raise_item("e_pete", "Twin health", "critical", "same words", "report-two",
                                incident_source="engine", incident_ref="event-one")["id"] == first["id"]
    different = restarted.raise_item("e_pete", "Twin health", "critical", "same words", "report-four",
                                     incident_source="engine", incident_ref="event-two")
    assert different["id"] != first["id"]
    third = restarted.raise_item("e_pete", "Twin health", "critical", "same words", "report-five",
                                 incident_source="engine", incident_ref="event-three")
    assert third["id"] != different["id"]


def test_mounted_owner_link_and_correction_keep_authority_revisions_and_originals(setup):
    client, intake, cases, path, identity = setup
    body = {"incident_source": "engine", "incident_ref": "one", "reason": "I observed this occurrence", "revision": 1}
    identity["role"] = "guest"
    assert client.post(path + "/incident", json=body).status_code == 403
    identity["role"] = "owner"
    linked = client.post(path + "/incident", json=body)
    assert linked.status_code == 200, linked.text
    assert client.post(path + "/incident", json=body).status_code == 409
    revision = linked.json()["item"]["revision"]
    made = client.post(path + "/tried", json={"course": "Repair", "result": "green", "revision": revision,
                                               "operation_id": "one-attempt"})
    assert made.status_code == 200, made.text
    original = made.json()["tried"]["original_evidence"]
    assert original["incident_ref"] == "one"
    assert original["context"]["detail"] == "test observation"
    correction = {"try": 1, "expected": 0, "reason": "Both reports describe an earlier incident",
                  "incident_source": "engine", "incident_ref": "earlier"}
    identity["role"] = "guest"
    assert client.post(path + "/evidence-correction", json=correction).status_code == 403
    identity["role"] = "owner"
    assert client.post(path + "/evidence-correction", json=correction).status_code == 200
    assert client.post(path + "/evidence-correction", json=correction).status_code == 409
    saved = cases.find("intake", path.rsplit("/", 1)[1])["tries"][0]
    assert saved["original_evidence"] == original
    assert saved["evidence"]["incident_ref"] == "earlier"


def test_real_conductor_offer_ingress_uses_stable_turn_identity(conductor):
    baseline = starter(conductor).priority
    for _ in range(3):
        conductor._record_case("turn-one", SITUATION, COURSE, "completed", "nova")
    assert starter(conductor).priority == baseline
    for ref in ("turn-two", "turn-three"):
        conductor._record_case(ref, SITUATION, COURSE, "completed", "nova")
    assert starter(conductor).priority == pytest.approx(round(baseline * 1.3, 4))
    again = jc.JeremyCases(conductor._cases.path, conductor._cases.clock)
    conductor.set_case_memory(again)
    assert starter(conductor).priority == pytest.approx(round(baseline * 1.3, 4))


def test_curiosity_revalidates_exact_context_revision_after_correction(memory, monkeypatch):
    cases, now = memory
    monkeypatch.setattr(curiosity, "spare", lambda _: True)
    curiosity.shelve(cases, "Resume lighting calibration", "active")
    now[0] += 1
    case = cases.open_case("intake", "lighting", "Lighting calibration drift",
                           incident_source="observation", incident_ref="one")
    tried = cases.record_try(case["id"], "Repair", "green", by="owner", intake_revision=1)
    cases.finish_intake_note("lighting", tried["id"])
    now[0] += curiosity.ACTIVE
    assert curiosity.review(cases, {"systems": []}, 1)
    assert any("A fix was recorded" in r["text"] for r in curiosity.messages(cases))
    cases.correct_evidence(tried["id"], by="owner", reason="Original context was mislabeled", expected=0,
                           situation="Microphone input buffer overflow", detail="Capture crackled")
    messages = curiosity.messages(jc.JeremyCases(cases.path, cases.clock))
    assert any("Lead withdrawn" in r["text"] for r in messages)
    assert not any("A fix was recorded" in r["text"] for r in messages)


def test_corrected_independence_changes_next_ranking_after_reopen(memory):
    cases, _ = memory
    situation = "e_pete: twin engine health"
    reports = [observe(cases, str(i), str(i), course="First method")[1] for i in range(3)]
    for i in ("four", "five"):
        observe(cases, i, i, course="Second method")
    assert cases.odds(situation)["courses"][0]["course"] == "First method"
    for attempt in reports[1:]:
        cases.correct_evidence(attempt["id"], by="owner", expected=0, reason="Same outage on two logs",
                               incident_source="engine-observation", incident_ref="0")
    reopened = jc.JeremyCases(cases.path, cases.clock)
    winner, previous = reopened.odds(situation)["courses"]
    assert winner["course"] == "Second method"
    assert winner["current_evidence"]["known_incidents"] == 2
    assert previous["current_evidence"]["known_incidents"] == 1
    assert previous["worked"] == 3 and "only 1 result" in previous["how_sure"]
