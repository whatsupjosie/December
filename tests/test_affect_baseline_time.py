"""Knowing a person takes time, not only messages.

Before: PersonalBaseline.maturity was turns/12, so 14 messages sent in one minute read as full familiarity (1.0)
and the engine could treat a stranger as a person it knew. Recovered from the October 3 donor
(handoffs/DECEMBER_CHAT_COMPARISON_2026-12-13.md, candidate 1); the donor's alpha (0.01) is NOT taken.

Claude Sonnet 5.5, December 16, 2026. Each test below fails on the code before this change.
"""
import json

import pytest

from modules import affect_context_engine as ace
from modules.affect_context_engine import AffectContextEngine, PersonalBaseline

DAY = 86400.0
T0 = 1_800_000_000.0
FEATS = {"msg_length": 0.5, "latency": 0.4}


def _baseline(turns, session_of, time_of):
    b = PersonalBaseline()
    for i in range(turns):
        b.update(FEATS, observed_at=time_of(i), session_id=session_of(i))
    return b


def test_fourteen_messages_in_one_minute_are_not_a_known_person():
    b = _baseline(14, lambda i: "s1", lambda i: T0 + 4 * i)
    assert b.n == 14
    assert b.maturity < 0.30, "turns alone may be at most a quarter of knowing someone"


def test_neither_time_alone_nor_sessions_alone_is_enough():
    one_session_a_week = _baseline(14, lambda i: "s1", lambda i: T0 + i * (8 * DAY / 13))
    three_sessions_one_hour = _baseline(14, lambda i: f"s{i % 3}", lambda i: T0 + i * 250)
    assert one_session_a_week.maturity < 0.70
    assert three_sessions_one_hour.maturity < ace.MIN_MATURITY_FOR_CARE


def test_enough_turns_sessions_and_days_is_full_familiarity():
    b = _baseline(14, lambda i: f"s{i % 3}", lambda i: T0 + i * (8 * DAY / 13))
    assert b.maturity == pytest.approx(1.0)


def test_the_real_engine_reports_a_burst_as_doubt_about_the_baseline():
    e = AffectContextEngine()
    for i in range(14):
        r = e.evaluate("I am doing okay today, thanks for asking", "u1", "s1", ts=T0 + 4 * i)
    assert r["meta"]["baseline_maturity"] < 0.30
    assert r["meta"]["doubt_attaches_to"] == "baseline"

    e2 = AffectContextEngine()
    for i in range(14):
        r2 = e2.evaluate("I am doing okay today, thanks for asking", "u1", f"s{i % 3}", ts=T0 + i * (8 * DAY / 13))
    assert r2["meta"]["baseline_maturity"] > 0.99


def test_a_stranger_in_one_sitting_is_never_called_struggling_by_this_engine():
    """MIN_MATURITY_FOR_CARE: you must KNOW someone before calling them struggling."""
    e = AffectContextEngine()
    texts = ["i cant do this anymore everything is falling apart",
             "i dont know what to do. i'm so tired. nothing works"] * 7
    for i, t in enumerate(texts):
        r = e.evaluate(t, "stranger", "s1", ts=T0 + 5 * i)
    assert r["meta"]["baseline_maturity"] < ace.MIN_MATURITY_FOR_CARE
    assert r["reading"]["state"] in ("observing", "steady", "flow")


def test_time_evidence_survives_a_restart_through_json():
    e = AffectContextEngine()
    for i in range(14):
        e.evaluate("fine thanks", "u1", f"s{i % 3}", ts=T0 + i * (8 * DAY / 13))
    saved = json.loads(json.dumps(e.export_baseline("u1")))          # what MemoryCore stores
    e2 = AffectContextEngine()
    e2.import_baseline("u1", saved)
    assert e2._baselines["u1"].maturity == pytest.approx(1.0)
    assert e2._baselines["u1"].session_ids == {"s0", "s1", "s2"}


def test_a_baseline_saved_before_time_was_tracked_keeps_the_maturity_it_had():
    """No cliff for people already known: their history cannot be dated, so it is not discounted."""
    old_save = {"alpha": 0.05, "mean": {"msg_length": 0.5}, "var": {"msg_length": 0.01}, "n": 40}
    e = AffectContextEngine()
    e.import_baseline("josie", old_save)
    assert e._baselines["josie"].maturity == 1.0
    e.evaluate("hello again", "josie", "s9", ts=T0)                   # new turns do not drop it
    assert e._baselines["josie"].maturity == 1.0
    again = AffectContextEngine()
    again.import_baseline("josie", json.loads(json.dumps(e.export_baseline("josie"))))
    assert again._baselines["josie"].maturity == 1.0, "the legacy flag must survive a second save"


def test_an_empty_or_new_baseline_is_timed_from_the_start():
    assert PersonalBaseline.from_dict({}).time_tracked is True
    assert PersonalBaseline.from_dict({"n": 0}).time_tracked is True


def test_junk_in_a_saved_baseline_cannot_break_it():
    b = PersonalBaseline.from_dict({"n": 3, "mean": {"x": 1.0}, "var": {"x": 0.0}, "first_seen_at": "banana",
                                    "last_seen_at": float("nan"), "session_ids": None, "recent_mean": None,
                                    "recent_alpha": "fast", "time_tracked": True})
    assert b.first_seen_at is None and b.last_seen_at is None and b.session_ids == set()
    assert 0.0 <= b.maturity <= 1.0
    b.update({"x": 2.0}, observed_at="not a time", session_id="")
    b.update({"x": 2.0}, observed_at=float("inf"), session_id=None)
    assert b.first_seen_at is None


def test_the_stored_session_list_is_bounded():
    b = PersonalBaseline()
    for i in range(500):
        b.update(FEATS, observed_at=T0 + i, session_id=f"s{i}")
    assert len(b.session_ids) == 16 and len(b.to_dict()["session_ids"]) == 16
    assert b.maturity <= 1.0


def test_the_fast_recent_average_moves_before_the_slow_norm_does():
    b = PersonalBaseline()
    for i in range(60):
        b.update({"msg_length": 0.2 + 0.01 * (i % 3)}, observed_at=T0 + i, session_id="s")
    for i in range(6):
        b.update({"msg_length": 0.9}, observed_at=T0 + 100 + i, session_id="s")
    assert b.recent_trajectory_z()["msg_length"] > 1.0
    assert b.mean["msg_length"] < 0.5, "six turns must not become their normal"


def test_the_engine_result_carries_the_recent_trajectory():
    e = AffectContextEngine()
    r = None
    for i in range(5):
        r = e.evaluate("just checking in", "u1", "s1", ts=T0 + i)
    assert "recent_trajectory_z" in r["affect"]
