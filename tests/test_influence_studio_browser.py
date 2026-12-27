"""Actual Studio controls -> GLB pixels -> authority -> saved show data.

Uses the real host with disposable state and its existing owner setup route.
No responses, meshes, renderer or recorder are mocked. The software WebGL
browser establishes functional behavior, not workstation frame-rate claims.
"""
from __future__ import annotations

import gzip
import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time

import httpx
import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    work = tmp_path_factory.mktemp("influence-host")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    env = {**os.environ, "PUBCAST_DATA_DIR": str(work / "data"),
           "PUBCAST_ASSETS_DIR": str(ROOT / "assets"), "PUBCAST_ENFORCE_AUTH": "1",
           "PUBCAST_JWT_SECRET": secrets.token_urlsafe(48)}
    with (work / "host.log").open("w") as log:
        process = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1",
                                    "--port", str(port)], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            with httpx.Client(base_url=base, timeout=20, trust_env=False) as api:
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    try:
                        if api.get("/health", timeout=.5).status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    if process.poll() is not None:
                        pytest.fail((work / "host.log").read_text()[-5000:])
                    time.sleep(.2)
                else:
                    pytest.fail("Host startup timed out: " + (work / "host.log").read_text()[-5000:])
                password = secrets.token_urlsafe(24) + "A9!"
                result = api.post("/api/auth/setup", json={"username": "influence-owner", "password": password,
                                                           "confirm_password": password})
                assert result.status_code == 201, result.text
                token = result.json()["access_token"]
                api.headers["Authorization"] = "Bearer " + token
                yield base, api, token, work
        finally:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def test_wind_surfaces_selected_reset_and_real_data_recording(host, tmp_path):
    base, api, token, work = host
    evidence = Path(os.environ.get("PUBCAST_EVIDENCE_DIR", str(tmp_path)))
    evidence.mkdir(parents=True, exist_ok=True)
    source = ROOT / "assets/pete_avatar_pubcast_v56.glb"
    original = hashlib.sha256(source.read_bytes()).hexdigest()
    with pw.sync_playwright() as engine:
        browser = engine.chromium.launch(chromium_sandbox=True, args=["--use-gl=angle", "--use-angle=swiftshader",
                                        "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        context = browser.new_context(viewport={"width": 1440, "height": 1000})
        context.add_init_script("sessionStorage.setItem('pubcast_token'," + json.dumps(token) + ");"
                                "sessionStorage.setItem('pubcast_user'," + json.dumps(json.dumps(
                                    {"username": "influence-owner", "role": "owner"})) + ");")
        page = context.new_page()
        problems = []
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.goto(base + "/static/production25d.html")
        page.wait_for_function("document.documentElement.dataset.production25d==='ready'")
        page.wait_for_function("PubCast25DStudio.performanceState().connected && !PubCast25DStudio.performanceState().busy")
        page.wait_for_function("PubCastGLB?.has(document.getElementById('performer').value)", timeout=60000)
        actor = page.locator("#performer").input_value()
        page.click("#castPete")
        page.wait_for_function("PubCastGLB.info(document.getElementById('performer').value)?.influence?.hair", timeout=60000)
        assert page.evaluate("PubCastGLB.info(document.getElementById('performer').value).influence.face")
        page.check("#windEnabled")
        page.fill("#windX", "25")
        page.fill("#faceGain", "0")
        page.click("#applyInfluence")
        page.wait_for_function("PubCast25DStudio.performanceSnapshot().performers[0].response.hair_offset_m[0]>.08")
        page.wait_for_function("PubCastGLB.info(document.getElementById('performer').value).influenceApplied.hair>0")
        page.click("#pauseInfluence")
        page.wait_for_function("PubCast25DStudio.performanceSnapshot().influence.paused")
        snapshot = page.evaluate("PubCast25DStudio.performanceSnapshot()")
        first = snapshot["performers"][0]
        assert first["response"]["face_offset_m"] == [0, 0, 0]
        assert first["response"]["body_offset_m"] == [0, 0, 0]
        assert {p["influence"]["mass_kg"] for p in snapshot["performers"]} == {70}
        assert first["response"]["hair_offset_m"][0] > .08
        assert page.evaluate("PubCastGLB.info(document.getElementById('performer').value).influenceApplied.face") == 0
        page.locator("#program").screenshot(path=str(evidence / "wind_hair_face_protected.png"))

        # The same real renderer receives a mouth weight while the face's wind
        # deformation is off. This exercises the speech renderer's public API.
        page.evaluate("id=>PubCastGLB.setJaw(id,.8)", actor)
        page.wait_for_function("PubCast25DStudio.performanceSnapshot().performers[0].jaw===.8")
        page.locator("#program").screenshot(path=str(evidence / "wind_hair_mouth_open.png"))
        assert page.evaluate("PubCastGLB.info(document.getElementById('performer').value).influenceApplied.face") == 0

        # Lower a limit while paused: its saved response must remain valid.
        page.fill("#hairLimit", "3")
        page.click("#applyInfluence")
        page.wait_for_function("PubCast25DStudio.performanceSnapshot().performers[0].response.hair_offset_m[0]<=.030000001")
        page.click("#saveInfluenceBaseline")
        page.wait_for_function("PubCast25DStudio.performanceState().host.baseline?.available && !PubCast25DStudio.performanceState().busy")
        baseline = api.get("/api/performance/state").json()
        assert baseline["stage"]["performers"][0]["avatar_url"] == "/assets/pete_avatar_pubcast_v56.glb"
        assert baseline["stage"]["influence"]["paused"] is True
        assert (work / "data/performance_baseline.json").is_file()
        camera = page.evaluate("PubCast25DStudio.state().program")

        recording_id = "influence_" + secrets.token_hex(5)
        started = api.post("/api/recording/start", json={"mode": "data_only", "sources": [],
                           "session_id": recording_id, "profile_id": "web_stream", "countdown_seconds": 0})
        assert started.status_code == 200, started.text
        page.click("#moveRight")
        other = baseline["stage"]["performers"][1]["id"]
        page.select_option("#performer", other)
        page.click("#moveRight")
        page.select_option("#performer", actor)
        page.click("#influenceSelectCurrent")
        page.click("#backSelected")
        page.wait_for_function("!PubCast25DStudio.performanceState().busy && document.getElementById('influenceStatus').textContent.includes('selected elements restored')")
        partial = page.evaluate("PubCast25DStudio.performanceSnapshot()")
        assert partial["performers"][0]["position"] == baseline["stage"]["performers"][0]["position"]
        assert partial["performers"][1]["position"] != baseline["stage"]["performers"][1]["position"]
        assert partial["influence"] == baseline["stage"]["influence"]
        assert page.evaluate("PubCast25DStudio.state().program") == camera
        page.click("#backAll")
        page.wait_for_function("!PubCast25DStudio.performanceState().busy && document.getElementById('influenceStatus').textContent.includes('saved scene is restored')")
        complete = page.evaluate("PubCast25DStudio.performanceSnapshot()")
        assert [p["position"] for p in complete["performers"]] == [p["position"] for p in baseline["stage"]["performers"]]
        assert page.evaluate("PubCast25DStudio.state().program") == camera
        stopped = api.post(f"/api/recording/{recording_id}/stop")
        assert stopped.status_code == 200, stopped.text
        # No service entry point is substituted for the page's frame publisher.
        files = list((work / "data").rglob("show_data.jsonl.gz"))
        assert files
        frames = [json.loads(line) for path in files for line in gzip.open(path, "rt")]
        frames = [line for line in frames if line.get("kind") == "performance.frame"]
        controls = [line["data"]["control"]["scope"] for line in frames if line["data"].get("control")]
        assert controls == ["selected", "all"]
        assert frames[0]["data"]["stage"]["performers"][0]["response"]["hair_offset_m"][0] > 0
        assert not api.get("/api/performance/state").json()["recording_warning"]
        (evidence / "recorded_stage.json").write_text(json.dumps(frames[-1]["data"]["stage"], indent=2))
        (evidence / "browser_receipt.json").write_text(json.dumps({"baseline": baseline, "partial": partial,
            "restored": complete, "recorded_frames": len(frames), "controls": controls, "console_errors": problems,
            "asset_sha256": original}, indent=2))
        page.locator("#influencePanel").screenshot(path=str(evidence / "influence_controls.png"))
        # Narrow mobile layout has no horizontal page spill from the new controls.
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        browser.close()
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original
    assert problems == []


def test_real_gesture_is_recorded_once_and_back_to_one_stops_it_in_live_and_replay(host, tmp_path):
    from modules.reconstruction import RenderHost, ShowTimeline, find_browser

    base, api, token, work = host
    evidence = Path(os.environ.get("PUBCAST_EVIDENCE_DIR", str(tmp_path)))
    evidence.mkdir(parents=True, exist_ok=True)
    recording_id = "gesture_" + secrets.token_hex(5)
    problems = []
    with pw.sync_playwright() as engine:
        browser = engine.chromium.launch(chromium_sandbox=True, args=["--use-gl=angle", "--use-angle=swiftshader",
                                        "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        context = browser.new_context(viewport={"width": 1440, "height": 1000})
        context.add_init_script("sessionStorage.setItem('pubcast_token'," + json.dumps(token) + ");")
        page = context.new_page()
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.goto(base + "/static/production25d.html")
        page.wait_for_function("document.documentElement.dataset.production25d==='ready'")
        page.wait_for_function("PubCast25DStudio.performanceState().connected && !PubCast25DStudio.performanceState().busy")
        page.wait_for_function("PubCast25DStudio.performanceSnapshot().performers.every(p=>PubCastGLB.has(p.id))", timeout=60000)
        actor = page.evaluate("PubCast25DStudio.performanceSnapshot().performers.find(p=>p.avatar==='male').id")
        page.select_option("#performer", actor)
        page.click("#influenceSelectCurrent")
        page.click("#saveInfluenceBaseline")
        page.wait_for_function("!PubCast25DStudio.performanceState().busy && document.getElementById('influenceStatus').textContent.includes('Starting state saved')")
        started = api.post("/api/recording/start", json={"mode": "data_only", "sources": [],
            "session_id": recording_id, "profile_id": "web_stream", "countdown_seconds": 0})
        assert started.status_code == 200, started.text
        page.click("#gesture")
        page.wait_for_function("PubCast25DStudio.performanceState().pendingGestures===0")
        active = page.evaluate("id=>PubCastGLB.info(id).gesture", actor)
        assert active and active["clip"] == "Wave"
        # Remote previews cannot silently omit a real local rig animation.
        assert "gesture" in page.evaluate("() => {try {PubCast25DStudio.poolSnapshot();return '';} catch(e) {return e.message;}}")
        page.click("#backSelected")
        page.wait_for_function("!PubCast25DStudio.performanceState().busy && document.getElementById('influenceStatus').textContent.includes('selected elements restored')")
        assert page.evaluate("id=>PubCastGLB.info(id).gesture", actor) is None
        stopped = api.post(f"/api/recording/{recording_id}/stop")
        assert stopped.status_code == 200, stopped.text
        assert not api.get("/api/performance/state").json()["recording_warning"]
        browser.close()
    assert problems == []

    recorded = None
    for path in (work / "data").rglob("show_data.jsonl.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            if json.loads(next(stream)).get("session_id") == recording_id:
                recorded = path
                break
    assert recorded is not None
    timeline = ShowTimeline.read(recorded)
    assert len(timeline.gestures) == 1
    assert timeline.gestures[0][1]["performer"] == actor
    assert [event["kind"] for _, event in timeline.animation_events] == ["gesture", "reset"]

    async def replay():
        observed = []
        async with RenderHost(find_browser()) as renderer:
            for index, (t, event) in enumerate(timeline.animation_events):
                stage = timeline.stage_at(t)
                await renderer.prepare(stage)
                result = (await renderer.render([{"stamp": index, "scene": stage, "dt": .05,
                    "shot": {"center": [.5, .5], "zoom": 1}, "animation_events": [event]}], fmt="png", quality=1))[0]
                assert "error" not in result, result
                observed.append(await renderer.page.evaluate("id=>PubCastGLB.info(id).gesture", actor))
        return observed
    replayed = asyncio.run(replay())
    assert replayed[0]["clip"] == "Wave" and replayed[1] is None
    (evidence / "gesture_receipt.json").write_text(json.dumps({"recording_id": recording_id,
        "performer": actor, "recorded_gestures": timeline.gestures, "events": timeline.animation_events,
        "replayed": replayed, "console_errors": problems}, indent=2))
