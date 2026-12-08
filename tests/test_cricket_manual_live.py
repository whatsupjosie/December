"""Your Cricket answers "how do I" from the manual, on the real server and the real walking page (2026-12-08).
Uses USER_MANUAL.md from this copy of PubCast, or PUBCAST_MANUAL, or else the sample in test_cricket_manual.py."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from modules import auth as auth_module
from tests.test_cricket_line_live import SHOTS, api, sign_in
from tests.test_cricket_manual import SAMPLE
from tests.test_two_player_world import ROOT, _free_port


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    data = tmp_path_factory.mktemp("cricket_manual")
    manual = Path(os.environ.get("PUBCAST_MANUAL") or ROOT / "USER_MANUAL.md")
    if not manual.exists():
        manual = data / "USER_MANUAL.md"
        manual.write_text(SAMPLE, encoding="utf-8")
    port = _free_port()
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1", PUBCAST_MANUAL=str(manual),
               PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")
    log = open(data / "host.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port),
                             "--log-level", "warning"], cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 90
        while time.time() < deadline:
            if proc.poll() is not None:
                log.flush()
                raise AssertionError("PubCast exited during startup:\n" + (data / "host.log").read_text()[-3000:])
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            time.sleep(0.2)
        else:
            raise AssertionError("PubCast did not come up within 90 s")
        yield base, port, data
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(5)
        log.close()


def test_the_cricket_answers_from_the_manual_on_the_real_pages(host):
    sync_api = pytest.importorskip("playwright.sync_api")
    base, port, data = host
    for guest in ("pia", "quin", "rex"):
        assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                   json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200
    # not how-to questions, or not in the manual: they go to a person exactly as before
    for who, words in (("quin", "Where is the bar?"), ("rex", "Someone keeps muting my mic")):
        out = api(base, "POST", "/api/cricket/reports", who, "guest", json={"kind": "help", "text": words}).json()
        assert out["manual"] == "" and out["report"]["status"] == "waiting", out
    # a crash is never answered by the manual, even when worded as a question
    time.sleep(3.2)
    out = api(base, "POST", "/api/cricket/reports", "quin", "guest",
              json={"kind": "help", "text": "Why did PubCast crash when I tried to freeze someone?"}).json()
    assert out["manual"] == ""
    desk = api(base, "GET", "/api/cricket", "josie", "owner").json()["desk"]
    assert [r["urgency"] for r in desk if r["id"] == out["report"]["id"]] == ["critical"]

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
        guest.locator("#cricketWords").fill("How do I freeze someone?")
        guest.locator("#cricketSend").click()
        card = guest.locator("#cricketMine .cr-card")
        sync_api.expect(card).to_have_count(1)
        sync_api.expect(card).to_contain_text("pia Cricket (from the manual):", timeout=20000)
        sync_api.expect(card).to_contain_text("It's in the manual under “Freezing someone”")
        sync_api.expect(card).to_contain_text("Turn Frozen on after both warnings.")
        sync_api.expect(card).to_contain_text("I'll find someone who can sort it out.")
        sync_api.expect(card).to_contain_text("Answered")
        sync_api.expect(guest.locator("#cricketPanel")).to_contain_text("Your Cricket found it in the manual.")
        shown = card.inner_text()
        assert "**" not in shown and "Submitted by" not in shown, shown
        if SHOTS:
            guest.screenshot(path=str(Path(SHOTS) / "7_cricket_answers_from_the_manual.png"))

        # the owner sees it was answered, so nobody is pinged for it
        boss.goto(base + "/host-line")
        boss.locator("#cricketBtn").wait_for(state="visible", timeout=20000)
        boss.locator("#cricketBtn").click()
        mine = boss.locator("#cricketDesk .cr-card", has_text="How do I freeze someone?")
        sync_api.expect(mine).to_contain_text("Answered")
        # the hosts were pinged about quin and rex, never about pia: the manual handled hers
        sync_api.expect(boss.get_by_text("quin's Cricket: asked for help.").first).to_be_visible()
        assert boss.get_by_text("pia's Cricket: asked for help.").count() == 0
        sync_api.expect(boss.locator("#cricketDesk .cr-card", has_text="Where is the bar?")).to_contain_text("Needs an answer")

        # "still stuck": writing back reaches a person, in the place she had from the start
        card.locator("textarea").fill("I don't have a People here button")
        card.locator(".cr-reply").click()
        sync_api.expect(mine).to_contain_text("Needs an answer", timeout=20000)
        sync_api.expect(boss.get_by_text("pia's Cricket: asked for help.")).to_have_count(1, timeout=20000)  # now
        card.locator("textarea").fill("Still nothing")
        card.locator(".cr-reply").click()
        sync_api.expect(mine).to_contain_text("Still nothing", timeout=20000)
        assert boss.get_by_text("pia's Cricket: asked for help.").count() == 1                    # not again
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "8_still_stuck_reaches_a_person.png"))
        browser.close()
        assert errors == [], errors
