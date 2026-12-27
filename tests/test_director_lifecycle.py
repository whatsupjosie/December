"""Signed-in Director recording, delivery, and restart acceptance."""
import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from zipfile import ZipFile

import httpx
from playwright.sync_api import expect

from modules.cameras import create_default_cameras
from modules.recording import create_recording_service
from modules.recording_modes import MODE_RECORD_FILE
from tests.test_production25d_browser import ROOT, production_browser


@contextmanager
def host(root):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = dict(os.environ, PUBCAST_DATA_DIR=str(root), PUBCAST_ENFORCE_AUTH="1",
               PUBCAST_JWT_SECRET=secrets.token_urlsafe(48))
    with (root / "host.log").open("a") as log, httpx.Client(base_url=url, trust_env=False, timeout=15) as api:
        process = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1",
                                    "--port", str(port)], cwd=ROOT, env=env, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 60
            while process.poll() is None and time.monotonic() < deadline:
                try:
                    if api.get("/health").is_success:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(.2)
            else:
                raise AssertionError((root / "host.log").read_text()[-1500:])
            yield api, url, process
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def test_director_lifecycle(tmp_path, production_browser):
    password = secrets.token_urlsafe(24)
    errors = []

    def login(url):
        page = production_browser.new_page(viewport={"width": 1600, "height": 1100})
        page.set_default_timeout(60000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script("Object.defineProperty(window, 'showSaveFilePicker', {value:undefined})")
        page.goto(url + "/login?next=/static/director_switcher.html")
        page.fill("#loginUser", "director")
        page.fill("#loginPass", password)
        page.click("#loginBtn")
        page.wait_for_url(url + "/static/director_switcher.html")
        return page

    def viewer(page, sid):
        page.click("#openTakeLibrary")
        page.get_by_label("Recording session").select_option(sid)
        page.locator("#operatorTakeLibrary summary").click()
        page.get_by_role("button", name="Inspect recorded scene").click()
        scene = page.frame_locator("#operatorTakeLibrary iframe")
        expect(scene.locator("#master")).to_be_enabled(timeout=90000)
        return scene

    def download(page, button, name):
        with page.expect_download(timeout=120000) as event:
            button.click()
        path = tmp_path / name
        event.value.save_as(path)
        return path

    # Separate multitrack fixture crosses the old ZIP threshold without
    # touching the take recorded or reopened by Director.
    recordings = create_recording_service(tmp_path, create_default_cameras())
    multitrack = recordings.start_session("large-audio", ["wide_shot"], profile_id="audio_only",
                                         operator="director", countdown_seconds=0)
    originals = {}
    for name, frequency in (("voice.wav", 330), ("room.wav", 110)):
        track = recordings._session_dir(multitrack.session_id) / name
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        f"sine=frequency={frequency}:sample_rate=48000:duration=710",
                        "-ac", "2", str(track)], check=True)
        originals[name] = recordings.register_artifact(multitrack.session_id, track).sha256
    recordings.stop_session(multitrack.session_id)

    with host(tmp_path) as (api, url, process):
        owner = api.post("/api/auth/setup", json={"username": "director", "password": password,
                                                 "confirm_password": password}).raise_for_status().json()
        api.headers["Authorization"] = "Bearer " + owner["access_token"]
        for shot in ("host", "guest"):
            source = "p25d_late_night_" + shot
            api.post("/api/cameras/register", json=dict(source_id=source, name=shot, location="studio25d",
                     transport="virtual", endpoint="virtual://" + source,
                     tags=["virtual", "studio25d", "late_night"])).raise_for_status()
        api.post("/api/switcher/select", json=dict(program="p25d_late_night_host",
                                                   preview="p25d_late_night_guest")).raise_for_status()

        def frame(x):
            response = api.put("/api/performance/frame", json={"package": "late_night", "performers": [
                {"id": "p25d-late_night-performer-1", "avatar": "female", "position": [x, .8]}]})
            return response.raise_for_status().json()["takes_recording"]

        frame(.2)
        page = login(url)
        page.get_by_label("Recording mode").select_option("data_only")
        page.get_by_title("guest preview", exact=True).wait_for()
        page.click("#recordBtn")
        with page.expect_response("**/api/studio/actions/recording.start") as start:
            page.click("[data-confirm-ok]")
        assert start.value.ok, start.value.text()
        sid = start.value.request.post_data_json["session_id"]
        expect(page.locator("#pauseBtn")).to_be_enabled()
        assert frame(.4) == 1
        page.click("#pauseBtn")
        expect(page.locator("#pauseBtn")).to_have_text("RESUME")
        assert frame(.6) == 0
        with page.expect_response("**/api/switcher/cut") as cut:
            page.click("#cutBtn")
        assert cut.value.ok
        page.click("#pauseBtn")
        expect(page.locator("#pauseBtn")).to_have_text("PAUSE")
        assert frame(.8) == 1
        page.click("#recordBtn")
        with page.expect_response("**/api/studio/actions/recording.stop") as stop:
            page.click("[data-confirm-ok]")
        assert stop.value.ok, stop.value.text()
        folder = tmp_path / "recordings" / sid
        mode = folder / MODE_RECORD_FILE
        record = json.loads(mode.read_text())
        sample = folder / "fixture.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "sine=frequency=440:duration=2", str(sample)], check=True)
        record["sound"] = [{"file": sample.name, "source_id": "test"}]
        mode.write_text(json.dumps(record))
        scene = viewer(page, sid)
        scene.locator("#program").check()
        scene.locator("#sound").check()
        scene.locator("#master").click()
        expect(scene.locator("#status")).to_have_text("Verified MP4 saved with the take.", timeout=180000)
        master = download(page, scene.locator("#master-download"), "program.mp4")
        page.get_by_label("Export format", exact=True).select_option("mov")
        bundle = download(page, page.get_by_role("button", name="EXPORT ZIP", exact=True), "take.zip")
        with ZipFile(bundle) as archive:
            manifest = json.loads(archive.read("EXPORT_MANIFEST.json"))
            for member, spec in manifest["files"].items():
                assert hashlib.sha256(archive.read(member)).hexdigest() == spec["sha256"]
            assert any(archive.read(n) == master.read_bytes() for n in archive.namelist() if n.startswith("media/"))
            assert not manifest["warnings"]
            mov = tmp_path / "edit.mov"
            mov.write_bytes(archive.read(next(n for n in archive.namelist() if n.endswith(".mov"))))

        def streams(path):
            info = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]))
            return {s["codec_type"]: s for s in info["streams"]}

        source, edit = streams(master), streams(mov)
        assert source["video"]["avg_frame_rate"] == "30/1"
        for key in ("width", "height", "nb_frames", "avg_frame_rate"):
            assert edit["video"][key] == source["video"][key]
        assert edit["video"]["codec_name"] == "prores"
        assert edit["video"]["pix_fmt"] == "yuv422p10le"
        assert edit["audio"]["codec_name"] == "pcm_s24le"
        receipt = json.loads(next(folder.glob("reconstruct_*.json")).read_text())
        assert receipt["verification"]["ffprobe"]["audio"]["codec"] == "aac"
        shots = [s["shows"] for s in receipt["stretches"]]
        assert "camera p25d_late_night_host" in shots and "camera p25d_late_night_guest" in shots, shots
        page.close()
        process.kill()
        process.wait()
    with host(tmp_path) as (_, url, _):
        page = login(url)
        scene = viewer(page, sid)
        scene.locator("#play").click()
        expect(scene.locator("#status")).to_contain_text("recorded updates played", timeout=30000)
        reopened = download(page, scene.locator("#master-download"), "reopened.mp4")
        assert master.read_bytes() == reopened.read_bytes()
        page.get_by_label("Recording session").select_option(multitrack.session_id)
        page.get_by_label("Export format", exact=True).select_option("wav")
        large = download(page, page.get_by_role("button", name="EXPORT ZIP", exact=True), "tracks.zip")
        assert large.stat().st_size > 256 * 1024 ** 2
        with ZipFile(large) as archive:
            index = json.loads(archive.read("EXPORT_MANIFEST.json"))
            assert not index["warnings"]
            tracks = {}
            for member, spec in index["files"].items():
                with archive.open(member) as source:
                    digest = hashlib.file_digest(source, "sha256").hexdigest()
                assert digest == spec["sha256"]
                if member.startswith("media/"):
                    tracks[member.split("_", 1)[1]] = digest
            assert tracks == originals
        page.close()
    assert not errors
