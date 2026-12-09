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
import time
import uuid
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from modules import native_video
from modules.cameras import CameraManager, CameraPoseEvent, CameraSource, CameraSwitchEvent, CameraTransport

PROTOCOL = "pubcast.camera.control.v1"
SNAPSHOT_PROTOCOL = "pubcast.renderer.snapshot.v1"
STAGE_PROTOCOL = "pubcast.renderer.stage.v1"


class StageRefused(RuntimeError):
    """The renderer answered and said no: it still shows the room it showed, so nothing is in doubt."""


VIDEO_PROTOCOL = native_video.PROTOCOL


class RustCameraRuntime:
    def __init__(self, cameras:CameraManager, *, url:Optional[str]=None, token:Optional[str]=None, enabled:Optional[bool]=None):
        self.cameras=cameras
        self.url=url or os.getenv("PUBCAST_RUST_CAMERA_CONTROL_URL","ws://127.0.0.1:8765")
        self.enabled=(os.getenv("PUBCAST_ENABLE_RUST_CAMERA_CONTROL","0")=="1") if enabled is None else bool(enabled)
        self.token=token if token is not None else os.getenv("PUBCAST_CAMERA_CONTROL_TOKEN","")
        if self.enabled and not self.token:
            raise RuntimeError("PUBCAST_CAMERA_CONTROL_TOKEN is required when Rust camera control is enabled")
        self._ws=None; self._lock=asyncio.Lock(); self._sub=None; self._last_revision=0
        self._renderer_process=None
        self.recorder=None   # finalized before the renderer it reads from goes away
        # The 2.5D stage the host asked for (modules/rust_stage.py); sent again after a reconnect.
        self._stage = None
        self.stage_info:Optional[dict]=None
        self.stage_error:Optional[str]="the renderer's room has not been confirmed; set or clear the room before recording"
        self.stage_rules:dict={}   # stage id -> recording rule, for the recorder
        self._stage_lock = asyncio.Lock()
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

    async def start(self)->dict:
        if not self.enabled: return self.status()
        if self._ws is not None and self._sub is not None and self._control_fault is None:
            return self.status()
        self.stage_error = "the renderer's room has not been confirmed; set or clear the room before recording"
        if self._ws is not None or self._sub is not None:
            await self.stop()
        self._clear_mirror_state()
        self._control_fault = None
        self.last_ack = self.last_snapshot = self.last_error = None
        spawned_here = False
        import websockets
        try:
            try:
                self._ws=await websockets.connect(self.url, max_size=8*1024**2)
            except OSError:
                await self._start_local_renderer()
                spawned_here = True
                for _ in range(100):
                    try:
                        self._ws=await websockets.connect(self.url, max_size=8*1024**2)
                        break
                    except OSError:
                        if self._renderer_process and self._renderer_process.returncode is not None:
                            raise RuntimeError(f"packaged Rust renderer exited with code {self._renderer_process.returncode}")
                        await asyncio.sleep(0.05)
                if self._ws is None:
                    raise RuntimeError("packaged Rust renderer did not open its camera-control socket")
            ack = await self._request("hello")
            if not ack.get("ok"):
                raise RuntimeError(ack.get("error") or "camera hello rejected")
            if self._sub is None:
                self._sub = self.cameras.subscribe(self._on_camera_event)
            async with self._state_lock:
                await self._reconcile_cameras()
            await self._open_video()
            if self._stage is not None:
                try:
                    await self._send_stage("set", self._stage)
                    self.stage_error = None
                except Exception as exc:
                    self.stage_error = f"the room could not be restored: {exc}"
            elif spawned_here and self._renderer_process is not None and self._renderer_process.returncode is None:
                # This process starts without a stage. An already running renderer may still show a
                # private room from another host, and the protocol has no read-only room query. Keep
                # that attachment unconfirmed until an explicit set/clear, without changing its scene.
                self.stage_info = None
                self.stage_error = None
            return self.status()
        except BaseException as start_failure:
            # Connection retries belong to this lifetime too: a failed or cancelled
            # handshake must release a renderer we just launched before hello.
            try:
                await self.stop()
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

    async def stop(self)->None:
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
                    subscription, self._sub = self._sub, None
                    if subscription is not None:
                        self.cameras.unsubscribe(subscription)
                    pending = list(self._tasks)
                    for task in pending:
                        task.cancel()
                    if pending:
                        await asyncio.gather(*pending, return_exceptions=True)
                    self._tasks.clear()
                finally:
                    self._mirror_dirty = False; self._reconciler = None
                    ws, self._ws = self._ws, None
                    self._clear_mirror_state()
                    self.last_snapshot = None
                    try:
                        if ws is not None:
                            await asyncio.wait_for(ws.close(), timeout=3)
                    finally:
                        await self._stop_local_renderer()
            except BaseException as cleanup_failure:
                if recording_failure is not None:
                    raise recording_failure from cleanup_failure
                raise
        if recording_failure is not None:
            raise recording_failure

    async def _send_stage(self, action:str, stage:Optional[dict])->None:
        """One request on its own socket, so camera control is never disturbed."""
        import websockets
        request_id = uuid.uuid4().hex
        message = {"protocol":STAGE_PROTOCOL,"token":self.token,"request_id":request_id,"action":action}
        if stage is not None:
            message["stage"] = stage
        try:
            async with websockets.connect(self.url) as ws:
                await asyncio.wait_for(ws.send(json.dumps(message,separators=(",",":"))), timeout=5)
                reply = json.loads(await asyncio.wait_for(ws.recv(), timeout=20))
        except (OSError, asyncio.TimeoutError, websockets.WebSocketException, ValueError) as exc:
            raise RuntimeError(f"the renderer did not answer the room request: {type(exc).__name__}") from exc
        if reply.get("protocol") != STAGE_PROTOCOL:
            raise StageRefused("this renderer is an older build without rooms; rebuild it")
        if reply.get("request_id") != request_id:
            raise RuntimeError("the renderer's answer was for another room request")
        if reply.get("ok") is not True:
            raise StageRefused(reply.get("error") or "the renderer refused the room")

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
            pending = f"the change to {info.get('room') or stage.get('id')} was not confirmed"
            # A raw camera take must not start on the old room's permission while the renderer may already
            # show the new room. Serialize changes so one acknowledgement cannot clear another's doubt.
            self.stage_error = pending + " (waiting for the renderer)"
            try:
                await self._send_stage("set", stage)
            except StageRefused:
                self.stage_error = previous_doubt  # a definite no preserves the previous certainty, or doubt
                raise
            except Exception as exc:
                self.stage_error = f"{pending} ({exc})"
                raise
            self._stage, self.stage_info, self.stage_error = stage, info, None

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

    def _renderer_binary(self)->Path:
        configured=os.getenv("PUBCAST_RENDERER_BINARY","").strip()
        if configured: return Path(configured).expanduser()
        root=Path(__file__).resolve().parents[1]
        return root / "bin" / ("ws_renderer.exe" if os.name=="nt" else "ws_renderer")

    async def _start_local_renderer(self)->None:
        parsed=urlparse(self.url)
        if parsed.scheme not in {"ws","wss"} or parsed.hostname not in {"127.0.0.1","localhost","::1"}:
            raise RuntimeError(f"Rust camera service unavailable at non-local URL {self.url}")
        if str(os.getenv("PUBCAST_AUTO_START_RUST_RENDERER","1")).strip().lower() not in {"1","true","yes","on"}:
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
        self._renderer_process=await asyncio.create_subprocess_exec(
            str(binary),cwd=str(binary.parent.parent),env=env,
            stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL,
        )

    async def _stop_local_renderer(self)->None:
        process=self._renderer_process
        self._renderer_process=None
        if process is None or process.returncode is not None:return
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
                "last_ack":self.last_ack,"last_snapshot":self.last_snapshot,"last_error":self.last_error,
                "camera_control_fault":self._control_fault,
                "camera_video":(dict(native_video.provider().public(), ready=True) if native_video.available()
                                else {"ready":False,"error":self.video_error})}
