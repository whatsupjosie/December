"""Two people in Pub World on the real host (uvicorn main:app with auth enforced, real sockets, real HTTP).

The doors (modules/pubworld_doors.py) decide who is let in; once in, each walker sees the others standing in the same
picture: where they are, which avatar they wear, whether they walk, and their companion. A knock reaches the host
privately and the host's answer reaches only the visitor.
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

websockets = pytest.importorskip("websockets")

from modules import auth as auth_module  # noqa: E402
from modules.auth import create_access_token  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    data = tmp_path_factory.mktemp("two_player")
    port = _free_port()
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1", PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")
    log = open(data / "host.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
                            cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 90
        while time.time() < deadline:
            if proc.poll() is not None:
                log.flush()
                raise AssertionError("PubCast host exited during startup:\n" + (data / "host.log").read_text(encoding="utf-8")[-3000:])
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            time.sleep(0.2)
        else:
            raise AssertionError("PubCast host did not come up within 90 s")
        yield base, port, data
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(5)
        log.close()


def tok(user, role):
    return create_access_token({"sub": user, "role": role})


def api(base, method, path, who, role, **kw):
    return httpx.request(method, base + path, headers={"Authorization": "Bearer " + tok(who, role)}, timeout=15, **kw)


class Walker:
    """One page's socket: proves who it is like static/world_walk_live.js, and keeps every message it is sent."""

    def __init__(self, ws):
        self.ws, self.inbox = ws, []

    @classmethod
    async def open(cls, port, client_id, user, role):
        ws = await websockets.connect(f"ws://127.0.0.1:{port}/pubworld/ws/{client_id}")
        await ws.send(json.dumps({"type": "auth", "token": tok(user, role)}))
        w = cls(ws)
        await w.wait(lambda m: m["type"] == "doors")
        return w

    async def send(self, **msg):
        await self.ws.send(json.dumps(msg))

    async def wait(self, pred, seconds=6.0):
        for i, m in enumerate(self.inbox):
            if pred(m):
                return self.inbox.pop(i)
        end = time.time() + seconds
        while time.time() < end:
            try:
                m = json.loads(await asyncio.wait_for(self.ws.recv(), max(0.05, end - time.time())))
            except asyncio.TimeoutError:
                break
            if pred(m):
                return m
            self.inbox.append(m)
        raise AssertionError("never received the expected message; got " + json.dumps([m.get("type") for m in self.inbox]))

    async def none(self, pred, seconds=1.0):
        try:
            m = await self.wait(pred, seconds)
        except AssertionError:
            return
        raise AssertionError("received a message it should not have: " + json.dumps(m))

    def last_doors(self):
        return [m for m in self.inbox if m["type"] == "doors"]


def here(room="vortex_bar", view="main", pos=(400, 600), **extra):
    return dict({"room": room, "view": view, "pos": list(pos), "char": "pete"}, **extra)


def test_a_visitor_knocks_the_host_lets_them_in_and_they_see_each_other_walk(host):
    base, port, data = host

    async def run():
        josie = await Walker.open(port, "josie-page", "josie", "owner")
        sam = await Walker.open(port, "sam-page", "sam", "guest")
        # the doors are locked by default: sam is outside, and a room sam reports is not shown to anyone
        await sam.send(type="presence", **here(avatar="walking-girl"))
        closed = await sam.wait(lambda m: m["type"] == "door_closed")
        assert closed["place"] == "knock" and closed["room"] == "vortex_bar" and closed["arrival"] == "monument"
        await josie.send(type="presence", **here(pos=(300, 600), avatar="husky"))
        await josie.wait(lambda m: m["type"] == "peers" and m["peers"] == [])
        await josie.none(lambda m: m["type"] == "peer" and m["user"] == "sam")

        # sam knocks; the host hears it privately, and nothing goes to chat
        await sam.send(type="knock", door="_place")
        assert (await sam.wait(lambda m: m["type"] == "knock_result"))["result"] == "waiting"
        knock = await josie.wait(lambda m: m["type"] == "door_knock")
        assert knock["user"] == "sam" and knock["name"] == "sam" and knock["label"] == "the way in"

        # a guest cannot answer, a moderator can
        assert api(base, "POST", "/api/pubworld/doors/answer", "sam", "guest", json={"knock_id": knock["id"], "let_in": True}).status_code == 403
        r = api(base, "POST", "/api/pubworld/doors/answer", "mo", "mod", json={"knock_id": knock["id"], "let_in": True})
        assert r.status_code == 200, r.text
        assert (await sam.wait(lambda m: m["type"] == "knock_result"))["result"] == "in"
        assert (await sam.wait(lambda m: m["type"] == "doors"))["place"] == "in"
        assert (await josie.wait(lambda m: m["type"] == "door_knock_done"))["outcome"] == "in"

        # now in: sam is told who is here, and josie sees sam arrive in sam's own avatar
        await sam.send(type="presence", **here(avatar="walking-girl"))
        peers = await sam.wait(lambda m: m["type"] == "peers")
        assert [p["user"] for p in peers["peers"]] == ["josie"] and peers["peers"][0]["avatar"] == "husky"
        seen = await josie.wait(lambda m: m["type"] == "peer" and m["user"] == "sam")
        assert seen["avatar"] == "walking-girl" and seen["pos"] == [400.0, 600.0] and "fps" not in seen and "rtt_ms" not in seen

        # walking: quick moves arrive between presence reports, with the direction and the companion
        await sam.send(type="player_move", **here(pos=(420, 610), vx=2, vy=1, moving=True, avatar="walking-girl",
                                                   pet={"avatar": "husky", "name": "Rex", "pos": [430, 615], "act": "follow", "mood": "happy"}))
        moved = await josie.wait(lambda m: m["type"] == "peer" and m["user"] == "sam" and m["pos"] == [420.0, 610.0])
        assert moved["moving"] is True and moved["vx"] == 2.0 and moved["pet"]["name"] == "Rex" and moved["pet"]["act"] == "follow"

        # sam walks into another picture: josie is told sam left hers
        await sam.send(type="player_move", **here(view="stage", pos=(100, 500), avatar="walking-girl"))
        await josie.wait(lambda m: m["type"] == "peer_left" and m["user"] == "sam")
        await sam.send(type="player_move", **here(pos=(410, 600), avatar="walking-girl"))
        await josie.wait(lambda m: m["type"] == "peer" and m["user"] == "sam")

        # sam closes the page: gone from josie's picture
        await sam.ws.close()
        await josie.wait(lambda m: m["type"] == "peer_left" and m["user"] == "sam")
        await josie.ws.close()

    asyncio.run(run())


def test_no_makes_them_wait_and_do_not_disturb_is_never_heard(host):
    base, port, data = host

    async def run():
        josie = await Walker.open(port, "josie-2", "josie", "owner")
        vic = await Walker.open(port, "vic-page", "vic", "viewer")
        await vic.send(type="knock", door="_place")
        assert (await vic.wait(lambda m: m["type"] == "knock_result"))["result"] == "waiting"
        knock = await josie.wait(lambda m: m["type"] == "door_knock" and m["user"] == "vic")
        assert api(base, "POST", "/api/pubworld/doors/answer", "josie", "owner", json={"knock_id": knock["id"], "let_in": False}).status_code == 200
        assert (await vic.wait(lambda m: m["type"] == "knock_result"))["result"] == "refused"
        await vic.send(type="knock", door="_place")
        again = await vic.wait(lambda m: m["type"] == "knock_result")
        assert again["result"] == "wait" and 55 <= again["retry_in"] <= 60
        await josie.none(lambda m: m["type"] == "door_knock")

        # only an admin or the owner changes a door; then nobody's knock is heard at all
        assert api(base, "POST", "/api/pubworld/doors/mode", "mo", "mod", json={"door": "_place", "mode": "dnd"}).status_code == 403
        r = api(base, "POST", "/api/pubworld/doors/mode", "josie", "owner", json={"door": "_place", "mode": "dnd"})
        assert r.status_code == 200 and r.json()["place"]["mode"] == "dnd"
        wren = await Walker.open(port, "wren-page", "wren", "guest")
        await wren.send(type="knock", door="_place")
        assert (await wren.wait(lambda m: m["type"] == "knock_result"))["result"] == "no_answer"
        await josie.none(lambda m: m["type"] == "door_knock")

        # an invite still gets through do not disturb, and every page is told at once
        r = api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner", json={"door": "_place", "user_id": "wren", "invited": True})
        assert r.status_code == 200 and r.json()["place"]["invited"] == ["wren"]
        assert (await wren.wait(lambda m: m["type"] == "doors" and m["place"] == "in"))["rooms"]["vortex_bar"] == "in"
        assert (await vic.wait(lambda m: m["type"] == "doors"))["place"] == "closed"

        # an open house lets anyone walk in, and the settings survive on disk
        assert api(base, "POST", "/api/pubworld/doors/mode", "josie", "owner", json={"door": "_place", "mode": "open"}).status_code == 200
        await vic.wait(lambda m: m["type"] == "doors" and m["place"] == "in")
        saved = json.loads((data / "pubworld" / "doors.json").read_text(encoding="utf-8"))
        assert saved["place"] == {"mode": "open", "invited": ["wren"]}
        for w in (josie, vic, wren):
            await w.ws.close()
        api(base, "POST", "/api/pubworld/doors/mode", "josie", "owner", json={"door": "_place", "mode": "knock"})

    asyncio.run(run())


def test_a_visitor_who_leaves_takes_their_knock_with_them_and_a_new_host_page_sees_waiting_knocks(host):
    base, port, data = host

    async def run():
        uma = await Walker.open(port, "uma-page", "uma", "guest")
        await uma.send(type="knock", door="_place")
        assert (await uma.wait(lambda m: m["type"] == "knock_result"))["result"] == "no_answer"     # nobody home
        josie = await Walker.open(port, "josie-3", "josie", "owner")
        await uma.send(type="knock", door="_place")
        await josie.wait(lambda m: m["type"] == "door_knock" and m["user"] == "uma")
        late = await Walker.open(port, "mo-page", "mo", "mod")                     # a host page opened later is shown the knock waiting
        await late.wait(lambda m: m["type"] == "door_knock" and m["user"] == "uma")
        await uma.ws.close()
        done = await josie.wait(lambda m: m["type"] == "door_knock_done")
        assert done["outcome"] == "left"
        assert api(base, "GET", "/api/pubworld/doors", "josie", "owner").json()["knocks"] == []
        assert api(base, "GET", "/api/pubworld/doors", "uma", "guest").status_code == 403
        for w in (josie, late):
            await w.ws.close()

    asyncio.run(run())
