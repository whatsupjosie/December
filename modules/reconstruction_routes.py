# PubCast AI — reconstruction_routes.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""Reconstruction jobs: render a stopped take from its show data, from any camera, in the background.

One job renders at a time (it uses the whole processor); others wait in order. A finished video is
added to its take as an artifact and its manifest as a data file, so both travel with export.
A failure is kept on the job with its reason; nothing half-made is ever added to a take.
"""
from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
import json
import logging
import math
import secrets
import shutil
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request as HTTPRequest
from fastapi.responses import Response, FileResponse, JSONResponse, StreamingResponse
from modules.performance_capture import PerformanceFrame
from modules.persistence import read_json, write_json

from modules.recording import RecordingState, delivery_version
from modules.recording_modes import SHOW_DATA_FILE, checked_show_data, iter_show_data
from modules.reconstruction import (HOST_DIR, DEFAULT_SIZE, FPS_CHOICES, QUALITY, SIZES, ReconstructionError, Request,
                                    check_camera, find_browser, preview_audio, reconstruct)
from modules.route_security import require_role

logger = logging.getLogger("pubcast.reconstruction_routes")

MAX_JOBS_KEPT = 200


class ReconstructionService:
    def __init__(self, recording, *, browser: Optional[Dict[str, Any]] = None):
        self.recording = recording
        self.browser = browser
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self._tasks: Dict[str, asyncio.Task] = {}
        self._lock: Optional[asyncio.Lock] = None

        root = getattr(recording, "base_dir", None)
        self.history = root / "reconstruction_jobs.json" if root is not None else None
        self.history_error = None
        self.history_notice = None
        if self.history is not None:
            self._restore_jobs()

    def _finish(self, job, manifest):
        take_dir = self.recording._session_dir(job["session_id"])
        video = take_dir / manifest["file"]
        artifact = self.recording.register_artifact(job["session_id"], video)
        self.recording.attach_data_file(job["session_id"], take_dir / f"{video.stem}.json")
        job.update(state="complete", finished_utc=time.time(),
                   result={"file": manifest["file"], "artifact": artifact.name, "bytes": video.stat().st_size,
                           "manifest": f"{video.stem}.json", "frames": manifest["frames"],
                           "duration": manifest["verification"]["ffprobe"].get("duration"),
                           "stretches": manifest["stretches"], "render_seconds": manifest["render_seconds"]})

    def _recover_render(self, job):
        progress = job.get("progress") or {}
        if not isinstance(progress, dict) or progress.get("phase") != "publishing":
            return
        try:
            directory = self._scene_path(job["session_id"]).parent
            name = progress["file"]
            if Path(name).name != name or not name.startswith("reconstruct_") or not name.endswith(".mp4"):
                return
            video = directory / name
            receipt = video.with_suffix(".json")
            if video.is_symlink() or receipt.is_symlink():
                return
            manifest = read_json(receipt)
            if (manifest["file"] != name or manifest["take"]["session_id"] != job["session_id"]
                    or not manifest["verification"]["decode"]["ok"]
                    or not manifest["verification"]["ffprobe"]["ok"]):
                return
            prior = self.recording.get_session(job["session_id"]).artifacts
            if any(a.file_path == video and a.sha256 and a.sha256 != manifest["sha256"] for a in prior):
                return
            with video.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != manifest["sha256"]:
                    return
            self._finish(job, manifest)
            job["error"] = None
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ReconstructionError):
            logger.warning("Incomplete render retained for retry: %s", job["job_id"])

    def _restore_jobs(self):
        try:
            rows = read_json(self.history)["jobs"] if self.history.exists() else []
            if not isinstance(rows, list):
                raise ValueError("Invalid reconstruction journal")
        except (ValueError, TypeError, KeyError):
            rows = None
        except OSError:
            self.history_error = "Could not read rebuild history. Original file retained."
            self.history = None
            return

        recovered = False
        damaged = rows is None
        for row in rows or ():
            try:
                if not isinstance(row, dict) or not isinstance(row["job_id"], str) or not row["job_id"]:
                    raise ValueError("Invalid reconstruction ID")
                if row["job_id"] in self.jobs or not isinstance(row["session_id"], str):
                    raise ValueError("Duplicate job or invalid session")
                if not math.isfinite(row["queued_utc"]) or not math.isfinite(row.get("finished_utc", 0)):
                    raise ValueError("Invalid queue time")
                json.dumps(row, allow_nan=False)
                req = Request(**row["request"]).checked()
                if row["state"] == "complete" and not isinstance(row["result"]["file"], str):
                    raise ValueError("Missing artifact name")
                if row["state"] not in {"queued","rendering","cancelling","interrupted","cancelled","failed","complete"}:
                    raise ValueError("Invalid reconstruction state")
                try:
                    self.recording.get_session(row["session_id"])
                except KeyError:
                    continue
                if row["state"] in ("queued", "rendering", "cancelling"):
                    row.update(state="interrupted", finished_utc=time.time(),
                               error="Host restarted before rebuild completion. Check take files before retrying.")
                    self._recover_render(row)
                    recovered = True
                row["request"] = vars(req)
                self.jobs[row["job_id"]] = row
            except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, ReconstructionError):
                damaged = True
        self._trim()
        if recovered and not damaged:
            self._save_jobs()
        if damaged:
            # Never replace an unreadable journal until a byte-for-byte copy exists.
            backup = self.history.with_name(f"reconstruction_jobs.{uuid.uuid4().hex}.damaged")
            try:
                shutil.copy2(self.history, backup)
            except OSError:
                self.history_error = "Rebuild history backup failed. Original file retained. New jobs are in memory only."
                self.history = None
                return
            self.history_notice = f"Recovered {len(self.jobs)} rebuild records. Original saved as {backup.name}."
            self._save_jobs()

    def _save_jobs(self):
        if self.history is None:
            return
        try:
            write_json(self.history, {"jobs": list(self.jobs.values())})
            self.history_error = None
        except (OSError, TypeError, ValueError):
            logger.exception("Reconstruction history write failed")
            self.history_error = "Rebuild history could not be saved."

    def capabilities(self) -> Dict[str, Any]:
        browser = self.browser or find_browser()
        return {"browser": browser, "ffmpeg": bool(shutil.which("ffmpeg")), "ffprobe": bool(shutil.which("ffprobe")),
                "fps": list(FPS_CHOICES), "quality": list(QUALITY), "audio": ["take", "none"],
                "size": {name: {"width": w, "height": h} for name, (w, h) in SIZES.items()},
                "cameras": ["program", "p25d_<package>_<shot>", {"center": "[x, y] 0..1", "zoom": "1..4"}]}

    def _scene_path(self, session_id: str):
        session = self.recording.get_session(session_id)
        if session.state not in (RecordingState.STOPPED, RecordingState.ARCHIVED):
            raise ReconstructionError("Stop the take before inspecting its scene.")
        path = self.recording._session_dir(session_id) / SHOW_DATA_FILE
        if SHOW_DATA_FILE not in session.data_files or not path.is_file():
            raise ReconstructionError("This take has no recorded scene file.")
        return path

    def playback(self, session_id: str):
        path = self._scene_path(session_id)

        def updates():
            # Keep only the current stage in memory, even for multi-hour takes.
            elapsed = offset = 0.0
            paused = origin = None
            try:
                for item in checked_show_data(path):
                    if item.get("header"):
                        origin = item.get("utc_origin")
                        yield json.dumps({"seconds": 0, "switch": {"source": item.get("program")}}) + "\n"
                        continue
                    if item.get("footer"):
                        end = item.get("elapsed_seconds")
                        if end is None and origin is not None and item.get("closed_utc") is not None:
                            end = float(item["closed_utc"]) - float(origin)
                        if end is not None:
                            elapsed = max(elapsed, (paused if paused is not None else end) - offset)
                        break
                    stamp = float(item.get("t", 0))
                    kind = item.get("kind")
                    if kind == "take.paused" and paused is None:
                        elapsed = max(elapsed, stamp - offset)
                        paused = stamp
                    elif kind == "take.resumed" and paused is not None:
                        offset += max(0, stamp - paused)
                        paused = None
                        resumed = item.get("data") or {}
                        if "program" in resumed:
                            yield json.dumps({"seconds": max(elapsed, stamp-offset),
                                              "switch": {"source": resumed["program"]}}) + "\n"
                    if paused is not None:
                        continue
                    elapsed = max(elapsed, stamp - offset)
                    if kind == "camera.switch":
                        cut = item.get("data") or {}
                        if cut.get("destination") == "program":
                            how = cut.get("transition") or {}
                            length = float(how.get("duration_ms", 0))/1000 if how.get("type") == "dissolve" else 0
                            yield json.dumps({"seconds": elapsed, "switch": {"source": cut.get("source_id"),
                                "previous": cut.get("previous_source_id"), "duration": length}}, allow_nan=False) + "\n"
                        continue
                    if kind == "bubble.production":
                        yield json.dumps({"seconds": elapsed, "marker": item.get("data")},
                                         allow_nan=False, separators=(",", ":")) + "\n"
                        continue
                    if kind != "performance.frame":
                        continue
                    data = item.get("data") or {}
                    stage = data.get("stage")
                    if not isinstance(stage, dict) or not isinstance(stage.get("package"), str):
                        continue
                    events = [{"kind": "gesture", "data": g} for g in data.get("gestures") or []]
                    control = data.get("control")
                    if isinstance(control, dict) and control.get("action") == "back_to_one":
                        events.append({"kind": "reset", "data": control})
                    yield json.dumps({"seconds": elapsed, "scene": PerformanceFrame.model_validate(stage).stage(),
                                      "events": events}, allow_nan=False, separators=(",", ":")) + "\n"
                yield json.dumps({"end": elapsed}, allow_nan=False) + "\n"
            except (OSError, ValueError, TypeError, AttributeError, EOFError, ReconstructionError):
                yield '{"error":"Unreadable recording data."}\n'
        return updates()

    def recorded_frame(self, session_id: str, index: int) -> Dict[str, Any]:
        path = self._scene_path(session_id)
        for item in iter_show_data(path):
            if item.get("kind") != "performance.frame":
                continue
            stage = (item.get("data") or {}).get("stage")
            if not isinstance(stage, dict) or not isinstance(stage.get("package"), str):
                continue
            if index == 0:
                return {"seconds": float(item.get("t", 0)), "scene": PerformanceFrame.model_validate(stage).stage()}
            index -= 1
        raise KeyError("Scene update not found")

    def scene_summary(self, session_id: str) -> Dict[str, Any]:
        path = self._scene_path(session_id)
        cameras, packages, props = set(), set(), set()
        markers = 0
        frames = 0
        complete = False
        for item in checked_show_data(path):
            if item.get("header"):
                for camera in item.get("cameras", []):
                    key = camera.get("source_id")
                    if isinstance(key, str) and key.startswith("p25d_"):
                        cameras.add(key)
            elif item.get("footer"):
                complete = True
            elif item.get("kind") == "bubble.production":
                markers += 1
            elif item.get("kind") == "performance.frame":
                stage = (item.get("data") or {}).get("stage")
                if not isinstance(stage, dict) or not isinstance(stage.get("package"), str):
                    continue
                frames += 1
                packages.add(stage["package"])
                prop = stage.get("voxelProp")
                if isinstance(prop, dict) and isinstance(prop.get("prop_id"), str):
                    props.add(prop["prop_id"])
        return {"production_markers": markers, "performance_frames": frames, "closed_cleanly": complete,
                "packages": sorted(packages), "prop_count": len(props),
                "cameras": sorted(key for key in cameras if any(
                    key.startswith(f"p25d_{package}_") for package in packages))}

    def submit(self, session_id: str, request: Request, *, actor: str) -> Dict[str, Any]:
        session = self.recording.get_session(session_id)          # KeyError -> 404
        if session.state not in (RecordingState.STOPPED, RecordingState.ARCHIVED):
            raise ReconstructionError("Stop the take before reconstructing it; its show data is still being written")
        request = request.checked()
        caps = self.capabilities()
        if not caps["browser"].get("available"):
            raise ReconstructionError(caps["browser"].get("reason") or "No rendering browser is available.")
        if not caps["ffmpeg"] or not caps["ffprobe"]:
            raise ReconstructionError("Reconstruction needs both FFmpeg and FFprobe.")
        job_id = uuid.uuid4().hex[:16]
        job = {"job_id": job_id, "session_id": session_id, "state": "queued", "actor": actor,
               "request": {"camera": request.camera, "fps": request.fps, "quality": request.quality,
                           "audio": request.audio, "label": request.label, "size": request.size},
               "queued_utc": time.time(), "progress": None, "result": None, "error": None}
        self.jobs[job_id] = job
        self._trim()
        self._save_jobs()
        task = asyncio.get_running_loop().create_task(self._run(job, request), name=f"reconstruct-{job_id}")
        self._tasks[job_id] = task
        task.add_done_callback(lambda _t, j=job_id: self._tasks.pop(j, None))
        return dict(job)

    def _trim(self) -> None:
        finished = [j for j in self.jobs.values() if j["state"] in ("complete", "failed", "cancelled", "interrupted")]
        # Active work never consumes the allowance for completed history.
        finished.sort(key=lambda job: job.get("finished_utc", job["queued_utc"]))
        for job in finished[:-MAX_JOBS_KEPT]:
            self.jobs.pop(job["job_id"], None)

    async def _run(self, job: Dict[str, Any], request: Request) -> None:
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            if job["state"] == "cancelled":
                return
            job.update(state="rendering", started_utc=time.time())
            self._save_jobs()
            take_dir = self.recording._session_dir(job["session_id"])

            def progress(p: Dict[str, Any]) -> None:
                job["progress"] = p
                if p.get("phase") == "publishing":
                    self._save_jobs()

            try:
                manifest = await reconstruct(take_dir, request, progress=progress,
                                             artifacts=self.recording.get_session(job["session_id"]).artifacts,
                                             cancelled=lambda: job["state"] == "cancelling", browser=self.browser)
                self._finish(job, manifest)
            except ReconstructionError as exc:
                state = "cancelled" if str(exc) == "Cancelled" else "failed"
                job.update(state=state, finished_utc=time.time(), error=str(exc))
            except Exception as exc:              # reported on the job, never swallowed
                logger.exception("Reconstruction %s failed", job["job_id"])
                job.update(state="failed", finished_utc=time.time(), error=f"{type(exc).__name__}: {exc}")

            finally:
                self._trim()
                self._save_jobs()

    def cancel(self, job_id: str) -> Dict[str, Any]:
        job = self.jobs[job_id]
        if job["state"] == "queued":
            job.update(state="cancelled", finished_utc=time.time())
            self._trim()
        elif job["state"] == "rendering" and not self._publishing(job):
            job["state"] = "cancelling"
        self._save_jobs()
        return dict(job)

    @staticmethod
    def _publishing(job):
        return (job.get("progress") or {}).get("phase") == "publishing"

    async def shutdown(self) -> None:
        for job in self.jobs.values():
            if job["state"] == "queued":
                job.update(state="cancelled", finished_utc=time.time())
            elif job["state"] == "rendering" and not self._publishing(job):
                job["state"] = "cancelling"
        self._trim()
        self._save_jobs()
        tasks = list(self._tasks.values())
        if tasks:
            await asyncio.wait(tasks, timeout=30)


def create_reconstruction_router(service: ReconstructionService) -> APIRouter:
    router = APIRouter(tags=["Reconstruction"])

    @router.get("/api/reconstruction/capabilities")
    async def capabilities(identity: Dict[str, Any] = Depends(require_role("mod"))):
        return service.capabilities()

    @router.get("/studio-replay-renderer.js", include_in_schema=False)
    async def preview_script():
        return FileResponse(HOST_DIR / "reconstruct.js", media_type="text/javascript")

    audio_lock = asyncio.Lock()

    @router.get("/api/recording/{session_id}/scene-audio")
    async def scene_audio(session_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
        try:
            path = service._scene_path(session_id)
            if audio_lock.locked():
                raise HTTPException(409, "Another preview mix is in progress.")
            async with audio_lock:
                data = await asyncio.to_thread(preview_audio, path.parent, service.recording.get_session(session_id).artifacts)
            return Response(data, status_code=200 if data else 204, media_type="audio/mp4",
                            headers={"Cache-Control":"no-store"})
        except KeyError:
            raise HTTPException(404, "Take not found") from None
        except ReconstructionError as exc:
            raise HTTPException(409, str(exc)) from None
        except (OSError, ValueError, AttributeError, TypeError):
            raise HTTPException(422, "Could not read recorded audio.") from None

    @router.get("/api/recording/{session_id}/scene-playback")
    async def scene_playback(session_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
        try:
            stream = await asyncio.to_thread(service.playback, session_id)
        except KeyError:
            raise HTTPException(404, "Take not found") from None
        except ReconstructionError as exc:
            raise HTTPException(409, str(exc)) from None
        return StreamingResponse(stream, media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})

    @router.get("/api/recording/{session_id}/scene-update")
    async def scene_update(session_id: str, index: int = Query(ge=0),
                           identity: Dict[str, Any] = Depends(require_role("mod"))):
        try:
            frame = await asyncio.to_thread(service.recorded_frame, session_id, index)
            return JSONResponse(frame, headers={"Cache-Control": "no-store"})
        except KeyError:
            raise HTTPException(404, "Take or update not found") from None
        except ReconstructionError as exc:
            raise HTTPException(409, str(exc)) from None
        except (OSError, ValueError, TypeError, AttributeError):
            raise HTTPException(422, "Recorded stage update is unreadable.") from None

    @router.get("/api/recording/{session_id}/scene-summary")
    async def scene_summary(session_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
        try:
            return await asyncio.to_thread(service.scene_summary, session_id)
        except KeyError:
            raise HTTPException(404, "Take not found") from None
        except ReconstructionError as exc:
            raise HTTPException(409, str(exc)) from None
        except (OSError, ValueError, TypeError, AttributeError):
            raise HTTPException(422, "Recorded scene data could not be read.") from None

    @router.post("/api/recording/{session_id}/reconstruct")
    async def submit(session_id: str, request: HTTPRequest, identity: Dict[str, Any] = Depends(require_role("mod"))):
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "Body must be JSON") from None
        if not isinstance(body, dict) or set(body) - {"camera", "fps", "quality", "audio", "label", "size"}:
            raise HTTPException(400, "Fields: camera, fps, quality, audio, label, size")
        fps = body.get("fps", 30)
        if isinstance(fps, bool) or not isinstance(fps, int):
            raise HTTPException(400, "fps must be an integer")
        try:
            req = Request(camera=check_camera(body.get("camera", "program")), fps=fps,
                          quality=str(body.get("quality", "standard")), audio=str(body.get("audio", "take")),
                          label=str(body.get("label", "")), size=str(body.get("size", DEFAULT_SIZE)))
            return service.submit(session_id, req, actor=str(identity.get("user_id") or "operator"))
        except KeyError:
            raise HTTPException(404, "Take not found") from None
        except ReconstructionError as exc:
            raise HTTPException(409 if "Stop the take" in str(exc) else 400, str(exc)) from None

    @router.get("/api/reconstruction/jobs/{job_id}")
    async def job(job_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
        if job_id not in service.jobs:
            raise HTTPException(404, "Job not found")
        return service.jobs[job_id]

    def video_response(job_id: str):
        job = service.jobs.get(job_id)
        if not job or job.get("state") != "complete":
            raise HTTPException(404, "No completed rebuild for this job")
        try:
            session = service.recording.get_session(job["session_id"])
            directory = service._scene_path(job["session_id"]).parent.resolve()
            name = job["result"]["file"]
            path = directory / name
            if (path.name != name or path.suffix != ".mp4" or path.is_symlink()
                    or not path.is_file() or path.resolve().parent != directory
                    or not any(a.file_path.resolve() == path for a in session.artifacts)):
                raise KeyError(name)
        except (KeyError, OSError, ReconstructionError):
            raise HTTPException(404, "Rebuild artifact unavailable") from None
        return FileResponse(path, media_type="video/mp4", filename=name, headers={"Cache-Control":"no-store"})

    async def verified_video(job_id):
        response = video_response(job_id)
        path = Path(response.path)

        def verify():
            receipt = path.with_suffix(".json")
            version = delivery_version(path), delivery_version(receipt)
            manifest = read_json(receipt)
            sid = service.jobs[job_id]["session_id"]
            session = service.recording.get_session(sid)
            artifact = next((a for a in session.artifacts if a.file_path.resolve() == path), None)
            if (artifact is None or manifest["file"] != path.name or manifest["take"]["session_id"] != sid
                    or (artifact.sha256 and artifact.sha256 != manifest["sha256"])
                    or service.recording._file_digest(path) != manifest["sha256"]
                    or version != (delivery_version(path), delivery_version(receipt))):
                return None
            return version

        try:
            valid = await asyncio.to_thread(verify)
        except (ValueError, KeyError, TypeError, OSError):
            valid = False
        if not valid:
            raise HTTPException(409, "Saved master failed integrity verification. Rebuild the MP4.")
        return response, valid

    @router.get("/api/reconstruction/jobs/{job_id}/video")
    async def video(job_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
        response, _ = await verified_video(job_id)
        return response

    # Browser navigation cannot attach Reach's Authorization header. Exchange it
    # for one short-lived, job-specific form submission. Never put tokens in URLs.
    grants: Dict[str, tuple[str, float, tuple]] = {}

    @router.post("/api/reconstruction/jobs/{job_id}/download-ticket")
    async def issue_ticket(job_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
        _, version = await verified_video(job_id)
        now = time.monotonic()
        for key, (_, deadline, _) in list(grants.items()):
            if deadline <= now:
                del grants[key]
        if len(grants) >= 1024:
            raise HTTPException(429, "Too many pending downloads. Retry in a minute.")
        ticket = secrets.token_urlsafe(32)
        grants[ticket] = (job_id, now + 60, version)
        return JSONResponse({"ticket": ticket}, headers={"Cache-Control": "no-store"})

    @router.post("/api/reconstruction/jobs/{job_id}/video")
    async def browser_download(job_id: str, ticket: str = Form(...)):
        grant = grants.pop(ticket, None)
        if not grant or grant[0] != job_id or grant[1] <= time.monotonic():
            raise HTTPException(403, "Download expired. Click Download MP4 again.")
        response = video_response(job_id)
        path = Path(response.path)
        try:
            if grant[2] != (delivery_version(path), delivery_version(path.with_suffix(".json"))):
                raise HTTPException(409, "Master changed. Request a new download.")
        except (OSError, ValueError):
            raise HTTPException(409, "Master unavailable. Rebuild the MP4.") from None
        return response

    @router.post("/api/reconstruction/jobs/{job_id}/cancel")
    async def cancel(job_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
        if job_id not in service.jobs:
            raise HTTPException(404, "Job not found")
        return service.cancel(job_id)

    @router.get("/api/recording/{session_id}/reconstructions")
    async def for_take(session_id: str, identity: Dict[str, Any] = Depends(require_role("mod"))):
        return {"history_error": service.history_error or service.history_notice, "jobs": [j for j in service.jobs.values() if j["session_id"] == session_id]}

    return router


__all__ = ["ReconstructionService", "create_reconstruction_router"]
