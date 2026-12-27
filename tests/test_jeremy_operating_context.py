"""Construction checks of observations, privacy projection and durable intake context."""
import json
import sqlite3

import pytest

from modules.jeremy_operating_context import clean_context, snapshot, summary
from modules.jeremy_queue import JeremyIntake


def test_owner_presence_does_not_verify_output_or_authorize_action():
    observed = snapshot([{"system": "room_conductor", "initialized": True,
                          "reason": "owner_initialized"}], observed_at=100)
    row = observed["systems"][0]
    assert row["available"] is None and row["output_verified"] is None
    assert observed["authorization"] == "recheck_at_execution"
    assert "parts running" not in summary(observed)
    assert "not verified" in summary(observed)


def test_presence_cannot_smuggle_an_output_claim_and_duplicate_owners_are_not_counted():
    row = {"system": "audio", "initialized": True, "available": True,
           "output_verified": True, "reason": "owner_initialized"}
    observed = snapshot([row, row], observed_at=100)
    assert len(observed["systems"]) == 1
    assert observed["systems"][0]["available"] is None
    assert observed["systems"][0]["output_verified"] is None


def test_malformed_optional_rows_are_not_a_crash_or_payload_channel():
    value = snapshot([{"system": []}, {"system": "audio", "reason": [], "facts": [1]}], observed_at=1)
    assert value["systems"][0]["reason"] == "not_probed"
    assert value["systems"][0]["facts"] == {}
    value["systems"] = None
    with pytest.raises(ValueError):
        clean_context(value)


def test_unknown_and_private_payloads_are_not_retained():
    observed = snapshot([{"system": "audio", "initialized": True, "available": "yes",
                          "status": {"private": "PRIVATE_MARKER"}, "message": "PRIVATE_MARKER",
                          "facts": {"mix_sequence": 3, "care": "PRIVATE_MARKER", "profile": "PRIVATE_MARKER"}},
                         {"system": "private_person", "content": "PRIVATE_MARKER"}], observed_at=1)
    observed["prompt"] = "PRIVATE_MARKER"
    clean = clean_context(observed)
    assert "PRIVATE_MARKER" not in json.dumps(clean)
    assert len(clean["systems"]) == 1
    assert clean["systems"][0]["facts"] == {"mix_sequence": 3}
    assert clean["systems"][0]["available"] is None


def test_original_context_survives_repeat_completion_and_restart(tmp_path):
    path = tmp_path / "intake.db"
    intake = JeremyIntake(path)
    item = intake.raise_item("e_pete", "system check", "critical", "state changed")
    first = snapshot([{"system": "audio", "initialized": False, "available": False,
                       "reason": "owner_absent"}], observed_at=100)
    assert intake.attach_operating_context(item["id"], first)
    repeat = intake.raise_item("e_pete", "system check", "critical", "later state")
    later = snapshot([{"system": "audio", "initialized": True}], observed_at=200)
    assert not intake.attach_operating_context(repeat["id"], later)
    intake.done(item["id"], "owner", "reviewed")
    assert JeremyIntake(path).get(item["id"])["operating_context"] == first
    with sqlite3.connect(path) as db:
        raw = json.loads(db.execute("SELECT operating_context FROM intake WHERE id=?", (item["id"],)).fetchone()[0])
    assert raw == first


def test_existing_intake_rows_keep_all_fields_and_have_unknown_context(tmp_path):
    path = tmp_path / "old.db"
    intake = JeremyIntake(path)
    item = intake.raise_item("e_pete", "old work", "small", "preserved")
    # Exercise reopening a genuine pre-column database, retaining the same rows.
    with sqlite3.connect(path) as db:
        db.execute("ALTER TABLE intake DROP COLUMN operating_context")
    restored = JeremyIntake(path).get(item["id"])
    assert restored["summary"] == "preserved" and restored["operating_context"] == {}


@pytest.mark.parametrize("observed_at", [float("nan"), float("inf"), -1, True, 10**1000])
def test_invalid_observation_times_are_rejected(observed_at):
    with pytest.raises(ValueError):
        snapshot([], observed_at=observed_at)
