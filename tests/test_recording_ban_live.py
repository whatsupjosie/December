"""Guests can't record unless the host lifts the ban, on the real host: uvicorn main:app with sign-in enforced, a
temporary data folder, real accounts and real HTTP, stopped and started again.

The user, 2026-12-13: "Guests should not be able to record unless the host lifts that ban." The pages
(static/record_permission.js) ask GET /api/positions/recording before any recorder starts; the studio's own recorder
was already staff-only, and this checks it still is.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import httpx

from tests.test_cricket_roster_live import ROOT, _free_port
from tests.test_positions_live import seed, seed_owner
from tests.test_two_player_world import api


def ok(response, status=200):
    assert response.status_code == status, f"{response.status_code} {response.text}"
    return response.json()


def may(base, who, role="guest", room="studio"):
    return ok(api(base, "GET", f"/api/positions/recording?room={room}", who, role))


def test_guests_are_blocked_until_the_host_lifts_the_ban_and_it_lasts_a_restart(tmp_path):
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
        seed(data, "dee", "ana", "mo")                                                # real accounts, once the server made its database
        seed_owner(data)
        # signed out: no answer but "sign in"
        assert httpx.get(base + "/api/positions/recording?room=studio", timeout=10).status_code in (401, 403)

        # a guest is refused everywhere: the pages' question and the studio's own recorder
        answer = may(base, "ana")
        assert answer["allowed"] is False and answer["reason"] == "Guests can't record here. The host can let everyone record."
        assert api(base, "POST", "/api/recording/start", "ana", "guest", json={}).status_code == 403
        assert api(base, "POST", "/api/studio/actions/recording.start", "ana", "guest", json={}).status_code == 403
        spec = {"take_id": "take_ana_0001", "production_id": "prod_ana_0001", "source_id": "p25d_program",
                "mime": "video/webm", "bytes": 1024, "chain": "0" * 64, "width": 1280, "height": 720,
                "duration_ms": 1000, "manifest": {}}
        r = api(base, "POST", "/api/studio25d/recordings", "ana", "guest", json=spec)
        assert r.status_code == 403 and "studio operator" in r.text, r.text            # the 2.5D studio's upload
        assert may(base, "josie", "owner")["allowed"] is True

        # the owner opens an evening and makes dee its host; ana can't lift the ban, dee can
        party = ok(api(base, "POST", "/api/positions/sessions", "josie", "owner",
                       json={"name": "Evening", "kind": "gathering", "rooms": []}), 201)["session"]
        ok(api(base, "POST", f"/api/positions/sessions/{party['id']}/grants", "josie", "owner",
               json={"user": "dee", "position": "host"}), 201)
        ok(api(base, "POST", f"/api/positions/sessions/{party['id']}/grants", "josie", "owner",
               json={"user": "mo", "position": "moderator"}), 201)
        assert may(base, "dee")["allowed"] is True                                   # the host records
        assert may(base, "ana")["allowed"] is False
        me = ok(api(base, "GET", "/api/positions/me", "dee", "guest"))
        assert [s["session"] for s in me["recording_switches"]] == ["Evening"]
        assert ok(api(base, "GET", "/api/positions/me", "ana", "guest"))["recording_switches"] == []
        for who in ("ana", "mo"):
            r = api(base, "POST", "/api/positions/recording", who, "guest", json={"session_id": party["id"], "anyone": True})
            assert r.status_code == 403, (who, r.text)
        assert api(base, "POST", "/api/positions/recording", "dee", "guest", json={"anyone": True}).status_code == 403
        ok(api(base, "POST", "/api/positions/recording", "dee", "guest", json={"session_id": party["id"], "anyone": True}))
        answer = may(base, "ana")
        assert answer["allowed"] is True and answer["session"] == "Evening" and answer["anyone_records"] is True
        assert may(base, "ana", room="dressing_room")["allowed"] is False            # never in the dressing room
        assert api(base, "POST", "/api/recording/start", "ana", "guest", json={}).status_code == 403  # the studio's recorder stays staff-only
    finally:
        stop(proc)

    proc, base = start()                                                              # stopped and started again
    try:
        assert may(base, "ana")["allowed"] is True                                    # the host's choice was kept
        ok(api(base, "POST", "/api/positions/recording", "dee", "guest", json={"session_id": party["id"], "anyone": False}))
        assert may(base, "ana")["allowed"] is False
        assert may(base, "dee")["allowed"] is True

        # where no session is open, the owner's own switch decides
        ok(api(base, "POST", f"/api/positions/sessions/{party['id']}/close", "josie", "owner"))
        assert may(base, "ana", room="lobby")["allowed"] is False
        ok(api(base, "POST", "/api/positions/recording", "josie", "owner", json={"session_id": "", "anyone": True}))
        assert may(base, "ana", room="lobby")["allowed"] is True
        assert ok(api(base, "GET", "/api/positions", "josie", "owner"))["house_records"] is True
        ok(api(base, "POST", "/api/positions/recording", "josie", "owner", json={"session_id": "", "anyone": False}))
        assert may(base, "ana", room="lobby")["allowed"] is False

        # the pages' own scripts are served
        r = httpx.get(base + "/static/record_permission.js", timeout=10)
        assert r.status_code == 200 and "PubCastRecordPermission" in r.text
        for page in ("/static/stage.html", "/static/stage_3d.html", "/static/stage_panoramic.html",
                     "/static/production25d.html", "/static/camera_connect.html"):
            page_text = httpx.get(base + page, timeout=10)
            assert page_text.status_code == 200 and "record_permission.js" in page_text.text, page
    finally:
        stop(proc)
