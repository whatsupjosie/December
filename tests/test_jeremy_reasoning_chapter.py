"""The reasoning chapter (START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md, sections 9.3 and 9.4), piece by piece:
verify-or-ask with Pub Manager's safety gate on tries, each person's own case record, trails of association, the one
question chooser and the starting library. The running program is driven in tests/test_jeremy_reasoning_live.py.
Written by Claude Opus 5.5 (AI, Anthropic), 2026-12-15."""
from __future__ import annotations

import pytest

from modules import jeremy_cases as jc
from modules.case_library import alex_move, alex_situation, from_testkit, seed_library
from modules.cricket_manual import CricketManual
from modules.jeremy_cases import GREEN, PARTIAL, RED, UNKNOWN, JeremyCases, NotYet, Refused, gate, manual_situation
from modules.question_chooser import Possibility, Question, breaks_a_rule, choose, match_answer


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        self.now += 10.0
        return self.now


@pytest.fixture
def cases(tmp_path):
    return JeremyCases(tmp_path / "system_memory.db", clock=Clock())


# ---- verify-or-ask: the safety gate ------------------------------------------------------------------------------

def test_the_gate_follows_pub_managers_classes():
    assert gate("kick_user", "josie")["may"] and not gate("kick_user", "system:pub_manager")["may"]       # D
    assert not gate("select_recovery_path", "system:x")["may"]                                         # C
    assert gate("select_recovery_path", "system:x", {"approved": True})["may"]
    assert not gate("mute_user", "system:x")["may"] and gate("mute_user", "system:x", {"approved": True})["may"]  # B
    assert gate("invite", "system:jeremy")["may"] and gate("manual_entry", "system:cricket")["may"]    # Jeremy's own
    assert not gate("something nobody described", "system:x")["may"]                                  # unknown
    assert gate("something nobody described", "josie")["may"]
    assert "class D" in gate("ban_user", "system:x")["why"]                                           # it says why


def test_an_automatic_try_the_gate_refuses_is_never_recorded(cases):
    case = cases.open_case("intake", "J-1", "studio crashed")
    with pytest.raises(Refused):
        cases.record_try(case["id"], "kicked them", RED, actor="system:pub_manager", action="kick_user")
    assert cases.find("intake", "J-1")["tries"] == []


def test_one_try_at_a_time_and_a_failed_try_is_undone_first(cases):
    case = cases.open_case("intake", "J-2", "someone is disrupting the room")
    first = cases.record_try(case["id"], "muted them", RED, by="josie", action="mute_user")
    assert first["undo"] == "unmute_user" and first["action"] == "mute_user" and first["build"]
    with pytest.raises(NotYet) as said:
        cases.record_try(case["id"], "froze them", RED, by="josie", action="freeze_actor")
    assert "unmute_user" in str(said.value)
    cases.undone(first["id"], "josie", "unmuted them")
    second = cases.record_try(case["id"], "asked them to stop", UNKNOWN, by="josie")
    with pytest.raises(NotYet):                                          # its result is not known yet
        cases.record_try(case["id"], "anything", GREEN, by="josie")
    cases.settle(second["id"], PARTIAL, "they calmed down a little")
    cases.record_try(case["id"], "talked to them in private", GREEN, by="josie")
    assert cases.find("intake", "J-2")["status"] == "closed"


def test_check_says_lean_ask_or_check_first(cases, monkeypatch):
    monkeypatch.setattr(jc, "_BUILD", "test-build")
    s = "the stream stopped"
    for i, result in enumerate((GREEN, GREEN, GREEN)):
        c = cases.open_case("intake", f"S-{i}", s, incident_source="independent-test-incident", incident_ref=f"S-{i}")
        cases.record_try(c["id"], "restarted the encoder", result, by="josie")
    course = [c for c in cases.odds(s)["courses"]][0]
    assert cases.check(course)["do"] == "lean on it"
    fewer = dict(course, known=2, worked=2)
    assert cases.check(fewer)["do"] == "ask"
    other_build = dict(course, worked_on=["someotherbuild"])
    assert cases.check(other_build)["do"] == "check first"                # worked, but only on another build
    stale = dict(course, last_known=cases.clock() - 400 * 86400)
    assert cases.check(stale)["do"] == "check first"


def test_with_nothing_fresh_left_investigation_preserves_everything_tried(cases):
    c = cases.open_case("intake", "P-1", "the lights went out")
    cases.record_try(c["id"], "flipped the breaker", RED, by="josie")
    out = cases.suggest("the lights went out", c["id"])
    assert out["next"]["do"] == "investigate" and out["next"]["investigation"]["tried"][0]["course"] == "flipped the breaker"
    assert out["pass_up"] is None
    assert out["next"]["investigation"]["execution_authorized"] is False
    assert "Continue investigation" in out["said"]


def test_a_close_call_asks_one_question_and_a_critical_matter_is_not_held_up(cases):
    s = "audio drops out"
    for i, (course, result) in enumerate((("swapped the cable", GREEN), ("rebooted the mixer", GREEN))):
        c = cases.open_case("intake", f"A-{i}", s)
        cases.record_try(c["id"], course, result, by="josie")
    asked = cases.suggest(s, urgency="medium")["next"]
    assert asked["do"] == "ask" and asked["question"].endswith("?")
    critical = cases.suggest(s, urgency="critical")["next"]
    assert critical["do"] == "try" and "critical" in critical["said"]


# ---- trails of association -------------------------------------------------------------------------------------

def test_a_trail_follows_what_led_to_what(cases):
    first = cases.open_case("cricket", "R-1", "how-to answered from the manual: Live voice in a room")
    cases.record_try(first["id"], "the manual's entry “Live voice in a room”", RED, by="cricket")
    later = cases.open_case("intake", "J-9", "a person's sound is not heard", led_from=first["id"])
    found = cases.trail("a person's sound is not heard", later["id"])
    assert any(step["situation"].startswith("how-to answered") and step["why"].startswith("what led to it")
               for step in found), found
    assert all(step["why"] for step in found)


# ---- each person's own case record ---------------------------------------------------------------------------

def test_each_persons_own_record_lives_in_a_vessel(tmp_path):
    from modules.person_cases import PersonCases
    from modules.pubpartner_vessel.memory import EvidenceMemory
    from modules.pubpartner_vessel.store import VesselStore
    store = VesselStore.create(tmp_path / "jeremy.pubpartner", display_name="Jeremy", vessel_id="jeremy-test")
    book = PersonCases(EvidenceMemory(store))
    s, course = manual_situation("Freezing someone"), "the manual's entry “Freezing someone”"
    book.tried("sam", s, course, "R-1")
    book.result("sam", s, course, RED, "R-1", "wrote back")
    book.result("tia", s, course, GREEN, "R-2", "closed it")
    book.result("tia", s, course, GREEN, "R-3", "closed it")
    assert jc.course_key(course) in book.failed_for("sam")
    assert book.failed_for("tia") == set() or jc.course_key(course) not in book.failed_for("tia")
    tia = book.for_person("tia", s)[0]
    assert tia["status"] == "corroborated" and "two or more separate occasions" in tia["band"]
    assert book.for_person("sam", s)[0]["band"].startswith("did not help them")


def test_the_manual_skips_an_entry_and_reports_a_tie():
    manual = CricketManual()
    if not manual.available:
        pytest.skip("no user manual in this copy")
    plain = manual.find("How do I freeze someone?")
    assert plain.piece.title == "Freezing someone"
    other = manual.find("How do I freeze someone?", skip=lambda t: t == "Freezing someone")
    assert other is None or other.piece.title != "Freezing someone"
    found, tie = manual.find_or_tie("How do I open the log?")
    assert found is None and tie is not None and len(set(tie.titles)) == 2


# ---- the one question chooser ------------------------------------------------------------------------------------

def test_the_chooser_asks_only_on_a_close_call_and_never_breaks_a_law():
    assert not choose([Possibility("a", 0.9), Possibility("b", 0.1)])["ask"]
    assert not choose([Possibility("a", 0.5), Possibility("b", 0.5)], said="haha jk")["ask"]   # a joke is a joke
    out = choose([Possibility("a", 0.5), Possibility("b", 0.45)],
                 [Question("You seem upset, is it a or b?", {"a": ["a"], "b": ["b"]})])
    assert out["ask"] and out["refused"] and "seem" not in out["question"]
    assert breaks_a_rule("You must be feeling awful.")
    assert breaks_a_rule("Are you safe?")
    assert not breaks_a_rule("How are you feeling about the show?")                          # asking is fine
    assert match_answer("the second one", ["X", "Y"]) == "Y"
    assert match_answer("the security log please", ["The Positions and security log page", "The security log"]) \
        in ("The security log", None)


# ---- the starting library ---------------------------------------------------------------------------------------

def test_the_library_is_seeded_once_and_counts_apart_from_results(cases):
    first = seed_library(cases, manual=CricketManual())
    assert first["from"]["the test kit"] > 0 and first["added"] > 0
    again = seed_library(cases, manual=CricketManual())
    assert again["added"] == 0 and again["already_there"] == first["added"]
    counts = cases.counts()
    assert counts["cases"] == {} and counts["tries"] == {}                        # never counted as results seen
    assert counts["library"]["the test kit"] == first["from"]["the test kit"]
    assert cases.recent() == []


def test_the_test_kits_held_out_cases_are_never_seeded():
    from tools.alex_eq_testkit.cases_held import HELD
    seeded = {r["ref"] for r in from_testkit()}
    assert seeded and not any(f"testkit:{c['id']}" in seeded for c in HELD)


def test_a_library_entry_is_a_first_guess_not_a_result(cases):
    seed_library(cases, manual=CricketManual())
    manual = cases.suggest(manual_situation("Freezing someone"))
    if manual["courses"]:
        top = manual["courses"][0]
        assert top["known"] == 0 and "starting library" in top["said"] and manual["next"]["do"] == "try"
    alex = cases.suggest(alex_situation(2, False, True))
    assert alex["courses"] == [] and alex["not_offered"]                          # Alex's moves: not harmless here
    assert any(c["course"] == alex_move("acknowledge") for c in alex["not_offered"])


def test_jeremys_protocols_are_read_from_system_memory_and_listed_not_offered(tmp_path):
    import asyncio
    from modules.system_memory import SystemMemory
    memory = SystemMemory(tmp_path)                                        # Jeremy's own store, as main.py opens it
    asyncio.run(memory.init())
    memory._sync_insert("protocol", "stream stopped", "Restart the encoder from the director's desk.", 7, "[]", 1.0,
                        None, None)
    cases = JeremyCases(tmp_path / "system_memory.db", clock=Clock())      # the same store
    out = seed_library(cases, manual=None)
    assert out["from"]["Jeremy's protocols"] == 1
    listed = cases.suggest("protocol: stream stopped")
    assert listed["courses"] == [] and listed["not_offered"][0]["course"].startswith("Restart the encoder")


def test_intake_summary_keeps_jeremys_name():
    """For Jeremy used to show "Asked for jeremy": the whole line was lowercased after its first letter."""
    from modules.cricket_line import intake_summary
    assert intake_summary("jeremy", "it is about the characters").startswith("Asked for Jeremy; ")
    assert intake_summary("help", "the system itself may be failing") == \
        "Asked for help; Jeremy Cricket's reading: the system itself may be failing."



def test_unknown_build_requires_applicability_check(cases, monkeypatch):
    monkeypatch.setattr(jc, "_BUILD", "unknown")
    for i in range(3):
        c = cases.open_case("intake", f"unknown-{i}", "encoder stopped")
        cases.record_try(c["id"], "restart encoder", GREEN, by="josie")
    assert cases.check(cases.odds("encoder stopped")["courses"][0])["do"] == "check first"


@pytest.mark.parametrize("result", [RED, PARTIAL, UNKNOWN])
def test_pending_attempt_blocks_new_course(cases, result):
    c = cases.open_case("intake", "pending", "audio loop")
    cases.record_try(c["id"], "muted guest", result, by="josie", action="mute_user")
    out = cases.suggest("audio loop", c["id"])
    assert out["next"]["do"] == "await outcome"
    assert out["pass_up"] is None


def test_corrected_earlier_attempt_blocks_later_attempt(cases):
    c = cases.open_case('intake', 'corrected', 'audio loop')
    first = cases.record_try(c['id'], 'muted guest', RED, by='josie', action='mute_user')
    cases.undone(first['id'], 'josie')
    cases.record_try(c['id'], 'checked cable', RED, by='josie')
    cases.settle(first['id'], UNKNOWN, 'earlier evidence disputed')
    assert cases.suggest('audio loop', c['id'])['next']['pending'][0]['id'] == first['id']
    with pytest.raises(NotYet):
        cases.record_try(c['id'], 'another course', RED, by='josie')


@pytest.mark.parametrize('situation,urgency,expected', [
    ('alex: language concern', 'medium', 'Alex'),
    ('e_pete: encoder stopped', 'medium', 'E-Pete'),
    ('pub_manager: production conflict', 'medium', 'Pub Manager'),
    ('jeremy_cricket: request', 'medium', None),
    ('jeremy_cricket: crash', 'critical', 'E-Pete'),
])
def test_investigation_routing_preserves_referral(cases, situation, urgency, expected):
    out = cases.suggest(situation, urgency=urgency, up_to='designated authority')['next']
    assert out['do'] == 'investigate'
    assert out['investigation']['consult'] == expected
    assert out['investigation']['escalation_destination'] == 'designated authority'
    assert not out['investigation']['execution_authorized']
