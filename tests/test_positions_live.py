"""Positions on the real host (uvicorn main:app with auth enforced, real accounts, real HTTP, real walker sockets) and,
when a browser is installed, through the real pages: the owner's positions page, the walking page and the Cricket."""
from __future__ import annotations

import asyncio
import os
import sqlite3
from pathlib import Path

import pytest

from tests.test_cricket_line_live import line, sign_in
from tests.test_two_player_world import Walker, api, host, tok  # noqa: F401  (host is the running-server fixture)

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

        # a host cannot act against another position holder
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
        muted = person.get_by_role("switch", name="Chat muted")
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
        sync_api.expect(boss.locator("#cricketPeople [role=status]")).to_contain_text("Una can chat again.")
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
        walkers = [await Walker.open(port, f"pl-{n}", n, "owner" if n == "josie" else "guest")
                   for n in ("josie", "dee", "vic", "robin")]
        shoot = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Friday shoot", "kind": "shoot", "rooms": []}), 201)["session"]
        ok(owner(base, "POST", f"/api/positions/sessions/{shoot['id']}/grants", json={"user": "dee", "position": "director"}), 201)
        sent = ok(api(base, "POST", "/api/cricket/reports", "vic", "guest",
                      json={"kind": "help", "text": "Dee and Robin are arguing beside my mic"}))
        assert sent["went_to"] == "Sent to the owner only, because of who it names."
        report = sent["report"]["id"]
        assert report not in [d["id"] for d in line(base, "dee", "guest")["desk"]]
        assert report in [d["id"] for d in line(base, "josie", "owner")["desk"]]
        for walker in walkers:
            await walker.ws.close()

    asyncio.run(run())


def test_the_chat_muted_switch_really_silences_the_studio_chat(host):
    base, port, data = host
    seed(data, "vic")
    seed_owner(data)
    invite(base, "vic")

    def say(text):
        return api(base, "POST", "/api/chat/rooms/world/send", "vic", "guest", json={"text": text})

    async def run():
        vic = await Walker.open(port, "pl-vic", "vic", "guest")
        ok(say("before the mute"))
        ok(owner(base, "POST", "/api/governance/mute", json={"user_id": "vic"}))
        refused = say("while muted")
        assert refused.status_code == 409 and refused.json()["detail"] == "You are muted in chat, so this was not sent."
        ok(owner(base, "POST", "/api/governance/unmute", json={"user_id": "vic"}))
        ok(say("after the mute"))
        said = [m["text"] for m in ok(owner(base, "GET", "/api/chat/rooms/world?limit=20"))["recent_messages"]]
        assert "while muted" not in said and {"before the mute", "after the mute"} <= set(said)
        await vic.ws.close()

    asyncio.run(run())


def test_only_the_owner_bans_for_good_until_the_owner_gives_that_to_someone(host):
    base, port, data = host
    seed(data, "sec", "vic")
    seed_owner(data)
    invite(base, "sec", "vic")

    def ban(who, role, **body):
        return api(base, "POST", "/api/governance/ban", who, role, json={"user_id": "vic", "reason": "test", **body})

    def lift():
        ok(owner(base, "POST", "/api/governance/unban", json={"user_id": "vic"}))

    async def run():
        vic = await Walker.open(port, "pl-vic", "vic", "guest")
        event = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "Big day", "kind": "event", "rooms": []}), 201)["session"]
        grants = f"/api/positions/sessions/{event['id']}/grants"
        first = ok(owner(base, "POST", grants, json={"user": "sec", "position": "security_manager"}), 201)["id"]
        me = ok(api(base, "GET", "/api/positions/me", "sec", "guest"))
        assert "boot" in me["authorities"] and "ban" not in me["authorities"]
        assert ban("sec", "guest", ban_type="permanent").status_code == 403       # the security manager position
        for body in ({"ban_type": "permanent"}, {"ban_type": "temporary"}, {"ban_type": "temporary", "duration_hours": 25}):
            refused = ban("modacct", "mod", **body)                              # a moderator account, no position
            assert refused.status_code == 403 and "Only the owner" in refused.json()["detail"], (body, refused.text)
            assert ban("adminacct", "admin", **body).status_code == 403, body
        # Josie's later rule the same day: a timed ban now needs warnings first (tested in the day-ban test below)
        assert ban("modacct", "mod", ban_type="temporary", duration_hours=6).status_code == 409
        ok(ban("modacct", "mod"))                                                 # a boot, as before
        lift()
        ok(owner(base, "POST", f"/api/positions/grants/{first}/revoke"))
        ok(owner(base, "POST", grants, json={"user": "sec", "position": "security_manager", "extras": ["ban"]}), 201)
        ok(ban("sec", "guest", ban_type="permanent"))                             # the owner chose to give it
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

        # first warning: they are shown it, and sit the cool-down out
        ok(send("hostie", "guest"))
        shown = await rex.wait(lambda m: m["type"] == "host_teleport")
        assert "Please stop shouting." in shown["text"] and "banned for a day" in shown["text"]
        assert day_ban("hostie", "guest").status_code == 409
        age_waits(data, "rex")
        ok(back("modacct", "mod"))                                            # a moderator account may bring them back
        assert day_ban("hostie", "guest").status_code == 409                  # one warning is not "multiple"
        person = [p for p in ok(api(base, "GET", "/api/positions/me", "hostie", "guest"))["inside"] if p["user"] == "rex"][0]
        assert person["record"] == {"warnings": 1, "cooled": True, "ready": False}

        # second warning, after the cool-down: now it is allowed
        ok(send("hostie", "guest", kind="talk", warning="That is the second time."))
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
        sync_api.expect(card).to_contain_text("Warnings today: 0")

        def warn(words):
            card.get_by_label("Warning for Ray").fill(words)
            card.get_by_role("button", name="Send to waiting room").click()
            sync_api.expect(ray.locator("#screen")).to_be_visible(timeout=20000)
            sync_api.expect(ray.locator("#screenText")).to_contain_text(words)
            sync_api.expect(card).to_contain_text("In the waiting room until", timeout=20000)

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
