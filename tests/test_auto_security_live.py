"""Automatic system security on the real host (uvicorn main:app, sign-in enforced, temporary data folder, real HTTP).

The user, 2026-12-04: "Well, there are two types of security. There's the automatic system security, and then there's
security like a moderator or a real person who is heading security..." And: "that's a great question to elevate to
security. And if security, and if not security, Jeremy Cricket."

What automatic security may do on its own is still her decision, so this proves only what it does today: it notices,
writes it in the security log, says it on the host line, and with nobody on security duty hands it to Jeremy. It acts
on no one.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import httpx

from tests.test_cricket_roster_live import ROOT, _free_port
from tests.test_positions_live import seed
from tests.test_two_player_world import api, host_line


def _log(base):
    r = api(base, "GET", "/api/positions/log?limit=500", "josie", "owner")
    assert r.status_code == 200, r.text
    return r.json()["entries"]


def _wait_for(check, seconds=25):
    end = time.time() + seconds
    while time.time() < end:
        found = check()
        if found:
            return found
        time.sleep(0.5)
    return check()


def test_automatic_security_notices_a_burst_and_sign_in_guessing_and_does_nothing_to_anyone(tmp_path):
    from modules import auth as auth_module
    data = tmp_path / "data"
    data.mkdir()
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1",
               PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")
    port = _free_port()
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
                            cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(240):
            try:
                if httpx.get(base + "/health", timeout=1).status_code < 500:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        else:
            raise AssertionError("the server did not start")
        guests = [f"gst{i}" for i in range(6)]
        seed(data, "malm", *guests)

        # A moderator mutes six people inside a minute.
        for g in guests:
            r = api(base, "POST", "/api/governance/mute", "malm", "mod", json={"user_id": g})
            assert r.status_code == 200, r.text
        flags = _wait_for(lambda: [e for e in _log(base) if e["action"] == "AUTO_SECURITY_FLAG"])
        assert len(flags) == 1, flags
        assert flags[0]["actor_id"] == "system_security" and flags[0]["target_id"] == "malm"
        assert flags[0]["details"].startswith("rule=burst key=malm count=6")

        said = _wait_for(lambda: [m for m in host_line(base) if m["text"].startswith("Automatic security:")])
        assert said[-1]["text"] == ("Automatic security: One account sent 6 mutes, boots or other disciplinary commands "
                                    "in a minute. Nobody is on security duty, so it is with Jeremy.")
        items = api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]
        burst = [i for i in items if i["subject"].startswith("automatic security: burst malm")]
        assert len(burst) == 1 and burst[0]["urgency"] == "important"
        assert api(base, "GET", "/api/cricket/jeremy", "gst0", "guest").status_code == 403

        # It did nothing to the moderator: still free to work, not muted, not banned.
        assert api(base, "POST", "/api/governance/unmute", "malm", "mod", json={"user_id": "gst0"}).status_code == 200
        actions = {e["action"] for e in _log(base) if e["target_id"] == "malm"}
        assert actions == {"AUTO_SECURITY_FLAG"}

        # Someone guesses at an account's password five times.
        for _ in range(5):
            r = httpx.post(base + "/api/auth/login", json={"username": "gst1", "password": "wrong-guess-1"}, timeout=10)
            assert r.status_code == 401
        refused = [e for e in _log(base) if e["action"] == "SIGN_IN_FAILED"]
        assert len(refused) == 5 and all(e["target_id"] == "gst1" and e["address"] for e in refused)
        assert not any("wrong-guess" in str(e) for e in _log(base))          # never the password
        guessed = _wait_for(lambda: [e for e in _log(base) if e["action"] == "AUTO_SECURITY_FLAG"
                                     and "rule=guessing_account key=gst1" in e["details"]])
        assert len(guessed) == 1
        said = _wait_for(lambda: [m for m in host_line(base) if "failed to sign in as gst1" in m["text"]])
        assert said[-1]["text"].startswith("Automatic security: Someone failed to sign in as gst1 5 times in 10 minutes.")

        # The real password still works: guessing locked nobody out.
        ok = httpx.post(base + "/api/auth/login", json={"username": "gst1", "password": "gst1-Password-123!"}, timeout=10)
        assert ok.status_code == 200, ok.text

        # Said once: waiting does not repeat it.
        time.sleep(6)
        assert len([e for e in _log(base) if e["action"] == "AUTO_SECURITY_FLAG"]) == 2
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()


def test_the_security_page_names_what_automatic_security_writes():
    text = (ROOT / "static" / "positions.js").read_text(encoding="utf-8")
    assert "AUTO_SECURITY_FLAG: 'Automatic security noticed something'" in text or \
           'AUTO_SECURITY_FLAG: "Automatic security noticed something"' in text
    assert "SIGN_IN_FAILED" in text
