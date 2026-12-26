"""Cricket Cadets on the real host (uvicorn main:app, sign-in enforced, temporary data folder, real HTTP), stopped and
started again.

The user, 2026-12-13: Cadets are "more advanced bots, which are capable of autonomously running various bits of
programmatic functions, such as operating a camera, following directions, helping to switch according to how they are
directed and according to styles that they are instructed to follow. Basically, the shift is to follow orders.
Complexities of orders."
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

from tests.test_cricket_roster_live import ROOT, _free_port
from tests.test_positions_live import seed
from tests.test_two_player_world import api, host_line


def wait_for(base, who, role, name, states, seconds=20):
    deadline = time.time() + seconds
    while time.time() < deadline:
        r = api(base, "GET", "/api/cricket/cadets", who, role)
        assert r.status_code == 200, r.text
        cadet = next(c for c in r.json()["cadets"] if c["name"] == name)
        latest = cadet["current"] or cadet["recent"][0]
        if latest["state"] in states:
            return latest
        time.sleep(0.2)
    raise AssertionError(f"the order never reached {states}: {latest}")


def program(base):
    r = api(base, "GET", "/api/cameras/program", "josie", "owner")
    assert r.status_code == 200, r.text
    return r.json()["source_id"]


def test_the_director_puts_a_cadet_on_the_switcher_and_it_follows_orders(tmp_path):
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

    def cams(base):
        for sid in ("cam_a", "cam_b", "cam_c"):
            r = api(base, "POST", "/api/cameras/register", "josie", "owner",
                    json={"source_id": sid, "name": sid.upper(), "transport": "virtual"})
            assert r.status_code == 200, r.text

    proc, base = start()
    try:
        seed(data, "dee", "ana")
        cams(base)
        r = api(base, "POST", "/api/positions/sessions", "josie", "owner",
                json={"name": "Taping", "kind": "shoot", "rooms": []})
        assert r.status_code in (200, 201), r.text
        sid = r.json()["session"]["id"]
        r = api(base, "POST", f"/api/positions/sessions/{sid}/grants", "josie", "owner",
                json={"user": "dee", "position": "director"})
        assert r.status_code in (200, 201), r.text

        # only the director and the owner give Cadets orders
        assert api(base, "GET", "/api/cricket/cadets", "ana", "guest").status_code == 403
        assert api(base, "POST", "/api/cricket/cadets", "ana", "guest", json={"name": "Pip"}).status_code == 403
        r = api(base, "POST", "/api/cricket/cadets", "dee", "guest", json={"name": "Pip", "equipment": "switcher"})
        assert r.status_code == 200, r.text
        assert api(base, "POST", "/api/cricket/cadets", "dee", "guest", json={"name": "Wren"}).status_code == 409
        seen = api(base, "GET", "/api/cricket/cadets", "dee", "guest").json()
        assert {c["id"] for c in seen["cameras"]} >= {"cam_a", "cam_b", "cam_c"} and seen["may_frame"] is False

        # an order written in plain lines, with a style: dissolves, a cue, a repeat
        assert api(base, "POST", "/api/cameras/switch", "josie", "owner",
                   json={"target": "program", "source_id": "cam_a"}).status_code == 200
        r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest", json={
            "text": "preview cam_b\ncut\ncue after the intro\ntake cam_c\nhold 0.2", "repeat": 1,
            "style": {"transition": "dissolve", "dissolve_ms": 500, "hold_after_take": 0}})
        assert r.status_code == 200, r.text
        assert r.json()["lines"] == ["preview cam_b", "cut", "cue after the intro", "program cam_c", "hold 0.2"]
        waiting = wait_for(base, "dee", "guest", "Pip", {"waiting_for_cue"})
        assert waiting["at_step"] == 3 and program(base) == "cam_b"
        assert api(base, "POST", "/api/cricket/cadets/Pip/cue", "ana", "guest").status_code == 403
        assert api(base, "POST", "/api/cricket/cadets/Pip/cue", "dee", "guest").status_code == 200
        assert wait_for(base, "dee", "guest", "Pip", {"done"})["state"] == "done"
        assert program(base) == "cam_c"

        # framing is still rehearsal: only the owner may order it, and a part that isn't running goes to Jeremy
        r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest", json={"text": "frame cam_a s1 m1"})
        assert r.status_code == 403, r.text
        r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "josie", "owner", json={"text": "frame cam_a s1 m1"})
        assert r.status_code == 200, r.text
        failed = wait_for(base, "josie", "owner", "Pip", {"failed"})
        assert "rehearsal is disabled" in failed["note"]
        jeremy = api(base, "GET", "/api/cricket", "josie", "owner").json()["jeremy"]
        assert any(i["subject"] == "Cadet Pip could not finish an order" and i["from"] == "Jeremy Cricket" for i in jeremy)

        # a camera that isn't there is refused before anything moves (the plan, step 1a)
        before = program(base)
        r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest", json={"text": "take cam_a\ntake nope"})
        assert r.status_code == 400, r.text
        assert "Line 2 (program nope): there's no camera called nope" in r.json()["detail"]
        time.sleep(0.3)
        assert program(base) == before

        # someone switching by hand takes the switcher back at once
        r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest",
                json={"text": "take cam_a\nhold 30\ntake cam_b"})
        assert r.status_code == 200, r.text
        deadline = time.time() + 10
        while program(base) != "cam_a" and time.time() < deadline:
            time.sleep(0.1)
        assert api(base, "POST", "/api/cameras/switch", "dee", "mod",
                   json={"target": "program", "source_id": "cam_c"}).status_code == 200
        gone = wait_for(base, "dee", "guest", "Pip", {"let_go"})
        assert "switched by hand" in gone["note"]
        time.sleep(0.5)
        assert program(base) == "cam_c"

        # Accepted manual commands also take over when both switcher buses already show the same camera.
        r = api(base, "POST", "/api/switcher/preview/cam_c", "dee", "mod")
        assert r.status_code == 200 and r.json()["program"] == r.json()["preview"] == "cam_c", r.text
        for path in ("/api/switcher/cut/cam_c", "/api/switcher/preview/cam_c", "/api/switcher/cut"):
            r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest",
                    json={"text": "cue\ntake cam_a"})
            assert r.status_code == 200, r.text
            order_id = r.json()["id"]
            assert wait_for(base, "dee", "guest", "Pip", {"waiting_for_cue"})["id"] == order_id
            assert api(base, "POST", path, "ana", "guest").status_code == 403
            assert api(base, "POST", "/api/switcher/preview/nope", "dee", "mod").status_code == 404
            assert wait_for(base, "dee", "guest", "Pip", {"waiting_for_cue"})["id"] == order_id
            r = api(base, "POST", path, "dee", "mod")
            assert r.status_code == 200 and r.json()["program"] == r.json()["preview"] == "cam_c", r.text
            released = wait_for(base, "dee", "guest", "Pip", {"let_go"}, seconds=2)
            assert released["id"] == order_id and "switched by hand" in released["note"]

        # the security log: the Cadet as the one who switched, and who gave the order
        log = api(base, "GET", "/api/positions/log?limit=300", "josie", "owner").json()["entries"]
        switches = [e for e in log if e["action"] == "CADET_SWITCH"]
        assert switches and all(e["actor_id"] == "cadet:Pip" and "given_by=" in e["details"] for e in switches)
        assert {"CADET_PUT_ON", "CADET_ORDER", "CADET_CUE", "CADET_ORDER_DONE", "CADET_STEP_FAILED", "CADET_LET_GO"} \
            <= {e["action"] for e in log}

        # an order waiting for its cue when the program stops
        r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest", json={"text": "cue\ntake cam_a"})
        assert r.status_code == 200, r.text
        wait_for(base, "dee", "guest", "Pip", {"waiting_for_cue"})
    finally:
        stop(proc)

    proc, base = start()
    try:
        cams(base)
        cadet = next(c for c in api(base, "GET", "/api/cricket/cadets", "josie", "owner").json()["cadets"]
                     if c["name"] == "Pip")
        assert cadet["current"] is None and cadet["equipment"] == "switcher"
        assert cadet["recent"][0]["state"] == "stopped" and "restarted" in cadet["recent"][0]["note"]
        time.sleep(1)
        assert program(base) != "cam_a"                                # nothing was taken by itself
        r = api(base, "POST", "/api/cricket/cadets/Pip/stand-down", "dee", "guest")
        assert r.status_code == 200, r.text                            # dee is still the director after the restart
        assert api(base, "GET", "/api/cricket/cadets", "dee", "guest").json()["cadets"] == []
    finally:
        stop(proc)


def test_manual_takeover_still_reaches_the_switcher_cadet_after_lifespan_reentry(tmp_path):
    from tests.host_lifespan_helpers import run_isolated_host

    run_isolated_host(r'''
import os
import time

from fastapi.testclient import TestClient

os.environ["PUBCAST_ENFORCE_AUTH"] = "1"
import main

with TestClient(main.app) as first:
    setup = first.post("/api/auth/setup", json={"username": "cadet-owner", "password": "Cadet-fixture-pass!29",
                                               "confirm_password": "Cadet-fixture-pass!29"})
    assert setup.status_code == 201, setup.text
    headers = {"Authorization": "Bearer " + setup.json()["access_token"]}
    assert first.post("/api/cricket/cadets", headers=headers, json={"name": "Pip", "equipment": "switcher"}).is_success

with TestClient(main.app) as second:
    base = "/api/cricket/cadets"
    program = second.get("/api/switcher/state", headers=headers).json()["program"]
    started = second.post(f"{base}/Pip/orders", headers=headers, json={"text": "cue"})
    assert started.is_success, started.text
    order_id = started.json()["id"]
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        cadet = second.get(base, headers=headers).json()["cadets"][0]
        if (cadet["current"] or {}).get("state") == "waiting_for_cue":
            break
        time.sleep(0.05)
    else:
        raise AssertionError("The re-entered host did not run the Cadet order")
    assert second.post(f"/api/switcher/cut/{program}", headers=headers).is_success
    cadet = second.get(base, headers=headers).json()["cadets"][0]
    assert cadet["current"] is None and cadet["recent"][0]["id"] == order_id, cadet
    assert cadet["recent"][0]["state"] == "let_go", cadet
''', tmp_path / "data")


def test_the_cricket_panel_has_the_cadets_section():
    page = (Path(ROOT) / "static" / "cricket_line.js").read_text(encoding="utf-8")
    for words in ("section('cricketCadets', 'Cadets')", "'/api/cricket/cadets'", "press(cadets, 'Put on'",
                  "`camera:${c.id}`", "Give the order", "'/cue'", "'/answer'", "Stand down", "Who the Cadets can see"):
        assert words in page
    # the owner, 2026-12-13: everywhere but the dressing room is fair game, so there is no "don't film me" box
    assert "dont-film" not in page and "Don’t film me" not in page


def test_cadets_see_who_is_here_leave_out_the_dressing_room_wait_ask_for_help_and_last_across_a_restart(tmp_path):
    """The plan's steps 2, 6, 7 and 8 on the real host: walkers who proved who they are, nobody in the dressing room
    (the owner, 2026-12-13: "The only place that cannot be filmed is the dressing room. Everywhere else, I'm sorry, is
    fair game."), an order that waits on a person, the Cadet asking Jeremy Cricket on the host line with a button per
    choice, and a Cadet on one camera kept across a restart."""
    import asyncio
    from modules import auth as auth_module
    from tests.test_two_player_world import Walker, here
    data = tmp_path / "data"
    data.mkdir()
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1", PUBCAST_CADET_HELP_WAIT="30",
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

    def who(base):
        r = api(base, "GET", "/api/cricket/cadets/who", "dee", "guest")
        assert r.status_code == 200, r.text
        return {p["key"]: p for p in r.json()["people"]}

    def until(check, seconds=20):
        deadline = time.time() + seconds
        while time.time() < deadline:
            value = check()
            if value:
                return value
            time.sleep(0.2)
        raise AssertionError("never happened")

    proc, base, port = start()
    try:
        seed(data, "dee", "sam", "kit")
        for sid in ("cam_a", "cam_b", "cam_c"):
            assert api(base, "POST", "/api/cameras/register", "josie", "owner",
                       json={"source_id": sid, "name": sid.upper(), "transport": "virtual"}).status_code == 200
        r = api(base, "POST", "/api/positions/sessions", "josie", "owner", json={"name": "Taping", "kind": "shoot", "rooms": []})
        sid = r.json()["session"]["id"]
        assert api(base, "POST", f"/api/positions/sessions/{sid}/grants", "josie", "owner",
                   json={"user": "dee", "position": "director"}).status_code in (200, 201)
        assert api(base, "POST", "/api/pubworld/doors/mode", "josie", "owner",
                   json={"door": "_place", "mode": "open"}).status_code == 200
        assert api(base, "POST", "/api/cameras/switch", "josie", "owner",
                   json={"target": "program", "source_id": "cam_a"}).status_code == 200

        async def walk():
            sam = await Walker.open(port, "sam-page", "sam", "guest")
            await sam.send(type="presence", **here())
            seen = until(lambda: "sam" in who(base) and who(base))
            assert seen["sam"]["left_out"] is None and seen["sam"]["kind"] == "walker"
            assert api(base, "GET", "/api/cricket/cadets/who", "sam", "guest").status_code == 403   # the director's view

            # there is no "don't film me" any more
            assert api(base, "POST", "/api/cricket/cadets/dont-film", "sam", "guest", json={"on": True}).status_code in (404, 405)
            # the owner walking in the dressing room is left out, even named; an order naming her is refused
            josie = await Walker.open(port, "josie-page", "josie", "owner")
            await josie.send(type="presence", **here(room="dressing_room"))
            seen = until(lambda: "josie" in who(base) and who(base))
            assert seen["josie"]["left_out"] == "josie is in the dressing room, and the dressing room is never filmed.", seen["josie"]
            assert api(base, "POST", "/api/cricket/cadets", "dee", "guest", json={"name": "Pip"}).status_code == 200
            r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest", json={"text": "wide cam_a\ncover cam_b josie"})
            assert r.status_code == 400 and "Line 2: josie is in the dressing room" in r.json()["detail"], r.text
            r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest", json={"text": "wide cam_a\ncover cam_b sam"})
            assert r.status_code == 200, r.text                     # sam in the bar is fair game
            wait_for(base, "dee", "guest", "Pip", {"done"})
            await josie.ws.close()
            r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest", json={"text": "take cam_b\nwhen gus talks: cut"})
            assert r.status_code == 400 and "gus isn't here" in r.json()["detail"], r.text
            r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest", json={"text": "take cam_b\nrecord"})
            assert r.status_code == 400 and "never starts or stops recording" in r.json()["detail"], r.text
            assert program(base) == "cam_a"

            # an order that waits on sam; sam leaves while it waits, so the Cadet asks on the host line
            r = api(base, "POST", "/api/cricket/cadets/Pip/orders", "dee", "guest", json={"text": "when sam talks: take cam_b\ntake cam_c"})
            assert r.status_code == 200, r.text
            await sam.ws.close()
            asking = until(lambda: (lambda o: o if o["state"] == "waiting_for_help" else None)(
                wait_for(base, "dee", "guest", "Pip", {"waiting_for_help", "running"})))
            assert asking["question"]["choices"] == ["Keep waiting for them", "Skip this step", "Stop the order"]
            line = until(lambda: [m for m in host_line(base) if "Cadet Pip asks" in m["text"]])
            buttons = line[-1].get("actions") or []
            assert [b["label"] for b in buttons] == asking["question"]["choices"]
            assert buttons[1]["post"] == "/api/cricket/cadets/Pip/answer"
            assert api(base, "POST", buttons[1]["post"], "sam", "guest", json=buttons[1]["body"]).status_code == 403
            r = api(base, "POST", buttons[1]["post"], "dee", "guest", json=buttons[1]["body"])
            assert r.status_code == 200, r.text
            done = wait_for(base, "dee", "guest", "Pip", {"done"})
            assert program(base) == "cam_c" and any("dee answered: Skip this step" in c for c in done["choices"])

        asyncio.run(walk())

        # a Cadet on one camera of its own works that camera only
        r = api(base, "POST", "/api/cricket/cadets", "josie", "owner", json={"name": "Wren", "equipment": "camera:cam_c"})
        assert r.status_code == 200 and r.json()["equipment_words"] == "Camera cam_c", r.text
        r = api(base, "POST", "/api/cricket/cadets/Wren/orders", "josie", "owner", json={"text": "take cam_a"})
        assert r.status_code == 400 and "works that camera only" in r.json()["detail"], r.text

        log = api(base, "GET", "/api/positions/log?limit=300", "josie", "owner").json()["entries"]
        actions = {e["action"] for e in log}
        assert {"CADET_HELP_ASKED", "CADET_HELP_ANSWER", "CADET_CHOICE"} <= actions
    finally:
        stop(proc)

    proc, base, port = start()
    try:
        cadets = {c["name"]: c for c in api(base, "GET", "/api/cricket/cadets", "dee", "guest").json()["cadets"]}
        assert cadets["Wren"]["equipment"] == "camera:cam_c" and cadets["Pip"]["current"] is None
    finally:
        stop(proc)
