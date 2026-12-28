"""Two people in Pub World on the real host (uvicorn main:app with auth enforced, real sockets, real HTTP).

The doors (modules/pubworld_doors.py) decide who is let in; once in, each walker sees the others standing in the same
picture: where they are, which avatar they wear, whether they walk, and their companion. A knock reaches the host
privately and the host's answer reaches only the visitor.
"""
from __future__ import annotations

import asyncio
from contextlib import contextmanager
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
    with running_host(tmp_path_factory.mktemp("two_player")) as live:
        yield live


@contextmanager
def running_host(data):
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
        assert (await vic.wait(lambda m: m["type"] == "doors"))["place"] == "knock"      # a private party looks like any closed door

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



def host_line(base, who="josie", role="owner"):
    r = api(base, "GET", "/api/chat/rooms/hostline?limit=200", who, role)
    assert r.status_code == 200, r.text
    return r.json()["recent_messages"]


def test_jeremy_tells_the_hosts_on_the_host_line_and_nobody_else_can_read_it(host):
    base, port, data = host

    async def run():
        josie = await Walker.open(port, "josie-4", "josie", "owner")
        kit = await Walker.open(port, "kit-page", "kit", "guest")
        await kit.send(type="knock", door="_place")
        knock = await josie.wait(lambda m: m["type"] == "door_knock" and m["user"] == "kit")
        line = next(m for m in host_line(base) if m.get("ref") == knock["id"] and m.get("actions"))
        assert line["user"] == "Jeremy" and line["system"] is True
        assert line["text"] == "kit is at the door requesting to enter. Shall we let them in?"
        assert [a["label"] for a in line["actions"]] == ["Let them in", "No"]
        assert line["actions"][0] == {"label": "Let them in", "post": "/api/pubworld/doors/answer", "body": {"knock_id": knock["id"], "let_in": True}}
        for role in ("guest", "crew", "security"):                       # guests, actors, crew (and security) never see it
            assert api(base, "GET", "/api/chat/rooms/hostline", "x", role).status_code == 403
        assert api(base, "GET", "/api/chat/rooms/hostline", "mo", "mod").status_code == 200

        # the host's button in Jeremy's line answers the knock; a no can carry a kind note, for the visitor alone
        act = line["actions"][1]
        r = api(base, "POST", act["post"], "josie", "owner", json=dict(act["body"], note="  Private  party tonight, come Friday! "))
        assert r.status_code == 200
        told = await kit.wait(lambda m: m["type"] == "knock_result" and m["result"] == "refused")
        assert told["note"] == "Private party tonight, come Friday!"
        done = await josie.wait(lambda m: m["type"] == "door_knock_done")
        assert "note" not in done
        after = [m["text"] for m in host_line(base) if m.get("ref") == knock["id"]]
        assert after[-1] == "kit was turned away by josie with a note."
        assert not any("Friday" in m["text"] for m in host_line(base))          # the note is never posted anywhere

        # "I'd like to speak with you": Jeremy says so, once a minute at most
        await kit.send(type="ask_host")
        assert (await kit.wait(lambda m: m["type"] == "ask_host_result"))["result"] == "told"
        assert (await josie.wait(lambda m: m["type"] == "host_asked"))["name"] == "kit"
        assert host_line(base)[-1]["text"] == "kit would like to speak with you."
        await kit.send(type="ask_host")
        assert (await kit.wait(lambda m: m["type"] == "ask_host_result"))["result"] == "already"
        for w in (josie, kit):
            await w.ws.close()

    asyncio.run(run())


def test_let_everyone_in_and_a_do_not_disturb_host_is_never_asked(host):
    base, port, data = host

    async def run():
        josie = await Walker.open(port, "josie-5", "josie", "owner")
        crowd = [await Walker.open(port, f"fan{i}-page", f"fan{i}", "guest") for i in range(3)]
        for w in crowd:
            await w.send(type="knock", door="_place")
        for i in range(3):
            await josie.wait(lambda m, i=i: m["type"] == "door_knock" and m["user"] == f"fan{i}")
        assert api(base, "POST", "/api/pubworld/doors/answer-all", "fan0", "guest").status_code == 403
        r = api(base, "POST", "/api/pubworld/doors/answer-all", "mo", "mod")
        assert r.status_code == 200 and sorted(r.json()["let_in"]) == ["fan0", "fan1", "fan2"]
        for w in crowd:
            assert (await w.wait(lambda m: m["type"] == "doors" and m["place"] == "in"))["place"] == "in"

        assert api(base, "POST", "/api/pubworld/doors/mode", "josie", "owner", json={"door": "_place", "mode": "dnd"}).status_code == 200
        shy = await Walker.open(port, "shy-page", "shy", "guest")
        before = len(host_line(base))
        await shy.send(type="ask_host")
        assert (await shy.wait(lambda m: m["type"] == "ask_host_result"))["result"] == "no_answer"
        await josie.none(lambda m: m["type"] == "host_asked")
        assert len(host_line(base)) == before
        api(base, "POST", "/api/pubworld/doors/mode", "josie", "owner", json={"door": "_place", "mode": "knock"})
        for w in [josie, shy] + crowd:
            await w.ws.close()

    asyncio.run(run())


def test_sir_purfluous_speaks_his_own_lines_in_the_waiting_room(host):
    base, port, data = host
    profile = json.loads((ROOT / "data" / "bots" / "sir_purfluous_waiting_room.json").read_text(encoding="utf-8"))
    for state in ("arrival", "pending", "approved", "denied"):
        r = httpx.get(base + "/api/governance/waiting-room/host", params={"state": state}, timeout=10)
        assert r.status_code == 200 and r.json()["line"] in profile["state_lines"][state]

sync_api = pytest.importorskip("playwright.sync_api")


def _signed_in(browser, user, role):
    ctx = browser.new_context(viewport={"width": 1400, "height": 860})
    ctx.add_init_script("sessionStorage.setItem('pubcast_token', %s); sessionStorage.setItem('pubcast_user', JSON.stringify({username:%s,user_id:%s,role:%s}));"
                        % (json.dumps(tok(user, role)), json.dumps(user), json.dumps(user), json.dumps(role)))
    page = ctx.new_page()
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    return ctx, page


def test_two_browsers_the_visitor_knocks_josie_lets_her_in_and_each_sees_the_other(host):
    base, port, data = host
    shots = ROOT / "handoffs" / "two_player_2026-11-30"
    shots.mkdir(parents=True, exist_ok=True)
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        except Exception as exc:
            pytest.skip(f"no Chromium available: {exc}")
        try:
            jctx, josie = _signed_in(browser, "josie", "owner")
            # Josie walks as the Walking girl, from the library
            josie.goto(base + "/walk?view=vortex_bar/main&avatar=walking-girl")
            josie.wait_for_function("document.documentElement.dataset.ready === '1' && window.PubCastWalk.S.doors && window.PubCastWalk.S.doors.host === true", timeout=40000)
            josie.wait_for_function("window.PubCastGLB && window.PubCastGLB.has(window.PubCastWalk.S.char)", timeout=40000)
            assert josie.locator("#doorPanel").is_visible() and josie.locator("#doorstep").is_hidden()

            vctx, vee = _signed_in(browser, "vee", "guest")
            vee.goto(base + "/walk?view=vortex_bar/main")
            vee.wait_for_function("document.documentElement.dataset.ready === '1' && window.PubCastWalk.S.doors", timeout=40000)
            vee.wait_for_function("!document.getElementById('doorstep').hidden", timeout=10000)
            assert "invite only" in vee.locator("#doorstep").inner_text()
            vee.screenshot(path=str(shots / "1_visitor_at_the_door.png"))
            # outside, her keys do nothing and Josie's page shows nobody
            held = vee.evaluate("window.PubCastWalk.S.pos.slice()")
            vee.keyboard.down("ArrowDown"); vee.wait_for_timeout(500); vee.keyboard.up("ArrowDown")
            assert vee.evaluate("window.PubCastWalk.S.pos.slice()") == held
            assert josie.evaluate("window.PubCastWalk.S.peers.size") == 0

            vee.click("#dsKnock")
            vee.wait_for_function("/waiting for someone to answer/.test(document.getElementById('dsStatus').textContent)", timeout=8000)
            card = josie.locator(".knock-card")
            card.wait_for(timeout=8000)
            assert card.inner_text().startswith("vee is at the door requesting to enter. Let them in?")
            josie.screenshot(path=str(shots / "2_josie_hears_the_knock.png"))
            card.get_by_role("button", name="Yes, let them in").click()

            # in: the doorstep lifts, she stands where visitors arrive... unless the link asked for a room that is open to her
            vee.wait_for_function("document.getElementById('doorstep').hidden && window.PubCastWalk.S.doors.place === 'in'", timeout=10000)
            assert vee.evaluate("window.PubCastWalk.S.room.id") != "dressing_room"
            # Vee puts on the Husky from the bundled previews; both walk into the Vortex Bar's main picture
            vee.click("#glbDemoHusky")
            vee.wait_for_function("window.PubCastGLB && window.PubCastGLB.has(window.PubCastWalk.S.char)", timeout=40000)
            for pg in (josie, vee):
                pg.evaluate("window.PubCastWalk.setView('vortex_bar', 'main', {force: true})")
            josie.wait_for_function("window.PubCastWalk.S.peers.has('vee') && window.PubCastWalk.S.peers.get('vee').avatar === 'husky'", timeout=15000)
            vee.wait_for_function("window.PubCastWalk.S.peers.has('josie')", timeout=15000)
            seen = josie.evaluate("(() => { const p = window.PubCastWalk.S.peers.get('vee'); return {avatar: p.avatar, name: p.name}; })()")
            assert seen == {"avatar": "husky", "name": "vee"}
            assert vee.evaluate("window.PubCastWalk.S.peers.get('josie').avatar") == "walking-girl"
            # each draws the other in that avatar (a loaded 3D body), at the right size for where they stand
            josie.wait_for_function("window.PubCastGLB.has('peer:vee')", timeout=40000)
            vee.wait_for_function("window.PubCastGLB.has('peer:josie')", timeout=40000)
            fig = josie.evaluate("(() => { const f = window.PubCastWalk.figureList().find(f => f.peer && !f.pet); return f && {glb: f.glb, H: f.H, tag: f.tag}; })()")
            assert fig and fig["glb"] == "peer:vee" and fig["tag"] == "vee" and fig["H"] > 20

            # Vee walks; Josie's page follows her smoothly to where she stopped
            start = josie.evaluate("window.PubCastWalk.S.peers.get('vee').pos.slice()")
            vee.keyboard.down("ArrowLeft"); vee.wait_for_timeout(1200); vee.keyboard.up("ArrowLeft"); vee.wait_for_timeout(400)
            there = vee.evaluate("window.PubCastWalk.S.pos.slice()")
            assert there != start
            josie.wait_for_function("(t) => { const p = window.PubCastWalk.S.peers.get('vee'); return p && Math.hypot(p.dp[0] - t[0], p.dp[1] - t[1]) < 3; }", arg=there, timeout=10000)
            josie.wait_for_timeout(300)
            josie.screenshot(path=str(shots / "3_josie_sees_vee_as_the_husky.png"))
            vee.screenshot(path=str(shots / "4_vee_sees_josie_as_the_walking_girl.png"))

            # Josie makes the way in an open house from her door panel
            josie.select_option("#dpMode", "open")
            josie.wait_for_function("/open house/.test(document.getElementById('dpStatus').textContent)", timeout=8000)
            assert json.loads((data / "pubworld" / "doors.json").read_text(encoding="utf-8"))["place"]["mode"] == "open"

            # Vee closes her page: she is gone from Josie's picture
            vctx.close()
            josie.wait_for_function("!window.PubCastWalk.S.peers.has('vee')", timeout=10000)
            josie.select_option("#dpMode", "knock")
            josie.wait_for_function("/is now knock/.test(document.getElementById('dpStatus').textContent)", timeout=8000)
            assert josie.errors == [] and vee.errors == []
            jctx.close()
        finally:
            browser.close()


def test_two_browsers_the_host_line_page_lets_a_visitor_in_and_the_waiting_room_says_so(host):
    base, port, data = host
    shots = ROOT / "handoffs" / "two_player_2026-11-30"
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(args=["--no-sandbox"])
        except Exception as exc:
            pytest.skip(f"no Chromium available: {exc}")
        try:
            jctx, line = _signed_in(browser, "josie", "owner")
            line.goto(base + "/host-line")
            line.wait_for_function("/Host line .* live/.test(document.querySelector('[data-world-status]').textContent)", timeout=20000)
            # an actor (crew) cannot open it
            cctx, crew = _signed_in(browser, "cam", "crew")
            crew.goto(base + "/host-line")
            crew.wait_for_function("/Host line unavailable/.test(document.querySelector('[data-world-status]').textContent)", timeout=20000)

            wctx, walk = _signed_in(browser, "josie", "owner")          # Josie's walker page, so a host is listening
            walk.goto(base + "/walk")
            walk.wait_for_function("window.PubCastWalk && window.PubCastWalk.S.doors && window.PubCastWalk.S.doors.host", timeout=40000)

            gctx, guest = _signed_in(browser, "gus", "guest")
            guest.goto(base + "/walk")
            guest.wait_for_function("!document.getElementById('doorstep').hidden && !document.getElementById('dsHost').hidden", timeout=40000)
            assert guest.locator("#dsWho").inner_text() == "Sir Purfluous"
            guest.click("#dsKnock")
            guest.wait_for_function("/waiting for someone to answer/.test(document.getElementById('dsStatus').textContent)", timeout=8000)

            entry = line.locator(".world-entry[data-system='true']", has_text="gus is at the door requesting to enter")
            entry.wait_for(timeout=10000)
            line.screenshot(path=str(shots / "5_jeremy_on_the_host_line.png"))
            entry.get_by_role("button", name="Let them in").click()
            guest.wait_for_function("document.getElementById('doorstep').hidden && window.PubCastWalk.S.doors.place === 'in'", timeout=10000)
            line.locator(".world-entry[data-system='true']", has_text="gus is in, let in by josie.").wait_for(timeout=10000)
            line.wait_for_function("[...document.querySelectorAll('.world-action-out')].some(e => e.textContent === 'Answered.')", timeout=10000)
            assert line.errors == [] and guest.errors == [] and walk.errors == []
            for c in (jctx, cctx, wctx, gctx):
                c.close()
        finally:
            browser.close()


def test_a_hidden_real_name_never_reaches_the_other_player_and_a_shown_one_does(host):
    """Name tags on the real host (Josie, 2026-12-09: the real name goes "under their handle if they would like to").
    What the page sends about itself never sets the AI mark or the real name; only the person's own saved choice does."""
    base, port, data = host

    async def run():
        josie = await Walker.open(port, "josie-tags", "josie", "owner")
        vee = await Walker.open(port, "vee-tags", "vee", "mod")          # hosts and moderators are always in
        r = api(base, "PUT", "/api/pubworld/nametag", "vee", "mod", json={"real_name": "Veronica Test", "show_real_name": False})
        assert r.status_code == 200 and r.json()["show_real_name"] is False, r.text
        await josie.send(type="presence", **here(pos=(300, 600)))
        await vee.send(type="presence", **here(real_name="typed by the page", ai=True))
        seen = await josie.wait(lambda m: m["type"] == "peer" and m["user"] == "vee")
        assert seen["real_name"] == "" and seen["ai"] is False and "Veronica" not in json.dumps(seen)

        r = api(base, "PUT", "/api/pubworld/nametag", "vee", "mod", json={"real_name": "Veronica Test", "show_real_name": True})
        assert r.status_code == 200, r.text
        shown = await josie.wait(lambda m: m["type"] == "peer" and m["user"] == "vee" and m["real_name"])
        assert shown["real_name"] == "Veronica Test"

        r = api(base, "PUT", "/api/pubworld/nametag", "vee", "mod", json={"real_name": "Veronica Test", "show_real_name": False})
        assert r.status_code == 200, r.text
        hidden = await josie.wait(lambda m: m["type"] == "peer" and m["user"] == "vee" and not m["real_name"])
        assert "Veronica" not in json.dumps(hidden)
        await vee.send(type="player_move", **here(pos=(410, 600), real_name="Veronica Test"))
        moved = await josie.wait(lambda m: m["type"] == "peer" and m["user"] == "vee" and m["pos"] == [410.0, 600.0])
        assert "Veronica" not in json.dumps(moved)
        await vee.ws.close(); await josie.ws.close()

    asyncio.run(run())
