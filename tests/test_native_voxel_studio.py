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


@pytest.mark.skipif(not (RENDERER and Path(RENDERER).is_file()), reason="requires the native renderer built from source")
def test_selected_voxel_revision_reaches_program_and_recording(tmp_path):
    pw = pytest.importorskip("playwright.sync_api")
    data = tmp_path / "data"
    fixture = theater_platform_set("sandbox")
    save_voxel_set(data, fixture)
    for label, color in (("red_set", "#ef3028"), ("green_set", "#2ce947")):
        asset = theater_platform_set(label)
        asset["name"] = label
        asset["safety"].update(approved_by_user=True, sandbox_only=False)
        for block in asset["blocks"]:
            block["color"] = color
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
                assert approved.keys() == {"green_set", "red_set"}
                rejected = api.post(STAGE, json={"room": "lobby", "voxel_asset": "sandbox", "voxel_revision": "x"})
                assert rejected.status_code == 422 and "production approval" in rejected.text
                bad = api.post(STAGE, json={"room": "lobby", "voxel_asset": "red_set", "voxel_revision": "old"})
                assert bad.status_code == 422 and "revision changed" in bad.text
                first = api.post(STAGE, json={"room": "lobby", "voxel_asset": "red_set",
                                             "voxel_revision": approved["red_set"]["revision"]})
                assert first.is_success, first.text

                with pw.sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"),
                                                        args=["--no-sandbox"])
                    try:
                        page = browser.new_page()
                        page.add_init_script(f"sessionStorage.setItem('pubcast_token', {json.dumps(token)})")
                        page.goto(base + "/static/director_switcher.html", wait_until="domcontentloaded")
                        page.locator("#nativeVoxelStage summary").click()
                        page.locator("#nativeVoxelRoom").select_option("lobby/main", timeout=10000)
                        for asset_id, color_index in (("red_set", 0), ("green_set", 1)):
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
                    finally:
                        browser.close()

                options = {"sources": ["rust_cam_1"], "countdown_seconds": 0, "profile_id": "web_stream", "record_data": False}
                green_path = data / "pubworld" / "voxel_sets" / "green_set.json"
                before = green_path.read_bytes()
                changed = json.loads(before)
                changed["safety"]["sandbox_only"] = True
                green_path.write_text(json.dumps(changed))
                revoked = api.post("/api/recording/start", json=options)
                assert revoked.status_code == 409 and "production approval" in revoked.text
                assert api.get("/api/recording/sessions").json() == []
                green_path.write_bytes(before)

                preflight = api.post("/api/recording/preflight", json=options)
                assert preflight.json()["native_stage"]["revision"] == approved["green_set"]["revision"]
                take = api.post("/api/recording/start", json=options)
                assert take.is_success, take.text
                session = take.json()
                assert not session.get("capture_errors"), session
                assert session["native_stage"]["revision"] == approved["green_set"]["revision"]
                assert api.delete(STAGE).status_code == 409
                time.sleep(1.2)
                take_id = session["session_id"]
                finished = api.post(f"/api/recording/{take_id}/stop")
                assert finished.is_success, finished.text
                take_dir = data / "recordings" / take_id
                artifact = next(take_dir.glob("*.webm"))
                report = json.loads((take_dir / "capture_report.json").read_text())
                padded = report["sources"][0]["renderer"]["missing_at_start"]
                pixels = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(artifact), "-vf", "scale=160:90",
                                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
                stride = 160 * 90 * 3
                assert len(pixels) % stride == 0
                score = []
                for offset in range(0, len(pixels), stride):
                    image = Image.frombytes("RGB", (160, 90), pixels[offset:offset + stride])
                    score.append(sum(g > max(r, b) + 30 for r, g, b in image.getdata()))
                assert score[:padded] == [0] * padded
                assert len(score) > padded + 10 and min(score[padded:]) > 500
                assert api.delete(STAGE).is_success
        finally:
            host.terminate()
            try:
                host.wait(timeout=15)
            except subprocess.TimeoutExpired:
                host.kill()
                host.wait(timeout=5)
