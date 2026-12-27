"""Signed-in Director recording, delivery, and restart acceptance."""
import hashlib
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from zipfile import ZipFile

import httpx
import pytest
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


@pytest.fixture
def live_microphone(tmp_path, monkeypatch):
    """An isolated host sound device with no access to a user's audio server."""
    if not (shutil.which("pulseaudio") and shutil.which("pactl") and
            "pulse" in subprocess.check_output(["ffmpeg", "-hide_banner", "-devices"], text=True)):
        yield None  # Use an FFmpeg file input on hosts without PulseAudio.
        return
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    root = tmp_path / "pulse"
    root.mkdir(mode=0o700)
    monkeypatch.setenv("PULSE_RUNTIME_PATH", str(root))
    monkeypatch.setenv("PULSE_STATE_PATH", str(root))
    monkeypatch.setenv("PULSE_SERVER", f"tcp:127.0.0.1:{port}")
    monkeypatch.setenv("PULSE_COOKIE", str(root / "cookie"))
    with (root / "pulse.log").open("w") as log:
        process = subprocess.Popen([
            "pulseaudio", "-n", "--use-pid-file=no", "--exit-idle-time=-1", "--disable-shm",
            "--daemonize=no", "--log-target=stderr",
            "-L", "module-null-sink sink_name=studio rate=48000 channels=2",
            "-L", "module-sine frequency=440 sink=studio",
            "-L", "module-remap-source master=studio.monitor source_name=pubcast",
            "-L", f"module-native-protocol-tcp listen=127.0.0.1 port={port} auth-cookie={root}/cookie",
        ], stderr=log)
        try:
            deadline = time.monotonic() + 12
            while process.poll() is None and time.monotonic() < deadline:
                sources = subprocess.run(["pactl", "list", "short", "sources"], capture_output=True, timeout=4)
                if b"\tpubcast\t" in sources.stdout:
                    break
                time.sleep(.2)
            else:
                pytest.fail("The isolated PulseAudio test device did not start")
            yield "pulse:pubcast"
        finally:
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def test_director_lifecycle(tmp_path, production_browser, live_microphone):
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

        if not live_microphone:
            sample = tmp_path / "live.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=120", str(sample)], check=True)
            api.post("/api/cameras/register", json=dict(source_id="line", name="Line input",
                     location="studio25d", transport="file", endpoint=str(sample))).raise_for_status()
        frame(.2)
        page = login(url)
        page.get_by_label("Recording mode").select_option("data_only")
        page.get_by_title("guest preview", exact=True).wait_for()
        if live_microphone:
            page.get_by_role("button", name="FIND MICROPHONES").click()
            expect(page.locator('datalist option[value="pulse:pubcast"]')).to_have_count(1, timeout=12000)
            page.get_by_label("Host microphone").fill(live_microphone)
        else:
            page.get_by_label("Line input", exact=True).check()
        with page.expect_response("**/api/recording/preflight") as check:
            page.click("#recordBtn")
        if live_microphone:
            assert check.value.request.post_data_json["audio_input"] == live_microphone
            assert any("microphone" in item["output"] for item in check.value.json()["machine"]["outputs"])
        if live_microphone:
            expect(page.locator("[data-confirm-ok]")).to_be_visible()
            device = pulse_connections()
            assert len(device) == 1
        with page.expect_response("**/api/studio/actions/recording.start") as start:
            page.click("[data-confirm-ok]")
        assert start.value.ok, start.value.text()
        sid = start.value.request.post_data_json["session_id"]
        assert not start.value.json()["result"].get("capture_errors"), start.value.json()
        stem = "microphone" if live_microphone else "sound_line"
        folder = tmp_path / "recordings" / sid

        def wait_for_audio(name):
            path = folder / name
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if path.exists() and path.stat().st_size > 48000:
                    return
                time.sleep(.1)
            raise AssertionError(f"No live audio arrived in {name}")

        expect(page.locator("#pauseBtn")).to_be_enabled(timeout=15000)
        wait_for_audio(stem + ".wav")
        meter = page.get_by_role("group", name="Recorded input levels")
        expect(meter).to_contain_text("dBFS", timeout=20000)
        assert frame(.4) == 1
        page.click("#pauseBtn")
        expect(page.locator("#pauseBtn")).to_have_text("RESUME", timeout=20000)
        expect(meter).to_have_text("Audio paused", timeout=5000)
        assert frame(.6) == 0
        if live_microphone:
            assert pulse_connections() == device
            # Deliberate second signal only during Pause. It must never
            # enter the original WAV or reappear at the start of part two.
            marker = subprocess.check_output(["pactl", "load-module", "module-sine",
                                              "frequency=1000", "sink=studio"], text=True).strip()
            time.sleep(.5)
            subprocess.run(["pactl", "unload-module", marker], check=True)
            time.sleep(.2)
        with page.expect_response("**/api/switcher/cut") as cut:
            page.click("#cutBtn")
        assert cut.value.ok
        page.click("#pauseBtn")
        expect(page.locator("#pauseBtn")).to_have_text("PAUSE", timeout=20000)
        wait_for_audio(stem + ".part002.wav")
        expect(meter).to_contain_text("dBFS", timeout=20000)
        if live_microphone:
            assert pulse_connections() == device
        assert frame(.8) == 1
        page.click("#recordBtn")
        with page.expect_response("**/api/studio/actions/recording.stop") as stop:
            page.click("[data-confirm-ok]")
        assert stop.value.ok, stop.value.text()
        record = json.loads((folder / MODE_RECORD_FILE).read_text())
        channel = record["microphone"] if live_microphone else next(
            entry for entry in record["sound"] if entry["source_id"] == "line")
        assert channel["state"] == "recorded" and channel["file"] == stem + ".wav"
        assert channel["report"]["join"]["state"] == "joined", channel
        assert len(channel["report"]["timing"]) == 2
        if live_microphone:
            assert not pulse_connections()
            assert start.value.request.post_data_json["microphone_arm"]
            check_openings(folder / channel["file"], channel["report"])
        assert any(a["name"] == channel["file"] for a in stop.value.json()["result"]["artifacts"])
        scene = viewer(page, sid)
        scene.locator("#program").check()
        scene.locator("#sound").check()
        scene.locator("#master").click()
        expect(scene.locator("#status")).to_have_text("Verified MP4 saved with the take.", timeout=420000)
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
            program = next(item for item in manifest["derived"] if item["source_member"].endswith(".mp4"))
            mov.write_bytes(archive.read(program["path"]))
            original = next(n for n in archive.namelist() if n.startswith("media/") and n.endswith(".wav"))
            assert archive.read(original) == (folder / channel["file"]).read_bytes()

        def streams(path):
            info = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]))
            return {s["codec_type"]: s for s in info["streams"]}

        source, edit = streams(master), streams(mov)
        assert source["video"]["avg_frame_rate"] == "30/1"
        assert abs(float(source["audio"]["duration"]) - int(source["video"]["nb_frames"]) / 30) < 0.025
        for key in ("width", "height", "nb_frames", "avg_frame_rate"):
            assert edit["video"][key] == source["video"][key]
        assert edit["video"]["codec_name"] == "prores"
        assert edit["video"]["pix_fmt"] == "yuv422p10le"
        assert edit["audio"]["codec_name"] == "pcm_s24le"
        assert int(edit["audio"]["nb_frames"]) == int(edit["video"]["nb_frames"]) * 1600
        receipt = json.loads(next(folder.glob("reconstruct_*.json")).read_text())
        assert receipt["verification"]["ffprobe"]["audio"]["codec"] == "aac"
        import numpy as np
        mix = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(master),
                                       "-vn", "-ac", "1", "-ar", "48000", "-f", "s16le", "-"])
        samples = np.frombuffer(mix, dtype="<i2").astype(float)
        track = next(t for t in receipt["sound"] if t["file"] == channel["file"])
        assert len(track["placement"]) == 2, track
        for piece in track["placement"]:
            start_sample = round(piece["at"] * 48000)
            part = samples[start_sample:start_sample + round(piece["length"] * 48000)]
            assert len(part) > 12000
            peak = np.argmax(abs(np.fft.rfft(part * np.hanning(len(part))))) * 48000 / len(part)
            assert abs(peak - 440) < 6 and np.max(abs(part)) > 500, (piece, peak)
        shots = [s["shows"] for s in receipt["stretches"]]
        assert "camera p25d_late_night_host" in shots and "camera p25d_late_night_guest" in shots, shots
        page.close()
        process.kill()
        process.wait()
    with host(tmp_path) as (_, url, _):
        page = login(url)
        scene = viewer(page, sid)
        scene.locator("#sound").check()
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


def test_control_room_recorded_audio_after_reload(tmp_path, production_browser, live_microphone):
    """The second operator console must recover a running take and its real file levels."""
    password = secrets.token_urlsafe(24)
    with host(tmp_path) as (api, url, _):
        account = api.post("/api/auth/setup", json={"username": "director", "password": password,
                                                     "confirm_password": password}).raise_for_status().json()
        api.headers["Authorization"] = "Bearer " + account["access_token"]
        source = "p25d_late_night_host"
        if live_microphone:
            camera = dict(transport="virtual", endpoint="virtual://" + source, tags=["virtual", "studio25d", "late_night"])
        else:
            source = "line"
            sample = tmp_path / "line.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=120", str(sample)], check=True)
            camera = dict(transport="file", endpoint=str(sample))
        api.post("/api/cameras/register", json=dict(source_id=source, name="Host", location="studio25d",
                                                   **camera)).raise_for_status()
        preview = "p25d_late_night_guest"
        api.post("/api/cameras/register", json=dict(source_id=preview, name="Guest", location="studio25d",
                                                   transport="virtual", endpoint="virtual://" + preview,
                                                   tags=["virtual", "studio25d", "late_night"])).raise_for_status()
        api.post("/api/switcher/select", json={"program": source, "preview": preview}).raise_for_status()
        page = production_browser.new_page(viewport={"width": 1440, "height": 1000})
        page.set_default_timeout(45000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(url + "/login?next=/static/control_room.html")
        page.fill("#loginUser", "director")
        page.fill("#loginPass", password)
        page.click("#loginBtn")
        page.wait_for_url(url + "/static/control_room.html")
        recorder = page.locator('[data-station="recorder"]')
        recorder.click()
        page.get_by_label("Recording mode").select_option("data_only")
        if live_microphone:
            page.get_by_label("Host microphone").fill(live_microphone)
            page.locator("#tRec").click()
            expect(page.locator("[data-confirm-cancel]")).to_be_visible()
            assert pulse_connections()
            with page.expect_response("**/api/recording/arm-microphone") as release:
                page.locator("[data-confirm-cancel]").click()
            assert release.value.ok and not pulse_connections()
            assert not list((tmp_path / "recordings").glob("*/microphone*.wav"))
        page.locator("#tRec").click()
        with page.expect_response("**/api/studio/actions/recording.start") as start:
            page.locator("[data-confirm-ok]").click()
        assert start.value.ok, start.value.text()
        sid = start.value.request.post_data_json["session_id"]
        meter = page.get_by_role("group", name="Recorded input levels")
        expect(meter).to_contain_text("dBFS", timeout=25000)
        page.reload()
        recorder.click()
        expect(page.locator("#rec-active-id")).to_have_text(sid, timeout=15000)
        expect(meter).to_contain_text("dBFS", timeout=25000)
        expect(page.get_by_label("Host microphone")).to_be_disabled()
        pause = page.locator("#operatorPause")
        timer = page.locator("#rec-active-timer")
        pause.click()
        expect(pause).to_have_text("RESUME", timeout=15000)
        expect(timer).to_contain_text("Active ")
        page.wait_for_timeout(350)
        frozen, age = timer.inner_text().split(" · ")
        page.reload()
        recorder.click()
        expect(pause).to_have_text("RESUME", timeout=15000)
        page.evaluate("() => {const original=Date.now.bind(Date); Date.now=()=>original()+3600000}")
        expect(timer).to_contain_text(frozen)
        expect(timer).not_to_contain_text(age, timeout=5000)
        assert timer.inner_text().startswith(frozen + " · Take age 00:00:")
        pause.click()
        expect(pause).to_have_text("PAUSE", timeout=15000)
        expect(timer).not_to_contain_text(frozen, timeout=5000)
        expect(timer).to_contain_text("Active 00:00:")
        page.locator("#rec-active-panel").get_by_text("STOP", exact=True).click()
        with page.expect_response("**/api/studio/actions/recording.stop") as stop:
            page.locator("[data-confirm-ok]").click()
        assert stop.value.ok, stop.value.text()
        result = stop.value.json()["result"]
        assert result["session_id"] == sid and result["state"] == "stopped"
        folder = tmp_path / "recordings" / sid
        mode = json.loads((folder / MODE_RECORD_FILE).read_text())
        edit = json.loads((folder / "session.json").read_text())
        assert mode["paused_seconds"] > 0
        assert mode["active_seconds"] == pytest.approx(mode["stopped_at"] - mode["paused_seconds"], abs=.002)
        assert edit["duration"] == pytest.approx(mode["active_seconds"], abs=.001)
        assert result["active_seconds"] == pytest.approx(edit["duration"], abs=.001)
        assert any(a["name"].endswith(".wav") and a["size_bytes"] > 48000 for a in result["artifacts"])
        expect(meter).to_have_text("")
        assert not errors
        page.close()

def check_openings(path, report):
    """Decode each opening independently of the capture clock and the meter."""
    import numpy as np
    pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path),
                                   "-ac", "1", "-ar", "48000", "-f", "s16le", "-"])
    samples = np.frombuffer(pcm, dtype="<i2").astype(float)
    # A 100 ms window slid in 50 ms hops catches any sustained paused tone.
    for i in range(0, len(samples) - 4800, 2400):
        spectrum = np.abs(np.fft.rfft(samples[i:i + 4800] * np.hanning(4800)))
        assert spectrum[100] < spectrum[44] * .05, "Paused audio leaked into the take"
    offset = 0
    assert report["media_seconds"] >= report["recorded_seconds"] - .15, report
    for piece in report["timing"]:
        assert piece["anchored"] == "measured" and piece["startup_seconds"] < .1, piece
        opening = samples[offset:offset + 4800]
        assert len(opening) == 4800 and np.max(np.abs(opening[:480])) > 500
        hz = np.argmax(np.abs(np.fft.rfft(opening * np.hanning(4800)))) * 10
        assert hz == 440
        offset += round(piece["media_seconds"] * 48000)

def pulse_connections():
    def rows(kind):
        return [row.split("\t") for row in subprocess.check_output(
            ["pactl", "list", "short", kind], text=True).splitlines()]
    source = next(row[0] for row in rows("sources") if row[1] == "pubcast")
    return {row[0] for row in rows("source-outputs") if row[1] == source}
