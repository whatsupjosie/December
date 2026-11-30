"""The on-set mini console inside Pub World (/walk), in a real browser against the real app.

Her words: "the mini console goes in pub world. So the director can operate from inside there if they need to."

* a moderator or the owner sees a "Mini console" button in the walker's top bar; crew, friends and viewers do not (the
  switcher's own routes ask for the moderator rank, so a button for anyone else would only lead to a refusal);
* pressing it opens the console in a panel over the walker, and the console page inside it lists the switcher's cameras;
* while it is open the walker does not take walking clicks, so steering the joystick does not also walk the avatar, and
  walking works again once it is closed;
* it closes with its Close button and with Esc, from the walker and from inside the console page, and closing unloads the
  console page so its polling stops;
* inside the panel the page does not offer a "Return to studio" link to the studio the person is already standing in.

Where the panel sits (bottom right, over the walker) is mine, not hers: she said where it goes, not how it looks there.
"""
from __future__ import annotations

import json

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from tests.test_studio_slate_launcher_browser import _token, browser, host  # noqa: E402,F401  (real host with a shared signing key)


def _open_walk(browser, base, token, user, role):
    ctx = browser.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script("sessionStorage.setItem('pubcast_token', %s); sessionStorage.setItem('pubcast_user', %s);"
                        % (json.dumps(token), json.dumps(json.dumps({"username": user, "user_id": user, "role": role}))))
    page = ctx.new_page()
    page.problems = []
    page.on("pageerror", lambda e: page.problems.append(str(e)))
    page.goto(base + "/walk")
    page.wait_for_function("!!window.PubCastMiniConsole && document.readyState === 'complete'", timeout=30000)
    page.wait_for_timeout(1500)
    page.ctx = ctx
    return page


@pytest.fixture()
def director(host, browser):
    base, owner_token = host
    page = _open_walk(browser, base, owner_token, "slate-owner", "owner")
    yield page
    page.ctx.close()


@pytest.mark.parametrize("user,role,sees", [("a-mod", "mod", True), ("the-owner", "owner", True),
                                            ("a-crew", "crew", False), ("a-friend", "friend", False), ("a-viewer", "viewer", False)])
def test_only_a_moderator_or_the_owner_is_offered_the_button(host, browser, user, role, sees):
    base, owner_token = host
    token = owner_token if role == "owner" else _token(user, role)
    page = _open_walk(browser, base, token, user, role)
    try:
        shown = page.evaluate("(() => { const b = document.getElementById('miniConsoleBtn'); "
                              "if (!b) return false; const r = b.getBoundingClientRect(); return r.width > 0 && r.height > 0; })()")
        assert shown is sees, (role, shown)
        assert page.problems == [], page.problems
    finally:
        page.ctx.close()


def test_the_button_opens_the_console_and_the_page_inside_lists_the_switchers_cameras(director):
    director.click("#miniConsoleBtn")
    director.wait_for_selector("#miniConsolePanel:not([hidden]) iframe")
    assert director.evaluate("window.PubCastMiniConsole.isOpen()")
    assert director.get_attribute("#miniConsoleBtn", "aria-expanded") == "true"
    frame = director.frame_locator("#miniConsolePanel iframe")
    frame.locator("#mini-camera option").first.wait_for(state="attached", timeout=20000)
    assert frame.locator("#mini-camera option").count() >= 4
    assert not director.evaluate("(() => { const a = document.querySelector('#miniConsolePanel iframe').contentDocument.querySelector('.mini-return'); "
                                 "return a && getComputedStyle(a).display !== 'none'; })()")
    assert director.problems == []


def test_while_the_console_is_open_the_walker_does_not_take_walking_clicks(director):
    box = director.locator("#c").bounding_box()

    def click_floor(fx, fy):
        # A different floor point each time: an avatar that has already arrived at a point clears its target at once,
        # which would look like a click that was ignored.
        director.evaluate("S.target = null")
        director.mouse.click(box["x"] + box["width"] * fx, box["y"] + box["height"] * fy)
        director.wait_for_timeout(60)
        return director.evaluate("S.target")

    assert click_floor(0.25, 0.75) is not None, "the walker should take a floor click before the console is opened"
    director.click("#miniConsoleBtn")
    director.wait_for_selector("#miniConsolePanel:not([hidden]) iframe")
    assert click_floor(0.40, 0.70) is None, "the walker took a walking click while the console was open"
    director.click("#miniConsolePanel .mc-close")
    assert click_floor(0.55, 0.80) is not None, "walking did not come back after the console was closed"


def test_it_closes_with_the_close_button_and_unloads_the_console_page(director):
    director.click("#miniConsoleBtn")
    director.wait_for_selector("#miniConsolePanel:not([hidden]) iframe")
    director.click("#miniConsolePanel .mc-close")
    director.wait_for_selector("#miniConsolePanel", state="hidden")
    assert director.evaluate("document.querySelector('#miniConsolePanel iframe')") is None
    assert not director.evaluate("window.PubCastMiniConsole.isOpen()")
    assert director.get_attribute("#miniConsoleBtn", "aria-expanded") == "false"
    assert director.evaluate("document.activeElement && document.activeElement.id") == "miniConsoleBtn"


def test_esc_closes_it_from_the_walker_and_from_inside_the_console_page(director):
    director.click("#miniConsoleBtn")
    director.wait_for_selector("#miniConsolePanel:not([hidden]) iframe")
    director.locator("#miniConsolePanel .mc-close").focus()
    director.keyboard.press("Escape")
    director.wait_for_selector("#miniConsolePanel", state="hidden")

    director.click("#miniConsoleBtn")
    director.wait_for_selector("#miniConsolePanel:not([hidden]) iframe")
    frame = director.frame_locator("#miniConsolePanel iframe")
    frame.locator("#mini-camera option").first.wait_for(state="attached", timeout=20000)
    frame.locator("#mini-camera").focus()
    director.keyboard.press("Escape")
    director.wait_for_function("!window.PubCastMiniConsole.isOpen()", timeout=5000)
    assert director.problems == []
