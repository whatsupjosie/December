"""Jeremy learns from matters alike to the one in front of him (modules/case_shape.py, modules/jeremy_cases.py).

Josie, 2026-12-12: "Higher end it can still be programmatic. It can just be programmed to basically try to operate
through metaphor, logicking its way through accurate examples, determining a best probabilistic course."
Josie, 2026-11-27: recall is "a proximity search", not "just a word search", "like a series of Venn diagrams".

Before this change a matter was "similar" when half its words were the same, and every similar case counted in full.
On the real starting library that made "Recording a take" learn from "Show me and Take me there", while E-Pete's
"emergency" and "incomplete" reports were one and the same matter. Written by Claude Opus 5.5 (AI, Anthropic),
2026-12-16.
"""
from __future__ import annotations

import sqlite3

import pytest

from modules.case_library import alex_situation, seed_library
from modules.case_shape import CLOSE_ENOUGH, Rarity, closeness, shape_of
from modules.cricket_manual import CricketManual
from modules.jeremy_cases import (GREEN, RED, JeremyCases, detail_for_intake, manual_situation, situation_for_intake)

INCOMPLETE = {"sender": "e_pete", "subject": "twin engine health",
              "summary": "The twin engine's primary runtime is incomplete; renderer diagnostics are critical. "
                         "Engine restarts so far: 2."}
EMERGENCY = {"sender": "e_pete", "subject": "twin engine health",
             "summary": "The twin engine is in an emergency or fallback condition; recovery is limited to the parts "
                        "really available. Engine restarts so far: 6."}


def cadet(name, summary):
    return {"sender": "jeremy_cricket", "subject": f"Cadet {name} could not finish an order", "summary": summary}


@pytest.fixture
def cases(tmp_path, monkeypatch):
    from modules import jeremy_cases
    monkeypatch.setattr(jeremy_cases, '_BUILD', 'analogy-fixture')
    return JeremyCases(tmp_path / "system_memory.db")


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    jc = JeremyCases(tmp_path_factory.mktemp("library") / "system_memory.db")
    assert seed_library(jc, manual=CricketManual())["ok"]
    return jc


def near_situations(jc, situation, detail=""):
    with jc._db() as db:
        return {n["situations"][0]: n["alike"].score for n in jc._near(db, situation, detail)}


# ---- the shape: her stepping stones, unknowns kept unknown ---------------------------------------------------------

def test_a_case_has_the_six_questions_and_leaves_unknowns_unknown():
    s = shape_of(situation_for_intake(EMERGENCY), detail_for_intake(EMERGENCY))
    assert s.get("who") == {"e_pete"}
    assert "engine" in s.get("where") and "emergency" in s.get("how")
    assert not s.known("when") and not s.known("why")                     # nobody said, so nothing is filled in
    how_to = shape_of(manual_situation("Recording a take"))
    assert not how_to.known("how") and not how_to.known("when")
    alex = shape_of(alex_situation(2, True, True))
    assert alex.said()["how"] == "something heavy weighing on the person"
    assert alex.said()["why"] == "what they say disagrees with the rest"


def test_only_the_programs_own_words_go_into_a_shape():
    # A Cadet's step can carry the director's typed cue note; only the error after the step is kept.
    item = cadet("Kip", "Step 2 (cue meet me after the show, Ana): camera cam_b is not there")
    assert detail_for_intake(item) == "camera cam_b is not there"
    assert "ana" not in shape_of(situation_for_intake(item), detail_for_intake(item)).to_json()
    # A request's own words stay with the request; automatic security's wording can name an account.
    assert detail_for_intake({"sender": "jeremy_cricket", "subject": "request R-1", "summary": "Asked for help; x"}) == ""
    assert detail_for_intake({"sender": "jeremy_cricket", "subject": "automatic security: sign_in_flood ana@10.0.0.5",
                              "summary": "ana@10.0.0.5 tried 40 times"}) == ""
    assert detail_for_intake(EMERGENCY).startswith("The twin engine is in an emergency")


# ---- closeness on the real starting library ------------------------------------------------------------------------

def test_how_tos_are_not_alike_just_because_both_came_to_a_cricket(library):
    near = near_situations(library, manual_situation("Recording a take"))
    assert manual_situation("Show me and Take me there") not in near          # matched in full before this change
    assert manual_situation("Importing a seated Rigify recording") not in near
    opening = near_situations(library, manual_situation("Opening the security log"))
    assert manual_situation("The security log") in opening                    # a real relative stays
    assert manual_situation("Sessions: opening and closing") not in opening   # matched in full before
    assert near_situations(library, manual_situation("something nobody wrote about")) == {}


def test_opposite_moments_for_alex_are_not_alike(library):
    near = near_situations(library, alex_situation(0, False, False))
    assert alex_situation(0, False, False) in near
    assert alex_situation(2, False, False) not in near                        # nothing weighing vs something heavy
    heavy = near_situations(library, alex_situation(2, False, True))
    assert alex_situation(2, False, False) in heavy                           # same load, someone known instead of new


def test_same_kind_different_symptom_is_near_not_the_same():
    shapes = [shape_of(situation_for_intake(i), detail_for_intake(i)) for i in (INCOMPLETE, EMERGENCY)]
    shapes += [shape_of(manual_situation(t)) for t in ("Recording a take", "The security log", "Pausing a take")]
    c = closeness(shapes[0], shapes[1], Rarity(shapes))
    assert CLOSE_ENOUGH <= c.score < 0.95 and "who" in c.same and "what" in c.same
    assert "% alike" in c.said()
    assert closeness(shapes[0], shapes[0], Rarity(shapes)).score == 1.0


def test_cadets_alike_by_what_stopped_them_not_by_name():
    kip = cadet("Kip", "Step 2 (preview cam_b): camera cam_b is not there")
    zed = cadet("Zed", "Step 3 (program cam_c): camera cam_c is not there")
    rook = cadet("Rook", "Step 1 (start): the renderer bridge is busy")
    shapes = [shape_of(situation_for_intake(i), detail_for_intake(i)) for i in (kip, zed, rook)]
    r = Rarity(shapes)
    assert closeness(shapes[1], shapes[0], r).score >= CLOSE_ENOUGH
    assert closeness(shapes[1], shapes[2], r).score < CLOSE_ENOUGH


# ---- odds: each case counts by how alike it is ---------------------------------------------------------------------

def test_a_near_matter_lends_its_course_but_is_not_leaned_on(cases, monkeypatch):
    monkeypatch.setenv("PUBCAST_BUILD", "analogy-fixture")
    from modules import jeremy_cases
    monkeypatch.setattr(jeremy_cases, "_BUILD", "analogy-fixture")
    for n in range(3):
        old = cases.open_case("intake", f"J-old{n}", situation_for_intake(INCOMPLETE), detail=detail_for_intake(INCOMPLETE),
                              incident_source="independent-test-incident", incident_ref=f"J-old{n}")
        cases.record_try(old["id"], "Restarted the twin engine", GREEN)
    now = cases.open_case("intake", "J-now", situation_for_intake(EMERGENCY), detail=detail_for_intake(EMERGENCY))
    got = cases.suggest(situation_for_intake(EMERGENCY), now["id"])
    assert got["basis"] == "similar matters"
    top = got["courses"][0]
    assert top["course"] == "Restarted the twin engine" and top["worked"] == 3 and top["on_similar"] == 3
    assert top["known_w"] < 3 and top["check"]["do"] == "ask"                 # three near results are not three here
    assert "on similar matters" in top["how_sure"] and top["alike"][0]["said"].endswith(")")
    assert "learned from e_pete: twin engine health" in top["said"]


def test_the_same_matter_outweighs_a_near_one(cases):
    for n in range(2):
        near = cases.open_case("intake", f"J-n{n}", situation_for_intake(INCOMPLETE), detail=detail_for_intake(INCOMPLETE),
                               incident_source="independent-test-incident", incident_ref=f"J-n{n}")
        cases.record_try(near["id"], "Cleared the renderer cache", GREEN)
        same = cases.open_case("intake", f"J-s{n}", situation_for_intake(EMERGENCY), detail=detail_for_intake(EMERGENCY),
                               incident_source="independent-test-incident", incident_ref=f"J-s{n}")
        cases.record_try(same["id"], "Restarted the twin engine", GREEN)
    got = cases.odds(situation_for_intake(EMERGENCY), detail=detail_for_intake(EMERGENCY))
    assert got["basis"] == "the same kind of matter and 1 similar one"
    assert [c["course"] for c in got["courses"]][:2] == ["Restarted the twin engine", "Cleared the renderer cache"]


def test_a_course_that_failed_here_is_not_rescued_by_a_near_success(cases):
    for n in range(2):
        near = cases.open_case("intake", f"J-n{n}", situation_for_intake(INCOMPLETE), detail=detail_for_intake(INCOMPLETE),
                               incident_source="independent-test-incident", incident_ref=f"J-n{n}")
        cases.record_try(near["id"], "Restarted the twin engine", GREEN)
        same = cases.open_case("intake", f"J-s{n}", situation_for_intake(EMERGENCY), detail=detail_for_intake(EMERGENCY),
                               incident_source="independent-test-incident", incident_ref=f"J-s{n}")
        cases.record_try(same["id"], "Restarted the twin engine", RED)
    one = cases.open_case("intake", "J-ok", situation_for_intake(EMERGENCY), detail=detail_for_intake(EMERGENCY),
                          incident_source="independent-test-incident", incident_ref="J-ok")
    cases.record_try(one["id"], "Switched to the fallback renderer", GREEN)
    got = cases.odds(situation_for_intake(EMERGENCY), detail=detail_for_intake(EMERGENCY))
    assert got["courses"][0]["course"] == "Switched to the fallback renderer"


def test_the_case_follows_the_newest_account_and_never_loses_it_to_a_bare_open(cases):
    c = cases.open_case("intake", "J-1", situation_for_intake(INCOMPLETE), detail=detail_for_intake(INCOMPLETE))
    cases.open_case("intake", "J-1", situation_for_intake(INCOMPLETE), detail=detail_for_intake(EMERGENCY))
    cases.open_case("intake", "J-1", situation_for_intake(INCOMPLETE))            # no account: nothing changes
    with cases._db() as db:
        kept = db.execute("SELECT detail FROM case_shapes WHERE case_id = ?", (c["id"],)).fetchone()["detail"]
    assert "emergency" in kept


def test_a_store_made_before_shapes_is_filled_in_on_opening(tmp_path):
    path = tmp_path / "system_memory.db"
    cases = JeremyCases(path)
    cases.record_try(cases.open_case("intake", "J-1", "e_pete: twin engine health")["id"], "Restarted it", GREEN)
    db = sqlite3.connect(path)
    db.execute("DROP TABLE case_shapes")                                       # as a store from December 15 would be
    db.commit()
    db.close()
    again = JeremyCases(path)
    with again._db() as db:
        assert db.execute("SELECT COUNT(*) FROM case_shapes").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM case_tries").fetchone()[0] == 1   # nothing lost
    assert again.suggest("e_pete: twin engine health")["courses"][0]["course"] == "Restarted it"


def test_alike_reads_out_why(cases):
    cases.open_case("intake", "J-1", situation_for_intake(INCOMPLETE), detail=detail_for_intake(INCOMPLETE))
    cases.open_case("intake", "J-2", manual_situation("Recording a take"))
    out = cases.alike(situation_for_intake(EMERGENCY), detail_for_intake(EMERGENCY))
    assert [o["situation"] for o in out] == ["e_pete: twin engine health"]
    assert out[0]["alike"] >= CLOSE_ENOUGH and "same who" in out[0]["said"]
