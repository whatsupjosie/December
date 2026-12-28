"""Real signed Cricket requests across host and vessel reopens."""
from tests.test_two_player_world import api, running_host
from tests.test_jeremy_protocols_live import tries
from tests.test_jeremy_supporting_browser import launch, sign_in

QUESTION = "How long does a day ban last?"


def panel(browser, base, user):
    context = browser.new_context()
    sign_in(context, user, "guest")
    page = context.new_page()
    page.goto(base + "/walk")
    page.locator("#cricketBtn").click(timeout=20000)
    return page


def ask(page):
    page.locator("#cricketPanel button[data-kind=jeremy]").click()
    page.locator("#cricketWords").fill(QUESTION)
    with page.expect_response(lambda r: r.url.endswith("/reports") and r.request.method == "POST") as sent:
        page.locator("#cricketSend").click()
    assert sent.value.ok, sent.value.text()
    return sent.value.json()


def test_protocol_followup_and_private_learning_across_restarts(tmp_path):
    from playwright.sync_api import sync_playwright, expect
    with sync_playwright() as p:
        browser = launch(p)
        with running_host(tmp_path) as (base, _, data):
            for guest in ("ana", "tia"):
                assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                           json={"door": "_place", "user_id": guest, "invited": True}).is_success
            page = panel(browser, base, "ana")
            first = ask(page)
            assert first["rule"] == "day_ban"
            rid = first["report"]["id"]
            expect(page.locator("#cricketMine")).to_contain_text("24 hours")
            page.context.close()
        with running_host(tmp_path) as (base, _, data):
            page = panel(browser, base, "ana")
            card = page.locator("#cricketMine .cr-card").filter(has_text=QUESTION)
            card.locator("textarea").fill("That didn't help. I still need someone.")
            with page.expect_response(lambda r: r.url.endswith(f"/{rid}/messages")) as replied:
                card.locator(".cr-reply").click()
            assert replied.value.ok, replied.value.text()
            assert tries(data, rid)[0][1] == "red"
            items = api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]
            assert len([i for i in items if i["report_id"] == rid]) == 1
            page.context.close()
        with running_host(tmp_path) as (base, _, data):
            again = ask(panel(browser, base, "ana"))
            assert not again["rule"] and again["routed"] == "jeremy"
            other = panel(browser, base, "tia")
            visible = api(base, "GET", "/api/cricket", "tia", "guest").json()
            assert all(r["id"] != rid for r in visible["mine"] + visible["desk"])
            assert api(base, "POST", f"/api/cricket/reports/{rid}/messages", "tia", "guest",
                       json={"text": "unrelated"}).status_code in (403, 404)
            assert ask(other)["rule"] == "day_ban"
            expect(other.locator("#cricketMine")).to_contain_text("24 hours")
        browser.close()
