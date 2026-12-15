#!/usr/bin/env python3
# PubCast AI — mocap_integration.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""
MOTION CAPTURE INTEGRATION FOR PUBCAST AI v7.0
===============================================
Real-time motion capture data streaming and avatar animation

Supports:
- Live mocap streaming (UDP/WebSocket)
- Multiple rig formats
- Avatar skeleton mapping
- Studio Control integration (mocap-triggered recording)
- Rust engine coordination via Pete Enhanced

Data Format (from frame-example.json):
{
  "ts": 1700000000000,          # Timestamp (ms)
  "rigId": "rig-01",            # Rig identifier
  "joints": {
    "hips": {"x": 0, "y": 0, "z": 0},
    "spine": {"x": 0, "y": 0.2, "z": 0},
    "left_knee": {"x": 0.15, "y": -0.4, "z": 0},
    ...
  }
}

Usage:
    from modules.mocap_integration import MocapStreamManager
    
    mocap = MocapStreamManager(hub, pete_enhanced)
    await mocap.start_stream("udp://localhost:9001")
    
    # Stream will automatically:
    # - Apply joint data to avatars
    # - Trigger Studio Control recording
    # - Send to Rust engine for rendering
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Any, TYPE_CHECKING
from dataclasses import dataclass, field
from enum import Enum
import socket

from runtime.spine.performers.mocap_diagnostics import diagnose_mocap_skeleton_boundary

if TYPE_CHECKING:
    from modules.hub import Hub
    from pete_enhanced import PeteEnhanced

logger = logging.getLogger("pubcast.mocap")


# ─────────────────────────────────────────────
# ENUMS AND DATA CLASSES
# ─────────────────────────────────────────────

class MocapStreamStatus(Enum):
    """Motion capture stream status"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    STREAMING = "streaming"
    ERROR = "error"


class MocapQuality(Enum):
    """Motion capture quality levels"""
    LOW = "low"           # 30 fps, basic joints
    MEDIUM = "medium"     # 60 fps, full skeleton
    HIGH = "high"         # 120 fps, full skeleton + fingers
    ULTRA = "ultra"       # 240 fps, full body + facial


@dataclass
class Joint:
    """3D joint position"""
    x: float
    y: float
    z: float
    
    # Optional rotation (quaternion)
    qx: Optional[float] = None
    qy: Optional[float] = None
    qz: Optional[float] = None
    qw: Optional[float] = None
    
    # Confidence (0.0 - 1.0)
    confidence: float = 1.0
    
    def to_dict(self) -> Dict[str, float]:
        """Convert to dictionary"""
        d = {"x": self.x, "y": self.y, "z": self.z}
        if self.qx is not None:
            d.update({"qx": self.qx, "qy": self.qy, "qz": self.qz, "qw": self.qw})
        if self.confidence < 1.0:
            d["confidence"] = self.confidence
        return d


@dataclass
class MocapFrame:
    """Complete motion capture frame"""
    timestamp: int  # Milliseconds since epoch
    rig_id: str
    joints: Dict[str, Joint]
    
    # Frame metadata
    frame_number: Optional[int] = None
    fps: Optional[float] = None
    quality: MocapQuality = MocapQuality.MEDIUM
    
    # Additional tracking
    hands: Optional[Dict[str, Any]] = None
    face: Optional[Dict[str, Any]] = None
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MocapFrame':
        """Parse from JSON dict"""
        joints = {}
        for joint_name, joint_data in data.get("joints", {}).items():
            joints[joint_name] = Joint(**joint_data)
        
        return cls(
            timestamp=data.get("ts", int(time.time() * 1000)),
            rig_id=data.get("rigId", "unknown"),
            joints=joints,
            frame_number=data.get("frameNumber"),
            fps=data.get("fps"),
            quality=MocapQuality(data.get("quality", "medium")),
            hands=data.get("hands"),
            face=data.get("face")
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "ts": self.timestamp,
            "rigId": self.rig_id,
            "joints": {name: joint.to_dict() for name, joint in self.joints.items()},
            "frameNumber": self.frame_number,
            "fps": self.fps,
            "quality": self.quality.value,
            **({"hands": self.hands} if self.hands is not None else {}),
            **({"face": self.face} if self.face is not None else {}),
        }


@dataclass
class MocapStreamMetrics:
    """Mocap stream performance metrics"""
    frames_received: int = 0
    frames_dropped: int = 0
    avg_fps: float = 0.0
    avg_latency_ms: float = 0.0
    last_frame_time: float = 0.0
    
    # Quality
    avg_joint_confidence: float = 1.0
    tracking_quality: MocapQuality = MocapQuality.MEDIUM


# ─────────────────────────────────────────────
# SKELETON MAPPINGS
# ─────────────────────────────────────────────

# Standard skeleton joint names
STANDARD_SKELETON = [
    # Core
    "hips", "spine", "chest", "neck", "head",
    # Left arm
    "left_shoulder", "left_elbow", "left_wrist", "left_hand",
    # Right arm
    "right_shoulder", "right_elbow", "right_wrist", "right_hand",
    # Left leg
    "left_hip", "left_knee", "left_ankle", "left_foot",
    # Right leg
    "right_hip", "right_knee", "right_ankle", "right_foot"
]

# Avatar mapping (maps mocap joints to avatar bones)
AVATAR_SKELETON_MAPPING = {
    # Mocap joint name → Avatar bone name
    "hips": "root",
    "spine": "spine1",
    "chest": "spine2",
    "neck": "neck",
    "head": "head",
    "left_shoulder": "l_shoulder",
    "left_elbow": "l_elbow",
    "left_wrist": "l_wrist",
    "right_shoulder": "r_shoulder",
    "right_elbow": "r_elbow",
    "right_wrist": "r_wrist",
    "left_knee": "l_knee",
    "right_knee": "r_knee",
    # Add more mappings as needed
}


# ─────────────────────────────────────────────
# MOCAP STREAM RECEIVERS
# ─────────────────────────────────────────────

class UDPMocapReceiver(asyncio.DatagramProtocol):
    """Receive local UDP frames on both asyncio and uvloop."""

    def __init__(self, host: str = "127.0.0.1", port: int = 9001):
        self.host = host
        self.port = port
        self.transport: Optional[asyncio.DatagramTransport] = None
        self._packets: asyncio.Queue[Optional[bytes]] = asyncio.Queue(maxsize=64)
        self._closed: Optional[asyncio.Future] = None

    async def open(self) -> None:
        loop = asyncio.get_running_loop()
        self._closed = loop.create_future()
        self.transport, _ = await loop.create_datagram_endpoint(
            lambda: self, local_addr=(self.host, self.port), family=socket.AF_INET,
        )
        logger.info("UDP mocap receiver listening on %s", self.transport.get_extra_info("sockname"))

    def datagram_received(self, data: bytes, addr) -> None:
        if not self._packets.full():
            self._packets.put_nowait(data)

    def connection_lost(self, exc: Optional[Exception]) -> None:
        if self._packets.full():
            self._packets.get_nowait()
        self._packets.put_nowait(None)
        if self._closed is not None and not self._closed.done():
            self._closed.set_result(None)

    async def start(self, frame_callback):
        if self.transport is None:
            await self.open()
        while True:
            data = await self._packets.get()
            if data is None:
                return
            try:
                frame = MocapFrame.from_dict(json.loads(data))
            except (ValueError, TypeError, AttributeError) as exc:
                logger.warning("Invalid UDP mocap frame: %s", exc)
                continue
            await frame_callback(frame)

    async def stop(self) -> None:
        transport, self.transport = self.transport, None
        if transport is not None:
            transport.close()
            if self._closed is not None:
                await asyncio.shield(self._closed)


class WebSocketMocapReceiver:
    """
    Receives mocap frames via WebSocket
    
    Perfect for streaming from web-based mocap systems or remote sources
    """
    
    def __init__(self, url: str):
        self.url = url
        self.websocket = None
        self._running = False
    
    async def open(self) -> None:
        import websockets

        self.websocket = await websockets.connect(self.url, open_timeout=5)
        logger.info("WebSocket mocap connected")

    async def start(self, frame_callback):
        from websockets.exceptions import ConnectionClosedOK

        if self.websocket is None:
            await self.open()
        self._running = True
        while self._running:
            try:
                data = await self.websocket.recv()
            except ConnectionClosedOK:
                break
            try:
                frame = MocapFrame.from_dict(json.loads(data))
                await frame_callback(frame)
            except (ValueError, TypeError, AttributeError) as exc:
                logger.warning("Invalid WebSocket mocap frame: %s", exc)

    async def stop(self):
        self._running = False
        websocket, self.websocket = self.websocket, None
        if websocket:
            await websocket.close()
        logger.info("WebSocket mocap receiver stopped")


class MocapStreamManager:
    """
    Manages motion capture streaming for PubCast AI
    
    Responsibilities:
    - Receive mocap frames from various sources
    - Apply joint data to avatars
    - Integrate with Studio Control (trigger recording on movement)
    - Send frames to Pete/Rust engine for rendering
    - Track stream quality and performance
    
    Integration Points:
    - Hub: Broadcast frames to WebSocket clients
    - Pete Enhanced: Send to Rust engine for rendering
    - Studio Control: Auto-trigger recording when mocap starts
    - Avatar System: Map joints to avatar skeleton
    """
    
    def __init__(
        self,
        hub: 'Hub',
        pete: Optional['PeteEnhanced'] = None,
        config: Optional[Dict[str, Any]] = None,
        *,
        avatar_frame_sink: Optional[Callable[[str, Dict[str, Any], MocapFrame], Any]] = None,
        recording_start_callback: Optional[Callable[[Optional[MocapFrame]], Any]] = None,
        render_frame_sink: Optional[Callable[[Dict[str, Any]], Any]] = None,
    ):
        self.hub = hub
        self.pete = pete
        self.config = config or {}
        self.avatar_frame_sink = avatar_frame_sink
        self.recording_start_callback = recording_start_callback
        self.render_frame_sink = render_frame_sink
        
        # Stream state
        self.status = MocapStreamStatus.DISCONNECTED
        self.receiver: Optional[Any] = None
        self.current_rig_id: Optional[str] = None
        
        # Frame buffer
        self._frame_buffer: List[MocapFrame] = []
        self._max_buffer_size = self.config.get("max_buffer_size", 60)  # 1 second at 60fps
        
        # Metrics
        self.metrics = MocapStreamMetrics()
        
        # Avatar mapping
        self._active_avatar_id: Optional[str] = None
        self._skeleton_mapping = AVATAR_SKELETON_MAPPING.copy()
        
        # Recording integration is active only when a real hook is bound.
        requested_auto_record = bool(self.config.get("auto_start_recording", True))
        self._auto_start_recording = requested_auto_record and self.recording_start_callback is not None
        self._recording_started = False
        self._receive_task: Optional[asyncio.Task] = None
        
        logger.info("🎭 Mocap Stream Manager initialized")
    
    # ─────────────────────────────────────────────
    # STREAM CONTROL
    # ─────────────────────────────────────────────
    
    async def start_stream(self, source_url: str) -> bool:
        """
        Start receiving mocap stream
        
        Supported URLs:
        - udp://localhost:9001
        - ws://localhost:8080/mocap
        - wss://remote-server.com/mocap
        """
        if self.receiver is not None:
            logger.warning("Mocap receiver already active")
            return False

        self.status = MocapStreamStatus.CONNECTING
        self.current_rig_id = None
        self.metrics.last_frame_time = 0
        self._frame_buffer.clear()
        self._recording_started = False
        receiver = None
        try:
            if source_url.startswith("udp://"):
                host, separator, port = source_url.removeprefix("udp://").partition(":")
                receiver = UDPMocapReceiver(host, int(port) if separator else 9001)
            elif source_url.startswith(("ws://", "wss://")):
                receiver = WebSocketMocapReceiver(source_url)
            else:
                raise ValueError("Unsupported MoCap source URL")
            self.receiver = receiver
            await receiver.open()
            if self.receiver is not receiver:
                await receiver.stop()
                return False
            self.status = MocapStreamStatus.CONNECTED
            self._receive_task = asyncio.create_task(self._receive_frames(receiver))
            return True
        except asyncio.CancelledError:
            if self.receiver is receiver:
                self.receiver = None
                self.status = MocapStreamStatus.DISCONNECTED
            if receiver is not None:
                await receiver.stop()
            raise
        except Exception as exc:
            if self.receiver is receiver:
                self.receiver = None
                self.status = MocapStreamStatus.ERROR
            if receiver is not None:
                await receiver.stop()
            logger.warning("Failed to start mocap receiver: %s", exc)
            return False

    async def _receive_frames(self, receiver) -> None:
        closing_status = MocapStreamStatus.DISCONNECTED
        try:
            await receiver.start(self._on_frame_received)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            closing_status = MocapStreamStatus.ERROR
            logger.warning("Mocap receiver ended with an error: %s", exc)
        finally:
            try:
                await receiver.stop()
            finally:
                if self.receiver is receiver:
                    self.receiver = None
                    self._receive_task = None
                    self.status = closing_status
                    self.current_rig_id = None
                    self.metrics.last_frame_time = 0
                    self._frame_buffer.clear()
                    self._recording_started = False

    async def stop_stream(self) -> None:
        """Stop MoCap and reap the receiver before returning."""
        receiver, self.receiver = self.receiver, None
        task, self._receive_task = self._receive_task, None
        self.status = MocapStreamStatus.DISCONNECTED
        self.current_rig_id = None
        self.metrics.last_frame_time = 0
        self._frame_buffer.clear()
        self._recording_started = False
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        if receiver is not None:
            await receiver.stop()

    async def _on_frame_received(self, frame: MocapFrame) -> None:
        """
        Handle received mocap frame
        
        This is called for every frame received from the stream.
        """
        if self.status is MocapStreamStatus.CONNECTED and (frame.joints or frame.face or frame.hands):
            self.status = MocapStreamStatus.STREAMING

        # Update metrics
        self.metrics.frames_received += 1
        current_time = time.time()
        
        if self.metrics.last_frame_time > 0:
            frame_delta = current_time - self.metrics.last_frame_time
            if frame_delta > 0:
                instant_fps = 1.0 / frame_delta
                # Exponential moving average
                self.metrics.avg_fps = (self.metrics.avg_fps * 0.9) + (instant_fps * 0.1)
        
        self.metrics.last_frame_time = current_time
        
        # Calculate latency
        latency_ms = (current_time * 1000) - frame.timestamp
        self.metrics.avg_latency_ms = (self.metrics.avg_latency_ms * 0.9) + (latency_ms * 0.1)
        
        # Update current rig
        self.current_rig_id = frame.rig_id
        
        # Add to buffer
        self._frame_buffer.append(frame)
        if len(self._frame_buffer) > self._max_buffer_size:
            self._frame_buffer.pop(0)
        
        # Auto-start recording on first movement
        if self._auto_start_recording and not self._recording_started:
            await self._trigger_recording_start(frame)
        
        # Apply to avatar
        if self._active_avatar_id:
            await self._apply_frame_to_avatar(frame, self._active_avatar_id)
        
        # Send to Rust engine via Pete
        if self.pete:
            await self._send_frame_to_rust_engine(frame)
        
        # Broadcast to WebSocket clients
        await self._broadcast_frame(frame)
    
    async def _trigger_recording_start(self, frame: Optional[MocapFrame] = None) -> bool:
        """Invoke the bound recording hook; never report success without one."""
        if self.recording_start_callback is None:
            return False
        try:
            result = self.recording_start_callback(frame)
            if asyncio.iscoroutine(result):
                await result
            self._recording_started = True
            logger.info("🎭 Mocap movement triggered the bound recording hook")
            return True
        except Exception:
            logger.exception("Mocap recording hook failed")
            return False

    async def _apply_frame_to_avatar(self, frame: MocapFrame, avatar_id: str) -> None:
        """
        Apply mocap frame to avatar skeleton
        
        Maps mocap joints to avatar bones using skeleton mapping
        """
        # Map joints to avatar bones
        avatar_bones = {}
        for mocap_joint, avatar_bone in self._skeleton_mapping.items():
            if mocap_joint in frame.joints:
                joint = frame.joints[mocap_joint]
                avatar_bones[avatar_bone] = {
                    "position": [joint.x, joint.y, joint.z],
                    "rotation": [joint.qx, joint.qy, joint.qz, joint.qw] if joint.qx is not None else None
                }
        
        if self.avatar_frame_sink is None:
            logger.debug("No avatar mocap sink is bound; frame retained/broadcast only")
            return
        result = self.avatar_frame_sink(avatar_id, avatar_bones, frame)
        if asyncio.iscoroutine(result):
            await result
        logger.debug(f"Applied frame to avatar {avatar_id}: {len(avatar_bones)} bones")
    
    async def _send_frame_to_rust_engine(self, frame: MocapFrame) -> None:
        """Send mocap frame to Rust engine via Pete"""
        if not self.pete:
            return
        
        if self.render_frame_sink is None:
            logger.debug("Pete is present but no verified mocap render sink is bound")
            return
        result = self.render_frame_sink(frame.to_dict())
        if asyncio.iscoroutine(result):
            await result
        logger.debug(f"Sent frame to configured render sink: {frame.frame_number}")
    
    async def _broadcast_frame(self, frame: MocapFrame) -> None:
        """Broadcast frame to WebSocket clients"""
        if not self.hub:
            return
        
        # Broadcast to all connected clients
        message = {
            "type": "mocap_frame",
            "frame": frame.to_dict(),
            "metrics": {
                "fps": round(self.metrics.avg_fps, 1),
                "latency_ms": round(self.metrics.avg_latency_ms, 1)
            }
        }
        
        await self.hub.broadcast_system_event(message)
    
    # ─────────────────────────────────────────────
    # AVATAR CONTROL
    # ─────────────────────────────────────────────
    
    def set_active_avatar(self, avatar_id: str) -> None:
        """Set which avatar receives mocap data"""
        self._active_avatar_id = avatar_id
        logger.info(f"🎭 Active mocap avatar: {avatar_id}")
    
    def update_skeleton_mapping(self, mapping: Dict[str, str]) -> None:
        """Update mocap joint → avatar bone mapping"""
        self._skeleton_mapping.update(mapping)
        logger.info(f"🎭 Skeleton mapping updated: {len(mapping)} joints")
    
    # ─────────────────────────────────────────────
    # STATUS AND METRICS
    # ─────────────────────────────────────────────
    
    def get_status(self) -> Dict[str, Any]:
        """Get complete mocap status"""
        frame = self.get_latest_frame() if self.status is MocapStreamStatus.STREAMING else None
        joint_coverage = None
        if frame is not None:
            report = diagnose_mocap_skeleton_boundary(None, frame.joints, self._skeleton_mapping)
            joint_coverage = {
                "mapped": len(report["mapped"]),
                "unmapped": len(report["unmapped_incoming"]),
            }
        return {
            "status": self.status.value,
            "joint_coverage": joint_coverage,
            "rig_id": self.current_rig_id,
            "active_avatar": self._active_avatar_id,
            "recording_started": self._recording_started,
            "capabilities": {
                "hub_broadcast": bool(self.hub),
                "avatar_sink": self.avatar_frame_sink is not None,
                "recording_hook": self.recording_start_callback is not None,
                "render_sink": self.render_frame_sink is not None,
            },
            "metrics": {
                "frames_received": self.metrics.frames_received,
                "frames_dropped": self.metrics.frames_dropped,
                "avg_fps": round(self.metrics.avg_fps, 1),
                "avg_latency_ms": round(self.metrics.avg_latency_ms, 1),
                "buffer_size": len(self._frame_buffer)
            }
        }
    
    def get_latest_frame(self) -> Optional[MocapFrame]:
        """Get most recent frame from buffer"""
        return self._frame_buffer[-1] if self._frame_buffer else None
    
    def get_frame_buffer(self, max_frames: int = 60) -> List[MocapFrame]:
        """Get recent frames from buffer"""
        return self._frame_buffer[-max_frames:]
