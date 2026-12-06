"""Positions and delegation (modules/positions.py), who may read the security log (modules/security_log.py) and the
log's chain (modules/governance.py)."""
from __future__ import annotations

import sqlite3

import pytest

from modules import security_log
from modules.governance import GovernanceEngine
from modules.positions import AUTHORITIES, PRESETS, PositionError, Positions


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


def present(*names):
    return lambda user: user in names


def test_the_owner_holds_everything_and_keeps_it_after_delegating(positions):
    assert positions.authorities("josie", "owner") == frozenset(AUTHORITIES)
    assert positions.authorities("dee", "guest") == frozenset() and positions.in_charge("", present())["title"] == "owner"
    shoot = positions.open_session("Friday shoot", "shoot", [], "josie")
    grant = positions.grant(shoot["id"], "dee", "director", [], "josie")
    assert positions.authorities("DEE", "guest") == PRESETS["director"]
    assert positions.authorities("josie", "owner") == frozenset(AUTHORITIES)
    assert positions.may_act_on("josie", "owner", "dee", "guest") and not positions.may_act_on("dee", "guest", "josie", "owner")
    positions.revoke(grant, "josie")                                                     # takes effect at once
    assert positions.authorities("dee", "guest") == frozenset()


def test_the_director_or_host_is_in_charge_only_while_around(positions):
    shoot = positions.open_session("Friday shoot", "shoot", ["studio_director"], "josie")
    party = positions.open_session("Evening", "gathering", ["vortex_bar"], "josie")
    refused(400, positions.grant, shoot["id"], "hal", "host", [], "josie")
    refused(400, positions.grant, party["id"], "dee", "director", [], "josie")
    positions.grant(shoot["id"], "dee", "director", [], "josie")
    positions.grant(party["id"], "hal", "host", [], "josie")
    assert positions.in_charge("studio_director", present("dee", "hal"))["users"] == ["dee"]
    assert positions.in_charge("vortex_bar", present("dee", "hal"))["title"] == "host"
    assert positions.in_charge("vortex_bar", present("dee"))["title"] == "owner"         # the host is away
    assert positions.in_charge("lobby", present("dee", "hal"))["title"] == "owner"       # neither covers this room
    positions.close_session(shoot["id"], "josie")
    assert positions.authorities("dee", "guest") == frozenset()


def test_three_sessions_means_giving_it_three_times(positions):
    sessions = [positions.open_session(f"Room {n}", "event", [], "josie") for n in "ABC"]
    positions.grant(sessions[0]["id"], "sec", "security_manager", [], "josie")
    assert [h["session"] for h in positions.held("sec")] == ["Room A"]
    for session in sessions[1:]:
        positions.grant(session["id"], "sec", "security_manager", [], "josie")
    assert sorted(h["session"] for h in positions.held("sec")) == ["Room A", "Room B", "Room C"]
    refused(409, positions.grant, sessions[0]["id"], "sec", "security_manager", [], "josie")


def test_a_saved_assignment_covers_only_the_ticked_sessions_or_all(positions, audit):
    positions.save_assignment("sec", "security_manager", [], ["Friday shoot"], "josie")
    positions.save_assignment("mo", "moderator", ["answer_passwords"], "*", "josie")
    assert positions.held("sec") == [] and positions.held("mo") == []                    # nothing open yet
    other = positions.open_session("Evening", "gathering", [], "josie")
    assert positions.held("sec") == [] and positions.can("mo", "guest", "answer_passwords")
    shoot = positions.open_session("friday SHOOT", "shoot", [], "josie")
    assert [h["session_id"] for h in positions.held("sec")] == [shoot["id"]]
    assert any(a[0] == "POSITION_AUTO_ASSIGN" and a[2] == "sec" for a in audit)
    positions.remove_saved(positions.saved()[0]["id"], "josie")
    assert positions.held("sec") == []
    positions.close_session(other["id"], "josie")
    positions.close_session(shoot["id"], "josie")
    assert positions.held("mo") == []
    positions.save_assignment("dee", "director", [], "*", "josie")                       # a director only fits a shoot
    positions.open_session("Party", "gathering", [], "josie")
    assert positions.held("dee") == []
    refused(400, positions.save_assignment, "sec", "security_manager", [], [], "josie")
    refused(400, positions.save_assignment, "sec", "owner", [], "*", "josie")
    refused(400, positions.save_assignment, "sec", "moderator", ["everything"], "*", "josie")


def test_a_position_holder_cannot_act_against_staff(positions):
    event = positions.open_session("Event", "event", [], "josie")
    positions.grant(event["id"], "sec", "security_manager", [], "josie")
    positions.grant(event["id"], "hal", "host", [], "josie")
    assert positions.may_act_on("sec", "guest", "vic", "guest")
    assert not positions.may_act_on("sec", "guest", "hal", "guest")
    assert not positions.may_act_on("sec", "guest", "mo", "mod")
    assert positions.may_act_on("mo", "mod", "hal", "guest")


def test_boot_notices_reach_whoever_is_in_charge_until_each_has_seen_it(positions):
    event = positions.open_session("Event", "event", [], "josie")
    positions.grant(event["id"], "hal", "host", [], "josie")
    positions.grant(event["id"], "mo", "moderator", [], "josie")
    notice = positions.record_boot("b1", "vic", "mo", "session", "shouting")
    assert [n["id"] for n in positions.notices_for("hal", "guest")] == [notice]
    assert [n["id"] for n in positions.notices_for("josie", "owner")] == [notice]
    assert positions.notices_for("mo", "guest") == [] and positions.notices_for("sam", "guest") == []
    positions.mark_seen(notice, "hal")
    assert positions.notices_for("hal", "guest") == []
    positions.mark_undone("VIC", "josie")
    assert positions.notices_for("josie", "owner")[0]["undone"] is True


def test_who_reads_what_in_the_log():
    entry = lambda i, action, actor, target, details="", at=0.0: {
        "log_id": i, "action": action, "actor_id": actor, "target_id": target, "details": details, "timestamp": at}
    entries = [entry(5, "REQUEST_SECURITY", "sam", "pat", "request=C-1 incident=I-1", 50000),
               entry(4, "BAN", "josie", "vic", "type=session", 40000),
               entry(3, "REQUEST_SECURITY", "wren", None, "request=C-2 incident=I-1", 20000),
               entry(2, "MUTE", "mo", "pat", "", 10000),
               entry(1, "REQUEST_HELP", "vic", None, "request=C-9", 0)]
    ids = lambda found: [e["log_id"] for e in found]
    assert ids(security_log.visible(entries, "josie", True, True)) == [5, 4, 3, 2, 1]
    assert ids(security_log.visible(entries, "pat", False, True)) == [4, 3, 2, 1]        # not the report about them
    assert ids(security_log.visible(entries, "vic", False, False)) == [1]                # only their own
    assert ids(security_log.visible(entries, "nobody", False, False)) == []
    found = {e["log_id"]: e["why"] for e in security_log.related(entries, 5)}
    assert found == {5: "this one", 3: "linked", 2: "same person"}
    assert security_log.related(entries, 99) == []


def test_changing_or_removing_a_log_entry_shows(tmp_path):
    engine = GovernanceEngine(tmp_path)
    for n in range(4):
        engine._audit("TEST", "josie", f"target-{n}", f"detail {n}")
    assert engine.verify_audit()["ok"] is True
    path = engine._db_path
    with sqlite3.connect(path) as db:
        row = db.execute("SELECT log_id FROM audit_log WHERE target_id = 'target-1'").fetchone()[0]
        db.execute("UPDATE audit_log SET actor_id = 'someone_else' WHERE log_id = ?", (row,))
    db.close()
    assert engine.verify_audit() == dict(engine.verify_audit(), ok=False, broken_at=row)
