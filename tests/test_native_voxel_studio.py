"""Exercise the signed-in Director, the native voxel renderer and production Roll."""
from __future__ import annotations

import io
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
from PIL import Image

from modules.voxel_set_contract import save_voxel_set, theater_platform_set

ROOT = Path(__file__).resolve().parents[1]
RENDERER = os.getenv("PUBCAST_TEST_RENDERER") or str(ROOT / "bin" / ("ws_renderer.exe" if os.name == "nt" else "ws_renderer"))
STAGE = "/api/camera/rust-control/stage"


def _free_port() -> int:
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        return server.getsockname()[1]


def _frame_color_scores(artifact):
    pixels = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(artifact), "-vf", "scale=160:90",
                                       "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    stride = 160 * 90 * 3
    assert len(pixels) % stride == 0
    scores = []
    for offset in range(0, len(pixels), stride):
        image = Image.frombytes("RGB", (160, 90), pixels[offset:offset + stride])
        channels = image.getdata()
        scores.append((sum(r > max(g, b) + 30 for r, g, b in channels),
                       sum(g > max(r, b) + 30 for r, g, b in channels)))
    return scores


@pytest.mark.skipif(not (RENDERER and Path(RENDERER).is_file()), reason="requires the native renderer built from source")
def test_selected_voxel_revision_reaches_program_and_recording(tmp_path):
    pw = pytest.importorskip("playwright.sync_api")
    data = tmp_path / "data"
    fixture = theater_platform_set("sandbox")
    save_voxel_set(data, fixture)
    asset = theater_platform_set("red_set")
    asset["safety"].update(approved_by_user=True, sandbox_only=False)
    for block in asset["blocks"]:
        block["color"] = "#ef3028"
    save_voxel_set(data, asset)

    port, renderer_port, video_port = (_free_port() for _ in range(3))
    base = f"http://127.0.0.1:{port}"
    env = {**os.environ, "PUBCAST_DATA_DIR": str(data), "PUBCAST_ENFORCE_AUTH": "1",
           "PUBCAST_JWT_SECRET": secrets.token_urlsafe(48), "PUBCAST_CAMERA_CONTROL_TOKEN": secrets.token_urlsafe(32),
           "PUBCAST_ENABLE_RUST_CAMERA_CONTROL": "1", "PUBCAST_AUTO_START_RUST_RENDERER": "1",
           "PUBCAST_RUST_CAMERA_CONTROL_URL": f"ws://127.0.0.1:{renderer_port}",
           "PUBCAST_RENDERER_BINARY": RENDERER, "PUBCAST_VIDEO_PORT": str(video_port)}
    log_file = tmp_path / "host.log"
    with log_file.open("w", encoding="utf-8") as log:
        host = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
                                cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            with httpx.Client(base_url=base, timeout=30, trust_env=False) as api:
                for _ in range(600):
                    if host.poll() is not None:
                        pytest.fail(log_file.read_text()[-5000:])
                    try:
                        if api.get("/health", timeout=0.5).is_success:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.1)
                else:
                    pytest.fail(log_file.read_text()[-5000:])

                password = secrets.token_urlsafe(22) + "9A!"
                account = api.post("/api/auth/setup", json={"username": "native-voxel", "password": password,
                                                          "confirm_password": password})
                assert account.status_code == 201, account.text
                token = account.json()["access_token"]
                api.headers["Authorization"] = "Bearer " + token
                selection = api.post("/api/switcher/select", json={"program": "rust_cam_1", "preview": "rust_cam_2"})
                assert selection.is_success, selection.text
                assets = api.get(STAGE + "/voxel-sets")
                assert assets.is_success, assets.text
                approved = {entry["asset_id"]: entry for entry in assets.json()["sets"]}
                assert approved.keys() == {"red_set"}
                rejected = api.post(STAGE, json={"room": "lobby", "voxel_asset": "sandbox", "voxel_revision": "x"})
                assert rejected.status_code == 422 and "production approval" in rejected.text
                bad = api.post(STAGE, json={"room": "lobby", "voxel_asset": "red_set", "voxel_revision": "old"})
                assert bad.status_code == 422 and "revision changed" in bad.text
                first = api.post(STAGE, json={"room": "lobby", "voxel_asset": "red_set",
                                             "voxel_revision": approved["red_set"]["revision"]})
                assert first.is_success, first.text

                green_blocks = [{**block, "color": "#2ce947"} for block in asset["blocks"]]
                response = api.post("/api/pubworld/props", json={"label": "Green Builder set", "blocks": green_blocks})
                assert response.is_success, response.text
                prop = response.json()["prop"]
                prop_id = prop["prop_id"]
                prop_path = data / "pubworld" / "props" / f"{prop_id}.json"
                original_prop = prop_path.read_bytes()
                review_url = f"/api/pubworld/builder/props/{prop_id}/production"
                with httpx.Client(base_url=base, trust_env=False) as guest:
                    assert guest.get(review_url).status_code == 401
                    assert guest.post(review_url, json={"revision": "unknown"}).status_code == 401
                review = api.get(review_url)
                assert review.is_success, review.text
                green = review.json()["set"]
                assert len(review.json()["cells"]) == len(green_blocks)
                assert api.post(review_url, json={"revision": "old"}).status_code == 409
                wedge = api.post("/api/pubworld/props", json={"label": "Wedge", "blocks": [{"x": 0, "y": 0, "z": 0, "kind": "wedge"}]})
                assert wedge.is_success, wedge.text
                unsupported = api.get(f"/api/pubworld/builder/props/{wedge.json()['prop']['prop_id']}/production")
                assert unsupported.status_code == 422 and "untextured cubes" in unsupported.text
                assert {row["asset_id"] for row in api.get(STAGE + "/voxel-sets").json()["sets"]} == {"red_set"}

                red = api.post("/api/pubworld/props", json={"label": "Red set piece", "blocks": [
                    {"x": x, "y": y, "z": z, "color": "#ef3028"}
                    for x in range(3) for y in range(3) for z in range(2)]})
                assert red.is_success, red.text
                red_id = red.json()["prop"]["prop_id"]
                scene_review = "/api/pubworld/builder/scene/production/review"
                scene_approve = "/api/pubworld/builder/scene/production/approve"
                green_instance = {"instance_id": "green", "asset_id": f"voxel_set_{prop_id}", "name": "Green"}
                red_instance = {"instance_id": "red", "asset_id": f"voxel_set_{red_id}", "name": "Red set piece"}
                layout = {"scene_id": prop["scene_id"], "name": "Two-piece layout", "instances": [
                    green_instance, red_instance,
                    {"instance_id": "hidden", "asset_id": "catalog_only", "name": "Hidden piece", "visible": False}],
                    "voxel_sets": [{"prop_id": prop_id}, {"prop_id": red_id}]}
                with httpx.Client(base_url=base, trust_env=False) as guest:
                    assert guest.post(scene_review, json={"scene": layout}).status_code == 401
                    assert guest.post(scene_approve, json={"scene": layout}).status_code == 401
                overlapping = api.post(scene_review, json={"scene": layout})
                assert overlapping.status_code == 422 and "overlap" in overlapping.text
                earlier_layout = {**layout, "instances": [green_instance, {**red_instance, "position": [-0.762, 0, 0]}]}
                earlier_review = api.post(scene_review, json={"scene": earlier_layout})
                assert earlier_review.is_success, earlier_review.text
                off_grid = {**layout, "instances": [green_instance, {**red_instance, "position": [-0.1, 0, 0]}]}
                assert "ten-inch PubBlock grid" in api.post(scene_review, json={"scene": off_grid}).text
                visible_catalog = {**layout, "instances": [{**layout["instances"][2], "visible": True}]}
                assert "saved Builder voxel prop" in api.post(scene_review, json={"scene": visible_catalog}).text

                with pw.sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"),
                                                        args=["--no-sandbox"])
                    try:
                        page = browser.new_page()
                        page.add_init_script(f"sessionStorage.setItem('pubcast_token', {json.dumps(token)})")
                        page.goto(base + "/builder", wait_until="domcontentloaded")
                        page.locator("#voxelPrompt").fill("small pyramid")
                        page.locator("#voxelPrompt").press("Enter")
                        page.locator("#reviewProduction").click()
                        pw.expect(page.locator("#productionStatus")).to_contain_text("5 ten-inch PubBlocks")
                        pw.expect(page.locator("#productionPreview")).to_be_visible()
                        pending = []
                        generation_pattern = "**/api/pubworld/props/generate"
                        page.route(generation_pattern, lambda route: pending.append(route))
                        with page.expect_request(lambda request: request.url.endswith("/api/pubworld/props/generate")) as sent:
                            page.locator("#voxelPrompt").fill("small stage")
                            page.locator("#voxelPrompt").press("Enter")
                        page.once("dialog", lambda dialog: dialog.accept())
                        page.get_by_role("button", name="New Scene", exact=False).click()
                        with page.expect_response(lambda response: response.url.endswith("/api/pubworld/props/generate")) as built:
                            pending[0].continue_()
                        assert built.value.ok
                        assert built.value.json()["prop"]["scene_id"] == sent.value.post_data_json["scene_id"]
                        pw.expect(page.locator("#instanceCount")).to_have_text("0 instances")
                        pw.expect(page.locator("#promptStatus")).to_have_text("Ready for prompt-generated voxel props")
                        page.unroute(generation_pattern)
                        imported_name = "Green <em>Builder</em> set"
                        saved_scene = {"content": {"scene_id": prop["scene_id"], "name": "Stage",
                                                   "instances": [{"instance_id": "green", "asset_id": f"voxel_set_{prop_id}",
                                                                  "name": imported_name}],
                                                   "voxel_sets": [{"prop_id": prop_id}]}}
                        with page.expect_file_chooser() as chooser:
                            page.get_by_role("button", name="Load Scene").click()
                        chooser.value.set_files({"name": "stage.json", "mimeType": "application/json",
                                                 "buffer": json.dumps(saved_scene).encode()})
                        page.get_by_text(imported_name, exact=True).click()
                        assert page.locator("#instanceList em").count() == 0
                        page.locator("#reviewProduction").click()
                        pw.expect(page.locator("#productionStatus")).to_contain_text(f"{len(green_blocks)} ten-inch PubBlocks")
                        page.locator("#approveProduction").click()
                        page.locator("#openProductionDirector").click()
                        pw.expect(page.locator("#nativeVoxelAsset")).to_have_value(green["asset_id"])
                        assert api.get(STAGE).json()["stage"]["voxel"]["asset_id"] == "red_set"
                        assert prop_path.read_bytes() == original_prop
                        assert api.post(review_url, json={"revision": green["revision"]}).json()["set"] == green
                        approved[green["asset_id"]] = green
                        green_path = data / "pubworld" / "voxel_sets" / f"{green['asset_id']}.json"
                        before = green_path.read_bytes()
                        assert b"\r\n" not in before
                        changed = json.loads(before)
                        changed["name"] = "Changed revision of the same asset"
                        green_path.write_text(json.dumps(changed))
                        page.locator("#nativeVoxelRefresh").click()
                        pw.expect(page.locator("#nativeVoxelStatus")).to_contain_text("selected revision is unavailable")
                        assert page.locator("#nativeVoxelAsset").input_value() == ""
                        pw.expect(page.locator("#nativeVoxelLoad")).to_be_disabled()
                        green_path.write_bytes(before)
                        page.locator("#nativeVoxelRefresh").click()
                        pw.expect(page.locator("#nativeVoxelAsset")).to_have_value(green["asset_id"])
                        page.locator("#nativeVoxelRoom").select_option("lobby/main", timeout=10000)
                        for asset_id, color_index in (("red_set", 0), (green["asset_id"], 1)):
                            page.locator("#nativeVoxelAsset").select_option(asset_id, timeout=10000)
                            page.locator("#nativeVoxelLoad").click()
                            revision = approved[asset_id]["revision"]
                            page.wait_for_function("prefix => document.querySelector('#nativeVoxelStatus').textContent.includes(prefix)", arg=revision[:12])
                            frame = api.get("/api/camera/rust-control/frame")
                            assert frame.is_success, frame.text[:120]
                            assert frame.headers["x-pubcast-voxel-revision"] == revision
                            rgb = Image.open(io.BytesIO(frame.content)).convert("RGB")
                            assert sum(pixel[color_index] > max(pixel[(color_index + 1) % 2], pixel[2]) + 30
                                       for pixel in rgb.getdata()) > 1000
                            page.wait_for_function("""channel => {
                                const img = document.querySelector('#programMonitor img');
                                if (!img || img.hidden || img.naturalWidth !== 640) return false;
                                const canvas = document.createElement('canvas');
                                canvas.width = 80; canvas.height = 45;
                                const ctx = canvas.getContext('2d');
                                ctx.drawImage(img, 0, 0, 80, 45);
                                const rgba = ctx.getImageData(0, 0, 80, 45).data;
                                let matching = 0;
                                for (let i = 0; i < rgba.length; i += 4) {
                                    if (rgba[i + channel] > Math.max(rgba[i + (channel + 1) % 2], rgba[i + 2]) + 30) matching++;
                                }
                                return matching > 100;
                            }""", arg=color_index, timeout=15000)

                        page.goto(base + "/builder", wait_until="domcontentloaded")
                        page.set_viewport_size({"width": 390, "height": 844})
                        with page.expect_file_chooser() as chooser:
                            page.get_by_role("button", name="Load Scene").click()
                        chooser.value.set_files({"name": "layout.json", "mimeType": "application/json",
                                                 "buffer": json.dumps({"content": layout}).encode()})
                        page.get_by_text("Red set piece", exact=True).click()
                        page.get_by_label("X (m)", exact=True).fill("-0.762")
                        page.get_by_label("X (m)", exact=True).press("Tab")
                        page.get_by_label("Y rotation", exact=True).select_option("90")
                        with page.expect_response(lambda response: response.url.endswith(scene_review)) as reviewed:
                            page.get_by_role("button", name="Review scene geometry").click()
                        preview = reviewed.value.json()
                        assert reviewed.value.ok, preview
                        composed = preview["set"]
                        assert composed["block_count"] == len(green_blocks) + len(red.json()["prop"]["blocks"])
                        assert [-3, 0, -2, 239, 48, 40] in preview["cells"]
                        assert [0, 0, 0, 44, 233, 71] in preview["cells"]
                        pw.expect(page.locator("#productionScenePreview")).to_be_visible()
                        correct_views = page.locator("#productionScenePreview").evaluate("""canvas => {
                            const ctx = canvas.getContext('2d');
                            const width = canvas.width / 3;
                            function centers(panel, axis) {
                                const data = ctx.getImageData(panel * width, 0, width, canvas.height).data;
                                const counts = [0, 0], sums = [0, 0];
                                for (let i = 0; i < data.length; i += 4) {
                                    const color = data[i] === 239 ? 0 : data[i + 1] === 233 ? 1 : -1;
                                    if (color < 0 || data[i + 3] !== 255) continue;
                                    counts[color]++;
                                    sums[color] += axis === 'x' ? (i / 4) % width : Math.floor(i / 4 / width);
                                }
                                return sums.map((sum, index) => sum / counts[index]);
                            }
                            const top = centers(1, 'y'), right = centers(2, 'x');
                            return top[0] < top[1] && right[0] > right[1];
                        }""")
                        assert correct_views
                        reviewed_layout = reviewed.value.request.post_data_json["scene"]
                        assert api.post(scene_approve, json={"scene": reviewed_layout,
                            "revision": earlier_review.json()["set"]["revision"]}).status_code == 409
                        assert composed["asset_id"] not in {row["asset_id"] for row in api.get(STAGE + "/voxel-sets").json()["sets"]}
                        page.locator("#approveProduction").click()
                        page.set_viewport_size({"width": 1280, "height": 720})
                        page.locator("#openProductionDirector").click()
                        pw.expect(page.locator("#nativeVoxelAsset")).to_have_value(composed["asset_id"])
                        assert api.get(STAGE).json()["stage"]["voxel"]["asset_id"] == green["asset_id"]
                        page.locator("#nativeVoxelRoom").select_option("lobby/main")
                        page.locator("#nativeVoxelLoad").click()
                        pw.expect(page.locator("#nativeVoxelStatus")).to_contain_text(composed["revision"][:12])
                        scene_path = data / "pubworld" / "voxel_sets" / f"{composed['asset_id']}.json"
                        before = scene_path.read_bytes()
                        assert json.loads(before)["builder_approval"]["scene"]["instances"][1]["rotation"] == [0, 90, 0]
                        assert prop_path.read_bytes() == original_prop

                        options = {"sources": ["rust_cam_1"], "countdown_seconds": 0,
                                   "profile_id": "broadcast_mp4", "mode": "main_camera", "record_data": True}
                        changed = json.loads(before)
                        changed["safety"]["sandbox_only"] = True
                        scene_path.write_text(json.dumps(changed))
                        assert api.post(scene_approve, json={"scene": reviewed_layout,
                            "revision": composed["revision"]}).status_code == 409
                        revoked = api.post("/api/recording/start", json=options)
                        assert revoked.status_code == 409 and "production approval" in revoked.text
                        assert api.get("/api/recording/sessions").json() == []
                        scene_path.write_bytes(before)

                        preflight = api.post("/api/recording/preflight", json=options)
                        assert preflight.json()["native_stage"]["revision"] == composed["revision"]
                        page.get_by_label("Recording mode", exact=True).select_option("main_camera")
                        page.locator("#recordBtn").click()
                        with page.expect_response(lambda response: response.url.endswith("/api/studio/actions/recording.start")) as rolling:
                            page.locator("[data-confirm-ok]").click()
                        take = rolling.value
                        assert take.ok, take.text()
                        receipt = take.json()
                        assert receipt["ok"] is True
                        session = receipt["result"]
                        assert not session.get("capture_errors"), session
                        assert session["native_stage"]["revision"] == composed["revision"]
                        assert api.delete(STAGE).status_code == 409
                        time.sleep(1.2)
                        take_id = session["session_id"]
                        page.locator("#recordBtn.live").click()
                        with page.expect_response(lambda response: response.url.endswith("/api/studio/actions/recording.stop")) as stopping:
                            page.locator("[data-confirm-ok]").click()
                        assert stopping.value.ok, stopping.value.text()
                        assert stopping.value.json()["ok"] is True
                        assert stopping.value.json()["result"]["session_id"] == take_id
                    finally:
                        browser.close()
                take_dir = data / "recordings" / take_id
                persisted_take = json.loads((take_dir / f"{take_id}.json").read_text())
                assert persisted_take["native_stage"]["revision"] == composed["revision"]
                deadline = time.monotonic() + 20
                while True:
                    mode = api.get(f"/api/recording/{take_id}/mode")
                    assert mode.is_success, mode.text
                    assembly = mode.json()["assembly"]
                    if assembly["state"] not in {"pending", "running"} or time.monotonic() >= deadline:
                        break
                    time.sleep(0.2)
                assert assembly["state"] == "complete", assembly
                recorded_mode = json.loads((take_dir / "recording_mode.json").read_text())
                segment, = recorded_mode["program"]["segments"]
                padded = segment["report"]["renderer"]["missing_at_start"]
                score = _frame_color_scores(take_dir / segment["file"])
                assert score[:padded] == [(0, 0)] * padded
                assert len(score) > padded + 10 and all(red > 50 and green > 500 for red, green in score[padded:])
                program = _frame_color_scores(take_dir / assembly["file"])
                assert len(program) > 10 and all(red > 50 and green > 500 for red, green in program[-10:])
                assert api.delete(STAGE).is_success
        finally:
            host.terminate()
            try:
                host.wait(timeout=15)
            except subprocess.TimeoutExpired:
                host.kill()
                host.wait(timeout=5)
