"""Producer observations, durable E-Pete episodes, and Jeremy's real intake.

Only the renderer/bridge measurements are controlled here. The production
health classifier, episode owner, reporting path, intake, and case memory run
against disposable files. These checks do not prove physical renderer health.
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
from pathlib import Path

import pytest

from modules.jeremy_queue import JeremyIntake
from modules.pete_enhanced import PeteEnhanced, TwinEngineHealth


class Measurements:
    def __init__(self, health="emergency"):
        self.health = health
        self.fail = False
        self.available = False
        self.renderer_binary = Path("unavailable-test-renderer")

    def status(self):
        if self.fail:
            raise OSError("the health observation could not be read")
        return "connected" if self.health == "good" else "emergency"

    def get_metrics(self):
        return {"latency_ms": 1.0}

    def get_status(self):
        return {
            "motion_protocol_acknowledged": self.health in {"critical", "good"},
            "webrtc_signaling_available": self.health == "good",
            "frame_path_proven": self.health == "good",
            "current_fps": 40.0 if self.health == "good" else 0.0,
            "reason": "test measurement: renderer unavailable",
        }

    def send_command(self, *_args, **_kwargs):
        return True

    async def connect_renderer_websocket(self):
        return False


class MotionBridge:
    def __init__(self, measurements):
        self.measurements = measurements

    def status(self):
        return self.measurements.status()

    def get_metrics(self):
        return self.measurements.get_metrics()

    def send_command(self, *_args, **_kwargs):
        return True


class QuietHub:
    async def broadcast_system_event(self, _payload):
        pass


def make_monitor(tmp_path, measurements, intake=None, received=None):
    intake = intake or JeremyIntake(tmp_path / "intake.db")
    received = received if received is not None else []
    pete = PeteEnhanced(QuietHub(), MotionBridge(measurements), {}, tmp_path, owns_bridge=False)
    pete.incident_history_exists = intake.has_incident_source
    pete.webrtc_bridge = measurements
    pete._adaptive_quality_enabled = False
    pete._clock = lambda: 1000.0

    async def to_jeremy(subject, urgency, summary, **provenance):
        item = intake.raise_item("e_pete", subject, urgency, summary, **provenance)
        received.append(item)
        return True

    pete.to_jeremy = to_jeremy
    return pete, intake, received


def check(pete):
    asyncio.run(pete._twin_engine_check_once())


def test_reported_episode_identity_survives_monitor_restart(tmp_path):
    measurements = Measurements()
    pete, intake, received = make_monitor(tmp_path, measurements)
    check(pete)
    first = intake.waiting()[0]
    assert first["incident_source"] == "e_pete.twin_engine_health"
    assert first["incident_ref"]
    assert first["reports"]
    restarted, intake, _ = make_monitor(tmp_path, measurements, JeremyIntake(intake.path), received)
    check(restarted)
    current = intake.waiting()
    assert len(current) == 1
    assert current[0]["incident_ref"] == first["incident_ref"]
    assert current[0]["incident_source"] == first["incident_source"]
    assert current[0]["reports"] == first["reports"]


def test_critical_and_emergency_are_one_occurrence_until_observed_recovery(tmp_path):
    measurements = Measurements()
    pete, intake, received = make_monitor(tmp_path, measurements)
    check(pete)
    first = intake.waiting()[0]
    assert first["incident_ref"]
    measurements.health = "critical"
    check(pete)
    assert pete._twin_engine_health == TwinEngineHealth.CRITICAL
    assert {row["incident_ref"] for row in received} == {first["incident_ref"]}
    measurements.health = "emergency"
    check(pete)
    assert {row["incident_ref"] for row in received} == {first["incident_ref"]}
    measurements.health = "good"
    check(pete)
    measurements.health = "emergency"
    check(pete)
    incidents = {row["incident_ref"] for row in received}
    assert len(incidents) == 2 and "" not in incidents
    assert len(intake.waiting()) == 2


def test_unqualified_report_never_borrows_a_bound_intake_incident(tmp_path):
    intake = JeremyIntake(tmp_path / "intake.db")
    linked = intake.raise_item("e_pete", "twin engine health", "critical", "Known observation",
                               incident_source="monitor", incident_ref="known-episode")
    unknown = intake.raise_item("e_pete", "twin engine health", "critical", "Unverified observation")
    assert unknown["id"] != linked["id"]
    assert unknown["incident_source"] == unknown["incident_ref"] == ""
    repeated = intake.raise_item("e_pete", "twin engine health", "critical", "Another unverified observation")
    assert repeated["id"] == unknown["id"]
    assert repeated["times"] == 2
    assert intake.get(linked["id"])["summary"] == "Known observation"


def test_storage_failure_stays_unqualified_and_does_not_disable_recovery(tmp_path):
    blocker = tmp_path / "system"
    blocker.write_text("A real non-directory storage failure.")
    measurements = Measurements()
    pete, intake, _ = make_monitor(tmp_path, measurements)
    check(pete)
    (unknown,) = intake.waiting()
    assert unknown["incident_ref"] == unknown["incident_source"] == ""
    assert pete._recovery_gave_up
    assert pete._health_incident["status"] == "unknown"
    assert pete._health_incident_error
    # Restoring writable storage must not relabel the earlier unknown report.
    blocker.unlink()
    pete._clock = lambda: 1000.0 + pete.JEREMY_REPORT_RETRY_S + 1
    check(pete)
    assert len(intake.waiting()) == 2
    assert intake.get(unknown["id"])["incident_ref"] == ""
    assert pete._health_incident["incident_ref"]


def test_corrupt_ledger_is_preserved_and_never_replaced_with_fresh_identity(tmp_path):
    path = tmp_path / "system" / "e_pete_health.db"
    path.parent.mkdir()
    corrupt = b"original damaged ledger, retained for recovery"
    path.write_bytes(corrupt)
    for _ in range(2):
        pete, intake, _ = make_monitor(tmp_path, Measurements())
        check(pete)
        assert pete._health_incident["status"] == "unknown"
        assert all(not row["incident_ref"] for row in intake.waiting())
        assert path.read_bytes() == corrupt


def test_failed_sample_neither_closes_nor_splits_a_saved_episode(tmp_path):
    measurements = Measurements()
    pete, intake, _ = make_monitor(tmp_path, measurements)
    check(pete)
    original = pete._health_incident["incident_ref"]
    measurements.health = "good"
    measurements.fail = True
    check(pete)
    assert pete._health_incident["status"] == "unknown"
    with sqlite3.connect(pete._health_incidents.path) as db:
        assert db.execute("SELECT ref FROM occurrences WHERE closed_at IS NULL").fetchall() == [(original,)]
    measurements.fail = False
    measurements.health = "critical"
    check(pete)
    assert pete._health_incident["incident_ref"] == original
    measurements.health = "good"
    check(pete)
    assert pete._health_incident["status"] == "clear"
    with sqlite3.connect(pete._health_incidents.path) as db:
        assert db.execute("SELECT COUNT(*) FROM occurrences WHERE closed_at IS NULL").fetchone()[0] == 0
    assert len(intake.waiting()) == 1  # Recovery alone does not claim an owner-observed successful try.


def test_missing_ledger_during_a_run_does_not_manufacture_a_replacement(tmp_path):
    pete, intake, _ = make_monitor(tmp_path, Measurements("critical"))
    check(pete)
    original = intake.waiting()[0]
    ledger = pete._health_incidents.path
    saved = ledger.with_suffix(".saved")
    ledger.rename(saved)
    check(pete)
    assert pete._health_incident["status"] == "unknown"
    assert not ledger.exists()
    saved.rename(ledger)
    check(pete)
    assert pete._health_incident["incident_ref"] == original["incident_ref"]


def test_source_report_write_failure_does_not_emit_qualified_provenance(tmp_path, monkeypatch):
    pete, intake, _ = make_monitor(tmp_path, Measurements("critical"))
    def unavailable(*_args, **_kwargs):
        raise OSError("report write denied")
    monkeypatch.setattr(pete._health_incidents, "report", unavailable)
    check(pete)
    assert pete._health_incident["incident_ref"]  # The episode itself was saved.
    (item,) = intake.waiting()
    assert item["incident_ref"] == item["incident_source"] == item["report_id"] == ""
    assert pete._health_report_error == "report write denied"


def test_report_saved_before_delivery_replays_after_restart_even_if_intake_is_done(tmp_path):
    measurements = Measurements("critical")
    pete, intake, received = make_monitor(tmp_path, measurements)
    delivered = []
    async def ack_lost(subject, urgency, summary, **provenance):
        item = intake.raise_item("e_pete", subject, urgency, summary, **provenance)
        delivered.append(item)
        intake.done(item["id"], "owner", "Reviewed the report")
        raise ConnectionError("acknowledgment lost after durable intake save")
    pete.to_jeremy = ack_lost
    check(pete)
    pending = pete._health_incidents.pending()
    assert pending and pending["report_id"] == delivered[0]["report_id"]
    assert not intake.waiting()
    restarted, _, _ = make_monitor(tmp_path, measurements, intake, received)
    check(restarted)
    assert not intake.waiting()
    assert len(received) == 1 and received[0]["id"] == delivered[0]["id"]
    assert received[0]["report_id"] == pending["report_id"]
    assert restarted._health_incidents.pending() is None


def test_unavailable_intake_retries_with_same_identity_on_the_bounded_schedule(tmp_path):
    pete, intake, received = make_monitor(tmp_path, Measurements("critical"))
    available_callback = pete.to_jeremy
    attempts = []
    async def unavailable(*args, **kwargs):
        attempts.append(kwargs)
        return False
    pete.to_jeremy = unavailable
    check(pete)
    pending = pete._health_incidents.pending()
    for _ in range(3):
        check(pete)
    assert len(attempts) == 1
    assert not intake.waiting()
    pete.to_jeremy = available_callback
    pete._clock = lambda: 1000.0 + pete.JEREMY_REPORT_RETRY_S + 1
    check(pete)
    assert received[0]["report_id"] == pending["report_id"]
    assert received[0]["incident_ref"] == pending["incident_ref"]
    assert pete._health_incidents.pending() is None


def test_report_callback_type_error_is_not_retried_as_another_signature(tmp_path):
    pete, _, _ = make_monitor(tmp_path, Measurements("critical"))
    calls = []
    async def broken(*args, **kwargs):
        calls.append((args, kwargs))
        raise TypeError("failure inside the callback")
    pete.to_jeremy = broken
    check(pete)
    assert len(calls) == 1
    assert calls[0][1]["incident_ref"]
    assert pete._health_incidents.pending()


def test_stalled_jeremy_callback_is_cancelled_without_stalling_recovery(tmp_path):
    pete, _, _ = make_monitor(tmp_path, Measurements())
    cancelled = []
    async def stalled(*_args, **_kwargs):
        try:
            await asyncio.Future()
        finally:
            cancelled.append(True)
    pete.to_jeremy = stalled
    pete.JEREMY_REPORT_TIMEOUT_S = .01
    asyncio.run(asyncio.wait_for(pete._twin_engine_check_once(), timeout=1))
    assert cancelled == [True]
    assert pete._recovery_gave_up
    assert pete._health_incidents.pending()


def test_measurements_saved_without_a_callback_are_delivered_after_restart(tmp_path):
    measurements = Measurements("critical")
    pete, intake, _ = make_monitor(tmp_path, measurements)
    pete.to_jeremy = None
    check(pete)
    pending = pete._health_incidents.pending()
    assert pending and not intake.waiting()
    restarted, _, received = make_monitor(tmp_path, measurements, intake)
    check(restarted)
    assert received[0]["report_id"] == pending["report_id"]
    assert received[0]["summary"] == pending["summary"]


def test_two_ledger_owners_cannot_open_two_occurrences_for_one_current_episode(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from modules.epete_incidents import HealthIncidents
    path = tmp_path / "health.db"
    def observe(_):
        return HealthIncidents(path).observe("emergency", 100)
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(observe, range(8)))
    assert len({row["incident_ref"] for row in rows}) == 1
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0] == 1
    other = HealthIncidents(tmp_path / "other-data-dir" / "health.db").observe("emergency", 100)
    assert other["incident_ref"] != rows[0]["incident_ref"]


def test_measured_recovery_is_durable_before_a_new_process_opens_another_episode(tmp_path):
    measurements = Measurements("critical")
    pete, intake, _ = make_monitor(tmp_path, measurements)
    check(pete)
    original = pete._health_incident["incident_ref"]
    measurements.health = "good"
    check(pete)
    restarted, _, received = make_monitor(tmp_path, Measurements("critical"), intake)
    # Constructor's default is not an observation and cannot open/close anything.
    assert restarted._health_incident["status"] == "unknown"
    check(restarted)
    assert received[0]["incident_ref"] != original
    assert len(intake.waiting()) == 2


def test_main_adapter_and_first_look_preserve_producer_identity_in_real_case_memory(tmp_path, monkeypatch):
    import main
    from modules import jeremy_cases as jc
    from modules.epete_incidents import SOURCE
    intake = JeremyIntake(tmp_path / "intake.db")
    cases = jc.JeremyCases(tmp_path / "cases.db")
    monkeypatch.setattr(jc, "_BUILD", "producer-contract-test")
    monkeypatch.setattr(main, "jeremy_intake", intake)
    monkeypatch.setattr(main, "jeremy_cases", cases)
    monkeypatch.setattr(main, "system_memory", None)
    async def no_host_broadcast(*_args, **_kwargs):
        pass
    monkeypatch.setattr(main, "_jeremy", no_host_broadcast)
    measurements = Measurements("critical")
    pete, _, _ = make_monitor(tmp_path, measurements, intake)
    pete.to_jeremy = main._e_pete_to_jeremy
    check(pete)
    (item,) = [row for row in intake.waiting() if row["incident_source"] == SOURCE]
    case = cases.find("intake", item["id"])
    assert case is not None
    assert any(row["ref"] == item["report_id"] for row in case["reports"])
    attempt = cases.record_try(case["id"], "Owner-verified diagnostic procedure", jc.GREEN, by="owner")
    assert attempt["original_evidence"]["incident_ref"] == item["incident_ref"]
    assert attempt["original_evidence"]["incident_source"] == SOURCE
    saved = cases.find("intake", item["id"])["tries"][0]
    assert saved["evidence"]["incident_ref"] == item["incident_ref"]
    assert saved["evidence"]["incident_source"] == SOURCE
    intake.done(item["id"], "owner", "Observed result recorded")
    original_report = {key: item[key] for key in ("incident_source", "incident_ref", "report_id")}
    for _ in range(4):
        assert asyncio.run(main._e_pete_to_jeremy(item["subject"], item["urgency"], item["summary"], **original_report)) is True
    detail = jc.detail_for_intake(item)
    def evidence():
        return cases.odds(jc.situation_for_intake(item), detail=detail)["courses"][0]["current_evidence"]
    assert evidence()["known_incidents"] == evidence()["worked"] == 1
    assert not intake.waiting()
    measurements.health = "good"
    check(pete)
    measurements.health = "critical"
    check(pete)
    (second,) = intake.waiting()
    assert second["incident_ref"] != item["incident_ref"]
    assert second["summary"] == item["summary"]  # Same words alone do not merge genuine occurrences.
    next_case = cases.find("intake", second["id"])
    cases.record_try(next_case["id"], "Owner-verified diagnostic procedure", jc.GREEN, by="owner")
    assert evidence()["known_incidents"] == evidence()["worked"] == 2


def test_legacy_unknown_reports_are_not_relabelled_by_the_first_new_producer_episode(tmp_path):
    from modules import jeremy_cases as jc
    intake = JeremyIntake(tmp_path / "intake.db")
    cases = jc.JeremyCases(tmp_path / "cases.db")
    old = intake.raise_item("e_pete", "twin engine health", "critical", "Earlier unqualified report")
    old_case = cases.open_intake(old)
    before = cases.record_try(old_case["id"], "Historical procedure", jc.GREEN, by="owner")
    pete, _, _ = make_monitor(tmp_path, Measurements(), intake)
    check(pete)
    assert intake.get(old["id"])["incident_ref"] == ""
    unchanged = jc.JeremyCases(cases.path).find("intake", old["id"])
    assert unchanged["tries"][0]["original_evidence"] == before["original_evidence"]
    assert unchanged["tries"][0]["evidence"]["incident_ref"] == ""
    assert len(intake.waiting()) == 2


def test_public_diagnostics_do_not_claim_unobserved_storage_or_expose_report_ids(tmp_path):
    pete, _, _ = make_monitor(tmp_path, Measurements("critical"))
    initial = pete.get_twin_engine_status()["incident_observation"]
    assert initial["status"] == "unknown" and initial["measured"] is False
    assert initial["storage_available"] is None and initial["identity_saved"] is False
    check(pete)
    observed = pete.get_twin_engine_status()["incident_observation"]
    assert observed["identity_saved"] is True and observed["storage_available"] is True
    assert observed["delivered_provenance"] == "identified"
    assert "incident_ref" not in json.dumps(observed) and "report_id" not in json.dumps(observed)


def test_missing_ledger_after_process_restart_does_not_reidentify_retained_reports(tmp_path):
    measurements = Measurements("critical")
    pete, intake, _ = make_monitor(tmp_path, measurements)
    check(pete)
    original = intake.waiting()[0]
    intake.done(original["id"], "owner", "Reviewed before a partial restore")
    ledger = pete._health_incidents.path
    retained = ledger.with_suffix(".retained")
    ledger.rename(retained)
    restarted, _, _ = make_monitor(tmp_path, measurements, JeremyIntake(intake.path))
    check(restarted)
    assert restarted._health_incident["status"] == "unknown"
    assert not ledger.exists()
    assert "receipts exist" in restarted._health_incident_error
    assert all(not row["incident_ref"] for row in intake.waiting())
    retained.replace(ledger)
    resumed, _, _ = make_monitor(tmp_path, measurements, JeremyIntake(intake.path))
    check(resumed)
    assert resumed._health_incident["incident_ref"] == original["incident_ref"]
    assert intake.get(original["id"])["status"] == "done"


@pytest.mark.parametrize("unavailable", [None, "raise"])
def test_missing_intake_answer_at_cold_start_stays_unqualified_then_recovers(tmp_path, unavailable):
    pete, intake, _ = make_monitor(tmp_path, Measurements("critical"))
    def receipt_lookup(_source):
        if unavailable == "raise":
            raise RuntimeError("intake is starting")
        return None
    pete.incident_history_exists = receipt_lookup
    check(pete)
    assert pete._health_incident["status"] == "unknown"
    assert not pete._health_incidents.path.exists()
    assert all(not item["incident_ref"] for item in intake.waiting())
    pete.incident_history_exists = intake.has_incident_source
    pete._clock = lambda: 1000.0 + pete.JEREMY_REPORT_RETRY_S + 1
    check(pete)
    assert pete._health_incident["incident_ref"]
    assert len(intake.waiting()) == 2
