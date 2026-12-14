"""Who may record (modules/positions.py).

The user, 2026-12-13: "Guests should not be able to record unless the host lifts that ban. Because the recording is for
somebody's project, for somebody's work or aspirational hobby or whatever. So unless they say everybody and anybody
can record and tape whatever the hell they want, yeah, guests should be blocked from recording." And: "The only place
that cannot be filmed is the dressing room."
"""
from __future__ import annotations

import sqlite3

import pytest

from modules.positions import (DRESSING_ROOM_REFUSED, HOUSE, PRESETS, RECORDING_REFUSED, PositionError, Positions)


@pytest.fixture
def audit():
    return []


@pytest.fixture
def positions(tmp_path, audit):
    return Positions(tmp_path / "positions.db", audit=lambda *entry: audit.append(entry))


def refused(status, fn, *args):
    with pytest.raises(PositionError) as caught:
        fn(*args)
    assert caught.value.status == status, caught.value.message


def allowed(positions, user, role, room="studio"):
    return positions.may_record(user, role, room)["allowed"]


def test_guests_are_blocked_and_the_people_running_it_are_not(positions):
    for role in ("guest", "friend", "crew", "security", None):
        answer = positions.may_record("ana", role, "studio")
        assert answer["allowed"] is False and answer["reason"] == RECORDING_REFUSED, role
    for role in ("owner", "mod", "admin"):
        assert allowed(positions, "boss", role), role
    assert "record" in PRESETS["director"] and "record" in PRESETS["host"]
    assert "open_recording" in PRESETS["director"] and "open_recording" in PRESETS["host"]
    assert "record" not in PRESETS["moderator"] and "record" not in PRESETS["security_manager"]


def test_the_host_lifts_the_ban_and_puts_it_back(positions, audit):
    party = positions.open_session("Evening", "gathering", ["vortex_bar"], "josie")
    positions.grant(party["id"], "dee", "host", [], "josie")
    positions.grant(party["id"], "mo", "moderator", [], "josie")
    assert allowed(positions, "dee", "guest", "vortex_bar")                    # the host records
    assert not allowed(positions, "ana", "guest", "vortex_bar")

    refused(403, positions.set_anyone_records, party["id"], True, "ana", "guest")
    refused(403, positions.set_anyone_records, party["id"], True, "mo", "guest")  # a moderator position doesn't decide this
    refused(400, positions.set_anyone_records, party["id"], "yes", "dee", "guest")
    assert positions.recording_switches("ana", "guest") == []
    assert [s["session"] for s in positions.recording_switches("dee", "guest")] == ["Evening"]

    assert positions.set_anyone_records(party["id"], True, "dee", "guest")["anyone_records"] is True
    answer = positions.may_record("ana", "guest", "vortex_bar")
    assert answer["allowed"] and answer["session"] == "Evening" and answer["anyone_records"]
    assert not allowed(positions, "ana", "guest", "basement_bar")              # only where that host decides
    assert audit[-1][0] == "RECORDING_OPENED" and audit[-1][1] == "dee"

    positions.set_anyone_records(party["id"], False, "dee", "guest")
    assert not allowed(positions, "ana", "guest", "vortex_bar") and audit[-1][0] == "RECORDING_CLOSED"
    positions.set_anyone_records(party["id"], True, "josie", "owner")          # the owner can flip any session's
    assert allowed(positions, "ana", "guest", "vortex_bar")

    positions.close_session(party["id"], "josie")                              # the session ends, so does its switch
    assert not allowed(positions, "ana", "guest", "vortex_bar")
    refused(404, positions.set_anyone_records, party["id"], True, "josie", "owner")


def test_a_shoot_covers_the_studio_pages_and_a_director_decides(positions):
    shoot = positions.open_session("Friday shoot", "shoot", ["studio_director", "control_room"], "josie")
    positions.grant(shoot["id"], "dee", "director", [], "josie")
    assert positions.recording_session("studio")["id"] == shoot["id"]
    assert allowed(positions, "dee", "guest", "studio") and not allowed(positions, "ana", "guest", "studio")
    positions.set_anyone_records(shoot["id"], True, "dee", "guest")
    assert allowed(positions, "ana", "guest", "studio")


def test_the_owner_can_give_one_person_recording_by_name(positions):
    party = positions.open_session("Evening", "gathering", [], "josie")
    positions.grant(party["id"], "cam", "moderator", ["record"], "josie")
    assert allowed(positions, "cam", "guest", "vortex_bar")
    assert not allowed(positions, "ana", "guest", "vortex_bar")
    assert positions.recording_switches("cam", "guest") == []                  # recording is not deciding for everyone


def test_where_no_session_is_open_only_the_owner_decides(positions):
    assert positions.recording_session("lobby") is None
    refused(403, positions.set_anyone_records, HOUSE, True, "dee", "mod")
    assert not allowed(positions, "ana", "guest", "lobby")
    positions.set_anyone_records(HOUSE, True, "josie", "owner")
    assert allowed(positions, "ana", "guest", "lobby") and positions.house_records()
    assert positions.recording_switches("josie", "owner")[-1] == {"session_id": HOUSE, "session": "", "anyone_records": True}
    positions.set_anyone_records(HOUSE, False, "josie", "owner")
    assert not allowed(positions, "ana", "guest", "lobby")


def test_nobody_records_in_the_dressing_room(positions):
    positions.set_anyone_records(HOUSE, True, "josie", "owner")
    for room in ("dressing_room", "avatar_foundry", "dressing_2"):
        for role in ("owner", "mod", "guest"):
            answer = positions.may_record("josie", role, room)
            assert answer["allowed"] is False and answer["reason"] == DRESSING_ROOM_REFUSED, (room, role)


def test_the_switch_is_kept_and_an_older_database_gains_it(tmp_path):
    path = tmp_path / "positions.db"
    first = Positions(path, audit=lambda *e: None)
    party = first.open_session("Evening", "gathering", [], "josie")
    first.set_anyone_records(party["id"], True, "josie", "owner")
    again = Positions(path, audit=lambda *e: None)                             # what a restart does
    assert again.may_record("ana", "guest", "lobby")["allowed"]

    old = tmp_path / "old.db"
    Positions(old, audit=lambda *e: None).open_session("Before", "gathering", [], "josie")
    with sqlite3.connect(old) as db:                                           # a database from before this change
        db.execute("ALTER TABLE sessions DROP COLUMN anyone_records")
        db.execute("DROP TABLE house")
    upgraded = Positions(old, audit=lambda *e: None)
    assert upgraded.sessions()[0]["anyone_records"] is False
    assert not upgraded.may_record("ana", "guest", "lobby")["allowed"]
