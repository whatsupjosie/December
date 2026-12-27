"""Jeremy's case memory through the real server (uvicorn main:app, sign-in enforced, real HTTP): the Cricket's
"Did that get you there?" becomes a result, and For Jeremy keeps every try, ranks what worked before, keeps an item
open on a red light and closes it on a green one."""
from __future__ import annotations

import sqlite3
import time

from tests.test_cricket_line_live import api
from tests.test_cricket_manual_live import host  # noqa: F401  (the running-server fixture)

HOW_TO = "How do I freeze someone?"
SITUATION = "how-to answered from the manual: Freezing someone"


def ask(base, who, text):
    out = api(base, "POST", "/api/cricket/reports", who, "guest", json={"kind": "help", "text": text})
    assert out.status_code == 200, out.text
    time.sleep(3.1)                                     # one new report per person every three seconds
    return out.json()


def jeremy(base):
    return api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]


def bind_observed_incident(base, item, incident_ref):
    """This scenario defines separate observed occurrences, not independent report IDs."""
    linked = api(base, "POST", f"/api/cricket/jeremy/{item['id']}/incident", "josie", "owner",
                 json={"incident_source": "owner_observation", "incident_ref": incident_ref,
                       "revision": item["revision"],
                       "reason": "The test owner observed this distinct synthetic studio occurrence."})
    assert linked.status_code == 200, linked.text
    item = linked.json()["item"]
    assert (item["incident_source"], item["incident_ref"]) == ("owner_observation", incident_ref)
    return item


def test_jeremys_library_learns_from_results(host):  # noqa: F811
    base, port, data = host
    for guest in ("sam", "tia", "uma", "vic"):
        assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                   json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200

    # "Did that get you there?" Writing back means it didn't; closing it yourself means it did.
    stuck = ask(base, "sam", HOW_TO)
    assert stuck["manual"] == "Freezing someone"
    r = api(base, "POST", f"/api/cricket/reports/{stuck['report']['id']}/messages", "sam", "guest",
            json={"text": "That button isn't there for me"})
    assert r.status_code == 200, r.text
    fine = ask(base, "tia", HOW_TO)
    assert api(base, "POST", f"/api/cricket/reports/{fine['report']['id']}/close", "tia", "guest").status_code == 200

    library = api(base, "GET", "/api/cricket/jeremy/library", "josie", "owner")
    assert library.status_code == 200, library.text
    manual = [s for s in library.json()["situations"] if s["situation"] == SITUATION]
    assert manual and manual[0]["cases"] == 2
    entry = manual[0]["courses"][0]
    assert (entry["worked"], entry["failed"]) == (1, 1)
    assert api(base, "GET", "/api/cricket/jeremy/library", "sam", "guest").status_code == 403

    # For Jeremy: red keeps it open for the next try, green closes it
    crash = ask(base, "uma", "the whole studio crashed on me")
    assert crash["routed"] == "jeremy"
    item = [i for i in jeremy(base) if i["report_id"] == crash["report"]["id"]][0]
    assert item["suggest"]["courses"] == [] and item["tried"] == []
    item = bind_observed_incident(base, item, "studio-occurrence-one")
    path = f"/api/cricket/jeremy/{item['id']}/tried"
    assert api(base, "POST", path, "uma", "guest", json={"course": "x", "result": "green"}).status_code == 403
    assert api(base, "POST", path, "josie", "owner", json={"course": "x", "result": "maybe"}).status_code == 400
    red = api(base, "POST", path, "josie", "owner", json={"course": "Reloaded the studio page", "result": "red"}).json()
    assert red["kept_open"] is True and red["item"]["status"] == "waiting"
    assert [t["result"] for t in red["item"]["tried"]] == ["red"]
    green = api(base, "POST", path, "josie", "owner", json={"course": "Restarted the host program", "result": "green"}).json()
    assert green["kept_open"] is False and green["item"]["status"] == "done"
    assert api(base, "POST", path, "josie", "owner", json={"course": "again", "result": "green"}).status_code == 409

    # the next crash: what worked comes first, what failed comes after
    again = ask(base, "vic", "studio crashed again, everything froze")
    item = [i for i in jeremy(base) if i["report_id"] == again["report"]["id"]][0]
    item = bind_observed_incident(base, item, "studio-occurrence-two")
    ranked = [c["course"] for c in item["suggest"]["courses"]]
    assert ranked == ["Restarted the host program", "Reloaded the studio page"], item["suggest"]
    path = f"/api/cricket/jeremy/{item['id']}/tried"
    api(base, "POST", path, "josie", "owner", json={"course": "restarted the host program", "result": "red"})
    item = [i for i in jeremy(base) if i["report_id"] == again["report"]["id"]][0]
    assert item["suggest"]["courses"][-1]["here"] == "didn't work"           # tried and failed here: not first again
    assert item["suggest"]["courses"][0]["course"] == "Reloaded the studio page"
    # the panel's own overview carries the same thing
    overview = api(base, "GET", "/api/cricket", "josie", "owner").json()["jeremy"]
    assert [i for i in overview if i["id"] == item["id"]][0]["suggest"]["courses"]

    # the old Done button still works, and the course is kept with its result not known
    done = api(base, "POST", f"/api/cricket/jeremy/{item['id']}/done", "josie", "owner",
               json={"outcome": "Rebooted the laptop"}).json()
    assert done["item"]["status"] == "done" and done["case"]

    # never anyone's own words in Jeremy's store
    db = sqlite3.connect(data / "system" / "system_memory.db")
    text = " ".join(" ".join(map(str, row)) for row in db.execute(
        "SELECT c.situation, c.summary, t.course, t.confirmed FROM cases c JOIN case_tries t ON t.case_id = c.id"))
    for words in ("crashed", "froze", "button isn't there", "freeze someone"):
        assert words not in text, words
    assert "they wrote back for a person" in text and "they closed it themselves" in text

    # the catalog lists Jeremy's store
    memory = api(base, "GET", "/api/pubpartner/memory", "josie", "owner")
    assert memory.status_code == 200, memory.text
    ids = {s["id"]: s for s in memory.json()["stores"]}
    assert ids["jeremy_cases"]["counts"]["tries"]["green"] >= 2 and ids["jeremy_cases"]["ok"] is True


def test_for_jeremy_on_the_real_page(host):  # noqa: F811
    """The owner sees what worked before on the real page, picks it with Use this, and presses Worked."""
    import pytest
    sync_api = pytest.importorskip("playwright.sync_api")
    from tests.test_cricket_line_live import sign_in
    base, port, data = host
    assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
               json={"door": "_place", "user_id": "wes", "invited": True}).status_code == 200
    crash = ask(base, "wes", "my whole studio crashed")
    item = [i for i in jeremy(base) if i["report_id"] == crash["report"]["id"]][0]
    item = bind_observed_incident(base, item, "studio-occurrence-three")
    assert item["suggest"]["courses"], "the earlier test leaves cases to learn from"
    restart = next(c for c in item["suggest"]["courses"] if c["course"] == "Restarted the host program")
    assert (restart["worked"], restart["failed"]) == (1, 1)
    current = restart["current_evidence"]
    assert (current["worked"], current["failed"], current["known_incidents"]) == (1, 1, 2)
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:
            pytest.skip(f"no browser here: {exc}")
        errors = []
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        sign_in(ctx, "josie", "owner")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/host-line")
        page.locator("#cricketBtn").wait_for(state="visible", timeout=20000)
        page.locator("#cricketBtn").click()
        cricket = page.locator("#cricketPanel")
        sync_api.expect(cricket.locator("#cricketMemory")).to_be_visible()
        sync_api.expect(cricket.locator("#cricketJeremy")).to_have_count(0)

        cricket.get_by_role("button", name="Jeremy’s case log").click()
        jeremy_panel = page.get_by_role("dialog", name="Jeremy")
        case_log = jeremy_panel.locator("#jeremyCaseLog")
        sync_api.expect(case_log).to_contain_text("Restarted the host program", timeout=20000)
        page.keyboard.press("Escape")
        sync_api.expect(jeremy_panel).to_be_hidden()
        sync_api.expect(cricket.get_by_role("button", name="Jeremy’s case log")).to_be_focused()
        cricket.get_by_role("button", name="Close", exact=True).click()

        page.locator("#memoryBtn").click()
        memory = page.get_by_role("dialog", name="Memory library")
        sync_api.expect(memory.get_by_role("heading", name="Jeremy")).to_be_visible()
        sync_api.expect(memory.get_by_role("heading", name="Alex")).to_be_visible()
        sync_api.expect(memory).to_contain_text("Jeremy's case memory and protocols")
        sync_api.expect(memory).to_contain_text("Alex's vessel")
        sync_api.expect(memory.locator("#cricketMemory")).to_have_count(0)
        memory.get_by_role("button", name="Jeremy’s case log").click()
        sync_api.expect(case_log).to_contain_text("Restarted the host program", timeout=20000)
        page.keyboard.press("Escape")
        sync_api.expect(memory.get_by_role("button", name="Jeremy’s case log")).to_be_focused()
        memory.get_by_role("button", name="Close", exact=True).click()

        page.locator("#jeremyBtn").click()
        box = jeremy_panel.locator("#cricketJeremy")
        card = box.locator(f".cr-card[data-item='{item['id']}']")
        sync_api.expect(card).to_contain_text("Repair options (the same kind of matter)", timeout=20000)
        # Raw historical reports and qualified observations are labeled separately.
        sync_api.expect(card.locator(".cr-before")).to_contain_text(
            "Restarted the host program: 1 recorded successes in 2 historical attempt reports")
        sync_api.expect(card.locator(".cr-before")).to_contain_text("Current build: 1 worked, 1 failed, 0 partly")
        from tests.test_cricket_line_live import SHOTS
        if SHOTS:
            card.screenshot(path=SHOTS + "/9_for_jeremy_what_worked_before.png")
        card.get_by_role("button", name="Use: Restarted the host program").click()
        assert card.get_by_role("textbox", name=f"What was tried about {item['subject']}", exact=True).input_value() == \
            "Restarted the host program"
        card.get_by_role("button", name="Worked").click()
        sync_api.expect(box.locator(".cr-note")).to_contain_text("Kept in Jeremy’s case memory as worked", timeout=20000)
        sync_api.expect(box.locator(f".cr-card[data-item='{item['id']}']")).to_contain_text("Done by josie", timeout=20000)

        # Found 2026-12-16: the two dialogs were height: fit-content (the browser's default for <dialog>), so on a short
        # screen they ran off the bottom and nothing in them could be scrolled to. Each must fit the window and scroll.
        page.keyboard.press("Escape")
        page.set_viewport_size({"width": 390, "height": 480})
        for opener, name in (("#memoryBtn", "Memory library"), ("#jeremyBtn", "Jeremy")):
            page.locator(opener).click()
            dialog = page.get_by_role("dialog", name=name)
            sync_api.expect(dialog).to_be_visible()
            sync_api.expect(dialog.locator(".cr-card").first).to_be_visible(timeout=20000)
            fit = dialog.evaluate("d => { const r = d.getBoundingClientRect(), b = d.querySelector('.cr-body');"
                                  " return {bottom: r.bottom, high: innerHeight, over: b.scrollHeight - b.clientHeight}; }")
            assert fit["bottom"] <= fit["high"], (name, fit)
            assert fit["over"] > 0, (name, "needs a long list to prove scrolling", fit)
            last = dialog.locator(".cr-card").last
            last.scroll_into_view_if_needed(timeout=3000)
            assert last.bounding_box()["y"] + last.bounding_box()["height"] <= fit["high"], (name, last.bounding_box())
            page.keyboard.press("Escape")
        assert not errors, errors
        browser.close()
    done = [i for i in jeremy(base) if i["id"] == item["id"]][0]
    assert done["status"] == "done" and done["tried"][-1]["result"] == "green"
