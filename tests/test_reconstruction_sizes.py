"""Reconstruction picture sizes: 720p, 1080p, 1440p and 2160p, end to end through FFmpeg, without a browser.

The browser drawing is replaced here by a stand-in that hands back solid frames at the size the render host was told;
everything else is the real reconstruct(): the request check, how the size reaches the render host, how many frames
go per trip, the real FFmpeg encode, and the size check on the finished file. Whether the studio's picture is drawn
sharply at each size is checked by tests/test_production25d_render_scale.cjs (drawing calls) and, where a browser can
run, by tests/test_reconstruction_e2e.py (pixels).
"""
from __future__ import annotations

import asyncio
import base64
import gzip
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
    pytest.skip("ffmpeg/ffprobe not available", allow_module_level=True)

from modules import reconstruction as rc  # noqa: E402

PACKAGES = {"late_night": {"cameras": [{"id": "wide", "center": [0.5, 0.5], "zoom": 1}], "performers": []}}


_FRAMES: dict = {}


def _still(width: int, height: int, fmt: str) -> bytes:
    """One solid frame of that size, as the browser would hand it back (JPEG for standard, PNG for master)."""
    key = (width, height, fmt)
    if key not in _FRAMES:
        _FRAMES[key] = subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", f"color=c=0x285aa0:s={width}x{height}",
             "-frames:v", "1", "-f", "image2pipe", "-c:v", "mjpeg" if fmt == "jpeg" else "png", "-"],
            capture_output=True, check=True, timeout=60).stdout
    return _FRAMES[key]


class StandInHost:
    """Plays the render host's part: remembers the size it was prepared at and draws frames of that size."""
    calls: list = []
    wrong_size = False

    def __init__(self, browser=None):
        self.browser_info = {"source": "stand-in"}
        self.version = "stand-in"
        self.console, self.packages, self._prepared, self.size = [], PACKAGES, None, None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return None

    async def prepare(self, stage, size=rc.DEFAULT_SIZE):
        self.size = rc.SIZES[size]
        self._prepared = size
        StandInHost.calls.append(("prepare", size))
        return {"package": stage.get("package"), "width": self.size[0], "height": self.size[1]}

    async def render(self, frames, *, fmt, quality):
        StandInHost.calls.append(("render", len(frames)))
        w, h = self.size
        if StandInHost.wrong_size:
            w, h = 1280, 720
        data = base64.b64encode(_still(w, h, fmt)).decode()
        return [{"stamp": f["stamp"], "data": data, "notes": []} for f in frames]


def _take(folder: Path, seconds: float = 1.0) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    stage = {"package": "late_night", "performers": []}
    lines = [{"header": True, "schema": "pubcast-show-data/1", "session_id": "size_take", "utc_origin": 1000.0,
              "program": "p25d_late_night_wide"},
             {"t": 0.0, "kind": "performance.frame", "data": {"stage": stage}},
             {"t": seconds / 2, "kind": "performance.frame", "data": {"stage": stage}},
             {"footer": True, "closed_utc": 1000.0 + seconds}]
    with gzip.open(folder / "show_data.jsonl.gz", "wt", encoding="utf-8") as out:
        for line in lines:
            out.write(json.dumps(line) + "\n")
    return folder


@pytest.fixture
def stand_in(monkeypatch):
    StandInHost.calls, StandInHost.wrong_size = [], False
    monkeypatch.setattr(rc, "RenderHost", StandInHost)
    return StandInHost


def _size(path: Path):
    out = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                              "stream=width,height", "-of", "json", str(path)], timeout=60))
    s = out["streams"][0]
    return s["width"], s["height"]


@pytest.mark.parametrize("size,expected,per_trip", [("720p", (1280, 720), 12), ("1080p", (1920, 1080), 5),
                                                     ("1440p", (2560, 1440), 3), ("2160p", (3840, 2160), 1)])
def test_each_size_makes_a_file_of_that_size(tmp_path, stand_in, size, expected, per_trip):
    take = _take(tmp_path / "take")
    manifest = asyncio.run(rc.reconstruct(take, rc.Request(fps=24, size=size, audio="none")))
    path = take / manifest["file"]
    assert _size(path) == expected
    assert manifest["request"]["size"] == size and (manifest["request"]["width"], manifest["request"]["height"]) == expected
    assert manifest["frames"] == 24
    assert ("prepare", size) in stand_in.calls
    trips = [n for kind, n in stand_in.calls if kind == "render"]
    assert max(trips) == per_trip and sum(trips) == 24      # bigger frames go fewer to a trip; none are lost
    assert path.name == ("reconstruct_program_001.mp4" if size == "720p" else f"reconstruct_program_{size}_001.mp4")


def test_a_file_of_the_wrong_size_is_not_added_to_the_take(tmp_path, stand_in):
    stand_in.wrong_size = True
    take = _take(tmp_path / "take")
    with pytest.raises(rc.ReconstructionError) as err:
        asyncio.run(rc.reconstruct(take, rc.Request(fps=24, size="1080p", audio="none")))
    # FFmpeg is told the size by the frames themselves, so a host that drew the wrong size is caught on the file.
    assert "picture is 1280x720, expected 1920x1080" in str(err.value)
    assert not list(take.glob("reconstruct_*.mp4"))


def test_left_out_the_size_is_720p_as_before():
    assert rc.Request().checked().size == "720p"
    with pytest.raises(rc.ReconstructionError, match="size must be one of"):
        rc.Request(size="4k").checked()


def test_the_api_takes_a_size_and_refuses_an_unknown_one():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from modules import route_security
    from modules.reconstruction_routes import create_reconstruction_router

    class Service:
        submitted = []

        def capabilities(self):
            return {}

        def submit(self, session_id, req, *, actor):
            req = req.checked()                 # as ReconstructionService.submit does
            Service.submitted.append(req)
            return {"job_id": "j", "request": {"size": req.size}}

    app = FastAPI()
    app.include_router(create_reconstruction_router(Service()))
    app.dependency_overrides = {}
    for dep in list(_role_dependencies(create_reconstruction_router)):
        app.dependency_overrides[dep] = lambda: {"user_id": "owner"}
    client = TestClient(app)
    ok = client.post("/api/recording/s1/reconstruct", json={"camera": "program", "size": "1440p"})
    assert ok.status_code == 200, ok.text
    assert Service.submitted[-1].size == "1440p"
    bad = client.post("/api/recording/s1/reconstruct", json={"camera": "program", "size": "8k"})
    assert bad.status_code == 400 and "size must be one of" in bad.text


def _role_dependencies(factory):
    """The role checks the router's routes depend on, so the test can stand in for a signed-in owner."""
    from fastapi.routing import APIRoute
    router = factory(type("S", (), {"capabilities": lambda self: {}})())
    for route in router.routes:
        if isinstance(route, APIRoute):
            for dep in route.dependant.dependencies:
                yield dep.call


def _bars(width: int, height: int, fmt: str) -> bytes:
    """Three bars of known color (red, a skin tone, a green), as the browser would hand them back."""
    key = ("bars", width, height, fmt)
    if key not in _FRAMES:
        third = width // 3
        graph = (f"color=c=0xff0000:s={third}x{height}[a];color=c=0xe0ac8c:s={third}x{height}[b];"
                 f"color=c=0x1e8c3c:s={width - 2 * third}x{height}[c];[a][b][c]hstack=inputs=3")
        _FRAMES[key] = subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", graph, "-frames:v", "1", "-f", "image2pipe",
             "-q:v", "1", "-c:v", "mjpeg" if fmt == "jpeg" else "png", "-"],
            capture_output=True, check=True, timeout=60).stdout
    return _FRAMES[key]


@pytest.mark.parametrize("quality", ["standard", "master"])
@pytest.mark.parametrize("size", ["720p", "1080p"])
def test_colors_play_back_as_they_were_drawn(tmp_path, stand_in, monkeypatch, quality, size):
    async def render(self, frames, *, fmt, quality):
        data = base64.b64encode(_bars(*self.size, fmt)).decode()
        return [{"stamp": f["stamp"], "data": data, "notes": []} for f in frames]
    monkeypatch.setattr(StandInHost, "render", render)
    take = _take(tmp_path / "take")
    manifest = asyncio.run(rc.reconstruct(take, rc.Request(fps=24, size=size, audio="none", quality=quality)))
    path = take / manifest["file"]
    tags = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                               "stream=color_space,color_primaries,color_transfer,color_range",
                                               "-of", "json", str(path)], timeout=60))["streams"][0]
    assert tags == {"color_space": "bt709", "color_primaries": "bt709", "color_transfer": "bt709", "color_range": "tv"}
    w, h = rc.SIZES[size]
    # Decoded the way a player reads an HD file: the BT.709 matrix, video range.
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-frames:v", "1", "-vf",
                          "scale=in_color_matrix=bt709:in_range=tv,format=rgb24", "-f", "rawvideo", "-"],
                         capture_output=True, check=True, timeout=60).stdout
    for x, want in [(w // 6, (255, 0, 0)), (w // 2, (224, 172, 140)), (w * 5 // 6, (30, 140, 60))]:
        i = ((h // 2) * w + x) * 3
        got = tuple(raw[i:i + 3])
        assert all(abs(g - e) <= 6 for g, e in zip(got, want)), f"{quality} {size}: drawn {want}, plays back {got}"


def test_reading_the_file_back_does_not_freeze_the_studio(tmp_path, stand_in, monkeypatch):
    """The whole-file checks take minutes on a long 4K take; the server must keep answering while they run."""
    import time
    real = rc.decode_check

    def slow_decode(path, seconds=0.0):
        time.sleep(1.0)                      # stands in for a long read of the file
        return real(path, seconds)
    monkeypatch.setattr(rc, "decode_check", slow_decode)
    ticks = []

    async def both():
        async def ticker():
            while True:
                ticks.append(time.monotonic())
                await asyncio.sleep(0.05)
        t = asyncio.create_task(ticker())
        try:
            return await rc.reconstruct(_take(tmp_path / "take"), rc.Request(fps=24, size="1080p", audio="none"))
        finally:
            t.cancel()
    manifest = asyncio.run(both())
    assert manifest["frames"] == 24
    gaps = [b - a for a, b in zip(ticks, ticks[1:])]
    assert max(gaps) < 0.5, f"the server stood still for {max(gaps):.2f} s"


def test_a_read_back_that_runs_out_of_time_refuses_the_file_cleanly(tmp_path, stand_in, monkeypatch):
    monkeypatch.setattr(rc, "decode_check", lambda path, seconds=0.0: {"ok": False, "errors": "reading the whole file back took longer than 3600 seconds"})
    take = _take(tmp_path / "take")
    with pytest.raises(rc.ReconstructionError, match="took longer than 3600 seconds"):
        asyncio.run(rc.reconstruct(take, rc.Request(fps=24, size="1080p", audio="none")))
    assert not list(take.glob("reconstruct_*.mp4"))                # nothing added to the take
    assert list(take.glob(".reconstruct_*.rejected.mp4"))          # the refused file is kept aside, not deleted
