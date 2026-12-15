"""The private line on the real host (uvicorn main:app with auth enforced, real HTTP, real walker sockets) and, when a
browser is installed, through the real walking page and host line."""
from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path

import httpx
import pytest

from tests.test_two_player_world import Walker, api, host, tok  # noqa: F401  (host is the running-server fixture)

SHOTS = os.environ.get("CRICKET_SHOTS", "")


def line(base, who, role):
    r = api(base, "GET", "/api/cricket", who, role)
    assert r.status_code == 200, r.text
    return r.json()


def test_report_reaches_only_the_right_people_and_the_answer_comes_back(host):
    base, port, data = host

    async def run():
        josie = await Walker.open(port, "cl-josie", "josie", "owner")
        # outside the door there is no Cricket yet
        r = api(base, "POST", "/api/cricket/reports", "sam", "guest", json={"kind": "help", "text": "hello"})
        assert r.status_code == 403 and "inside" in r.json()["detail"]
        for guest in ("sam", "vic"):
            assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                       json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200
        sam = await Walker.open(port, "cl-sam", "sam", "guest")
        vic = await Walker.open(port, "cl-vic", "vic", "guest")

        r = api(base, "POST", "/api/cricket/reports", "sam", "guest",
                json={"kind": "help", "text": "My avatar will not load", "room": "vortex_bar", "request_id": "r-live-1"})
        assert r.status_code == 200, r.text
        rid = r.json()["report"]["id"]
        for w in (sam, josie):
            poke = await w.wait(lambda m: m["type"] == "cricket_changed")
            assert poke == {"type": "cricket_changed", "id": rid}                        # never the words
        await vic.none(lambda m: m["type"] == "cricket_changed")

        assert line(base, "sam", "guest")["cricket"] == "sam Cricket"
        assert line(base, "vic", "guest")["desk"] == [] and line(base, "vic", "guest")["mine"] == []
        assert api(base, "POST", f"/api/cricket/reports/{rid}/messages", "vic", "guest", json={"text": "hi"}).status_code == 404
        desk = line(base, "josie", "owner")["desk"]
        assert [d["user"] for d in desk] == ["sam"] and desk[0]["room"] == "vortex_bar"

        # the host line is told who, not what
        history = api(base, "GET", "/api/chat/rooms/hostline?limit=50", "josie", "owner").json()["recent_messages"]
        notes = [m["text"] for m in history if m.get("user_id") == "jeremy_cricket"]
        assert any("asked for help" in n and "sam" in n for n in notes), notes
        assert not any("avatar will not load" in n for n in notes)

        r = api(base, "POST", f"/api/cricket/reports/{rid}/messages", "josie", "owner", json={"text": "Reload the page once."})
        assert r.status_code == 200 and r.json()["report"]["status"] == "answered"
        await sam.wait(lambda m: m["type"] == "cricket_changed")
        got = line(base, "sam", "guest")["mine"][0]
        assert got["status"] == "answered" and got["messages"][-1] == dict(got["messages"][-1], staff=True, text="Reload the page once.")
        assert api(base, "POST", f"/api/cricket/reports/{rid}/close", "sam", "guest").status_code == 200
        assert api(base, "POST", f"/api/cricket/reports/{rid}/messages", "sam", "guest", json={"text": "x"}).status_code == 409

        # banned: nothing more can be written, to a new report or an old one
        flag = api(base, "POST", "/api/cricket/reports", "vic", "guest", json={"kind": "security", "text": "look"}).json()["report"]["id"]
        banned = api(base, "POST", "/api/governance/ban", "josie", "owner", json={"user_id": "vic", "reason": "test"})
        assert banned.status_code == 200, banned.text
        for path, body in (("/api/cricket/reports", {"kind": "security", "text": "again"}),
                           (f"/api/cricket/reports/{flag}/messages", {"text": "again"}),
                           (f"/api/cricket/reports/{flag}/close", None)):
            assert api(base, "POST", path, "vic", "guest", json=body).status_code == 403, path

        # no token, no line
        assert httpx.get(base + "/api/cricket", timeout=10).status_code == 401
        assert httpx.post(base + "/api/cricket/reports", json={"kind": "security", "text": "x"}, timeout=10).status_code == 401
        for w in (josie, sam, vic):
            await w.ws.close()

    asyncio.run(run())
    assert (data / "cricket_line.db").exists()


def sign_in(context, user, role):
    """The same browser session a real sign-in leaves behind (static/reach_auth.js)."""
    context.add_init_script(
        "sessionStorage.setItem('pubcast_token', %r);"
        "sessionStorage.setItem('pubcast_user', JSON.stringify({username: %r, user_id: %r, role: %r}));"
        "localStorage.setItem('pubcast.clientId', %r);" % (tok(user, role), user, user, role, user))


def test_through_the_real_pages_two_people(host):
    sync_api = pytest.importorskip("playwright.sync_api")
    base, port, data = host
    assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
               json={"door": "_place", "user_id": "robin", "invited": True}).status_code == 200
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"no browser here: {exc}")
        errors = []
        guest_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        host_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        sign_in(guest_ctx, "robin", "guest")
        sign_in(host_ctx, "josie", "owner")
        guest, boss = guest_ctx.new_page(), host_ctx.new_page()
        for page in (guest, boss):
            page.on("pageerror", lambda e: errors.append(str(e)))
        guest.goto(base + "/walk")
        boss.goto(base + "/host-line")
        guest.locator("#cricketBtn").wait_for(state="visible", timeout=20000)
        guest.locator("#cricketBtn").click()
        sync_api.expect(guest.locator("#cricketTitle")).to_have_text("robin Cricket")
        sync_api.expect(guest.locator("#cricketMemory")).to_be_visible()
        sync_api.expect(guest.locator("#jeremyBtn")).to_be_hidden()
        sync_api.expect(guest.locator("#memoryBtn")).to_be_hidden()
        sync_api.expect(guest.get_by_role("button", name="Jeremy’s case log")).to_be_hidden()
        guest.locator("#cricketPanel button[data-kind=security]").click()
        guest.wait_for_function("window.PubCastWhere().room === 'monument'", timeout=20000)   # arrived where visitors arrive
        before = guest.evaluate("JSON.stringify([S.pos, S.room.id])")
        guest.locator("#cricketWords").press_sequentially("wasd: someone is following me", delay=60)
        assert guest.evaluate("JSON.stringify([S.pos, S.room.id])") == before             # typing never walks you off
        guest.locator("#cricketSend").click()
        sync_api.expect(guest.locator("#cricketReceipt")).to_contain_text("security and the owner")
        sync_api.expect(guest.locator("#cricketMine .cr-card")).to_have_count(1)
        if SHOTS:
            guest.screenshot(path=str(Path(SHOTS) / "1_guest_flags_security.png"))

        boss.locator("#cricketBtn").wait_for(state="visible", timeout=20000)
        sync_api.expect(boss.locator("#cricketBtn")).to_contain_text("waiting", timeout=20000)
        boss.locator("#cricketBtn").click()
        card = boss.locator("#cricketDesk .cr-card", has_text="someone is following me")
        sync_api.expect(card).to_be_visible()
        sync_api.expect(card).to_contain_text("in monument")                             # staff see where they are
        sync_api.expect(card.locator(".cr-all")).to_be_hidden()                          # no group box for a lone report
        card.locator("textarea").press_sequentially("I am on my way to you.")
        time.sleep(5)                                                                    # the 4 s refresh keeps what is typed
        assert card.locator("textarea").input_value() == "I am on my way to you."
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "2_host_desk.png"))
        card.locator(".cr-reply").click()
        sync_api.expect(card).to_contain_text("Answered")
        sync_api.expect(guest.locator("#cricketMine")).to_contain_text("I am on my way to you.", timeout=20000)
        if SHOTS:
            guest.screenshot(path=str(Path(SHOTS) / "3_guest_gets_answer.png"))

        guest.reload()                                                                   # still there after a reload
        guest.locator("#cricketBtn").click(timeout=20000)
        sync_api.expect(guest.locator("#cricketMine")).to_contain_text("I am on my way to you.")
        guest.set_viewport_size({"width": 390, "height": 800})
        box = guest.locator("#cricketPanel").bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 390, box
        if SHOTS:
            guest.screenshot(path=str(Path(SHOTS) / "4_guest_phone_width.png"))
        browser.close()
        assert errors == [], errors


def test_desk_fixes_through_the_real_pages(host):
    """2026-12-07, Josie's GO: "Still working on it" keeps the place in line; a crash told later raises urgency;
    three mic complaints in different words show as the same problem. Real server, real Cricket pages."""
    sync_api = pytest.importorskip("playwright.sync_api")
    base, port, data = host
    for guest in ("pia", "ann2", "bo2", "cy2", "dee2"):
        assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                   json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200
    # three people describe the same mic trouble in different words (straight to the real server)
    for who, words in (("ann2", "Someone keeps muting my mic"), ("bo2", "My microphone keeps cutting out"),
                       ("cy2", "Who is turning off my mic?")):
        r = api(base, "POST", "/api/cricket/reports", who, "guest", json={"kind": "help", "text": words})
        assert r.status_code == 200, r.text
    assert r.json()["report"]["kind"] == "help"
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"no browser here: {exc}")
        errors = []
        guest_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        host_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        sign_in(guest_ctx, "pia", "guest")
        sign_in(host_ctx, "josie", "owner")
        guest, boss = guest_ctx.new_page(), host_ctx.new_page()
        for page in (guest, boss):
            page.on("pageerror", lambda e: errors.append(str(e)))
        guest.goto(base + "/walk")
        guest.locator("#cricketBtn").wait_for(state="visible", timeout=20000)
        guest.locator("#cricketBtn").click()
        guest.locator("#cricketPanel button[data-kind=help]").click()
        guest.locator("#cricketWords").fill("The camera is acting odd")
        guest.locator("#cricketSend").click()
        sync_api.expect(guest.locator("#cricketMine .cr-card")).to_have_count(1)
        time.sleep(1)
        r = api(base, "POST", "/api/cricket/reports", "dee2", "guest", json={"kind": "help", "text": "Where is the bar?"})
        assert r.status_code == 200, r.text

        boss.goto(base + "/host-line")
        boss.locator("#cricketBtn").wait_for(state="visible", timeout=20000)
        boss.locator("#cricketBtn").click()
        mic = boss.locator("#cricketDesk .cr-card", has_text="Who is turning off my mic?")
        sync_api.expect(mic).to_contain_text("May be the same problem as 2 others")
        card = boss.locator("#cricketDesk .cr-card", has_text="The camera is acting odd")
        sync_api.expect(card.locator(".cr-hold")).to_be_visible()
        card.locator(".cr-hold").click()                                               # nothing typed: the stock words
        sync_api.expect(card).to_contain_text("is working on it")
        sync_api.expect(card).to_contain_text("Still working on it.")
        sync_api.expect(guest.locator("#cricketMine")).to_contain_text("Still working on it.", timeout=20000)
        sync_api.expect(guest.locator("#cricketMine .cr-card")).to_contain_text("Waiting")   # not "Answered"
        order = boss.locator("#cricketDesk .cr-card").all_inner_texts()
        assert next(i for i, t in enumerate(order) if "acting odd" in t) < next(i for i, t in enumerate(order) if "Where is the bar" in t), order
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "5_still_working_on_it.png"))

        # her next message says it crashed: the desk marks it mission-critical by itself
        mine = guest.locator("#cricketMine .cr-card").first
        mine.locator("textarea").fill("Now the whole program crashed")
        mine.locator(".cr-reply").click()
        sync_api.expect(card.locator(".cr-urgency")).to_have_value("critical", timeout=20000)
        sync_api.expect(boss.locator("#cricketDesk .cr-card").first).to_contain_text("acting odd")
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "6_crash_raised.png"))

        # a person cannot say "still working on it" for staff
        rid = api(base, "GET", "/api/cricket", "pia", "guest").json()["mine"][0]["id"]
        r = api(base, "POST", f"/api/cricket/reports/{rid}/messages", "pia", "guest", json={"text": "x", "hold": True})
        assert r.status_code == 403
        browser.close()
        assert errors == [], errors
