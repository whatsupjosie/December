"""Jeremy's case memory on its own (modules/jeremy_cases.py): tries, results, odds and the ranking.

Josie, 2026-12-12: "if we get the green light, then we are done. And if we get another red light, then we go on to the
next." And: "AI with a big enough memory to look back on history and not repeat the same mistakes."
"""
from __future__ import annotations

import sqlite3

import pytest

from modules.jeremy_cases import (GREEN, PARTIAL, RED, UNKNOWN, JeremyCases, course_key, manual_course,
                                  manual_situation, situation_for_intake)
from modules.system_memory import SystemMemory

CRASH = {"sender": "jeremy_cricket", "subject": "request R-1a2b3c4d5e",
         "summary": "Asked for help; Jeremy Cricket's reading: the system itself may be failing."}


@pytest.fixture
def cases(tmp_path, monkeypatch):
    from modules import jeremy_cases
    monkeypatch.setattr(jeremy_cases, '_BUILD', 'case-memory-fixture')
    return JeremyCases(tmp_path / "system_memory.db")


def test_situations_keep_the_kind_and_drop_numbers_and_names():
    assert situation_for_intake(CRASH) == "jeremy_cricket: request (asked for help): the system itself may be failing"
    other = dict(CRASH, subject="request R-ffff0000aa")
    assert situation_for_intake(other) == situation_for_intake(CRASH)
    flood = {"sender": "jeremy_cricket", "subject": "automatic security: sign_in_flood ana@10.0.0.5"}
    assert situation_for_intake(flood) == "jeremy_cricket: automatic security: sign_in_flood"


def test_green_closes_red_keeps_it_open_and_nothing_is_lost(cases):
    case = cases.open_case("intake", "J-1", situation_for_intake(CRASH))
    assert cases.open_case("intake", "J-1", "anything")["id"] == case["id"]          # same item, same case
    cases.record_try(case["id"], "Reloaded the page", RED, "the owner's account", "josie")
    assert cases.find("intake", "J-1")["status"] == "open"
    cases.record_try(case["id"], "Restarted the host program", GREEN, "the owner's account", "josie")
    after = cases.find("intake", "J-1")
    assert after["status"] == "closed" and [t["result"] for t in after["tries"]] == [RED, GREEN]
    assert [t["n"] for t in after["tries"]] == [1, 2]
    with pytest.raises(ValueError):
        cases.record_try(case["id"], "   ", GREEN)
    with pytest.raises(ValueError):
        cases.record_try(case["id"], "x", "maybe")


def test_open_refs_reconciles_only_open_cases_for_the_source(cases):
    cases.open_case("jeeves", "job-open", "Cleanup needs a decision")
    stopped = cases.open_case("jeeves", "job-closed", "Cleanup was resolved")
    cases.close(stopped["id"])
    cases.open_case("intake", "J-open", situation_for_intake(CRASH))

    reopened = JeremyCases(cases.path)
    assert reopened.open_refs("jeeves") == ["job-open"]
    assert reopened.open_refs("intake") == ["J-open"]
    assert reopened.open_refs("missing") == []


def test_a_failed_course_is_not_offered_first_again(cases):
    situation = situation_for_intake(CRASH)
    for i in range(3):
        old = cases.open_case("intake", f"J-{i}", situation,
                              incident_source="independent-test-incident", incident_ref=f"J-{i}")
        cases.record_try(old["id"], "Restarted the host program", GREEN)
    cases.record_try(cases.open_case("intake", "J-9", situation,
                                     incident_source="independent-test-incident", incident_ref="J-9")["id"], "Reloaded the page", RED)
    now = cases.open_case("intake", "J-new", situation)
    first = cases.suggest(situation, now["id"])
    assert [c["course"] for c in first["courses"]] == ["Restarted the host program", "Reloaded the page"]
    assert first["courses"][0]["worked"] == 3 and "rough guess from 3 results" in first["said"]
    cases.record_try(now["id"], "restarted the host program.", RED)                  # same course, other wording
    second = cases.suggest(situation, now["id"])
    assert second["courses"][-1]["key"] == course_key("Restarted the host program")
    assert second["courses"][-1]["here"] == "didn't work"
    assert second["courses"][0]["course"] == "Reloaded the page"


def test_odds_start_even_and_say_how_sure(cases):
    assert JeremyCases.chance(0, 0, 0) == 0.5
    assert JeremyCases.chance(1, 0, 0) == pytest.approx(2 / 3)                        # one success is not a sure thing
    assert JeremyCases.chance(0, 0, 2) == 0.5
    assert "too few to lean on" in JeremyCases.how_sure(2)
    assert JeremyCases.how_sure(12) == "from 12 results"
    nothing = cases.suggest("something never seen")
    assert nothing["courses"] == [] and "nothing to go on" in nothing["said"]


def test_similar_matters_are_used_when_the_same_one_is_new(cases):
    cases.record_try(cases.open_case("intake", "J-1", "e_pete: twin engine health")["id"], "Restarted the twin engine", GREEN)
    found = cases.suggest("e_pete: twin engine health check")
    assert found["basis"] == "similar matters" and found["courses"][0]["course"] == "Restarted the twin engine"


def test_a_settled_result_keeps_what_it_was(cases):
    case = cases.open_case("cricket", "R-1", manual_situation("Freezing someone"))
    t = cases.record_try(case["id"], manual_course("Freezing someone"), UNKNOWN)
    red = cases.settle(t["id"], RED, "they wrote back for a person")
    assert red["result"] == RED and red["was"] == [UNKNOWN] and red["confirmed"] == "they wrote back for a person"
    again = cases.settle(t["id"], PARTIAL, "corrected")
    assert again["was"] == [UNKNOWN, RED]


def test_it_shares_jeremys_store_with_system_memory(tmp_path):
    import asyncio

    async def both():
        memory = SystemMemory(tmp_path)
        await memory.init()
        await memory.store_protocol("timeout", "First offense: five minute cooldown.")
        cases = JeremyCases(tmp_path / "system_memory.db")
        cases.record_try(cases.open_case("intake", "J-1", "x: y")["id"], "did a thing", GREEN)
        assert len(await memory.get_protocols("timeout")) == 1
        await memory.close()

    asyncio.run(both())
    db = sqlite3.connect(tmp_path / "system_memory.db")
    names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"system_memory", "cases", "case_tries"} <= names
