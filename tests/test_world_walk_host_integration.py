"""The walkable world (static/world_walk.html) inside the real PubCast host.

Boots the real ``main.app`` with uvicorn in a separate process against a disposable data directory, then checks:
the /walk routes; the Counter, legacy Foresight and launcher entries; and, in real Chromium, that the walker joins the
same PubWorld socket world.html uses, reports rooms by their live ids (and the host acknowledges them), moves the room
audio runtime with it, runs dressing-room hotspots through /pubworld/api/hotspot, and hops to and from the classic page.
No user data is touched. Browser checks skip when Playwright/Chromium is unavailable.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    data = tmp_path_factory.mktemp("walk_host_data")
    port = _free_port()
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PYTHONUNBUFFERED="1")
    env.pop("PUBCAST_ENFORCE_AUTH", None)
    log = open(data / "host.log", "w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 90
        while time.time() < deadline:
            if proc.poll() is not None:
                log.flush()
                raise AssertionError("PubCast host exited during startup:\n" + (data / "host.log").read_text(encoding="utf-8")[-4000:])
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            time.sleep(0.2)
        else:
            raise AssertionError("PubCast host did not come up within 90 s")
        yield base
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(5)
        log.close()


# ── HTTP: the host serves the walker and everything it loads ────────────────

@pytest.fixture(scope="module")
def owner(host):
    """The first-run owner account, created through the real setup route (pages need a Reach session)."""
    import secrets
    password = secrets.token_urlsafe(24)
    r = httpx.post(host + "/api/auth/setup", json={"username": "walk-owner", "password": password, "confirm_password": password}, timeout=10)
    assert r.status_code in (200, 201), r.text
    data = r.json()
    assert data.get("access_token")
    return data


@pytest.mark.parametrize("route", ["/walk", "/world-walk"])
def test_the_host_serves_the_walkable_world(host, route):
    r = httpx.get(host + route, timeout=10)
    assert r.status_code == 200
    page = r.text
    assert "<title>Bella Faux Pas Studio</title>" in page
    for script in ("/static/reach_auth.js", "/static/world_walk_glb.js", "/static/world_walk_live.js"):
        assert f'src="{script}"' in page, script
        assert httpx.get(host + script, timeout=10).status_code == 200, script
    # the room audio runtime is loaded by the live link once it knows the host is there
    assert httpx.get(host + "/static/program_audio_runtime.js", timeout=10).status_code == 200
    world = httpx.get(host + "/static/world/world.json", timeout=10)
    assert world.status_code == 200 and world.json()["rooms"]
    for f in ("build/three.module.js", "examples/jsm/loaders/GLTFLoader.js", "examples/jsm/utils/SkeletonUtils.js"):
        assert httpx.get(host + "/static/vendor/three-0.160.0/" + f, timeout=10).status_code == 200, f


def test_classic_dressing_hotspot_points_to_the_live_foundry(host, owner):
    headers = {"Authorization": "Bearer " + owner["access_token"]}
    response = httpx.post(host + "/pubworld/api/hotspot", headers=headers, timeout=10, json={
        "room": "dressing", "action": "avatar_foundry", "data": {},
    })
    response.raise_for_status()
    foundry = httpx.get(host + response.json()["result"]["foundry_url"], timeout=10)
    assert foundry.status_code == 200
    assert 'id="libraryList"' in foundry.text
    assert 'id="saveAvatarButton"' in foundry.text


@pytest.mark.parametrize("path", ["/api/pubworld/props/generate", "/api/voxel/generate"])
def test_voxel_routes_refuse_unknown_provider(host, owner, path):
    headers = {"Authorization": "Bearer " + owner["access_token"]}
    response = httpx.post(host + path, headers=headers, timeout=10, json={
        "prompt": "small arch", "provider": "locla", "scene_id": "provider-validation",
    })
    assert response.status_code == 400
    assert response.json()["detail"] == "Unknown voxel provider"


def test_counter_builds_and_draws_a_local_prop(host, signed_in):
    page = signed_in
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(host + "/") else route.abort())
    page.goto(host + "/foresight-counter?once&fresh&nosave")
    page.wait_for_function("!!window.__programs && !!window.__counter", timeout=30000)
    page.evaluate("window.__counter.openPicker(null)")
    with page.expect_event("framenavigated", predicate=lambda frame: "/static/pubworld_stage.html" in frame.url,
                           timeout=20000) as navigation:
        page.get_by_text("PubWorld Set", exact=True).first.evaluate("el => (el.closest('button,[role=button],li') || el).click()")
    frame = navigation.value
    frame.locator("#vox-prompt").fill("small arch")
    with page.expect_response(lambda response: response.url.endswith("/api/pubworld/props/generate")) as generation:
        frame.locator("#vox-prompt").press("Enter")
    assert generation.value.ok, generation.value.text()
    result = generation.value.json()
    assert result["provider"] == "pubworld_rules" and result["label"] == "arch" and result["count"] > 1
    frame.get_by_role("status").get_by_text(f"Built {result['count']} voxels locally", exact=False).wait_for(timeout=15000)
    assert frame.evaluate("_voxGroups.some(mesh => mesh.isInstancedMesh && scene.children.includes(mesh))")
    headers = {"Authorization": "Bearer " + page.evaluate("sessionStorage.getItem('pubcast_token')")}
    props = httpx.get(host + "/api/pubworld/props", headers=headers, timeout=10,
                      params={"scene_id": "pubworld_stage"}).json()["props"]
    assert result["prop"]["prop_id"] in {prop["prop_id"] for prop in props}
    assert page.problems == []


def test_the_walk_is_on_every_way_into_the_program():
    counter = (STATIC / "foresight_programs.js").read_text(encoding="utf-8")
    assert "{id: 'bella_faux_pas', title: 'Bella Faux Pas Studio', short: 'Studio', group: 'Programs', kind: 'page', url: '/walk'" in counter
    legacy = (STATIC / "foresight.html").read_text(encoding="utf-8")
    assert "{id:'bella_faux_pas',label:'Bella Faux Pas Studio',group:'Studio Rooms', kind:'iframe', url:'/walk'" in legacy
    assert '<a href="/walk" class="nav-pill">Bella Faux Pas</a>' in (STATIC / "launch.html").read_text(encoding="utf-8")
    classic = (STATIC / "world.html").read_text(encoding="utf-8")
    assert '<a id="walk-link" href="/walk"' in classic
    assert "a.href = '/walk?live=' + encodeURIComponent(e.detail.room)" in classic


def test_every_live_room_id_the_walker_reports_is_one_the_program_already_uses():
    """The walker reports rooms by live_id; those must be ids the classic page and the room audio runtime know."""
    import json, re
    world = json.loads((STATIC / "world" / "world.json").read_text(encoding="utf-8"))
    classic = (STATIC / "world.html").read_text(encoding="utf-8")
    classic_ids = set(re.findall(r"^  ([a-z_]+): \{$", classic[classic.index("const ROOMS = {"):classic.index("GAME STATE")], re.M))
    live = {r["live_id"] for r in world["rooms"] if r["live_id"]}
    assert live and live <= classic_ids | {"palace_theater"}, live - classic_ids
    # the dressing room is where the audio rule applies: its id must match the runtime's
    assert next(r for r in world["rooms"] if r["id"] == "dressing_room")["live_id"] == "dressing"


# ── Browser: the walker inside the real host ─────────────────────────────────

sync_api = pytest.importorskip("playwright.sync_api")

SPY = """
(() => {
  const Native = window.WebSocket;
  window.__wsSent = []; window.__wsGot = [];
  window.WebSocket = class extends Native {
    constructor(...a) {
      super(...a);
      this.addEventListener('message', e => { try { window.__wsGot.push(JSON.parse(e.data)); } catch (err) {} });
    }
    send(d) { try { window.__wsSent.push(JSON.parse(d)); } catch (err) {} return super.send(d); }
  };
})();
"""


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(args=["--no-sandbox"])
        except Exception as exc:  # no browser installed for this Playwright
            pytest.skip(f"no Chromium available: {exc}")
        yield b
        b.close()


@pytest.fixture()
def page(browser):
    pg = browser.new_page(viewport={"width": 1400, "height": 860})
    pg.problems = []
    pg.on("pageerror", lambda e: pg.problems.append(str(e)))
    pg.add_init_script(SPY)
    yield pg
    pg.close()


@pytest.fixture()
def signed_in(page, owner):
    """A page whose Reach session is the owner's, saved the way login.html saves it (ReachAuth.saveSession)."""
    import json
    session = json.dumps({"token": owner["access_token"], "user": owner.get("username") or "walk-owner", "role": owner.get("role") or "owner"})
    page.add_init_script(f"""
      (s => {{
        if (!sessionStorage.getItem('pubcast_token')) {{
          sessionStorage.setItem('pubcast_token', s.token);
          sessionStorage.setItem('pubcast_user', JSON.stringify({{username: s.user, user_id: s.user, role: s.role}}));
        }}
      }})({session});
    """)
    return page


def _open(page, url):
    page.goto(url)
    page.wait_for_function("document.documentElement.dataset.ready === '1' && !!window.PubCastLive", timeout=30000)


def _use_hotspot(page, hotspot_id, button):
    page.evaluate("(id) => { const W = window.PubCastWalk; W.showHotspotBubble(W.S.view.hotspots.find(h => h.id === id)); }", hotspot_id)
    page.get_by_role("button", name=button, exact=True).click()
    page.wait_for_function("() => { const b = document.getElementById('bubble'); return !b.hidden && !/Working/.test(b.textContent); }", timeout=15000)
    return page.evaluate("() => ({ title: document.querySelector('#bubble h3').textContent, body: (document.querySelector('#bubble p') || {}).textContent || '' })")


def test_the_walker_joins_the_pubworld_socket_and_the_host_acknowledges_its_rooms(host, signed_in):
    page = signed_in
    _open(page, host + "/walk?live=dressing")
    assert page.evaluate("window.PubCastWalk.S.room.id") == "dressing_room"
    page.wait_for_function("window.PubCastLive.state.online === true", timeout=15000)
    assert page.locator("#chipLive").inner_text().endswith("Connected")
    page.wait_for_function("window.__wsGot.some(m => m.type === 'room_ack' && m.room === 'dressing')", timeout=10000)
    # walking through a door is a room change the host hears about, under the id the rest of PubCast uses
    page.evaluate("window.PubCastWalk.goTo('green_room', 'dressing_room')")
    page.wait_for_function("window.__wsGot.some(m => m.type === 'room_ack' && m.room === 'greenroom')", timeout=10000)
    sent = page.evaluate("window.__wsSent.filter(m => m.type === 'room_change').map(m => [m.room, m.world_room])")
    assert ["greenroom", "green_room"] in sent
    assert page.problems == []


def test_the_room_audio_rule_follows_the_walker(host, signed_in):
    page = signed_in
    _open(page, host + "/walk?live=greenroom")
    page.wait_for_function("window.PubCastLive.state.online === true && !!window.PubcastProgramAudio", timeout=15000)
    page.wait_for_function("window.PubcastProgramAudio.room === 'greenroom'", timeout=10000)
    page.evaluate("window.PubCastWalk.goTo('dressing_room', 'green_room')")
    page.wait_for_function("window.PubcastProgramAudio.room === 'dressing'", timeout=10000)
    assert page.evaluate("window.PubcastProgramAudio.allowed()") is False                      # only director announcements
    assert page.evaluate("window.PubcastProgramAudio.allowed({directorAnnouncement: true})") is True
    # a close-up inside the dressing room is the same room: no new room change
    before = page.evaluate("window.__wsSent.filter(m => m.type === 'room_change').length")
    page.evaluate("window.PubCastWalk.setView('dressing_room', 'corkboard', {})")
    page.wait_for_function("window.PubCastWalk.S.view.id === 'corkboard'")
    assert page.evaluate("window.PubcastProgramAudio.room") == "dressing"
    assert page.evaluate("window.__wsSent.filter(m => m.type === 'room_change').length") == before + 1  # view update, same room
    assert page.evaluate("window.__wsSent.filter(m => m.type === 'room_change').pop().room") == "dressing"
    assert page.problems == []


def test_dressing_room_hotspots_run_on_the_host(host, signed_in):
    page = signed_in
    _open(page, host + "/walk?live=dressing")
    page.wait_for_function("window.PubCastLive.state.online === true", timeout=15000)
    typed = _use_hotspot(page, "typewriter", "Use it here")
    assert typed["title"] == "Typewriter" and "Script draft" in typed["body"]
    page.get_by_role("button", name="My scripts", exact=True).click()
    page.wait_for_function("document.querySelector('#bubble h3').textContent === 'Scripts'", timeout=15000)
    assert "Draft" in page.evaluate("document.querySelector('#bubble p').textContent")
    worn = _use_hotspot(page, "wardrobe", "Use")
    assert worn["title"] == "Wardrobe"
    page.get_by_role("button", name="Formal Suit", exact=True).click()
    page.wait_for_function("/Wearing: Formal Suit/.test(document.querySelector('#bubble p').textContent)", timeout=15000)
    # the message board opens its close-up, where the production notes are; it no longer shows two made-up messages
    page.evaluate("(id) => { const W = window.PubCastWalk; W.showHotspotBubble(W.S.view.hotspots.find(h => h.id === id)); }", "message-board")
    names = page.evaluate("[...document.querySelectorAll('#bubble button')].map(b => b.textContent)")
    assert "Open Message board" in names and "Use it here" not in names
    page.evaluate("window.PubCastWalk.hideBubble()")
    look = _use_hotspot(page, "makeup-station", "Use it here")
    assert look["title"] == "Hair and makeup" and "Natural" in look["body"]
    # the walker sends the same hotspot call world.html makes
    calls = page.evaluate("window.__wsSent.filter(m => m.type === 'hotspot').map(m => [m.action, m.room])")
    assert ["typewriter", "dressing"] in calls and ["wardrobe", "dressing"] in calls
    assert page.problems == []


def test_sitting_and_the_tv_in_the_green_room(host, signed_in):
    page = signed_in
    _open(page, host + "/walk?live=greenroom")
    page.wait_for_function("window.PubCastLive.state.online === true", timeout=15000)
    sat = _use_hotspot(page, "couch-sit-left", "Use")
    assert sat["title"] == "Take a seat" and "left curve" in sat["body"]
    tv = _use_hotspot(page, "tv", "Use")
    assert tv["title"] == "TV" and tv["body"].startswith("Channel: ")
    first = tv["body"]
    page.get_by_role("button", name="Flip channel", exact=True).click()
    page.wait_for_function("(b) => document.querySelector('#bubble p').textContent !== b", arg=first, timeout=15000)
    assert page.problems == []


def test_hotspots_the_host_has_no_action_for_stay_local(host, signed_in):
    page = signed_in
    _open(page, host + "/walk?live=controlroom")
    page.evaluate("() => { const W = window.PubCastWalk; W.showHotspotBubble(W.S.view.hotspots.find(h => h.id === 'director-console')); }")
    assert page.get_by_role("button", name="Use", exact=True).count() == 0
    assert "Not wired yet" in page.locator("#bubble p").inner_text()
    assert page.problems == []


def test_classic_pubworld_and_the_walker_hop_to_each_other_at_the_same_room(host, signed_in):
    page = signed_in
    page.goto(host + "/world?room=greenroom")
    page.wait_for_function("document.getElementById('walk-link').getAttribute('href') === '/walk?live=greenroom'", timeout=15000)
    page.click("#walk-link")
    page.wait_for_function("document.documentElement.dataset.ready === '1' && !!window.PubCastWalk", timeout=30000)
    assert page.evaluate("window.PubCastWalk.S.room.id") == "green_room"
    assert page.locator("#classicLink").get_attribute("href") == "/world?room=greenroom"
    assert page.problems == []


def test_without_the_host_behind_it_the_walker_says_so_and_keeps_walking(page, tmp_path):
    # the same page served by a plain file server: no socket, no hotspot API
    port = _free_port()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"], cwd=str(ROOT),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                httpx.get(f"http://127.0.0.1:{port}/static/world_walk.html", timeout=0.3); break
            except httpx.RequestError:
                time.sleep(0.1)
        _open(page, f"http://127.0.0.1:{port}/static/world_walk.html?live=dressing")
        page.wait_for_function("window.PubCastLive.state.host === false", timeout=10000)
        assert page.evaluate("window.PubCastLive.state.online") is False
        assert page.evaluate("!window.PubcastProgramAudio")                # no host: no room-audio polling
        assert page.locator("#chipLive").inner_text().endswith("Offline")
        got = _use_hotspot(page, "wardrobe", "Use")
        assert got["title"] == "Not connected" and "Walking still works" in got["body"]
        assert page.problems == []
    finally:
        srv.terminate(); srv.wait(5)


@pytest.fixture
def fresh_studio_progress(host, owner):
    # Earlier tests intentionally save the owner's room on the same host.
    # These default-entry tests require a fresh progress record; preserving
    # real resume behavior must not depend on test collection order.
    response = httpx.put(host + "/api/studio/progress", headers={"Authorization": "Bearer " + owner["access_token"]},
                         json={"progress": {}}, timeout=10)
    assert response.status_code == 200


def test_bella_faux_pas_studio_opens_from_the_foresight_counter_in_the_dressing_room(host, browser, owner, fresh_studio_progress):
    """The Counter is the program's front door: its menu opens the walker in a tray, live, under the same session.
    Uses a plain page (no WebSocket recorder: the Counter does not start under it)."""
    import json
    page = browser.new_page(viewport={"width": 1400, "height": 860})
    page.problems = []
    page.on("pageerror", lambda e: page.problems.append(str(e)))
    page.add_init_script("sessionStorage.setItem('pubcast_token', %s); sessionStorage.setItem('pubcast_user', JSON.stringify({username: 'walk-owner', user_id: 'walk-owner', role: 'owner'}));" % json.dumps(owner["access_token"]))
    # ?once: no continuous animation loop (software graphics here cannot keep up with it); fresh, nosave: a clean Counter
    page.goto(host + "/foresight-counter?once&fresh&nosave")
    try:
        page.wait_for_function("!!window.__programs && !!window.__counter", timeout=30000)
    except Exception:
        pytest.fail(f"the Counter did not start: now at {page.url}; page errors {page.problems}")
    # File > Open... is the Counter's way to open a program: its picker must offer the walker
    page.evaluate("window.__counter.openPicker(null)")
    entry = page.get_by_text("Bella Faux Pas Studio", exact=True)
    entry.first.wait_for(timeout=10000)
    assert entry.count() == 1
    with page.expect_event("framenavigated", predicate=lambda frame: frame.url.split("?", 1)[0] == host + "/walk",
                           timeout=20000) as navigation:
        entry.first.evaluate("el => (el.closest('button,[role=button],li') || el).click()")
    frame = navigation.value
    frame.wait_for_function("document.documentElement.dataset.ready === '1' && !!window.PubCastLive", timeout=30000)
    frame.wait_for_function("window.PubCastLive.state.online === true", timeout=15000)
    assert frame.evaluate("window.PubCastWalk.S.view.zones.length") > 0
    assert frame.evaluate("window.PubCastWalk.S.room.id") == "dressing_room"        # the studio starts in the dressing room
    assert frame.evaluate("window.PubCastLive.state.room") == "dressing"
    assert page.problems == []
    page.close()



def test_the_studio_starts_in_the_dressing_room_with_no_start_given(host, signed_in, fresh_studio_progress):
    page = signed_in
    _open(page, host + "/walk")
    assert page.evaluate("window.PubCastWalk.S.room.id") == "dressing_room"
    assert page.evaluate("window.PubCastWalk.S.world.start") == "dressing_room"
    page.wait_for_function("window.PubCastLive.state.online === true", timeout=15000)
    page.wait_for_function("window.__wsGot.some(m => m.type === 'room_ack' && m.room === 'dressing')", timeout=10000)
    assert page.problems == []


def test_dressing_room_foundry_door_opens_live_avatar_library(host, signed_in):
    page = signed_in
    _open(page, host + "/walk?live=dressing")
    point = page.evaluate("""() => {
      const {S} = window.PubCastWalk;
      const door = S.view.doors.find(d => d.to === 'avatar_foundry');
      const rect = document.querySelector('canvas#c').getBoundingClientRect();
      return [rect.left + S.fit.ox + door.at[0] * S.fit.s, rect.top + S.fit.oy + door.at[1] * S.fit.s];
    }""")
    page.mouse.click(*point)
    page.get_by_role("button", name="Avatar Foundry", exact=True).click()
    page.wait_for_url("**/static/avatar_foundry.html")
    page.locator('#libraryList [data-avatar="husky"]').wait_for()
    page.locator('#libraryList [data-avatar="husky"]').get_by_role("link", name="Wear in Pub World").click()
    page.wait_for_function("""() => {
      const W = window.PubCastWalk;
      return W && W.S.avatarIds[W.S.char] === "husky" && window.PubCastGLB?.has(W.S.char);
    }""")
    assert page.problems == []


def test_foundry_saves_profile_and_only_confirms_a_successful_write(host, signed_in, owner):
    page = signed_in
    page.goto(host + "/dressing")
    page.get_by_role("link", name="Open Avatar Foundry").click()
    save = page.get_by_role("button", name="Save Avatar", exact=True)
    page.locator('#presetGrid .preset-card').filter(has_text="SHELA").click()
    page.locator("#displayName").fill("After-hours wardrobe")
    page.locator("#energy").fill("1.5")
    page.locator("#hMode").select_option("ghost")
    page.locator("#visToggle").click()
    save.click()
    page.get_by_role("status").get_by_text("Avatar settings saved.").wait_for()
    headers = {"Authorization": "Bearer " + owner["access_token"]}
    profile = httpx.get(host + "/api/avatars/me", headers=headers, timeout=10).json()
    assert (profile["display_name"], profile["preset_id"], profile["energy_level"],
            profile["hologram_mode"], profile["visible"]) == ("After-hours wardrobe", "SHELA", 1.5, "ghost", False)
    page.reload()
    page.wait_for_function("!document.getElementById('saveAvatarButton').disabled")
    assert page.locator("#displayName").input_value() == "After-hours wardrobe"
    assert page.locator("#energy").input_value() == "1.5"
    assert page.locator("#hMode").input_value() == "ghost"
    assert page.locator("#presetGrid .preset-card.active").inner_text().splitlines()[-1] == "SHELA"
    assert "on" not in page.locator("#visToggle").get_attribute("class").split()
    page.route("**/api/avatars/me", lambda route: route.fulfill(status=503))
    save.click()
    page.get_by_role("status").get_by_text("Avatar settings could not be saved. Try again.").wait_for()
    assert page.problems == []


@pytest.mark.parametrize("avatar_id", ["walking-girl", "walking-girl-face-study"])
def test_walking_girl_is_chosen_in_the_avatar_foundry_and_worn_in_pub_world(host, signed_in, avatar_id):
    """Her words (2026-11-30): "from inside Pubcast or inside the Avatar Foundry ... we need to make her selectable."
    The Foundry's 3D Avatars card lists her from the real library; its "Wear in Pub World" link puts her on the
    character you walk as, and the choice is saved like any library choice."""
    page = signed_in
    page.goto(host + "/static/avatar_foundry.html")
    item = page.locator(f'#libraryList .library-item[data-avatar="{avatar_id}"]')
    item.wait_for(timeout=15000)
    text = item.inner_text()
    assert "Walking girl" in text and "68 in" in text and "7minutes" in text and "built in" in text.lower()
    evidence = os.environ.get("PUBCAST_EVIDENCE_DIR")
    if evidence:
        Path(evidence).mkdir(parents=True, exist_ok=True)
        page.locator("#libraryCard").screenshot(path=str(Path(evidence) / f"foundry_{avatar_id}.png"))
    item.get_by_role("link", name="Wear in Pub World").click()
    page.wait_for_function("document.documentElement.dataset.ready === '1' && !!window.PubCastLive", timeout=30000)
    page.wait_for_function("() => { const W = window.PubCastWalk; return !!window.PubCastGLB && PubCastGLB.has(W.S.char); }",
                           timeout=30000)
    worn = page.evaluate("() => { const W = window.PubCastWalk; return {char: W.S.char, ids: W.S.avatarIds, info: PubCastGLB.info(W.S.char)}; }")
    assert worn["ids"][worn["char"]] == avatar_id
    assert worn["info"]["sourceUrl"].endswith(f"/api/avatars/imports/{avatar_id}/model.glb")
    assert worn["info"]["bones"] == 25 and "Walk" in worn["info"]["clips"]
    assert page.locator("#glbLibrary").input_value() == avatar_id
    if evidence:
        page.wait_for_timeout(1500)
        page.screenshot(path=str(Path(evidence) / f"pub_world_wearing_{avatar_id}.png"))
    page.evaluate("() => window.PubCastLive.flushProgress(true)")
    saved = page.evaluate("() => window.PubCastLive.loadProgress()")
    assert saved["avatars"][worn["char"]] == avatar_id
    assert page.problems == []


def test_the_husky_is_worn_from_the_library_at_its_own_three_feet_and_keeps_its_own_skeleton(host, signed_in):
    """Her words (2026-11-30): "find the dog ... Make that an avatar too. Put it in the library. It already has its own
    skeleton, so it's already rigged to run." A dog worn by Pete is drawn 36 inches tall, not at Pete's 68, and that
    holds after a reload, because the size comes from the library entry, not from anything saved in the browser."""
    page = signed_in
    page.goto(host + "/static/avatar_foundry.html")
    item = page.locator('#libraryList .library-item[data-avatar="husky"]')
    item.wait_for(timeout=15000)
    text = item.inner_text()
    assert "Husky" in text and "36 in" in text and "12 animations" in text and "Quaternius" in text
    item.get_by_role("link", name="Wear in Pub World").click()
    page.wait_for_function("document.documentElement.dataset.ready === '1' && !!window.PubCastLive", timeout=30000)
    probe = """() => { const W = window.PubCastWalk; const G = window.PubCastGLB;
      return G && G.has(W.S.char) && W.S.demoHeights[W.S.char] === 36
        ? {char: W.S.char, id: W.S.avatarIds[W.S.char], info: G.info(W.S.char), drawn: W.S.demoHeights[W.S.char],
           characterHeight: W.S.world.character_height_in[W.S.char]} : null; }"""
    page.wait_for_function(probe, timeout=30000)
    worn = page.evaluate(probe)
    assert worn["id"] == "husky" and worn["drawn"] == 36 and worn["characterHeight"] > 60
    assert worn["info"]["sourceUrl"].endswith("/api/avatars/imports/husky/model.glb")
    assert worn["info"]["bones"] == 49
    assert {"AnimalArmature|Walk", "AnimalArmature|Gallop", "AnimalArmature|Idle"} <= set(worn["info"]["clips"])
    page.evaluate("() => window.PubCastLive.flushProgress(true)")
    evidence = os.environ.get("PUBCAST_EVIDENCE_DIR")
    if evidence:
        Path(evidence).mkdir(parents=True, exist_ok=True)
        page.wait_for_timeout(1500)
        page.screenshot(path=str(Path(evidence) / "pub_world_wearing_husky.png"))
    # back in later: the saved choice comes back, drawn at the dog's own height again
    page.goto(host + "/walk")
    page.wait_for_function(probe, timeout=30000)
    assert page.evaluate(probe)["drawn"] == 36
    # choosing a person for the same character goes back to the character's own height
    page.select_option("#glbLibrary", "walking-girl")
    page.wait_for_function("() => { const W = window.PubCastWalk; return W.S.avatarIds[W.S.char] === 'walking-girl' && !(W.S.char in W.S.demoHeights); }", timeout=30000)
    assert page.problems == []
