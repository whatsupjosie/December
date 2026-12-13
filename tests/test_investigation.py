"""The investigation at three reports (modules/investigation.py), on its own: no server.

The user, 2026-12-04: "if security or Jeremy Cricket has gotten 3 other reports, just like of, you know, someone also
screwing with their mics, you know, then they start looking into it, just like, is this a system error? Is this a hack
job? Is this a virus? ... this originated from a command that came from this IP address who is hosting this individual,
well, now it's linked to an account number."
"""
from __future__ import annotations

import pytest

from modules.cricket_line import CricketLine
from modules.investigation import INVESTIGATE_AT, InvestigationError, Investigations, reading, trace


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


def logged():
    lines = []
    return lines, lambda action, actor, target, details: lines.append((action, actor, target, details))


def test_three_different_people_open_it_and_one_person_three_times_does_not(tmp_path):
    lines, log = logged()
    v = Investigations(tmp_path / "v.db", log=log)
    assert INVESTIGATE_AT == 3
    assert v.consider({"incident": "I-1", "kind": "help", "room": "", "first": 5.0, "people": ["ana", "ana", "ben"]}) is None
    assert v.consider({"incident": "I-1", "kind": "help", "room": "", "first": 5.0, "people": ["ana", "ANA", "ben"]}) is None
    made = v.consider({"incident": "I-1", "kind": "help", "room": "", "first": 5.0, "people": ["ana", "ben", "cy"]})
    assert made["new"] and made["investigation"]["people"] == ["ana", "ben", "cy"]
    assert made["investigation"]["checks"] == {"system_error": "", "hack": "", "virus": ""}
    again = v.consider({"incident": "I-1", "kind": "help", "room": "", "first": 5.0, "people": ["ana", "ben", "cy", "di"]})
    assert not again["new"] and again["investigation"]["id"] == made["investigation"]["id"]
    assert again["investigation"]["people"] == ["ana", "ben", "cy", "di"]
    assert [l[0] for l in lines] == ["INVESTIGATION_OPENED", "INVESTIGATION_JOINED"]
    assert f"incident=I-1" in lines[0][3] and "ana" not in lines[0][3]               # no one's name in the line
    # kept on disk: a new start reads the same investigation
    assert Investigations(tmp_path / "v.db").get(made["investigation"]["id"])["people"] == ["ana", "ben", "cy", "di"]


def test_the_trace_groups_commands_by_account_and_address_and_leaves_paperwork_out():
    entries = [
        {"timestamp": 100, "action": "MUTE", "actor_id": "mal", "target_id": "ana", "address": "10.0.0.9"},
        {"timestamp": 110, "action": "MUTE", "actor_id": "mal", "target_id": "ben", "address": "10.0.0.9"},
        {"timestamp": 120, "action": "MIXER_MUTE", "actor_id": "mal", "target_id": "cy", "address": "10.0.0.9"},
        {"timestamp": 130, "action": "MUTE", "actor_id": "host", "target_id": "ben", "address": "10.0.0.2"},
        {"timestamp": 50, "action": "MUTE", "actor_id": "old", "target_id": "ana", "address": "10.0.0.3"},     # too early
        {"timestamp": 140, "action": "MUTE", "actor_id": "mal", "target_id": "zed", "address": "10.0.0.9"},    # not a reporter
        {"timestamp": 150, "action": "REQUEST_HELP", "actor_id": "ana", "target_id": "mal", "address": "10.0.0.4"},
        {"timestamp": 160, "action": "LOG_READ", "actor_id": "host", "target_id": "ana", "address": "10.0.0.2"},
        {"timestamp": 170, "action": "MUTE", "actor_id": "ana", "target_id": "ana", "address": "10.0.0.4"},    # oneself
        {"timestamp": 180, "action": "CASE_ROUTED", "actor_id": "jeremy_cricket", "target_id": "ana", "address": ""},
        {"timestamp": 190, "action": "INVESTIGATION_DECIDED", "actor_id": "host", "target_id": "mal", "address": "10.0.0.2"},
        {"timestamp": 200, "action": "LOGIN", "actor_id": "eve", "target_id": None, "address": "10.0.0.9"},
    ]
    found = trace(entries, ["ana", "Ben", "cy"], since=90)
    assert [(g["account"], g["address"], g["people"], g["count"]) for g in found] == [
        ("mal", "10.0.0.9", ["ana", "ben", "cy"], 3), ("host", "10.0.0.2", ["ben"], 1)]
    assert found[0]["actions"] == ["MIXER_MUTE", "MUTE"]
    said = reading(found, ["ana", "ben", "cy"])
    assert said == "Commands that reached all 3 of them came from account mal from address 10.0.0.9."
    assert " did " not in said
    assert reading([], ["ana", "ben", "cy"]).startswith("No command in the security log reached these people")


def test_the_checklist_and_the_decision(tmp_path):
    lines, log = logged()
    v = Investigations(tmp_path / "v.db", log=log)
    vid = v.consider({"incident": "I-2", "kind": "security", "room": "", "first": 5.0, "people": ["a", "b", "c"]})["investigation"]["id"]
    with pytest.raises(InvestigationError) as bad:
        v.check(vid, "sam", "malware", "yes")
    assert bad.value.status == 400
    with pytest.raises(InvestigationError):
        v.check(vid, "sam", "hack", "maybe")
    assert v.check(vid, "sam", "system_error", "no")["checks"]["system_error"] == "no"
    assert v.check(vid, "sam", "hack", "yes")["checks"] == {"system_error": "no", "hack": "yes", "virus": ""}
    with pytest.raises(InvestigationError) as bad:
        v.decide(vid, "sam", "on_purpose")                               # "now it's linked to an account number"
    assert bad.value.status == 400
    with pytest.raises(InvestigationError):
        v.decide(vid, "sam", "guilty", "mal")
    done = v.decide(vid, "sam", "on_purpose", "mal")
    assert done["status"] == "decided" and done["account"] == "mal" and done["decided_by"] == "sam"
    assert done["outcome_words"] == "Done on purpose from this account"
    with pytest.raises(InvestigationError) as late:
        v.check(vid, "sam", "virus", "yes")
    assert late.value.status == 409
    with pytest.raises(InvestigationError) as late:
        v.decide(vid, "sam", "virus", "mal")
    assert late.value.status == 409
    assert v.decide(v.consider({"incident": "I-3", "kind": "help", "room": "", "first": 1.0,
                                "people": ["a", "b", "c"]})["investigation"]["id"], "sam", "system_error", "mal")["account"] == ""
    decided = [l for l in lines if l[0] == "INVESTIGATION_DECIDED"]
    assert decided[0][1:3] == ("sam", "mal") and "outcome=on_purpose" in decided[0][3]
    assert [l[3].split()[-1] for l in lines if l[0] == "INVESTIGATION_CHECK"] == ["system_error=no", "hack=yes"]
    with pytest.raises(InvestigationError) as missing:
        v.get("V-nothere")
    assert missing.value.status == 404


def test_the_cricket_line_names_the_different_people_behind_one_problem(tmp_path):
    clock = Clock()
    line = CricketLine(tmp_path / "line.db", clock=clock)
    first = line.open("ana", "Ana", "help", "someone keeps muting my mic")["report"]["id"]
    assert line.incident_people(first) is None                          # alone: nothing linked yet
    clock.now += 10
    line.open("ben", "Ben", "help", "who is turning off my microphone?")
    clock.now += 10
    made = line.open("ana", "Ana", "help", "my mic keeps getting muted again")
    clock.now += 10
    last = line.open("cy", "Cy", "help", "somebody is muting my mic")
    assert last["grouped"] >= 3
    found = line.incident_people(last["report"]["id"])
    assert found["people"] == ["ana", "ben", "cy"] and found["kind"] == "help"
    assert found["first"] == 1_000_000.0 and made["grouped"] >= 2


def test_the_whole_log_links_an_address_to_its_accounts_and_reads_a_span_of_time(tmp_path):
    """From the security log itself (modules/governance.py): every account seen at one address, however old, and every
    entry since a time, however many there are (review, 2026-12-13)."""
    from modules import request_address
    from modules.governance import GovernanceEngine

    gov = GovernanceEngine(tmp_path)
    for actor, address in (("mal", "10.0.0.9"), ("Eve", "10.0.0.9"), ("eve", "10.0.0.9"), ("host", "10.0.0.2")):
        with request_address.using(address):
            gov._audit("LOGIN", actor, None, "")
    for n in range(2100):
        gov._audit("SIGN_IN", f"v{n % 7}", None, "")
    assert gov.accounts_at_address("10.0.0.9") == ["Eve", "mal"]
    assert gov.accounts_at_address("") == []
    since = gov.get_audit_log(1)[0]["timestamp"] - 3600
    assert len(gov.get_audit_log_since(since)) >= 2104 and gov.get_audit_log_since(since)[0]["actor_id"] == "mal"
