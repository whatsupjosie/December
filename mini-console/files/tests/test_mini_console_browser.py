"""The On-set mini console, in a real browser against the real app.

The director switcher's rail already carries an "On-set Mini Console" link. Before this install the page behind it was not in
main-assembly, so the link led to a 404. These tests open the page as a signed-in owner and check what the page promises:

* the page is served, and it is what the switcher's rail link points at;
* its camera list is the switcher's own source list, and it says when it is connected;
* Preview then Cut puts the chosen camera on Program, through the switcher's own routes;
* the joystick, driven by the arrow keys, moves a virtual camera (the switcher's camera pose changes), and the
  Move-mode up and down buttons lift it;
* a source that cannot be steered (an NDI camera) leaves the joystick switched off instead of pretending.

Only the page and the existing switcher routes are involved. Where the console sits inside Pub World is a separate piece of
work and is not tested here.
"""
from __future__ import annotations

import httpx
import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from tests.test_control_page_end_to_end import host, pose, state  # noqa: E402,F401  (fixture: the real host)


@pytest.fixture()
def console(host):
    base, token = host
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(args=["--no-sandbox"])
        except Exception as exc:  # pragma: no cover - environment
            pytest.skip(f"no Chromium available: {exc}")
        ctx = browser.new_context(viewport={"width": 1100, "height": 1000})
        ctx.add_init_script(
            "sessionStorage.setItem('pubcast_token', %r);"
            "sessionStorage.setItem('pubcast_user', JSON.stringify({username:'control-owner',user_id:'control-owner',role:'owner'}));" % token)
        page = ctx.new_page()
        page.problems = []
        page.on("pageerror", lambda e: page.problems.append(str(e)))
        page.goto(base + "/static/mini_console.html")
        page.wait_for_function("document.querySelectorAll('#mini-camera option').length > 0", timeout=20000)
        page.base = base
        yield page
        ctx.close()
        browser.close()


def pick(page, camera_id):
    page.select_option("#mini-camera", camera_id)
    page.wait_for_function("id => document.getElementById('mini-camera').value === id", arg=camera_id)


def test_the_page_is_served_and_it_is_what_the_switcher_rail_links_to(host):
    base, _ = host
    page = httpx.get(base + "/static/mini_console.html", timeout=10)
    assert page.status_code == 200 and "On-set mini console" in page.text
    switcher = httpx.get(base + "/static/director_switcher.html", timeout=10)
    assert switcher.status_code == 200 and 'href="/static/mini_console.html"' in switcher.text
    for asset in ("/static/mini_console.js", "/static/control_room_assets/mini_console_reference.png",
                  "/static/camera_rig.js", "/static/studio25d_remote_feed.js", "/static/reach_auth.js"):
        assert httpx.get(base + asset, timeout=10).status_code == 200, asset


def test_the_camera_list_is_the_switchers_own_and_the_page_says_it_is_connected(console):
    wanted = [s["id"] for s in state(console.base)["sources"]]
    shown = console.evaluate("[...document.querySelectorAll('#mini-camera option')].map(o => o.value)")
    assert shown == wanted and len(wanted) >= 4
    console.wait_for_function("document.getElementById('mini-status').textContent === 'Switcher connected.'", timeout=10000)
    assert not console.problems


def test_preview_then_cut_puts_the_chosen_camera_on_program(console):
    before = state(console.base)
    target = next(s["id"] for s in before["sources"] if s["transport"] == "virtual" and s["id"] not in (before["program"], before["preview"]))
    pick(console, target)
    console.click("#mini-preview")
    console.wait_for_function("document.getElementById('mini-status').textContent === 'Preview selected.'")
    assert state(console.base)["preview"] == target
    console.click("#mini-cut")
    console.wait_for_function("document.getElementById('mini-status').textContent === 'Cut confirmed.'")
    assert state(console.base)["program"] == target
    assert not console.problems


def test_the_arrow_keys_move_a_virtual_camera_and_the_up_button_lifts_it(console):
    cam = "overhead"
    pick(console, cam)
    assert console.evaluate("!document.getElementById('mini-stick').disabled")
    before = pose(console.base, cam)
    console.focus("#mini-stick")
    console.keyboard.down("ArrowLeft")
    console.wait_for_timeout(700)
    console.keyboard.up("ArrowLeft")
    console.wait_for_function("document.getElementById('mini-status').textContent === 'Camera pose confirmed.'", timeout=10000)
    after = pose(console.base, cam)
    assert after["rotation"] != before["rotation"], (before, after)
    # Move mode: the joystick trucks, and the lift button raises the camera.
    console.select_option("#mini-mode", "truck")
    console.wait_for_function("!document.getElementById('mini-up').disabled")
    height = pose(console.base, cam)["position"][1]
    console.click("#mini-up")
    console.wait_for_function("document.getElementById('mini-status').textContent === 'Camera pose confirmed.'", timeout=10000)
    assert pose(console.base, cam)["position"][1] > height
    assert not console.problems


def test_an_ndi_source_leaves_the_joystick_switched_off(console):
    pick(console, "cam1_ndi")
    assert console.evaluate("document.getElementById('mini-stick').disabled")
    assert console.evaluate("document.getElementById('mini-up').disabled && document.getElementById('mini-down').disabled")
    assert console.evaluate("document.getElementById('mini-feed-status').textContent").startswith("Confidence preview unavailable")
