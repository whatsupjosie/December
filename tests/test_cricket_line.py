"""The private line's own rules (modules/cricket_line.py): who may read, what is kept, urgency and order, who a report
concerns, what goes to the security log, and Jeremy Cricket's grouping.
The real server and real pages are driven in tests/test_cricket_line_live.py and tests/test_positions_live.py."""
from __future__ import annotations

import pytest

from modules.cricket_line import (CricketLine, CricketLineError, MAX_OPEN, MAX_OPEN_SECURITY, Viewer, cricket_name,
                                  first_urgency, looks_alike, people_named, service_order)

OWNER = Viewer("josie", is_owner=True)
MOD = Viewer("mo", reach={"answer_help": None, "boot": None, "mute": None})
HOST = Viewer("hal", reach={"answer_host": None, "answer_help": None})
SECURITY = Viewer("sec", reach={"answer_security": None})
KEYS = Viewer("kim", reach={"answer_passwords": None})


def nobody(user="vic"):
    return Viewer(user)


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        self.now += 10.0
        return self.now


@pytest.fixture
def log():
    return []


@pytest.fixture
def line(tmp_path, log):
    return CricketLine(tmp_path / "line.db", clock=Clock(), log=lambda *entry: log.append(entry))


def refused(status, fn, *args, **kwargs):
    with pytest.raises(CricketLineError) as caught:
        fn(*args, **kwargs)
    assert caught.value.status == status, caught.value.message


def test_everything_goes_to_the_owner_and_only_what_was_delegated_goes_further(line):
    ids = {k: line.open(f"p-{k}", k, k, f"words about {k}")["report"]["id"]
           for k in ("help", "jeremy", "host", "owner", "password", "security")}
    seen = lambda viewer: {r["kind"] for r in line.desk(viewer)}
    assert seen(OWNER) == set(ids)
    assert seen(MOD) == {"help"}
    assert seen(HOST) == {"help", "jeremy", "host"}
    assert seen(SECURITY) == {"security"}
    assert seen(KEYS) == {"password"}
    assert line.desk(nobody()) == []
    for viewer in (nobody(), MOD, HOST, SECURITY, KEYS):                  # asking for the owner reaches the owner alone
        refused(404, line.get, ids["owner"], viewer)
        refused(404, line.reply, ids["owner"], viewer, "x", "me too")
        refused(404, line.close, ids["owner"], viewer)
    refused(404, line.get, ids["security"], MOD)


def test_a_position_limited_to_rooms_only_reaches_those_rooms(line):
    here = line.open("sam", "Sam", "help", "stuck here", "green_room")["report"]["id"]
    there = line.open("vic", "Vic", "help", "lost there", "lobby")["report"]["id"]
    green = Viewer("hal", reach={"answer_help": frozenset({"green_room"})})
    assert [r["id"] for r in line.desk(green)] == [here]
    refused(404, line.get, there, green)


def test_the_answer_comes_back_and_nothing_is_lost_on_close_or_restart(line, tmp_path):
    rid = line.open("sam", "Sam", "host", "May I talk with you?")["report"]["id"]
    line.reply(rid, OWNER, "Josie", "Yes. One minute.")
    assert line.mine("SAM")[0]["status"] == "answered"                                   # names match whatever the case
    assert all("user" not in r and "concerning" not in r and "related" not in r for r in line.mine("sam"))
    line.reply(rid, nobody("sam"), "Sam", "Thank you")
    assert line.mine("sam")[0]["status"] == "waiting"
    line.close(rid, nobody("sam"))
    refused(409, line.reply, rid, nobody("sam"), "Sam", "one more thing")
    refused(409, line.reply, rid, OWNER, "Josie", "one more thing")
    kept = CricketLine(tmp_path / "line.db").mine("sam")[0]                              # a restart reads the same record
    assert kept["status"] == "closed" and [m["text"] for m in kept["messages"]] == ["May I talk with you?", "Yes. One minute.", "Thank you"]
    assert [m["staff"] for m in kept["messages"]] == [False, True, False]


def test_a_report_about_someone_is_hidden_from_them_and_about_staff_goes_to_the_owner(line):
    about_host = line.open("sam", "Sam", "help", "Hal keeps talking over me", concerning="hal")["report"]["id"]
    refused(404, line.get, about_host, HOST)
    assert about_host in [r["id"] for r in line.desk(MOD)]
    owner_only = line.open("vic", "Vic", "help", "Mo was rude", concerning="mo", restricted=True)["report"]["id"]
    for viewer in (MOD, HOST):
        refused(404, line.get, owner_only, viewer)
    assert line.get(owner_only, OWNER)["concerning"] == "mo"
    assert line.mine("vic")[0]["messages"][0]["text"] == "Mo was rude"                  # the sender still sees it


def test_who_is_named_is_found_in_the_words_and_never_guessed_between_two():
    people = [("v-1", ["Sam Rivers", "Sam"]), ("v-2", ["Sam Ortiz", "Sam"]), ("pat", ["Pat Lee", "Pat"]), ("al", ["Al"])]
    assert people_named("pat keeps shouting", people, "me") == ["pat"]
    assert people_named("Sam keeps shouting", people, "me") == ["v-1", "v-2"]
    assert people_named("Sam Rivers keeps shouting", people, "me") == ["v-1", "v-2"]    # the first name is in there too
    assert people_named("the pattern is broken, also al", people, "me") == []           # whole words, three letters or more
    assert people_named("pat is me", people, "pat") == []


def test_urgency_and_the_order_things_are_taken_in():
    assert first_urgency("help", "the whole thing crashed") == "critical"
    assert first_urgency("security", "someone is here") == "important"
    assert first_urgency("help", "how do I sit down") == "small"
    item = lambda i, urgency, since: {"id": i, "urgency": urgency, "waiting_since": since}
    waiting = [item("fresh", "small", 95), item("old-small", "small", 10), item("older-small", "small", 5),
               item("imp", "important", 50), item("imp2", "important", 60), item("crit", "critical", 99)]
    order = lambda last: [r["id"] for r in service_order(waiting, 100.0, last)]
    assert order(False) == ["crit", "older-small", "imp", "old-small", "imp2", "fresh"]
    assert order(True) == ["crit", "imp", "older-small", "imp2", "old-small", "fresh"]  # never two aged small in a row


def test_the_desk_gives_an_important_one_the_turn_after_a_waited_small_one(line):
    line.clock = lambda: 100.0
    a = line.open("a", "A", "help", "how do I sit")["report"]["id"]
    line.clock = lambda: 101.0
    b = line.open("b", "B", "help", "where is the bar")["report"]["id"]
    line.clock = lambda: 102.0
    c = line.open("c", "C", "security", "someone is following me")["report"]["id"]
    line.clock = lambda: 200.0
    assert [r["id"] for r in line.desk(OWNER)] == [a, c, b]
    line.reply(a, OWNER, "Josie", "Press E.")
    assert [r["id"] for r in line.desk(OWNER)][:2] == [c, b]
    line.mark(b, OWNER, urgency="critical")
    assert [r["id"] for r in line.desk(OWNER)][:2] == [b, c]
    refused(400, line.mark, b, OWNER, urgency="whenever")
    refused(403, line.mark, b, nobody("b"), urgency="small")


def test_every_request_is_logged_without_its_words_and_a_failed_write_is_tried_again(line, log, tmp_path):
    rid = line.open("sam", "Sam", "security", "Pat took my chair", "lobby", concerning="pat", sessions=["Friday shoot"])["report"]["id"]
    action, actor, target, details = log[0]
    assert (action, actor, target) == ("REQUEST_SECURITY", "sam", "pat")
    assert f"request={rid}" in details and "Friday shoot" in details and "chair" not in details
    line.flush_log()
    assert len(log) == 1                                                                 # once only

    def broken(*_entry):
        raise OSError("disk is full")
    line.log = broken
    other = line.open("vic", "Vic", "help", "no sound at all")["report"]["id"]           # the report itself is kept
    assert line.mine("vic")[0]["id"] == other
    line.log = lambda *entry: log.append(entry)
    line.flush_log()
    assert log[-1][0] == "REQUEST_HELP" and f"request={other}" in log[-1][3]


def test_jeremy_cricket_links_the_same_problem_without_merging_anyone(line):
    a = line.open("sam", "Sam", "help", "The stage audio is silent for me")
    b = line.open("vic", "Vic", "help", "stage audio silent, nothing coming out")
    c = line.open("wren", "Wren", "help", "How do I change my avatar?")
    assert (a["grouped"], b["grouped"], c["grouped"]) == (0, 2, 0)
    assert "related" not in b["report"] and "incident" not in b["report"]
    desk = {r["user"]: r for r in line.desk(OWNER)}
    assert desk["sam"]["related"] == [desk["vic"]["id"]] and desk["wren"]["related"] == []
    sent = line.reply(desk["sam"]["id"], OWNER, "Josie", "The stage speaker was muted. Try now.", to_group=True)
    assert sorted(sent) == sorted([desk["sam"]["id"], desk["vic"]["id"]])
    assert [m["text"] for m in line.mine("vic")[0]["messages"]] == ["stage audio silent, nothing coming out",
                                                                    "The stage speaker was muted. Try now."]
    refused(403, line.reply, desk["vic"]["id"], nobody("vic"), "Vic", "everyone read this", to_group=True)
    line.open("pat", "Pat", "host", "stage audio silent again")                          # personal kinds are never grouped
    assert [r["related"] for r in line.desk(OWNER) if r["user"] == "pat"] == [[]]
    assert not looks_alike("help me please", "please help me") and not looks_alike("audio is silent", "the camera is dark")


def test_a_retry_is_one_report_and_a_full_queue_never_blocks_security(line):
    first = line.open("sam", "Sam", "help", "stuck", request_id="r-1")
    second = line.open("sam", "Sam", "help", "stuck", request_id="r-1")
    assert first["new"] and not second["new"] and first["report"]["id"] == second["report"]["id"]
    for i in range(MAX_OPEN - 1):
        line.open("sam", "Sam", "help", f"question number {i}")
    refused(429, line.open, "sam", "Sam", "host", "one more")
    assert line.open("sam", "Sam", "security", "I need security")["new"]
    for i in range(MAX_OPEN_SECURITY - 1):                                               # closing does not reset the count
        line.close(line.open("sam", "Sam", "security", f"flag {i}")["report"]["id"], nobody("sam"))
    refused(429, line.open, "sam", "Sam", "security", "again")


def test_bad_requests_are_refused_and_write_nothing(line, log):
    refused(400, line.open, "sam", "Sam", "jeeves", "hello")
    for text in ("", "   ", None, 7, "x" * 1001):
        refused(400, line.open, "sam", "Sam", "help", text)
    assert line.mine("sam") == [] and log == []
    line.clock = lambda: 5000.0
    line.open("sam", "Sam", "help", "one")
    refused(429, line.open, "sam", "Sam", "help", "two")
    assert len(line.mine("sam")) == 1


def test_each_cricket_is_named_for_its_person():
    assert cricket_name("Curtsey Cobbley") == "Curtsey Cricket" and cricket_name("sarah") == "sarah Cricket"
    assert cricket_name("  ") == "Your Cricket"


# ---- 2026-12-07: the desk fixes (Josie's GO, 21:42). Each test is one of the problems found that evening. ----------

def test_still_working_on_it_keeps_the_place_and_writing_back_never_restarts_the_wait(line, log):
    line.clock = lambda: 100.0
    ann = line.open("ann", "Ann", "help", "How do I save this?")["report"]["id"]
    line.clock = lambda: 130.0
    line.reply(ann, OWNER, "Josie", "One moment.", hold=True)            # staff: still working on it
    mine = line.mine("ann")[0]
    assert mine["status"] == "waiting" and mine["messages"][-1]["text"] == "One moment."
    line.clock = lambda: 135.0
    bo = line.open("bo", "Bo", "help", "Where is the camera menu?")["report"]["id"]
    line.clock = lambda: 700.0
    desk = line.desk(OWNER)
    assert [r["id"] for r in desk] == [ann, bo] and desk[0]["working"] == "Josie"
    assert [e[:2] for e in log if e[0] == "CASE_STILL_WORKING"] == [("CASE_STILL_WORKING", "josie")]
    refused(403, line.reply, ann, nobody("ann"), "Ann", "me too", hold=True)

    # answered, then she writes back: she keeps the place she had from the start, ahead of Bo
    line.reply(ann, OWNER, "Josie", "Press Save in the top bar.")
    assert line.desk(OWNER)[0]["id"] == bo and line.desk(OWNER)[0]["working"] == ""
    line.clock = lambda: 710.0
    line.reply(ann, nobody("ann"), "Ann", "I don't see it")
    assert [r["id"] for r in line.desk(OWNER) if r["status"] == "waiting"] == [ann, bo]


CRASHES = ["PubCast crashed", "the whole thing crashed", "PubCast keeps freezing", "My screen freezes", "It locked up",
           "The program quit", "Nothing is working", "nothing's working", "The studio went black",
           "black screen after I joined", "the app won't load", "it won't start", "the page is not responding",
           "my mouse stopped responding", "it stopped working", "the server is down", "we lost all the takes",
           "I lost my recording", "it quit on me", "the game froze", "everything is frozen", "PubCast shut down",
           "the studio is down", "laptop died", "Everything's broken", "It’s frozen"]
NOT_CRASHES = ["Why am I frozen?", "Is there a crash course on cameras?", "how do I sit down", "where is the bar",
               "can someone freeze Jack?", "I froze up when Pete talked to me", "the host is not responding to me",
               "please shut down the music", "how do I lock it up", "I hung up my coat",
               "can I use freeze frame in the edit", "I lost my place in the script", "how do I quit the scene",
               "the stage lights went dark", "I’m frozen, did someone freeze me?", "Lost my audio"]


@pytest.mark.parametrize("words", CRASHES)
def test_crash_wording_is_mission_critical(words):
    assert first_urgency("help", words) == "critical"


@pytest.mark.parametrize("words", NOT_CRASHES)
def test_ordinary_words_that_sound_like_a_crash_are_not(words):
    assert first_urgency("help", words) == "small"


def test_a_later_message_can_raise_urgency_and_never_lowers_it(line, log):
    rid = line.open("ann", "Ann", "help", "The camera is acting odd")["report"]["id"]
    assert line.desk(OWNER)[0]["urgency"] == "small"
    line.reply(rid, nobody("ann"), "Ann", "Now the whole program crashed")
    assert line.desk(OWNER)[0]["urgency"] == "critical"
    assert log[-1][:2] == ("CASE_URGENCY", "system") and "urgency=critical" in log[-1][3]
    line.reply(rid, nobody("ann"), "Ann", "how do I sit down?")
    assert line.desk(OWNER)[0]["urgency"] == "critical"                  # calmer words never lower it
    line.mark(rid, OWNER, urgency="small")                                # staff still can
    assert line.desk(OWNER)[0]["urgency"] == "small"
    flag = line.open("bo", "Bo", "security", "someone is following me")["report"]["id"]
    line.reply(flag, nobody("bo"), "Bo", "how do I sit down?")
    assert [r["urgency"] for r in line.desk(OWNER) if r["id"] == flag] == ["important"]


def test_the_same_problem_in_different_words_is_linked(line):
    said = ["Someone keeps muting my mic", "My microphone keeps cutting out", "Who is turning off my mic?"]
    assert [line.open(u, u, "help", s)["grouped"] for u, s in zip(("ann", "bo", "cy"), said)] == [0, 2, 3]
    assert looks_alike("someone turned my mic off", "Who is turning off my mic?")
    assert looks_alike("I can't hear anyone", "the audio is gone for everyone")
    assert looks_alike("camera 2 is black", "cam 2 went black")
    for a, b in (("my mic is muted", "how do I change my avatar"), ("camera won't move", "my mic keeps cutting out"),
                 ("where is the bar", "where is the green room"), ("help me please", "please help me")):
        assert not looks_alike(a, b), (a, b)


def test_an_older_line_file_gains_the_new_column_and_keeps_everything(tmp_path):
    import sqlite3
    old = CricketLine(tmp_path / "line.db")
    rid = old.open("ann", "Ann", "help", "How do I save this?")["report"]["id"]
    with sqlite3.connect(tmp_path / "line.db") as db:                    # as the file was before 2026-12-07
        db.execute("ALTER TABLE reports DROP COLUMN working")
    again = CricketLine(tmp_path / "line.db")
    assert again.desk(OWNER)[0]["id"] == rid and again.desk(OWNER)[0]["working"] == ""
    again.reply(rid, OWNER, "Josie", "One moment.", hold=True)
    assert again.desk(OWNER)[0]["working"] == "Josie"


def test_the_cricket_answers_from_the_manual_and_writing_back_reaches_a_person(line, log):
    line.clock = lambda: 100.0
    ann = line.open("ann", "Ann", "help", "How do I freeze someone?")["report"]["id"]
    line.clock = lambda: 105.0
    bo = line.open("bo", "Bo", "help", "My avatar won't load")["report"]["id"]
    line.answer_from_manual(ann, "Ann Cricket", "Easy one. From the manual ...", "Freezing someone")
    mine = line.mine("ann")[0]
    assert mine["status"] == "answered"
    assert mine["messages"][-1] == {"at": 105.0, "from": "Ann Cricket", "staff": True,
                                    "text": "Easy one. From the manual ...", "cricket": True}
    assert [e[:2] for e in log if e[0] == "CASE_MANUAL_ANSWER"] == [("CASE_MANUAL_ANSWER", "cricket")]
    assert [r["id"] for r in line.desk(OWNER) if r["status"] == "waiting"] == [bo]
    line.answer_from_manual(ann, "Ann Cricket", "again", "Freezing someone")             # only ever once
    assert len(line.mine("ann")[0]["messages"]) == 2
    line.clock = lambda: 400.0
    line.reply(ann, nobody("ann"), "Ann", "That didn't help")
    assert [r["id"] for r in line.desk(OWNER) if r["status"] == "waiting"] == [ann, bo]   # her first place
    line.manual_miss(bo, "How do I   sit down?")
    assert log[-1][0] == "CASE_MANUAL_MISS" and "asked=How do I sit down?" in log[-1][3]


def test_routing_reports_truthfully_refuses_protected_and_closed_requests(tmp_path):
    desk = CricketLine(tmp_path / "route.db", clock=Clock())
    protected = desk.open("guest1", "Guest", "help", "private concern", restricted=True)["report"]["id"]
    assert desk.route_to(protected, "security", "test") is False
    allowed = desk.open("guest2", "Guest", "help", "audio problem")["report"]["id"]
    assert desk.route_to(allowed, "security", "test") is True
    desk.close(allowed, OWNER)
    assert desk.route_to(allowed, "host", "test") is False


def test_concurrent_same_request_returns_one_report_without_errors(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    count = 8
    instances = [CricketLine(tmp_path / "retry.db") for _ in range(count)]
    start = Barrier(count)

    def send(desk):
        start.wait(timeout=5)
        return desk.open("guest", "Guest", "help", "same request", request_id="retry-123456")

    with ThreadPoolExecutor(max_workers=count) as workers:
        results = list(workers.map(send, instances))
    assert len({item["report"]["id"] for item in results}) == 1
    assert sum(item["new"] for item in results) == 1
    (report,) = instances[0].mine("guest")
    assert len(report["messages"]) == 1
