"""What survives a full host restart, on the real host (uvicorn main:app, sign-in required, real accounts, real HTTP).

Written 2026-12-06 in the every-system debugging pass. Chat bans, personal mutes and bans are stored on disk
and must survive. Staff mutes and the freeze are held in memory by design (Cricket plan, known limits); the last
test records that, so a future change to it is noticed instead of silent.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import httpx

from modules import auth as auth_module
from tests.test_positions_live import ok, seed, seed_owner
from tests.test_two_player_world import ROOT, _free_port, api


class Host:
    def __init__(self, data):
        self.data, self.port, self.proc, self.log = data, _free_port(), None, None
        self.base = f"http://127.0.0.1:{self.port}"

    def start(self):
        env = dict(os.environ, PUBCAST_DATA_DIR=str(self.data), PUBCAST_ENFORCE_AUTH="1",
                   PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")
        self.log = open(self.data / "host.log", "a", encoding="utf-8")
        self.proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(self.port),
                                      "--log-level", "warning"], cwd=str(ROOT), env=env, stdout=self.log, stderr=subprocess.STDOUT)
        deadline = time.time() + 90
        while time.time() < deadline:
            assert self.proc.poll() is None, "host exited during start-up:\n" + (self.data / "host.log").read_text(encoding="utf-8")[-2500:]
            try:
                if httpx.get(self.base + "/health", timeout=0.5).status_code == 200:
                    return self
            except httpx.RequestError:
                pass
            time.sleep(0.2)
        raise AssertionError("host did not come up within 90 s")

    def stop(self):
        self.proc.terminate()
        try:
            self.proc.wait(20)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(5)
        self.log.close()


def say(base, who, text, role="guest"):
    return api(base, "POST", "/api/chat/rooms/world/send", who, role, json={"text": text})


def test_what_survives_a_full_restart(tmp_path):
    host = Host(tmp_path).start()
    try:
        seed(tmp_path, "amy", "ben", "cy", "dee", "eve", "fay", "gus")        # the host's first start makes the account tables
        seed_owner(tmp_path)
        base = host.base
        ok(say(base, "ben", "ben before"))
        ok(api(base, "POST", "/api/speech/mutes", "amy", "guest", json={"user_id": "ben"}))                    # amy mutes ben for herself
        ok(api(base, "POST", "/api/governance/chat-ban", "josie", "owner", json={"user_id": "cy", "reason": "test"}))
        ok(api(base, "POST", "/api/governance/mute", "josie", "owner", json={"user_id": "dee", "reason": "test"}))
        ok(api(base, "POST", "/api/governance/ban", "josie", "owner", json={"user_id": "eve", "reason": "test", "ban_type": "temporary", "duration_hours": 24}))
        ok(api(base, "POST", "/api/governance/ban", "josie", "owner", json={"user_id": "fay", "reason": "test", "ban_type": "permanent"}))
        ok(api(base, "POST", "/api/governance/ban", "josie", "owner", json={"user_id": "gus", "reason": "test"}))     # a session ban
        # right now, before the restart
        assert say(base, "cy", "cy banned").status_code in (400, 403, 409)
        assert say(base, "dee", "dee muted").status_code in (400, 403, 409)
        for who in ("eve", "fay", "gus"):
            assert say(base, who, f"{who} banned").status_code in (400, 403, 409), who
    finally:
        host.stop()

    host = Host(tmp_path).start()
    try:
        base = host.base
        mine = ok(api(base, "GET", "/api/speech/mutes", "amy", "guest"))["mutes"]
        assert [m["user"] for m in mine] == ["ben"], mine                                  # personal mute survives
        r = say(base, "cy", "cy after restart")
        assert r.status_code in (400, 403, 409), ("chat ban did not survive the restart", r.status_code, r.text[:200])
        for who in ("eve", "fay"):                                                          # a day ban and a permanent ban
            r = say(base, who, f"{who} after restart")
            assert r.status_code in (400, 403, 409), (who, "ban did not survive the restart", r.status_code, r.text[:200])
        gus = say(base, "gus", "gus after restart")                                         # a session ban ends at restart, by design
        print("SESSION BAN AFTER RESTART: gus's chat line ->", gus.status_code, "(200 = ended at restart, as the engine documents)")
        # a person nobody acted on still speaks, and the muted-for-herself listener still gets no lines from ben
        ok(say(base, "ben", "ben after restart"))
        ok(say(base, "amy", "amy after restart"))
        hist = [m["text"] for m in ok(api(base, "GET", "/api/chat/rooms/world?limit=200", "amy", "guest"))["recent_messages"]]
        assert "ben after restart" not in hist and "ben before" not in hist, hist
        # recorded, not asserted as good: the staff mute is held in memory by design
        dee = say(base, "dee", "dee after restart")
        print("STAFF MUTE AFTER RESTART: dee's chat line ->", dee.status_code, "(200 means the staff mute was lost at restart)")
    finally:
        host.stop()
