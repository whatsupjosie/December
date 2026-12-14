"""The Control Room's "Preview first 30 s" and "Check this clip": the browser's slicing
(static/clip_check.js, run here in node) feeding the server routes (modules/clip_check_routes.py)."""
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.media_intake_routes import create_media_intake_router

pytestmark = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("node")),
                                reason="ffmpeg and node required")
SCRIPT = Path(__file__).resolve().parents[1] / "static" / "clip_check.js"
SLICE = """
const fs = require('fs'), {buildSample} = require(process.argv[1]);
(async () => {
  const file = new Blob([fs.readFileSync(process.argv[2])]);
  const sample = await buildSample(file, {duration: Number(process.argv[4])});
  fs.writeFileSync(process.argv[3], Buffer.from(await sample.body.arrayBuffer()));
})();
"""


def _make(path, seconds, *extra):
    subprocess.run(["ffmpeg", "-y", "-v", "error",
                    "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=24:duration={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
                    "-b:v", "1M", "-pix_fmt", "yuv420p", "-shortest", *extra, str(path)], check=True)
    return path


def _slice(source, out, duration=0):
    subprocess.run(["node", "-e", SLICE, str(SCRIPT), str(source), str(out), str(duration)], check=True)
    return out.read_bytes()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("PUBCAST_ENFORCE_AUTH", raising=False)
    app = FastAPI()
    app.include_router(create_media_intake_router(base_dir=tmp_path / "data"))
    with TestClient(app) as test_client:
        yield test_client


def _post(client, step, data, name):
    return client.post(f"/api/media/clip/{step}", content=data,
                       headers={"Content-Type": "application/octet-stream", "X-Filename": quote(name)})


def _nothing_left(tmp_path):
    return not [p for p in (tmp_path / "data").rglob("*") if p.is_file()]


@pytest.mark.parametrize("name,extra", [
    ("phone take.mov", ["-c:v", "libx264", "-preset", "ultrafast"]),                        # index at the end
    ("web.mp4", ["-c:v", "libx264", "-preset", "ultrafast", "-movflags", "+faststart"]),  # index at the front
    ("fragmented.mp4", ["-c:v", "libx264", "-preset", "ultrafast", "-g", "48",
                        "-movflags", "frag_keyframe+empty_moov"]),
])
def test_a_slice_previews_as_the_first_thirty_seconds(client, tmp_path, name, extra):
    source = _make(tmp_path / name, 180, *extra)
    sample = _slice(source, tmp_path / "sample.bin", duration=180)
    assert len(sample) < source.stat().st_size * 0.6
    response = _post(client, "preview", sample, name)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "video/mp4"
    assert 29 <= float(response.headers["x-sample-seconds"]) <= 30.5
    assert response.headers["x-has-audio"] == "1" and response.headers["x-has-video"] == "1"
    assert _nothing_left(tmp_path)


def test_webm_slice_previews(client, tmp_path):
    source = _make(tmp_path / "studio take.webm", 180, "-c:v", "libvpx", "-deadline", "realtime",
                   "-cpu-used", "8", "-c:a", "libvorbis")
    sample = _slice(source, tmp_path / "sample.bin", duration=180)
    assert len(sample) < source.stat().st_size * 0.6
    response = _post(client, "preview", sample, "studio take.webm")
    assert response.status_code == 200, response.text
    assert float(response.headers["x-sample-seconds"]) >= 29


def test_sound_only_file_previews(client, tmp_path):
    source = tmp_path / "vocal.m4a"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=duration=8", str(source)], check=True)
    response = _post(client, "preview", source.read_bytes(), "vocal.m4a")
    assert response.status_code == 200, response.text
    assert response.headers["x-has-video"] == "0" and response.headers["x-has-audio"] == "1"


def test_check_reports_on_the_whole_clip_and_keeps_nothing(client, tmp_path):
    source = _make(tmp_path / "Josie's café take.mp4", 6, "-c:v", "libx264", "-preset", "ultrafast")
    response = _post(client, "check", source.read_bytes(), source.name)
    assert response.status_code == 200, response.text
    body = response.json()
    assert "technical pass on" in body["report"] and body["result"]["format"]["duration_s"] >= 5.9
    assert _nothing_left(tmp_path)


def test_refusals_are_plain(client, tmp_path, monkeypatch):
    assert _post(client, "preview", b"hello", "notes.txt").status_code == 415
    assert _post(client, "check", b"not a video", "broken.mp4").status_code == 422
    assert _post(client, "preview", b"", "empty.mp4").status_code == 400
    assert _nothing_left(tmp_path)
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    assert _post(client, "check", b"x", "a.mp4").status_code == 401


def test_without_ffmpeg_it_says_so(client, monkeypatch):
    from modules import clip_analysis
    assert client.get("/api/media/clip/ready").json() == {"ffmpeg": True}
    monkeypatch.setattr(clip_analysis, "tool", lambda name: "")
    assert client.get("/api/media/clip/ready").json() == {"ffmpeg": False}
    response = _post(client, "check", b"x", "a.mp4")
    assert response.status_code == 503 and "FFmpeg is not installed" in response.json()["detail"]


def test_the_host_lets_a_large_clip_through():
    source = (SCRIPT.parents[1] / "main.py").read_text(encoding="utf-8")
    assert '("/api/media/clip/preview", 256 * 1024 * 1024)' in source
    assert '("/api/media/clip/check", 2 * 1024 ** 3)' in source
