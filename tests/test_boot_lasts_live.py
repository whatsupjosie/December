"""The user's decision, 2026-12-13: "Boot will take as long as it takes. It'll last until the host lets them go or
decides it." On the real host (uvicorn main:app, sign-in enforced, temporary data folder, real HTTP and websocket),
stopped and started again: a boot is still in force after the restart, the booted person is still turned away, and it
ends when they are let back in."""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import time

import httpx

from tests.test_cricket_roster_live import ROOT, _free_port
from tests.test_positions_live import seed
from tests.test_two_player_world import Walker, api


def test_a_boot_lasts_through_a_restart_until_the_host_lets_them_back_in(tmp_path):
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

    def booted(base):
        return [b for b in api(base, "GET", "/api/host/bans", "josie", "owner").json()["bans"] if b["user_id"] == "vic"]

    proc, base, port = start()
    try:
        seed(data, "vic")                                                # the server made the account database
        assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                   json={"door": "_place", "user_id": "vic", "invited": True}).status_code == 200
        r = api(base, "POST", "/api/governance/kick", "josie", "owner", json={"user_id": "vic", "reason": "test boot"})
        assert r.status_code == 200, r.text
        assert [b["kind"] for b in booted(base)] == ["session"]
    finally:
        stop(proc)

    proc, base, port = start()
    try:
        assert [b["kind"] for b in booted(base)] == ["session"]          # still booted after the restart

        async def turned_away():
            import websockets
            try:
                vic = await Walker.open(port, "boot-vic", "vic", "guest")
                await vic.send(type="ping")
                gone = await vic.wait(lambda m: m["type"] == "banned")
                await vic.ws.close()
                return gone["type"]
            except websockets.exceptions.ConnectionClosed as closed:   # turned away at the door, before any message
                return closed.rcvd.code if closed.rcvd else None

        assert asyncio.run(turned_away()) in ("banned", 4403)
        r = api(base, "POST", "/api/governance/unban", "josie", "owner", json={"user_id": "vic"})
        assert r.status_code == 200, r.text
        assert booted(base) == []
    finally:
        stop(proc)

    proc, base, port = start()
    try:
        assert booted(base) == []                                        # let back in stays let back in
        actions = [e["action"] for e in api(base, "GET", "/api/positions/log?limit=500", "josie", "owner").json()["entries"]]
        assert "BAN" in actions and "UNBAN" in actions
    finally:
        stop(proc)
