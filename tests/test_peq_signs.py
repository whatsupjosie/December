"""Signs and the follow-up loop. Owner's design, 2026-12-01: PEQ reads the whole line, labels what it shows against the
person's own usual, puts what is unclear forward as a question, and lets later chat answer it."""
from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "modules") not in sys.path:
    sys.path.append(str(ROOT / "modules"))

from cre_eq.models import Baseline, ObservationPacket  # noqa: E402
from modules.peq_observer import PEQObserver  # noqa: E402
from peq.models import EvidenceDomain  # noqa: E402
from peq.signs import STATES, detect_signs, resolve_followup, valence_of  # noqa: E402
from peq.state import PEQStateEngine  # noqa: E402
from peq.system import PEQSystem  # noqa: E402

from tests.test_peq_observer import FakeBroker, _observer, _room, _scan  # noqa: E402

CALM = Baseline(capitalization_ratio=0.02, punctuation_intensity=0.0, avg_message_words=14.0)


def _lead(text, baseline=None, recent=()):
    packet = ObservationPacket(subject_id="t", is_primary_user=True, text=text, recent_text=list(recent), baseline=baseline)
    return PEQSystem().assess(packet, stakes=0.5).state.leading_state


def _ids(text, **kw):
    return [s.sign_id for s in detect_signs(text, **kw)]


def test_the_state_list_matches_peqs_own():
    assert tuple(STATES) == tuple(PEQStateEngine.STATES)


@pytest.mark.parametrize("text,expected", [
    ("OH MY GOD it worked!!!", "excitement"),          # was read as neutral before signs
    ("keep grinning at my screen", "excitement"),       # was neutral
    ("ugh. fine. whatever", "frustration"),             # was neutral at 76% because "fine" is a neutral word
    ("oh great, another error", "frustration"),         # sarcasm, was read as excitement without a usual
    ("WHY WON'T THIS WORK", "frustration"),
    ("i'm so tired of this, nothing works", "fatigue"),
    ("what if it breaks again and I lose it all", "anxiety"),
])
def test_whole_lines_that_used_to_read_wrong_now_read_right(text, expected):
    assert _lead(text) == expected
    assert _lead(text, CALM) == expected


def test_a_plain_word_is_never_a_sign():
    for text in ("can", "can I do this?", "I can do it", "can you help me", "the", "hello"):
        assert _ids(text) == [], text


def test_cant_believe_has_no_direction_of_its_own():
    assert "blocked_goal_language" in _ids("I can't believe it's broken again")
    assert "good_outcome_language" not in _ids("I can't believe it's broken again")
    assert "good_outcome_language" in _ids("I can't believe it worked")
    assert _ids("no way") == ["disbelief"]


def test_negation_flips_a_cue_but_only_right_next_to_it():
    assert "good_outcome_language" not in _ids("not happy about this")
    assert "blocked_goal_language" in _ids("it's not working")
    assert "good_outcome_language" in _ids("I did not expect it, but it worked")


def test_signs_describe_what_was_seen_and_carry_no_chat_text():
    text = "OH MY GOD my secret password hunter2 worked!!!"
    for sign in detect_signs(text, baseline=CALM):
        note = json.dumps(sign.to_note())
        assert "hunter2" not in note and "secret" not in note.casefold()


def test_a_sign_is_filed_against_their_usual_only_when_it_was_measured_against_one():
    def domains(baseline):
        packet = ObservationPacket(subject_id="t", is_primary_user=True, text="WHAT IS HAPPENING!!!", baseline=baseline)
        contributions = PEQStateEngine()._build_contributions(packet, PEQStateEngine()._derive_truth_assessment(packet))
        return {c.domain for c in contributions if c.source_id.startswith("sign:")}

    assert EvidenceDomain.INDIVIDUAL_BASELINE in domains(CALM)
    assert EvidenceDomain.INDIVIDUAL_BASELINE not in domains(None)


def test_someone_whose_usual_is_loud_is_not_flagged_for_being_loud():
    loud_usual = Baseline(capitalization_ratio=0.92, punctuation_intensity=0.4, avg_message_words=10.0)
    assert "high_activation" not in [s.sign_id for s in detect_signs("THIS IS FINE", baseline=loud_usual)]
    assert "high_activation" in [s.sign_id for s in detect_signs("THIS IS FINE", baseline=CALM)]


def test_trend_signs_come_from_the_last_several_lines_not_from_words():
    history = ["I started on the layout today and got the header done.", "Then I moved the footer links around a bit.",
               "It looks cleaner now, I think.", "Next I'll try the color pass tomorrow.",
               "Honestly it's coming together nicely."]
    assert "lines_shrinking" in _ids("ok", recent_text=history)
    assert "repeating_themselves" in _ids("it's coming together nicely honestly", recent_text=history)
    assert _ids("This is a perfectly ordinary and fairly long sentence about the project.", recent_text=history) == []
    rush = _ids("no", recent_text=["a", "b", "c"], context={"recent_times": [100, 104, 108], "observed_at": 112})
    assert "rush_of_short_lines" in rush
    slow = _ids("no", recent_text=["a", "b", "c"], context={"recent_times": [100, 160, 220], "observed_at": 280})
    assert "rush_of_short_lines" not in slow


def test_unfinished_lines_and_dropped_emoji_are_only_seen_against_their_own_earlier_lines():
    tidy = ["Done with the header.", "Moved the footer links.", "Looks cleaner now.", "Color pass tomorrow.", "Coming together."]
    assert "stopped_finishing_lines" in _ids("going fine", recent_text=tidy + ["going well", "all good"])
    assert "stopped_finishing_lines" not in _ids("going fine", recent_text=["going well", "all good", "sure", "yep", "ok"])
    happy = ["nice \U0001F600", "yes \U0001F44D", "great \U0001F389", "ok", "cool \U0001F600"]
    assert "emoji_dropped" in _ids("fine", recent_text=happy + ["ok", "sure"])


def test_valence_and_answers_to_open_questions():
    assert valence_of("it finally worked, so happy") == "positive"
    assert valence_of("ugh it's broken again") == "negative"
    assert valence_of("the meeting is at three") == "none"
    good = resolve_followup("valence_next", text="yes it worked!", words_now=3, words_at_open=3, usual_words=10)
    bad = resolve_followup("valence_next", text="ugh broken again", words_now=3, words_at_open=3, usual_words=10)
    assert good["supports"] == ["excitement"] and bad["weakens"] == ["excitement"]
    assert resolve_followup("valence_next", text="the meeting is at three", words_now=5, words_at_open=3, usual_words=10) is None
    back = resolve_followup("length_returns", text="x " * 12, words_now=12, words_at_open=1, usual_words=14)
    stayed = resolve_followup("length_returns", text="no", words_now=1, words_at_open=1, usual_words=14)
    assert back["result"] == "returned" and stayed["result"] == "sustained"
    assert resolve_followup("clarified", text="jk lol", words_now=2, words_at_open=3, usual_words=10)["result"] == "playful"


def test_an_open_question_is_answered_by_the_persons_next_lines_and_rerun_by_peq(tmp_path):
    broker = FakeBroker()
    obs = _observer(tmp_path, broker)
    obs._prime()
    log = tmp_path / "logs" / "lobby.jsonl"
    usual = ["I was thinking we could rework the intro slides before the meeting tomorrow",
             "Sure, I can send the updated draft over to you in a little bit this afternoon",
             "That sounds right to me, let me check the numbers once more and get back to you"]
    t = 1000.0
    for line in usual * 2:
        _room(log, "josie", line, t)
        t += 60
    _room(log, "josie", "whatever hunter2", t)                        # a closing-off line after a run of long ones
    t += 60
    assert _scan(obs) == 7
    # PEQ put the question forward and is watching for the answer
    person = obs._person("josie")
    assert [q["check"] for q in person.open_questions] == ["length_returns"]
    notes = obs.notes("josie", 5)
    assert notes[-1]["signs"] and notes[-1]["opened"][0]["check"] == "length_returns"
    assert "hunter2" not in json.dumps(notes[-1])                     # notes hold what was seen, not what was said
    # the next line is back to their usual: that answers the question, and PEQ is told
    _room(log, "josie", "Okay, I looked at the numbers and they match what we agreed on yesterday afternoon", t)
    _scan(obs)
    answered = broker.seen[-1]
    assert [x["result"] for x in answered.tests] == ["returned"]
    assert "weakens" in answered.tests[0] and "fatigue" in answered.tests[0]["weakens"]
    assert obs._person("josie").open_questions == []
    assert obs.notes("josie", 1)[-1]["resolved"][0]["result"] == "returned"


def test_a_question_nobody_answers_is_closed_not_kept_forever(tmp_path):
    broker = FakeBroker()
    obs = _observer(tmp_path, broker)
    obs._prime()
    log = tmp_path / "logs" / "lobby.jsonl"
    for i in range(4):
        _room(log, "sam", "we could rework the intro slides before the meeting tomorrow morning ok", 100.0 + i)
    _room(log, "sam", "WHAT IS GOING ON!!!", 200.0)                   # energy with no direction: question opens
    _scan(obs)
    assert "valence_next" in [q["check"] for q in obs._person("sam").open_questions]
    for i, line in enumerate(("the meeting is at three", "bring the printed copies please", "room two on the second floor")):
        _room(log, "sam", line, 300.0 + i)                                # three different lines that lean neither way
        _scan(obs)
    assert "valence_next" not in [q["check"] for q in obs._person("sam").open_questions]
    assert any(row.get("expired") for row in obs.notes("sam", 10))


def test_open_questions_survive_a_restart(tmp_path):
    first = _observer(tmp_path, FakeBroker())
    first._prime()
    log = tmp_path / "logs" / "lobby.jsonl"
    for i in range(4):
        _room(log, "ann", "we could rework the intro slides before the meeting tomorrow morning ok", 100.0 + i)
    _room(log, "ann", "whatever", 200.0)
    _scan(first)
    assert first._person("ann").open_questions
    second = _observer(tmp_path, FakeBroker())
    second._prime()
    assert [q["check"] for q in second._person("ann").open_questions] == ["length_returns"]


def test_the_broker_hands_peq_the_answers_as_tests_and_drops_malformed_ones():
    from modules.peq_broker import PEQBroker
    pairs = PEQBroker._tests_from([
        {"test_id": "a", "result": "returned", "observation": "back to usual", "supports": [], "weakens": ["fatigue"], "materiality": 0.5},
        {"test_id": "b", "supports": ["not_a_state"], "weakens": [], "materiality": 0.5},
        {"supports": ["excitement"]},
        {"test_id": "c", "supports": ["excitement"], "weakens": [], "materiality": float("nan")},
        "garbage",
    ])
    assert [spec.test_id for spec, _ in pairs] == ["a"]
    assert pairs[0][1].weakens == ["fatigue"]


def test_an_answered_question_moves_the_reading():
    packet = ObservationPacket(subject_id="t", is_primary_user=True, text="WHAT IS GOING ON!!!", baseline=CALM)
    peq = PEQSystem()
    from modules.peq_broker import PEQBroker
    before = peq.assess(packet, stakes=0.5).state.posterior_distribution
    after = peq.assess(packet, stakes=0.5, extra_tests=PEQBroker._tests_from(
        [{"test_id": "fu_x", "result": "good_news", "observation": "next line leaned good", "supports": ["excitement"],
          "weakens": ["frustration", "anger"], "materiality": 0.9}])).state.posterior_distribution
    assert after["excitement"] > before["excitement"]
    assert after["frustration"] < before["frustration"]
