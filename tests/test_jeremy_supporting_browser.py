"""Jeremy's owner controls through real Chromium, uvicorn, signed roles and SQLite.

Set PUBCAST_TEST_CHROMIUM_EXECUTABLE for an installed Chromium. No host endpoints
or browser responses are mocked. Narrow viewports are not physical-phone tests.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from tests.test_cricket_line_live import sign_in
from tests.test_two_player_world import api, host  # noqa: F401


def launch(playwright):
    kwargs = {"chromium_sandbox": True, "args": ["--disable-dev-shm-usage"]}
    executable = os.environ.get("PUBCAST_TEST_CHROMIUM_EXECUTABLE")
    if executable:
        kwargs["executable_path"] = executable
    try:
        return playwright.chromium.launch(**kwargs)
    except Exception as exc:
        if executable:
            raise
        pytest.skip(f"Chromium unavailable: {exc}")


@pytest.mark.parametrize("refresh_first", [False, True])
def test_retry_after_lost_browser_response_uses_the_same_attempt_receipt(host, refresh_first):
    from modules.jeremy_queue import JeremyIntake

    sync_api = pytest.importorskip("playwright.sync_api")
    expect = sync_api.expect
    base, _, data = host
    subject = "Synthetic browser retry " + ("after refresh" if refresh_first else "immediate")
    item = JeremyIntake(data / "crickets" / "jeremy_intake.db").raise_item(
        "e_pete", subject, "important", "Fixture")
    route_path = f"/api/cricket/jeremy/{item['id']}/tried"
    requests = []

    def lose_first_response(route):
        requests.append(route.request.post_data_json)
        if len(requests) == 1:
            server_response = route.fetch()
            assert server_response.status == 200, server_response.text()
            route.abort("failed")
        else:
            route.continue_()

    with sync_api.sync_playwright() as playwright:
        browser = launch(playwright)
        try:
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            sign_in(context, "browser-retry-owner", "owner")
            page = context.new_page()
            page.route(f"**{route_path}", lose_first_response)
            page.goto(base + "/host-line")
            page.locator("#jeremyBtn").click(timeout=20000)
            cases = page.locator("#cricketJeremy")
            expect(cases).to_have_js_property("open", True)
            card = cases.locator(f".cr-card[data-item='{item['id']}']")
            card.get_by_label("What was tried about " + subject).fill("Inspect the relay")
            button = card.get_by_role("button", name="Didn’t work", exact=True)
            button.click()
            expect(cases.locator(".cr-note")).to_contain_text("Delivery unconfirmed")
            if refresh_first:
                page.evaluate("() => window.PubCastCricket.refresh()")
                expect(card).to_contain_text("Tried 1")
                expect(card.get_by_label("What was tried about " + subject)).to_have_value("Inspect the relay")
            with page.expect_response(lambda response: response.url.endswith(route_path)) as replay:
                button.click()
            assert replay.value.status == 200, replay.value.text()
            expect(cases.locator(".cr-note")).to_contain_text("Kept open")
            assert len(requests) == 2 and requests[0] == requests[1]
            assert requests[0]["operation_id"] and requests[0]["revision"] == 1
            state = api(base, "GET", "/api/cricket/jeremy", "browser-retry-owner", "owner").json()
            observed = next(row for row in state["items"] if row["id"] == item["id"])
            assert len(observed["tried"]) == 1
            assert observed["tried"][0]["result"] == "red"
        finally:
            browser.close()


def test_owner_context_protocol_history_conflict_and_keyboard(host):
    sync_api = pytest.importorskip("playwright.sync_api")
    expect = sync_api.expect
    base, _port, _data = host
    topic = "browser_protocol"
    first = "  Café rule.\n\nKeep its qualification.\t  "
    second = "Additional permission must be explicit."
    draft = "The owner's unchanged draft.\nKeep both lines."
    errors = []
    with sync_api.sync_playwright() as p:
        browser = launch(p)
        try:
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            sign_in(context, "browser-owner", "owner")
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base + "/host-line")
            page.locator("#jeremyBtn").click(timeout=20000)
            panel = page.locator("#jeremyPanel")
            expect(panel).to_be_visible()
            page.locator("#jeremyOperatingContext > summary").click()
            observation = page.locator("#jeremyOperatingContext > .cr-list")
            expect(observation).to_contain_text("output verified not checked")
            expect(observation).to_contain_text("does not authorize actions")

            page.locator("#jeremyProtocols > summary").click()
            form = page.get_by_role("form", name="Revise a protocol")
            form.get_by_label("Topic (required)", exact=True).fill(topic)
            form.get_by_role("button", name="Read current protocol").click()
            current = page.locator("#jeremyProtocolCurrent")
            expect(current).to_contain_text("Revision 0")
            operation = form.get_by_label("Change (required)", exact=True)
            words = form.get_by_label("Exact text or revision note (required)", exact=True)
            targets = form.get_by_label("Entry IDs, separated by commas", exact=True)
            save = form.get_by_role("button", name="Save protocol revision")
            note = page.locator("#jeremyProtocols > .cr-note")
            def submit_revision():
                with page.expect_response(lambda response: response.request.method == "POST"
                                          and response.url.endswith("/api/jeremy/protocols")) as sent:
                    save.click()
                return sent.value

            operation.select_option("establish")
            words.fill(first)
            established = submit_revision()
            assert established.status == 200, established.text()
            expect(note).to_contain_text(f"revision {established.json()['view']['revision']}")
            response = api(base, "GET", "/api/jeremy/protocols", "browser-owner", "owner", params={"topic": topic})
            assert response.status_code == 200, response.text
            protocol = response.json()
            first_id = protocol["view"]["active_ids"][0]
            assert protocol["history"][0]["content"] == first

            operation.select_option("supplement")
            targets.fill(str(first_id))
            words.fill(second)
            supplemented = submit_revision()
            assert supplemented.status == 200, supplemented.text()
            expect(note).to_contain_text(f"revision {supplemented.json()['view']['revision']}")
            protocol = api(base, "GET", "/api/jeremy/protocols", "browser-owner", "owner", params={"topic": topic}).json()
            assert first in protocol["view"]["content"] and second in protocol["view"]["content"]

            # A second real owner request advances the revision while this form
            # remains open. The stale browser draft must survive a real HTTP409.
            concurrent = api(base, "POST", "/api/jeremy/protocols", "browser-owner", "owner", json={
                "topic": topic, "scope": "global", "operation": "archive", "target_ids": [],
                "content": "A separate reference.", "expected_revision": protocol["view"]["revision"]})
            assert concurrent.status_code == 200, concurrent.text
            concurrent_revision = concurrent.json()["view"]["revision"]
            operation.select_option("replace")
            targets.fill(",".join(map(str, protocol["view"]["active_ids"])))
            words.fill(draft)
            stale = submit_revision()
            assert stale.status == 409, stale.text()
            expect(note).to_contain_text("Not saved:")
            expect(note).to_contain_text("Your text is still here")
            expect(words).to_have_value(draft)
            assert api(base, "GET", "/api/jeremy/protocols", "browser-owner", "owner", params={"topic": topic}).json()["view"]["revision"] == concurrent_revision

            form.get_by_role("button", name="Read current protocol").click()
            expect(current).to_contain_text(f"Revision {concurrent_revision}")
            expect(words).to_have_value(draft)
            operation.select_option("archive")
            targets.fill("")
            archived = submit_revision()
            assert archived.status == 200, archived.text()
            expect(note).to_contain_text(f"revision {archived.json()['view']['revision']}")
            form.get_by_role("button", name="Read current protocol").click()
            expect(current.locator("details > summary")).to_have_text("Retained protocol history")
            current.locator("details > summary").click()
            expect(current).to_contain_text("owner:browser-owner")
            expect(current).to_contain_text(draft)
            protocol = api(base, "GET", "/api/jeremy/protocols", "browser-owner", "owner", params={"topic": topic}).json()
            assert [entry["content"] for entry in protocol["history"]] == [first, second, "A separate reference.", draft]
            assert first in protocol["view"]["content"] and second in protocol["view"]["content"]
            assert draft not in protocol["view"]["content"]  # references do not replace active clauses

            for width, height in ((375, 667), (320, 568)):
                page.set_viewport_size({"width": width, "height": height})
                box = panel.bounding_box()
                assert box and box["x"] >= 0 and box["x"] + box["width"] <= width + 1, box
                assert box["y"] >= 0 and box["y"] + box["height"] <= height + 1, box
                save.scroll_into_view_if_needed()
                assert form.evaluate("e => e.scrollWidth <= e.clientWidth + 1")
                for control in (operation, words, targets, save):
                    assert control.bounding_box()["height"] >= 48
            shots = os.environ.get("JEREMY_BROWSER_SHOTS")
            if shots:
                Path(shots).mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(Path(shots) / "jeremy_protocol_320.png"))
            words.focus()
            for _ in range(12):
                page.keyboard.press("Tab")
                focus = page.evaluate("""() => ({inside: !!document.activeElement.closest('#jeremyPanel'),
                    tag: document.activeElement.tagName, id: document.activeElement.id,
                    focused: document.hasFocus(), modal: document.querySelector('#jeremyPanel').matches(':modal')})""")
                # Native Chromium dialogs permit reaching browser chrome. A
                # minimal native-dialog reproduction has the same BODY / lost
                # document focus transition; no background page control may focus.
                assert focus["modal"], focus
                assert focus["inside"] or (focus["tag"] == "BODY" and not focus["focused"]), focus
                if not focus["inside"]:
                    page.keyboard.press("Tab")
                    assert page.evaluate("!!document.activeElement.closest('#jeremyPanel')")
            page.keyboard.press("Escape")
            expect(panel).not_to_be_visible()
            expect(page.locator("#jeremyBtn")).to_be_focused()
            assert not errors, errors
        finally:
            browser.close()


def test_guest_has_no_jeremy_controls(host):
    sync_api = pytest.importorskip("playwright.sync_api")
    base, _port, _data = host
    assert api(base, "POST", "/api/pubworld/doors/invite", "browser-owner", "owner", json={
        "door": "_place", "user_id": "browser-guest", "invited": True}).status_code == 200
    with sync_api.sync_playwright() as p:
        browser = launch(p)
        try:
            context = browser.new_context(viewport={"width": 375, "height": 667})
            sign_in(context, "browser-guest", "guest")
            page = context.new_page()
            page.goto(base + "/host-line")
            sync_api.expect(page.locator("#cricketBtn")).to_be_visible(timeout=20000)
            sync_api.expect(page.locator("#jeremyBtn")).to_be_hidden()
            sync_api.expect(page.locator("#jeremyProtocols")).to_be_hidden()
            for path in ("/api/jeremy/operating-context", "/api/jeremy/protocols"):
                assert api(base, "GET", path, "browser-guest", "guest").status_code == 403
        finally:
            browser.close()
