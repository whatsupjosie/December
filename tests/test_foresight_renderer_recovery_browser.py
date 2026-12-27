"""Real-host recovery when GL fails after allocating its canvas context.

Only shader compilation is deliberately failed. Canvas 2D drawing, application
startup, tray physics and pointer events run through the real application.
"""

import secrets

import httpx
import pytest

from tests.test_data_checkpoint_host_recovery import Host


def test_failed_gl_context_recovers_with_canvas_input_still_connected(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    data = tmp_path / "data"
    data.mkdir()
    host = Host(data, tmp_path / "host.log")
    host.start()
    try:
        password = secrets.token_urlsafe(24) + "Aa9!"
        with httpx.Client(base_url=host.base, trust_env=False) as client:
            setup = client.post("/api/auth/setup", json={
                "username": "graphics-owner", "password": password,
                "confirm_password": password,
            })
            assert setup.is_success, setup.text
        with playwright.sync_playwright() as runtime, runtime.chromium.launch(
            chromium_sandbox=True,
            args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
        ) as browser:
            page = browser.new_page(viewport={"width": 1050, "height": 720})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.add_init_script("""
                window.FORESIGHT_CONFIG={counterRenderer:'webgl'};
                WebGL2RenderingContext.prototype.compileShader=function(){
                    window.failedGraphicsCanvas=this.canvas;
                    throw new Error('Deliberate shader compile failure after context allocation');
                };
            """)
            page.goto(host.base + "/login?next=/foresight-counter?fresh")
            page.fill("#loginUser", "graphics-owner")
            page.fill("#loginPass", password)
            page.click("#loginBtn")
            page.wait_for_url("**/foresight-counter?fresh")
            page.wait_for_function("document.documentElement.dataset.foresightCounter==='ready'")
            playwright.expect(page.get_by_role("status", name="Graphics compatibility mode")).to_be_visible()
            assert page.evaluate("""() => (
                __counter.gl instanceof ForesightCanvas2D &&
                __counter.gl.canvas===document.getElementById('gl') &&
                window.failedGraphicsCanvas!==__counter.gl.canvas &&
                !window.failedGraphicsCanvas.isConnected
            )""")

            # The New blade is drawn on the real replacement canvas. A mouse
            # click must reach its original counter listener and open the picker.
            tip = page.evaluate("__counter.debug.blades()[0].tip")
            page.mouse.click(tip[0] - 10, tip[1])
            playwright.expect(page.get_by_text("Open in a new tray", exact=True)).to_be_visible()
            page.get_by_role("button", name="Blank tray", exact=False).click()
            page.wait_for_function("__counter.trays.length===1 && !__counter.trays[0].hidden")
            assert page.evaluate("__counter.trays[0].stack[0].type") == "blank"
            page.screenshot(path=str(tmp_path / "recovered-canvas-input.png"))
            assert not errors, errors
    finally:
        host.stop()
