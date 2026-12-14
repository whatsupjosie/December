"""
modules/clip_check_routes.py — the Control Room's two clip buttons.

GET  /api/media/clip/ready    says whether this computer has FFmpeg.
POST /api/media/clip/preview  takes a slice of a clip (the browser sends only the start of the
                              file plus its index) and returns a small playable copy of what
                              arrived, so the person can confirm it is the right file.
POST /api/media/clip/check    takes the whole clip and returns the measured picture and sound
                              report from modules/clip_analysis.py, in RePete's words.

Both take the file as the raw request body with the name in X-Filename (percent encoded), stream
it to a temporary folder and delete it before answering: nothing is added to the media library.
"""
from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List
from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from modules import clip_analysis as analysis
from modules.media_intake import classify_filename, sanitize_upload_name
from modules.route_security import require_role

PREVIEW_SECONDS = 30
PREVIEW_MAX_BYTES = 256 * 1024 ** 2
CHECK_MAX_BYTES = analysis.MAX_BYTES
_PREVIEW_TIMEOUT = 300

# H.264/AAC plays in every current browser; VP8/Vorbis is for an FFmpeg built without libx264.
_ENCODERS = (
    ("video/mp4", ".mp4", ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "28", "-pix_fmt", "yuv420p"],
     ["-c:a", "aac", "-b:a", "96k"], ["-movflags", "+faststart"]),
    ("video/webm", ".webm", ["-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8", "-b:v", "800k"],
     ["-c:a", "libvorbis"], []),
)

# Checking a clip decodes all of it, so only one of these jobs runs at a time.
_one_job = asyncio.Semaphore(1)


def _streams(path: Path) -> Dict[str, Any]:
    r = analysis._run([analysis.tool("ffprobe"), "-v", "error", "-print_format", "json",
                       "-show_format", "-show_streams", "--", str(path)])
    if r.returncode != 0:
        return {}
    return json.loads(r.stdout or b"{}")


def _duration(info: Dict[str, Any]) -> float:
    try:
        return float(info.get("format", {}).get("duration") or 0)
    except (TypeError, ValueError):
        return 0.0


def make_preview(source: Path, work: Path) -> Dict[str, Any]:
    """Turn the received slice into a small clip. A slice ends mid-file, so FFmpeg may complain
    about missing data; what counts is whether it produced something playable."""
    analysis._tools()
    info = _streams(source)
    streams: List[Dict[str, Any]] = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not video and not audio:
        raise analysis.ClipAnalysisError("No picture or sound could be read from this slice of the file")
    last_error = ""
    for media_type, suffix, video_args, audio_args, container_args in _ENCODERS:
        out = work / ("preview" + suffix)
        cmd = [analysis.tool("ffmpeg"), "-nostdin", "-v", "error", "-y", "-i", str(source), "-t", str(PREVIEW_SECONDS)]
        if video:
            cmd += ["-map", "0:v:0", "-vf",
                    "scale=w='min(854,iw)':h='min(854,ih)':force_original_aspect_ratio=decrease,"
                    "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-fpsmax", "30", *video_args]
        if audio:
            cmd += ["-map", "0:a:0", "-ac", "2", *audio_args]
        cmd += [*container_args, str(out)]
        r = analysis._run(cmd, timeout=_PREVIEW_TIMEOUT)
        seconds = _duration(_streams(out)) if out.is_file() and out.stat().st_size else 0.0
        if seconds > 0.1:
            return {"data": out.read_bytes(), "media_type": media_type, "seconds": round(seconds, 1),
                    "video": video, "audio": audio}
        last_error = r.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
        last_error = last_error[0][:300]
    raise analysis.ClipAnalysisError("A preview could not be made from this slice. " + last_error)


async def _receive_file(request: Request, folder: Path, limit: int) -> Path:
    name = sanitize_upload_name(unquote(request.headers.get("x-filename", "")))
    fmt = classify_filename(name)
    if fmt is None or fmt.kind not in ("video_asset", "audio_asset"):
        raise HTTPException(415, f"{name} is not a video or sound file PubCast accepts")
    too_big = f"This file is over the {limit // (1024 ** 2)} MB limit for this step"
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise HTTPException(413, too_big)
    target = folder / name
    size = 0
    with target.open("wb") as out:
        async for chunk in request.stream():
            size += len(chunk)
            if size > limit:
                raise HTTPException(413, too_big)
            out.write(chunk)
    if not size:
        raise HTTPException(400, "No file data arrived")
    if declared.isdigit() and size != int(declared):
        raise HTTPException(400, "The upload stopped early; send it again")
    return target


def _refusal(error: analysis.ClipAnalysisError) -> HTTPException:
    message = str(error)
    if "not installed" in message:
        return HTTPException(503, "FFmpeg is not installed on the computer running PubCast, "
                                  "so it cannot read video yet")
    return HTTPException(422, message)


def add_clip_check_routes(router: APIRouter, resolve_root: Callable[[Request], Path]) -> None:
    """Add the two clip routes to the media intake router (prefix /api/media)."""

    def scratch(request: Request) -> tempfile.TemporaryDirectory:
        parent = resolve_root(request) / "clip_checks"
        parent.mkdir(parents=True, exist_ok=True)
        return tempfile.TemporaryDirectory(prefix="clip-", dir=parent, ignore_cleanup_errors=True)

    @router.get("/clip/ready")
    async def clip_ready(identity: Dict[str, Any] = Depends(require_role("crew"))) -> Dict[str, bool]:
        """Asked before anything is sent, so a large clip is not uploaded only to be turned away."""
        return {"ffmpeg": bool(analysis.tool("ffmpeg") and analysis.tool("ffprobe"))}

    @router.post("/clip/preview")
    async def clip_preview(request: Request,
                           identity: Dict[str, Any] = Depends(require_role("crew"))) -> Response:
        with scratch(request) as folder:
            source = await _receive_file(request, Path(folder), PREVIEW_MAX_BYTES)
            try:
                async with _one_job:
                    made = await asyncio.to_thread(make_preview, source, Path(folder))
            except analysis.ClipAnalysisError as error:
                raise _refusal(error) from error
        video = made["video"] or {}
        headers = {"Cache-Control": "no-store", "X-Sample-Seconds": str(made["seconds"]),
                   "X-Has-Video": "1" if made["video"] else "0", "X-Has-Audio": "1" if made["audio"] else "0",
                   "X-Source-Size": f"{video.get('width', 0)}x{video.get('height', 0)}"}
        return Response(content=made["data"], media_type=made["media_type"], headers=headers)

    @router.post("/clip/check")
    async def clip_check(request: Request,
                         identity: Dict[str, Any] = Depends(require_role("crew"))) -> Dict[str, Any]:
        with scratch(request) as folder:
            source = await _receive_file(request, Path(folder), CHECK_MAX_BYTES)
            try:
                async with _one_job:
                    result = await asyncio.to_thread(analysis.analyze_technical, source)
            except analysis.ClipAnalysisError as error:
                raise _refusal(error) from error
        return {"status": "ok", "report": analysis.render_as_repete(result), "result": result}
