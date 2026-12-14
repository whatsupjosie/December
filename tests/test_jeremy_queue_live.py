"""Jeremy Cricket's queue on the real host (uvicorn main:app, sign-in enforced, temporary data folder, real HTTP)."""
from __future__ import annotations

import asyncio
import sqlite3
import time

from tests.test_positions_live import seed
from tests.test_two_player_world import Walker, api, host, host_line, tok  # noqa: F401  (host is the running-server fixture)


def send(base, who, text, kind="help"):
    r = api(base, "POST", "/api/cricket/reports", who, "guest", json={"kind": kind, "text": text})
    assert r.status_code == 200, r.text
    time.sleep(3.1)                                     # one new report per person every three seconds
    return r.json()


def test_jeremy_cricket_routes_and_jeremy_receives(host):
    base, port, data = host
    seed(data, "ana", "ben")

    async def run():
        josie = await Walker.open(port, "jq-josie", "josie", "owner")
        for guest in ("ana", "ben"):
            assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                       json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200
        ana = await Walker.open(port, "jq-ana", "ana", "guest")
        ben = await Walker.open(port, "jq-ben", "ben", "guest")
        # ben answers help only; ana is the person asking
        r = api(base, "POST", "/api/positions/sessions", "josie", "owner", json={"name": "Night", "kind": "gathering", "rooms": []})
        sid = r.json()["session"]["id"]
        r = api(base, "POST", f"/api/positions/sessions/{sid}/grants", "josie", "owner",
                json={"user": "ben", "position": "moderator"})
        assert r.status_code in (200, 201), r.text

        # tampering: security's, not the help desk's
        sec = send(base, "ana", "someone keeps muting my mic")
        assert sec["routed"] == "security" and sec["went_to"].startswith("Jeremy Cricket sent it to security")
        owner_desk = {d["id"]: d for d in api(base, "GET", "/api/cricket", "josie", "owner").json()["desk"]}
        assert owner_desk[sec["report"]["id"]]["routed"] == "security"
        assert owner_desk[sec["report"]["id"]]["urgency"] == "important"

        # an appeal: the owner's alone
        appeal = send(base, "ana", "I want to appeal my ban from last week")
        assert appeal["routed"] == "owner"
        ben_desk = {d["id"] for d in api(base, "GET", "/api/cricket", "ben", "guest").json()["desk"]}
        assert appeal["report"]["id"] not in ben_desk and sec["report"]["id"] not in ben_desk

        # a crash: Jeremy's, and still on the help desk so people answer at once
        crash = send(base, "ana", "the whole studio crashed on me")
        assert crash["routed"] == "jeremy" and crash["went_to"].startswith("Jeremy Cricket passed it to Jeremy")
        items = api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]
        mine = [i for i in items if i["report_id"] == crash["report"]["id"]]
        assert len(mine) == 1 and mine[0]["urgency"] == "critical" and mine[0]["from"] == "Jeremy Cricket"
        assert mine[0]["check"].startswith("System check:")                         # Jeremy's own first look
        assert "crashed" not in mine[0]["summary"]                                   # never the person's words
        assert crash["report"]["id"] in {d["id"] for d in api(base, "GET", "/api/cricket", "ben", "guest").json()["desk"]}

        said = [m for m in host_line(base) if m.get("ref") == mine[0]["id"] or mine[0]["id"] in str(m)]
        assert said and "System check:" in said[-1]["text"] and "crashed" not in said[-1]["text"]

        # only the owner reads Jeremy's intake
        assert api(base, "GET", "/api/cricket/jeremy", "ben", "guest").status_code == 403
        assert api(base, "GET", "/api/cricket", "ben", "guest").json()["jeremy"] is None
        assert api(base, "GET", "/api/cricket", "josie", "owner").json()["jeremy"]

        # Ask for Jeremy with nothing else in it: into his intake
        ask = send(base, "ana", "the lights in the bar flicker", kind="jeremy")
        assert ask["routed"] == "jeremy"

        # done: kept, and a case in Jeremy's memory
        r = api(base, "POST", f"/api/cricket/jeremy/{mine[0]['id']}/done", "josie", "owner", json={"outcome": ""})
        assert r.status_code == 400
        r = api(base, "POST", f"/api/cricket/jeremy/{mine[0]['id']}/done", "josie", "owner",
                json={"outcome": "Restarted the studio page; it came back."})
        assert r.status_code == 200 and r.json()["item"]["status"] == "done" and r.json()["case"]
        assert api(base, "POST", f"/api/cricket/jeremy/{mine[0]['id']}/done", "ben", "guest",
                   json={"outcome": "x"}).status_code == 403

        # the security log has the routing and the intake, and the case memory has the outcome, not anyone's words
        log = sqlite3.connect(data / "governance" / "governance.db")
        actions = [r[0] for r in log.execute("SELECT action FROM audit_log")]
        assert "JEREMY_INTAKE" in actions and "CASE_ROUTED" in actions and "JEREMY_DONE" in actions
        # (2026-12-14: cases moved from one line in system_memory to Jeremy's case memory, modules/jeremy_cases.py,
        # in the same file)
        cases = sqlite3.connect(data / "system" / "system_memory.db")
        rows = [r[0] + " " + r[1] for r in cases.execute(
            "SELECT c.summary || ' ' || c.situation, t.course FROM cases c JOIN case_tries t ON t.case_id = c.id")]
        assert any("Restarted the studio page" in r for r in rows) and not any("crashed" in r for r in rows)

        for w in (josie, ana, ben):
            await w.ws.close()

    asyncio.run(run())
