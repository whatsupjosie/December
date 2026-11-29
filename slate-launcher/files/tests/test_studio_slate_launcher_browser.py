"""The production-slate launcher button in a real browser against the real app.

The studio slate adds a floating "Production slate" button to studio pages. Two rules, both from the owner's picks
on the slate (Nov 26): the button is for crew and the people the slate itself names, not for every signed-in
account; and it is not laid over the sign-in page or the member profile/onboarding page, where on a phone its
fixed corner sits on the page's own fixed action bar.

* crew and the owner see the button on a studio page;
* a plain viewer and a guest do not;
* on the sign-in page (signed out, which is the only way it is seen) and on the profile page the overlay is not
  added at all, even at phone width.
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

sync_api = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]

from modules import auth as auth_module  # noqa: E402


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    data = tmp_path_factory.mktemp("slate_launcher_browser")
    port = _free_port()
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PYTHONUNBUFFERED="1", PUBCAST_JWT_SECRET=auth_module._SECRET_KEY)
    env.pop("PUBCAST_ENFORCE_AUTH", None)
    log = open(data / "host.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
                            cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 90
        while time.time() < deadline:
            if proc.poll() is not None:
                log.flush()
                raise AssertionError("host exited:\n" + (data / "host.log").read_text(encoding="utf-8")[-3000:])
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            time.sleep(0.2)
        else:
            raise AssertionError("host did not come up")
        password = secrets.token_urlsafe(20)
        owner = httpx.post(base + "/api/auth/setup", json={"username": "slate-owner", "password": password, "confirm_password": password}, timeout=10).json()
        yield base, owner["access_token"]
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(5)
        log.close()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(args=["--no-sandbox"])
        except Exception as exc:
            pytest.skip(f"no Chromium available: {exc}")
        yield b
        b.close()


def _look(browser, base, token, user, role, path, width=1280, height=900):
    ctx = browser.new_context(viewport={"width": width, "height": height})
    if token is not None:                    # no token: a signed-out visitor, who is what the sign-in page is for
        ctx.add_init_script("sessionStorage.setItem('pubcast_token', %s); sessionStorage.setItem('pubcast_user', %s);"
                            % (json.dumps(token), json.dumps(json.dumps({"username": user, "user_id": user, "role": role}))))
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(base + path)
        page.wait_for_timeout(2500)          # the overlay asks the host for its answer once the page has loaded
        return page.evaluate("""() => {
            const b = document.getElementById('pubcast-slate-open');
            const box = b && !b.hidden ? b.getBoundingClientRect() : null;
            return {
                overlayScript: !!document.querySelector('script[src*="studio_slate"]'),
                button: !!b,
                shown: !!(box && box.width > 0 && box.height > 0),
            };
        }"""), errors
    finally:
        ctx.close()


def _token(user, role):
    return auth_module.create_access_token({"sub": user, "role": role})


@pytest.mark.parametrize("user,role", [("slate-owner", "owner"), ("floor-crew", "crew"), ("floor-mod", "mod")])
def test_crew_and_the_owner_see_the_launcher_on_a_studio_page(host, browser, user, role):
    base, owner_token = host
    token = owner_token if role == "owner" else _token(user, role)
    seen, errors = _look(browser, base, token, user, role, "/control")
    assert seen["overlayScript"] and seen["button"] and seen["shown"], (role, seen)
    assert errors == [], errors


@pytest.mark.parametrize("user,role", [("just-a-viewer", "viewer"), ("a-guest", "guest"), ("a-friend", "friend")])
def test_a_plain_viewer_guest_or_friend_does_not_see_the_launcher(host, browser, user, role):
    base, _ = host
    seen, errors = _look(browser, base, _token(user, role), user, role, "/control")
    assert not seen["shown"], (role, seen)
    assert errors == [], errors


@pytest.mark.parametrize("path", ["/static/human_profile.html", "/static/human_profile.html?onboarding=1"])
def test_the_overlay_is_not_added_to_the_profile_page_even_on_a_phone(host, browser, path):
    base, owner_token = host
    seen, errors = _look(browser, base, owner_token, "slate-owner", "owner", path, width=390, height=844)
    assert not seen["overlayScript"] and not seen["button"], (path, seen)
    assert errors == [], errors


@pytest.mark.parametrize("path", ["/login", "/static/login.html", "/static/human_profile.html"])
def test_the_host_does_not_add_the_overlay_script_to_sign_in_or_profile_pages(host, path):
    # What the exemption controls is whether the host injects the slate script, so this asks the host directly.
    # (Over a browser the signed-out sign-in page keeps navigating, which makes a page check race.)
    base, _ = host
    reply = httpx.get(base + path, headers={"accept": "text/html"}, follow_redirects=False, timeout=10)
    assert reply.status_code == 200, (path, reply.status_code)
    assert "text/html" in reply.headers.get("content-type", ""), reply.headers
    assert "studio_slate" not in reply.text, path


def test_the_host_still_adds_the_overlay_script_to_a_studio_page(host):
    base, _ = host
    reply = httpx.get(base + "/control", headers={"accept": "text/html"}, follow_redirects=False, timeout=10)
    assert reply.status_code == 200 and "/static/studio_slate.js" in reply.text
