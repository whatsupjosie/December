"""Starter selection uses qualified observed outcomes from the real evidence store.

Real memory banks, starter generation, and temporary SQLite stores; no model or
bot action is needed for this decision path. ChatGPT (OpenAI), 2026-12-17.
"""
from __future__ import annotations

import time

import pytest

from modules import jeremy_cases as jc
from modules.room_conductor import RoomConductor
from modules.universal_memory_system import MemoryEntry, UniversalMemorySystem


SITUATION = "conversation starter offer to nova"
COURSE = "offer a project check-in starter"


class Clock:
    def __init__(self):
        self.now = time.time()

    def __call__(self):
        return self.now


@pytest.fixture
def conductor(tmp_path, monkeypatch):
    monkeypatch.setattr(jc, "_BUILD", "starter-a")
    memory = UniversalMemorySystem(data_dir=tmp_path / "memory")
    memory.get_or_create_bank("nova").add(MemoryEntry(
        content="finish the set build", importance=0.9, tags=["project", "studio"],
    ))
    result = RoomConductor(memory_system=memory, bot_manager=None, hub=None)
    result.set_case_memory(jc.JeremyCases(tmp_path / "cases.db", clock=Clock()))
    return result


def starter(conductor):
    return conductor.generate_conversation_starter("nova", "studio")


def record(conductor, ref, results):
    case = conductor._cases.open_case("conductor-test", ref, SITUATION,
                                      incident_source="independent-test-turn", incident_ref=ref)
    for result in results:
        conductor._cases.record_try(case["id"], COURSE, result, "test observation", "test-observer")


def seed(conductor, count=30):
    conductor._cases.seed_many([
        {"ref": f"example-{n}", "situation": SITUATION, "course": COURSE,
         "source": "synthetic conductor examples", "result": jc.GREEN}
        for n in range(count)
    ])


@pytest.mark.parametrize("recorded", [[jc.GREEN], [jc.RED, jc.PARTIAL, jc.GREEN], [jc.UNKNOWN]])
def test_one_cases_positive_or_unknown_attempts_keep_normal_priority(conductor, recorded):
    baseline = starter(conductor).priority
    record(conductor, "one-incident", recorded)
    assert starter(conductor).priority == baseline


def test_duplicate_success_is_refused_after_case_closure(conductor):
    baseline = starter(conductor).priority
    record(conductor, "one-incident", [jc.GREEN])
    for _ in range(5):
        with pytest.raises(jc.NotYet, match="already closed"):
            record(conductor, "one-incident", [jc.GREEN])
    assert starter(conductor).priority == baseline


def test_two_distinct_successes_still_keep_normal_priority(conductor):
    baseline = starter(conductor).priority
    for n in range(2):
        record(conductor, str(n), [jc.GREEN])
    assert starter(conductor).priority == baseline


def test_library_examples_cannot_raise_priority_or_change_the_selected_memory(conductor):
    baseline = starter(conductor).priority
    seed(conductor)
    assert starter(conductor).priority == baseline
    conductor.memory._banks["nova"].add(MemoryEntry(
        content="the lighting rig was failing", importance=0.9, tags=["problem", "studio"],
    ))
    picked = starter(conductor)
    assert picked.memory_text == "the lighting rig was failing"
    assert picked.priority == pytest.approx(0.783)


def test_qualified_success_uses_current_observed_estimate_despite_library_prior(conductor):
    baseline = starter(conductor).priority
    for n in range(3):
        record(conductor, str(n), [jc.GREEN])
    seed(conductor)
    picked = starter(conductor)
    assert picked.priority == pytest.approx(round(baseline * 1.3, 4))
    assert "current build" in picked.reason


def test_current_adverse_outcomes_lower_priority_even_with_a_favorable_library(conductor):
    baseline = starter(conductor).priority
    record(conductor, "declined", [jc.RED])
    seed(conductor)
    picked = starter(conductor)
    assert picked.priority == pytest.approx(round(baseline * (0.5 + 0.333), 4))
    assert picked.priority < baseline


@pytest.mark.parametrize("outcome", [jc.GREEN, jc.RED])
def test_stale_outcomes_keep_normal_priority(conductor, outcome):
    baseline = starter(conductor).priority
    for n in range(3):
        record(conductor, str(n), [outcome])
    conductor._cases.clock.now += (jc.STALE_DAYS + 1) * 86400
    assert starter(conductor).priority == baseline


@pytest.mark.parametrize("outcome", [jc.GREEN, jc.RED])
def test_other_build_outcomes_keep_normal_priority(conductor, monkeypatch, outcome):
    baseline = starter(conductor).priority
    monkeypatch.setattr(jc, "_BUILD", "previous")
    for n in range(3):
        record(conductor, str(n), [outcome])
    monkeypatch.setattr(jc, "_BUILD", "starter-a")
    assert starter(conductor).priority == baseline


@pytest.mark.parametrize("outcome", [jc.GREEN, jc.RED])
def test_unknown_build_outcomes_keep_normal_priority(conductor, monkeypatch, outcome):
    baseline = starter(conductor).priority
    monkeypatch.setattr(jc, "_BUILD", "unknown")
    for n in range(3):
        record(conductor, str(n), [outcome])
    assert starter(conductor).priority == baseline


def test_recent_other_build_outcome_cannot_refresh_a_stale_negative_record(conductor, monkeypatch):
    baseline = starter(conductor).priority
    record(conductor, "old-decline", [jc.RED])
    conductor._cases.clock.now += (jc.STALE_DAYS + 1) * 86400
    monkeypatch.setattr(jc, "_BUILD", "other-build")
    record(conductor, "recent-other-result", [jc.RED])
    monkeypatch.setattr(jc, "_BUILD", "starter-a")
    assert starter(conductor).priority == baseline


def test_recent_failure_reduces_priority_despite_stale_success(conductor):
    baseline = starter(conductor).priority
    for n in range(3):
        record(conductor, str(n), [jc.GREEN])
    conductor._cases.clock.now += (jc.STALE_DAYS + 1) * 86400
    record(conductor, "recent-failure", [jc.RED])
    assert starter(conductor).priority == pytest.approx(round(baseline * (0.5 + 0.333), 4))


def test_current_repair_can_raise_priority_despite_old_failures_and_survives_reopen(conductor, monkeypatch):
    baseline = starter(conductor).priority
    monkeypatch.setattr(jc, "_BUILD", "previous")
    for n in range(3):
        record(conductor, str(n), [jc.RED] * 10)
    monkeypatch.setattr(jc, "_BUILD", "starter-a")
    for n in range(3):
        record(conductor, str(n), [jc.GREEN])
    picked = starter(conductor)
    assert picked.priority == pytest.approx(round(baseline * 1.3, 4))
    conductor.set_case_memory(jc.JeremyCases(conductor._cases.path, clock=conductor._cases.clock))
    reopened = starter(conductor)
    assert (reopened.memory_text, reopened.priority) == (picked.memory_text, picked.priority)
