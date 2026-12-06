"""Camera video from the Rust renderer, for the studio's own recorder.

The renderer (rust_crate/src/camera_video.rs) draws any registered camera at the size and frame rate asked
for, and serves it as raw RGBA pictures over HTTP on 127.0.0.1 only. Each reader must send the per-run video
key in a request header. RustCameraRuntime asks the renderer for that key when it connects and registers it
here; FFmpegCaptureEngine then reads a ``rust://<camera>`` source like any other camera.

The key is a secret for the life of one renderer run. It is kept in memory only: it never goes into a log
line, a take's metadata or a report. ``redact`` blanks it in any command that is shown or logged.

Added 2026-12-06 by Claude Opus 5.5 (AI, Anthropic), branch claude/studio-multicam-recording-2026-12-06.
"""
from __future__ import annotations

import json
import logging
import math
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

PROTOCOL = "pubcast.renderer.video.v1"
SCHEME = "rust://"
DEFAULT_SIZE = (1920, 1080)
DEFAULT_FPS = 30
_REDACTED = "x-pubcast-video-key: [redacted]"

# Rooms with these rules may not be recorded by a Rust camera (rust_stage.recording_rule).
NEVER = "never"
WITH_PERMISSION = "with_permission"


@dataclass(frozen=True)
class VideoProvider:
    host: str
    port: int
    header: str
    key: str
    max_fps: int
    max_width: int
    max_height: int

    def public(self) -> Dict[str, Any]:
        """What may be shown: everything but the key."""
        return {"host": self.host, "port": self.port, "max_fps": self.max_fps,
                "max_width": self.max_width, "max_height": self.max_height}


_lock = threading.Lock()
_provider: Optional[VideoProvider] = None
_room_rule: Optional[Callable[[], Optional[dict]]] = None


def set_provider(reply: Dict[str, Any]) -> VideoProvider:
    """Register the renderer's answer to the ``key`` request. Raises ValueError if it is not usable."""
    global _provider
    if reply.get("ok") is not True:
        raise ValueError(str(reply.get("error") or "the renderer refused the video request"))
    host = str(reply.get("host") or "")
    if host != "127.0.0.1":
        # The feed carries pictures of people; it is only ever read on this machine.
        raise ValueError(f"the renderer offered video on {host!r}, not 127.0.0.1")
    key, header = str(reply.get("key") or ""), str(reply.get("header") or "")
    if len(key) < 32 or not header or any(c in key + header for c in "\r\n:"):
        raise ValueError("the renderer's video key or header is malformed")
    provider = VideoProvider(host=host, port=int(reply["port"]), header=header, key=key,
                             max_fps=int(reply.get("max_fps") or 60), max_width=int(reply.get("max_width") or 3840),
                             max_height=int(reply.get("max_height") or 2160))
    with _lock:
        _provider = provider
    return provider


def clear_provider() -> None:
    global _provider
    with _lock:
        _provider = None


def provider() -> Optional[VideoProvider]:
    with _lock:
        return _provider


def available() -> bool:
    return provider() is not None


def is_native(transport: Any, endpoint: Any) -> bool:
    value = getattr(transport, "value", transport)
    return str(value).lower() == "voxel_3d" and str(endpoint or "").startswith(SCHEME)


def camera_id(endpoint: str) -> str:
    return endpoint[len(SCHEME):] if endpoint.startswith(SCHEME) else endpoint


def set_room_source(source: Optional[Callable[[], Optional[dict]]]) -> None:
    """Where the room on air is read from: RustCameraRuntime's ``stage_info`` (it carries the room's rule)."""
    global _room_rule
    _room_rule = source


def room_on_air() -> Optional[dict]:
    source = _room_rule
    if source is None:
        return None
    try:
        info = source()
    except Exception:
        return None
    return info if isinstance(info, dict) else None


def check_room(host_override: bool) -> None:
    """Refuse a Rust camera take in a room that may not be recorded. Raises PermissionError."""
    info = room_on_air()
    if not info:
        return
    rule = str(info.get("recording") or "allowed")
    room = info.get("room") or info.get("id") or "this room"
    if rule == NEVER:
        raise PermissionError(f"Recording is forbidden in {room}")
    if rule == WITH_PERMISSION and not host_override:
        raise PermissionError(f"Recording {room} requires consent")


def _size_and_rate(profile: Any, limit: VideoProvider) -> tuple[int, int, int]:
    width, height = DEFAULT_SIZE
    resolution = str(getattr(profile, "resolution", "") or "")
    if "x" in resolution:
        try:
            width, height = (int(part) for part in resolution.lower().split("x", 1))
        except ValueError:
            width, height = DEFAULT_SIZE
    # The renderer draws even sizes only (4:2:0 video needs them anyway).
    width, height = max(16, width - width % 2), max(16, height - height % 2)
    if width > limit.max_width or height > limit.max_height:
        raise ValueError(f"the renderer draws at most {limit.max_width}x{limit.max_height}; "
                         f"this profile asks for {width}x{height}")
    fps = DEFAULT_FPS
    rate = str(getattr(profile, "frame_rate", "") or "")
    if rate:
        try:
            if "/" in rate:
                top, bottom = rate.split("/", 1)
                value = float(top) / float(bottom)
            else:
                value = float(rate)
            # Whole frames per second, rounded up: 59.94 is drawn at 60 and FFmpeg's -r then sets the exact rate.
            fps = int(math.ceil(value - 1e-6))
        except (ValueError, ZeroDivisionError):
            fps = DEFAULT_FPS
    if not 1 <= fps <= limit.max_fps:
        raise ValueError(f"the renderer draws 1 to {limit.max_fps} frames a second; this profile asks for {rate}")
    return width, height, fps


def ffmpeg_input(endpoint: str, profile: Any = None) -> List[str]:
    """FFmpeg input arguments that read one Rust camera at the profile's size and frame rate."""
    limit = provider()
    if limit is None:
        raise ValueError("The Rust renderer's camera video is not connected, so this camera cannot be recorded yet. "
                         "Start the renderer with Rust camera control on (PUBCAST_ENABLE_RUST_CAMERA_CONTROL=1).")
    if profile is not None and getattr(profile, "is_audio_only", False):
        raise ValueError("A Rust camera has picture only; an audio-only profile cannot record it")
    width, height, fps = _size_and_rate(profile, limit)
    cam = camera_id(endpoint)
    if not cam or any(c in cam for c in "/?#&% \r\n"):
        raise ValueError(f"not a Rust camera id: {cam!r}")
    url = f"http://{limit.host}:{limit.port}/video/{cam}?width={width}&height={height}&fps={fps}"
    return ["-headers", f"{limit.header}: {limit.key}\r\n", "-f", "rawvideo", "-pix_fmt", "rgba",
            "-video_size", f"{width}x{height}", "-framerate", str(fps), "-i", url]


def uses_native(cmd: List[str]) -> bool:
    return any(isinstance(part, str) and part.startswith("http://") and "/video/" in part for part in cmd) and "-headers" in cmd


def redact(cmd: List[str]) -> List[str]:
    """The command with the video key blanked, for logs and anything shown."""
    out = list(cmd)
    for index, part in enumerate(out[:-1]):
        if part == "-headers":
            out[index + 1] = _REDACTED
    return out


def refresh(cmd: List[str]) -> List[str]:
    """The command with the current renderer's key, for a source resumed after the renderer restarted."""
    limit = provider()
    out = list(cmd)
    if limit is None:
        return out
    for index, part in enumerate(out[:-1]):
        if part == "-headers":
            out[index + 1] = f"{limit.header}: {limit.key}\r\n"
        elif isinstance(part, str) and part.startswith("http://127.0.0.1:") and "/video/" in part:
            out[index] = f"http://{limit.host}:{limit.port}/video/" + part.split("/video/", 1)[1]
    return out


def feed_account(cmd: List[str], started_at: float, timeout: float = 3.0) -> Optional[Dict[str, Any]]:
    """What the renderer says it did for this source's feeds: pictures drawn, repeated, black.

    One entry per piece of the recording (a pause ends a piece). None when the renderer cannot be asked.
    """
    limit = provider()
    url = next((part for part in cmd if isinstance(part, str) and "/video/" in part), None)
    if limit is None or url is None:
        return None
    cam = url.split("/video/", 1)[1].split("?", 1)[0]
    request = urllib.request.Request(f"http://{limit.host}:{limit.port}/video/feeds", headers={limit.header: limit.key})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            report = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError) as exc:
        logger.warning("Could not read the renderer's feed account for %s: %s", cam, exc)
        return None
    feeds = [feed for feed in list(report.get("finished") or []) + list(report.get("live") or [])
             if feed.get("camera_id") == cam and float(feed.get("started_unix") or 0) >= started_at - 1.0]
    if not feeds:
        return None
    total = {name: sum(int(feed.get(name) or 0) for feed in feeds)
             for name in ("written", "drawn", "duplicated", "dropped", "black")}
    gaps = sorted({feed["last_gap"] for feed in feeds if feed.get("last_gap")})
    return {"camera_id": cam, "pieces": feeds, **total, "black_reasons": gaps,
            "first_picture_unix": feeds[0].get("first_slot_unix")}
