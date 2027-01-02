"""Real host, native renderer, Director Switcher and decoded GPU pixels.

This is deliberately narrower than a full-show test: it proves that the actual
launcher owns the renderer, the authenticated browser reaches its frame route,
and a Program camera cut changes the native pixels shown by the real page.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
import secrets
import socket
import subprocess
import sys
from threading import Event
import time
from pathlib import Path

import httpx
import pytest

pw = pytest.importorskip("playwright.sync_api")
websockets = pytest.importorskip("websockets.sync.client")
ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def test_director_decodes_native_program_frame_and_cut_changes_pixels(tmp_path):
    http_port, renderer_port = _free_port(), _free_port()
    token = secrets.token_urlsafe(32)
    env = {
        **os.environ,
        "PUBCAST_DATA_DIR": str(tmp_path / "data"),
        "PUBCAST_ENFORCE_AUTH": "1",
        "PUBCAST_JWT_SECRET": secrets.token_urlsafe(48),
        "PUBCAST_ENABLE_RUST_CAMERA_CONTROL": "1",
        "PUBCAST_CAMERA_CONTROL_TOKEN": token,
        "PUBCAST_RUST_CAMERA_CONTROL_URL": f"ws://127.0.0.1:{renderer_port}",
        "PUBCAST_AUTO_START_RUST_RENDERER": "1",
    }
    base = f"http://127.0.0.1:{http_port}"
    log_path = tmp_path / "host.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(http_port)],
            cwd=ROOT,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            with httpx.Client(base_url=base, timeout=5, trust_env=False) as api:
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        pytest.fail("PubCast exited during startup:\n" + log_path.read_text(encoding="utf-8")[-6000:])
                    try:
                        if api.get("/health").status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.1)
                else:
                    pytest.fail("PubCast did not start:\n" + log_path.read_text(encoding="utf-8")[-6000:])

                password = secrets.token_urlsafe(24) + "A9!"
                setup = api.post("/api/auth/setup", json={
                    "username": "native-director", "password": password, "confirm_password": password,
                })
                assert setup.status_code == 201, setup.text
                bearer = {"Authorization": "Bearer " + setup.json()["access_token"]}

                with websockets.connect(f"ws://127.0.0.1:{renderer_port}") as performer:
                    performer.send(json.dumps({
                        "avatar_id": "running_dog_proof",
                        "timestamp": 1.0,
                        "motion_data": {
                            "Pelvis": {"position": [0, 1.2, 0], "rotation": [0, 0, 0, 1],
                                       "mesh": None, "shape_type": None, "confidence": 1.0},
                        },
                    }))
                    assert json.loads(performer.recv())["ok"] is True

                selected = api.post("/api/switcher/select", headers=bearer,
                                    json={"program": "rust_cam_1", "preview": "rust_cam_2"})
                assert selected.status_code == 200, selected.text
                first = api.get("/api/camera/rust-control/frame", headers=bearer)
                assert first.status_code == 200 and first.headers["x-pubcast-camera-id"] == "rust_cam_1"
                assert first.headers["x-pubcast-frame-path"] == "native-rust-gpu-readback"

                with pw.sync_playwright() as playwright:
                    try:
                        browser = playwright.chromium.launch(
                            executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or None,
                            args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
                        )
                    except pw.Error as exc:
                        pytest.skip("Chromium unavailable for native Director proof: " + str(exc).splitlines()[0])
                    try:
                        context = browser.new_context(viewport={"width": 1400, "height": 900})
                        context.add_init_script(
                            "sessionStorage.setItem('pubcast_token'," + json.dumps(setup.json()["access_token"]) + ");"
                            "sessionStorage.setItem('pubcast_user'," +
                            json.dumps(json.dumps({"username": "native-director", "role": "owner"})) + ");"
                        )
                        page = context.new_page()
                        problems: list[str] = []
                        page.on("pageerror", lambda exc: problems.append(str(exc)))
                        page.goto(base + "/static/director_switcher.html", wait_until="domcontentloaded")
                        page.wait_for_function("""() => {
                          const img=document.querySelector('#programMonitor img');
                          return img && !img.hidden && img.naturalWidth===640 &&
                            document.querySelector('#programSource').textContent.includes('NATIVE RUST GPU FRAME');
                        }""", timeout=30000)
                        assert page.evaluate("remoteViewer.status().program") == "rust_cam_1"

                        assert page.evaluate("cut()") is True
                        page.wait_for_function("remoteViewer.status().program === 'rust_cam_2'", timeout=15000)
                        page.wait_for_function("""() => {
                          const img=document.querySelector('#programMonitor img');
                          return img && !img.hidden && img.naturalWidth===640;
                        }""", timeout=30000)
                        assert problems == []

                        second = api.get("/api/camera/rust-control/frame", headers=bearer)
                        assert second.status_code == 200 and second.headers["x-pubcast-camera-id"] == "rust_cam_2"
                        assert first.headers["x-pubcast-frame-sha256"] != second.headers["x-pubcast-frame-sha256"]
                        assert first.content != second.content

                        desk = context.new_page()
                        desk.goto(base + "/host-line", wait_until="domcontentloaded")
                        desk.locator("#jeremyBtn").click(timeout=20000)
                        stop_motion = Event()

                        def publish_motion():
                            while not stop_motion.is_set():
                                frame = api.post("/api/performance/avatar/receipt_actor/frame", headers=bearer,
                                                 json={"joints": {"Pelvis": [0, 1.2, 0]}, "timestamp": time.time()})
                                assert frame.is_success, frame.text
                                stop_motion.wait(.08)

                        # The owner opens a snapshot while capture is still live. A single frame
                        # may expire before Chromium dispatches the toggle and reads the host.
                        with ThreadPoolExecutor(max_workers=1) as pool:
                            sender = pool.submit(publish_motion)
                            try:
                                deadline = time.monotonic() + 5
                                while time.monotonic() < deadline:
                                    observed = api.get("/api/jeremy/operating-context", headers=bearer).json()
                                    motion = next(row for row in observed["context"]["systems"] if row["system"] == "motion")
                                    if motion["facts"].get("renderer_receipt") == "accepted":
                                        break
                                    time.sleep(.02)
                                assert motion["facts"]["renderer_receipt"] == "accepted"
                                desk.locator("#jeremyOperatingContext > summary").click()
                                pw.expect(desk.locator("#jeremyOperatingContext")).to_contain_text(
                                    "The renderer accepted recent avatar motion."
                                )
                            finally:
                                stop_motion.set()
                            sender.result()
                    finally:
                        browser.close()
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
