"""PubPartner's menus can actually be seen and clicked.

The top bar's notched shape is a CSS clip-path, which also hid every drop-down menu: they opened, but nothing showed
and nothing could be clicked (found 2026-10-28). An open menu is now shown outside the bar. This opens each of the
eight menus in the real page served by run_reach.py and checks that every item is the topmost thing at its own
centre, inside the window. It also checks that a click on an item runs it and that Escape puts the menu back.
Skips without Playwright/Chromium.
"""
from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
sync_api = pytest.importorskip("playwright.sync_api")
MENUS = ["file", "edit", "view", "media", "tools", "wardrobe", "memory", "settings"]


@pytest.fixture(scope="module")
def reach(tmp_path_factory):
    data = tmp_path_factory.mktemp("pp_menus")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if k not in ("PUBCAST_ENFORCE_AUTH", "PUBCAST_JWT_SECRET", "PUBCAST_DATA_DIR")}
    log = open(data / "reach.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "run_reach.py", "--port", str(port), "--data-dir", str(data), "--no-browser", "--no-legacy-2i"],
                            cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 120
        while time.time() < deadline:
            assert proc.poll() is None, "run_reach.py exited during startup"
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            time.sleep(0.25)
        pw = secrets.token_urlsafe(20)
        token = httpx.post(base + "/api/auth/setup", json={"username": "josie-check", "password": pw, "confirm_password": pw}, timeout=10).json()["access_token"]
        yield base, token
    finally:
        proc.terminate()
        try:
            proc.wait(20)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(5)
        log.close()


@pytest.mark.parametrize("width,height", [(1440, 1000), (1280, 800)])
def test_every_pubpartner_menu_item_is_visible_and_clickable(reach, width, height):
    base, token = reach
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(args=["--no-sandbox"])
        except Exception as exc:
            pytest.skip(f"no Chromium available: {exc}")
        try:
            ctx = browser.new_context(viewport={"width": width, "height": height})
            ctx.add_init_script("sessionStorage.setItem('pubcast_token', %r); sessionStorage.setItem('pubcast_user', JSON.stringify({username:'josie-check',user_id:'josie-check',role:'owner'}));" % token)
            page = ctx.new_page(); errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + "/pubpartner")
            page.wait_for_function("document.getElementById('authGate').hidden", timeout=30000)
            for m in MENUS:
                page.click(f"[data-menu={m}]")
                items = page.evaluate("""() => [...document.querySelectorAll('.menu-pop.floating [role=menuitem]')].map(b => {
                    const r = b.getBoundingClientRect(), e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
                    return {text: b.textContent, top: e === b || b.contains(e), inside: r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight, w: r.width};
                })""")
                assert items, f"{m} menu shows nothing"
                bad = [i["text"] for i in items if not (i["top"] and i["inside"] and i["w"] > 40)]
                assert bad == [], f"{m} menu items hidden or covered: {bad}"
                page.keyboard.press("Escape")
                assert page.evaluate(f"!document.querySelector('.menu-pop.floating') && !!document.querySelector('[data-menu={m}]').closest('.menu-root').querySelector('.menu-pop')")
            # a real click on an item runs it
            page.click("[data-menu=file]")
            page.click("[data-command=new-cartridge]")
            page.wait_for_selector("#cartridgeGate:not([hidden])")
            assert errors == []
        finally:
            browser.close()


def test_in_app_preflight_reports_the_running_listener(reach):
    base, token = reach
    with sync_api.sync_playwright() as p, p.chromium.launch(args=["--no-sandbox"]) as browser:
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.add_init_script("sessionStorage.setItem('pubcast_token', %r);" % token)
        page.goto(base + "/pubpartner")
        page.wait_for_function("document.getElementById('authGate').hidden")
        page.click("[data-menu=tools]")
        with page.expect_response(lambda response: response.url.endswith("/api/pubpartner/preflight")) as report:
            page.click("[data-command=preflight]")
        assert report.value.ok
        payload = report.value.json()
        assert payload["port"] == int(base.rsplit(":", 1)[1])
        checks = {row["name"]: row for row in payload["checks"]}
        assert checks["http_listener"]["ok"] is True
        assert "port_available" not in checks
        page.get_by_text("Preflight OK.", exact=True).wait_for()


def test_calibration_answer_and_explicit_approval(reach):
    base, token = reach
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.add_init_script("sessionStorage.setItem('pubcast_token', %r); sessionStorage.setItem('pubcast_user', JSON.stringify({username:'josie-check',user_id:'josie-check',role:'owner'}));" % token)
        page.goto(base + "/pubpartner")
        page.click("[data-menu=memory]")
        page.click("#openCalibrationMenu")
        page.click("#calibrationStart")
        # start() shows the interview, then loads the archived moments, and only then draws the first question, which
        # clears the answer box. Typing before that point is wiped and the click on Save answer sends nothing. This
        # test passed only when an earlier test in the file had already warmed the host. (Found 2026-11-29.)
        page.wait_for_function("document.getElementById('calibrationProgress').textContent.startsWith('Main question 1')")
        page.fill("#calibrationAnswer", "Please ask about the particular moment.")
        page.click("#calibrationSubmit")
        page.get_by_text("What would doing that well look like in the moment?", exact=True).wait_for()
        page.fill("#calibrationAnswer", "That’s all.")
        page.click("#calibrationSubmit")
        page.wait_for_selector("#calibrationContinuation")
        page.fill("#calibrationLesson", "Ask about the particular moment.")
        with page.expect_response(lambda r: r.url.endswith("/approve")) as approved:
            page.click("#calibrationApplyLesson")
        result = approved.value.json()
        assert result["approved"] and ":question:" in result["evidence_ref"]
        browser.close()


def test_calibration_keeps_what_was_typed_while_the_moments_load(reach):
    """Found 2026-11-29: the first question was drawn only after the archived moments had loaded, and drawing it
    clears the answer box, so anything typed while that request was in flight was lost. The request is held back
    here for two seconds and the person types straight away."""
    base, token = reach
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.add_init_script("sessionStorage.setItem('pubcast_token', %r); sessionStorage.setItem('pubcast_user', JSON.stringify({username:'josie-check',user_id:'josie-check',role:'owner'}));" % token)
        # Hold the moments request back inside the page (a Playwright route handler would block the test itself).
        page.add_init_script("""(() => { const real = window.fetch; window.fetch = function (input, init) {
            const url = String(input && input.url || input);
            if (url.includes('/calibration/moments')) return new Promise(r => setTimeout(r, 2000)).then(() => real.call(this, input, init));
            return real.call(this, input, init); }; })();""")
        page.goto(base + "/pubpartner")
        page.click("[data-menu=memory]")
        page.click("#openCalibrationMenu")
        page.click("#calibrationStart")
        page.wait_for_selector("#calibrationAnswer:visible")
        page.fill("#calibrationAnswer", "Typed before the moments came back.")
        page.wait_for_function("document.getElementById('calibrationMoment').options.length >= 1 && !document.getElementById('calibrationAnswer').disabled")
        page.wait_for_timeout(2500)
        assert page.input_value("#calibrationAnswer") == "Typed before the moments came back."
        browser.close()


def test_workspace_import_restores_appearance_and_rejects_partial_layout(reach):
    base, token = reach
    with sync_api.sync_playwright() as playwright, playwright.chromium.launch(
        executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"),
        chromium_sandbox=True,
    ) as browser:
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.add_init_script("sessionStorage.setItem('pubcast_token', %r);" % token)
        page.goto(base + "/pubpartner")
        page.wait_for_function("document.getElementById('authGate').hidden")

        command = page.locator('[data-command="export-layout"]')
        command.locator("xpath=ancestor::*[contains(@class, 'menu-root')]").locator("[data-menu]").click()
        with page.expect_download() as download:
            command.click()
        layout = json.loads(download.value.path().read_text(encoding="utf-8"))
        layout.update(theme="violet", motion="reduced")

        def import_layout(payload):
            page.locator("#layoutImport").set_input_files({
                "name": "workspace.json",
                "mimeType": "application/json",
                "buffer": json.dumps(payload).encode("utf-8"),
            })

        import_layout(layout)
        page.get_by_text("Workspace imported.", exact=True).wait_for()
        page.reload()
        page.wait_for_function("document.getElementById('authGate').hidden")
        assert page.locator("html").get_attribute("data-theme") == "violet"
        assert page.locator("html").get_attribute("data-motion") == "reduced"

        panel = layout["panels"][0]
        tray = page.locator(f'.panel[data-panel="{panel["id"]}"]')
        previous_left = tray.evaluate("(element) => element.style.left")
        saved_layout = page.evaluate("localStorage.getItem('pubpartner.workspace.v1')")
        import_layout({**layout, "panels": [{**panel, "x": 0.62}, None]})
        page.get_by_text("Layout import failed: Invalid tray entry.", exact=True).wait_for()
        assert tray.evaluate("(element) => element.style.left") == previous_left
        assert page.evaluate("localStorage.getItem('pubpartner.workspace.v1')") == saved_layout
