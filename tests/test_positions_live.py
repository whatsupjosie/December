"""Positions on the real host (uvicorn main:app with auth enforced, real accounts, real HTTP, real walker sockets) and,
when a browser is installed, through the real pages: the owner's positions page, the walking page and the Cricket."""
from __future__ import annotations

import asyncio
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from modules import auth as auth_module
from tests.test_cricket_line_live import line, sign_in
from tests.test_two_player_world import ROOT, Walker, _free_port, api, host, tok  # noqa: F401  (host is the running-server fixture)

SHOTS = os.environ.get("CRICKET_SHOTS", "")


def seed(data, *names):
    """Real accounts in the running server's own account database, written by the account module itself."""
    from modules import userdb
    before = userdb._DB_PATH
    userdb._DB_PATH = Path(data) / "users.db"
    try:
        for name in names:
            userdb._sync_create_member(name, f"{name}-Password-123!", "guest", name.title(), "")
        assert {p["username"] for p in userdb._sync_list_profiles()} >= set(names)
    finally:
        userdb._DB_PATH = before


def seed_owner(data):
    """A real install's owner has an account with the owner role; the sign-in token alone is not the record."""
    from modules import userdb
    before = userdb._DB_PATH
    userdb._DB_PATH = Path(data) / "users.db"
    try:
        userdb._sync_create_user("josie", "josie-Password-123!", "owner")
        assert userdb._sync_get_user("josie")["role"] == "owner"
    finally:
        userdb._DB_PATH = before


def ok(response, status=200):
    assert response.status_code == status, f"{response.status_code} {response.text}"
    return response.json()


def owner(base, method, path, **kw):
    return api(base, method, path, "josie", "owner", **kw)


def invite(base, *names):
    for name in names:
        ok(owner(base, "POST", "/api/pubworld/doors/invite", json={"door": "_place", "user_id": name, "invited": True}))


def warned(base, data, *names):
    """Both of today's messages from the system, sent by the owner. For someone with no page open at that moment, the
    record is marked as received: it stands in for them coming back."""
    for name in names:
        for _ in range(2):
            r = owner(base, "POST", "/api/governance/warn", json={"user_id": name})
            assert r.status_code in (200, 409), r.text
            with sqlite3.connect(Path(data) / "positions.db") as db:
                db.execute("UPDATE system_warnings SET seen = at WHERE user_key = ? AND seen IS NULL", (name,))
        with sqlite3.connect(Path(data) / "positions.db") as db:
            assert db.execute("SELECT COUNT(*) FROM system_warnings WHERE user_key = ? AND seen IS NOT NULL",
                              (name,)).fetchone()[0] >= 2, name


def kick(base, who, role, target, reason="test"):
    return api(base, "POST", "/api/governance/kick", who, role, json={"user_id": target, "reason": reason})


def test_delegation_boots_overruling_routing_and_the_log(host):
    base, port, data = host
    seed(data, "dee", "sec", "vic", "robin", "hal")
    seed_owner(data)
    invite(base, "dee", "sec", "vic", "robin", "hal")

    async def run():
        josie = await Walker.open(port, "pl-josie", "josie", "owner")
        dee = await Walker.open(port, "pl-dee", "dee", "guest")
        vic = await Walker.open(port, "pl-vic", "vic", "guest")

        # nothing is delegated yet: only the owner decides, and only the owner may hand anything out
        assert kick(base, "dee", "guest", "vic").status_code == 403
        assert api(base, "GET", "/api/positions", "dee", "guest").status_code == 403
        assert api(base, "POST", "/api/positions/sessions", "dee", "guest", json={"name": "x", "kind": "shoot"}).status_code == 403
        r = api(base, "POST", "/api/studio/slate", "dee", "guest", json={"action": "create", "data": {}})
        assert r.status_code == 403, r.text

        shoot = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Friday shoot", "kind": "shoot", "rooms": []}), 201)["session"]
        wrong = owner(base, "POST", f"/api/positions/sessions/{shoot['id']}/grants", json={"user": "dee", "position": "host"})
        assert wrong.status_code == 400
        assert owner(base, "POST", f"/api/positions/sessions/{shoot['id']}/grants", json={"user": "ghost", "position": "director"}).status_code == 404
        grant = ok(owner(base, "POST", f"/api/positions/sessions/{shoot['id']}/grants", json={"user": "dee", "position": "director"}), 201)["id"]
        ok(owner(base, "POST", f"/api/positions/sessions/{shoot['id']}/grants", json={"user": "sec", "position": "security_manager"}), 201)
        me = ok(api(base, "GET", "/api/positions/me", "dee", "guest"))
        assert me["positions"] == [{"position": "Director", "session": "Friday shoot", "saved": False}]
        assert "boot" in me["authorities"] and "ban" not in me["authorities"] and "read_log" not in me["authorities"]

        # who a request goes to
        sent = ok(api(base, "POST", "/api/cricket/reports", "vic", "guest", json={"kind": "host", "text": "May I leave early?"}))
        assert sent["went_to"] == "Sent to the director. The owner can read it too."
        assert [d["kind"] for d in line(base, "dee", "guest")["desk"]] == ["host"]
        assert line(base, "sec", "guest")["desk"] == []
        await asyncio.sleep(3.1)
        ok(api(base, "POST", "/api/cricket/reports", "vic", "guest", json={"kind": "password", "text": "What opens the control room?"}))
        assert "password" not in [d["kind"] for d in line(base, "dee", "guest")["desk"]]
        assert "password" in [d["kind"] for d in line(base, "josie", "owner")["desk"]]
        flag = ok(api(base, "POST", "/api/cricket/reports", "vic", "guest",
                      json={"kind": "security", "text": "Dee keeps shoving me"}))["report"]["id"]
        for staff in ("dee", "sec"):                      # about a position holder: the owner alone
            assert flag not in [d["id"] for d in line(base, staff, "guest")["desk"]]
        about = [d for d in line(base, "josie", "owner")["desk"] if d["id"] == flag][0]
        assert about["concerning"] == "dee" and about["sessions"] == ["Friday shoot"] and about["urgency"] == "important"

        # a director boots without a moderator account; the owner and the security manager hear of it
        assert kick(base, "dee", "guest", "josie").status_code == 403
        await josie.ws.close()                                                  # protected while signed out too
        await asyncio.sleep(0.5)
        assert kick(base, "dee", "guest", "josie").status_code == 403
        josie = await Walker.open(port, "pl-josie2", "josie", "owner")
        assert kick(base, "dee", "guest", "sec").status_code == 403             # another position holder: the owner's call
        assert api(base, "POST", "/api/governance/ban", "dee", "guest", json={"user_id": "vic"}).status_code == 403
        early = kick(base, "dee", "guest", "vic", "shouting on set")           # Josie: warnings come first
        assert early.status_code == 409 and "both system warnings" in early.json()["detail"], early.text
        warned(base, data, "vic")
        ok(kick(base, "dee", "guest", "vic", "shouting on set"))
        await josie.wait(lambda m: m["type"] == "cricket_changed" and m["id"] == "")
        for who, role in (("josie", "owner"), ("sec", "guest")):
            notes = ok(api(base, "GET", "/api/positions/me", who, role))["notices"]
            assert [(n["target"], n["by"], n["reason"], n["undone"]) for n in notes] == [("vic", "dee", "shouting on set", False)], who
        assert api(base, "POST", "/api/cricket/reports", "vic", "guest", json={"kind": "help", "text": "hi"}).status_code == 403

        # the security manager can overrule a director's boot, but nobody but the owner undoes the owner's
        note = ok(api(base, "GET", "/api/positions/me", "sec", "guest"))["notices"][0]["id"]
        ok(api(base, "POST", f"/api/positions/notices/{note}/undo", "sec", "guest"))
        assert ok(api(base, "GET", "/api/positions/me", "josie", "owner"))["notices"][0]["undone"] is True
        ok(kick(base, "dee", "guest", "vic", "again"))
        ok(owner(base, "POST", "/api/governance/unban", json={"user_id": "vic"}))       # the owner can always overrule
        ok(owner(base, "POST", "/api/governance/ban", json={"user_id": "vic", "reason": "owner says", "ban_type": "permanent"}))
        r = api(base, "POST", "/api/governance/unban", "dee", "guest", json={"user_id": "vic"})
        assert r.status_code == 403 and "Only the owner" in r.json()["detail"], r.text
        ok(owner(base, "POST", "/api/governance/unban", json={"user_id": "vic"}))

        # muting, and opening a production, come with the position and leave with it
        ok(api(base, "POST", "/api/governance/mute", "dee", "guest", json={"user_id": "vic"}))
        ok(api(base, "POST", "/api/governance/unmute", "dee", "guest", json={"user_id": "vic"}))
        assert api(base, "GET", "/api/studio/slate", "dee", "guest").json()["floor_crew"] is True
        made = api(base, "POST", "/api/studio/slate", "dee", "guest", json={"action": "create", "data": {}})
        assert made.status_code == 200 and made.json()["is_director"] is True, made.text
        ok(owner(base, "POST", f"/api/positions/grants/{grant}/revoke"))
        assert kick(base, "dee", "guest", "vic").status_code == 403
        assert api(base, "POST", "/api/governance/mute", "dee", "guest", json={"user_id": "vic"}).status_code == 403
        for w in (josie, dee, vic):
            await w.ws.close()

    asyncio.run(run())

    # the log: everything is in it, who may read what is enforced, and looking is recorded
    whole = ok(owner(base, "GET", "/api/positions/log?limit=500"))
    assert whole["intact"]["ok"] is True and whole["whole_log"] is True
    actions = {e["action"] for e in whole["entries"]}
    assert {"SESSION_OPEN", "POSITION_GRANT", "POSITION_REVOKE", "REQUEST_HOST", "REQUEST_PASSWORD", "REQUEST_SECURITY",
            "BAN", "OWNER_OVERRULED"} <= actions, actions
    assert not any("shoving" in (e["details"] or "") or "control room" in (e["details"] or "") for e in whole["entries"])
    anchor = next(e for e in whole["entries"] if e["action"] == "REQUEST_SECURITY")
    near = ok(owner(base, "GET", f"/api/positions/log?related_to={anchor['log_id']}"))["entries"]
    assert any(e["why"] == "this one" for e in near) and any(e["why"] == "same time" for e in near)
    theirs = ok(api(base, "GET", "/api/positions/log?limit=500", "sec", "guest"))
    assert theirs["whole_log"] is True and "intact" not in theirs
    mine = ok(api(base, "GET", "/api/positions/log?limit=500", "robin", "guest"))
    assert mine["whole_log"] is False and mine["entries"] == []
    for path in ("/api/governance/audit", "/api/governance/audit/vic"):
        assert api(base, "GET", path, "robin", "guest").status_code == 403, path
    assert "LOG_READ" in {e["action"] for e in ok(owner(base, "GET", "/api/positions/log?limit=500"))["entries"]}


def test_through_the_real_pages_owner_gives_a_position_and_hears_of_a_boot(host):
    sync_api = pytest.importorskip("playwright.sync_api")
    base, port, data = host
    seed(data, "nia", "bo")
    invite(base, "nia", "bo")
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"no browser here: {exc}")
        errors = []

        def page_for(user, role, width=1280):
            context = browser.new_context(viewport={"width": width, "height": 820})
            sign_in(context, user, role)
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
            return page

        boss, nia, bo = page_for("josie", "owner"), page_for("nia", "guest"), page_for("bo", "guest")

        boss.goto(base + "/positions")
        form = boss.locator("#openForm")
        form.locator("input[name=name]").fill("Evening party")
        form.locator("select[name=kind]").select_option("gathering")
        form.locator("button[type=submit]").click()
        card = boss.locator(".card[data-session='Evening party']")
        sync_api.expect(card).to_be_visible()
        card.locator("select[name=user]").select_option("nia")
        card.locator("select[name=position]").select_option("host")
        card.get_by_role("button", name="Give position").click()
        sync_api.expect(card).to_contain_text("Nia · Host")
        saved = boss.locator("#savedForm")
        saved.locator("select[name=user]").select_option("bo")
        saved.locator("select[name=position]").select_option("moderator")
        saved.get_by_label("All my sessions").check()
        saved.locator("button[type=submit]").click()
        sync_api.expect(boss.locator("#savedList")).to_contain_text("Bo · Moderator · all my sessions")
        sync_api.expect(card).to_contain_text("Bo · Moderator · saved")
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "5_owner_positions_page.png"), full_page=True)

        bo.goto(base + "/walk")
        nia.goto(base + "/walk")
        nia.wait_for_function("window.PubCastWhere && window.PubCastWhere().room === 'monument'", timeout=30000)
        bo.wait_for_function("window.PubCastWhere && window.PubCastWhere().room === 'monument'", timeout=30000)
        nia.locator("#cricketBtn").click(timeout=20000)
        sync_api.expect(nia.locator("#cricketCharge")).to_contain_text("You are host for Evening party", timeout=20000)
        sync_api.expect(nia.locator("#cricketPositions")).to_be_hidden()
        nia.locator("#cricketPeople summary").click()
        person = nia.locator("#cricketPeople .cr-card[data-person=bo]")
        sync_api.expect(person).to_be_visible(timeout=20000)

        # a host cannot act against another position holder (warned first, or the button would not be live yet)
        sync_api.expect(person.get_by_role("button", name="Boot")).to_be_disabled()
        warned(base, data, "bo")
        sync_api.expect(person.get_by_role("button", name="Boot")).to_be_enabled(timeout=20000)
        bo.locator("#swOk").click()
        person.get_by_role("button", name="Boot").click()
        person.get_by_role("button", name="Press again to boot").click()
        sync_api.expect(nia.locator("#cricketPeople [role=status]")).to_contain_text("Only the owner")

        invite(base, "wes")
        seed(data, "wes")
        wes = page_for("wes", "guest")
        wes.goto(base + "/walk")
        wes.wait_for_function("window.PubCastWhere && window.PubCastWhere().room === 'monument'", timeout=30000)
        target = nia.locator("#cricketPeople .cr-card[data-person=wes]")
        sync_api.expect(target).to_be_visible(timeout=30000)
        target.get_by_role("textbox", name="Reason for Wes").press_sequentially("kept shouting", delay=20)
        if SHOTS:
            nia.screenshot(path=str(Path(SHOTS) / "6_host_cricket_people.png"))
        # the two messages from the system, from the host's own buttons, seen on Wes's own page
        sync_api.expect(target.get_by_role("button", name="Boot")).to_be_disabled()
        target.get_by_role("button", name="Send first warning").click()
        sync_api.expect(wes.locator("#sysWarn")).to_be_visible(timeout=20000)
        sync_api.expect(wes.locator("#swTitle")).to_have_text("A message from the system")
        sync_api.expect(wes.locator("#swText")).to_have_text("You are misbehaving.")
        sync_api.expect(target).to_contain_text("Warnings from the system today: 1 of 2", timeout=20000)
        sync_api.expect(target.get_by_role("button", name="Boot")).to_be_disabled()
        if SHOTS:
            wes.screenshot(path=str(Path(SHOTS) / "20_first_system_warning.png"))
        wes.locator("#swOk").click()
        sync_api.expect(wes.locator("#sysWarn")).to_be_hidden()
        target.get_by_role("button", name="Send second warning").click(timeout=20000)
        sync_api.expect(wes.locator("#swText")).to_have_text("This can't continue.", timeout=20000)
        sync_api.expect(target.get_by_role("button", name="Both warnings sent")).to_be_disabled(timeout=20000)
        wes.locator("#swOk").click()

        # now they can be frozen: still there and looking, but not moving
        frozen = target.get_by_role("switch", name="Frozen")
        sync_api.expect(frozen).to_be_enabled(timeout=20000)
        frozen.check()
        sync_api.expect(wes.locator("#hostBanner")).to_be_visible(timeout=20000)
        sync_api.expect(wes.locator("#hostBanner .hb-title")).to_have_text("You are frozen")
        stood = wes.evaluate("window.PubCastWalk.S.pos.slice()")
        for key in ("ArrowLeft", "ArrowRight", "ArrowUp"):
            wes.keyboard.down(key)
            wes.wait_for_timeout(400)
            wes.keyboard.up(key)
        assert wes.evaluate("window.PubCastWalk.S.pos.slice()") == stood
        where = wes.evaluate("window.PubCastWhere().room")
        wes.evaluate("window.PubCastWalk.goTo('parking_lot')")
        wes.wait_for_timeout(500)
        assert wes.evaluate("window.PubCastWhere().room") == where
        if SHOTS:
            wes.screenshot(path=str(Path(SHOTS) / "21_frozen.png"))
        wes.reload()                                                            # reloading does not unfreeze
        sync_api.expect(wes.locator("#hostBanner .hb-title")).to_have_text("You are frozen", timeout=30000)
        wes.wait_for_function("window.PubCastWhere && window.PubCastWhere().room === 'monument'", timeout=30000)
        frozen = target.get_by_role("switch", name="Frozen")
        sync_api.expect(frozen).to_be_checked(timeout=20000)
        frozen.uncheck()
        sync_api.expect(wes.locator("#hostBanner")).to_be_hidden(timeout=20000)
        stood = wes.evaluate("window.PubCastWalk.S.pos.slice()")
        for key in ("ArrowLeft", "ArrowRight"):
            wes.keyboard.down(key)
            wes.wait_for_timeout(400)
            wes.keyboard.up(key)
            if wes.evaluate("window.PubCastWalk.S.pos.slice()") != stood:
                break
        assert wes.evaluate("window.PubCastWalk.S.pos.slice()") != stood

        sync_api.expect(target.get_by_role("button", name="Boot")).to_be_enabled(timeout=20000)
        target.get_by_role("button", name="Boot").click()
        target.get_by_role("button", name="Press again to boot").click()
        sync_api.expect(nia.locator("#cricketPeople [role=status]")).to_contain_text("was booted")

        boss.goto(base + "/host-line")
        sync_api.expect(boss.locator("#cricketBtn")).to_contain_text("booted", timeout=30000)
        boss.locator("#cricketBtn").click()
        notice = boss.locator("#cricketBoots .cr-card", has_text="Wes")
        sync_api.expect(notice).to_contain_text("Wes was booted by Nia")
        sync_api.expect(notice).to_contain_text("kept shouting")
        sync_api.expect(boss.locator("#cricketPositions")).to_be_visible()
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "7_owner_hears_of_boot.png"))
        notice.locator(".cr-undo").click()
        sync_api.expect(notice).to_contain_text("Since let back in", timeout=20000)
        notice.locator(".cr-seen").click()
        sync_api.expect(notice).to_have_count(0)

        boss.goto(base + "/positions")
        boss.locator("#logAll").click()
        entry = boss.locator("#logList .entry[data-action=BAN]").first
        sync_api.expect(entry).to_be_visible()
        sync_api.expect(boss.locator("#logNote")).to_contain_text("check out unaltered")
        entry.get_by_role("button", name="Related").click()
        sync_api.expect(boss.locator("#logList")).to_contain_text("this one")
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "8_owner_log_related.png"))
        boss.set_viewport_size({"width": 390, "height": 800})
        assert boss.evaluate("document.documentElement.scrollWidth") <= 390
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "9_owner_positions_phone.png"))
        browser.close()
        assert errors == [], errors


def test_every_control_has_a_button_unmute_let_back_in_and_the_waiting_room(host):
    sync_api = pytest.importorskip("playwright.sync_api")
    base, port, data = host
    seed(data, "una")
    invite(base, "una")
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"no browser here: {exc}")
        errors = []

        def page_for(user, role):
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            sign_in(context, user, role)
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
            return page

        una, boss = page_for("una", "guest"), page_for("josie", "owner")
        una.goto(base + "/walk")
        una.wait_for_function("window.PubCastWhere && window.PubCastWhere().room === 'monument'", timeout=30000)

        entry = ok(api(base, "POST", "/api/governance/waiting-room/request", "pia", "guest",
                       json={"user_id": "pia", "display_name": "Pia", "target_room": "studio",
                             "consents": {"tos": True, "privacy": True, "recording": True, "ai_disclosure": True, "conduct": True}}))
        boss.goto(base + "/host-line")
        sync_api.expect(boss.locator("#cricketBtn")).to_contain_text("at the door", timeout=30000)
        boss.locator("#cricketBtn").click()
        boss.locator("#cricketWaiting summary").click()
        waiting = boss.locator("#cricketWaiting .cr-card", has_text="Pia")
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "10_waiting_room_buttons.png"))
        waiting.get_by_role("button", name="Let in").click()
        sync_api.expect(boss.locator("#cricketWaiting [role=status]")).to_contain_text("Pia was let in.")
        status = ok(api(base, "GET", f"/api/governance/waiting-room/status/{entry['entry_id']}", "pia", "guest"))
        assert status["status"] == "approved", status

        boss.locator("#cricketPeople summary").click()
        person = boss.locator("#cricketPeople .cr-card[data-person=una]")
        sync_api.expect(person).to_be_visible(timeout=30000)
        muted = person.get_by_role("switch", name="Muted")
        inside = lambda: {x["user"]: x["muted"] for x in ok(owner(base, "GET", "/api/positions/me"))["inside"]}
        sync_api.expect(muted).not_to_be_checked()
        muted.click()
        sync_api.expect(boss.locator("#cricketPeople [role=status]")).to_contain_text("Una is muted.")
        sync_api.expect(muted).to_be_checked()
        assert inside()["una"] is True
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "10b_mute_switch.png"))
        sync_api.expect(muted).to_be_enabled()
        muted.click()
        sync_api.expect(boss.locator("#cricketPeople [role=status]")).to_contain_text("Una can speak again.")
        sync_api.expect(muted).not_to_be_checked()
        assert inside()["una"] is False

        ok(owner(base, "POST", "/api/governance/kick", json={"user_id": "una", "reason": "button check"}))
        boss.reload()
        boss.locator("#cricketBtn").click(timeout=20000)
        boss.locator("#cricketBoots .cr-card", has_text="Una").locator(".cr-seen").click()       # notice dismissed...
        boss.locator("#cricketOut summary").click()
        out = boss.locator("#cricketOut .cr-card[data-person=una]")
        sync_api.expect(out).to_contain_text("button check")
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "11_out_right_now.png"))
        out.get_by_role("button", name="Let back in").click()                                    # ...still undoable
        sync_api.expect(out).to_have_count(0, timeout=20000)
        assert ok(api(base, "GET", "/api/cricket", "una", "guest"))["ok"]
        sent = api(base, "POST", "/api/cricket/reports", "una", "guest", json={"kind": "help", "text": "back again"})
        assert sent.status_code == 200, sent.text

        boss.set_viewport_size({"width": 1000, "height": 900})
        boss.emulate_media(color_scheme="light")
        boss.goto(base + "/positions")
        sync_api.expect(boss.locator("#sessions")).to_be_visible()
        every = boss.locator("#savedForm").get_by_label("All my sessions")
        every.check()
        sync_api.expect(boss.locator("#savedForm input[name=other]")).to_be_disabled()
        every.uncheck()
        sync_api.expect(boss.locator("#savedForm input[name=other]")).to_be_enabled()
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "12_positions_light.png"))
        browser.close()
        assert errors == [], errors


def test_naming_two_people_one_of_them_staff_reaches_the_owner_alone(host):
    base, port, data = host
    seed(data, "dee", "vic", "robin")
    seed_owner(data)
    invite(base, "dee", "vic", "robin")

    async def run():
        # Each test on this shared server uses its own walker ids and session names, so one test's open session or
        # leftover link never decides another's result.
        walkers = [await Walker.open(port, f"pl-name-{n}", n, "owner" if n == "josie" else "guest")
                   for n in ("josie", "dee", "vic", "robin")]
        try:
            shoot = ok(owner(base, "POST", "/api/positions/sessions",
                             json={"name": "Naming check shoot", "kind": "shoot", "rooms": []}), 201)["session"]
            ok(owner(base, "POST", f"/api/positions/sessions/{shoot['id']}/grants", json={"user": "dee", "position": "director"}), 201)
            sent = ok(api(base, "POST", "/api/cricket/reports", "vic", "guest",
                          json={"kind": "help", "text": "Dee and Robin are arguing beside my mic"}))
            assert sent["went_to"] == "Sent to the owner only, because of who it names."
            report = sent["report"]["id"]
            assert report not in [d["id"] for d in line(base, "dee", "guest")["desk"]]
            assert report in [d["id"] for d in line(base, "josie", "owner")["desk"]]
        finally:
            for walker in walkers:
                await walker.ws.close()

    asyncio.run(run())


def test_the_chat_muted_switch_really_silences_the_studio_chat(host):
    base, port, data = host
    seed(data, "mia")
    seed_owner(data)
    invite(base, "mia")

    def say(text):
        return api(base, "POST", "/api/chat/rooms/world/send", "mia", "guest", json={"text": text})

    async def run():
        mia = await Walker.open(port, "pl-mute-mia", "mia", "guest")
        try:
            ok(say("before the mute"))
            ok(owner(base, "POST", "/api/governance/mute", json={"user_id": "mia"}))
            refused = say("while muted")
            assert refused.status_code == 409 and refused.json()["detail"] == "You are muted in chat, so this was not sent."
            ok(owner(base, "POST", "/api/governance/unmute", json={"user_id": "mia"}))
            ok(say("after the mute"))
            said = [m["text"] for m in ok(owner(base, "GET", "/api/chat/rooms/world?limit=20"))["recent_messages"]]
            assert "while muted" not in said and {"before the mute", "after the mute"} <= set(said)
        finally:
            await mia.ws.close()

    asyncio.run(run())


def test_only_the_owner_bans_for_good_until_the_owner_gives_that_to_someone(host):
    base, port, data = host
    seed(data, "secb", "bea")
    seed_owner(data)
    invite(base, "secb", "bea")

    def ban(who, role, **body):
        return api(base, "POST", "/api/governance/ban", who, role, json={"user_id": "bea", "reason": "test", **body})

    def lift():
        ok(owner(base, "POST", "/api/governance/unban", json={"user_id": "bea"}))

    async def run():
        vic = await Walker.open(port, "pl-ban-bea", "bea", "guest")
        event = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Ban rules day", "kind": "event", "rooms": []}), 201)["session"]
        grants = f"/api/positions/sessions/{event['id']}/grants"
        first = ok(owner(base, "POST", grants, json={"user": "secb", "position": "security_manager"}), 201)["id"]
        me = ok(api(base, "GET", "/api/positions/me", "secb", "guest"))
        assert "boot" in me["authorities"] and "ban" not in me["authorities"]
        assert ban("secb", "guest", ban_type="permanent").status_code == 403       # the security manager position
        for body in ({"ban_type": "permanent"}, {"ban_type": "temporary"}, {"ban_type": "temporary", "duration_hours": 25}):
            refused = ban("modacct", "mod", **body)                              # a moderator account, no position
            assert refused.status_code == 403 and "Only the owner" in refused.json()["detail"], (body, refused.text)
            assert ban("adminacct", "admin", **body).status_code == 403, body
        # Josie's later rule the same day: a timed ban now needs warnings first (tested in the day-ban test below)
        assert ban("modacct", "mod", ban_type="temporary", duration_hours=6).status_code == 409
        early = ban("modacct", "mod")                                             # a session ban is a boot
        assert early.status_code == 409 and "both system warnings" in early.json()["detail"], early.text
        warned(base, data, "bea")
        ok(ban("modacct", "mod"))                                                 # a boot, as before
        lift()
        ok(owner(base, "POST", f"/api/positions/grants/{first}/revoke"))
        ok(owner(base, "POST", grants, json={"user": "secb", "position": "security_manager", "extras": ["ban"]}), 201)
        ok(ban("secb", "guest", ban_type="permanent"))                             # the owner chose to give it
        lift()
        ok(ban("josie", "owner", ban_type="permanent"))
        await vic.ws.close()

    asyncio.run(run())


def test_on_the_real_pages_ban_for_good_appears_only_for_whoever_may_use_it(host):
    sync_api = pytest.importorskip("playwright.sync_api")
    base, port, data = host
    seed(data, "pageadmin", "pia")
    seed_owner(data)
    invite(base, "pageadmin", "pia")
    ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Page day", "kind": "event", "rooms": []}), 201)
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"no browser here: {exc}")
        errors = []

        def page_for(user, role):
            context = browser.new_context(viewport={"width": 1280, "height": 820})
            sign_in(context, user, role)
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
            return page

        admin, boss = page_for("pageadmin", "admin"), page_for("josie", "owner")
        admin.goto(base + "/walk")
        boss.goto(base + "/walk")
        for page in (admin, boss):
            sync_api.expect(page.locator("#hostPanel")).to_be_visible(timeout=30000)
        sync_api.expect(boss.locator("#hpBan")).not_to_have_attribute("hidden", "")
        sync_api.expect(admin.locator("#hpBan")).to_have_attribute("hidden", "", timeout=20000)
        sync_api.expect(admin.locator("#hpBoot")).not_to_have_attribute("hidden", "")

        boss.goto(base + "/positions")
        saved = boss.locator("#savedForm")
        saved.locator("select[name=user]").select_option("pageadmin")
        saved.locator("select[name=position]").select_option("moderator")
        saved.get_by_label("All my sessions").check()
        saved.get_by_text("Also give them…").click()
        saved.get_by_label("Ban someone for good").check()
        saved.locator("button[type=submit]").click()
        sync_api.expect(boss.locator("#savedList")).to_contain_text("also: Ban someone for good")
        sync_api.expect(boss.locator(".card[data-session='Page day']")).to_contain_text("also: Ban someone for good")
        assert saved.locator("input[name=extra]:checked").count() == 0          # not carried to the next person
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "13_saved_assignment_with_ban.png"), full_page=True)
        sync_api.expect(admin.locator("#hpBan")).not_to_have_attribute("hidden", "", timeout=20000)

        # the owner's host panel: warn, freeze (the owner needs no warnings first) and unfreeze
        boss.goto(base + "/walk")
        boss.locator("#hostPanel .hp-person", has_text="pageadmin").click(timeout=30000)
        sync_api.expect(boss.locator("#hpWarnCount")).to_contain_text("0 of 2", timeout=20000)
        boss.locator("#hpFreeze").click()
        sync_api.expect(admin.locator("#hostBanner .hb-title")).to_have_text("You are frozen", timeout=20000)
        sync_api.expect(boss.locator("#hpWarnCount")).to_contain_text("Frozen.", timeout=20000)
        boss.locator("#hpUnfreeze").click()
        sync_api.expect(admin.locator("#hostBanner")).to_be_hidden(timeout=20000)
        boss.locator("#hpWarn").click()
        sync_api.expect(admin.locator("#swText")).to_have_text("You are misbehaving.", timeout=20000)
        sync_api.expect(boss.locator("#hpWarn")).to_have_text("Send second warning", timeout=20000)
        if SHOTS:
            boss.screenshot(path=str(Path(SHOTS) / "22_host_panel_warnings.png"))
        browser.close()
        assert errors == [], errors


def age_waits(data, who, seconds=600):
    """Stands in for waiting: moves this person's waiting-room record into the past, so a cool-down can be sat out."""
    with sqlite3.connect(Path(data) / "positions.db") as db:
        db.execute("UPDATE waiting SET at = at - ?, until = until - ? WHERE user_key = ?", (seconds, seconds, who))


def test_a_day_ban_needs_a_warning_a_cool_down_sat_out_and_another_warning(host):
    base, port, data = host
    seed(data, "hostie", "modo", "rex", "sam")
    seed_owner(data)
    invite(base, "hostie", "modo", "rex", "sam")

    def send(who, role, target="rex", **body):
        body = {"kind": "timeout", "warning": "Please stop shouting.", "duration_seconds": 300, **body}
        return api(base, "POST", "/api/host/timeout", who, role, json={"user_id": target, **body})

    def back(who, role, target="rex"):
        return api(base, "POST", "/api/host/end-timeout", who, role, json={"user_id": target})

    def day_ban(who, role, target="rex", hours=24):
        return api(base, "POST", "/api/governance/ban", who, role,
                   json={"user_id": target, "reason": "again", "ban_type": "temporary", "duration_hours": hours})

    def lift(target="rex"):
        ok(owner(base, "POST", "/api/governance/unban", json={"user_id": target}))

    async def run():
        rex = await Walker.open(port, "pl-rex", "rex", "guest")
        event = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Long night", "kind": "event", "rooms": []}), 201)["session"]
        assert send("hostie", "guest").status_code == 403                     # no position yet
        ok(owner(base, "POST", f"/api/positions/sessions/{event['id']}/grants", json={"user": "hostie", "position": "host"}), 201)
        mine = ok(api(base, "GET", "/api/positions/me", "hostie", "guest"))["authorities"]
        assert {"waiting_room", "ban_day"} <= set(mine) and "ban" not in mine

        refused = day_ban("hostie", "guest")
        assert refused.status_code == 409 and "Not yet" in refused.json()["detail"], refused.text
        assert day_ban("modacct", "mod", hours=6).status_code == 409          # any timed ban, any staff account
        assert send("hostie", "guest", warning="").status_code == 400         # a warning has to be written
        assert send("hostie", "guest", target="josie").status_code == 403     # never the owner

        # nobody is sent away before both messages from the system; a tune-up is help, so it needs none
        for kind in ("timeout", "talk", ""):
            early = send("hostie", "guest", kind=kind)
            assert early.status_code == 409 and "both system warnings" in early.json()["detail"], (kind, early.text)
        warned(base, data, "rex", "sam")

        # first warning: they are shown it, and sit the cool-down out
        ok(send("hostie", "guest"))
        shown = await rex.wait(lambda m: m["type"] == "host_teleport")
        assert "Please stop shouting." in shown["text"] and "banned for a day" in shown["text"]
        assert day_ban("hostie", "guest").status_code == 409
        age_waits(data, "rex")
        ok(back("modacct", "mod"))                                            # a moderator account may bring them back
        assert day_ban("hostie", "guest").status_code == 409                  # one warning is not "multiple"
        person = [p for p in ok(api(base, "GET", "/api/positions/me", "hostie", "guest"))["inside"] if p["user"] == "rex"][0]
        assert person["record"] == {"warnings": 1, "cooled": True, "ready": False, "last_warning": None}

        # second warning, after the cool-down: now it is allowed
        # (Josie's later definition: a talking-to is its own thing that ends when the talk does, so the second warning
        # here is a second time-out; the talking-to is tested below)
        ok(send("hostie", "guest", warning="That is the second time."))
        ok(day_ban("hostie", "guest"))
        bans = ok(owner(base, "GET", "/api/host/bans"))["bans"]
        assert [(b["user_id"], b["kind"]) for b in bans if b["user_id"] == "rex"] == [("rex", "temporary")]
        lift()
        back("josie", "owner")

        # cut short, a stay was not sat out; and a tune-up is no warning
        ok(send("hostie", "guest", target="sam"))
        sam = await Walker.open(port, "pl-sam", "sam", "guest")              # gets the screen when the page connects
        await sam.wait(lambda m: m["type"] == "host_teleport")
        ok(back("hostie", "guest", target="sam"))
        ok(send("hostie", "guest", target="sam"))
        assert day_ban("hostie", "guest", target="sam").status_code == 409
        ok(send("hostie", "guest", target="sam", kind="tuneup", warning=""))
        age_waits(data, "sam")
        assert day_ban("hostie", "guest", target="sam").status_code == 409
        ok(back("hostie", "guest", target="sam"))

        # nobody but the owner overrides the owner's own send; the owner needs no warnings
        ok(send("josie", "owner", target="sam"))
        for who, role in (("hostie", "guest"), ("modacct", "mod"), ("adminacct", "admin")):
            r = back(who, role, target="sam")
            assert r.status_code == 403 and "Only the owner" in r.json()["detail"], (who, r.text)
            assert send(who, role, target="sam", duration_seconds=1).status_code == 403, who
        ok(back("josie", "owner", target="sam"))
        ok(day_ban("josie", "owner", target="sam"))
        lift("sam")
        # a day ban ends by itself
        ok(day_ban("josie", "owner", target="sam", hours=0.0002))
        def ask():
            return api(base, "POST", "/api/cricket/reports", "sam", "guest", json={"kind": "help", "text": "hello"})
        assert ask().status_code == 403
        await asyncio.sleep(1.2)
        ok(ask())
        for w in (rex, sam):
            await w.ws.close()

    asyncio.run(run())
    entries = ok(owner(base, "GET", "/api/positions/log?limit=500"))["entries"]
    assert {"TIMEOUT", "TIMEOUT_END", "BAN"} <= {e["action"] for e in entries}



def test_on_the_real_pages_waiting_room_warning_then_ban_for_a_day(host):
    sync_api = pytest.importorskip("playwright.sync_api")
    base, port, data = host
    seed(data, "hana", "ray")
    seed_owner(data)
    invite(base, "hana", "ray")
    ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Warning night", "kind": "gathering", "rooms": []}), 201)
    ok(owner(base, "POST", "/api/positions/saved", json={"user": "hana", "position": "host", "sessions": ["Warning night"]}), 201)
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"no browser here: {exc}")
        errors = []

        def page_for(user, role):
            context = browser.new_context(viewport={"width": 1280, "height": 820})
            sign_in(context, user, role)
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
            return page

        hana, ray = page_for("hana", "guest"), page_for("ray", "guest")
        for page in (hana, ray):
            page.goto(base + "/walk")
            page.wait_for_function("window.PubCastWhere && window.PubCastWhere().room === 'monument'", timeout=30000)
        hana.locator("#cricketBtn").click(timeout=20000)
        hana.locator("#cricketPeople summary").click()
        card = hana.locator("#cricketPeople .cr-card[data-person=ray]")
        sync_api.expect(card).to_be_visible(timeout=30000)
        day = card.get_by_role("button", name="Ban for a day")
        sync_api.expect(day).to_be_disabled()
        sync_api.expect(card).to_contain_text("Waiting-room warnings today: 0")

        def warn(words):
            card.get_by_label("Warning for Ray").fill(words)
            card.get_by_role("button", name="Send to waiting room").click()
            sync_api.expect(ray.locator("#screen")).to_be_visible(timeout=20000)
            sync_api.expect(ray.locator("#screenText")).to_contain_text(words)
            sync_api.expect(card).to_contain_text("In the waiting room until", timeout=20000)

        warned(base, data, "ray")
        warn("Please stop shouting.")
        sync_api.expect(ray.locator("#screenText")).to_contain_text("you can be banned for a day")
        ray.get_by_role("button", name="Write back (your Cricket)").click(timeout=10000)
        sync_api.expect(ray.locator("#cricketPanel")).to_be_visible()
        ray.locator("#cricketPanel textarea").first.fill("I did not realise. Sorry.")   # and it takes typing
        assert ray.locator("#cricketPanel textarea").first.input_value() == "I did not realise. Sorry."
        ray.locator("#cricketPanel").get_by_role("button", name="Ask for the host").click()
        ray.locator("#cricketSend").click()
        sync_api.expect(hana.locator("#cricketPanel")).to_contain_text("I did not realise. Sorry.", timeout=20000)
        if SHOTS:
            ray.screenshot(path=str(Path(SHOTS) / "14_waiting_room_warning.png"))
        age_waits(data, "ray")
        card.get_by_role("button", name="Bring back").click()
        card.get_by_role("button", name="Press again to bring back").click()
        sync_api.expect(ray.locator("#screen")).to_be_hidden(timeout=20000)
        sync_api.expect(card).to_contain_text("A day ban needs one more warning", timeout=20000)
        sync_api.expect(day).to_be_disabled()

        warn("Second time tonight.")
        sync_api.expect(card).to_contain_text("A day ban is allowed", timeout=20000)
        sync_api.expect(day).to_be_enabled()
        if SHOTS:
            hana.screenshot(path=str(Path(SHOTS) / "15_host_day_ban_allowed.png"))
        day.click()
        card.get_by_role("button", name="Press again to ban for a day").click()
        sync_api.expect(hana.locator("#cricketPeople [role=status]")).to_contain_text("banned for a day", timeout=20000)
        sync_api.expect(ray.locator("#screenTitle")).to_have_text("Removed from the server", timeout=20000)

        boss = page_for("josie", "owner")
        boss.goto(base + "/walk")
        sync_api.expect(boss.locator("#hostPanel")).to_be_visible(timeout=30000)
        sync_api.expect(boss.locator("#hpDayBan")).not_to_have_attribute("hidden", "")
        sync_api.expect(boss.locator("#hpWhy")).to_have_count(1)
        browser.close()
        assert errors == [], errors


LAST_WARNING = "This is your last warning. If this continues, you're going to be permanently banned."


def seconds_to_midnight():
    now = time.localtime()
    return time.mktime((now.tm_year, now.tm_mon, now.tm_mday + 1, 0, 0, 0, 0, 0, -1)) - time.time()


def waiting_room(base):
    def send(who, role, target, kind, warning="", **body):
        return api(base, "POST", "/api/host/timeout", who, role,
                   json={"user_id": target, "kind": kind, "warning": warning, "duration_seconds": 300, **body})

    def back(who, role, target):
        return api(base, "POST", "/api/host/end-timeout", who, role, json={"user_id": target})

    def decide(who, role, target, outcome):
        return api(base, "POST", f"/api/positions/talks/{target}/decide", who, role, json={"outcome": outcome})

    def appoint(who, role, target, appointee):
        return api(base, "POST", f"/api/positions/talks/{target}/appoint", who, role, json={"appointee": appointee})

    def me(who, role="guest"):
        return ok(api(base, "GET", "/api/positions/me", who, role))

    return send, back, decide, appoint, me


def test_a_tune_up_has_no_timer_and_the_person_comes_back_when_sorted(host):
    base, port, data = host
    seed(data, "tuhost", "tia", "tom")
    seed_owner(data)
    invite(base, "tuhost", "tia", "tom")
    send, back, decide, appoint, me = waiting_room(base)

    def sorted_out(who):
        return api(base, "POST", "/api/host/sorted", who, "guest")

    async def run():
        tia = await Walker.open(port, "pl-tia", "tia", "guest")
        tom = await Walker.open(port, "pl-tom", "tom", "guest")
        spot = {"type": "presence", "room": "monument", "view": "wide", "pos": [700, 800], "char": "pete"}
        await tia.send(**spot)
        await tom.send(**spot)
        await tom.wait(lambda m: m["type"] in ("peer", "peers"))
        event = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Tune day", "kind": "event", "rooms": []}), 201)["session"]
        ok(owner(base, "POST", f"/api/positions/sessions/{event['id']}/grants", json={"user": "tuhost", "position": "host"}), 201)
        assert sorted_out("tia").status_code == 409                          # not in one

        ok(send("tuhost", "guest", "tia", "tuneup"))
        shown = await tia.wait(lambda m: m["type"] == "host_teleport")
        assert shown["kind"] == "tuneup" and shown["until"] == 0 and "banned" not in shown.get("text", "")
        assert [p for p in me("tuhost")["inside"] if p["user"] == "tia"][0]["waiting_kind"] == "tuneup"
        assert sorted_out("tom").status_code == 409                          # only your own
        ok(sorted_out("tia"))
        await tia.wait(lambda m: m["type"] == "host_timeout_end")
        assert [p for p in me("tuhost")["inside"] if p["user"] == "tia"][0]["record"]["warnings"] == 0

        # nobody lets themselves out of a time-out
        warned(base, data, "tia")
        ok(send("tuhost", "guest", "tia", "timeout", "Stop that."))
        assert sorted_out("tia").status_code == 409
        # a tune-up replaces a running time-out, and the old timer does not end it
        ok(send("tuhost", "guest", "tia", "tuneup"))
        ok(back("tuhost", "guest", "tia"))                                   # staff can still bring them back
        for w in (tia, tom):
            await w.ws.close()

    asyncio.run(run())


def test_a_talking_to_waits_for_the_talk_and_ends_in_let_in_or_let_go(host):
    base, port, data = host
    seed(data, "thost", "tmod", "tapt", "rue", "sol", "ned")
    seed_owner(data)
    invite(base, "thost", "tmod", "tapt", "rue", "sol", "ned")
    send, back, decide, appoint, me = waiting_room(base)

    def say(who, report, text, role="guest"):
        return api(base, "POST", f"/api/cricket/reports/{report}/messages", who, role, json={"text": text})

    def talk_of(who, target, role="guest"):
        return next((t for t in me(who, role)["talks"] if t["user"] == target), None)

    async def run():
        walkers = {n: await Walker.open(port, f"pl-{n}", n, "guest") for n in ("thost", "tmod", "tapt", "rue", "sol", "ned")}
        event = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Talk night", "kind": "gathering", "rooms": []}), 201)["session"]
        grants = f"/api/positions/sessions/{event['id']}/grants"
        ok(owner(base, "POST", grants, json={"user": "thost", "position": "host"}), 201)
        ok(owner(base, "POST", grants, json={"user": "tmod", "position": "moderator"}), 201)

        # a moderator may send someone; no warning has to be typed, and there is no timer
        warned(base, data, "rue", "sol", "ned")
        ok(send("tmod", "guest", "rue", "talk"))
        shown = await walkers["rue"].wait(lambda m: m["type"] == "host_teleport")
        assert shown["kind"] == "talk" and shown["until"] == 0
        # ...but the moderator does not hold the talk
        assert talk_of("tmod", "rue") is None
        assert decide("tmod", "guest", "rue", "glitch").status_code == 403
        assert appoint("tmod", "guest", "rue", "tapt").status_code == 403
        # nothing else ends it
        for refused in (back("tmod", "guest", "rue"), back("josie", "owner", "rue"),
                        send("thost", "guest", "rue", "tuneup"),
                        api(base, "POST", "/api/host/sorted", "rue", "guest")):
            assert refused.status_code == 409, refused.text
        assert decide("rue", "guest", "rue", "glitch").status_code == 403

        held = talk_of("thost", "rue")
        assert held["may_decide"] and held["may_appoint"] and held["report"]
        report = held["report"]
        # the private conversation: they write, the host answers, and the moderator cannot see it
        ok(say("rue", report, "My mic looped. I did not mean it."))
        assert say("tmod", report, "me too").status_code == 404
        assert report not in [d["id"] for d in line(base, "tmod", "guest")["desk"]]
        ok(say("thost", report, "Was this a glitch? What is going on?"))
        mine = [r for r in line(base, "rue", "guest")["mine"] if r["id"] == report][0]
        assert mine["kind"] == "talk" and [m["staff"] for m in mine["messages"]] == [False, True]
        assert api(base, "POST", f"/api/cricket/reports/{report}/close", "rue", "guest").status_code == 409
        assert api(base, "POST", f"/api/cricket/reports/{report}/close", "thost", "guest").status_code == 409

        # the host hands it to someone with no position at all
        assert talk_of("tapt", "rue") is None and say("tapt", report, "x").status_code == 404
        assert appoint("thost", "guest", "rue", "rue").status_code == 400
        ok(appoint("thost", "guest", "rue", "tapt"))
        assert talk_of("tapt", "rue")["may_decide"] and not talk_of("tapt", "rue")["may_appoint"]
        assert report in [d["id"] for d in line(base, "tapt", "guest")["desk"]] and line(base, "tapt", "guest")["staff"]
        ok(say("tapt", report, "Here is what has to happen now."))

        ok(decide("tapt", "guest", "rue", "last_warning"))
        end = await walkers["rue"].wait(lambda m: m["type"] == "host_timeout_end")
        assert end["text"] == LAST_WARNING
        mine = [r for r in line(base, "rue", "guest")["mine"] if r["id"] == report][0]
        assert mine["status"] == "closed" and mine["messages"][-1]["text"] == LAST_WARNING
        assert decide("thost", "guest", "rue", "let_go").status_code == 404           # already over
        person = [p for p in me("thost")["inside"] if p["user"] == "rue"][0]
        assert person["waiting_kind"] == "" and person["record"]["last_warning"]
        assert person["record"]["warnings"] == 1 and person["record"]["cooled"] and not person["record"]["ready"]
        # a last warning is not a permanent ban by itself, and hosts still cannot give one
        assert api(base, "POST", "/api/governance/ban", "thost", "guest",
                   json={"user_id": "rue", "ban_type": "permanent"}).status_code == 403
        # the next warning today opens the day ban
        ok(send("thost", "guest", "rue", "timeout", "Again."))
        assert [p for p in me("thost")["inside"] if p["user"] == "rue"][0]["record"]["ready"]
        ok(back("thost", "guest", "rue"))

        # a glitch counts for nothing
        ok(send("thost", "guest", "ned", "talk", "Your avatar was flailing."))
        ok(decide("thost", "guest", "ned", "glitch"))
        end = await walkers["ned"].wait(lambda m: m["type"] == "host_timeout_end")
        assert "text" not in end
        record = [p for p in me("thost")["inside"] if p["user"] == "ned"][0]["record"]
        assert record == {"warnings": 0, "cooled": False, "ready": False, "last_warning": None}

        # let go: banned until midnight, never for good, and needing no earlier warnings
        ok(send("thost", "guest", "sol", "talk", "We need to talk."))
        ok(decide("thost", "guest", "sol", "let_go"))
        await walkers["sol"].send(type="ping")
        gone = await walkers["sol"].wait(lambda m: m["type"] == "banned")
        assert gone["reason"] == "Banned for the rest of the day, not permanently."
        ban = [b for b in ok(owner(base, "GET", "/api/host/bans"))["bans"] if b["user_id"] == "sol"][0]
        assert ban["kind"] == "temporary" and abs(ban["until"] - time.time() - seconds_to_midnight()) < 30
        note = [n for n in me("josie", "owner")["notices"] if n["target"] == "sol" and n["kind"] == "talking"][0]
        assert note["undone"] is False                                       # they did not come back
        assert api(base, "POST", f"/api/positions/notices/{note['id']}/undo", "josie", "owner").status_code == 409
        ok(owner(base, "POST", "/api/governance/unban", json={"user_id": "sol"}))

        # the owner's talking-to stays the owner's, or whoever the owner appoints
        ok(send("josie", "owner", "ned", "talk"))
        assert talk_of("thost", "ned") is None
        assert decide("thost", "guest", "ned", "glitch").status_code == 403
        assert appoint("thost", "guest", "ned", "tapt").status_code == 403
        ok(appoint("josie", "owner", "ned", "tmod"))
        ok(decide("tmod", "guest", "ned", "glitch"))
        for w in walkers.values():
            await w.ws.close()

    asyncio.run(run())
    actions = {e["action"] for e in ok(owner(base, "GET", "/api/positions/log?limit=500"))["entries"]}
    assert {"TALK_APPOINT", "TALK_LAST_WARNING", "TALK_GLITCH", "TALK_LET_GO"} <= actions, actions


def test_a_talking_to_is_still_waiting_after_pubcast_restarts(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1",
               PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")

    def start():
        log = open(data / "host.log", "a", encoding="utf-8")
        proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port),
                                 "--log-level", "warning"], cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
        deadline = time.time() + 90
        while time.time() < deadline:
            assert proc.poll() is None, (data / "host.log").read_text(encoding="utf-8")[-3000:]
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    return proc
            except httpx.RequestError:
                pass
            time.sleep(0.2)
        proc.kill()
        raise AssertionError("PubCast host did not come up within 90 s")

    def stop(proc):
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(5)

    send, back, decide, appoint, me = waiting_room(base)
    proc = start()
    try:
        seed(data, "kit", "lou")
        seed_owner(data)
        invite(base, "kit", "lou")
        ok(send("josie", "owner", "kit", "talk", "Wait for me."))
        ok(send("josie", "owner", "lou", "tuneup"))
        report = me("josie", "owner")["talks"][0]["report"]
        stop(proc)
        proc = start()
        assert [(t["user"], t["report"]) for t in me("josie", "owner")["talks"]] == [("kit", report)]

        async def run():
            kit = await Walker.open(port, "pl-kit", "kit", "guest")
            shown = await kit.wait(lambda m: m["type"] == "host_teleport")
            assert shown["kind"] == "talk" and "Wait for me." in shown["text"]
            lou = await Walker.open(port, "pl-lou", "lou", "guest")          # the tune-up did not survive: nothing holds them
            await lou.none(lambda m: m["type"] == "host_teleport")
            assert back("josie", "owner", "kit").status_code == 409
            ok(decide("josie", "owner", "kit", "glitch"))
            await kit.wait(lambda m: m["type"] == "host_timeout_end")
            for w in (kit, lou):
                await w.ws.close()

        asyncio.run(run())
        stop(proc)
        proc = start()
        assert me("josie", "owner")["talks"] == []                           # and an ended one stays ended
    finally:
        stop(proc)


def test_on_the_real_pages_tune_up_and_talking_to(host):
    sync_api = pytest.importorskip("playwright.sync_api")
    base, port, data = host
    seed(data, "hope", "ava", "wit")
    seed_owner(data)
    invite(base, "hope", "ava", "wit")
    ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Fix night", "kind": "gathering", "rooms": []}), 201)
    ok(owner(base, "POST", "/api/positions/saved", json={"user": "hope", "position": "host", "sessions": ["Fix night"]}), 201)
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"no browser here: {exc}")
        errors = []

        def page_for(user, role):
            context = browser.new_context(viewport={"width": 1280, "height": 820})
            sign_in(context, user, role)
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
            page.goto(base + "/walk")
            page.wait_for_function("window.PubCastWhere && window.PubCastWhere().room === 'monument'", timeout=30000)
            return page

        hope, ava, wit = page_for("hope", "guest"), page_for("ava", "guest"), page_for("wit", "guest")
        seen_by_wit = "async () => (await (await fetch('/api/positions/me')).json()).ok"
        assert wit.evaluate(seen_by_wit)
        hope.locator("#cricketBtn").click(timeout=20000)
        hope.locator("#cricketPeople summary").click()
        card = hope.locator("#cricketPeople .cr-card[data-person=ava]")
        sync_api.expect(card).to_be_visible(timeout=30000)

        # ---- tune-up
        why, long = card.get_by_label("Why for Ava"), card.get_by_label("How long for Ava")
        why.select_option("tuneup")
        sync_api.expect(long).to_be_disabled()
        card.get_by_role("button", name="Send to waiting room").click()
        strip = ava.locator("#tuneup")
        sync_api.expect(strip).to_be_visible(timeout=20000)
        sync_api.expect(ava.locator("#screen")).to_be_hidden()                 # the picture is still there
        assert ava.evaluate("document.getElementById('panel').inert") is False
        sync_api.expect(ava.locator("#viewSel")).to_be_disabled()
        ava.locator("#glbMannequin").click()                                  # an avatar control works
        sync_api.expect(ava.locator("#glbInfo")).not_to_be_empty(timeout=30000)
        where = ava.evaluate("window.PubCastWhere().room")
        stood = ava.evaluate("window.PubCastWalk.S.pos.slice()")
        for key in ("ArrowLeft", "ArrowRight"):                              # they can walk, to try the avatar out
            ava.keyboard.down(key)
            ava.wait_for_timeout(400)
            ava.keyboard.up(key)
            if ava.evaluate("window.PubCastWalk.S.pos.slice()") != stood:
                break
        assert ava.evaluate("window.PubCastWalk.S.pos.slice()") != stood
        ava.evaluate("window.PubCastWalk.goTo('parking_lot')")              # but no door takes them anywhere
        ava.wait_for_timeout(500)
        assert ava.evaluate("window.PubCastWhere().room") == where
        # they see nobody, and nobody sees them
        wit.wait_for_function("!window.PubCastWalk.S.peers.has('ava') && window.PubCastWalk.S.peers.has('hope')", timeout=15000)
        assert ava.evaluate("window.PubCastWalk.S.peers.size") == 0
        sync_api.expect(card).to_contain_text("In a tune-up", timeout=20000)
        if SHOTS:
            ava.screenshot(path=str(Path(SHOTS) / "16_tune_up.png"))
        hidden = lambda: [e for e in ok(owner(base, "GET", "/api/host/roster"))["people"] if e["user_id"] == "ava"][0]
        deadline = time.time() + 10
        while hidden()["pos"] is not None and time.time() < deadline:
            time.sleep(0.3)
        assert hidden()["pos"] is None and hidden()["room"] == "waiting_room_disciplinary"
        ava.reload()                                                            # reloading does not lose it
        sync_api.expect(strip).to_be_visible(timeout=30000)
        ava.get_by_role("button", name="I'm sorted: take me back").click()
        sync_api.expect(strip).to_be_hidden(timeout=20000)
        sync_api.expect(ava.locator("#viewSel")).to_be_enabled()
        deadline = time.time() + 10
        while hidden()["pos"] is None and time.time() < deadline:
            time.sleep(0.3)
        assert hidden()["pos"] is not None

        wit.wait_for_function("window.PubCastWalk.S.peers.has('ava')", timeout=15000)        # and is seen again
        ava.wait_for_function("window.PubCastWalk.S.peers.has('wit')", timeout=15000)

        # ---- talking-to
        sync_api.expect(card).not_to_contain_text("In a tune-up", timeout=20000)
        warned(base, data, "ava")
        why.select_option("talk")
        card.get_by_role("button", name="Send to waiting room").click()
        sync_api.expect(ava.locator("#screen")).to_be_visible(timeout=20000)
        sync_api.expect(ava.locator("#screenText")).to_contain_text("Someone will come and talk with you")
        sync_api.expect(ava.locator("#screenTime")).to_be_empty()
        ava.get_by_role("button", name="Write back (your Cricket)").click(timeout=10000)
        theirs = ava.locator("#cricketMine .cr-card", has_text="Talking-to")
        sync_api.expect(theirs).to_be_visible(timeout=20000)
        sync_api.expect(theirs.get_by_role("button", name="Close")).to_be_hidden()
        theirs.get_by_label("Add to this conversation").fill("It was the cape. It got stuck.")
        theirs.get_by_role("button", name="Send").click()
        talk = hope.locator("#cricketTalks .cr-card[data-person=ava]")
        sync_api.expect(talk).to_be_visible(timeout=20000)
        desk = hope.locator("#cricketDesk .cr-card", has_text="Ava · Talking-to")
        sync_api.expect(desk).to_contain_text("It was the cape.", timeout=20000)
        sync_api.expect(desk.get_by_role("button", name="Close it")).to_be_hidden()
        desk.get_by_label("Your answer").fill("Understood. This is what has to happen now.")
        desk.get_by_role("button", name="Answer").click()
        sync_api.expect(theirs).to_contain_text("This is what has to happen now.", timeout=20000)
        talk.locator("select").select_option("wit")
        talk.get_by_role("button", name="Appoint them to talk").click()
        sync_api.expect(talk).to_contain_text("Handed to Wit.", timeout=20000)
        if SHOTS:
            hope.screenshot(path=str(Path(SHOTS) / "17_host_talking_to.png"))
            ava.screenshot(path=str(Path(SHOTS) / "18_waiting_for_a_talk.png"))
        wit.locator("#cricketBtn").click(timeout=20000)
        theirs_to_end = wit.locator("#cricketTalks .cr-card[data-person=ava]")
        sync_api.expect(theirs_to_end).to_be_visible(timeout=20000)
        theirs_to_end.get_by_role("button", name="Let in: last warning").click()
        theirs_to_end.get_by_role("button", name="Press again: let in: last warning").click()
        sync_api.expect(ava.locator("#screenTitle")).to_have_text("You're back in", timeout=20000)
        sync_api.expect(ava.locator("#screenText")).to_have_text(LAST_WARNING)
        ava.locator("#cricketPanel header button").click()
        if SHOTS:
            ava.screenshot(path=str(Path(SHOTS) / "19_last_warning.png"))
        ava.get_by_role("button", name="I understand").click()
        sync_api.expect(ava.locator("#screen")).to_be_hidden()
        sync_api.expect(talk).to_have_count(0, timeout=20000)
        sync_api.expect(card).to_contain_text("Had a last warning on", timeout=20000)
        browser.close()
        assert errors == [], errors


def test_two_messages_from_the_system_come_before_freeze_waiting_room_or_boot(host):
    base, port, data = host
    seed(data, "lhost", "lex", "lin", "lee")
    seed_owner(data)
    invite(base, "lhost", "lex", "lin", "lee")
    send, back, decide, appoint, me = waiting_room(base)

    def warn(who, target, role="guest"):
        return api(base, "POST", "/api/governance/warn", who, role, json={"user_id": target})

    def freeze(who, target, role="guest", on=True):
        return api(base, "POST", f"/api/governance/{'freeze' if on else 'unfreeze'}", who, role, json={"user_id": target})

    def them(target):
        return [p for p in me("lhost")["inside"] if p["user"] == target][0]

    def seen_at(target):
        entry = [e for e in ok(owner(base, "GET", "/api/host/roster"))["people"] if e["user_id"] == target][0]
        return entry["pos"]

    async def run():
        lex = await Walker.open(port, "pl-lex", "lex", "guest")
        host_ws = await Walker.open(port, "pl-lhost", "lhost", "guest")
        spot = {"type": "presence", "room": "monument", "view": "wide", "pos": [700, 800], "char": "pete"}
        await lex.send(**spot)
        await host_ws.send(**spot)
        assert warn("lhost", "lex").status_code == 403                       # no position yet
        event = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Ladder day", "kind": "event", "rooms": []}), 201)["session"]
        ok(owner(base, "POST", f"/api/positions/sessions/{event['id']}/grants", json={"user": "lhost", "position": "host"}), 201)
        assert warn("lhost", "josie").status_code == 403 and warn("lhost", "lhost").status_code == 400

        def too_early():
            for refused in (kick(base, "lhost", "guest", "lex"), freeze("lhost", "lex"),
                            send("lhost", "guest", "lex", "timeout", "No."), send("lhost", "guest", "lex", "talk")):
                assert refused.status_code == 409 and "both system warnings" in refused.json()["detail"], refused.text

        too_early()
        first = ok(warn("lhost", "lex"))
        assert first["level"] == 1 and first["delivered"]
        shown = await lex.wait(lambda m: m["type"] == "host_warning")
        assert shown["text"] == "You are misbehaving."
        too_early()                                                          # one is not both
        assert them("lex")["system_warnings"] == {"sent": 1, "received": 1} and not them("lex")["may_escalate"]
        assert ok(warn("lhost", "lex"))["level"] == 2
        shown = await lex.wait(lambda m: m["type"] == "host_warning")
        assert shown["text"] == "This can't continue."
        assert warn("lhost", "lex").status_code == 409                       # there is no third
        assert them("lex")["may_escalate"]

        # frozen: whatever their page sends, the others and the roster have them where they were
        ok(freeze("lhost", "lex"))
        await lex.wait(lambda m: m["type"] == "host_freeze")
        assert them("lex")["frozen"]
        await lex.send(type="player_move", room="monument", view="wide", pos=[900, 820], moving=True)
        await lex.send(**dict(spot, pos=[950, 830]))
        await asyncio.sleep(0.5)
        assert seen_at("lex") == [700, 800]
        await lex.ws.close()
        again = await Walker.open(port, "pl-lex2", "lex", "guest")           # coming back does not unfreeze
        await again.wait(lambda m: m["type"] == "host_freeze")
        await again.send(**spot)
        ok(freeze("lhost", "lex", on=False))
        await again.wait(lambda m: m["type"] == "host_unfreeze")
        await again.send(**dict(spot, pos=[950, 830]))
        await asyncio.sleep(0.5)
        assert seen_at("lex") == [950, 830]

        # the waiting room ends a freeze
        ok(freeze("lhost", "lex"))
        assert freeze("lex", "lex", "mod", on=False).status_code == 403       # nobody unfreezes themselves
        ok(send("lhost", "guest", "lex", "talk"))
        await again.wait(lambda m: m["type"] == "host_unfreeze")
        assert not them("lex")["frozen"]
        ok(decide("lhost", "guest", "lex", "glitch"))
        ok(kick(base, "lhost", "guest", "lex"))                              # and Boot, now that both were had

        # sent while they were away: it waits for them, and counts when it arrives
        away = ok(warn("lhost", "lin"))
        assert not away["delivered"]
        held = warn("lhost", "lin")
        assert held.status_code == 409 and "hasn't reached them" in held.json()["detail"], held.text
        assert kick(base, "lhost", "guest", "lin").status_code == 409
        lin = await Walker.open(port, "pl-lin", "lin", "guest")
        shown = await lin.wait(lambda m: m["type"] == "host_warning")
        assert shown["text"] == "You are misbehaving."
        assert ok(warn("lhost", "lin"))["level"] == 2
        ok(kick(base, "lhost", "guest", "lin"))

        # the owner needs none, and what the owner froze stays frozen
        lee = await Walker.open(port, "pl-lee", "lee", "guest")
        ok(freeze("josie", "lee", "owner"))
        for refused in (freeze("lhost", "lee", on=False), freeze("lhost", "lee"),
                        send("lhost", "guest", "lee", "tuneup")):
            assert refused.status_code == 403 and "Only the owner" in refused.json()["detail"], refused.text
        ok(freeze("josie", "lee", "owner", on=False))
        for w in (again, host_ws, lin, lee):
            await w.ws.close()

    asyncio.run(run())
    actions = {e["action"] for e in ok(owner(base, "GET", "/api/positions/log?limit=500"))["entries"]}
    assert {"SYSTEM_WARNING", "FREEZE", "UNFREEZE"} <= actions, actions
