"""Personal mutes, staff and owner mutes, and the chat ban, on the real host (uvicorn main:app, sign-in required, real
accounts, real HTTP, real chat and audio sockets) and, when a browser is installed, through the real pages."""
from __future__ import annotations

import asyncio
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
import websockets

from modules import auth as auth_module
from tests.test_cricket_line_live import sign_in
from tests.test_positions_live import invite, ok, owner, seed, seed_owner, warned  # noqa: F401
from tests.test_two_player_world import ROOT, _free_port, api, host, tok  # noqa: F401  (host is the running-server fixture)

SHOTS = os.environ.get("CRICKET_SHOTS", "")


class ChatSocket:
    """One person's chat socket, as a page opens it, keeping every line it is sent."""

    def __init__(self, ws):
        self.ws, self.lines = ws, []

    @classmethod
    async def open(cls, port, user, role="guest", room="world"):
        ws = await websockets.connect(f"ws://127.0.0.1:{port}/ws/chat/{room}",
                                      additional_headers={"Authorization": "Bearer " + tok(user, role)})
        return cls(ws)

    async def hear(self, seconds=1.2):
        end = time.time() + seconds
        while time.time() < end:
            try:
                msg = json.loads(await asyncio.wait_for(self.ws.recv(), max(0.05, end - time.time())))
            except asyncio.TimeoutError:
                break
            if msg.get("type") == "chat":
                self.lines.append(msg["payload"]["text"])
        return list(self.lines)


def say(base, who, text, role="guest", room="world"):
    return api(base, "POST", f"/api/chat/rooms/{room}/send", who, role, json={"text": text})


def history(base, who, role="guest", room="world"):
    return [m["text"] for m in ok(api(base, "GET", f"/api/chat/rooms/{room}?limit=200", who, role))["recent_messages"]]


def test_a_personal_mute_hides_one_person_from_one_listener_and_nobody_is_told(host):
    base, port, data = host
    seed(data, "amy", "ben", "cy")
    seed_owner(data)

    async def run():
        amy = await ChatSocket.open(port, "amy")
        cy = await ChatSocket.open(port, "cy")
        ben = await ChatSocket.open(port, "ben")
        ok(say(base, "ben", "ben one"))
        assert "ben one" in await amy.hear() and "ben one" in await cy.hear()

        assert api(base, "POST", "/api/speech/mutes", "amy", "guest", json={"user_id": "amy"}).status_code == 400
        assert api(base, "POST", "/api/speech/mutes", "amy", "guest", json={}).status_code == 400
        assert httpx.post(base + "/api/speech/mutes", json={"user_id": "ben"}).status_code in (401, 403)
        mine = ok(api(base, "POST", "/api/speech/mutes", "amy", "guest", json={"user_id": "ben", "name": "Ben B"}))["mutes"]
        assert [(m["user"], m["name"]) for m in mine] == [("ben", "Ben B")]

        ok(say(base, "ben", "ben two"))
        ok(say(base, "cy", "cy one"))
        a, c, b = await amy.hear(), await cy.hear(), await ben.hear()
        assert "ben two" not in a and "cy one" in a                  # Amy hears Cy, not Ben
        assert "ben two" in c and "ben two" in b                    # nobody else is affected, and Ben is not told
        assert "ben one" not in history(base, "amy") and "ben two" not in history(base, "amy")   # not in what she reloads either
        assert {"ben one", "ben two", "cy one"} <= set(history(base, "cy"))
        assert ok(api(base, "GET", "/api/speech/mutes", "cy", "guest"))["mutes"] == []           # her list is hers
        hosting = api(base, "POST", "/api/speech/mutes", "amy", "guest", json={"user_id": "josie"})
        assert hosting.status_code == 403 and hosting.json()["detail"] == "You can't mute the host."   # the owner hosts

        ok(api(base, "DELETE", "/api/speech/mutes/ben", "amy", "guest"))
        ok(say(base, "ben", "ben three"))
        assert "ben three" in await amy.hear() and "ben one" in history(base, "amy")
        for s in (amy, cy, ben):
            await s.ws.close()

    asyncio.run(run())


def open_desk(base, port):
    """The owner's audio desk and one guest's microphone, through the real routes and sockets."""
    desk = ok(owner(base, "POST", "/api/participant-audio/rooms"), 201)
    origin = {"Origin": f"http://127.0.0.1:{port}"}
    return desk, origin


async def mic(port, base, desk, origin, user):
    """Connects `desk` (the host's side) once and a guest's side; returns (host socket, guest socket, guest invitation)."""
    path = lambda r: f'ws://127.0.0.1:{port}/api/participant-audio/rooms/{r["room"]}/peers/{r["peer"]}/media'
    host_ws = await websockets.connect(path(desk), additional_headers={"Authorization": "Bearer " + tok("josie", "owner"), **origin})
    await host_ws.send(json.dumps({"key": desk["key"], "sample_rate": 48000}))
    assert json.loads(await host_ws.recv()) == {"ok": True}
    guest = ok(api(base, "POST", f'/api/participant-audio/rooms/{desk["room"]}/peers', user, "guest", json={"consent": True}), 201)
    guest_ws = await websockets.connect(path(guest), additional_headers={"Authorization": "Bearer " + tok(user, "guest"), **origin})
    await guest_ws.send(json.dumps({"key": guest["key"], "sample_rate": 48000}))
    assert json.loads(await guest_ws.recv()) == {"ok": True}
    assert json.loads(await host_ws.recv())["actor"] == user
    return host_ws, guest_ws, guest


async def passes(host_ws, guest_ws, guest, seq):
    """Sends one frame; says whether the mixer's side received it."""
    frame = struct.pack("<Ihh", seq, 100, -100)
    await guest_ws.send(frame)
    try:
        got = await asyncio.wait_for(host_ws.recv(), 1.0)
    except asyncio.TimeoutError:
        return False
    assert got == bytes.fromhex(guest["peer"]) + frame
    return True


def test_staff_and_owner_mutes_silence_chat_and_microphone_and_the_owners_stays_the_owners(host):
    base, port, data = host
    seed(data, "hosty", "dan", "ella", "fay")
    seed_owner(data)
    invite(base, "hosty", "dan", "ella", "fay")
    event = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Mute day", "kind": "event", "rooms": []}), 201)["session"]
    ok(owner(base, "POST", f"/api/positions/sessions/{event['id']}/grants", json={"user": "hosty", "position": "host"}), 201)

    def mute(who, role, target, on=True):
        return api(base, "POST", f"/api/governance/{'mute' if on else 'unmute'}", who, role, json={"user_id": target})

    # a guest can mute nobody for the room
    assert mute("fay", "guest", "dan").status_code == 403

    async def run():
        desk, origin = open_desk(base, port)
        host_ws, dan_ws, dan = await mic(port, base, desk, origin, "dan")
        seq = 0
        assert await passes(host_ws, dan_ws, dan, seq); seq += 1               # before any mute: heard

        # staff mute: no chat and no microphone; staff can lift it
        ok(mute("hosty", "guest", "dan"))
        refused = say(base, "dan", "can anyone hear me")
        assert refused.status_code == 409 and "muted" in refused.json()["detail"], refused.text
        assert not await passes(host_ws, dan_ws, dan, seq); seq += 1
        ok(mute("hosty", "guest", "dan", on=False))
        ok(say(base, "dan", "now I can talk"))
        assert await passes(host_ws, dan_ws, dan, seq); seq += 1                # the frame counter stayed in step

        # the owner's mute: staff cannot lift it, take it over, or undo it by muting again
        ok(mute("josie", "owner", "dan"))
        for attempt in (mute("hosty", "guest", "dan", on=False), mute("hosty", "guest", "dan")):
            assert attempt.status_code == 403 and "Only the owner" in attempt.json()["detail"], attempt.text
        assert say(base, "dan", "hello?").status_code == 409
        assert not await passes(host_ws, dan_ws, dan, seq); seq += 1
        ok(mute("josie", "owner", "dan", on=False))
        assert await passes(host_ws, dan_ws, dan, seq); seq += 1
        assert mute("hosty", "guest", "josie").status_code == 403                # nobody mutes the owner
        for w in (host_ws, dan_ws):
            await w.close()

    asyncio.run(run())
    actions = [e["action"] for e in ok(owner(base, "GET", "/api/positions/log?limit=500"))["entries"]]
    assert actions.count("MUTE") >= 2 and actions.count("UNMUTE") >= 2


def test_the_chat_ban_is_the_owners_unless_given_it_stops_text_only_and_is_lifted_by_the_right_person(host):
    base, port, data = host
    seed(data, "hosty2", "gus", "hana", "boss2")
    seed_owner(data)
    invite(base, "hosty2", "gus", "hana", "boss2")
    event = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Ban day", "kind": "event", "rooms": []}), 201)["session"]
    ok(owner(base, "POST", f"/api/positions/sessions/{event['id']}/grants", json={"user": "hosty2", "position": "host"}), 201)

    def ban(who, role, target, on=True, reason="spam"):
        return api(base, "POST", f"/api/governance/{'chat-ban' if on else 'chat-unban'}", who, role,
                   json={"user_id": target, "reason": reason})

    # no position comes with it
    me = ok(api(base, "GET", "/api/positions/me", "hosty2", "guest"))
    assert "chat_ban" not in me["authorities"] and "mute" in me["authorities"]
    assert ban("hosty2", "guest", "gus").status_code == 403
    assert ban("hana", "guest", "gus").status_code == 403

    async def run():
        desk, origin = open_desk(base, port)
        host_ws, gus_ws, gus = await mic(port, base, desk, origin, "gus")
        ok(ban("josie", "owner", "gus"))
        refused = say(base, "gus", "hello")
        assert refused.status_code == 409 and "banned from chat" in refused.json()["detail"], refused.text
        chat = await ChatSocket.open(port, "gus")                                # the socket path refuses it too
        listener = await ChatSocket.open(port, "hana")
        await chat.ws.send(json.dumps({"type": "chat", "text": "through the socket"}))
        told = {}
        for _ in range(10):                                                      # past the presence notices: he is told, in words
            told = json.loads(await asyncio.wait_for(chat.ws.recv(), 3))
            if told["type"] == "error":
                break
        assert told["type"] == "error" and "banned from chat" in told["message"], told
        assert "through the socket" not in " ".join(await listener.hear(1.0))
        await listener.ws.send(json.dumps({"type": "chat", "text": "hana through the socket"}))   # the same road works for her
        assert "hana through the socket" in await listener.hear(1.0)
        assert await passes(host_ws, gus_ws, gus, 0)                             # banned from chat, not from speaking
        ok(say(base, "hana", "hana says hi"))
        assert "hana says hi" in await listener.hear(1.0)                        # and the rest of the room is as before
        assert ban("josie", "owner", "gus").status_code == 409                   # not twice
        assert ban("josie", "owner", "josie").status_code == 400
        assert ban("josie", "owner", "josie", on=False).status_code == 404
        for w in (host_ws, gus_ws, chat.ws, listener.ws):
            await w.close()

    asyncio.run(run())

    # given by name, the owner's extra: boss2 may ban from chat and lift what staff did, never the owner's own
    ok(owner(base, "POST", f"/api/positions/sessions/{event['id']}/grants",
             json={"user": "boss2", "position": "moderator", "extras": ["chat_ban"]}), 201)
    assert "chat_ban" in ok(api(base, "GET", "/api/positions/me", "boss2", "guest"))["authorities"]
    assert [(b["user"], b["by"]) for b in ok(owner(base, "GET", "/api/positions/me"))["chat_out"]] == [("gus", "josie")]
    refused = ban("boss2", "guest", "gus", on=False)                              # the owner's decision
    assert refused.status_code == 403 and "Only the owner" in refused.json()["detail"], refused.text
    assert ban("boss2", "guest", "josie").status_code == 403                      # nobody but the owner acts on the owner
    ok(ban("boss2", "guest", "hana"))
    seen = ok(api(base, "GET", "/api/positions/me", "boss2", "guest"))["chat_out"]
    assert [(b["user"], b["owners_decision"]) for b in seen] == [("gus", True), ("hana", False)]
    ok(ban("boss2", "guest", "hana", on=False))
    ok(ban("josie", "owner", "gus", on=False))
    assert say(base, "gus", "I'm back").status_code == 200
    actions = [e["action"] for e in ok(owner(base, "GET", "/api/positions/log?limit=500"))["entries"]]
    assert "CHAT_BAN" in actions and "CHAT_UNBAN" in actions


def test_on_the_real_pages_mute_chat_ban_and_a_guests_own_mute(host):
    sync_api = pytest.importorskip("playwright.sync_api")
    from tests.test_two_player_world import Walker
    base, port, data = host
    seed(data, "pia2", "quin", "staffy")
    seed_owner(data)
    invite(base, "pia2", "quin", "staffy")
    event = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Page mute day", "kind": "event", "rooms": []}), 201)["session"]
    ok(owner(base, "POST", f"/api/positions/sessions/{event['id']}/grants", json={"user": "staffy", "position": "host"}), 201)
    inside = lambda: {p["user"]: p for p in ok(owner(base, "GET", "/api/positions/me"))["inside"]}

    async def be_inside():
        spot = {"type": "presence", "room": "monument", "view": "wide", "pos": [700, 800], "char": "pete"}
        walkers = [await Walker.open(port, f"pl-{n}", n, "guest") for n in ("pia2", "quin", "staffy")]
        for w in walkers:
            await w.send(**spot)
        return walkers

    loop = asyncio.new_event_loop()
    walkers = loop.run_until_complete(be_inside())     # their pages stay open on the host while the browser checks run below
    try:
        with sync_api.sync_playwright() as p:
            try:
                browser = p.chromium.launch()
            except Exception as exc:
                pytest.skip(f"no browser here: {exc}")
            errors = []

            def page_for(user, role, url):
                context = browser.new_context(viewport={"width": 1280, "height": 820})
                sign_in(context, user, role)
                page = context.new_page()
                page.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
                page.goto(base + url)
                return page

            boss = page_for("josie", "owner", "/walk")
            boss.locator("#cricketBtn").click(timeout=40000)
            boss.locator("#cricketPeople summary").click()
            card = boss.locator("#cricketPeople .cr-card[data-person=pia2]")
            sync_api.expect(card).to_be_visible(timeout=30000)
            muted = card.get_by_role("switch", name="Muted")
            banned = card.get_by_role("switch", name="Banned from chat")
            note = boss.locator("#cricketPeople [role=status]")
            muted.click()
            sync_api.expect(note).to_contain_text("Pia2 is muted. No chat, and their microphone is not passed on.", timeout=20000)
            assert inside()["pia2"]["muted"] is True and inside()["pia2"]["owners_mute"] is False
            banned.click()
            sync_api.expect(note).to_contain_text("is banned from chat.", timeout=20000)
            boss.locator("#cricketOutChat summary").click()
            sync_api.expect(boss.locator("#cricketOutChat .cr-card[data-person=pia2]")).to_be_visible(timeout=20000)
            if SHOTS:
                boss.screenshot(path=str(Path(SHOTS) / "30_mute_and_chat_ban_owner.png"), full_page=True)

            # whoever holds only a host position sees the owner's mute, and cannot lift it
            staff = page_for("staffy", "guest", "/walk")
            staff.locator("#cricketBtn").click(timeout=40000)
            staff.locator("#cricketPeople summary").click()
            theirs = staff.locator("#cricketPeople .cr-card[data-person=pia2]")
            sync_api.expect(theirs).to_be_visible(timeout=30000)
            sync_api.expect(theirs.get_by_role("switch", name="Muted by the owner")).to_be_disabled(timeout=20000)
            assert theirs.get_by_role("switch", name="Banned from chat").count() == 0      # no position comes with it
            assert staff.locator("#cricketOutChat").is_hidden()
            if SHOTS:
                staff.screenshot(path=str(Path(SHOTS) / "31_owners_mute_seen_by_host.png"), full_page=True)

            boss.locator("#cricketOutChat .cr-card[data-person=pia2]").get_by_role("button", name="Let back into chat").click()
            sync_api.expect(boss.locator("#cricketOutChat [role=status]")).to_contain_text("can use chat again.", timeout=20000)
            muted.click()
            sync_api.expect(note).to_contain_text("Pia2 can speak again.", timeout=20000)
            assert inside()["pia2"]["muted"] is False

            # a guest's own mute, from the chat page and from the Cricket
            ok(say(base, "pia2", "pia2 on the chat page"))
            quin = page_for("quin", "guest", "/static/world_chat.html")
            line = quin.locator(".world-entry", has_text="pia2 on the chat page")
            sync_api.expect(line).to_be_visible(timeout=30000)
            assert quin.locator(".world-entry", has_text="Jeremy").locator(".world-mute").count() == 0      # the system is never muted
            line.get_by_role("button", name="Mute pia2 for yourself").click()
            sync_api.expect(quin.locator("[data-world-status]")).to_contain_text("is muted for you only", timeout=20000)
            sync_api.expect(quin.locator(".world-entry", has_text="pia2 on the chat page")).to_have_count(0, timeout=20000)
            assert "pia2 on the chat page" in history(base, "staffy")                             # nobody else lost it
            mine = page_for("quin", "guest", "/walk")
            mine.locator("#cricketBtn").click(timeout=40000)
            mine.locator("#cricketMuted summary").click()
            sync_api.expect(mine.locator("#cricketMuted .cr-card[data-person=pia2]")).to_be_visible(timeout=30000)
            if SHOTS:
                mine.screenshot(path=str(Path(SHOTS) / "32_guests_own_mute_list.png"), full_page=True)
            mine.locator("#cricketMuted .cr-card[data-person=pia2]").get_by_role("button", name="Unmute").click()
            sync_api.expect(mine.locator("#cricketMuted [role=status]")).to_contain_text("can hear", timeout=20000)
            assert ok(api(base, "GET", "/api/speech/mutes", "quin", "guest"))["mutes"] == []
            browser.close()
            assert errors == [], errors
    finally:
        async def close():
            for w in walkers:
                await w.ws.close()
        loop.run_until_complete(close())
        loop.close()
