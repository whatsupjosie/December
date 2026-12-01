"""The dog (static/world_pet.js) in two real browsers on the real host: Josie brings the Husky, gives it every command
she asked for (here, sit, stay, speak, fetch, treat, play dead), and a second player in the same picture sees the same
dog do the same things: sitting, playing dead, the bark with its face, the ball, "nom nom nom".

Josie, 2026-11-30: "it'll follow you around and program in some simple commands. Here, fetch, sit, stay, play dead ...
it barks with a happy face, or barks with a sad face, or barks with a confused face."
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from modules import auth as auth_module  # noqa: E402
from modules.auth import create_access_token  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "handoffs" / "dog_2026-12-01"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    data = tmp_path_factory.mktemp("two_player")
    port = _free_port()
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1", PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")
    log = open(data / "host.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
                            cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 90
        while time.time() < deadline:
            if proc.poll() is not None:
                log.flush()
                raise AssertionError("PubCast host exited during startup:\n" + (data / "host.log").read_text(encoding="utf-8")[-3000:])
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            time.sleep(0.2)
        else:
            raise AssertionError("PubCast host did not come up within 90 s")
        yield base, port, data
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(5)
        log.close()


def tok(user, role):
    return create_access_token({"sub": user, "role": role})


def api(base, method, path, who, role, **kw):
    return httpx.request(method, base + path, headers={"Authorization": "Bearer " + tok(who, role)}, timeout=15, **kw)


def tok(user, role):
    return create_access_token({"sub": user, "role": role})


def api(base, method, path, who, role, **kw):
    return httpx.request(method, base + path, headers={"Authorization": "Bearer " + tok(who, role)}, timeout=15, **kw)


def _page(browser, user, role, url):
    ctx = browser.new_context(viewport={"width": 1400, "height": 860})
    ctx.add_init_script("sessionStorage.setItem('pubcast_token', %s); sessionStorage.setItem('pubcast_user', JSON.stringify({username:%s,user_id:%s,role:%s})); try { localStorage.removeItem('pubcast.pet.v1'); } catch (e) {}"
                        % (json.dumps(tok(user, role)), json.dumps(user), json.dumps(user), json.dumps(role)))
    page = ctx.new_page()
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    page.goto(url)
    page.wait_for_function("document.documentElement.dataset.ready === '1' && window.PubCastWalk.S.doors && window.PubCastGLB", timeout=60000)
    return ctx, page


DOG = "(() => { const D = window.PubCastPet.state; return {on: D.on, act: D.act, mode: D.mode, mood: D.mood, words: D.words, task: D.task && D.task.phase, ball: D.ball && D.ball.state, pos: D.pos}; })()"
SEEN = "(() => { const p = window.PubCastWalk.S.peers.get('josie'); return p && p.pet ? p.pet : null; })()"


def test_josie_s_dog_does_every_command_and_the_other_player_sees_it(host):
    base, port, data = host
    SHOTS.mkdir(parents=True, exist_ok=True)
    assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner", json={"door": "_place", "user_id": "vee", "invited": True}).status_code == 200
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(args=["--no-sandbox"])
        except Exception as exc:
            pytest.skip(f"no Chromium available: {exc}")
        try:
            jctx, josie = _page(browser, "josie", "owner", base + "/walk?view=vortex_bar/main&avatar=walking-girl")
            josie.wait_for_function("window.PubCastGLB.has(window.PubCastWalk.S.char)", timeout=40000)
            vctx, vee = _page(browser, "vee", "guest", base + "/walk?view=vortex_bar/main")
            vee.evaluate("window.PubCastWalk.setView('vortex_bar', 'main', {force: true})")
            # the commands wait for a dog
            assert josie.locator("[data-pet-cmd=sit]").is_disabled()

            josie.click("#petBring")
            josie.wait_for_function("window.PubCastPet.state.on && window.PubCastGLB.has('pet:me')", timeout=40000)
            assert josie.evaluate("window.PubCastGLB.hasPose('pet:me', 'sit')") is True
            assert josie.evaluate("window.PubCastGLB.hasPose(window.PubCastWalk.S.char, 'sit')") is False   # a person has no dog sit
            dog = josie.evaluate(DOG)
            assert dog["mood"] == "happy" and dog["words"] == "Woof!"                                    # it says hello
            # Vee sees Josie's dog, in its own body, beside Josie
            vee.wait_for_function(f"(() => {{ const p = {SEEN}; return p && p.avatar === 'husky'; }})()", timeout=15000)
            vee.wait_for_function("window.PubCastGLB.has('pet:josie')", timeout=40000)

            # here: Josie walks across the bar and the dog follows her
            goal = josie.evaluate("window.PubCastWalk.snapToFloor(window.PubCastWalk.S.view, [820, 760])")
            sx, sy = josie.evaluate("(g) => window.PubCastWalk.toScreen(g)", goal)
            box = josie.locator("#c").bounding_box(); josie.mouse.click(box["x"] + sx, box["y"] + sy)
            josie.wait_for_function("(g) => Math.hypot(window.PubCastWalk.S.pos[0] - g[0], window.PubCastWalk.S.pos[1] - g[1]) < 8", arg=goal, timeout=30000)
            josie.wait_for_function("""(() => { const W = window.PubCastWalk, D = window.PubCastPet.state;
                const k = W.pxForInches(1, W.S.pos, W.zoneAt(W.S.view, W.S.pos));
                return !D.moving && Math.hypot(D.pos[0] - W.S.pos[0], D.pos[1] - W.S.pos[1]) / k < 70; })()""", timeout=20000)

            # sit: the pose built from its bones; Vee sees it sit
            josie.click("[data-pet-cmd=sit]")
            vee.wait_for_function(f"(() => {{ const p = {SEEN}; return p && p.act === 'sit'; }})()", timeout=10000)
            vee.wait_for_timeout(900)
            vee.screenshot(path=str(SHOTS / "1_vee_sees_the_dog_sit.png"))

            # speak: a bark with a happy face, seen by Vee too
            josie.click("[data-pet-cmd=speak]")
            vee.wait_for_function(f"(() => {{ const p = {SEEN}; return p && p.mood === 'happy' && p.words === 'Woof! Woof!'; }})()", timeout=10000)
            vee.screenshot(path=str(SHOTS / "2_speak_happy_bark.png"))

            # stay: it stands where it is, even when Josie walks off
            josie.click("[data-pet-cmd=stay]")
            held = josie.evaluate(DOG)["pos"]
            goal2 = josie.evaluate("window.PubCastWalk.snapToFloor(window.PubCastWalk.S.view, [420, 700])")
            sx, sy = josie.evaluate("(g) => window.PubCastWalk.toScreen(g)", goal2)
            josie.mouse.click(box["x"] + sx, box["y"] + sy); josie.wait_for_timeout(2500)
            assert josie.evaluate(DOG)["pos"] == held and josie.evaluate(DOG)["mode"] == "stay"

            # fetch: Josie throws (her own arm clip), a ball appears and flies, the dog runs for it and brings it back
            josie.click("[data-pet-cmd=fetch]")
            josie.wait_for_function("window.PubCastPet.state.ball && window.PubCastPet.state.ball.state === 'air'", timeout=5000)
            vee.wait_for_function(f"(() => {{ const p = {SEEN}; return p && p.ball && p.cue === 'throw'; }})()", timeout=10000)
            vee.screenshot(path=str(SHOTS / "3_the_ball_in_the_air.png"))
            josie.wait_for_function("window.PubCastPet.state.ball && window.PubCastPet.state.ball.state === 'mouth'", timeout=20000)
            josie.wait_for_function("!window.PubCastPet.state.task", timeout=20000)
            dog = josie.evaluate(DOG)
            assert dog["ball"] == "ground" and dog["mood"] == "happy"                                    # dropped at her feet, happy

            # treat: out of the pocket, the dog comes up, nom nom nom, then a happy bark
            josie.click("[data-pet-cmd=treat]")
            josie.wait_for_function("window.PubCastPet.state.act === 'eat'", timeout=15000)
            vee.wait_for_function(f"(() => {{ const p = {SEEN}; return p && p.act === 'eat' && p.words === 'nom nom nom'; }})()", timeout=10000)
            vee.wait_for_timeout(500)
            vee.screenshot(path=str(SHOTS / "4_nom_nom_nom.png"))
            josie.wait_for_function("!window.PubCastPet.state.task && window.PubCastPet.state.mood === 'happy'", timeout=15000)

            # play dead, then here: it gets up (Death backwards) and follows again
            josie.click("[data-pet-cmd=dead]")
            vee.wait_for_function(f"(() => {{ const p = {SEEN}; return p && p.act === 'dead'; }})()", timeout=10000)
            vee.wait_for_timeout(1300)
            vee.screenshot(path=str(SHOTS / "5_play_dead.png"))
            josie.click("[data-pet-cmd=speak]")
            assert josie.evaluate(DOG)["mood"] == "confused"                                            # busy playing dead: "Woof?"
            josie.click("[data-pet-cmd=come]")
            assert josie.evaluate(DOG)["act"] == "up"
            josie.wait_for_function("window.PubCastPet.state.act === 'follow' && window.PubCastPet.state.mode === 'follow'", timeout=5000)

            # the dog goes home: gone from both pages
            josie.click("#petBring")
            josie.wait_for_function("!window.PubCastPet.state.on && !window.PubCastGLB.has('pet:me')", timeout=5000)
            vee.wait_for_function(f"!{SEEN}", timeout=10000)
            assert josie.errors == [] and vee.errors == []
            for c in (jctx, vctx):
                c.close()
        finally:
            browser.close()
