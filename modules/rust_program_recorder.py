"""Record the native Rust Program as continuous video with timestamps.

The renderer pushes ``pubcast.renderer.stream.v1`` frames on a socket of its
own; ffmpeg encodes them to WebM at a constant frame rate. The clock is the
renderer's: a frame lands at the video position matching its ``elapsed_ms``.
Slots with no new frame repeat the previous picture, and a reported gap (no
native Program) records black. Both are counted, never hidden.

Beside every video are ``.frames.jsonl`` (one line per received frame or gap)
and ``.json`` (the summary, including why recording ended).

Video only. Audio and the other recording modes are not handled here.
"""
from __future__ import annotations

import asyncio
import base64
import dataclasses
import hashlib
import json
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from . import child_lifetime
from .capture import _build_ffmpeg_output, _ffmpeg_bin
from .recording import ContainerFormat, EncodingProfile

STREAM_PROTOCOL = "pubcast.renderer.stream.v1"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_SECONDS = 2 * 60 * 60
SILENCE_LIMIT = 10.0          # seconds without any message while a Program exists
MIN_FREE_BYTES = 256 * 1024 ** 2
# Use the capture engine's eight-second finalize/five-second terminate grace
# periods. The native pipe also needs a write deadline: a stuck encoder cannot
# consume PNG input and must not keep PANIC waiting forever before finalization.
ENCODER_WRITE_TIMEOUT = 5.0
ENCODER_FINISH_TIMEOUT = 8.0
ENCODER_TERMINATE_TIMEOUT = 5.0
ENCODER_KILL_TIMEOUT = 5.0
_BLACK_PNG: dict[tuple[int, int], bytes] = {}
_PROFILE = EncodingProfile(
    profile_id="native_program_webm", name="Native Program", container=ContainerFormat.WEBM,
    video_codec="vp8", audio_codec=None, video_bitrate="2Mbps", audio_bitrate=None,
    resolution=None, frame_rate=None,
)


class _PreflightTarget:
    """The existing native recorder's output, judged by the studio's shared machine gate."""

    def __init__(self, recordings_dir: Path):
        self.recordings_dir = recordings_dir

    def get_profile(self, profile_id: str) -> EncodingProfile:
        if profile_id != _PROFILE.profile_id:
            raise KeyError(profile_id)
        return _PROFILE


def black_png(width: int, height: int) -> bytes:
    """A plain black RGBA PNG, built without image libraries."""
    import struct
    import zlib

    if (width, height) not in _BLACK_PNG:
        def chunk(kind: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

        rows = (b"\x00" + b"\x00\x00\x00\xff" * width) * height
        _BLACK_PNG[(width, height)] = (
            PNG_MAGIC + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    return _BLACK_PNG[(width, height)]


class RustProgramRecorder:
    def __init__(self, runtime: Any, output_dir: Path, *, ffmpeg: Optional[str] = None):
        self.runtime = runtime
        self.output_dir = Path(output_dir)
        self._ffmpeg = ffmpeg
        self._lock = asyncio.Lock()
        self._task: Optional[asyncio.Task] = None
        self._encoder: Optional[Any] = None  # retained until reaped, even after a failed recording task
        self._stop = asyncio.Event()
        self._summary: Optional[dict] = None
        self.verify_selected_voxel = None

    def status(self) -> dict:
        active = self._task is not None and not self._task.done()
        pending = self._encoder is not None
        return {"recording": active or pending, "encoder_running": pending and self._encoder.returncode is None,
                "finalization_pending": pending, "take": dict(self._summary) if self._summary else None}

    def pins_stage(self) -> bool:
        return self._lock.locked() or self.status()["recording"]

    def allows(self, rule: str) -> bool:
        """May a room with this recording rule be put on air right now?"""
        if not self.status()["recording"]:
            return True
        return rule == "allowed" or (rule == "with_permission" and bool((self._summary or {}).get("host_permission")))

    def _check_room(self, host_permission: bool) -> None:
        if getattr(self.runtime, "stage_error", None):
            raise RuntimeError(f"The room on air is not known, so it cannot be recorded: {self.runtime.stage_error}")
        room = self.runtime.stage_info if getattr(self.runtime, "stage_info", None) else None
        if room and room["recording"] == "never":
            raise RuntimeError("The dressing room is never recorded")
        if room and room["recording"] == "with_permission" and not host_permission:
            raise RuntimeError("This room needs the host's permission to be recorded")

    async def start(self, fps: int = 30, *, host_permission: bool = False) -> dict:
        async with self._lock:
            if self._task is not None and not self._task.done():
                raise RuntimeError("A native Program recording is already running")
            if self._encoder is not None:
                raise RuntimeError("A native encoder still needs finalization; stop it before starting another recording")
            if not isinstance(fps, int) or not 1 <= fps <= 60:
                raise ValueError("fps must be a whole number from 1 to 60")
            self._check_room(host_permission)
            proof = None
            if (getattr(self.runtime, "stage_info", None) or {}).get("voxel"):
                if self.verify_selected_voxel is None:
                    raise RuntimeError("Native voxel asset verification is unavailable")
                proof = await self.verify_selected_voxel()
                if proof is None:
                    raise RuntimeError("The selected native voxel scene could not be verified")
            try:
                ffmpeg = self._ffmpeg or _ffmpeg_bin()
            except OSError as exc:
                raise RuntimeError("ffmpeg is not installed or not on PATH; nothing was recorded") from exc
            if not ffmpeg:
                raise RuntimeError("ffmpeg is not installed or not on PATH; nothing was recorded")
            if not self.runtime.enabled or not self.runtime.status().get("connected"):
                raise RuntimeError("The Rust renderer is not connected")
            from .studio_camera_preflight import PreflightRefusal, gate_findings, machine_report
            machine = machine_report(_PreflightTarget(self.output_dir), "camcorder", ["native_program"],
                                     _PROFILE.profile_id, ffmpeg=ffmpeg)
            preflight = {"machine": machine, "gate": gate_findings(machine),
                         "issues": machine["issues"], "warnings": machine["warnings"]}
            if not preflight["gate"]["pass"]:
                raise PreflightRefusal(preflight)
            if shutil.disk_usage(self.output_dir).free < MIN_FREE_BYTES:
                raise RuntimeError("Less than 256 MB of disk space is free; nothing was recorded")

            import websockets
            ws = await websockets.connect(self.runtime.url, max_size=8 * 1024 ** 2)
            try:
                request_id = uuid.uuid4().hex
                await ws.send(json.dumps({"protocol": STREAM_PROTOCOL, "token": self.runtime.token,
                                          "request_id": request_id, "action": "start", "fps": fps}))
                reply = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                if reply.get("protocol") != STREAM_PROTOCOL:
                    raise RuntimeError("This renderer is an older build without video streaming; rebuild it")
                if reply.get("request_id") != request_id or reply.get("ok") is not True:
                    raise RuntimeError(reply.get("error") or "renderer refused to start a stream")
                # The room may have changed while the socket/stream handshake
                # yielded. Recheck before launching an encoder or reporting a take.
                self._check_room(host_permission)
            except asyncio.TimeoutError:
                await ws.close()
                raise RuntimeError("This renderer does not answer stream requests; rebuild it")
            except BaseException:
                await ws.close()
                raise

            take = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
            self._summary = {
                "take": take, "fps": fps, "state": "recording", "started_unix": time.time(),
                "video": str(self.output_dir / f"{take}.webm"),
                "frame_log": str(self.output_dir / f"{take}.frames.jsonl"),
                "frames_received": 0, "video_frames": 0, "repeated_frames": 0,
                "black_frames": 0, "skipped_frames": 0, "cameras": [], "error": None,
                **({"native_stage": proof} if proof else {}),
                "audio": False, "host_permission": bool(host_permission), "private_frames": 0,
                "preflight": {"warnings": preflight["warnings"], "issues": preflight["issues"],
                              "minutes_of_disk": machine.get("minutes_of_disk")},
            }
            self._stop = asyncio.Event()
            self._task = asyncio.create_task(self._record(ws, ffmpeg, fps, self._summary))
            return self.status()

    async def stop(self) -> dict:
        async with self._lock:
            if self._task is None and self._encoder is not None:
                # A bounded stop may report an unreaped process. Keep ownership
                # and let the next stop retry; never start over its open file.
                self._task = asyncio.create_task(self._retry_encoder_finalization())
            if self._task is not None:
                task = self._task
                self._stop.set()
                cancelled = None
                try:
                    while not task.done():
                        try:
                            # The recorder owns FFmpeg and its file trailer. A
                            # caller cancellation must not abandon finalization.
                            await asyncio.shield(task)
                        except asyncio.CancelledError as exc:
                            if task.cancelled():
                                raise
                            cancelled = exc
                    task.result()
                finally:
                    if task.done():
                        self._task = None
                if cancelled is not None:
                    raise cancelled
            return self.status()

    async def _retry_encoder_finalization(self) -> None:
        encoder, summary = self._encoder, self._summary
        if encoder is None:
            return
        if summary is None:
            raise RuntimeError("The native encoder still needs finalization but its take metadata is unavailable")
        try:
            await self._finish_encoder(encoder, summary)
        except Exception as exc:
            detail = f"encoder finalization retry failed: {type(exc).__name__}: {exc}"
            summary["error"] = f"{summary['error']}; {detail}" if summary["error"] else detail
        if encoder.returncode is not None:
            self._encoder = None
        self._encoder_state(summary, encoder)
        # Reaping a late encoder does not turn its previously failed take into a
        # successful one. Keep the original error and partial media for recovery.
        Path(summary["frame_log"]).with_suffix("").with_suffix(".json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8")

    def _encoder_state(self, summary: dict, encoder: Any) -> None:
        summary["encoder_running"] = self._encoder is not None and encoder.returncode is None
        summary["finalization_pending"] = self._encoder is not None
        summary["encoder_returncode"] = encoder.returncode
        if self._encoder is None:
            summary["finalized_unix"] = time.time()

    def _may_record(self, stage_id: Optional[str], summary: dict) -> bool:
        if stage_id is None:
            return True            # the block view of the scene, not a room
        rule = getattr(self.runtime, "stage_rules", {}).get(stage_id, "never")   # unknown room: fail closed
        return rule == "allowed" or (rule == "with_permission" and summary["host_permission"])

    async def _finish_encoder(self, encoder: Any, summary: dict) -> int:
        try:
            encoder.stdin.close()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            detail = f"ffmpeg input could not be closed: {type(exc).__name__}: {exc}"
            summary["error"] = f"{summary['error']}; {detail}" if summary["error"] else detail
        last_failure = None
        for action, timeout in ((None, ENCODER_FINISH_TIMEOUT), ("terminate", ENCODER_TERMINATE_TIMEOUT),
                                ("kill", ENCODER_KILL_TIMEOUT)):
            if action is not None and encoder.returncode is None:
                try:
                    getattr(encoder, action)()
                except ProcessLookupError:
                    pass
                except OSError as exc:
                    detail = f"ffmpeg {action} failed: {exc}"
                    summary["error"] = f"{summary['error']}; {detail}" if summary["error"] else detail
            try:
                return await asyncio.wait_for(encoder.wait(), timeout=timeout)
            except (asyncio.TimeoutError, OSError) as exc:
                last_failure = exc
                summary["error"] = summary["error"] or "ffmpeg did not finish its recording before the deadline"
        raise RuntimeError("ffmpeg could not be reaped after being killed") from last_failure

    async def _record(self, ws: Any, ffmpeg: str, fps: int, summary: dict) -> None:
        self._summary = summary
        video = Path(summary["video"])
        partial = video.with_suffix(".part.webm")
        encoder = None
        last = None           # picture shown since the previous position
        pending_black = False
        written = 0           # video frames handed to ffmpeg
        started = time.monotonic()

        async def write(png: bytes, count: int) -> None:
            nonlocal written
            for _ in range(count):
                encoder.stdin.write(png)
                try:
                    await asyncio.wait_for(encoder.stdin.drain(), timeout=ENCODER_WRITE_TIMEOUT)
                except asyncio.TimeoutError as exc:
                    raise RuntimeError("ffmpeg stopped accepting video before the write deadline") from exc
                written += 1

        try:
            encoder = await asyncio.create_subprocess_exec(
                ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-n",
                "-probesize", "32", "-analyzeduration", "0",
                "-f", "image2pipe", "-framerate", str(fps), "-c:v", "png", "-i", "pipe:0",
                "-deadline", "realtime", "-cpu-used", "8", "-pix_fmt", "yuv420p",
                *_build_ffmpeg_output(dataclasses.replace(_PROFILE, frame_rate=str(fps)), partial),
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL, **child_lifetime.spawn_kwargs())
            self._encoder = encoder
            child_lifetime.adopt(encoder.pid)
            size = (640, 360)
            with open(summary["frame_log"], "a", encoding="utf-8") as log:
                last_message = time.monotonic()
                position = 0
                while not self._stop.is_set() and time.monotonic() - started < MAX_SECONDS:
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=0.25)
                    except asyncio.TimeoutError:
                        if pending_black:
                            # A gap is reported once. Keep the video clock moving
                            # as it lasts instead of writing it all at the end.
                            due = int((time.monotonic() - started - 0.5) * fps) - written
                            if due > 0:
                                await write(black_png(*size), due)
                                summary["black_frames"] += due
                                summary["video_frames"] = written
                        elif time.monotonic() - last_message > SILENCE_LIMIT:
                            raise RuntimeError("the renderer stopped sending frames")
                        continue
                    last_message = time.monotonic()
                    message = json.loads(raw)
                    if message.get("protocol") != STREAM_PROTOCOL or message.get("type") not in {"frame", "gap"}:
                        continue
                    position = max(position, round(float(message["elapsed_ms"]) * fps / 1000.0))
                    entry = {key: message.get(key) for key in ("type", "seq", "slot", "elapsed_ms", "captured_unix", "reason")}
                    picture = None
                    if message["type"] == "frame":
                        frame = message["frame"]
                        picture = base64.b64decode(frame["base64"], validate=True)
                        if not picture.startswith(PNG_MAGIC) or hashlib.sha256(picture).hexdigest() != frame["sha256"]:
                            raise RuntimeError("a frame failed its checksum")
                        size = (frame["width"], frame["height"])
                        private = not self._may_record(frame.get("stage"), summary)
                        program = self.runtime.cameras.get_program_source()
                        entry.update(camera_id=frame["camera_id"], camera_revision=frame["camera_revision"], sha256=frame["sha256"])
                        pinned = summary.get("native_stage")
                        if pinned and (frame.get("stage") != pinned["stage_id"]
                                       or (frame.get("voxel") or {}).get("revision") != pinned["revision"]):
                            entry.update(type="gap", reason="frame did not draw the selected voxel revision")
                            pending_black, last, picture = True, None, None
                        elif pinned:
                            entry["voxel_revision"] = pinned["revision"]
                        if program is None or program.source_id != frame["camera_id"]:
                            # Drawn before the renderer heard of a cut: not Program any more.
                            entry["type"] = "superseded"
                            picture = None
                        if private:
                            # Nothing about the picture is kept, not even its checksum.
                            entry = {key: entry.get(key) for key in ("seq", "slot", "elapsed_ms", "captured_unix")}
                            entry.update(type="private", reason="this room may not be recorded")
                            summary["private_frames"] += 1
                            picture = None
                    # Everything before this position still shows what came before.
                    filler = black_png(*size) if pending_black or last is None else last
                    missing = max(0, position - written)
                    if missing:
                        await write(filler, missing)
                        summary["black_frames" if filler is not last else "repeated_frames"] += missing
                    if message["type"] == "gap" or entry["type"] == "private":
                        pending_black, last = True, None
                    elif picture is not None:
                        pending_black, last = False, picture
                        summary["frames_received"] += 1
                        if entry["camera_id"] not in summary["cameras"]:
                            summary["cameras"].append(entry["camera_id"])
                        if position >= written:
                            await write(picture, 1)
                        else:
                            summary["skipped_frames"] += 1
                    summary["video_frames"] = written
                    entry["video_frame"] = position
                    log.write(json.dumps(entry) + "\n")
                    log.flush()
                    if summary["frames_received"] % (fps * 10) == 0 and shutil.disk_usage(self.output_dir).free < MIN_FREE_BYTES:
                        raise RuntimeError("disk space ran low")

            # Hold the last state up to the moment of stopping.
            end = round((time.monotonic() - started) * fps)
            if end > written:
                filler = black_png(*size) if last is None else last
                summary["black_frames" if last is None else "repeated_frames"] += end - written
                await write(filler, end - written)
        except Exception as exc:
            summary["error"] = f"{type(exc).__name__}: {exc}"
        finally:
            try:
                await asyncio.wait_for(ws.close(), timeout=3)
            except Exception:
                pass
            code = None
            if encoder is not None:
                try:
                    code = await self._finish_encoder(encoder, summary)
                except Exception as exc:
                    detail = f"encoder finalization failed: {type(exc).__name__}: {exc}"
                    summary["error"] = f"{summary['error']}; {detail}" if summary["error"] else detail
                    code = encoder.returncode
                if encoder.returncode is not None:
                    self._encoder = None
                self._encoder_state(summary, encoder)
            summary["video_frames"] = written
            playable = code == 0 and summary["frames_received"] > 0 and partial.is_file() and partial.stat().st_size > 0
            if playable:
                os.replace(partial, video)
            else:
                summary["video"] = str(partial) if partial.is_file() else None
                summary["error"] = summary["error"] or (
                    ("every frame was from a room that may not be recorded" if summary["private_frames"] else
                     "no Program frame arrived") if summary["frames_received"] == 0 else f"ffmpeg exited with {code}")
            summary["state"] = "failed" if not playable else ("ended_early" if summary["error"] else "complete")
            summary["ended_unix"] = time.time()
            video.with_suffix(".json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
