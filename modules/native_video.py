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
ALLOWED = "allowed"
RULES = (ALLOWED, WITH_PERMISSION, NEVER)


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
    """Where the room on air is read from: ``RustCameraRuntime.room_on_air``.

    The source answers ``{"on_air": <the room's info with its recording rule, or None for no room>,
    "in_doubt": <None, or why the renderer's room is not known>}``.
    """
    global _room_rule
    _room_rule = source


def room_on_air() -> Optional[dict]:
    """The room the renderer shows, or None. Raises PermissionError when that cannot be known."""
    source = _room_rule
    if source is None:
        raise PermissionError("Recording a Rust camera is refused: the room on air is not reported, so it "
                              "cannot be checked. Turn on Rust camera control and start the renderer.")
    try:
        state = source()
    except Exception as exc:
        raise PermissionError(f"Recording a Rust camera is refused: the room on air could not be read "
                              f"({type(exc).__name__})") from exc
    if not isinstance(state, dict):
        raise PermissionError("Recording a Rust camera is refused: the room on air could not be read")
    doubt = state.get("in_doubt")
    if doubt:
        raise PermissionError(f"Recording a Rust camera is refused until the room is set again: {doubt}")
    info = state.get("on_air")
    if info is not None and not isinstance(info, dict):
        raise PermissionError("Recording a Rust camera is refused: the room on air could not be read")
    return info or None


def check_room(host_override: bool) -> Optional[dict]:
    """Refuse a Rust camera take in a room that may not be recorded, or whose room is not known.

    Fails closed: no report of the room, a report that cannot be read, a room change the renderer did not
    confirm, or a room without a known recording rule all refuse. Only a confirmed "no room" or a room
    whose rule allows it lets the take go ahead. Raises PermissionError.
    """
    info = room_on_air()
    if not info:
        return
    room = info.get("room") or info.get("id") or "this room"
    rule = info.get("recording")
    if rule not in RULES:
        raise PermissionError(f"Recording a Rust camera is refused: {room} has no known recording rule")
    if rule == NEVER:
        raise PermissionError(f"Recording is forbidden in {room}")
    if rule == WITH_PERMISSION and not host_override:
        raise PermissionError(f"Recording {room} requires consent")
    if info.get("voxel") and not info.get("voxel_render"):
        raise PermissionError("The renderer has not confirmed pixels for the selected voxel revision")
    return info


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


def take_tag(take: Optional[str]) -> Optional[str]:
    """The take id as the renderer accepts it (letters, digits, '-', '_', '.'; at most 128)."""
    if not take:
        return None
    tag = "".join(c if (c.isascii() and c.isalnum()) or c in "-_." else "_" for c in str(take))[:128]
    return tag or None


def ffmpeg_input(endpoint: str, profile: Any = None, take: Optional[str] = None) -> List[str]:
    """FFmpeg input arguments that read one Rust camera at the profile's size and frame rate.

    ``take`` tags the renderer's feed, so the take's report finds its own account and no other.
    """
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
    tag = take_tag(take)
    if tag:
        url += f"&take={tag}"
    return ["-headers", f"{limit.header}: {limit.key}\r\n", "-f", "rawvideo", "-pix_fmt", "rgba",
            "-video_size", f"{width}x{height}", "-framerate", str(fps), "-i", url]


# How far ahead a take's (or a resume's) shared start is set: long enough for every camera's
# encoder to open and ask for its feed, so on an ordinary computer none of them starts late.
START_LEAD_SECONDS = 0.25


def with_start(cmd: List[str], start_unix: float) -> List[str]:
    """The command asking the renderer to begin this feed on the shared slot at ``start_unix``.

    Every Rust camera of one start or resume gets the same moment, so their files begin on the same
    frame. A feed that opens after it gets black for the frames it missed, counted by the renderer as
    missing coverage, so it still lines up with the others.
    """
    out = list(cmd)
    for index, part in enumerate(out):
        if isinstance(part, str) and part.startswith("http://") and "/video/" in part:
            base, _, query = part.partition("?")
            kept = [pair for pair in query.split("&") if pair and not pair.startswith("start=")]
            out[index] = base + "?" + "&".join(kept + [f"start={start_unix:.6f}"])
    return out


# How far ahead a pause or stop ends a take's feeds: just long enough for the request to reach the renderer.
END_LEAD_SECONDS = 0.15


def end_feeds(take: Optional[str], at: float, timeout: float = 2.0) -> int:
    """Have the renderer end every live feed of ``take`` on the frame at ``at``. Returns how many it ended.

    Each encoder then reaches the end of its feed and finishes its file by itself, so every Rust camera of
    the take stops on the same frame. 0 when the renderer cannot be asked; the caller stops them as before.
    """
    limit = provider()
    tag = take_tag(take)
    if limit is None or not tag:
        return 0
    request = urllib.request.Request(f"http://{limit.host}:{limit.port}/video/end?take={tag}&at={at:.6f}",
                                     headers={limit.header: limit.key})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return int(json.loads(response.read().decode("utf-8")).get("ended") or 0)
    except Exception as exc:  # an older renderer, or one that has gone: stop the encoders the ordinary way
        logger.warning("Could not end take %s's camera feeds together: %s", tag, exc)
        return 0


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
    query = url.split("?", 1)[1] if "?" in url else ""
    take = next((part.split("=", 1)[1] for part in query.split("&") if part.startswith("take=")), None)
    request = urllib.request.Request(f"http://{limit.host}:{limit.port}/video/feeds", headers={limit.header: limit.key})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            report = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError) as exc:
        logger.warning("Could not read the renderer's feed account for %s: %s", cam, exc)
        return None
    everything = list(report.get("finished") or []) + list(report.get("live") or [])
    if take:
        # The feed says which take it belongs to: only this take's pieces, whoever else reads the camera.
        feeds = [feed for feed in everything if feed.get("camera_id") == cam and feed.get("take") == take]
    else:
        # A command from before takes were tagged: the camera's feeds that started with this take.
        feeds = [feed for feed in everything
                 if feed.get("camera_id") == cam and float(feed.get("started_unix") or 0) >= started_at - 1.0]
    if not feeds:
        return None
    feeds.sort(key=lambda feed: float(feed.get("started_unix") or 0))
    total = {name: sum(int(feed.get(name) or 0) for feed in feeds)
             for name in ("written", "queued", "drawn", "duplicated", "dropped", "black", "unwritten_at_end",
                          "missing_at_start")}
    fps = max(int(feed.get("fps") or 0) for feed in feeds) or 1
    max_backlog = max(int(feed.get("max_backlog") or 0) for feed in feeds)
    gaps = sorted({feed["last_gap"] for feed in feeds if feed.get("last_gap")})
    return {"camera_id": cam, "take": take, "pieces": feeds, **total, "black_reasons": gaps,
            "max_backlog": max_backlog, "max_backlog_seconds": round(max_backlog / fps, 3),
            "unwritten_seconds": round(total["unwritten_at_end"] / fps, 3),
            "missing_at_start_seconds": round(total["missing_at_start"] / fps, 3),
            "first_picture_unix": feeds[0].get("first_slot_unix")}
