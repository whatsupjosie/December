"""The reasoning chapter on the real running program (uvicorn main:app, sign-in enforced, real HTTP), started with
Jeremy's own wardrobe so his vessel is there: the starting library is seeded at start, a manual entry that did not get
one person there is not offered to them again (kept in Jeremy's vessel), a close call between two entries asks one
question and the answer picks the entry, a failed try is undone before the next, and a trail of association links a
crash to the how-to that failed before it. Written by Claude Opus 5.5 (AI, Anthropic), 2026-12-15."""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from modules import auth as auth_module
from tests.test_cricket_line_live import api
from tests.test_two_player_world import ROOT, _free_port

HOW_TO = "How do I freeze someone?"
TIE = "How do I open the log?"


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    data = tmp_path_factory.mktemp("jeremy_reasoning")
    (data / "pubpartner" / "wardrobes").mkdir(parents=True)
    shutil.copyfile(ROOT / "data" / "pubpartner" / "wardrobes" / "jeremy.ppwear",
                    data / "pubpartner" / "wardrobes" / "jeremy.ppwear")
    (data / "bots").mkdir()
    shutil.copyfile(ROOT / "data" / "bots" / "jeremy.json", data / "bots" / "jeremy.json")
    port = _free_port()
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")}
    env.update(PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1", PUBCAST_MANUAL=str(ROOT / "USER_MANUAL.md"),
               PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, OLLAMA_HOST="http://127.0.0.1:9", PYTHONUNBUFFERED="1")
    log = open(data / "host.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port),
                             "--log-level", "info"], cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 120
        while time.time() < deadline:
            if proc.poll() is not None:
                log.flush()
                raise AssertionError("PubCast exited during startup:\n" + (data / "host.log").read_text()[-3000:])
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            time.sleep(0.3)
        else:
            raise AssertionError("PubCast did not come up")
        for guest in ("sam", "tia", "uma", "wes", "xan"):
            assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                       json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200
        yield base, port, data
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(5)
        log.close()


def ask(base, who, text):
    out = api(base, "POST", "/api/cricket/reports", who, "guest", json={"kind": "help", "text": text})
    assert out.status_code == 200, out.text
    time.sleep(3.1)                                     # one new report per person every three seconds
    return out.json()


def library(base):
    out = api(base, "GET", "/api/cricket/jeremy/library", "josie", "owner")
    assert out.status_code == 200, out.text
    return out.json()


def item_for(base, rid):
    items = api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]
    return [i for i in items if i["report_id"] == rid][0]


def test_the_starting_library_is_seeded_at_start(host):
    base, _, data = host
    started = (data / "host.log").read_text()
    assert "Jeremy's starting library:" in started
    assert "Each person's case record is kept in Jeremy's vessel" in started
    got = library(base)
    assert got["counts"]["library"]["the user manual"] > 0 and got["counts"]["library"]["the test kit"] > 0
    freezing = [s for s in got["situations"] if s["situation"] == "how-to answered from the manual: Freezing someone"]
    assert freezing and freezing[0]["cases"] == 0 and freezing[0]["from_the_library"] == 1
    assert "starting library" in freezing[0]["courses"][0]["said"]


def test_an_entry_that_did_not_help_one_person_is_not_offered_to_them_again(host):
    base, _, data = host
    first = ask(base, "sam", HOW_TO)
    assert first["manual"] == "Freezing someone"
    back = api(base, "POST", f"/api/cricket/reports/{first['report']['id']}/messages", "sam", "guest",
               json={"text": "That button isn't there for me"})
    assert back.status_code == 200, back.text
    again = ask(base, "sam", HOW_TO)
    assert again["manual"] != "Freezing someone", again
    other = ask(base, "tia", HOW_TO)                    # per person: someone else still gets it
    assert other["manual"] == "Freezing someone"

    from modules.person_cases import PREDICATE
    from modules.pubpartner_vessel.memory import EvidenceMemory
    from modules.pubpartner_vessel.store import VesselStore
    book = EvidenceMemory(VesselStore.open(data / "pubpartner" / "vessels" / "jeremy.pubpartner", read_only=True))
    sams = [c.to_dict() for c in book.list_claims(subject_id="sam", limit=50) if c.predicate == PREDICATE]
    assert sams and sams[0]["contradiction_count"] == 1 and sams[0]["support_count"] == 0


def test_a_close_call_asks_which_and_the_answer_picks_the_entry(host):
    base, _, _ = host
    asked = ask(base, "uma", TIE)
    assert asked["went_to"].startswith("Your Cricket asked which part of the manual you mean"), asked
    question = asked["report"]["messages"][-1]["text"]
    assert "“The Positions and security log page”" in question and "“The security log”" in question
    rid = asked["report"]["id"]
    picked = api(base, "POST", f"/api/cricket/reports/{rid}/messages", "uma", "guest", json={"text": "the second one"})
    assert picked.status_code == 200, picked.text
    last = picked.json()["report"]["messages"][-1]
    assert last["cricket"] and last["from"] != "uma" and picked.json()["report"]["status"] == "answered"
    assert [s for s in library(base)["situations"]
            if s["situation"] == "how-to answered from the manual: The security log" and s["cases"] == 1]


def test_a_failed_try_is_undone_before_the_next_and_nothing_left_is_passed_up(host):
    base, _, _ = host
    crash = ask(base, "wes", "the whole studio crashed on me")
    assert crash["routed"] == "jeremy"
    item = item_for(base, crash["report"]["id"])
    assert item["suggest"]["next"]["do"] == "pass up" and item["suggest"]["pass_up"]["to"] == "you, the owner"
    path = f"/api/cricket/jeremy/{item['id']}/tried"
    red = api(base, "POST", path, "josie", "owner",
              json={"course": "muted the guest whose audio looped", "result": "red", "action": "mute_user"})
    assert red.status_code == 200 and red.json()["tried"]["undo"] == "unmute_user", red.text
    blocked = api(base, "POST", path, "josie", "owner", json={"course": "restarted the host program", "result": "green"})
    assert blocked.status_code == 409 and "unmute_user" in blocked.json()["detail"]
    undone = api(base, "POST", f"/api/cricket/jeremy/{item['id']}/undone", "josie", "owner", json={"how": "unmuted"})
    assert undone.status_code == 200 and undone.json()["tried"]["undone"]
    assert api(base, "POST", f"/api/cricket/jeremy/{item['id']}/undone", "wes", "guest", json={}).status_code == 403
    green = api(base, "POST", path, "josie", "owner", json={"course": "restarted the host program", "result": "green"})
    assert green.status_code == 200 and green.json()["kept_open"] is False


def test_a_trail_links_a_crash_to_the_how_to_that_failed_before_it(host):
    base, _, data = host
    first = ask(base, "xan", HOW_TO)
    assert first["manual"] == "Freezing someone"
    assert api(base, "POST", f"/api/cricket/reports/{first['report']['id']}/messages", "xan", "guest",
               json={"text": "still stuck"}).status_code == 200
    crash = ask(base, "xan", "the studio crashed again, everything froze")
    assert crash["routed"] == "jeremy"
    item = item_for(base, crash["report"]["id"])
    db = sqlite3.connect(data / "system" / "system_memory.db")
    try:
        led = db.execute("SELECT led_from FROM cases WHERE source = 'intake' AND ref = ?", (item["id"],)).fetchone()[0]
        came = db.execute("SELECT id FROM cases WHERE source = 'cricket' AND ref = ?", (first["report"]["id"],)).fetchone()[0]
    finally:
        db.close()
    assert led == came
    dug = item["suggest"]["dug"]
    assert any(step["why"].startswith("what led to it") and step["situation"].endswith("Freezing someone")
               for step in dug["came_from"]), dug
    assert "what led to it" in dug["said"]
