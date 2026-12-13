"""The Automatic security section of the Positions page, pressed in a real browser on the real host (uvicorn main:app,
sign-in enforced, temporary data folder): once at a desktop size with a mouse, once as a phone with touch.

The phone is the browser's own phone emulation (screen size, touch, phone user agent), not a physical handset.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import httpx
import pytest

from tests.test_cricket_line_live import sign_in
from tests.test_positions_live import seed, seed_owner
from tests.test_security_holds_live import Server, _from, _wait_for
from tests.test_two_player_world import api

SHOTS = os.environ.get("CRICKET_SHOTS", "")


def _investigation(base, text, account):
    for who in ("ana", "ben", "cy"):
        r = api(base, "POST", "/api/cricket/reports", who, "guest", json={"kind": "help", "text": text})
        assert r.status_code == 200, r.text
    items = _wait_for(lambda: [i for i in api(base, "GET", "/api/cricket/investigations", "josie", "owner")
                               .json()["items"] if i["status"] == "open"])
    assert len(items) == 1, items
    r = api(base, "POST", f"/api/cricket/investigations/{items[0]['id']}/decide", "josie", "owner",
            json={"outcome": "on_purpose", "account": account})
    assert r.status_code == 200, r.text
    assert _wait_for(lambda: [s for s in api(base, "GET", "/api/security/suggestions", "josie", "owner")
                              .json()["suggestions"] if s["target"] == account])
    time.sleep(3.1)                               # one new report per person every three seconds


@pytest.mark.parametrize("device", ["desktop", "phone"])
def test_automatic_security_is_worked_from_the_positions_page(tmp_path, device):
    sync_api = pytest.importorskip("playwright.sync_api")
    data = tmp_path / "data"
    data.mkdir()
    server = Server(data)
    base = server.start()
    try:
        seed(data, "ana", "ben", "cy", "dex", "eve", "gus")
        seed_owner(data)
        for guest in ("ana", "ben", "cy", "dex", "eve", "gus"):
            assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                       json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200
        with _from("127.0.0.2") as other:                          # a real hold: ten wrong passwords
            for i in range(10):
                other.post(base + "/api/auth/login", json={"username": "gus", "password": f"wrong-{i}-Pass!"})
        assert _wait_for(lambda: api(base, "GET", "/api/security/holds", "josie", "owner").json()["holds"])
        _investigation(base, "someone keeps muting my mic", "dex")     # two real drafts
        _investigation(base, "the door sign keeps changing by itself", "eve")

        with sync_api.sync_playwright() as p:
            browser = p.chromium.launch()
            options = dict(p.devices["Pixel 7"]) if device == "phone" else {"viewport": {"width": 1280, "height": 820}}
            context = browser.new_context(**options)
            sign_in(context, "josie", "owner")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + "/positions")

            def press(locator):
                locator.tap() if device == "phone" else locator.click()

            def fits():
                wide, screen = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
                assert wide <= screen, f"the page is {wide} wide on a {screen} screen"

            auto = page.locator("#autoSection")
            sync_api.expect(auto).to_be_visible(timeout=20000)
            hold = page.locator("#autoHolds .card").first
            sync_api.expect(hold).to_contain_text("holding sign-ins")
            fits()
            if SHOTS:
                page.screenshot(path=str(Path(SHOTS) / f"auto_{device}_before.png"), full_page=True)

            press(hold.get_by_role("button", name="Undo"))
            sync_api.expect(hold).to_contain_text("Undone by josie", timeout=20000)
            sync_api.expect(hold.get_by_role("button", name="Undo")).to_have_count(0)

            dex = page.locator("#autoDrafts .card", has_text="About dex")
            sync_api.expect(dex.locator("details .meta").first).to_be_hidden()      # folded until asked for
            press(dex.locator("summary"))
            sync_api.expect(dex.locator("details .meta").first).to_be_visible()
            press(dex.get_by_role("button", name="Send this warning"))
            sync_api.expect(dex).to_contain_text("Sent by josie", timeout=20000)
            eve = page.locator("#autoDrafts .card", has_text="About eve")
            press(eve.get_by_role("button", name="Set aside"))
            sync_api.expect(eve).to_contain_text("Set aside by josie", timeout=20000)

            sync_api.expect(page.locator("#autoRooms")).to_have_count(0)        # no "nobody on duty" setting any more
            page.reload()
            sync_api.expect(page.locator("#autoHolds .card").first).to_contain_text("Undone by josie")
            fits()
            if SHOTS:
                page.screenshot(path=str(Path(SHOTS) / f"auto_{device}_after.png"), full_page=True)
            browser.close()
            assert errors == [], errors

        holds = api(base, "GET", "/api/security/holds", "josie", "owner").json()["holds"]
        assert not [h for h in holds if h["active"]], holds
        with _from("127.0.0.2") as other:                          # the press really let that connection back
            r = other.post(base + "/api/auth/login", json={"username": "gus", "password": "gus-Password-123!"})
            assert r.status_code == 200, r.text
    finally:
        server.stop()
