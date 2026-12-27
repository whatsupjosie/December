"""Current-case support stays distinct from historical outcomes and starting examples."""
import modules.jeremy_cases as jc


def add_result(memory, ref, result, course="Restart engine"):
    case = memory.open_case("intake", ref, "twin engine health",
                            incident_source="independent-test-incident", incident_ref=ref)
    return memory.record_try(case["id"], course, result, by="owner")


def test_one_fresh_success_does_not_revive_stale_matches(tmp_path, monkeypatch):
    monkeypatch.setattr(jc, "_BUILD", "audit-build")
    now = [2_000_000.0]
    memory = jc.JeremyCases(tmp_path / "cases.db", clock=lambda: now[0])
    for index in range(20):
        add_result(memory, str(index), jc.GREEN)
    now[0] += (jc.STALE_DAYS + 10) * 86_400
    add_result(memory, "fresh", jc.GREEN)
    course = memory.odds("twin engine health")["courses"][0]
    assert course["worked"] == 21
    assert memory.check(course)["do"] != "lean on it"
    assert course["current_evidence"]["known_cases"] == 1


def test_reversed_success_is_preserved_without_qualifying_a_course(tmp_path, monkeypatch):
    monkeypatch.setattr(jc, "_BUILD", "audit-build")
    memory = jc.JeremyCases(tmp_path / "cases.db")
    for index in range(3):
        attempt = add_result(memory, str(index), jc.GREEN)
        memory.undone(attempt["id"], "owner", "reverse observed effect")
    course = memory.odds("twin engine health")["courses"][0]
    assert course["worked"] == 3
    assert memory.check(course)["do"] != "lean on it"
    assert course["current_evidence"]["known_cases"] == 0


def test_latest_result_per_case_counts_once_and_keeps_original_history(tmp_path, monkeypatch):
    monkeypatch.setattr(jc, "_BUILD", "audit-build")
    now = [2_000_000.0]
    memory = jc.JeremyCases(tmp_path / "cases.db", clock=lambda: now[0])
    for _ in range(6):
        add_result(memory, "retrying", jc.RED)
    add_result(memory, "retrying", jc.GREEN)
    add_result(memory, "another", jc.RED)
    course = memory.odds("twin engine health")["courses"][0]
    assert (course["worked"], course["failed"]) == (1, 7)
    assert memory.check(course)["do"] != "lean on it"
    current = course["current_evidence"]
    assert (current["known_cases"], current["worked"], current["failed"]) == (2, 1, 1)


def test_current_supported_choice_ranks_ahead_of_obsolete_win_history(tmp_path, monkeypatch):
    monkeypatch.setattr(jc, "_BUILD", "prior")
    memory = jc.JeremyCases(tmp_path / "cases.db")
    for index in range(20):
        add_result(memory, f"old-{index}", jc.GREEN, "Restart engine")
    monkeypatch.setattr(jc, "_BUILD", "this")
    for index in range(3):
        add_result(memory, f"miss-{index}", jc.RED, "Restart engine")
        add_result(memory, f"repair-{index}", jc.GREEN, "Reconnect engine")
    assert memory.suggest("twin engine health")["courses"][0]["course"] == "Reconnect engine"
