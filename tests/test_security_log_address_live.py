"""Step 3 of the Cricket network on the real host (uvicorn main:app, sign-in enforced, temporary data folder, real
HTTP): every request lands in the security log with the reporter and the person it concerns kept apart and the
connection address it was sent from; only the owner and log readers see the address; the log still checks out, also
after a restart."""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import time

import httpx

from tests.test_cricket_roster_live import ROOT, _free_port
from tests.test_positions_live import seed
from tests.test_two_player_world import Walker, api, host  # noqa: F401  (host is the running-server fixture)


def test_requests_carry_their_address_and_only_readers_see_it(host):
    base, port, data = host
    seed(data, "ana", "cy")

    async def run():
        josie = await Walker.open(port, "sl-josie", "josie", "owner")
        assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                   json={"door": "_place", "user_id": "ana", "invited": True}).status_code == 200
        ana = await Walker.open(port, "sl-ana", "ana", "guest")
        r = api(base, "POST", "/api/positions/sessions", "josie", "owner", json={"name": "Late", "kind": "gathering", "rooms": []})
        sid = r.json()["session"]["id"]
        r = api(base, "POST", f"/api/positions/sessions/{sid}/grants", "josie", "owner",
                json={"user": "cy", "position": "security_manager"})
        assert r.status_code in (200, 201), r.text
        r = api(base, "POST", "/api/cricket/reports", "ana", "guest",
                json={"kind": "security", "text": "a stranger keeps shouting at me"})
        assert r.status_code == 200, r.text
        report_id = r.json()["report"]["id"]
        for w in (josie, ana):
            await w.ws.close()
        return report_id

    report_id = asyncio.run(run())
    entries = []
    for _ in range(40):                                     # the line writes to the log just after it answers
        whole = api(base, "GET", "/api/positions/log?limit=500", "josie", "owner").json()
        entries = [e for e in whole["entries"] if e["action"] == "REQUEST_SECURITY" and f"request={report_id}" in e["details"]]
        if entries:
            break
        time.sleep(0.25)
    assert entries, "the request never reached the security log"
    entry = entries[0]
    assert entry["actor_id"] == "ana" and entry["address"] == "127.0.0.1"
    assert "shouting" not in entry["details"]
    assert whole["intact"]["ok"] is True

    reader = api(base, "GET", "/api/positions/log?limit=500", "cy", "guest").json()
    assert reader["whole_log"] is True
    assert next(e for e in reader["entries"] if e["log_id"] == entry["log_id"])["address"] == "127.0.0.1"

    own = api(base, "GET", "/api/positions/log?limit=500", "ana", "guest").json()
    assert own["whole_log"] is False and own["entries"]
    assert all("address" not in e for e in own["entries"])

    near = api(base, "GET", f"/api/positions/log?related_to={entry['log_id']}", "josie", "owner").json()["entries"]
    assert any(e["why"] == "this one" for e in near)
    assert any(e["why"] == "same connection" for e in near)          # everything in this test came from this machine


def test_the_address_and_the_chain_survive_a_restart(tmp_path):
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
        r = api(base, "POST", "/api/cricket/reports", "josie", "owner",
                json={"kind": "security", "text": "checking the log keeps addresses"})
        assert r.status_code == 200, r.text
        report_id = r.json()["report"]["id"]
        before = []
        for _ in range(40):
            before = [e for e in api(base, "GET", "/api/positions/log?limit=500", "josie", "owner").json()["entries"]
                      if f"request={report_id}" in (e["details"] or "")]
            if before:
                break
            time.sleep(0.25)
        assert before and before[0]["address"] == "127.0.0.1"
    finally:
        stop(proc)
    proc, base = start()
    try:
        after = api(base, "GET", "/api/positions/log?limit=500", "josie", "owner").json()
        assert after["intact"]["ok"] is True
        again = next(e for e in after["entries"] if e["log_id"] == before[0]["log_id"])
        assert again["address"] == "127.0.0.1" and again["actor_id"] == "josie"
    finally:
        stop(proc)
