"""
modules/capture.py  —  PubCast AI FFmpeg Capture Engine
=========================================================
Sits alongside RecordingService. When a session is ACTIVE,
FFmpegCaptureEngine spawns one FFmpeg process per source,
writes real media files into the session directory, and
registers them as RecordingArtifacts when stopped.

Transport → FFmpeg input mapping
---------------------------------
  virtual      → lavfi testsrc (safe fallback, always works)
  file         → -i <endpoint>
  rtmp         → -i rtmp://...
  srt          → -i srt://...
  ndi          → -i 'device_name()=<endpoint>' via libndi_newtek (if available)
  voxel_3d     → -i <endpoint> (TCP stream from Rust renderer)

Environment:
  PUBCAST_FFMPEG   path to ffmpeg binary  (default: ffmpeg on PATH)
"""
from __future__ import annotations

from modules import production_clock
import asyncio
from .armed_microphone import ArmedMicrophone
import logging
import os
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit, urlunsplit

from . import child_lifetime, native_video

logger = logging.getLogger(__name__)

# ── FFmpeg resolution ──────────────────────────────────────────────────────────
def _ffmpeg_bin() -> str:
    env = os.environ.get("PUBCAST_FFMPEG", "")
    if env and Path(env).is_file():
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise EnvironmentError(
        "ffmpeg not found. Install ffmpeg and ensure it is on PATH, "
        "or set the PUBCAST_FFMPEG environment variable to the binary path."
    )


# ── Transport → FFmpeg input builder ─────────────────────────────────────────
_LISTEN_HOSTS = {"0.0.0.0", "::", "[::]"}
# FFmpeg's default 5 s look at a live stream before it starts encoding is time during which the take is already
# running; 2 s is enough to see the picture and sound of a phone or camera and halves the delay.
_LIVE_PROBE = ["-analyzeduration", "2000000", "-probesize", "2000000"]


def _is_listener(endpoint: str) -> bool:
    """True when the endpoint names this machine's own address, i.e. the camera connects to us."""
    try:
        return (urlsplit(endpoint).hostname or "") in {h.strip("[]") for h in _LISTEN_HOSTS}
    except ValueError:
        return False


def _srt_endpoint(endpoint: str) -> str:
    """SRT defaults to calling out; an endpoint on 0.0.0.0 means "wait for the camera", so say so."""
    if not _is_listener(endpoint):
        return endpoint
    parts = urlsplit(endpoint)
    if "mode=" in parts.query:
        return endpoint
    query = (parts.query + "&" if parts.query else "") + "mode=listener"
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


def _webcam_input(endpoint: str) -> List[str]:
    """A camera attached to this machine. ``/dev/videoN`` is Linux, ``avfoundation:N`` macOS, anything else DirectShow."""
    if endpoint.startswith("/dev/"):
        return ["-f", "v4l2", "-i", endpoint]
    if endpoint.lower().startswith("avfoundation:"):
        return ["-f", "avfoundation", "-framerate", "30", "-i", endpoint.split(":", 1)[1]]
    device = endpoint if endpoint.lower().startswith("video=") else f"video={endpoint}"
    return ["-f", "dshow", "-i", device]


def _build_ffmpeg_input(transport: str, endpoint: str, profile: Any = None, take: Optional[str] = None) -> List[str]:
    """Return the FFmpeg input argument list for a given camera source.

    ``profile`` sets the size and frame rate a Rust camera is drawn at, and ``take`` tags its feed so the
    take's report reads its own account; other sources ignore both.
    """
    t = transport.lower()

    if t == "virtual":
        # Lavfi test pattern — reliable fallback that always works
        return ["-f", "lavfi", "-i", "testsrc=size=1920x1080:rate=30"]

    if t == "file":
        return ["-re", "-i", endpoint]          # -re = real-time read-back

    if t == "rtmp":
        # A phone app or camera that PUSHES to us: an endpoint on 0.0.0.0 makes FFmpeg the server and wait for it.
        return (["-listen", "1"] if _is_listener(endpoint) else []) + _LIVE_PROBE + ["-i", endpoint]

    if t == "srt":
        return _LIVE_PROBE + ["-i", _srt_endpoint(endpoint)]

    if t == "rtsp":
        # IP cameras. TCP avoids the dropped-packet corruption UDP gives over Wi-Fi.
        return ["-rtsp_transport", "tcp"] + _LIVE_PROBE + ["-i", endpoint]

    if t == "webcam":
        return _webcam_input(endpoint)

    if t == "ndi":
        # Requires FFmpeg built with libndi_newtek
        return ["-f", "libndi_newtek", "-i", endpoint]

    if t == "voxel_3d":
        if endpoint.startswith("rust://"):
            # Drawn by the Rust renderer for this recording (modules/native_video.py).
            return native_video.ffmpeg_input(endpoint, profile, take)
        return ["-i", endpoint]

    # Unknown — try as raw input and hope for the best
    logger.warning("Unknown transport '%s' for endpoint '%s' — using raw -i", t, endpoint)
    return ["-i", endpoint]


# Profiles name codecs the way the container does ("vp9", "opus"); FFmpeg's encoders have other names.
# Without this translation FFmpeg exits at once ("Unknown encoder 'vp9'") and nothing is recorded.
_ENCODER_ALIASES = {
    "h264": "libx264", "avc": "libx264", "h265": "libx265", "hevc": "libx265",
    "vp8": "libvpx", "vp9": "libvpx-vp9", "opus": "libopus", "mp3": "libmp3lame",
}


def _encoder(name: str) -> str:
    return _ENCODER_ALIASES.get(str(name).lower(), name)


def _live_encoder_args(video_codec: str) -> List[str]:
    """Settings that let a software encoder keep up with a live source.

    x264's default preset ("medium") encodes the 1080p/59.94 broadcast profile at roughly half real time on a
    two-core machine, so a stopped recording was silently much shorter than the take. "veryfast" keeps up at a
    small cost in compression. Set PUBCAST_CAPTURE_X264_PRESET (any x264 preset name) to change it.
    """
    if video_codec == "libx264":
        return ["-preset", os.environ.get("PUBCAST_CAPTURE_X264_PRESET", "veryfast")]
    if video_codec == "libvpx-vp9":
        return ["-deadline", "realtime", "-cpu-used", "8", "-row-mt", "1"]
    return []


def _ffmpeg_bitrate(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    clean = str(value).strip()
    lower = clean.lower()
    if lower.endswith("mbps"):
        return clean[:-4] + "M"
    if lower.endswith("kbps"):
        return clean[:-4] + "k"
    return clean


# ── Encoding profile → FFmpeg output args ─────────────────────────────────────
def _file_stem(name: str) -> str:
    """A source or input name as a plain file name: no folder separators in either style, no drive colon."""
    return str(name).replace("/", "_").replace("\\", "_").replace(":", "_")


_LOG_SUFFIX = ".ffmpeg.log"


def _names_in_use(session_dir: Path) -> set:
    """Every media name already present in ``session_dir``, folded for case-insensitive folders.

    A file left by an earlier recording (or another take's file in the same folder) is never a
    fresh name: FFmpeg runs with ``-n`` and would refuse to start on it, and before that change it
    overwrote it. A log whose media is gone still holds the name, so its log is not replaced either.
    """
    try:
        entries = [entry.name for entry in session_dir.iterdir()]
    except FileNotFoundError:
        return set()
    names = set()
    for name in entries:
        folded = name.casefold()
        names.add(folded)
        if folded.endswith(_LOG_SUFFIX):
            names.add(folded[: -len(_LOG_SUFFIX)])
    return names


def _reserve_output_path(session_dir: Path, stem: str, ext: str, reserved: set) -> Path:
    """The file this source records to, different from every file already given out in this take.

    Two different source ids can clean to the same stem ("cam/a" and "cam_a"), and Windows and macOS
    folders treat names that differ only in case as one file; either would make two cameras overwrite
    each other's recording. The second and later ones get -2, -3 ... so every source keeps its own file.
    ``reserved`` starts with the names already in the folder (``_names_in_use``), so a file from
    earlier is skipped the same way.
    """
    candidate, number = session_dir / f"{stem}.{ext}", 2
    while candidate.name.casefold() in reserved:
        candidate = session_dir / f"{stem}-{number}.{ext}"
        number += 1
    reserved.add(candidate.name.casefold())
    return candidate


def _probe(path: Path) -> Optional[dict]:
    """Duration and stream kinds of a media file, from ffprobe; None when ffprobe is not there."""
    probe = shutil.which(os.environ.get("PUBCAST_FFPROBE", "") or "ffprobe")
    if not probe:
        return None
    import json
    import subprocess
    try:
        out = subprocess.run([probe, "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of", "json",
                              str(path)], capture_output=True, timeout=120, check=True).stdout
        data = json.loads(out)
        duration = float(data.get("format", {}).get("duration"))
    except (subprocess.SubprocessError, OSError, ValueError, TypeError):
        return {}
    return {"duration": duration, "streams": sorted(s.get("codec_type") for s in data.get("streams", []))}


_JOIN_UNCHECKED = "ffprobe was not found, so the joined file's length and streams could not be checked"


def _joined_problem(joined: Path, pieces: List[Path]) -> Optional[str]:
    """Why ``joined`` does not hold what ``pieces`` held, or None when it does.

    ``_JOIN_UNCHECKED`` when there is no ffprobe to read it back: the size alone does not prove the join."""
    size = joined.stat().st_size
    total = sum(p.stat().st_size for p in pieces)
    if size < 0.9 * total:
        return f"the joined file holds {size} bytes; the pieces hold {total}"
    found = _probe(joined)
    if found is None:
        return _JOIN_UNCHECKED
    parts = [_probe(p) or {} for p in pieces]
    if not found or any(not part for part in parts):
        return "the joined file or a piece could not be read back"
    expected = sum(part["duration"] for part in parts)
    if abs(found["duration"] - expected) > 0.5 + 0.1 * len(parts):
        return f"the joined file lasts {found['duration']:.2f} s; the pieces last {expected:.2f} s"
    if any(part["streams"] != found["streams"] for part in parts):
        return "the pieces do not all carry the same picture and sound streams"
    return None


def _measure_pieces(cp: "_CaptureProcess") -> None:
    """Read every finished piece's real length from its file (ffprobe), once, before any join removes it."""
    for piece in cp.all_pieces():
        name = piece.path.name
        if name in cp.piece_seconds or not piece.path.is_file() or piece.path.stat().st_size == 0:
            continue
        found = _probe(piece.path)
        if found and found.get("duration") is not None:
            cp.piece_seconds[name] = float(found["duration"])


def _piece_timing(cp: "_CaptureProcess", pieces: List["_Piece"], end: float) -> List[dict]:
    """Where each piece of this recording sits on the shared media clock, so files can be lined up.

    Every piece is anchored at its end. A pause or stop asks FFmpeg to finish at a known moment (``stopped_at``),
    so the piece's first sample is that moment less its real length. When FFmpeg ended on its own before that
    (a camera or guest dropped), its log stopped being written when it ended, so the log's last write is the end.
    Without a measured length the spawn time is the only clue, and the entry says so.
    """
    out: List[dict] = []
    for index, piece in enumerate(pieces, 1):
        stop = piece.stopped_at or end
        media = cp.piece_seconds.get(piece.path.name)
        # Progress EOF and stop share a clock even across a system date change.
        exited = piece.exited_at
        try:
            if exited is None and piece.log_path and piece.log_path.exists():
                age = time.time() - piece.log_path.stat().st_mtime
                exited = max(piece.started_at, production_clock.media_time() - age)
        except OSError:
            exited = None
        ended_early = exited is not None and exited < stop - 1.0
        last = exited if ended_early else stop
        entry = {"piece": index, "file": piece.path.name, "spawned_at": round(piece.started_at, 4),
                 "media_seconds": None if media is None else round(media, 4), "ended_early": ended_early}
        if media is not None and piece.content_start is not None:
            start = piece.content_start
            entry.update(start=round(start, 4), end=round(start + media, 4), anchored="measured",
                         startup_seconds=round(start - piece.started_at, 4),
                         tail_lost_seconds=round(max(0.0, last - (start + media)), 4))
        elif media is None:
            entry.update(start=round(piece.started_at, 4), end=round(last, 4), anchored="spawn")
        else:
            start = max(piece.started_at, last - media)
            entry.update(start=round(start, 4), end=round(start + media, 4), anchored="end",
                         startup_seconds=round(start - piece.started_at, 4))
        out.append(entry)
    return out


# What a live recording loses if its encoder or the host dies mid-take (found by tests/test_recording_faults_e2e.py,
# 2026-11-27). A plain MP4/MOV writes its index only at the end, so a killed encoder left a file nothing can open:
# the whole camera was lost. WebM/MKV is readable, but FFmpeg held up to 5 s (or 5 MB) per cluster in memory, and a
# camera killed in its first seconds left an empty file. Live capture therefore writes MP4/MOV as fragments
# (ISO BMFF, read by FFmpeg, browsers and current editors), and closes a WebM/MKV cluster every second. Either way
# a crash costs about a second, not the take.
_CRASH_SAFE_MUXING = {
    ".mp4": ["-movflags", "+frag_keyframe+empty_moov+default_base_moof", "-frag_duration", "1000000"],
    ".mov": ["-movflags", "+frag_keyframe+empty_moov+default_base_moof", "-frag_duration", "1000000"],
    ".m4a": ["-movflags", "+frag_keyframe+empty_moov+default_base_moof", "-frag_duration", "1000000"],
    ".webm": ["-cluster_time_limit", "1000", "-cluster_size_limit", "1048576"],
    ".mkv": ["-cluster_time_limit", "1000", "-cluster_size_limit", "1048576"],
}


def _build_ffmpeg_output(profile, output_path: Path, *, live: bool = True) -> List[str]:
    """Return FFmpeg codec/output arguments from an EncodingProfile.

    ``live`` (recording from a camera) makes the file survive a crash of its encoder or the host; an offline
    render (``live=False``) is written the ordinary way.
    """
    args: List[str] = []

    if profile.video_codec and not profile.is_audio_only:
        video_codec = _encoder(profile.video_codec)
        args += ["-c:v", video_codec] + _live_encoder_args(video_codec)
        video_bitrate = _ffmpeg_bitrate(profile.video_bitrate)
        if video_bitrate:
            args += ["-b:v", video_bitrate]
        if profile.resolution:
            w, h = profile.resolution.split("x")
            args += ["-s", f"{w}x{h}"]
        if profile.frame_rate:
            args += ["-r", profile.frame_rate]
        if video_codec == "libx264":
            args += ["-pix_fmt", "yuv420p"]
    else:
        args += ["-vn"]   # no video

    if profile.audio_codec:
        args += ["-c:a", _encoder(profile.audio_codec)]
        audio_bitrate = _ffmpeg_bitrate(profile.audio_bitrate)
        if audio_bitrate:
            args += ["-b:a", audio_bitrate]
    else:
        args += ["-an"]

    if profile.is_audio_only:
        # Write each sound packet as it is made. Without this FFmpeg writes a WAV in 256 KB blocks (2.7 s of 48 kHz
        # mono): live meters cannot read finer than that, and a crash loses whatever is still in the block.
        args += ["-flush_packets", "1"]
        if Path(output_path).suffix.lower() == ".wav":
            # Reserve room for a 64-bit data length on long recordings.
            args += ["-rf64", "auto"]
    elif live:
        muxing = _CRASH_SAFE_MUXING.get(Path(output_path).suffix.lower())
        if muxing:
            args += muxing + ["-flush_packets", "1"]

    args.append(str(output_path))
    return args


_STARTUP_CHECK_SECONDS = 0.6   # how long to wait before asking whether FFmpeg is still running
_LAG_SPEED = 0.97              # encode speed (x real time) below which the take is reported as short
# Exit codes of an FFmpeg that was stopped on purpose: 0 after "q", 255 after it handled a stop
# signal, -15 when the stop signal ended it. Anything else means the encoder failed.
_STOPPED_CLEANLY = (0, 255, -15)


class PauseUnsupported(RuntimeError):
    """A pause could not stop every encoder of a take, so the take was left recording."""


@dataclass
class _Piece:
    """One stretch of a source's recording: from a start or resume to the pause or stop after it."""
    path: Path
    log_path: Optional[Path]
    started_at: float
    stopped_at: Optional[float] = None
    returncode: Optional[int] = None
    content_start: Optional[float] = None     # measured: the wall time this piece's first sample was recorded
    exited_at: Optional[float] = None


class _ClockProbe:
    """Where one FFmpeg's output sits on the wall clock, measured from its own progress reports.

    FFmpeg reports how much it has written (out_time) on stdout, every ``_PROGRESS_PERIOD`` seconds. If T seconds
    of a real-time source were written by wall time A, its first sample was recorded no later than A - T; the
    smallest A - T seen is the tightest such bound, reached when the output was most caught up with the input. This
    holds whatever the input does: a device slow to open, a network stream buffered while FFmpeg works out its
    format, or a stop that drops what was still queued.

    The bound may fall a little before FFmpeg was started, and is kept when it does. A network source sends its
    sound in packets that each hold a stretch already recorded (an MPEG-TS microphone: about 0.36 s of AAC per
    packet), so the first packet FFmpeg receives began before FFmpeg existed. Holding the start at the spawn moment
    instead put every piece at a different point of that stretch, and after a pause the sound came back up to a
    third of a second out of step (0.10 to 0.15 s with FFmpeg 7.1.6, 0.22 s with 8.1, measured 2026-12-06 and 07;
    FFmpeg 6.1 reports as each packet is written, and its bounds happened to land after the spawn). A report that puts the start more than
    ``_MAX_EARLY_SECONDS`` before the spawn is longer than any packet, so it is not believed.
    """

    def __init__(self, spawned_at: float):
        self.spawned_at = spawned_at
        self.exited_at: Optional[float] = None
        self.best: Optional[float] = None
        self.reports = 0
        self.task: Optional[asyncio.Task] = None

    def observe(self, wall: float, out_seconds: float) -> None:
        if out_seconds <= 0:
            return
        self.reports += 1
        bound = wall - out_seconds
        if bound < self.spawned_at - _MAX_EARLY_SECONDS:
            return
        if self.best is None or bound < self.best:
            self.best = bound

    @property
    def content_start(self) -> Optional[float]:
        return self.best

    async def read(self, stream: Optional[asyncio.StreamReader]) -> None:
        if stream is None:
            return
        try:
            while True:
                line = await stream.readline()
                if not line:
                    self.exited_at = production_clock.media_time()
                    return
                if line.startswith(b"out_time_us="):
                    try:
                        self.observe(production_clock.media_time(), int(line.split(b"=", 1)[1]) / 1_000_000)
                    except ValueError:
                        pass
        except (asyncio.CancelledError, ConnectionError, OSError):
            return


# Report every 50 ms. FFmpeg 8.1 reports on a timer (every 0.5 s by default), not as each packet is written (6.1
# does), so with sound arriving in 0.36 s packets a half-second timer rarely looks just after one lands: even with
# the start no longer held at the spawn, two pieces were placed 38 ms apart from where their beeps put them
# (measured 2026-12-07). -stats_period has been in FFmpeg since 4.4, and segmented_capture.py already passes it.
_PROGRESS_PERIOD = 0.05
_MAX_EARLY_SECONDS = 1.0     # the longest stretch one packet of live sound is taken to hold
_PROGRESS_ARGS = ["-progress", "pipe:1", "-stats_period", f"{_PROGRESS_PERIOD:g}"]


# ── Per-source process handle ─────────────────────────────────────────────────
@dataclass
class _CaptureProcess:
    """One source's recording.

    A pause finishes the file the running FFmpeg is writing and ends that FFmpeg, so nothing at all is read
    from the camera while the take is paused. Suspending FFmpeg instead (SIGSTOP, or NtSuspendProcess on
    Windows) only delays the recording: a live camera keeps sending, the stream waits in the network buffer,
    and on resume FFmpeg writes the paused stretch into the file (measured 2026-11-25: a 5 s pause in 8 s of
    recording gave a 13.9 s file from an SRT camera). Resume starts a new FFmpeg on the same camera writing
    the next piece, and stop joins the pieces into ``output_path`` without re-encoding them.
    """
    source_id: str
    output_path: Path
    proc: asyncio.subprocess.Process
    started_at: float = field(default_factory=production_clock.media_time)
    log_path: Optional[Path] = None
    stopped_at: Optional[float] = None
    cmd: List[str] = field(default_factory=list)     # the FFmpeg command; its last item is the file it writes
    # The renderer was asked to end this Rust camera's feed on the take's shared frame, so FFmpeg is
    # given a moment to reach the end of its feed and finish by itself before it is told to stop.
    ending_together: bool = False
    paused: bool = False
    paused_since: Optional[float] = None
    paused_seconds: float = 0.0        # time spent paused, finished pauses only
    pieces: List[_Piece] = field(default_factory=list)   # finished pieces, oldest first
    current_path: Optional[Path] = None                  # the file the running FFmpeg writes
    piece_started_at: Optional[float] = None
    join: Dict[str, Any] = field(default_factory=dict)   # what stop did with the pieces, when there was more than one
    piece_seconds: Dict[str, float] = field(default_factory=dict)  # each piece's real length, measured before any join
    feed: Optional[ArmedMicrophone] = None
    clock: Optional[_ClockProbe] = None      # the running piece's measured place on the wall clock

    def __post_init__(self) -> None:
        if self.current_path is None:
            self.current_path = self.output_path
        if self.piece_started_at is None:
            self.piece_started_at = self.started_at

    @property
    def ended(self) -> bool:
        """True when this source records nothing more on its own: its FFmpeg exited without being paused."""
        return self.proc.returncode is not None and not self.paused

    def all_pieces(self, at: Optional[float] = None) -> List[_Piece]:
        """Every piece so far, the one being written included."""
        pieces = list(self.pieces)
        if not self.paused:
            pieces.append(_Piece(self.current_path, self.log_path, self.piece_started_at,
                                 self.stopped_at or at, self.proc.returncode,
                                 self.feed.first_sample if self.feed else (self.clock.content_start if self.clock else None),
                                  self.clock.exited_at if self.clock else None))
        return pieces

    def suspended_seconds(self, at: Optional[float] = None) -> float:
        """Seconds this source has been paused, counting a pause still in progress."""
        current = ((at or production_clock.media_time()) - self.paused_since) if self.paused_since is not None else 0.0
        return self.paused_seconds + max(0.0, current)

    async def _finish(self) -> None:
        """Have FFmpeg finish the file it is writing: "q" first, then the stop signal, then kill."""
        if self.ending_together:
            self.ending_together = False
            try:
                await asyncio.wait_for(self.proc.wait(), timeout=3.0)
            except asyncio.TimeoutError:
                pass   # the feed did not end; stop it the ordinary way
        if self.proc.returncode is not None:
            return
        try:
            if self.feed:
                self.feed.detach()
            elif self.proc.stdin:
                self.proc.stdin.write(b"q")
                await self.proc.stdin.drain()
        except (BrokenPipeError, ConnectionResetError):
            # FFmpeg cannot hear "q". Waiting for it to end by itself would hang on a live camera,
            # which never ends, so it gets the same grace time and then the stop signal.
            pass
        try:
            await asyncio.wait_for(self.proc.wait(), timeout=8.0)
        except asyncio.TimeoutError:
            try:
                self.proc.terminate()
                await asyncio.wait_for(self.proc.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                self.proc.kill()
                await self.proc.wait()

    async def pause(self) -> bool:
        """Finish this source's current piece. False when there was nothing recording to pause."""
        if self.paused or (self.proc.returncode is not None and not self.ending_together):
            return False
        at = production_clock.media_time()
        await self._finish()
        await self._clock_done()
        self.pieces.append(_Piece(self.current_path, self.log_path, self.piece_started_at, at, self.proc.returncode,
                                  self.feed.first_sample if self.feed else (self.clock.content_start if self.clock else None),
                                  self.clock.exited_at if self.clock else None))
        self.paused, self.paused_since = True, at
        logger.info("Capture for %s paused (piece %d ended, rc=%s)", self.source_id, len(self.pieces),
                    self.proc.returncode)
        return True

    async def terminate(self) -> None:
        # A failed/cancelled start may already have ended this encoder while
        # retaining its handle for artifact registration. That later stop must
        # not extend the capture window after the process finished.
        if self.stopped_at is None or self.proc.returncode is None:
            self.stopped_at = production_clock.media_time()
        if self.feed:
            await self.feed.close()
        if self.paused:
            # Nothing is running: the last piece was finished when the take was paused.
            self.paused_seconds += self.stopped_at - (self.paused_since or self.stopped_at)
            self.paused_since = None
            return
        await self._finish()
        await self._clock_done()
        logger.info("Capture process for %s finished (rc=%s)", self.source_id, self.proc.returncode)

    async def _clock_done(self) -> None:
        """Read the last progress reports FFmpeg wrote as it finished (its stdout closes when it exits)."""
        task = self.clock.task if self.clock else None
        if task is not None and not task.done():
            try:
                await asyncio.wait_for(task, timeout=2.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                task.cancel()


# ── Capture Engine ────────────────────────────────────────────────────────────
class FFmpegCaptureEngine:
    """
    Manages FFmpeg processes for active recording sessions.
    One engine instance lives for the lifetime of the server.
    """

    def __init__(self) -> None:
        self._active: Dict[str, List[_CaptureProcess]] = {}   # session_id → [processes]
        # Outputs recorded from the lavfi test pattern, kept after stop() so the
        # artifact list can say which files are not real camera video.
        self._synthetic: Dict[str, List[Path]] = {}
        # What FFmpeg actually did, per session: failed starts and encoders that fell behind real time.
        self._reports: Dict[str, List[dict]] = {}
        self._startup_failures: Dict[str, List[dict]] = {}
        # Sources that did not pause or resume properly, per session ({"source_id", "error", "phase"}).
        self._pause_failures: Dict[str, List[dict]] = {}
        try:
            self._bin = _ffmpeg_bin()
            logger.info("FFmpegCaptureEngine ready: %s", self._bin)
        except EnvironmentError as e:
            self._bin = None
            logger.warning("FFmpegCaptureEngine: %s  —  capture disabled.", e)

    @property
    def available(self) -> bool:
        return self._bin is not None

    # ── Public API ─────────────────────────────────────────────────────────────
    async def start(
        self,
        session_id: str,
        sources,          # list of CameraSource objects
        profile,          # EncodingProfile object
        session_dir: Path,
        audio_input=None,  # optional AudioInput (a microphone): recorded with the FIRST source, replacing its own sound
    ) -> List[Path]:
        """
        Spawn one FFmpeg process per source.
        Returns list of output file paths (one per source).
        """
        if not self.available:
            logger.warning("FFmpeg not available — session %s will have no media.", session_id)
            return []

        if session_id in self._active:
            logger.warning("Session %s already capturing — ignoring duplicate start.", session_id)
            return [cp.output_path for cp in self._active[session_id]]

        self._reports.pop(session_id, None)
        self._startup_failures.pop(session_id, None)
        mic_pending = audio_input is not None
        procs: List[_CaptureProcess] = []
        output_paths: List[Path] = []
        synthetic_paths: List[Path] = []
        spawn_failures: List[dict] = []
        reserved_names = self._reserved_names(session_dir)
        commands = []

        # Validate the entire take before opening any source. A later native
        # camera can reject a profile (size, rate or audio-only); starting earlier
        # encoders first would leave them outside the session's cleanup registry.
        for src in sources:
            ext = profile.container.value          # mp4 / webm / wav / mov
            out_path = _reserve_output_path(session_dir, _file_stem(src.source_id), ext, reserved_names)

            input_args  = _build_ffmpeg_input(src.transport.value, src.endpoint, profile, take=session_id)
            if mic_pending:
                mic_pending = False
                # Two sources cannot both open one microphone, so it goes to the first. Picture from input 0,
                # sound from the microphone (input 1); an audio-only profile takes the microphone alone.
                input_args = input_args + audio_input.ffmpeg_args()
                input_args += ["-map", "1:a:0"] if profile.is_audio_only else ["-map", "0:v:0", "-map", "1:a:0"]
            output_args = _build_ffmpeg_output(profile, out_path)
            if isinstance(audio_input, ArmedMicrophone) and "pipe:0" in input_args and not profile.is_audio_only:
                # stdin carries PCM, so q cannot stop the muxer. Finish on
                # microphone EOF even when the camera runs indefinitely.
                output_args.insert(0, "-shortest")
                # With two paced inputs, video lookahead can block the
                # microphone pipe before the first muxed frame is emitted.
                codec = _encoder(profile.video_codec)
                if codec == "libvpx-vp9":
                    output_args[1:1] = ["-lag-in-frames", "0"]
                elif codec == "libx264":
                    output_args[1:1] = ["-tune", "zerolatency"]

            # -n: FFmpeg refuses to write over a file that is already there, so no recording is ever replaced.
            cmd = [self._bin, "-n", "-hide_banner"] + input_args + output_args
            commands.append((src, out_path, cmd))

        if any(native_video.uses_native(cmd) for _, _, cmd in commands):
            # Every Rust camera of this take begins on one shared frame (modules/native_video.py).
            start_at = time.time() + native_video.START_LEAD_SECONDS
            commands = [(src, out_path, native_video.with_start(cmd, start_at) if native_video.uses_native(cmd) else cmd)
                        for src, out_path, cmd in commands]
        try:
            for src, out_path, cmd in commands:
                cp = await self._spawn(cmd, src.source_id, out_path)
                if cp is None:
                    spawn_failures.append({"source_id": src.source_id, "returncode": None,
                                           "error": "FFmpeg could not be started for this source; see the server log"})
                else:
                    procs.append(cp)
                    if isinstance(audio_input, ArmedMicrophone) and "pipe:0" in cmd:
                        audio_input.attach(cp)
                    output_paths.append(out_path)
                    if src.transport.value.lower() == "virtual":
                        synthetic_paths.append(out_path)
                        logger.warning(
                            "Source %s is a virtual camera: %s will contain an FFmpeg test pattern, not rendered PubWorld video.",
                            src.source_id, out_path,
                        )

            await self._register_started(session_id, procs, spawn_failures)
        except BaseException:
            if synthetic_paths:
                self._synthetic[session_id] = synthetic_paths
                self._bound(self._synthetic)
            await self._finish_interrupted_start(session_id, procs)
            raise
        if synthetic_paths:
            self._synthetic[session_id] = synthetic_paths
            self._bound(self._synthetic)

        return output_paths

    async def start_audio_input(self, session_id: str, audio_input, profile, session_dir: Path,
                                *, name: str = "microphone") -> List[Path]:
        """Record a microphone on its own, for the whole of ``session_id``.

        ``audio_input`` is an ``AudioInput`` (modules/audio_input_spec.py); nothing else is opened, so a camera
        that is also being recorded is never opened twice. ``profile`` should be audio-only; any picture settings
        in it are ignored. The file is ``<name>.<container>`` in ``session_dir``.
        """
        if not self.available:
            logger.warning("FFmpeg not available — microphone for %s will not be recorded.", session_id)
            return []
        if session_id in self._active:
            logger.warning("Session %s already capturing — ignoring duplicate start.", session_id)
            return [cp.output_path for cp in self._active[session_id]]
        self._reports.pop(session_id, None)
        self._startup_failures.pop(session_id, None)
        safe_name = _file_stem(name)
        out_path = _reserve_output_path(session_dir, safe_name, profile.container.value,
                                        self._reserved_names(session_dir))
        args = _build_ffmpeg_output(profile, out_path)
        if "-vn" not in args:
            args = ["-vn"] + args
        cmd = [self._bin, "-n", "-hide_banner"] + audio_input.ffmpeg_args() + args
        cp = None
        try:
            cp = await self._spawn(cmd, safe_name, out_path)
            if cp and isinstance(audio_input, ArmedMicrophone):
                audio_input.attach(cp)
            failures = [] if cp is not None else [{"source_id": safe_name, "returncode": None,
                                                   "error": "FFmpeg could not be started for the microphone; see the server log"}]
            await self._register_started(session_id, [cp] if cp is not None else [], failures)
        except BaseException:
            await self._finish_interrupted_start(session_id, [cp] if cp is not None else [])
            raise
        return [out_path] if cp is not None else []

    async def _finish_interrupted_start(self, session_id: str, procs: List["_CaptureProcess"]) -> None:
        """End opened encoders after a start error, retaining their files for the normal stop path.

        A later source or the startup check can be cancelled after earlier encoders are already live.
        Keep every handle owned even when termination fails. Do not consume ``stop()``'s output paths
        here: the caller handling the original error still needs to register those partial files with
        the take. Repeated cancellation cannot interrupt this cleanup or replace the original error.
        """
        if not procs:
            return
        self._active[session_id] = procs
        finishing = asyncio.gather(*(cp.terminate() for cp in procs), return_exceptions=True)
        while True:
            try:
                results = await asyncio.shield(finishing)
                break
            except asyncio.CancelledError:
                if finishing.cancelled():
                    logger.error("Capture cleanup for %s was cancelled; the encoders remain owned for retry", session_id)
                    return
        for cp, result in zip(procs, results):
            if isinstance(result, BaseException):
                logger.error("Capture cleanup for %s/%s failed; retained for retry: %s",
                             session_id, cp.source_id, result)

    def _reserved_names(self, session_dir: Path) -> set:
        """Names nobody may record to in ``session_dir``: files already there, and every file a running
        encoder is writing into that folder (its file may not exist yet in the first moments)."""
        names = _names_in_use(session_dir)
        folder = session_dir.resolve()
        for procs in self._active.values():
            for cp in procs:
                if cp.output_path.parent.resolve() == folder:
                    names.add(cp.output_path.name.casefold())
                    names.update(piece.path.name.casefold() for piece in cp.all_pieces())
        return names

    async def _spawn(self, cmd: List[str], source_id: str, out_path: Path) -> Optional["_CaptureProcess"]:
        """Start one FFmpeg process writing ``out_path``, with its log kept beside it."""
        logger.info("FFmpeg cmd for %s: %s", source_id, " ".join(native_video.redact(cmd)))
        log_path = out_path.with_name(out_path.name + ".ffmpeg.log")
        # Progress reports on stdout, timestamped as they arrive, say where the recording sits on the clock.
        run = cmd if "-progress" in cmd else cmd[:1] + _PROGRESS_ARGS + cmd[1:]
        try:
            # FFmpeg's own output is kept next to the take: it is the only record of why an encode failed or lagged.
            with open(log_path, "wb") as log_file:
                spawned = production_clock.media_time()
                proc = await asyncio.create_subprocess_exec(
                    *run,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=log_file,
                    **child_lifetime.spawn_kwargs(),     # the encoder ends with the host (modules/child_lifetime.py)
                )
                child_lifetime.adopt(proc.pid)
        except Exception as e:
            logger.error("Failed to start FFmpeg for %s: %s", source_id, e)
            return None
        clock = _ClockProbe(spawned)
        clock.task = asyncio.get_running_loop().create_task(clock.read(proc.stdout), name=f"ffmpeg-clock-{source_id}")
        logger.info("Capture started for %s → %s (pid=%d)", source_id, out_path, proc.pid)
        return _CaptureProcess(source_id=source_id, output_path=out_path, proc=proc, log_path=log_path, cmd=list(cmd),
                               started_at=spawned, clock=clock)

    async def _register_started(self, session_id: str, procs: List["_CaptureProcess"],
                                spawn_failures: Optional[List[dict]] = None) -> None:
        failed: List[dict] = list(spawn_failures or [])
        if procs:
            self._active[session_id] = procs
            # An encoder that cannot start (unknown codec, bad input, a file already there) exits within
            # moments. Say so now instead of letting the operator record to nothing.
            await asyncio.sleep(_STARTUP_CHECK_SECONDS)
            failed += [self._describe(cp) for cp in procs if cp.proc.returncode is not None]
        if failed:
            self._startup_failures[session_id] = failed
            self._bound(self._startup_failures)
            for item in failed:
                logger.error("Capture for %s failed to start: %s", item["source_id"], item["error"])

    def live_report(self, session_id: str) -> List[dict]:
        """The same account as ``report()``, for processes that are still running (empty when none are)."""
        return [self._report_for(cp) for cp in self._active.get(session_id, [])]

    def current_files(self, session_id: str) -> List[Path]:
        """The files the running encoders of ``session_id`` are writing now (for live level meters)."""
        return [cp.current_path for cp in self._active.get(session_id, [])
                if cp.proc.returncode is None and not cp.paused and cp.current_path is not None]

    def running(self, session_id: str) -> bool:
        """True while every process of ``session_id`` is still alive."""
        procs = self._active.get(session_id, [])
        return bool(procs) and all(cp.proc.returncode is None for cp in procs)

    def synthetic_outputs(self, session_id: str) -> List[Path]:
        """Outputs of this session recorded from the test pattern (``virtual`` transport).

        Still available after ``stop()`` so callers can mark the registered artifacts.
        """
        return list(self._synthetic.get(session_id, []))

    @staticmethod
    def _bound(store: Dict[str, list]) -> None:
        while len(store) > 50:
            store.pop(next(iter(store)))

    @staticmethod
    def _log_tail(path: Optional[Path], lines: int = 4) -> str:
        try:
            text = path.read_text(errors="replace") if path else ""
        except OSError:
            return ""
        parts = [p.strip() for p in re.split(r"[\r\n]+", text) if p.strip() and not p.lstrip().startswith(("frame=", "size=", "Lsize="))]
        return " | ".join(parts[-lines:])

    def _describe(self, cp: "_CaptureProcess") -> dict:
        return {"source_id": cp.source_id, "returncode": cp.proc.returncode,
                "error": self._log_tail(cp.log_path) or f"FFmpeg exited with status {cp.proc.returncode}"}

    @staticmethod
    def _log_stats(path: Optional[Path]):
        """(speed, encoded seconds, log text) from one FFmpeg log's progress lines."""
        try:
            text = path.read_text(errors="replace") if path else ""
        except OSError:
            text = ""
        speeds = re.findall(r"speed=\s*([0-9.]+)x", text)
        times = re.findall(r"time=(\d+):(\d+):([0-9.]+)", text)
        speed = float(speeds[-1]) if speeds else None
        encoded = None
        if times:
            h, m, sec = times[-1]
            encoded = int(h) * 3600 + int(m) * 60 + float(sec)
        return speed, encoded, text

    def _report_for(self, cp: "_CaptureProcess") -> dict:
        """What this source's recording did, read from FFmpeg's own progress lines (every piece of it)."""
        end = cp.stopped_at or production_clock.media_time()
        pieces = cp.all_pieces(end)
        speed, encoded, any_unopened, recorded = None, None, False, 0.0
        warnings: List[str] = []
        if cp.feed and cp.feed.failed:
            warnings.append("The microphone stopped delivering samples during the take")
        measured_durations: List[Optional[float]] = []
        for piece in pieces:
            piece_speed, piece_encoded, text = self._log_stats(piece.log_path)
            if piece_encoded is not None:
                encoded = (encoded or 0.0) + piece_encoded
            speed = piece_speed if len(pieces) == 1 else speed
            media_duration = cp.piece_seconds.get(piece.path.name)
            in_join = cp.join.get("state") == "joined" and piece.path.name in cp.join.get("pieces", [])
            if (piece.path.exists() and piece.path.stat().st_size > 0) or (
                in_join and (media_duration is not None or piece_encoded)
            ):
                recorded += max(0.0, (piece.stopped_at or end) - piece.started_at)
                measured_durations.append(media_duration)
            if text and "Input #0" not in text:
                any_unopened = True
            if piece.returncode not in _STOPPED_CLEANLY + (None,):
                warnings.append(f"FFmpeg exited with status {piece.returncode}: {self._log_tail(piece.log_path)}")
        if len(pieces) > 1 and encoded is not None and recorded > 0:
            # FFmpeg's own speed is per piece; across pieces it is what was encoded over the time recorded.
            speed = round(encoded / recorded, 3)
        if cp.output_path.exists():
            size = cp.output_path.stat().st_size
        else:
            size = sum(p.path.stat().st_size for p in pieces if p.path.exists())
        if any_unopened:
            warnings.append("FFmpeg never opened the input: nothing connected to this listener, or the device or address could not be opened")
        if size == 0:
            warnings.append("No media was written for this source")
        # FFmpeg's final speed includes encoder drain and muxing after Stop.
        # Use the measured media clock when possible, even if a short source
        # exited cleanly at 1x. Retain the speed estimate for unprobed media.
        durations = [duration for duration in measured_durations if duration is not None]
        measured = sum(durations) if durations and len(durations) == len(measured_durations) else None
        coverage = measured / recorded if measured is not None and recorded > 0 else speed
        if coverage is not None and coverage < _LAG_SPEED and recorded >= 3.0:
            if len(pieces) > 1 or measured is not None:
                warnings.append(f"Capture covered {coverage:.0%} of its active window: this recording is shorter "
                                "than the take. Check camera startup or reconnect delays and encoder load.")
            else:
                warnings.append(f"Encoder ran at {speed:.2f}x real time: this recording is shorter than the take "
                                "and the missing footage is not recoverable. Use a lighter profile or a faster preset "
                                "(PUBCAST_CAPTURE_X264_PRESET).")
        if cp.join.get("state") == "failed":
            warnings.append(f"The pieces of this paused recording could not be joined, so each is kept: {cp.join.get('error')}")
        elif cp.join.get("state") == "unchecked":
            warnings.append(f"The pieces of this paused recording were joined, but {cp.join.get('error')}, "
                            "so each piece is kept beside the joined file")
        report = {"source_id": cp.source_id, "output_file": cp.output_path.name,
                  "returncode": cp.proc.returncode, "output_bytes": size,
                  "wall_seconds": round(end - cp.started_at, 2), "encoded_seconds": encoded, "speed": speed,
                  "warnings": warnings, "log": cp.log_path.as_posix() if cp.log_path else None}
        # Measured file time is independent of the legacy active-window total,
        # which also includes time spent waiting for the encoder or source.
        report["media_seconds"] = round(measured, 4) if measured is not None and cp.proc.returncode is not None else None
        suspended = cp.suspended_seconds(end)
        if suspended > 0 or len(pieces) > 1:
            report["paused_seconds"] = round(suspended, 2)
            report["recorded_seconds"] = round(recorded, 2)
            report["pieces"] = len(pieces)
        if cp.join:
            report["join"] = dict(cp.join)
        report["timing"] = _piece_timing(cp, pieces, end)
        return report

    @staticmethod
    def _stop_failure(cp: "_CaptureProcess", report: dict, error: Optional[BaseException]) -> Optional[str]:
        """Why this source's recording did not finish properly, or None when it did."""
        if error is not None and cp.proc.returncode is None:
            return f"The encoder could not be stopped ({error}); it may still be running"
        rc = cp.proc.returncode
        has_bytes = report.get("output_bytes", 0) > 0
        if rc in _STOPPED_CLEANLY and has_bytes:
            return None
        detail = (f"FFmpeg exited with status {rc}" if rc not in _STOPPED_CLEANLY
                  else "FFmpeg stopped")
        tail = FFmpegCaptureEngine._log_tail(cp.log_path, 2)
        if tail and rc not in _STOPPED_CLEANLY:
            detail += f": {tail}"
        return detail + ("; the partial recording is kept" if has_bytes else "; no media was recorded")

    def startup_failures(self, session_id: str) -> List[dict]:
        """Sources whose FFmpeg exited within moments of starting (empty when all are running)."""
        return list(self._startup_failures.get(session_id, []))

    def report(self, session_id: str) -> List[dict]:
        """Per-source account of a stopped session's capture: exit status, speed, and anything the operator must know."""
        return list(self._reports.get(session_id, []))

    async def stop(self, session_id: str) -> List[Path]:
        """
        Terminate all FFmpeg processes for a session.
        Returns list of completed output file paths.
        """
        procs = self._active.get(session_id, [])
        output_paths: List[Path] = []
        await self._end_together(session_id, procs)
        # Every camera is told to stop at once: one slow encoder must not hold the others (or a PANIC) back.
        results = await asyncio.gather(*(cp.terminate() for cp in procs), return_exceptions=True)
        # Each piece's real length is read from the file now, before a join removes it: with the times FFmpeg
        # started and stopped, it says where on the clock every piece of picture and sound belongs.
        await asyncio.gather(*(asyncio.to_thread(_measure_pieces, cp) for cp in procs), return_exceptions=True)
        # A take that was paused has its pieces joined back into one file per camera, all cameras at once.
        await asyncio.gather(*(self._join(cp) for cp, result in zip(procs, results)
                               if not isinstance(result, BaseException) and cp.proc.returncode is not None),
                             return_exceptions=True)
        reports = self._reports.setdefault(session_id, [])
        # A Rust camera's renderer keeps its own account of every picture: drawn, repeated to hold time, or black.
        accounts = await asyncio.gather(*(asyncio.to_thread(native_video.feed_account, cp.cmd, cp.started_at)
                                          if native_video.uses_native(cp.cmd) else asyncio.sleep(0, None)
                                          for cp in procs), return_exceptions=True)
        for cp, result, account in zip(procs, results, accounts):
            error = result if isinstance(result, BaseException) else None
            report = self._report_for(cp)
            if isinstance(account, dict):
                report["renderer"] = account
                if account.get("missing_at_start"):
                    report.setdefault("warnings", []).append(
                        f"This camera's encoder opened {account.get('missing_at_start_seconds', 0)} s after the other "
                        f"cameras at a start or resume, so its first {account['missing_at_start']} pictures there are "
                        "black: missing coverage, not footage. It still has one picture per frame of the take, so "
                        "every camera's file stays in step.")
                if account.get("black"):
                    report.setdefault("warnings", []).append(
                        f"{account['black']} pictures from the renderer were black: "
                        + "; ".join(account.get("black_reasons") or ["the camera could not be drawn"]))
                if account.get("written") and account.get("duplicated", 0) > 0.05 * account["written"]:
                    report.setdefault("warnings", []).append(
                        f"The renderer could not draw {account['duplicated']} of {account['written']} pictures in time, "
                        "so the one before was repeated to keep the clock: motion is less smooth there. "
                        "A smaller size or lower frame rate draws faster.")
                if account.get("unwritten_seconds", 0) >= 0.5 or account.get("max_backlog_seconds", 0) >= 1.0:
                    report.setdefault("warnings", []).append(
                        f"The encoder fell up to {account.get('max_backlog_seconds', 0)} s behind the cameras, and "
                        f"{account.get('unwritten_seconds', 0)} s of pictures were still owed when the take stopped, "
                        "so this file ends that much early. Every picture it has is on time, so cameras stay in step. "
                        "A smaller size, lower frame rate or faster preset keeps up.")
            failure = self._stop_failure(cp, report, error)
            if failure:
                report["failed"] = True
                report["error"] = failure
                logger.warning("Capture %s/%s: %s", session_id, cp.source_id, failure)
            reports.append(report)
            if cp.proc.returncode is not None and cp.join.get("state") == "failed":
                # Nothing is lost: every piece is a whole file of its own and is handed on as it is.
                output_paths += [Path(p) for p in cp.join.get("kept", [])]
            elif cp.proc.returncode is not None and cp.join.get("state") == "unchecked":
                # The joined file could not be read back, so the pieces go with the take as well.
                output_paths += [cp.output_path] + [Path(p) for p in cp.join.get("kept", [])]
            elif cp.proc.returncode is not None and report["output_bytes"] > 0:
                output_paths.append(cp.output_path)
                logger.info("Artifact ready: %s (%d bytes)", cp.output_path, report["output_bytes"])
            elif cp.proc.returncode is not None:
                logger.warning("No media written for %s — file missing or empty.", cp.source_id)
        self._bound(self._reports)
        still_running = [cp for cp in procs if cp.proc.returncode is None]
        if still_running:
            # Kept so a second stop (or PANIC) tries again instead of forgetting a live encoder.
            self._active[session_id] = still_running
        else:
            self._active.pop(session_id, None)
        return output_paths

    async def _join(self, cp: "_CaptureProcess") -> None:
        """Join the pieces of a paused recording into ``cp.output_path`` without re-encoding them.

        The pieces are removed only after the joined file has been read back and holds what they held; if the
        join fails, or cannot be checked, every piece is kept and handed on as it is.
        """
        pieces = cp.all_pieces()
        if len(pieces) < 2 or cp.join:
            return
        folder = cp.output_path.parent
        stem, ext = cp.output_path.stem, cp.output_path.suffix.lstrip(".")
        usable = [p for p in pieces if p.path.is_file() and p.path.stat().st_size > 0]
        cp.join = {"state": "running", "pieces": [p.path.name for p in pieces]}
        if not usable:
            cp.join = {"state": "empty", "pieces": cp.join["pieces"]}
            return
        try:
            first = pieces[0]
            if first.path == cp.output_path and first.path.exists():
                # The first piece was written under the take's own name; it moves aside so the joined file can have it.
                moved = _reserve_output_path(folder, f"{stem}.part001", ext, self._reserved_names(folder))
                if moved.exists():
                    raise FileExistsError(moved.name)
                os.rename(first.path, moved)
                if first.path.name in cp.piece_seconds:          # its measured length follows it
                    cp.piece_seconds[moved.name] = cp.piece_seconds.pop(first.path.name)
                first.path = moved
                cp.join["pieces"][0] = moved.name
                if first.log_path and first.log_path.exists():
                    log_moved = moved.with_name(moved.name + _LOG_SUFFIX)
                    if not log_moved.exists():
                        os.rename(first.log_path, log_moved)
                        first.log_path = log_moved
            usable = [p for p in pieces if p.path.is_file() and p.path.stat().st_size > 0]
            listing = folder / f".{cp.output_path.name}.pieces.txt"
            listing.write_text("ffconcat version 1.0\n" + "".join(
                "file '" + p.path.name.replace("'", "'\\''") + "'\n" for p in usable), encoding="utf-8")
            joining = folder / f".{stem}.joining.{ext}"
            if joining.exists() or cp.output_path.exists():
                raise FileExistsError(joining.name if joining.exists() else cp.output_path.name)
            log_path = cp.output_path.with_name(cp.output_path.name + _LOG_SUFFIX)
            cmd = [self._bin, "-n", "-hide_banner", "-nostdin", "-f", "concat", "-safe", "0", "-i", listing.name,
                   "-map", "0", "-c", "copy"]
            if joining.suffix.lower() == ".wav":
                cmd += ["-rf64", "auto"]
            cmd.append(joining.name)
            with open(log_path, "ab") as log:
                proc = await asyncio.create_subprocess_exec(*cmd, cwd=str(folder), stdin=asyncio.subprocess.DEVNULL,
                                                            stdout=asyncio.subprocess.DEVNULL, stderr=log,
                                                            **child_lifetime.spawn_kwargs())
                child_lifetime.adopt(proc.pid)
                await asyncio.wait_for(proc.wait(), timeout=3600)
            if proc.returncode != 0 or not joining.is_file():
                raise RuntimeError(f"FFmpeg exited with status {proc.returncode}: {self._log_tail(log_path, 2)}")
            problem = await asyncio.to_thread(_joined_problem, joining, [p.path for p in usable])
            if problem and problem != _JOIN_UNCHECKED:
                raise RuntimeError(problem)
            os.rename(joining, cp.output_path)
            # Publication succeeds before cleanup. A locked piece or listing
            # cannot demote the completed recording or erase it from handoff.
            if problem == _JOIN_UNCHECKED:
                cp.join = {"state": "unchecked", "pieces": cp.join["pieces"], "file": cp.output_path.name,
                           "kept": [str(p.path) for p in usable], "error": problem}
                cleanup = [listing]
            else:
                cp.join = {"state": "joined", "pieces": cp.join["pieces"], "file": cp.output_path.name}
                cleanup = [p.path for p in usable] + [listing]
            for path in cleanup:
                try:
                    path.unlink()
                except OSError as exc:
                    cp.join.setdefault("cleanup_pending", []).append(path.name)
                    logger.warning("Joined recording retained. Could not remove %s: %s", path, exc)
        except Exception as exc:
            logger.error("Pieces of %s could not be joined: %s", cp.output_path, exc)
            kept = [str(p.path) for p in pieces if p.path.is_file() and p.path.stat().st_size > 0]
            cp.join = {"state": "failed", "pieces": cp.join.get("pieces", []), "kept": kept, "error": str(exc)[:400]}

    def failures(self, session_id: str) -> List[dict]:
        """Sources of a session that did not record properly: failed to start, pause, resume, or stop.

        Each is ``{"source_id", "error", "phase"}`` with phase "start", "pause", "resume" or "stop"."""
        items = [{"source_id": f.get("source_id"), "error": f.get("error"), "phase": "start"}
                 for f in self._startup_failures.get(session_id, [])]
        items += [dict(f) for f in self._pause_failures.get(session_id, [])]
        items += [{"source_id": r.get("source_id"), "error": r.get("error"), "phase": "stop"}
                  for r in self._reports.get(session_id, []) if r.get("failed")]
        return items

    async def set_paused(self, session_id: str, paused: bool) -> List[dict]:
        """Pause or resume every source of ``session_id``. Returns the sources that did not (failures).

        A pause finishes each running encoder's file and ends it, so nothing is recorded until resume. Resume
        starts each paused source again into a new piece. Raises PauseUnsupported when an encoder could not be
        ended; the sources already paused are then started again, so the take is never half paused.
        """
        procs = self._active.get(session_id, [])
        problems: List[dict] = []
        if paused:
            await self._end_together(session_id, procs)
            results = await asyncio.gather(*(cp.pause() for cp in procs), return_exceptions=True)
            stuck = [cp for cp, result in zip(procs, results)
                     if isinstance(result, BaseException) and cp.proc.returncode is None]
            if stuck:
                paused_now = [cp for cp, result in zip(procs, results) if result is True]
                await self._resume_all(session_id, paused_now)
                raise PauseUnsupported("These cameras could not be stopped, so the take is still recording: "
                                       + ", ".join(cp.source_id for cp in stuck))
            for cp, result in zip(procs, results):
                if result is True and cp.pieces and cp.pieces[-1].returncode not in _STOPPED_CLEANLY:
                    problems.append({"source_id": cp.source_id, "phase": "pause",
                                     "error": f"FFmpeg exited with status {cp.pieces[-1].returncode} when paused: "
                                              f"{self._log_tail(cp.pieces[-1].log_path, 2)}"})
        else:
            problems = await self._resume_all(session_id, [cp for cp in procs if cp.paused])
        if problems:
            self._pause_failures.setdefault(session_id, []).extend(problems)
            self._bound(self._pause_failures)
            for item in problems:
                logger.error("Capture for %s did not %s: %s", item["source_id"], item["phase"], item["error"])
        return problems

    async def _end_together(self, session_id: str, procs: List["_CaptureProcess"]) -> None:
        """Ask the renderer to end this take's Rust camera feeds on one frame, so their files end together."""
        native = [cp for cp in procs if not cp.paused and cp.proc.returncode is None and native_video.uses_native(cp.cmd)]
        if not native:
            return
        at = time.time() + native_video.END_LEAD_SECONDS
        if await asyncio.to_thread(native_video.end_feeds, session_id, at):
            for cp in native:
                cp.ending_together = True

    async def _resume_all(self, session_id: str, procs: List["_CaptureProcess"]) -> List[dict]:
        # One shared first frame for every Rust camera that resumes now, as at the start.
        start_at = time.time() + native_video.START_LEAD_SECONDS
        results = await asyncio.gather(*(self._resume_one(cp, start_at) for cp in procs), return_exceptions=True)
        problems: List[dict] = []
        started: List[_CaptureProcess] = []
        for cp, result in zip(procs, results):
            if isinstance(result, BaseException):
                problems.append({"source_id": cp.source_id, "phase": "resume", "error": f"could not be started again: {result}"})
            elif isinstance(result, dict):
                problems.append(result)
            else:
                started.append(cp)
        if started:
            # A camera that cannot be opened again exits within moments; say so now, as at the start.
            await asyncio.sleep(_STARTUP_CHECK_SECONDS)
            problems += [{**self._describe(cp), "phase": "resume"} for cp in started if cp.proc.returncode is not None]
        for item in problems:
            item.pop("returncode", None)
        return problems

    async def _resume_one(self, cp: "_CaptureProcess", start_at: Optional[float] = None) -> Optional[dict]:
        """Start a paused source again, writing its next piece. A dict says why it could not be."""
        if not cp.paused:
            return None
        if not cp.cmd or cp.cmd[-1] != str(cp.output_path):
            return {"source_id": cp.source_id, "phase": "resume", "error": "the command that recorded this source is not known"}
        folder = cp.output_path.parent
        path = _reserve_output_path(folder, f"{cp.output_path.stem}.part{len(cp.pieces) + 1:03d}",
                                    cp.output_path.suffix.lstrip("."), self._reserved_names(folder))
        cmd = cp.cmd[:-1] + [str(path)]
        if native_video.uses_native(cmd):
            # The renderer may have restarted during the pause, with a new key.
            cmd = native_video.refresh(cmd)
            cmd = native_video.with_start(cmd, start_at if start_at is not None else time.time())
        if "-re" in cmd:
            # A file camera plays on while the take is paused, as a live one does: it comes back where it has got to.
            at = cmd.index("-re") + 1
            cmd[at:at] = ["-ss", f"{production_clock.media_time() - cp.started_at:.3f}"]
        if cp.feed:
            if not cp.feed.fresh():
                return {"source_id": cp.source_id, "phase": "resume", "error": "Microphone stopped delivering samples"}
            cp.feed.begin()
        fresh = await self._spawn(cmd, cp.source_id, path)
        if fresh is None:
            if cp.feed:
                cp.feed.detach()
            return {"source_id": cp.source_id, "phase": "resume",
                    "error": "FFmpeg could not be started again after the pause; see the server log"}
        now = production_clock.media_time()
        cp.proc, cp.log_path, cp.current_path, cp.piece_started_at = fresh.proc, fresh.log_path, path, fresh.started_at
        cp.clock = fresh.clock
        if cp.feed:
            cp.feed.attach(cp)
        cp.paused_seconds += (cp.piece_started_at if cp.feed else now) - (cp.paused_since or now)
        cp.paused, cp.paused_since = False, None
        return None

    def is_paused(self, session_id: str) -> bool:
        procs = [cp for cp in self._active.get(session_id, []) if not cp.ended]
        return bool(procs) and all(cp.paused for cp in procs)

    async def pause(self, session_id: str) -> List[dict]:
        return await self.set_paused(session_id, True)

    async def resume(self, session_id: str) -> List[dict]:
        return await self.set_paused(session_id, False)

    def is_capturing(self, session_id: str) -> bool:
        return session_id in self._active

    def active_sessions(self) -> List[str]:
        return list(self._active.keys())

    async def shutdown(self) -> None:
        """Graceful shutdown — stop all active captures."""
        for sid in list(self._active.keys()):
            await self.stop(sid)
        logger.info("FFmpegCaptureEngine shut down.")
