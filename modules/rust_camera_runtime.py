"""Rust camera-control coordinator and readable native confidence-frame bridge.

This is intentionally *not* camera authority. CameraManager owns desired state;
this runtime mirrors canonical VOXEL_3D state to the authenticated Rust receiver.
Stage-1 ACKs prove control-plane application only. A Stage-3 snapshot proves
GPU submission and readback separately; the two claims are never conflated.
"""
from __future__ import annotations

import asyncio
import json
import os
import secrets
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from modules import native_video
from modules.cameras import CameraManager, CameraPoseEvent, CameraSource, CameraSwitchEvent, CameraTransport

PROTOCOL = "pubcast.camera.control.v1"
SNAPSHOT_PROTOCOL = "pubcast.renderer.snapshot.v1"
# The renderer opens the graphics card and draws a test picture before it listens,
# which takes much longer than a moment on older hardware.
START_TIMEOUT_SECONDS = 30.0
# A renderer that keeps dying is left down: at most this many restarts per window.
RESTART_LIMIT = 5
RESTART_WINDOW_SECONDS = 60.0

STAGE_PROTOCOL = "pubcast.renderer.stage.v1"


class StageRefused(RuntimeError):
    """The renderer answered and said no: it still shows the room it showed, so nothing is in doubt."""


VIDEO_PROTOCOL = native_video.PROTOCOL


class RustCameraRuntime:
    def __init__(self, cameras:CameraManager, *, url:Optional[str]=None, token:Optional[str]=None, enabled:Optional[bool]=None):
        self.cameras=cameras
        self.url=url or os.getenv("PUBCAST_RUST_CAMERA_CONTROL_URL","ws://127.0.0.1:8765")
        # Unset means automatic: on whenever there is a renderer here that we can start.
        # "1" forces it on; anything else, such as "0", turns it off.
        setting=os.getenv("PUBCAST_ENABLE_RUST_CAMERA_CONTROL","").strip()
        if enabled is None:
            self.enabled=setting=="1" or (setting=="" and self._can_launch())
        else:
            self.enabled=bool(enabled)
        self.token=token if token is not None else os.getenv("PUBCAST_CAMERA_CONTROL_TOKEN","")
        if self.enabled and not self.token and token is None and self._can_launch():
            self.token=secrets.token_hex(32)   # private to this run, handed to the renderer we start
        if self.enabled and not self.token:
            raise RuntimeError("PUBCAST_CAMERA_CONTROL_TOKEN is required when Rust camera control is enabled")
        self._ws=None; self._lock=asyncio.Lock(); self._sub=None; self._last_revision=0
        self._renderer_process=None
        self._lifecycle = asyncio.Lock()
        self._wanted = False   # a start succeeded and nobody has asked for a stop
        self._watcher = None   # waits on the renderer process we own
        self._hung = False     # the last request went unanswered, so the process is suspect
        self._restarts = []
        self.recorder=None   # finalized before the renderer it reads from goes away
        # The 2.5D stage the host asked for (modules/rust_stage.py); sent again after a reconnect.
        self._stage = None
        self.stage_info:Optional[dict]=None
        self.stage_error:Optional[str]="the renderer's room has not been confirmed; set or clear the room before recording"
        self.stage_rules:dict={}   # stage id -> recording rule, for the recorder
        self._stage_lock = asyncio.Lock()
        self._voxel_change_uncertain = False
        self._registered_sources = {}
        self._mirrored_modes = {}
        self._mirrored_poses = {}
        self._mirrored_revisions = {}
        self._state_lock = asyncio.Lock()
        self._program_epoch = 0
        self._control_fault = None
        self._tasks:set=set()  # strong references: a bare create_task can be garbage collected mid-flight
        self._mirror_dirty = False   # canonical camera state changed since the last reconciliation began
        self._reconciler = None      # the one running reconciliation task, if any
        self.last_ack:Optional[dict]=None; self.last_snapshot:Optional[dict]=None; self.last_error:Optional[str]=None
        # Camera video for the studio's recorder (modules/native_video.py): open once the renderer answers hello.
        self.video_error:Optional[str]=None
        native_video.set_room_source(self.room_on_air)
        self.ensure_minimum_voxel_cameras()

    def ensure_minimum_voxel_cameras(self, minimum:int=2)->None:
        existing=[c for c in self.cameras.list_sources() if c.transport==CameraTransport.VOXEL_3D]
        idx=1
        while len(existing)<minimum:
            cid=f"rust_cam_{idx}"; idx+=1
            if self.cameras.get(cid): continue
            src=CameraSource(source_id=cid,name=f"Rust Camera {len(existing)+1}",location="pubworld",description="Canonical Rust renderer camera slot",transport=CameraTransport.VOXEL_3D,endpoint=f"rust://{cid}",position=[0.0,1.65,4.0+len(existing)],rotation=[0.0,180.0,0.0],fov=50.0,tags=["voxel","rust","canonical-slot"])
            self.cameras.register(src); existing.append(src)

    def _revision(self)->int:
        candidate=time.time_ns() & ((1<<63)-1)
        self._last_revision=max(candidate,self._last_revision+1)
        return self._last_revision

    def _healthy(self)->bool:
        return self._ws is not None and self._sub is not None and self._control_fault is None

    async def probe_control_peer(self) -> tuple[str, str]:
        """Read the configured receiver without using or recovering the production socket."""
        if not self.enabled:
            return "unavailable", "Native renderer camera control is disabled"

        import websockets

        request_id = uuid.uuid4().hex
        envelope = {"protocol": PROTOCOL, "token": self.token, "request_id": request_id, "action": "status"}
        try:
            # Use the same authenticated receiver as camera control. Give this read its own
            # short-lived socket so a dead peer cannot interrupt an active camera or take.
            async with asyncio.timeout(4):
                async with websockets.connect(self.url, max_size=4096, close_timeout=0.5) as ws:
                    await ws.send(json.dumps(envelope))
                    reply = json.loads(await ws.recv())
        except (OSError, TimeoutError, websockets.WebSocketException):
            return "failing", "The native renderer status request went unanswered"
        except ValueError:
            return "unverified", "The native renderer returned an invalid status reply"

        if (not isinstance(reply, dict) or reply.get("protocol") != PROTOCOL
                or reply.get("request_id") != request_id or reply.get("stage") != 1
                or reply.get("frame_path_proven") is not False):
            return "unverified", "The native renderer status reply could not be matched to this check"
        if reply.get("ok") is not True:
            return "failing", "The native renderer refused the status request"
        return "working", "The native renderer acknowledged this authenticated camera-control check"

    async def start(self)->dict:
        if not self.enabled: return self.status()
        async with self._lifecycle:
            if not self._healthy():
                try:
                    await self._connect()
                except Exception as exc:
                    self.last_error = str(exc)
                    raise
            self._wanted = True
        return self.status()

    async def _connect(self)->None:
        if self._ws is not None or self._sub is not None:
            await self._drop_link()   # a renderer that is still running keeps its performers
        self.stage_error = "the renderer's room has not been confirmed; set or clear the room before recording"
        self._clear_mirror_state()
        self._control_fault = None
        self.last_ack = self.last_snapshot = self.last_error = None
        spawned_here = False
        import websockets
        try:
            try:
                self._ws=await websockets.connect(self.url, max_size=8*1024**2)
            except OSError:
                if self._renderer_process is not None:
                    await self._stop_local_renderer()   # one of ours that no longer answers
                await self._start_local_renderer()
                spawned_here = True
                deadline=time.monotonic()+START_TIMEOUT_SECONDS
                while True:
                    try:
                        self._ws=await websockets.connect(self.url, max_size=8*1024**2)
                        break
                    except OSError:
                        process=self._renderer_process
                        if process is not None and process.returncode is not None:
                            raise RuntimeError(f"packaged Rust renderer exited with code {process.returncode}{self._log_tail()}")
                        if time.monotonic()>=deadline:
                            raise RuntimeError("packaged Rust renderer did not open its camera-control socket"+self._log_tail())
                        await asyncio.sleep(0.05)
            ack = await self._request("hello")
            if not ack.get("ok"):
                raise RuntimeError(ack.get("error") or "camera hello rejected")
            if self._sub is None:
                self._sub = self.cameras.subscribe(self._on_camera_event)
            async with self._state_lock:
                await self._reconcile_cameras()
            await self._open_video()
            async with self._stage_lock:
                if self._stage is not None:
                    # After a reconnect or a restarted renderer, put the room back on air.
                    try:
                        await self._install_stage(self._stage, self.stage_info)
                        self.stage_error = None
                        self._voxel_change_uncertain = False
                    except Exception as exc:
                        self.stage_error = f"the room could not be restored: {exc}"
                elif spawned_here and self._renderer_process is not None and self._renderer_process.returncode is None:
                    # This process starts without a stage. An already running renderer may still show a
                    # private room from another host. Keep that attachment unconfirmed until set or cleared.
                    self.stage_info = None
                    self.stage_error = None
                    self._voxel_change_uncertain = False
        except BaseException as start_failure:
            # A failed or cancelled handshake releases a renderer we just launched. If that
            # cleanup fails too, the start failure is still what is reported.
            try:
                await self._teardown()
            except BaseException as cleanup_failure:
                raise start_failure from cleanup_failure
            raise

    async def _open_video(self)->None:
        """Ask the renderer where its camera video is served, so Rust cameras can be recorded.

        A renderer without the video service still gives pose control and the Program stream; only recording
        a Rust camera is refused then, with this error in the status.
        """
        import websockets
        request_id = uuid.uuid4().hex
        envelope = {"protocol": VIDEO_PROTOCOL, "token": self.token, "request_id": request_id, "action": "key"}
        try:
            # Its own socket, as for the stage: an older renderer that does not know this request must not
            # cost the camera-control connection.
            async with websockets.connect(self.url) as ws:
                await asyncio.wait_for(ws.send(json.dumps(envelope, separators=(",", ":"))), timeout=5)
                reply = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
            if not isinstance(reply, dict) or reply.get("protocol") != VIDEO_PROTOCOL or reply.get("request_id") != request_id:
                raise RuntimeError("this renderer does not serve camera video (rebuild it from rust_crate)")
            native_video.set_provider(reply)
            self.video_error = None
        except Exception as exc:
            native_video.clear_provider()
            self.video_error = f"camera video unavailable: {exc}"

    async def _send_stage(self, action: str, stage: Optional[dict], *, stage_id: Optional[str] = None) -> dict:
        """One request on its own socket, so camera control is never disturbed."""
        import websockets
        request_id = uuid.uuid4().hex
        message = {"protocol":STAGE_PROTOCOL,"token":self.token,"request_id":request_id,"action":action}
        if stage is not None:
            message["voxel_stage" if action == "set_voxel" else "stage"] = stage
        if stage_id is not None:
            message["stage_id"] = stage_id
        try:
            async with websockets.connect(self.url) as ws:
                await asyncio.wait_for(ws.send(json.dumps(message,separators=(",",":"))), timeout=5)
                reply = json.loads(await asyncio.wait_for(ws.recv(), timeout=20))
        except (OSError, asyncio.TimeoutError, websockets.WebSocketException, ValueError) as exc:
            raise RuntimeError(f"the renderer did not answer the room request: {type(exc).__name__}") from exc
        if not isinstance(reply, dict):
            raise RuntimeError("The renderer returned an invalid room receipt")
        if reply.get("protocol") != STAGE_PROTOCOL:
            raise RuntimeError("the room protocol was not confirmed by the renderer; rebuild it if necessary")
        if reply.get("request_id") != request_id:
            raise RuntimeError("the renderer's answer was for another room request")
        if reply.get("ok") is not True:
            error = reply.get("error") or "the renderer refused the room"
            if action in ("set_voxel", "verify_voxel") and error == "unsupported action":
                error = "This renderer lacks native voxel stages. Rebuild it from the current Rust source."
            raise StageRefused(error)
        return reply

    @staticmethod
    def _voxel_receipt(reply: dict, info: dict) -> dict:
        actual = reply.get("voxel") or {}
        expected = info["voxel"]
        digest = reply.get("frame_sha256")
        if (not isinstance(actual, dict) or reply.get("stage_id") != info["id"]
                or any(actual.get(key) != expected[key] for key in ("asset_id", "revision", "block_count"))
                or not isinstance(digest, str) or len(digest) != 64
                or any(character not in "0123456789abcdef" for character in digest)
                or not reply.get("camera_id")):
            raise RuntimeError("The renderer did not prove that it drew the selected voxel revision")
        return {"camera_id": reply["camera_id"], "frame_sha256": digest}

    async def _install_stage(self, stage: dict, info: dict) -> None:
        if not stage.get("voxel"):
            await self._send_stage("set", stage)
            return
        reply = await self._send_stage("set_voxel", stage)
        info["voxel_render"] = self._voxel_receipt(reply, info)

    async def verify_voxel_stage(self) -> Optional[dict]:
        """Read fresh renderer proof for the currently selected revision before Roll."""
        info = self.stage_info
        if not info or not info.get("voxel"):
            return None
        if self.stage_error or self._stage_lock.locked() or not self.status().get("connected"):
            raise RuntimeError(self.stage_error or "The selected native stage is not connected or confirmed")
        async with self._stage_lock:
            reply = await self._send_stage("verify_voxel", None, stage_id=info["id"])
            if self.stage_error or self.stage_info is not info:
                raise RuntimeError("The selected native voxel stage changed during preflight")
            proof = self._voxel_receipt(reply, info)
            return {"stage_id": info["id"], **info["voxel"], **proof}

    def voxel_control_required(self) -> bool:
        return self._voxel_change_uncertain or bool((self.stage_info or {}).get("voxel"))

    def room_on_air(self)->dict:
        """For the recorder (modules/native_video.py): the room the renderer shows, and whether that is in doubt.

        In doubt while a room change is pending, after a change the renderer did not confirm (it may or may not
        have switched), and after a room that could not be restored on reconnect, until a room is confirmed again.
        """
        return {"on_air": self.stage_info, "in_doubt": self.stage_error}

    async def set_stage(self, stage:dict, info:dict)->None:
        if self._stage_lock.locked():
            # StageDirector checked live takes immediately before this call. Queuing here would let a
            # new take start after that check and before this room is sent to the renderer.
            raise RuntimeError("Another room change is in progress; wait for its answer before changing rooms")
        async with self._stage_lock:
            if not self.enabled or not self.status().get("connected"):
                raise RuntimeError("The Rust renderer is not connected")
            # Known before it can appear on a frame, so the recorder can never meet an unlabelled room.
            self.stage_rules[stage["id"]] = info["recording"]
            previous_doubt = self.stage_error
            previous_voxel_doubt = self._voxel_change_uncertain
            self._voxel_change_uncertain = previous_voxel_doubt or bool(stage.get("voxel"))
            pending = f"the change to {info.get('room') or stage.get('id')} was not confirmed"
            # A raw camera take must not start on the old room's permission while the renderer may already
            # show the new room. Serialize changes so one acknowledgement cannot clear another's doubt.
            self.stage_error = pending + " (waiting for the renderer)"
            try:
                await self._install_stage(stage, info)
            except StageRefused:
                self.stage_error = previous_doubt  # a definite no preserves the previous certainty, or doubt
                self._voxel_change_uncertain = previous_voxel_doubt
                raise
            except Exception as exc:
                self.stage_error = f"{pending} ({exc})"
                raise
            self._stage, self.stage_info, self.stage_error = stage, info, None
            self._voxel_change_uncertain = False

    async def clear_stage(self)->None:
        if self._stage_lock.locked():
            raise RuntimeError("Another room change is in progress; wait for its answer before changing rooms")
        async with self._stage_lock:
            if not self.enabled or not self.status().get("connected"):
                raise RuntimeError("The Rust renderer is not connected")
            previous_doubt = self.stage_error
            self.stage_error = "clearing the room was not confirmed (waiting for the renderer)"
            try:
                await self._send_stage("clear", None)
            except StageRefused:
                self.stage_error = previous_doubt
                raise
            except Exception as exc:
                self.stage_error = f"clearing the room was not confirmed ({exc})"
                raise
            self._stage = self.stage_info = self.stage_error = None
            self._voxel_change_uncertain = False

    async def stop(self)->None:
        self._wanted = False
        async with self._lifecycle:
            await self._teardown()

    async def _teardown(self)->None:
        """Finish any recording first, then let go of the link and any renderer we started."""
        native_video.clear_provider()
        self.stage_error = "the renderer is disconnected; its room has not been confirmed"
        recording_failure = None
        try:
            try:
                if self.recorder is not None:
                    await self.recorder.stop()
            except BaseException as exc:
                recording_failure = exc
        finally:
            # A failed summary write (or cancellation) must not leave a renderer, socket, subscriber
            # or mirror task alive. Preserve the recording failure after completing this teardown.
            try:
                try:
                    await self._drop_link()
                finally:
                    await self._stop_local_renderer()
            except BaseException as cleanup_failure:
                if recording_failure is not None:
                    raise recording_failure from cleanup_failure
                raise
        if recording_failure is not None:
            raise recording_failure

    async def _drop_link(self)->None:
        subscription, self._sub = self._sub, None
        if subscription is not None:
            self.cameras.unsubscribe(subscription)
        pending=list(self._tasks)
        for task in pending: task.cancel()
        if pending: await asyncio.gather(*pending,return_exceptions=True)
        self._tasks.clear()
        self._mirror_dirty = False; self._reconciler = None
        ws, self._ws = self._ws, None
        self._clear_mirror_state()
        self.last_snapshot = None
        if ws is not None:
            await asyncio.wait_for(ws.close(), timeout=3)

    async def _recover(self, *, process_exited:bool=False)->None:
        """Bring a running renderer link back after a crash or a broken connection."""
        async with self._lifecycle:
            if not self._wanted or (self._healthy() and not process_exited):
                return
            now=time.monotonic()
            self._restarts=[t for t in self._restarts if now-t < RESTART_WINDOW_SECONDS]
            if len(self._restarts) >= RESTART_LIMIT:
                self.last_error=self._control_fault=(f"renderer failed {RESTART_LIMIT} times in a minute; "
                                                     f"not restarting it again yet{self._log_tail()}")
                return
            self._restarts.append(now)
            try:
                if process_exited or self._hung:
                    self._hung = False
                    try:
                        await self._teardown()   # finishes a recording that was running on the old renderer
                    except Exception as exc:
                        self.last_error = f"the recording on the stopped renderer did not finish cleanly: {exc}"
                await self._connect()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.last_error=self._control_fault=f"renderer restart failed: {exc}"

    async def _watch(self, process)->None:
        code=await process.wait()
        if process is not self._renderer_process or not self._wanted:
            return
        self.last_error=self._control_fault=f"renderer stopped unexpectedly with code {code}{self._log_tail()}"
        self.last_snapshot=None
        await asyncio.sleep(0.5)
        await self._recover(process_exited=True)



    def _renderer_binary(self)->Path:
        configured=os.getenv("PUBCAST_RENDERER_BINARY","").strip()
        if configured: return Path(configured).expanduser()
        root=Path(__file__).resolve().parents[1]
        return root / "bin" / ("ws_renderer.exe" if os.name=="nt" else "ws_renderer")

    def _is_local_url(self)->bool:
        parsed=urlparse(self.url)
        return parsed.scheme in {"ws","wss"} and parsed.hostname in {"127.0.0.1","localhost","::1"}

    @staticmethod
    def _autostart_allowed()->bool:
        return str(os.getenv("PUBCAST_AUTO_START_RUST_RENDERER","1")).strip().lower() in {"1","true","yes","on"}

    def _can_launch(self)->bool:
        """There is a renderer for this computer and we are allowed to start it."""
        shipped=sys.platform.startswith(("win","linux"))   # no renderer is shipped for other systems
        if not shipped and not os.getenv("PUBCAST_RENDERER_BINARY","").strip():
            return False
        return self._is_local_url() and self._autostart_allowed() and self._renderer_binary().is_file()

    def _log_path(self)->Path:
        data=os.getenv("PUBCAST_DATA_DIR","").strip()
        root=Path(data) if data else Path(__file__).resolve().parents[1] / "data"
        return root / "logs" / "ws_renderer.log"

    def _log_tail(self, lines:int=6)->str:
        try:
            with self._log_path().open("rb") as handle:
                handle.seek(0,os.SEEK_END)
                handle.seek(max(0,handle.tell()-4096))
                text=handle.read().decode("utf-8","replace")
        except OSError:
            return ""
        tail=[line.strip() for line in text.splitlines() if line.strip()][-lines:]
        return (". The renderer said: " + " | ".join(tail)) if tail else ""

    def _open_log(self):
        """This run's log, keeping the previous run's beside it. None if the folder is not writable."""
        path=self._log_path()
        try:
            path.parent.mkdir(parents=True,exist_ok=True)
            if path.exists():
                try: os.replace(path,path.with_name("ws_renderer.previous.log"))
                except OSError: pass
            return path.open("wb")
        except OSError:
            return None

    async def _start_local_renderer(self)->None:
        parsed=urlparse(self.url)
        if not self._is_local_url():
            raise RuntimeError(f"Rust camera service unavailable at non-local URL {self.url}")
        if not self._autostart_allowed():
            raise RuntimeError("Rust camera service unavailable and renderer auto-start is disabled")
        binary=self._renderer_binary()
        if not binary.is_file():
            raise RuntimeError(f"packaged Rust renderer is missing: {binary}")
        if os.name=="posix" and not os.access(binary,os.X_OK):
            try: binary.chmod(binary.stat().st_mode|0o111)
            except OSError as exc: raise RuntimeError(f"packaged Rust renderer is not executable: {binary}") from exc
        env=os.environ.copy()
        env["PUBCAST_CAMERA_CONTROL_TOKEN"]=self.token
        env["PUBCAST_WS_PORT"]=str(parsed.port or (443 if parsed.scheme=="wss" else 80))
        if parsed.hostname=="::1": env.setdefault("PUBCAST_WS_BIND","::1")
        env["PUBCAST_EXIT_WITH_PARENT"]="1"
        options={}
        if os.name=="nt": options["creationflags"]=subprocess.CREATE_NO_WINDOW
        log=self._open_log()
        try:
            # stdin stays open for as long as we live; the renderer exits when it closes.
            self._renderer_process=await asyncio.create_subprocess_exec(
                str(binary),cwd=str(binary.parent.parent),env=env,stdin=asyncio.subprocess.PIPE,
                stdout=log or asyncio.subprocess.DEVNULL,stderr=log or asyncio.subprocess.DEVNULL,**options,
            )
        except OSError as exc:
            raise RuntimeError(f"packaged Rust renderer could not be started: {binary}: {exc}") from exc
        finally:
            if log is not None: log.close()
        self._watcher=asyncio.get_running_loop().create_task(self._watch(self._renderer_process))

    async def _stop_local_renderer(self)->None:
        process=self._renderer_process
        self._renderer_process=None
        watcher, self._watcher = self._watcher, None
        if watcher is not None and watcher is not asyncio.current_task():
            watcher.cancel()
        if process is None:return
        if process.stdin is not None:
            process.stdin.close()   # asks it to shut itself down
        if process.returncode is not None:return
        try:
            await asyncio.wait_for(process.wait(),timeout=2);return
        except asyncio.TimeoutError:
            pass
        process.terminate()
        try: await asyncio.wait_for(process.wait(),timeout=3)
        except asyncio.TimeoutError:
            process.kill();await process.wait()

    def _on_camera_event(self,event:Any)->None:
        if not self.enabled or not isinstance(event, (CameraSwitchEvent, CameraPoseEvent)):
            return
        if isinstance(event, CameraPoseEvent):
            source = self.cameras.get(event.source_id)
            if source is None or source.transport != CameraTransport.VOXEL_3D:
                return
        if isinstance(event, CameraSwitchEvent) and event.destination == "program":
            self._program_epoch += 1
            self.last_snapshot = None
        # Newest state wins. Reconciliation always sends the current canonical state and skips what
        # the receiver already holds, so one running reconciler serves every event: an event that
        # arrives while it runs only asks for one more pass. Nothing queues, and nothing waits.
        self._mirror_dirty = True
        if self._reconciler is not None:
            return
        try: task=asyncio.get_running_loop().create_task(self._mirror())
        except RuntimeError:
            self._mirror_dirty = False
            return
        self._reconciler = task
        self._tasks.add(task); task.add_done_callback(self._tasks.discard)

    async def _mirror(self)->None:
        """Reconcile until no newer change is waiting; a failure is recorded in status, not lost."""
        try:
            while self._mirror_dirty:
                self._mirror_dirty = False
                # Reconcile from current canonical truth, not historical event destinations.
                # A cut to a non-native source must demote the old native Program too.
                async with self._state_lock:
                    await self._reconcile_cameras()
        except asyncio.CancelledError: raise
        except Exception as exc:
            self.last_error = self._control_fault = f"camera mirror failed: {exc}"
        finally:
            # No await between the loop's last check and here, so no change can slip past unsent.
            if self._reconciler is asyncio.current_task():
                self._reconciler = None

    def _clear_mirror_state(self):
        self._registered_sources.clear()
        self._mirrored_modes.clear()
        self._mirrored_poses.clear()
        self._mirrored_revisions.clear()

    @staticmethod
    def _pose(source):
        return (tuple(source.position), tuple(source.rotation), source.fov, source.focus)

    @staticmethod
    def _pose_payload(pose):
        position, rotation, fov, focus = pose
        return dict(position=position, rotation=rotation, fov=fov, focus=focus)

    @staticmethod
    def _require_ack(ack):
        if ack.get("ok") is not True:
            raise RuntimeError(ack.get("error") or "renderer camera command rejected")

    async def _reconcile_cameras(self):
        """Caller holds _state_lock across the whole reconciliation/snapshot.

        Existing v1 receiver supports only per-source mode changes. Demote old
        roles before promoting new ones; never expose an intermediate snapshot.
        A single camera selected in both roles is Program in the native fleet.
        """
        program = self.cameras.get_program_source()
        preview = self.cameras.get_preview_source()
        desired = {}
        for source in self.cameras.list_sources():
            if source.transport != CameraTransport.VOXEL_3D:
                continue
            mode = "Program" if source is program else "Preview" if source is preview else "Donor"
            desired[source.source_id] = (source, mode, self._pose(source))

        # Demote old Program/Preview even when removed from the host registry.
        for source_id, mode in tuple(self._mirrored_modes.items()):
            target = desired.get(source_id)
            if mode != "Donor" and (target is None or target[1] != mode
                                    or self._registered_sources.get(source_id) is not target[0]):
                revision = self._revision()
                ack = await self._request("set_mode", camera_id=source_id,
                                          revision=revision, mode="Donor")
                self._require_ack(ack)
                self._mirrored_modes[source_id] = "Donor"
                self._mirrored_revisions[source_id] = revision

        for source_id, (source, mode, pose) in desired.items():
            if self._registered_sources.get(source_id) is not source:
                self._require_ack(await self._register(source, pose=pose))
                if self._registered_sources.get(source_id) is not source:
                    raise RuntimeError("native camera changed during registration")
            if self._mirrored_modes.get(source_id) != mode:
                action = "set_mode"
                extra = {"mode": mode}
            elif self._mirrored_poses.get(source_id) != pose:
                action = "update_pose"
                extra = {}
            else:
                continue
            revision = self._revision()
            ack = await self._request(action, camera_id=source_id, revision=revision,
                                      **extra, **self._pose_payload(pose))
            self._require_ack(ack)
            self._mirrored_modes[source_id] = mode
            self._mirrored_poses[source_id] = pose
            self._mirrored_revisions[source_id] = revision

        # Removed native IDs can remain dormant on the v1 receiver. Their
        # acknowledged demotion above makes them ineligible for Program.
        for source_id in tuple(self._registered_sources):
            if source_id not in desired:
                self._registered_sources.pop(source_id, None)
                self._mirrored_modes.pop(source_id, None)
                self._mirrored_poses.pop(source_id, None)
                self._mirrored_revisions.pop(source_id, None)

    async def _register(self,source:CameraSource, *, pose=None)->dict:
        pose = self._pose(source) if pose is None else pose
        revision = self._revision()
        ack = await self._request("register",camera_id=source.source_id,revision=revision,
                                   name=source.name, **self._pose_payload(pose))
        if ack.get("ok") and self.cameras.get(source.source_id) is source:
            self._registered_sources[source.source_id] = source
            self._mirrored_modes[source.source_id] = "Donor"
            self._mirrored_poses[source.source_id] = pose
            self._mirrored_revisions[source.source_id] = revision
        return ack

    def cadet_control_ready(self, source_id: str) -> bool:
        """Control-plane evidence only: never claim a rendered frame from an ACK."""
        source = self.cameras.get(source_id)
        return (self.enabled and self._ws is not None and self._sub is not None
                and self._control_fault is None and source is not None
                and self._registered_sources.get(source_id) is source)

    def camera_mirror_busy(self) -> bool:
        """Report only. The Camera Cadet never waits on this; mirroring cannot build a backlog."""
        return self._reconciler is not None or self._lock.locked() or self._state_lock.locked()

    async def _exchange(self, envelope: dict, protocol: str) -> dict:
        """Bound a request and discard an ambiguous socket before another request."""
        async with self._lock:
            ws = self._ws
            if ws is None:
                raise RuntimeError("Rust camera control is not connected")
            try:
                await asyncio.wait_for(ws.send(json.dumps(envelope,separators=(",",":"))), timeout=5)
                raw = await asyncio.wait_for(ws.recv(), timeout=5)
                response = json.loads(raw)
                if (not isinstance(response, dict) or response.get("protocol") != protocol
                        or response.get("request_id") != envelope["request_id"]):
                    raise RuntimeError("mismatched renderer response")
                return response
            except (Exception, asyncio.CancelledError) as exc:
                self._hung = isinstance(exc, (TimeoutError, asyncio.TimeoutError))
                self.last_error = self._control_fault = f"renderer exchange failed: {type(exc).__name__}: {exc}"
                self._ws = None
                self._clear_mirror_state()
                self.last_snapshot = None
                try:
                    await asyncio.wait_for(ws.close(), timeout=3)
                except Exception:
                    pass
                raise

    async def _request(self,action:str,**payload)->dict:
        if self._ws is None: raise RuntimeError("Rust camera control is not connected")
        request_id=uuid.uuid4().hex
        envelope={"protocol":PROTOCOL,"token":self.token,"request_id":request_id,"action":action,"timestamp":time.time(),**payload}
        ack = await self._exchange(envelope, PROTOCOL)
        self.last_ack = ack
        if (ack.get("ok") is not True or
                ("camera_id" in payload and ack.get("camera_id") != payload["camera_id"]) or
                ("revision" in payload and ack.get("revision") != payload["revision"])):
            self.last_error = self._control_fault = str(ack.get("error") or "camera command rejected or ACK identity mismatch")
            # A malformed success must never count as registered control evidence.
            ack = dict(ack, ok=False, error=self.last_error)
            self.last_ack = ack
        return ack

    async def snapshot(self)->dict:
        """Return a verified identity/revision snapshot of canonical native Program.

        The control lock spans reconciliation and frame readback, not just one
        WebSocket message. No frame from a superseded cut is accepted.
        """
        # Only a lost link is repaired here. A renderer that answered and refused
        # stays failed closed, as before.
        if self._wanted and self._ws is None:
            await self._recover()
        async with self._state_lock:
            self.last_snapshot = None
            try:
                if self._ws is None or self._control_fault is not None:
                    raise RuntimeError("Rust camera control is unavailable or unhealthy")
                program = self.cameras.get_program_source()
                epoch = self._program_epoch
                await self._reconcile_cameras()
                if program is None or program.transport != CameraTransport.VOXEL_3D:
                    raise RuntimeError("Canonical Program is not a native camera")
                if self.cameras.get_program_source() is not program or epoch != self._program_epoch:
                    raise RuntimeError("Program changed during native camera reconciliation")
                revision = self._mirrored_revisions.get(program.source_id)
                if revision is None or self._mirrored_modes.get(program.source_id) != "Program":
                    raise RuntimeError("Native Program has not been acknowledged")
                envelope = {"protocol": SNAPSHOT_PROTOCOL, "token": self.token,
                            "request_id": uuid.uuid4().hex, "action": "snapshot"}
                response = await self._exchange(envelope, SNAPSHOT_PROTOCOL)
                if response.get("ok") is not True:
                    raise RuntimeError(str(response.get("error") or "renderer snapshot rejected"))
                if self.cameras.get_program_source() is not program or epoch != self._program_epoch:
                    raise RuntimeError("Program changed during native frame readback")
                camera = response.get("camera")
                frame = response.get("frame")
                if (not isinstance(camera, dict) or camera.get("camera_id") != program.source_id
                        or camera.get("mode") != "Program" or camera.get("revision") != revision
                        or not isinstance(frame, dict) or frame.get("camera_id") != program.source_id
                        or frame.get("camera_revision") != revision):
                    raise RuntimeError("Native frame identity or revision does not match canonical Program")
                self.last_snapshot = response
                self.last_error = None
                return response
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.last_error = str(exc)
                raise RuntimeError(self.last_error or "native snapshot unavailable") from exc

    def status(self)->dict:
        program = self.cameras.get_program_source()
        snapshot = self.last_snapshot
        current = bool(self._ws is not None and self._control_fault is None and program is not None
                       and program.transport == CameraTransport.VOXEL_3D
                       and self._registered_sources.get(program.source_id) is program
                       and self._mirrored_modes.get(program.source_id) == "Program"
                       and self._mirrored_poses.get(program.source_id) == self._pose(program)
                       and snapshot and isinstance(snapshot.get("camera"), dict)
                       and snapshot["camera"].get("camera_id") == program.source_id
                       and snapshot["camera"].get("revision") == self._mirrored_revisions.get(program.source_id))
        frame_proven=bool(current and snapshot.get("ok") and
                          snapshot.get("stage") == 3 and
                          snapshot.get("frame_path_proven") is True and
                          isinstance(snapshot.get("frame"),dict))
        return {"enabled":self.enabled,"connected":self._ws is not None,"url":self.url,
                "protocol":PROTOCOL,"stage":3 if frame_proven else (2 if current else 1),
                "frame_path_proven":frame_proven,
                "scene_queue_proven":bool(current and snapshot.get("ok")),
                "voxel_camera_count":sum(c.transport==CameraTransport.VOXEL_3D for c in self.cameras.list_sources()),
                "renderer_process_owned":bool(self._renderer_process and self._renderer_process.returncode is None),
                "renderer_binary":str(self._renderer_binary()),
                "renderer_log":str(self._log_path()),"renderer_restarts":len(self._restarts),
                "renderer_adapter":(snapshot or {}).get("frame",{}).get("adapter") if isinstance((snapshot or {}).get("frame"),dict) else None,
                "last_ack":self.last_ack,"last_snapshot":self.last_snapshot,"last_error":self.last_error,
                "camera_control_fault":self._control_fault,
                "camera_video":(dict(native_video.provider().public(), ready=True) if native_video.available()
                                else {"ready":False,"error":self.video_error})}
