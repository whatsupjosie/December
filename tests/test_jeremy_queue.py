"""Jeremy Cricket's routing and Jeremy's intake (modules/jeremy_queue.py), on their own."""
from __future__ import annotations

import pytest

from modules.cricket_line import CRITICAL, IMPORTANT, SMALL
from modules.jeremy_queue import HOST, JEREMY, OWNER, SECURITY, JeremyIntake, case_line, route


@pytest.mark.parametrize("kind,text,urgency,expected", [
    ("help", "someone keeps muting my mic", SMALL, SECURITY),
    ("help", "I think my account was hacked", SMALL, SECURITY),
    ("help", "somebody is messing with the audio", SMALL, SECURITY),
    ("help", "the whole program crashed", CRITICAL, JEREMY),
    ("help", "I want to appeal my ban", SMALL, OWNER),
    ("help", "why was I banned", SMALL, OWNER),
    ("help", "Jack keeps swearing and acting up", SMALL, HOST),
    ("help", "can you let my friend in at the door", SMALL, HOST),
    ("help", "the control room is locked", SMALL, HOST),
    ("help", "Pete forgot what I told him yesterday", SMALL, JEREMY),
    ("jeremy", "the lights in the bar flicker", SMALL, JEREMY),
    ("jeremy", "someone hacked the stream", SMALL, SECURITY),
])
def test_jeremy_cricket_reads_whose_request_it_is(kind, text, urgency, expected):
    assert route(kind, text, urgency)[0] == expected


def test_what_jeremy_cricket_leaves_alone():
    assert route("help", "my avatar will not load", SMALL) is None                 # a help question stays on the help desk
    for chosen in ("owner", "security", "host", "password"):                       # the person chose who reads it
        assert route(chosen, "someone hacked my account and I want to appeal", SMALL) is None


def test_only_alex_the_pub_manager_e_pete_and_jeremy_cricket_talk_to_jeremy(tmp_path):
    intake = JeremyIntake(tmp_path / "q.db")
    for sender in ("jeremy_cricket", "alex", "pub_manager", "e_pete"):
        assert intake.raise_item(sender, f"subject {sender}", SMALL, "x")["new"]
    for sender in ("guest", "owner", "sam", "", "Jeremy Cricket"):
        with pytest.raises(PermissionError):
            intake.raise_item(sender, "s", SMALL, "x")


def test_a_part_that_keeps_failing_is_counted_not_repeated(tmp_path):
    intake = JeremyIntake(tmp_path / "q.db")
    first = intake.raise_item("e_pete", "twin engine", IMPORTANT, "degraded")
    again = intake.raise_item("e_pete", "twin engine", CRITICAL, "emergency")
    assert again["id"] == first["id"] and not again["new"] and again["times"] == 2 and again["urgency"] == CRITICAL
    assert len(intake.waiting()) == 1


def test_a_crash_first_and_no_small_item_is_buried(tmp_path):
    now = [1000.0]
    intake = JeremyIntake(tmp_path / "q.db", clock=lambda: now[0])
    small = intake.raise_item("jeremy_cricket", "small one", SMALL, "a")
    now[0] += 1
    important = [intake.raise_item("alex", f"important {i}", IMPORTANT, "b") for i in range(3)]
    now[0] += 1
    fresh = intake.raise_item("pub_manager", "fresh small", SMALL, "c")
    crash = intake.raise_item("e_pete", "crash", CRITICAL, "d")
    order = [i["id"] for i in intake.waiting()]
    assert order[0] == crash["id"]
    assert order.index(important[0]["id"]) < order.index(small["id"])               # not yet waited 20 s
    now[0] += 25                                                                      # the small one has now waited
    order = [i["id"] for i in intake.waiting()]
    assert order[:2] == [crash["id"], small["id"]]                                    # ahead of every important one
    intake.done(crash["id"], "owner", "restarted the renderer")
    intake.done(small["id"], "owner", "answered")
    order = [i["id"] for i in intake.waiting()]
    assert order[0] == important[0]["id"]                                             # then an important one's turn
    assert order.index(fresh["id"]) == 1                                              # and the next waited small one


def test_done_keeps_the_outcome_and_the_case_line_has_no_ones_words(tmp_path):
    logged = []
    intake = JeremyIntake(tmp_path / "q.db", log=lambda *a: logged.append(a))
    item = intake.raise_item("jeremy_cricket", "a crash reported on the private line", CRITICAL,
                             "Someone's request reads like the system is failing.", report_id="C-abc")
    intake.attach_check(item["id"], "Not running: renderer")
    with pytest.raises(ValueError):
        intake.done(item["id"], "owner", "  ")
    made = intake.done(item["id"], "owner", "Restarted the renderer.")
    assert made["status"] == "done" and made["outcome"] == "Restarted the renderer." and made["check"].startswith("Not")
    assert intake.done(item["id"], "owner", "again")["outcome"] == "Restarted the renderer."     # done once
    line = case_line(made)
    assert "Jeremy Cricket raised" in line and "Restarted the renderer." in line
    assert [a[0] for a in logged] == ["JEREMY_INTAKE", "JEREMY_DONE"]
    assert JeremyIntake(tmp_path / "q.db").get(item["id"])["outcome"] == "Restarted the renderer."   # kept on disk


def test_e_pete_tells_jeremy_when_the_engine_is_critical(tmp_path):
    import asyncio

    from modules.pete_enhanced import PeteEnhanced, TwinEngineHealth, TwinEngineMetrics

    intake = JeremyIntake(tmp_path / "q.db")
    pete = PeteEnhanced.__new__(PeteEnhanced)                  # the engine itself is not started here
    pete._twin_metrics = TwinEngineMetrics()
    pete._rust_engine_restart_count = 0
    said = []

    async def report(message):
        said.append(message)

    async def to_jeremy(subject, urgency, summary):
        intake.raise_item("e_pete", subject, urgency, summary)

    pete._report_status = report
    pete.to_jeremy = to_jeremy
    asyncio.run(pete._handle_twin_engine_health_change(TwinEngineHealth.GOOD, TwinEngineHealth.CRITICAL))
    asyncio.run(pete._handle_twin_engine_health_change(TwinEngineHealth.CRITICAL, TwinEngineHealth.EMERGENCY))
    (item,) = intake.waiting()
    assert item["from"] == "E-Pete" and item["urgency"] == CRITICAL and item["times"] == 2
    pete.to_jeremy = None                                     # with nobody to tell, the engine carries on as before
    asyncio.run(pete._handle_twin_engine_health_change(TwinEngineHealth.GOOD, TwinEngineHealth.EMERGENCY))
    assert len(said) == 3


def test_concurrent_intake_instances_deduplicate_without_losing_reports(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    count = 8
    instances = [JeremyIntake(tmp_path / "concurrent.db") for _ in range(count)]
    start = Barrier(count)

    def submit(intake):
        start.wait(timeout=5)
        return intake.raise_item("e_pete", "renderer", IMPORTANT, "degraded")

    with ThreadPoolExecutor(max_workers=count) as workers:
        results = list(workers.map(submit, instances))
    assert len({item["id"] for item in results}) == 1
    assert sum(item["new"] for item in results) == 1
    (item,) = instances[0].waiting()
    assert item["times"] == count


def test_finishing_fresh_small_item_does_not_erase_aged_small_turn(tmp_path):
    now = [1000.0]
    intake = JeremyIntake(tmp_path / "fair.db", clock=lambda: now[0])
    aged = intake.raise_item("alex", "old small", SMALL, "a")
    other = intake.raise_item("alex", "another old small", SMALL, "b")
    now[0] += 25
    important = intake.raise_item("pub_manager", "important", IMPORTANT, "c")
    fresh = intake.raise_item("alex", "fresh small", SMALL, "d")
    intake.done(aged["id"], "owner", "resolved")
    intake.done(fresh["id"], "owner", "resolved")
    assert [item["id"] for item in intake.waiting()] == [important["id"], other["id"]]


def test_concurrent_completion_preserves_one_authoritative_outcome(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    count = 8
    instances = [JeremyIntake(tmp_path / "done.db") for _ in range(count)]
    item = instances[0].raise_item("alex", "close once", IMPORTANT, "pending")
    start = Barrier(count)

    def resolve(pair):
        index, intake = pair
        start.wait(timeout=5)
        return intake.done(item["id"], f"actor-{index}", f"resolution-{index}")

    with ThreadPoolExecutor(max_workers=count) as workers:
        results = list(workers.map(resolve, enumerate(instances)))
    assert len({result["outcome"] for result in results}) == 1
    assert len({result["done_by"] for result in results}) == 1
    assert not instances[0].waiting()
    assert instances[0].get(item["id"])["outcome"] == results[0]["outcome"]
