"""The investigation at three reports on the real host (uvicorn main:app, sign-in enforced, temporary data folder,
real HTTP and websocket), stopped and started again.

The user, 2026-12-04: "that's a great question to elevate to security. And if security, and if not security, Jeremy
Cricket. And if security or Jeremy Cricket has gotten 3 other reports, just like of, you know, someone also screwing
with their mics, you know, then they start looking into it, just like, is this a system error? Is this a hack job? Is
this a virus? ... this originated from a command that came from this IP address who is hosting this individual, well,
now it's linked to an account number."
"""
from __future__ import annotations

import asyncio
import os
import sqlite3
import subprocess
import sys
import time

import httpx

from tests.test_cricket_roster_live import ROOT, _free_port
from tests.test_positions_live import seed
from tests.test_two_player_world import Walker, api, host_line

MIC = ["someone keeps muting my mic", "who is turning off my microphone?", "somebody is muting my mic again"]


def test_three_people_report_the_same_problem_and_security_traces_it_to_an_account(tmp_path):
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
                    return proc, base, port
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

    def send(base, who, text):
        r = api(base, "POST", "/api/cricket/reports", who, "guest", json={"kind": "help", "text": text})
        assert r.status_code == 200, r.text
        time.sleep(3.1)                                 # one new report per person every three seconds
        return r.json()

    proc, base, port = start()
    try:
        seed(data, "ana", "ben", "cy", "mal", "sam")     # the server made the account database

        async def run():
            josie = await Walker.open(port, "inv-josie", "josie", "owner")
            for guest in ("ana", "ben", "cy", "mal", "sam"):
                assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                           json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200
            r = api(base, "POST", "/api/positions/sessions", "josie", "owner",
                    json={"name": "Night", "kind": "gathering", "rooms": []})
            sid = r.json()["session"]["id"]
            assert api(base, "POST", f"/api/positions/sessions/{sid}/grants", "josie", "owner",
                       json={"user": "mal", "position": "moderator"}).status_code in (200, 201)
            # mal, a moderator, mutes all three; nothing else of the kind happens
            for who in ("ana", "ben", "cy"):
                r = api(base, "POST", "/api/governance/mute", "mal", "guest", json={"user_id": who, "duration_seconds": 60})
                assert r.status_code == 200, r.text

            # two people: no investigation yet
            send(base, "ana", MIC[0])
            send(base, "ben", MIC[1])
            assert api(base, "GET", "/api/cricket/investigations", "josie", "owner").json()["items"] == []
            # the same person again does not count as a third
            send(base, "ana", MIC[2])
            assert api(base, "GET", "/api/cricket/investigations", "josie", "owner").json()["items"] == []
            # a third person: it opens
            send(base, "cy", MIC[2])
            items = api(base, "GET", "/api/cricket/investigations", "josie", "owner").json()["items"]
            assert len(items) == 1 and sorted(items[0]["people"]) == ["ana", "ben", "cy"] and items[0]["status"] == "open"
            vid = items[0]["id"]

            # no one from security is on duty, so it went to Jeremy Cricket, then Jeremy
            intake = api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]
            mine = [i for i in intake if i["subject"] == f"investigation {vid}"]
            assert len(mine) == 1 and "muting" not in mine[0]["summary"] and "ana" not in mine[0]["summary"]
            said = [m["text"] for m in host_line(base)]
            assert any("different people reported what may be the same problem" in t for t in said)
            assert not any("muting" in t for t in said if "same problem" in t)

            # a moderator does not see it; the reporters do not see it
            assert api(base, "GET", "/api/cricket/investigations", "mal", "guest").status_code == 403
            assert api(base, "GET", "/api/cricket/investigations", "ana", "guest").status_code == 403
            assert api(base, "GET", f"/api/cricket/investigations/{vid}/trace", "ana", "guest").status_code == 404

            # security on duty can see it and work the checklist
            assert api(base, "POST", f"/api/positions/sessions/{sid}/grants", "josie", "owner",
                       json={"user": "sam", "position": "security_manager"}).status_code in (200, 201)
            assert [i["id"] for i in api(base, "GET", "/api/cricket/investigations", "sam", "guest").json()["items"]] == [vid]
            t = api(base, "GET", f"/api/cricket/investigations/{vid}/trace", "sam", "guest").json()
            top = t["commands"][0]
            assert top["account"] == "mal" and top["people"] == ["ana", "ben", "cy"] and top["actions"] == ["MUTE"]
            assert top["address"] == "127.0.0.1" and "mal" in top["accounts_at_address"]
            assert t["reading"] == "Commands that reached all 3 of them came from account mal from address 127.0.0.1."
            assert api(base, "POST", f"/api/cricket/investigations/{vid}/check", "sam", "guest",
                       json={"item": "system_error", "answer": "no"}).json()["investigation"]["checks"]["system_error"] == "no"
            assert api(base, "POST", f"/api/cricket/investigations/{vid}/check", "sam", "guest",
                       json={"item": "hack", "answer": "no"}).status_code == 200
            assert api(base, "POST", f"/api/cricket/investigations/{vid}/check", "mal", "guest",
                       json={"item": "hack", "answer": "yes"}).status_code == 404
            assert api(base, "POST", f"/api/cricket/investigations/{vid}/decide", "sam", "guest",
                       json={"outcome": "on_purpose"}).status_code == 400
            r = api(base, "POST", f"/api/cricket/investigations/{vid}/decide", "sam", "guest",
                    json={"outcome": "on_purpose", "account": "mal"})
            assert r.status_code == 200 and r.json()["investigation"]["account"] == "mal"
            assert api(base, "POST", f"/api/cricket/investigations/{vid}/decide", "sam", "guest",
                       json={"outcome": "virus", "account": "mal"}).status_code == 409

            # with security on duty, the next one does not go to Jeremy
            for who in ("ana", "ben", "cy"):
                send(base, who, "the bar lights keep flickering")
            items = api(base, "GET", "/api/cricket/investigations", "sam", "guest").json()["items"]
            second = [i for i in items if i["id"] != vid]
            assert len(second) == 1 and second[0]["status"] == "open"
            t = api(base, "GET", f"/api/cricket/investigations/{second[0]['id']}/trace", "sam", "guest").json()
            assert t["reading"].startswith("Commands that reached all 3 of them came from account mal")   # the mutes are in its time
            intake = api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]
            assert not [i for i in intake if i["subject"] == f"investigation {second[0]['id']}"]
            await josie.ws.close()

        asyncio.run(run())
    finally:
        stop(proc)

    # kept through a restart, and every step is in the security log with no one's words
    proc, base, port = start()
    try:
        items = api(base, "GET", "/api/cricket/investigations", "josie", "owner").json()["items"]
        decided = [i for i in items if i["status"] == "decided"]
        assert len(decided) == 1 and decided[0]["account"] == "mal" and decided[0]["checks"]["hack"] == "no"
        # a busy log: thousands of later lines must not push the mutes out of the trace (review, 2026-12-13; the
        # trace read only the newest 2000 lines and would then have said "points to a system error")
        from modules.governance import GovernanceEngine
        busy = GovernanceEngine(data)
        for n in range(2500):
            busy._audit("SIGN_IN", f"visitor{n % 50}", None, "busy evening")
        t = api(base, "GET", f"/api/cricket/investigations/{decided[0]['id']}/trace", "josie", "owner").json()
        assert t["commands"] and t["commands"][0]["account"] == "mal", t
        assert "mal" in t["commands"][0]["accounts_at_address"]
        log = sqlite3.connect(data / "governance" / "governance.db")
        rows = log.execute("SELECT action, actor_id, target_id, details, address FROM audit_log"
                           " WHERE action LIKE 'INVESTIGATION%'").fetchall()
        actions = [r[0] for r in rows]
        for wanted in ("INVESTIGATION_OPENED", "INVESTIGATION_TRACED", "INVESTIGATION_CHECK", "INVESTIGATION_DECIDED"):
            assert wanted in actions
        assert [r[1:3] for r in rows if r[0] == "INVESTIGATION_DECIDED"] == [("sam", "mal")]
        assert not any("mic" in r[3] or "flicker" in r[3] for r in rows)
        assert log.execute("SELECT address FROM audit_log WHERE action = 'MUTE' AND actor_id = 'mal'").fetchone()[0] == "127.0.0.1"
    finally:
        stop(proc)


def test_the_cricket_panel_has_the_looking_into_it_section():
    page = (ROOT / "static" / "cricket_line.js").read_text(encoding="utf-8")
    for words in ("'Looking into it'", "/api/cricket/investigations", "Trace the commands", "Came from account",
                  "'Decide'", "renderInvestigations();"):
        assert words in page
