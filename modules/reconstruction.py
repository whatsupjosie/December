# PubCast AI — reconstruction.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""Turn a recorded take's show data back into pictures, from any camera.

A take's show data (modules/recording_modes.py) holds every camera cut, with its dissolve, and
every performer frame (modules/performance_capture.py): where each performer stood, how they
moved, their mouth weight, their gestures, the graphics on screen and the set. This module replays
it, frame by frame on a fixed time step, through the live 2.5D studio's own drawing code
(static/production25d_core.js, static/production25d_renderer.js, static/world_walk_glb.js),
loaded unchanged into a headless browser (modules/render_host/), and encodes what it draws with
FFmpeg, together with the take's recorded sound.

Cameras:
  "program"                follow the switcher, cuts and dissolves as they happened;
  a 2.5D source id          one camera for the whole take, e.g. "p25d_late_night_guest";
  {"center": [x, y], "zoom": z}   a camera that never existed live: any framing of the stage.

Nothing is invented. A stretch where Program was on a camera this renderer cannot draw (a real
camera, a phone) is black and named in the manifest; so is time before the first performer frame.
The output file is checked with ffprobe and a full decode before it is added to the take.

The browser is only needed here, never at startup. It is found, not installed: set
PUBCAST_RENDER_BROWSER to a Chrome/Chromium/Edge executable, or let Playwright use Microsoft Edge
on Windows, Google Chrome, or its own Chromium.
"""
from __future__ import annotations

import asyncio
import base64
import bisect
import hashlib
import json
import logging
import math
import mimetypes
import os
import shutil
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from modules.recording import RecordingArtifact, delivery_version
from modules.recording_modes import (SHOW_DATA_FILE, checked_show_data,
                                     place_audio_pieces, read_mode_record)
from . import child_lifetime

logger = logging.getLogger("pubcast.reconstruction")

REPO = Path(__file__).resolve().parent.parent
STATIC_DIR = REPO / "static"
HOST_DIR = Path(__file__).resolve().parent / "render_host"
ORIGIN = "http://pubcast-render.invalid"
RENDERER_FILES = ("static/production25d_core.js", "static/performance_influence.js",
                  "static/glb_bind_pose_repair.js", "static/production25d_renderer.js", "static/world_walk_glb.js",
                  "static/studio_seat_animation.mjs", "static/studio_live_pose.js", "static/alpha_energy_materials.js",
                  "static/vendor/three-0.160.0/build/three.module.js",
                  "static/vendor/three-0.160.0/examples/jsm/loaders/GLTFLoader.js",
                  "static/vendor/three-0.160.0/examples/jsm/utils/SkeletonUtils.js",
                  "modules/render_host/webkit_worker.js", "modules/render_host/webkit_window.py",
                  "modules/webkit_reconstruction.py", "modules/render_host/reconstruct.html", "modules/render_host/reconstruct.js")
BUNDLED_AVATAR_URLS = {"/assets/pete_avatar_pubcast_v56.glb": "pete_avatar_pubcast_v56.glb"}
DEFAULT_AVATAR_URLS = {"female": "/static/world/test_avatars/WalkingGirl.glb",
                       "male": "/static/world/test_avatars/MakeHuman_Male.glb"}
STUDIO25D_PREFIX = "p25d_"
FPS_CHOICES = (24, 25, 30)
# Picture sizes. Each one is the studio's 1280x720 picture drawn at more pixels, not stretched afterwards.
SIZES = {"720p": (1280, 720), "1080p": (1920, 1080), "1440p": (2560, 1440), "2160p": (3840, 2160)}
DEFAULT_SIZE = "720p"
BATCH = 12                    # frames per trip to the browser at 720p; fewer at bigger sizes, so a trip stays the same size
QUALITY = {"standard": {"format": "jpeg", "quality": 0.95, "preset": "veryfast", "crf": 18},
           "master": {"format": "png", "quality": 1.0, "preset": "medium", "crf": 14}}
BROWSER_ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
                "--disable-background-timer-throttling", "--disable-renderer-backgrounding"]
SCHEMA = "pubcast.reconstruction/1"

CameraSpec = Union[str, Dict[str, Any]]


class ReconstructionError(RuntimeError):
    """A reconstruction that cannot be done, with the reason in words."""


# ---------------------------------------------------------------------------------------------------------
# Reading the take
# ---------------------------------------------------------------------------------------------------------
@dataclass
class Cut:
    t: float                                  # show time (seconds from the show data header)
    source_id: Optional[str]
    dissolve_s: float = 0.0
    previous: Optional[str] = None


@dataclass
class ShowTimeline:
    """Everything reconstruction needs from show_data.jsonl.gz, on the show data's own clock."""
    header: Dict[str, Any]
    end_t: float
    pauses: List[Tuple[float, float]]
    cuts: List[Cut]
    stage_t: List[float]
    stages: List[Dict[str, Any]]
    gestures: List[Tuple[float, Dict[str, Any]]]
    complete: bool
    notes: List[str] = field(default_factory=list)
    mixes: List[Tuple[float, Dict[str, Any]]] = field(default_factory=list)   # (show time, Program mix)
    # Gestures and scene resets share one ordered stream. Separate lists would
    # lose whether a new cue came before or after a reset at the same timestamp.
    animation_events: List[Tuple[float, Dict[str, Any]]] = field(default_factory=list)

    @classmethod
    def read(cls, path: Path) -> "ShowTimeline":
        header: Optional[Dict[str, Any]] = None
        footer: Optional[Dict[str, Any]] = None
        pauses: List[Tuple[float, Optional[float]]] = []
        cuts: List[Cut] = []
        stage_t: List[float] = []
        stages: List[Dict[str, Any]] = []
        gestures: List[Tuple[float, Dict[str, Any]]] = []
        animation_events: List[Tuple[float, Dict[str, Any]]] = []
        mixes: List[Tuple[float, Dict[str, Any]]] = []
        last_t = 0.0
        for entry in checked_show_data(path):
            if entry.get("header"):
                header = entry
                continue
            if entry.get("footer"):
                footer = entry
                continue
            t = float(entry.get("t", 0.0))
            last_t = max(last_t, t)
            kind, data = entry.get("kind"), entry.get("data") or {}
            if kind == "camera.switch" and data.get("destination") == "program":
                how = data.get("transition") or {}
                dissolve = how.get("duration_ms", 0) / 1000.0 if how.get("type") == "dissolve" else 0.0
                cuts.append(Cut(t, data.get("source_id"), dissolve, data.get("previous_source_id")))
            elif kind == "performance.frame":
                stage = data.get("stage")
                if isinstance(stage, dict):
                    stage_t.append(t)
                    stages.append(stage)
                for g in data.get("gestures") or []:
                    gestures.append((t, g))
                    animation_events.append((t, {"kind": "gesture", "data": g}))
                control = data.get("control")
                if isinstance(control, dict) and control.get("action") == "back_to_one":
                    animation_events.append((t, {"kind": "reset", "data": control}))
            elif kind == "audio.mix" and isinstance(data.get("channels"), dict):
                mixes.append((t, data))
            elif kind == "take.paused":
                pauses.append((t, None))
            elif kind == "take.resumed" and pauses and pauses[-1][1] is None:
                pauses[-1] = (pauses[-1][0], t)
                # Older recordings omit this key. Explicit null means no Program.
                if "program" in data:
                    cuts.append(Cut(t, data["program"]))
        if header is None:
            raise ReconstructionError("The show data has no header; it is not a PubCast take")
        notes: List[str] = []
        if footer and isinstance(footer.get("elapsed_seconds"), (int, float)):
            end_t = max(last_t, footer["elapsed_seconds"])
        elif footer and isinstance(footer.get("closed_utc"), (int, float)):
            end_t = max(last_t, float(footer["closed_utc"]) - float(header.get("utc_origin", 0.0)))
        else:
            end_t = last_t
            notes.append("The show data was not closed (the take ended abruptly); it is replayed up to its last event")
        closed = [(a, b if b is not None else end_t) for a, b in pauses]
        # Events are written in the order they arrive; a batch or a back-dated stamp can arrive late. Time decides.
        cuts.sort(key=lambda c: c.t)
        order = sorted(range(len(stage_t)), key=lambda i: (stage_t[i], i))
        stage_t, stages = [stage_t[i] for i in order], [stages[i] for i in order]
        gestures.sort(key=lambda g: g[0])
        animation_events.sort(key=lambda event: event[0])
        mixes.sort(key=lambda m: m[0])
        closed.sort()
        cuts.insert(0, Cut(0.0, header.get("program"), 0.0, None))
        return cls(header, end_t, closed, cuts, stage_t, stages, gestures, footer is not None, notes, mixes,
                   animation_events)

    @property
    def paused_seconds(self) -> float:
        return sum(b - a for a, b in self.pauses)

    @property
    def duration(self) -> float:
        """Take time: the show with its pauses taken out, the same clock as the take's sound files."""
        return max(0.0, self.end_t - self.paused_seconds)

    def show_time(self, take_t: float) -> float:
        """Take time to show-data time (pauses put back in)."""
        t = take_t
        for a, b in self.pauses:
            if t >= a:
                t += b - a
            else:
                break
        return t

    def take_time(self, show_t: float) -> float:
        """Show-data time to take time (pauses taken out; a moment inside a pause is the pause's start)."""
        return show_t - sum(min(b, show_t) - a for a, b in self.pauses if a < show_t)

    def gain_steps(self, source_id: Optional[str]) -> Optional[List[Tuple[float, float]]]:
        """[(take time, effective gain)] for the channel that carries ``source_id``, from the recorded mixes;
        None when no channel names that source (its sound is then kept at full level)."""
        if not source_id or not self.mixes:
            return None
        steps: List[Tuple[float, float]] = []
        claimed = False
        for t, mix in self.mixes:
            gain = 0.0 if any(c.get("source_id") == source_id for c in mix["channels"].values()) else None
            for channel in mix["channels"].values():
                if channel.get("source_id") == source_id:
                    claimed = True
                    gain = max(gain or 0.0, float(channel.get("effective_gain", 0.0)))
            steps.append((self.take_time(t), 1.0 if gain is None else gain))
        return steps if claimed else None

    def stage_at(self, t: float) -> Optional[Dict[str, Any]]:
        i = bisect.bisect_right(self.stage_t, t) - 1
        return self.stages[i] if i >= 0 else None

    def program_at(self, t: float) -> Tuple[Optional[str], Optional[str], float]:
        """(camera now, camera dissolving away from or None, how far the dissolve is 0..1)."""
        i = max(0, bisect.bisect_right([c.t for c in self.cuts], t) - 1)
        cut = self.cuts[i]
        if cut.dissolve_s > 0 and t < cut.t + cut.dissolve_s and cut.previous:
            return cut.source_id, cut.previous, (t - cut.t) / cut.dissolve_s
        return cut.source_id, None, 1.0


# ---------------------------------------------------------------------------------------------------------
# The headless browser
# ---------------------------------------------------------------------------------------------------------
def find_browser() -> Dict[str, Any]:
    """How to start a browser for rendering, or why none can be used. Never installs anything.

    Every answer that says a browser is available names one that is really on this computer: before December 15,
    2026, a computer with Playwright but no browser was told "Playwright's own Chromium" was there, so every rebuild
    was accepted and then ended "failed" when the browser would not start."""
    if os.environ.get("PUBCAST_RENDER_BROWSER") == "webkitgtk":
        from .webkit_reconstruction import capabilities
        return capabilities()
    try:
        import playwright
    except ImportError:
        return {"available": False, "reason": "Playwright is not installed (pip install playwright); "
                                              "reconstruction needs it to drive a browser"}
    explicit = os.environ.get("PUBCAST_RENDER_BROWSER")
    if explicit:
        if _usable_browser_path(Path(explicit)):
            return {"available": True, "executable_path": explicit, "source": "PUBCAST_RENDER_BROWSER"}
        return {"available": False, "reason": f"PUBCAST_RENDER_BROWSER does not name a runnable browser: {explicit}"}
    found = _bundled_headless_shell()
    if found:
        return {"available": True, "executable_path": str(found), "source": "PLAYWRIGHT_BROWSERS_PATH"}
    if sys.platform.startswith("win"):
        edge = _windows_edge()
        if edge:
            return {"available": True, "channel": "msedge", "source": "Microsoft Edge (installed with Windows)",
                    "executable_path_found": str(edge)}
    own, looked = _playwright_headless_shell(playwright)
    if own:
        return {"available": True, "executable_path": str(own), "source": "Playwright's own Chromium"}
    system = _installed_chrome()
    if system:
        return {"available": True, "executable_path": str(system), "source": f"Chrome or Chromium on this computer ({system})"}
    where = f" (looked for {looked})" if looked else ""
    return {"available": False,
            "reason": "No browser for rendering was found on this computer. Playwright's own Chromium is not installed"
                      f"{where}, and no Microsoft Edge, Google Chrome or Chromium was found. Install one with "
                      "'python -m playwright install chromium-headless-shell', or set PUBCAST_RENDER_BROWSER to the "
                      "full path of a Chrome, Chromium or Edge program."}


def _bundled_headless_shell() -> Optional[Path]:
    root = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if not root or root == "0" or not Path(root).is_dir():
        return None
    names = ("chrome-headless-shell.exe", "chrome-headless-shell", "headless_shell.exe") if sys.platform.startswith("win") \
        else ("chrome-headless-shell", "headless_shell")
    for directory in sorted(Path(root).glob("chromium_headless_shell-*"), reverse=True):
        for name in names:
            for candidate in directory.rglob(name):
                if candidate.is_file() and os.access(candidate, os.X_OK):
                    return candidate
    return None


def _playwright_registry(package_dir: Path) -> Path:
    """Where this Playwright keeps its browsers: the same rule Playwright's own driver uses."""
    env = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if env == "0":
        return package_dir / "driver" / "package" / ".local-browsers"
    if env:
        return Path(env)
    if sys.platform.startswith("win"):
        return Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "ms-playwright"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "ms-playwright"
    return Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")) / "ms-playwright"


def _playwright_headless_shell(playwright_module) -> Tuple[Optional[Path], Optional[str]]:
    """The headless Chromium this Playwright would start, if it is installed: (program, None), or (None, where it
    was looked for). Read from Playwright's own browsers.json, so the revision is the one it expects."""
    try:
        package_dir = Path(playwright_module.__file__).resolve().parent
        listing = json.loads((package_dir / "driver" / "package" / "browsers.json").read_text(encoding="utf-8"))
        revision = next(str(b["revision"]) for b in listing.get("browsers", []) if b.get("name") == "chromium-headless-shell")
    except (OSError, ValueError, StopIteration, KeyError, TypeError, AttributeError):
        return None, None
    directory = _playwright_registry(package_dir) / f"chromium_headless_shell-{revision}"
    if sys.platform.startswith("win"):
        program = directory / "chrome-win" / "headless_shell.exe"
    elif sys.platform == "darwin":
        program = directory / "chrome-mac" / "headless_shell"
    else:
        program = directory / "chrome-linux" / "headless_shell"
    if program.is_file() and os.access(program, os.X_OK):
        return program, None
    for candidate in sorted(directory.glob("*/chrome-headless-shell*")):
        if candidate.name in {"chrome-headless-shell", "chrome-headless-shell.exe"} and _usable_browser_path(candidate):
            return candidate, None
    # Full Chromium is also capable of headless rendering.
    registry = directory.parent
    for entry in listing["browsers"]:
        if entry.get("name") != "chromium" or not str(entry.get("revision", "")).isdigit():
            continue
        chrome = registry / f"chromium-{entry['revision']}"
        for layout in ("chrome-linux64/chrome", "chrome-linux/chrome", "chrome-win64/chrome.exe",
                       "chrome-win/chrome.exe", "chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"):
            for candidate in chrome.glob(layout):
                if _usable_browser_path(candidate):
                    return candidate, None
    return None, str(program)


def _windows_edge() -> Optional[Path]:
    """Microsoft Edge where Playwright's 'msedge' channel looks for it."""
    suffix = Path("Microsoft") / "Edge" / "Application" / "msedge.exe"
    prefixes = [os.environ.get("LOCALAPPDATA"), os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)")]
    drive = os.environ.get("HOMEDRIVE")
    if drive:
        prefixes += [drive + "\\Program Files", drive + "\\Program Files (x86)"]
    for prefix in prefixes:
        if prefix and (Path(prefix) / suffix).is_file():
            return Path(prefix) / suffix
    return None


def _usable_browser_path(path: Path) -> bool:
    if not path.is_file() or not os.access(path, os.X_OK):
        return False
    # Debian can leave the shell launcher installed after the payload is removed.
    if sys.platform.startswith("linux") and path.resolve() == Path("/usr/bin/chromium"):
        try:
            with path.open("rb") as launcher:
                header = launcher.read(2048)
        except OSError:
            return False
        if b"LIBDIR=/usr/lib/$APPNAME" in header and b"APPNAME=chromium" in header:
            binary = Path("/usr/lib/chromium/chromium")
            return binary.is_file() and os.access(binary, os.X_OK)
    return True


def _installed_chrome() -> Optional[Path]:
    """Google Chrome, Chromium or Edge installed the ordinary way, for a computer without Playwright's own browser."""
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge",
                 "microsoft-edge-stable"):
        found = shutil.which(name)
        if found and _usable_browser_path(Path(found)):
            return Path(found)
    if sys.platform == "darwin":
        for app in ("Google Chrome.app/Contents/MacOS/Google Chrome", "Chromium.app/Contents/MacOS/Chromium",
                    "Microsoft Edge.app/Contents/MacOS/Microsoft Edge"):
            if (Path("/Applications") / app).is_file():
                return Path("/Applications") / app
    return None


def _content_type(path: Path) -> str:
    return {".js": "text/javascript", ".mjs": "text/javascript", ".glb": "model/gltf-binary",
            ".html": "text/html", ".json": "application/json"}.get(path.suffix.lower()) \
        or mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def _serve_path(url_path: str) -> Optional[Path]:
    """Serve local render files and the exact bundled Pete avatar used by the live studio."""
    if url_path.startswith("/static/"):
        root, rel = STATIC_DIR, url_path[len("/static/"):]
    elif url_path.startswith("/__render__/"):
        root, rel = HOST_DIR, url_path[len("/__render__/"):]
    elif url_path in BUNDLED_AVATAR_URLS:
        root, rel = REPO / "assets", BUNDLED_AVATAR_URLS[url_path]
    else:
        return None
    target = (root / rel).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return None
    return target if target.is_file() else None


def _source_asset_manifest(stages: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Identify the original local asset bytes used to reconstruct the recorded stage."""
    urls = set()
    for stage in stages:
        for performer in stage.get("performers", []):
            value = performer.get("avatar_url") or DEFAULT_AVATAR_URLS.get(performer.get("avatar"))
            if isinstance(value, str):
                urls.add(value)
        for value in (stage.get("assets") or {}).values():
            if isinstance(value, str):
                urls.add(value)
    result = {}
    for url in sorted(urls):
        path = _serve_path(url)
        result[url] = {"sha256": _sha256(path), "bytes": path.stat().st_size} if path is not None else {"missing": True}
    return result


class RenderHost:
    """One headless browser page running the studio's renderer. Use with ``async with``."""

    def __init__(self, browser: Optional[Dict[str, Any]] = None):
        self.browser_info = browser or find_browser()
        self._webkit = None
        self._pw = None
        self._browser = None
        self.page = None
        self.version = None
        self.console: List[str] = []
        self.packages: Dict[str, Any] = {}
        self._prepared: Optional[str] = None

    async def __aenter__(self) -> "RenderHost":
        if not self.browser_info.get("available"):
            raise ReconstructionError(self.browser_info.get("reason") or "No browser for rendering")
        if self.browser_info.get("backend") == "webkitgtk":
            from .webkit_reconstruction import WebKitRenderer
            self._webkit = WebKitRenderer()
            try:
                hello = await self._webkit.start()
                self.packages, self.version = hello["value"], hello["version"]
                return self
            except BaseException:
                await self.close()
                raise
        from playwright.async_api import async_playwright
        self._pw = await async_playwright().start()
        try:
            options: Dict[str, Any] = {"headless": True, "chromium_sandbox": True, "args": BROWSER_ARGS}
            if self.browser_info.get("executable_path"):
                options["executable_path"] = self.browser_info["executable_path"]
            elif self.browser_info.get("channel"):
                options["channel"] = self.browser_info["channel"]
            try:
                self._browser = await self._pw.chromium.launch(**options)
            except Exception as exc:
                raise ReconstructionError(f"The rendering browser could not start ({self.browser_info.get('source')}): "
                                          f"{str(exc).splitlines()[0][:300]}") from exc
            self.version = self._browser.version
            context = await self._browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
            # No request leaves this machine: every URL is answered from the repository or refused.
            await context.route("**/*", self._answer)
            self.page = await context.new_page()
            self.page.on("console", lambda m: self.console.append(m.text)
                         if m.type in ("error", "warning") and "GL Driver Message" not in m.text else None)
            self.page.on("pageerror", lambda e: self.console.append(f"page error: {e}"))
            await self.page.goto(f"{ORIGIN}/__render__/reconstruct.html")
            await self.page.wait_for_function("document.documentElement.dataset.reconstruct==='ready'", timeout=30000)
            self.packages = await self.page.evaluate("PubCastReconstruct.packages()")
            return self
        except BaseException:
            await self.close()
            raise

    async def _answer(self, route) -> None:
        url = route.request.url
        if not url.startswith(ORIGIN + "/"):
            await route.abort()
            return
        path = _serve_path(url[len(ORIGIN):].split("?", 1)[0].split("#", 1)[0])
        if path is None:
            await route.fulfill(status=404, body="")
            return
        await route.fulfill(status=200, body=path.read_bytes(), headers={"content-type": _content_type(path)})

    async def __aexit__(self, *exc) -> None:
        await self.close()

    async def close(self) -> None:
        if self._webkit:
            await self._webkit.close()
            self._webkit = None
        for closer in (getattr(self._browser, "close", None), getattr(self._pw, "stop", None)):
            if closer is None:
                continue
            try:
                await closer()
            except Exception:
                pass
        self._browser = self._pw = self.page = None

    async def prepare(self, stage: Dict[str, Any], size: str = DEFAULT_SIZE) -> Dict[str, Any]:
        width, height = SIZES[size]
        spec = {"package": stage.get("package"), "hologram": bool(stage.get("hologram")),
                "width": width, "height": height,
                "assets": stage.get("assets") or {},
                "performers": [{k: p[k] for k in ("id", "slot", "avatar", "avatar_url") if p.get(k) is not None}
                               for p in stage.get("performers") or []]}
        signature = json.dumps(spec, sort_keys=True)
        if signature == self._prepared:
            return {}
        # prepare() may replace some of the old scene before an asset fails.
        # A failed attempt must not leave the prior signature marked as loaded,
        # otherwise returning to that scene would skip its necessary reload.
        self._prepared = None
        if self._webkit:
            report = await self._webkit.send(op="prepare", spec=spec)
        else:
            report = await self.page.evaluate("s=>PubCastReconstruct.prepare(s)", spec)
        self._prepared = signature
        return report

    async def render(self, frames: List[Dict[str, Any]], *, fmt: str, quality: float) -> List[Dict[str, Any]]:
        if self._webkit:
            return await self._webkit.send(op="render", frames=frames, options={"format": fmt, "quality": quality})
        return await self.page.evaluate("([f,o])=>PubCastReconstruct.renderFrames(f,o)",
                                        [frames, {"format": fmt, "quality": quality}])


# ---------------------------------------------------------------------------------------------------------
# Planning frames
# ---------------------------------------------------------------------------------------------------------
def shot_for(source_id: Optional[str], package: str, packages: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The 2.5D framing a switcher source id stands for in this package, or None if it is not one."""
    prefix = f"{STUDIO25D_PREFIX}{package}_"
    if not source_id or not source_id.startswith(prefix):
        return None
    shot_id = source_id[len(prefix):]
    for camera in packages.get(package, {}).get("cameras", []):
        if camera["id"] == shot_id:
            return {"center": list(camera["center"]), "zoom": camera["zoom"]}
    return None


def check_camera(camera: CameraSpec) -> CameraSpec:
    if camera == "program":
        return camera
    if isinstance(camera, str):
        if not camera.startswith(STUDIO25D_PREFIX) or len(camera) > 160:
            raise ReconstructionError("camera must be \"program\", a 2.5D camera id (p25d_<package>_<shot>) "
                                      "or a framing {\"center\": [x, y], \"zoom\": z}")
        return camera
    if isinstance(camera, dict) and set(camera) <= {"center", "zoom"}:
        center, zoom = camera.get("center"), camera.get("zoom")
        if (isinstance(center, list) and len(center) == 2
                and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and 0 <= v <= 1 for v in center)
                and isinstance(zoom, (int, float)) and not isinstance(zoom, bool) and 1 <= zoom <= 4):
            return {"center": [float(v) for v in center], "zoom": float(zoom)}
    raise ReconstructionError("a framing needs center [x, y] between 0 and 1 and zoom between 1 and 4")


@dataclass
class FramePlan:
    frames: int
    stretches: List[Dict[str, Any]]          # what each run of frames shows, for the manifest


def plan_frame(timeline: ShowTimeline, camera: CameraSpec, take_t: float, packages: Dict[str, Any]
               ) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
    """(stage to draw or None, shot description, what it shows) for one moment of take time."""
    t = timeline.show_time(take_t)
    stage = timeline.stage_at(t)
    if stage is None:
        return None, {}, "black: no performer data yet"
    package = stage.get("package", "")
    if package not in packages:
        return None, {}, f"black: unknown production package {package}"
    if camera == "program":
        now, before, progress = timeline.program_at(t)
        shot = shot_for(now, package, packages)
        if shot is None:
            return None, {}, f"black: Program was on {now or 'no camera'}, which is not a 2.5D camera of {package}"
        frame_shot: Dict[str, Any] = {"shot": shot}
        if before is not None:
            from_shot = shot_for(before, package, packages)
            if from_shot is not None:
                # The outgoing camera stays underneath while the incoming one fades in over it.
                frame_shot = {"shot": from_shot, "mix_to": shot, "mix": round(progress, 4)}
                return stage, frame_shot, f"dissolve {before} -> {now}"
        return stage, frame_shot, f"camera {now}"
    if isinstance(camera, str):
        shot = shot_for(camera, package, packages)
        if shot is None:
            return None, {}, f"black: {camera} is not a camera of {package}"
        return stage, {"shot": shot}, f"camera {camera}"
    return stage, {"shot": dict(camera)}, f"framing center={camera['center']} zoom={camera['zoom']}"


# ---------------------------------------------------------------------------------------------------------
# Media checks
# ---------------------------------------------------------------------------------------------------------
def _ffmpeg() -> Optional[str]:
    return shutil.which("ffmpeg")


def _ffprobe() -> Optional[str]:
    return shutil.which("ffprobe")


def probe(path: Path) -> Dict[str, Any]:
    tool = _ffprobe()
    if not tool:
        return {"ok": False, "error": "ffprobe is not installed"}
    run = subprocess.run([tool, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                         capture_output=True, text=True, timeout=120)
    if run.returncode != 0:
        return {"ok": False, "error": run.stderr.strip()[:500]}
    info = json.loads(run.stdout or "{}")
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    return {"ok": True, "duration": float(info.get("format", {}).get("duration") or 0.0),
            "video": None if not video else {"codec": video.get("codec_name"), "width": video.get("width"),
                                             "height": video.get("height"), "frame_rate": video.get("avg_frame_rate"),
                                             "frames": int(video["nb_frames"]) if str(video.get("nb_frames", "")).isdigit() else None},
            "audio": None if not audio else {"codec": audio.get("codec_name"), "sample_rate": audio.get("sample_rate"),
                                             "channels": audio.get("channels"),
                                             "duration": float(audio.get("duration") or 0.0)}}


def decode_check(path: Path, seconds: float = 0.0) -> Dict[str, Any]:
    """Decode every frame and sample; any decoder error fails the file.

    It is given an hour, or four times the take's length if that is longer, so a long 4K take is not refused only for
    taking long to read back; running out of time fails the check instead of stopping the job with an error."""
    tool = _ffmpeg()
    if not tool:
        return {"ok": False, "error": "ffmpeg is not installed"}
    limit = max(3600.0, 4.0 * float(seconds or 0.0))
    try:
        run = subprocess.run([tool, "-v", "error", "-nostdin", "-i", str(path), "-f", "null", "-"],
                             capture_output=True, text=True, timeout=limit)
    except subprocess.TimeoutExpired:
        return {"ok": False, "errors": f"reading the whole file back took longer than {limit:.0f} seconds"}
    errors = run.stderr.strip()
    return {"ok": run.returncode == 0 and not errors, "errors": errors[:1000]}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass
class SoundTrack:
    path: Path
    timing: List[Dict[str, Any]]          # the capture engine's pieces, wall clock; empty for older takes
    source_id: Optional[str] = None       # the camera or input it came from ("microphone" for the take's mic)
    sha256: Optional[str] = None


def take_sound(take_dir: Path, artifacts: Sequence[RecordingArtifact] = ()) -> List[SoundTrack]:
    """The take's own sound files, as its mode record lists them (microphone first), with each one's timing."""
    try:
        record = read_mode_record(take_dir)
    except (OSError, ValueError) as exc:
        raise ReconstructionError("Cannot read the recorded sound list.") from exc
    known = {a.file_path.name: a for a in artifacts}
    entries = [{**(record.get("microphone") or {}), "source_id": "microphone"}] + list(record.get("sound") or [])
    out: List[SoundTrack] = []
    for entry in entries:
        name = entry.get("file")
        if entry.get("state") in ("none", "skipped", "unavailable"):
            continue
        if not name and entry.get("state") != "recorded":
            continue
        if not isinstance(name, str) or Path(name).name != name or "\\" in name:
            raise ReconstructionError("Invalid recorded audio filename.")
        path = take_dir / name
        report = entry.get("report") or {}
        if (report.get("join") or {}).get("state") in ("failed", "empty", "running"):
            raise ReconstructionError(f"{name} could not be joined. Recover its original pieces before mixing.")
        if any(t.path == path for t in out):
            continue
        registered = known.get(name)
        try:
            before = delivery_version(path)
            if before[2] <= 44 or (registered and registered.size_bytes and before[2] != registered.size_bytes):
                raise ValueError("Invalid length")
            digest = _sha256(path)
            if (registered and registered.sha256 and registered.sha256 != digest) or delivery_version(path) != before:
                raise ValueError("Recorded bytes changed")
        except (ValueError, OSError) as exc:
            raise ReconstructionError(f"Recorded audio {name} is missing or damaged. Restore it before mixing.") from exc
        out.append(SoundTrack(path, list(report.get("timing") or []), entry.get("source_id"), digest))
    return out


def sound_placement(track: SoundTrack, timeline: ShowTimeline) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Where each piece of a joined sound file goes on take time: [{"from", "length", "at"}], and a note.

    The joined file is the pieces end to end; each piece is cut back out by its measured length and placed at
    the moment its first sample was recorded, with the pauses taken out. Silence fills any gap (the moment a
    microphone takes to start, or to come back after a pause), so the sound stays with the picture.

    A piece can begin a little before the take did, or before the take came back from a pause: a network microphone
    sends sound in packets, and the first packet holds sound recorded before FFmpeg was started (see
    modules.capture._ClockProbe). That head is sound from outside the take, so it is cut off and the rest of the piece
    stays on the moment it was recorded. Moving the whole piece later instead put the sound after a pause 0.14 to
    0.19 s out of step with the picture (FFmpeg 8.1, measured 2026-12-07).
    """
    # Older takes used Unix time for both the capture stamps and the show origin.
    origin = float(timeline.header.get("media_origin") or timeline.header.get("utc_origin") or 0.0)
    pieces = [t for t in track.timing if t.get("media_seconds")]
    if not origin or not pieces or len(pieces) != len(track.timing):
        return [{"from": 0.0, "length": None, "at": 0.0}], \
            f"{track.path.name}: no piece timing in the take record (an older take), so it is placed at the take start"
    placed, dropped = place_audio_pieces(pieces, origin, timeline.pauses)
    if not placed:
        return [], f"{track.path.name}: every piece held only sound from before the take or during a pause, so none is used"
    note = (f"{track.path.name}: piece {', '.join(map(str, dropped))} held only sound from before the take or during a "
            "pause, so it is left out") if dropped else None
    return placed, note


# ---------------------------------------------------------------------------------------------------------
# One reconstruction
# ---------------------------------------------------------------------------------------------------------
@dataclass
class Request:
    camera: CameraSpec = "program"
    fps: int = 30
    quality: str = "standard"
    audio: str = "take"                 # "take", "require_take", or "none"
    label: str = ""
    size: str = DEFAULT_SIZE            # one of SIZES

    def checked(self) -> "Request":
        camera = check_camera(self.camera)
        if self.fps not in FPS_CHOICES:
            raise ReconstructionError(f"fps must be one of {FPS_CHOICES}")
        if self.quality not in QUALITY:
            raise ReconstructionError(f"quality must be one of {tuple(QUALITY)}")
        if self.audio not in ("take", "require_take", "none"):
            raise ReconstructionError('audio must be "take", "require_take", or "none"')
        if self.size not in SIZES:
            raise ReconstructionError(f"size must be one of {tuple(SIZES)}")
        label = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in str(self.label or ""))[:40]
        return Request(camera, self.fps, self.quality, self.audio, label, self.size)

    def slug(self) -> str:
        if self.label:
            return self.label
        base = "program" if self.camera == "program" else self.camera if isinstance(self.camera, str) else "framing"
        return base if self.size == DEFAULT_SIZE else f"{base}_{self.size}"


def _mix_command(cmd, sound, timeline, duration, *, first_input):
    """Use identical piece boundaries, channel gains and pause handling for both outputs."""
    video_map = ["-map", "0:v"] if first_input else []
    placements: List[Dict[str, Any]] = []
    sound_notes: List[str] = []
    graph: List[str] = []
    labels: List[str] = []
    for i, track in enumerate(sound):
        cmd += ["-i", str(track.path)]
        placed, note = sound_placement(track, timeline)
        if note:
            sound_notes.append(note)
        placements.append({"file": track.path.name, "pieces": placed})
        steps = timeline.gain_steps(track.source_id)
        volume = ""
        if steps is not None:
            # The intended Program mix: this source's channel level, step by step, on take time (the delayed
            # stream's own clock starts at the take's start). g0 + (g1-g0)*gte(t,t1) + ...
            expr = f"{steps[0][1]:.6f}" + "".join(f"+({g - steps[n][1]:.6f})*gte(t,{t:.6f})"
                                                  for n, (t, g) in enumerate(steps[1:]) if g != steps[n][1])
            volume = f",volume='{expr}':eval=frame"
        placements[-1]["mix"] = None if steps is None else [{"at": round(t, 4), "gain": round(g, 6)} for t, g in steps]
        if steps is None:
            sound_notes.append(f"{track.path.name}: no Program channel names {track.source_id}, so it is at full level")
        for k, piece in enumerate(placed):
            label = f"s{i}_{k}"
            trim = f"atrim=start={piece['from']:.6f}" + (f":duration={piece['length']:.6f}" if piece["length"] else "")
            delay = int(round(piece["at"] * 48000))
            graph.append(f"[{i + first_input}:a]{trim},asetpts=PTS-STARTPTS,aresample=48000,adelay={delay}S:all=1{volume}[{label}]")
            labels.append(f"[{label}]")
    if labels:
        # The placed pieces are mixed over silence exactly as long as the take, and the mix takes the silence's length:
        # never shorter (a source that stopped early) and never longer. (An open-ended apad after a mix of delayed
        # pieces never ends in FFmpeg 6.1; reproduced 2026-11-26.)
        graph.append(f"anullsrc=channel_layout=stereo:sample_rate=48000:duration={duration:.6f}[bed]")
        graph.append("[bed]" + "".join(labels) +
                     f"amix=inputs={len(labels) + 1}:normalize=0:duration=first:dropout_transition=0[a]")
        cmd += ["-filter_complex", ";".join(graph), *video_map, "-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += video_map
    return placements, sound_notes, bool(labels)


def preview_audio(take_dir: Path, artifacts: Sequence[RecordingArtifact] = ()) -> bytes:
    sound = take_sound(take_dir, artifacts)
    if not sound:
        return b""
    ffmpeg = _ffmpeg()
    if not ffmpeg:
        raise ReconstructionError("Preview sound needs FFmpeg.")
    timeline = ShowTimeline.read(take_dir / SHOW_DATA_FILE)
    if not 0 < timeline.duration <= 600:
        raise ReconstructionError("Use Rebuild video for audio outside the ten-minute preview limit.")
    if any(t.path.is_symlink() or t.path.suffix.lower() not in (".wav", ".flac", ".m4a", ".aac", ".ogg", ".mp3", ".webm", ".mkv", ".mp4") for t in sound):
        raise ReconstructionError("Unsupported preview track.")
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error"]
    _, _, audible = _mix_command(cmd, sound, timeline, timeline.duration, first_input=0)
    if not audible:
        return b""
    cmd += ["-t", str(timeline.duration), "-movflags", "frag_keyframe+empty_moov", "-f", "mp4", "pipe:1"]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=90, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ReconstructionError("Could not mix this take’s preview audio.") from exc
    return result.stdout


async def reconstruct(take_dir: Path, request: Request, *, progress: Optional[Callable[[Dict[str, Any]], None]] = None,
                      artifacts: Sequence[RecordingArtifact] = (),
                      cancelled: Optional[Callable[[], bool]] = None, browser: Optional[Dict[str, Any]] = None
                      ) -> Dict[str, Any]:
    """Render one take from its show data. Returns the manifest (also written beside the video)."""
    request = request.checked()
    show = take_dir / SHOW_DATA_FILE
    if not show.is_file():
        raise ReconstructionError("This take has no show data, so it cannot be reconstructed "
                                  "(it was recorded with record_data off, or before show data existed)")
    ffmpeg = _ffmpeg()
    if not ffmpeg:
        raise ReconstructionError("FFmpeg is not installed, so nothing can be encoded")
    try:
        timeline = await asyncio.to_thread(ShowTimeline.read, show)
    except (ValueError, OSError) as exc:
        raise ReconstructionError(f"Cannot rebuild this scene. {exc}") from exc
    if not timeline.stages:
        raise ReconstructionError("This take has no performer data (no performance frames were sent while it "
                                  "recorded), so there is nothing to draw")
    duration = timeline.duration
    fps = request.fps
    total = int(math.floor(duration * fps + 1e-6))
    if total < 1:
        raise ReconstructionError("The take is shorter than one frame")
    settings = QUALITY[request.quality]
    width, height = SIZES[request.size]
    batch_frames = max(1, BATCH * SIZES[DEFAULT_SIZE][0] * SIZES[DEFAULT_SIZE][1] // (width * height))
    sound = [] if request.audio == "none" else await asyncio.to_thread(take_sound, take_dir, artifacts)

    stem = f"reconstruct_{request.slug()}"
    final = _unique(take_dir, stem, ".mp4")
    partial = take_dir / f".{final.stem}.{uuid.uuid4().hex[:8]}.partial.mp4"
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-n",
           "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg" if settings["format"] == "jpeg" else "png",
           "-i", "pipe:0"]
    # The finite frame pipe and the audio bed end at the same frame boundary.
    # A video frame limit can stop FFmpeg before it flushes the final AAC packets.
    placements, sound_notes, _ = _mix_command(cmd, sound, timeline, total / fps, first_input=1)
    if request.audio == "require_take" and not any(
        piece["at"] < total / fps for track in placements for piece in track["pieces"]
    ):
        raise ReconstructionError("No usable take sound was recorded. Turn off Take sound to build a silent MP4.")
    # Colors: the frames are converted with the HD (BT.709) matrix and the file says so. Left to FFmpeg's default, the
    # older SD matrix is used and nothing is written down, players read it as HD, and greens and reds come out wrong
    # (a green of 30,140,60 played back as 19,123,56; measured 2026-12-06). The frames themselves are labelled too
    # (setparams): FFmpeg 7.1 writes the frame's own labels and drops the -color_primaries and -color_trc options, so
    # the file said "unknown" (measured with FFmpeg 7.1.6 on 2026-12-06); FFmpeg 6.1 honours either.
    cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
                   "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    cmd += ["-c:v", "libx264", "-preset", settings["preset"], "-crf", str(settings["crf"]), "-pix_fmt", "yuv420p",
            "-r", str(fps), "-movflags", "+faststart", str(partial)]

    stretches: List[Dict[str, Any]] = []
    frame_notes: Dict[str, int] = {}
    started = time.monotonic()
    encoder = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.PIPE,
                                                   stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
                                                   **child_lifetime.spawn_kwargs())   # ends with the host
    child_lifetime.adopt(encoder.pid)
    host_report: Dict[str, Any] = {}
    animation_i = 0
    animation_events = timeline.animation_events
    try:
        async with RenderHost(browser) as host:
            host_report = {"browser": host.version, "browser_source": host.browser_info.get("source")}
            prepared: List[Dict[str, Any]] = []
            i = 0
            prev_show_t = -1.0
            while i < total:
                if cancelled and cancelled():
                    raise ReconstructionError("Cancelled")
                batch: List[Dict[str, Any]] = []
                batch_stage: Optional[str] = None
                while i < total and len(batch) < batch_frames:
                    take_t = i / fps
                    stage, shot, what = plan_frame(timeline, request.camera, take_t, host.packages)
                    show_t = timeline.show_time(take_t)
                    black_output = stage is None
                    if stage is None:
                        # Program can leave the virtual studio while its actors
                        # keep performing. Advance the last known supported
                        # stage and its ordered cues under a black output, so a
                        # camera cut cannot lose a reset or freeze a gesture.
                        known_stage = timeline.stage_at(show_t)
                        if known_stage is not None and known_stage.get("package") in host.packages:
                            stage = known_stage
                    if stage is not None:
                        key = json.dumps({k: stage.get(k) for k in ("package", "assets", "hologram")}, sort_keys=True) + \
                              json.dumps([(p.get("id"), p.get("avatar"), p.get("avatar_url")) for p in stage.get("performers", [])])
                        if batch_stage is not None and key != batch_stage:
                            break        # the cast or set changes: draw what we have, then load the new one
                        if batch_stage is None:
                            batch_stage = key
                            report = await host.prepare(stage, request.size)
                            if report:
                                prepared.append({"at": round(take_t, 3), **report})
                    fired = []
                    while animation_i < len(animation_events) and animation_events[animation_i][0] <= show_t:
                        if animation_events[animation_i][0] > prev_show_t or i == 0:
                            fired.append(animation_events[animation_i][1])
                        animation_i += 1
                    prev_show_t = show_t
                    scene = stage if stage is not None else {"performers": [], "blackout": True}
                    blank_shot = {"shot": {"center": [0.5, 0.5], "zoom": 1}}
                    batch.append({"stamp": i, "dt": 0 if i == 0 else 1 / fps, "scene": scene,
                                  "animation_events": fired if stage is not None else [],
                                  "black_output": black_output, **(shot or blank_shot)})
                    if not stretches or stretches[-1]["shows"] != what:
                        stretches.append({"from": round(take_t, 4), "to": None, "shows": what})
                    stretches[-1]["to"] = round((i + 1) / fps, 4)
                    i += 1
                if not batch:
                    continue
                if batch_stage is None and host._prepared is None:
                    # Nothing to draw yet and nothing loaded: the renderer still needs a set to paint black over.
                    first = timeline.stages[0]
                    await host.prepare({**first, "performers": []}, request.size)
                results = await host.render(batch, fmt=settings["format"], quality=settings["quality"])
                for result in results:
                    if result.get("error"):
                        raise ReconstructionError(f"Frame {result.get('stamp')} could not be drawn: {result['error']}")
                    for note in result.get("notes") or []:
                        frame_notes[note] = frame_notes.get(note, 0) + 1
                    encoder.stdin.write(base64.b64decode(result["data"]))
                await encoder.stdin.drain()
                if progress:
                    progress({"frames_done": i, "frames_total": total,
                              "seconds": round(time.monotonic() - started, 1)})
            host_report["console"] = host.console[-20:]
            host_report["prepared"] = prepared
        encoder.stdin.close()
        stderr = (await encoder.stderr.read()).decode("utf-8", "replace")
        code = await encoder.wait()
        if code != 0:
            raise ReconstructionError(f"FFmpeg could not encode the reconstruction: {stderr.strip()[:500]}")
    except BaseException:
        if encoder.returncode is None:
            encoder.kill()
            await encoder.wait()
        partial.unlink(missing_ok=True)
        raise

    # These read the whole file, which takes minutes for a long 4K take: they run beside the server, not on it, so
    # the studio stays answering while they do.
    def check_cancelled():
        if cancelled and cancelled():
            partial.unlink(missing_ok=True)
            raise ReconstructionError("Cancelled")

    expected = total / fps
    check_cancelled()
    info = await asyncio.to_thread(probe, partial)
    check_cancelled()
    decoded = await asyncio.to_thread(decode_check, partial, expected)
    check_cancelled()
    problems = []
    if not info.get("ok"):
        problems.append(f"ffprobe could not read the file: {info.get('error')}")
    else:
        if not info.get("video") or info["video"]["codec"] != "h264":
            problems.append("no H.264 picture in the file")
        elif (info["video"]["width"], info["video"]["height"]) != (width, height):
            problems.append(f"picture is {info['video']['width']}x{info['video']['height']}, expected {width}x{height}")
        else:
            video = info["video"]
            try:
                rate = Fraction(video.get("frame_rate") or "0")
            except (ValueError, ZeroDivisionError):
                rate = None
            if video.get("frames") != total or rate != fps:
                problems.append(f"expected {total} frames at {fps} fps, got {video.get('frames')} at {video.get('frame_rate')}")
        if abs(info["duration"] - expected) > max(2.0 / fps, 0.1):
            problems.append(f"length {info['duration']:.3f}s, expected {expected:.3f}s")
        if sound:
            audio = info.get("audio") or {}
            if audio.get("codec") != "aac":
                problems.append("the take's AAC sound is missing from the file")
            elif abs(audio.get("duration", 0) - expected) > 0.05:
                problems.append(f"sound length {audio.get('duration')}s, expected {expected:.3f}s")
    if not decoded["ok"]:
        problems.append(f"the file does not decode cleanly: {(decoded.get('errors') or decoded.get('error') or '')[:300]}")
    if problems:
        bad = take_dir / f".{final.stem}.rejected.mp4"
        os.replace(partial, bad)
        raise ReconstructionError("The reconstruction failed its checks and was not added to the take: " + "; ".join(problems))
    # Removable filesystems may not support hard links. Their exclusive-copy
    # fallback can take time for a large take; keep it off the server loop.
    # No await between the last cancellation check and committing to publication.
    if progress:
        progress({"phase": "publishing", "file": final.name, "frames_done": total, "frames_total": total,
                  "seconds": round(time.monotonic() - started, 1)})
    publication_notes = await asyncio.to_thread(_publish_verified_video, partial, final)

    for s in stretches:
        if s["shows"].startswith("black"):
            s["black"] = True
    final_sha = await asyncio.to_thread(_sha256, final)
    manifest = {
        "schema": SCHEMA, "file": final.name, "sha256": final_sha, "made_utc": time.time(),
        "request": {"camera": request.camera, "fps": fps, "quality": request.quality, "audio": request.audio,
                    "size": request.size, "width": width, "height": height},
        "take": {"session_id": timeline.header.get("session_id"), "mode": timeline.header.get("mode"),
                 "show_data": show.name, "show_data_sha256": await asyncio.to_thread(_sha256, show), "show_data_complete": timeline.complete,
                 "duration": round(duration, 4), "paused_seconds": round(timeline.paused_seconds, 4),
                 "performance_frames": len(timeline.stages), "cuts": len(timeline.cuts) - 1,
                 "gestures": len(timeline.gestures)},
        "frames": total, "expected_seconds": round(expected, 4),
        "stretches": stretches, "frame_notes": frame_notes, "notes": [*timeline.notes, *publication_notes],
        "sound": [{"file": t.path.name, "sha256": t.sha256,
                   "source_id": t.source_id,
                   "placement": next((p["pieces"] for p in placements if p["file"] == t.path.name), []),
                   "mix": next((p.get("mix") for p in placements if p["file"] == t.path.name), None)} for t in sound],
        "sound_notes": sound_notes,
        "renderer": {**host_report, "files": {name: _sha256(REPO / name) for name in RENDERER_FILES},
                     "assets": await asyncio.to_thread(_source_asset_manifest, timeline.stages)},
        "verification": {"ffprobe": info, "decode": decoded},
        "render_seconds": round(time.monotonic() - started, 2),
    }
    manifest_path = take_dir / f"{final.stem}.json"
    with manifest_path.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, default=str)
    return manifest


def _publish_verified_video(partial: Path, final: Path) -> List[str]:
    """Publish without replacing an arrival, retaining the verified source on failure."""
    def collision() -> ReconstructionError:
        return ReconstructionError(f"{final.name} appeared while rendering; nothing was overwritten. "
                                   f"The verified video is retained at {partial.name}")

    try:
        os.link(partial, final)
    except FileExistsError as error:
        raise collision() from error
    except OSError:
        # An exists()+replace sequence can erase a file that arrives between
        # those calls. Exclusive creation claims the pathname atomically even
        # when links are unavailable. No successful manifest is written until
        # the complete copy has been flushed and closed.
        try:
            with partial.open("rb") as source, final.open("xb") as output:
                shutil.copyfileobj(source, output, length=1024 * 1024)
                output.flush()
                os.fsync(output.fileno())
        except FileExistsError as error:
            raise collision() from error
        except OSError as error:
            # Preserve both paths rather than risking someone else's file in a
            # cleanup race. The incomplete copy has no completion manifest.
            raise ReconstructionError(f"Video publication failed: {error}. The verified video is retained at "
                                      f"{partial.name}; {final.name} may be incomplete and has no manifest") from error
    try:
        partial.unlink()
    except OSError as error:
        return [f"The video was published, but its verified working copy remains at {partial.name}: {error}"]
    return []


def _unique(directory: Path, stem: str, suffix: str) -> Path:
    safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in stem)[:80]
    n = 1
    while True:
        candidate = directory / f"{safe}_{n:03d}{suffix}"
        if not candidate.exists() and not (directory / f"{safe}_{n:03d}.json").exists():
            return candidate
        n += 1


__all__ = ["ShowTimeline", "RenderHost", "Request", "SIZES", "ReconstructionError", "reconstruct", "find_browser",
           "check_camera", "plan_frame", "probe", "decode_check", "take_sound", "sound_placement", "SoundTrack"]
