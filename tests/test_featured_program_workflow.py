"""Exercise the real standalone launchers and signed-in Foresight Counter."""

import secrets
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import contextmanager

import httpx
import pytest

from tests.test_data_checkpoint_host_recovery import Host, ROOT
from tests.test_pubpartner_on_its_own import _clean_env


def _port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def _standalone(script, data, log, *options):
    port = _port()
    base = f"http://127.0.0.1:{port}"
    env = {**_clean_env(), "PUBCAST_ENFORCE_AUTH": "0"}
    with log.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(
            [sys.executable, str(ROOT / script), "--data-dir", data.name, "--port", str(port),
             "--no-browser", *options], cwd=data.parent, env=env, stdout=output, stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 45
            with httpx.Client(base_url=base, timeout=1, trust_env=False) as client:
                while True:
                    try:
                        response = client.get("/api/auth/status")
                        if response.is_success:
                            assert response.json()['auth_enforced'] is True
                            break
                    except httpx.HTTPError:
                        pass
                    if process.poll() is not None or time.monotonic() >= deadline:
                        pytest.fail(log.read_text(encoding="utf-8")[-4000:])
                    time.sleep(.1)
            yield base
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(5)


def test_shared_account_from_external_blackbox_through_alex_and_counter(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    from modules.pubcast_presence import pubcast_running

    data = tmp_path / "work"
    username = "feature-owner"
    password = secrets.token_urlsafe(24)
    with playwright.sync_playwright() as runtime, runtime.chromium.launch() as browser:
        page = browser.new_page(viewport={"width": 1150, "height": 790})
        with _standalone("run_blackbox.py", data, tmp_path / "blackbox.log") as base:
            assert not pubcast_running(int(base.rsplit(":", 1)[1]))
            assert page.request.get(base + "/api/operator/blackbox/verify", headers={
                "X-Client-Id": username, "X-Dev-Role": "owner",
            }).status == 401
            page.goto(base)
            page.fill("#username", username)
            page.fill("#password", password)
            page.fill("#confirm", password)
            page.get_by_role("button", name="Create owner account").click()
            playwright.expect(page.locator("#team")).to_have_text("Signed in as " + username)
            page.get_by_role("button", name="Verify event chain").click()
            playwright.expect(page.get_by_role("status")).to_contain_text("Event chain verified")
            owner = page.evaluate("ReachAuth.verify()")
            assert owner['user_id'] != username
            page.get_by_role("button", name="Sign out").click()
            playwright.expect(page.get_by_role("button", name="Sign in")).to_be_visible()

        with _standalone("run_alex.py", data, tmp_path / "alex.log", "--pubcast-port", str(_port())) as base:
            page.goto(base + "/pubpartner?friend=alex")
            page.fill("#authUsername", username)
            page.fill("#authPassword", password)
            page.locator("#authSubmit").click()
            playwright.expect(page.locator("#authGate")).to_be_hidden()
            playwright.expect(page.locator("#friendId")).to_have_value("alex")
            assert page.evaluate("ReachAuth.getUser().user_id") == owner['user_id']
            page.reload()
            playwright.expect(page.locator("#accountName")).to_have_text(username)
            assert page.evaluate("ReachAuth.getUser().user_id") == owner['user_id']
            assert page.evaluate("fetch('/api/alex/state').then(r => r.ok)")
            # Change the synthetic account's grant while keeping the signed
            # token already issued to the browser.
            with sqlite3.connect(data / "users.db") as db:
                db.execute("UPDATE users SET role='guest' WHERE username=?", (username,))
            try:
                assert page.evaluate("fetch('/api/alex/state').then(r => r.status)") == 403
            finally:
                with sqlite3.connect(data / "users.db") as db:
                    db.execute("UPDATE users SET role='owner' WHERE username=?", (username,))
            page.locator("#message").evaluate("node => node.value = 'standalone private draft'")
            page.locator("#notesList").evaluate("node => node.textContent = 'standalone private notes'")
            page.locator("#accountButton").click()
            playwright.expect(page.locator("#authGate")).to_be_visible()
            assert page.locator("#message").input_value() == ''
            playwright.expect(page.locator("#notesList")).not_to_contain_text("standalone private notes")

        host = Host(data, tmp_path / "pubcast.log")
        host.start()
        try:
            inside = subprocess.run(
                [sys.executable, "run_alex.py", "--no-browser", "--pubcast-port", str(host.port),
                 "--data-dir", str(data)], cwd=ROOT, env=_clean_env(), capture_output=True, text=True, timeout=12,
            )
            assert inside.returncode == 0, inside.stderr
            assert f"{host.base}/pubpartner?friend=alex" in inside.stdout
            second_witness = subprocess.run(
                [sys.executable, "run_blackbox.py", "--no-browser", "--port", str(_port()),
                 "--data-dir", str(data)], cwd=ROOT, env=_clean_env(), capture_output=True, text=True, timeout=12,
            )
            assert second_witness.returncode != 0 and "DataFolderBusyError" in second_witness.stderr
            page.goto(host.base + "/login?next=/foresight-counter?fresh")
            page.fill("#loginUser", username)
            page.fill("#loginPass", password)
            page.click("#loginBtn")
            page.wait_for_function("document.documentElement.dataset.foresightCounter === 'ready'")
            assert page.evaluate("ReachAuth.verify()")['user_id'] == owner['user_id']
            assert page.evaluate("fetch('/api/operator/blackbox/verify').then(r => r.json()).then(d => d.ok)")
            assert page.request.get(host.base + "/static/blackbox_operator.html").status == 404

            tip = page.evaluate("__counter.debug.blades()[0].tip")
            page.mouse.click(tip[0] - 10, tip[1])
            page.get_by_role("button", name="Alex", exact=True).click()
            page.wait_for_function("__counter.trays.some(tray => !tray.hidden && !tray.admitting && tray.stack.some(content => content.type === 'alex'))")
            alex = page.frame_locator('iframe[src="/pubpartner?friend=alex"]')
            playwright.expect(alex.locator("#friendId")).to_have_value("alex")
            playwright.expect(alex.locator("#accountName")).to_have_text(username)
            playwright.expect(alex.locator("#authGate")).to_be_hidden()
            assert alex.locator("body").evaluate("() => ReachAuth.getUser().user_id") == owner['user_id']
            assert page.evaluate("ReachAuth.getUser().user_id") == owner['user_id']
            alex.locator("#message").evaluate("node => node.value = 'Counter private draft'")
            alex.locator("#notesList").evaluate("node => node.textContent = 'Counter private notes'")
            page.get_by_role("button", name="View", exact=True).click()
            page.get_by_role("menuitem", name="Full screen", exact=False).click()
            playwright.expect(page.locator(".fc-screen.fc-full")).to_be_visible()
            alex.locator("#accountButton").click()
            page.wait_for_url("**/login?next=*")
            assert page.evaluate("new URLSearchParams(location.search).get('next')") == '/foresight-counter?fresh'
            page.fill("#loginUser", username)
            page.fill("#loginPass", password)
            page.click("#loginBtn")
            page.wait_for_function("document.documentElement.dataset.foresightCounter === 'ready'")
            assert page.frame_locator('iframe[src="/pubpartner?friend=alex"]').locator("body").count() == 0
            # This checks Wallet on a fresh counter, independent of the space
            # the large Alex tray occupies on this viewport.
            page.reload()
            page.wait_for_function("document.documentElement.dataset.foresightCounter === 'ready'")
            tip = page.evaluate("__counter.debug.blades()[0].tip")
            page.mouse.click(tip[0] - 10, tip[1])
            page.get_by_role("button", name="Iteration Wallet", exact=True).click()
            wallet = page.get_by_role("link", name="Open Wallet in its own tab")
            playwright.expect(wallet).to_have_attribute("href", "http://localhost:7432/")
            playwright.expect(wallet).to_have_attribute("rel", "noopener noreferrer")
            assert page.locator('iframe[src^="http://localhost:7432"]').count() == 0
        finally:
            host.stop()
