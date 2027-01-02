"""Authenticated host → scene clock → real choreography canvas and recorded frames.

The existing preview and its recorder are exercised without replacing their
WebSocket handler, draw function, motion data or host services.
"""
from __future__ import annotations

import json

import pytest

from tests.test_production25d_browser import (
    production_browser,
    production_data,
    production_password,
    production_server,
)


def test_host_frame_reaches_actual_preview_pixels_and_recording(
    production_server, production_browser, tmp_path,
):
    base, auth, api = production_server
    headers = {"Authorization": "Bearer " + auth["access_token"]}
    room = "bubble-browser-contract"
    response = api.post(f"/api/bubble-stack/{room}/configure", headers=headers, json={
        "room_id": room, "origin": [-2, -1, -2], "dimensions": [4, 3, 4],
    })
    assert response.status_code == 200, response.text
    response = api.post(f"/api/bubble-stack/{room}/ai-presence", headers=headers,
                        json={"actor_ids": ["jeremy"]})
    assert response.status_code == 200, response.text
    assert api.post(f"/api/bubble-stack/{room}/sleep").status_code in {401, 403}

    context = production_browser.new_context(viewport={"width": 1280, "height": 900})
    context.add_init_script("sessionStorage.setItem('pubcast_token'," + json.dumps(auth["access_token"]) + ");")
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(base + "/static/choreography.html")
        page.wait_for_function("document.getElementById('ws-dot').className === 'ok'")
        page.locator("#room-id").fill(room)
        page.locator("#room-id").press("Tab")
        page.locator("#av1-id").fill("pete")
        page.locator("#step-dur").fill("1.2")
        page.locator("#action-search").fill("Walk")
        page.locator(".action-item").filter(has_text="Walk").first.click()
        page.get_by_role("button", name="⏺ Record", exact=True).click()
        page.get_by_role("button", name="▶ Play sequence", exact=True).click()
        page.wait_for_function("lastFrame && lastFrame.time > .03 && lastFrame.avatars[0].position[0] < -.5")

        # Locate actual full-opacity gold actor strokes, not the faint grid or
        # placeholder. The renderer projects x at 80 pixels/metre.
        actor_pixels = """() => {
          const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
          let xTotal=0, count=0;
          for(let y=0; y<canvas.height; y++) for(let x=0; x<canvas.width; x++) {
            const i=(y*canvas.width+x)*4;
            if(data[i]>160 && data[i+1]>110 && data[i+1]<190 && data[i+2]<100 && data[i+3]>220) {
              xTotal+=x; count++;
            }
          }
          return {count, x:count ? xTotal/count : null, position:lastFrame.avatars[0].position,
                  sceneTime:lastFrame.scene_time_seconds, time:lastFrame.time};
        }"""
        moving = page.evaluate(actor_pixels)
        assert moving["count"] > 100
        page.wait_for_function("document.getElementById('status-txt').textContent === 'sequence complete'")
        stopped = page.evaluate(actor_pixels)
        assert stopped["count"] > 100
        assert stopped["x"] - moving["x"] > 35
        assert stopped["position"] == [0, 0, 0]
        assert stopped["sceneTime"] == pytest.approx(stopped["time"])
        page.screenshot(path=str(tmp_path / "bubble-choreography-complete.png"))

        with page.expect_download() as download:
            page.get_by_role("button", name="⏺ Record", exact=True).click()
        recording_path = tmp_path / "bubble-choreography-recording.json"
        download.value.save_as(recording_path)
        recording = json.loads(recording_path.read_text())
        frames = recording["frames"]
        assert len(frames) >= 3
        assert frames[-1]["avatars"][0]["position"] == [0, 0, 0]
        assert all(frame["bubble_context"]["advanced"] for frame in frames)
        assert all(frame["scene_time_seconds"] == pytest.approx(frame["time"]) for frame in frames)
        clock = api.get(f"/api/bubble-stack/{room}/status").json()["engine_summary"]["time_seconds"]
        assert clock == pytest.approx(frames[-1]["scene_time_seconds"], abs=.00051)

        # Once playback stops, a status read and late sensor frame cannot move
        # the scene clock. They also cannot repaint the completed preview.
        before = page.locator("#stage").screenshot()
        response = api.post(f"/api/bubble-stack/{room}/skeleton-frame", headers=headers,
                            json={"actor_id": "late-sensor", "bones": {"root": [1, 0, 0]}})
        assert response.status_code == 200, response.text
        after = api.get(f"/api/bubble-stack/{room}/status").json()["engine_summary"]["time_seconds"]
        assert after == clock
        assert page.locator("#stage").screenshot() == before
        assert not errors
    finally:
        api.post("/api/choreo/stop", headers=headers)
        context.close()
