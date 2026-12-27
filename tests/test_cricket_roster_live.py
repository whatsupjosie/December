"""One Cricket per person per session on the real host (uvicorn main:app, auth enforced, real HTTP, a temporary data
folder), and across a restart of that host."""
from __future__ import annotations

import asyncio
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

from tests.test_two_player_world import ROOT, Walker, api, host, tok  # noqa: F401  (host is the running-server fixture)


def mine(base, who, role, room=""):
    r = api(base, "GET", "/api/cricket" + (f"?room={room}" if room else ""), who, role)
    assert r.status_code == 200, r.text
    return r.json()


def test_each_person_gets_their_own_cricket_for_the_session_they_are_in(host):
    base, port, data = host

    async def run():
        josie = await Walker.open(port, "cr-josie", "josie", "owner")
        for guest in ("sam", "vic"):
            assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                       json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200
        sam = await Walker.open(port, "cr-sam", "sam", "guest")
        vic = await Walker.open(port, "cr-vic", "vic", "guest")

        issued = mine(base, "sam", "guest")["issued"]
        assert issued["session"] == "Everyday" and issued["greeting"].startswith("Hey, I'm ")
        assert "take me there" in issued["skills"]
        assert mine(base, "sam", "guest")["issued"]["new"] is False             # the same Cricket, not a new one

        # who has a Cricket: staff only, and never anyone's conversation
        assert api(base, "GET", "/api/cricket/issued", "sam", "guest").status_code == 403
        r = api(base, "GET", "/api/cricket/issued", "josie", "owner")
        assert r.status_code == 200
        people = {c["person"] for c in r.json()["crickets"]}
        assert "sam" in people and all("text" not in c for c in r.json()["crickets"])

        # a hello: sam's own Cricket answers, in a few words, and nobody else sees it
        r = api(base, "POST", "/api/cricket/reports", "sam", "guest", json={"kind": "help", "text": "hi"})
        assert r.status_code == 200, r.text
        assert r.json()["went_to"].startswith("Your Cricket answered")
        said = r.json()["report"]["messages"][-1]
        assert said["from"].endswith("Cricket") and said["text"]
        assert all(rep["id"] != r.json()["report"]["id"] for rep in mine(base, "vic", "guest")["mine"])

        # a how-to: answered from the manual, with where it is (one new report per person every 3 seconds)
        time.sleep(3.2)
        r = api(base, "POST", "/api/cricket/reports", "sam", "guest",
                json={"kind": "help", "text": "How do I turn on name tags?"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["manual"] and "in the manual under" in body["report"]["messages"][-1]["text"]
        assert body["place"] and body["place"]["page"] and body["place"]["controls"]

        r = api(base, "GET", "/api/cricket/place", "sam", "guest", params={"title": "Name tags"})
        assert r.status_code == 200 and r.json()["page"] == "/walk"
        assert api(base, "GET", "/api/cricket/place", "sam", "guest", params={"title": "nothing"}).status_code == 404
        # the two lookup routes nothing called were taken out (review, 2026-12-13); /place is what Show me uses
        assert api(base, "GET", "/api/cricket/manual", "vic", "guest").status_code == 404
        assert api(base, "GET", "/api/cricket/systems", "vic", "guest").status_code == 404

        # the owner opens a session: sam's Cricket is issued for it, and the everyday one retired
        r = api(base, "POST", "/api/positions/sessions", "josie", "owner",
                json={"name": "Shoot A", "kind": "shoot", "rooms": []})
        assert r.status_code == 201, r.text
        sid = r.json()["session"]["id"]
        now = mine(base, "sam", "guest")["issued"]
        assert now["session"] == "Shoot A" and now["new"] is True
        sessions = {(c["person"], c["session_name"]) for c in
                    api(base, "GET", "/api/cricket/issued", "josie", "owner").json()["crickets"]}
        assert ("sam", "Shoot A") in sessions and ("sam", "Everyday") not in sessions

        # The close itself retires the bindings, before any participant opens their Cricket again.
        assert api(base, "POST", f"/api/positions/sessions/{sid}/close", "sam", "guest").status_code == 403
        assert api(base, "POST", f"/api/positions/sessions/{sid}/close", "josie", "owner").status_code == 200
        # Read storage before another request can retire or reissue Sam's Cricket.
        import sqlite3
        with sqlite3.connect(data / "crickets" / "roster.db") as db:
            assert db.execute("SELECT count(*) FROM issued WHERE session_id=? AND retired IS NULL", (sid,)).fetchone()[0] == 0
        with sqlite3.connect(data / "system" / "system_memory.db") as db:
            status, summary = db.execute("SELECT status,summary FROM cases WHERE source='cricket_cleanup' AND ref=?", (sid,)).fetchone()
            assert status == "closed" and "Jeeves" in summary and "sam" not in summary
        r = api(base, "GET", "/api/cricket/issued", "josie", "owner")
        assert all(c["session_id"] != sid for c in r.json()["crickets"])
        r = api(base, "GET", "/api/cricket/jeremy/library", "josie", "owner")
        cases = [c for c in r.json()["recent"] if c["source"] == "cricket_cleanup" and c["ref"] == sid]
        assert len(cases) == 1 and cases[0]["status"] == "closed"
        assert mine(base, "sam", "guest")["issued"]["session"] == "Everyday"

        # the walking page and every other page carry Show me
        for page in ("/walk", "/positions"):
            r = httpx.get(base + page, headers={"Authorization": f"Bearer {tok('sam', 'guest')}"}, timeout=10)
            assert r.status_code == 200 and "cricket_show_me.js" in r.text, page
        assert httpx.get(base + "/static/cricket_show_me.js", timeout=10).status_code == 200
        # the owner's Positions page lists who has a Cricket, from the staff-only list
        page = httpx.get(base + "/positions", headers={"Authorization": f"Bearer {tok('josie', 'owner')}"}, timeout=10).text
        assert 'id="cricketList"' in page
        assert "/api/cricket/issued" in httpx.get(base + "/static/positions.js", timeout=10).text

        for w in (josie, sam, vic):
            await w.ws.close()

    asyncio.run(run())


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_a_cricket_survives_a_restart(tmp_path):
    from modules import auth as auth_module
    data = tmp_path / "data"
    data.mkdir()
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1",
               PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")

    def start():
        port = _free_port()
        proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
                                cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        base = f"http://127.0.0.1:{port}"
        for _ in range(240):
            try:
                if httpx.get(base + "/health", timeout=1).status_code < 500:
                    return proc, base
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        proc.kill()
        raise AssertionError("the server did not start")

    def stop(proc):
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()

    proc, base = start()
    try:
        first = api(base, "GET", "/api/cricket/issued", "josie", "owner")
        mine(base, "josie", "owner")
        before = {c["person"]: c for c in api(base, "GET", "/api/cricket/issued", "josie", "owner").json()["crickets"]}
        assert first.status_code == 200 and "josie" in before
    finally:
        stop(proc)
    proc, base = start()
    try:
        after = {c["person"]: c for c in api(base, "GET", "/api/cricket/issued", "josie", "owner").json()["crickets"]}
        assert after["josie"]["issued"] == before["josie"]["issued"]
        assert mine(base, "josie", "owner")["issued"]["new"] is False
    finally:
        stop(proc)
    assert (data / "crickets" / "roster.db").exists()

    # Finish an interrupted close with data written by the same stores the host uses.
    from modules.cricket_roster import CricketRoster
    from modules.jeremy_cases import JeremyCases
    from modules.positions import Positions

    positions = Positions(data / "positions.db", audit=lambda *_args: None)
    roster = CricketRoster(data / "crickets")
    cases = JeremyCases(data / "system" / "system_memory.db")
    closed = positions.open_session("Interrupted close", "shoot", [], "josie")["id"]
    active = positions.open_session("Open session", "event", [], "josie")["id"]
    roster.issue("sam", "Sam's Cricket", closed, "Interrupted close")
    roster.issue("vic", "Vic's Cricket", active, "Open session")
    positions.close_session(closed, "josie")
    pending = cases.open_case("cricket_cleanup", closed, "Retire Crickets from a closed session")

    proc, base = start()
    try:
        issued = api(base, "GET", "/api/cricket/issued", "josie", "owner").json()["crickets"]
        assert {c["person"]: c["session_id"] for c in issued} == {"josie": "everyday", "vic": active}
        recent = api(base, "GET", "/api/cricket/jeremy/library", "josie", "owner").json()["recent"]
        found = [c for c in recent if c["id"] == pending["id"]]
        assert len(found) == 1 and found[0]["status"] == "closed"
    finally:
        stop(proc)
