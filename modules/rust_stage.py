"""Put the native renderer in one of the painted studio rooms (the 2.5D stage).

Every placement decision is made here with the World Walker's own data and
rules, so there is one source of truth: static/world/world.json (floor,
furniture cut-outs, each picture's size rule), the avatar library's real
heights, and the signed-in person's saved size adjustments and spot. The Rust
renderer only draws what it is told.

Nothing here edits a picture, a boundary or a saved record.

Recording: the dressing room is never recorded; the green room needs the host's
permission for that take. Each stage sent to the renderer carries its own id,
the renderer stamps it on every frame, and the recorder blackens any frame whose
stage it may not record (or does not know).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import tempfile
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import native_video, native_voxel_stage
from . import pubcast_world_placement as placement
from .avatar_imports import AvatarImportStore, bundled_path
from .studio_progress import StudioProgressStore

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AVATAR = "walking-girl"
# The first camera shows the whole room, the second follows the first performer.
DEFAULT_SHOTS = {"rust_cam_1": "wide", "rust_cam_2": "medium"}
SHOTS = ("wide", "medium", "close")
MAX_PERFORMERS = 16
ALLOWED, WITH_PERMISSION, NEVER = "allowed", "with_permission", "never"
# Her rules hold even if the privacy table is missing or edited to be looser.
_FLOOR_RULES = {"dressing_room": NEVER, "green_room": WITH_PERMISSION}
# The privacy table's room names differ from the world's.
_PRIVACY_ALIASES = {"dressing_room": "dressing", "green_room": "green", "greenroom": "green"}
_STRICTNESS = {WITH_PERMISSION: 1, NEVER: 2}


class StageError(ValueError):
    """A request that cannot be carried out; the message says why."""


def recording_rule(recording: Any, room: dict) -> str:
    """The strictest recording rule that applies to this room under any of its names."""
    names = {room["id"], room.get("live_id") or room["id"]}
    names |= {_PRIVACY_ALIASES[n] for n in tuple(names) if n in _PRIVACY_ALIASES}
    rules = [_FLOOR_RULES.get(room["id"], ALLOWED)]
    if recording is not None:
        rules += [str(recording.room_policy(n).get("recording") or ALLOWED) for n in names]
    return max(rules, key=lambda rule: _STRICTNESS.get(rule, 0))


# ── The World Walker's rules (static/world_walk.html) ───────────────────────

def sizing_of(view: dict, tune: Optional[dict]) -> dict:
    """The picture's size rule with the person's own adjustments (walker: sizingOf)."""
    tune = tune or {}
    camera, scale = view.get("camera"), view.get("scale")
    if tune.get("fromCans") and tune.get("canScale"):
        camera, scale = None, tune["canScale"]
    elif tune.get("camera") and view.get("camera"):
        camera, scale = tune["camera"], []
    elif tune.get("scale") and not view.get("camera"):
        scale = tune["scale"]
    multiplier = tune.get("mult") or 1
    if multiplier != 1:
        if camera:
            camera = {"horizon_y": camera["horizon_y"], "eye_in": camera["eye_in"] / multiplier}
        else:
            scale = [{"y": s["y"], "ppi": s["ppi"] * multiplier} for s in (scale or [])]
    return {"camera": camera, "scale": scale or []}


def on_floor(view: dict, point) -> bool:
    return placement.floor_contains([z["points"] for z in view.get("zones", [])], point)


def blocked(view: dict, point) -> bool:
    solids = [o["footprint"] for o in view.get("occluders", []) if o.get("footprint")]
    solids += [b["footprint"] for b in view.get("blockers", [])]
    return any(placement.point_in_polygon(point, poly) for poly in solids)


def default_start(view: dict) -> Optional[List[float]]:
    """Open main-level floor low in the picture, nearest the middle (walker: defaultStart)."""
    zones = view.get("zones") or []
    if not zones:
        return None
    ys = [p[1] for z in zones for p in z["points"]]
    top, bottom = min(ys), max(ys)
    aim = top + 0.78 * (bottom - top)

    def main_level(point):
        zone = placement.zone_at(zones, point)
        return bool(zone) and zone.get("kind") == "floor" and zone.get("z_in") == 0

    for ok in (main_level, lambda point: placement.zone_at(zones, point) is not None):
        offset = 0.0
        while offset <= bottom - top:
            for row in ([aim] if offset == 0 else [aim - offset, aim + offset]):
                xs = [x for x in range(0, int(view["w"]) + 1, 6)
                      if on_floor(view, (x, row)) and ok((x, row)) and not blocked(view, (x, row))]
                if xs:
                    return [float(min(xs, key=lambda x: abs(x - view["w"] / 2))), float(row)]
            offset += 6
    return None


def footprint_front_y(footprint, x: float) -> Optional[float]:
    xs = [p[0] for p in footprint]
    x = min(max(x, min(xs)), max(xs))
    best = None
    for i, (x1, y1) in enumerate(footprint):
        x2, y2 = footprint[(i + 1) % len(footprint)]
        if x1 == x2:
            if x == x1:
                best = max(y1, y2) if best is None else max(best, y1, y2)
        elif min(x1, x2) <= x <= max(x1, x2):
            y = y1 + (x - x1) / (x2 - x1) * (y2 - y1)
            best = y if best is None else max(best, y)
    return best


def occluder_in_front(occluder: dict, feet_x: float, feet_y: float) -> bool:
    if occluder.get("always") is True:
        return True
    base = None
    if occluder.get("footprint"):
        base = footprint_front_y(occluder["footprint"], feet_x)
    if base is None:
        base = occluder.get("base_y")
    return base is not None and feet_y < base


def pixels_per_inch(view: dict, sizing: dict, point) -> Optional[float]:
    zone = placement.zone_at(view.get("zones", []), point)
    altitude = placement.altitude_at(zone, point) if zone else None
    return placement.ppi_for(sizing, point[1], altitude, zone)


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class StageDirector:
    def __init__(self, runtime: Any, data_dir: Path, *, recording: Any = None, recorder: Any = None,
                 root: Path = ROOT):
        self.runtime = runtime
        self.data_dir = Path(data_dir)
        self.recording = recording
        self.recorder = recorder
        self.root = Path(root)
        self.avatars = AvatarImportStore(self.data_dir)
        self.progress = StudioProgressStore(self.data_dir)

    # ── reading ────────────────────────────────────────────────────────────
    def world(self) -> dict:
        return json.loads((self.root / "static" / "world" / "world.json").read_text(encoding="utf-8"))

    def rooms(self) -> List[dict]:
        """The pictures a performer can stand in."""
        out = []
        for room in self.world()["rooms"]:
            for view in room.get("views", []):
                if view.get("zones"):
                    out.append({"room": room["id"], "view": view["id"], "name": room.get("name") or room["id"],
                                "recording": recording_rule(self.recording, room),
                                "sized": bool(view.get("camera") or view.get("scale"))})
        return out

    def status(self) -> dict:
        info = self.runtime.stage_info
        return {"stage": dict(info) if info else None, "error": self.runtime.stage_error}

    def _plate(self, view: dict) -> Path:
        """The room picture as a PNG for the renderer; her file is only read."""
        from PIL import Image, ImageOps

        source = (self.root / view["image"].lstrip("/")).resolve()
        if self.root.resolve() not in source.parents or not source.is_file():
            raise StageError(f"room picture {view['image']} is missing")
        stat = source.stat()
        key = hashlib.sha256(f"{source}|{stat.st_mtime_ns}|{stat.st_size}".encode()).hexdigest()[:24]
        folder = self.data_dir / "native_stage"
        cached = folder / f"{key}.png"
        if cached.is_file():
            return cached.resolve()
        with Image.open(source) as image:
            picture = ImageOps.exif_transpose(image).convert("RGB")
        if picture.size != (view["w"], view["h"]):
            raise StageError(f"{view['image']} is {picture.size[0]}x{picture.size[1]} but its floor was traced "
                             f"on {view['w']}x{view['h']}")
        folder.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=folder, suffix=".tmp")
        try:
            with os.fdopen(handle, "wb") as out:
                picture.save(out, "PNG")
            os.replace(temporary, cached)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return cached.resolve()

    def _avatar(self, avatar_id: str):
        entry = self.avatars.get(avatar_id) if isinstance(avatar_id, str) else None
        if entry is None:
            raise StageError(f"no avatar called {avatar_id!r} in the avatar library")
        path = bundled_path(avatar_id) or self.avatars.path_for(avatar_id)
        if not Path(path).is_file():
            raise StageError(f"the file for avatar {avatar_id!r} is missing")
        return entry, Path(path).resolve()

    # ── building ───────────────────────────────────────────────────────────
    def build(self, request: Any, owner: str = "local"):
        """Turn a request into (renderer stage, plain-language summary)."""
        if not isinstance(request, dict):
            raise StageError("send a JSON object naming a room")
        world = self.world()
        room = next((r for r in world["rooms"] if r["id"] == request.get("room")), None)
        if room is None:
            raise StageError(f"no room called {request.get('room')!r}")
        views = [v for v in room.get("views", []) if v.get("zones")]
        wanted = request.get("view")
        view = next((v for v in views if wanted in (None, v["id"])), None)
        if view is None:
            raise StageError(f"{room['id']} has no picture {wanted!r} with a floor to stand on")

        key = f"{room['id']}/{view['id']}"
        if request.get("voxel_asset") is not None:
            if request.get("performers") or request.get("shots"):
                raise StageError("Painted room performers and shots belong to the painted room stage")
            try:
                geometry, asset = native_voxel_stage.load_set(self.data_dir, request["voxel_asset"])
            except (KeyError, ValueError, OSError, OverflowError) as exc:
                raise StageError(f"Cannot load the selected voxel set: {exc}") from exc
            if asset["revision"] != request.get("voxel_revision"):
                raise StageError("The saved voxel revision changed. Refresh the list and select it again")
            stage_id = f"{key}/{uuid.uuid4().hex[:8]}"
            homes = {camera.source_id: list(camera.position) for camera in self.runtime.cameras.list_sources()
                     if native_video.is_native(camera.transport, camera.endpoint)}
            stage = {"id": stage_id, "voxel": geometry, "performers": [], "homes": homes}
            info = {"id": stage_id, "room": room["id"], "view": view["id"], "performers": [],
                    "recording": recording_rule(self.recording, room), "voxel": asset}
            return stage, info

        record = self.progress.get(owner) or {}
        saved = record.get("progress") or {}
        tune = (saved.get("tune") or {}).get(key)
        sizing = sizing_of(view, tune)

        asked = request.get("performers") or [{}]
        if not isinstance(asked, list) or len(asked) > MAX_PERFORMERS:
            raise StageError(f"performers must be a list of at most {MAX_PERFORMERS}")
        performers, summary, used = [], [], set()
        for index, item in enumerate(asked):
            if not isinstance(item, dict):
                raise StageError("each performer must be an object")
            avatar_id = item.get("avatar") or DEFAULT_AVATAR
            entry, model = self._avatar(avatar_id)
            performer_id = item.get("id") or avatar_id
            if not isinstance(performer_id, str) or len(performer_id) > 80 or performer_id in used:
                raise StageError("each performer needs its own short id")
            used.add(performer_id)

            pos, spot_from = item.get("pos"), "request"
            if pos is None:
                if index:
                    raise StageError(f"give {performer_id} a spot (pos): only the first performer has a default")
                same_picture = saved.get("room") == room["id"] and saved.get("view") == view["id"]
                pos, spot_from = (saved.get("pos") if same_picture else None), "your saved spot"
                if pos is None or not on_floor(view, pos) or blocked(view, pos):
                    pos, spot_from = default_start(view), "the picture's starting spot"
            if not (isinstance(pos, (list, tuple)) and len(pos) == 2 and all(_number(v) for v in pos)):
                raise StageError("pos must be two numbers: a point on the picture")
            pos = [float(pos[0]), float(pos[1])]
            # Refused, never moved: the traced boundary decides.
            if not on_floor(view, pos):
                raise StageError(f"{pos} is not on the floor of {key}")
            if blocked(view, pos):
                raise StageError(f"{pos} is inside a piece of furniture in {key}")
            ppi = pixels_per_inch(view, sizing, pos)
            if ppi is None:
                raise StageError(f"{key} has no size for a figure standing at {pos}")
            height_in = float(entry["canonical_height_in"])
            facing = item.get("facing_deg", 0)
            clip = item.get("clip") or "Idle"
            if not _number(facing) or not isinstance(clip, str):
                raise StageError("facing_deg must be a number and clip must be an animation name")
            performers.append({
                "avatar_id": performer_id, "model": str(model), "x": pos[0], "y": pos[1],
                "height_px": height_in * ppi, "facing_deg": float(facing), "clip": clip,
                "occluders": [o["points"] for o in view.get("occluders", []) if occluder_in_front(o, *pos)],
            })
            summary.append({"id": performer_id, "avatar": avatar_id, "pos": pos, "spot_from": spot_from,
                            "height_in": height_in, "height_px": round(height_in * ppi, 2),
                            "clip": clip, "facing_deg": float(facing)})

        shots = request.get("shots", DEFAULT_SHOTS)
        if not isinstance(shots, dict) or any(s not in SHOTS for s in shots.values()):
            raise StageError("shots maps a camera id to wide, medium or close")
        homes = {c.source_id: [float(v) for v in c.position] for c in self.runtime.cameras.list_sources()
                 if str(c.endpoint).startswith("rust://")}
        stage_id = f"{key}/{uuid.uuid4().hex[:8]}"
        stage = {"id": stage_id, "plate": str(self._plate(view)), "performers": performers,
                 "shots": shots, "homes": homes}
        info = {"id": stage_id, "room": room["id"], "view": view["id"], "performers": summary, "shots": shots,
                "recording": recording_rule(self.recording, room), "size_adjusted": bool(tune)}
        return stage, info

    # ── acting ─────────────────────────────────────────────────────────────
    async def verify_selected_voxel(self) -> Optional[dict]:
        info = self.runtime.stage_info
        if not info or not info.get("voxel"):
            return None
        asset = info["voxel"]
        try:
            _, current = await asyncio.to_thread(native_voxel_stage.load_set, self.data_dir, asset["asset_id"])
        except (OSError, ValueError, OverflowError) as exc:
            raise RuntimeError(f"The selected voxel set is unavailable for Roll: {exc}") from exc
        if current["revision"] != asset["revision"] or self.runtime.stage_info is not info:
            raise RuntimeError("The saved voxel revision changed. Refresh the list and load it again before Roll")
        proof = await self.runtime.verify_voxel_stage()
        if not proof or proof["stage_id"] != info["id"] or proof["revision"] != asset["revision"]:
            raise RuntimeError("The selected voxel stage changed during verification")
        return proof

    async def set(self, request: Any, owner: str = "local") -> dict:
        stage, info = self.build(request, owner)
        self._check_voxel_take_change(incoming=bool(info.get("voxel")))
        if self.recorder is not None and not self.recorder.allows(info["recording"]):
            raise StageError(f"stop the recording first: {info['room']} may not be recorded by this take")
        take = self._rust_take_refusing(info["recording"])
        if take is not None:
            raise StageError(f"stop the recording first: {info['room']} may not be recorded by take {take}")
        await self.runtime.set_stage(stage, info)
        return self.status()

    def _check_voxel_take_change(self, *, incoming: bool = False) -> None:
        if not incoming and not (self.runtime.stage_info or {}).get("voxel"):
            return
        if self.recorder is not None and self.recorder.pins_stage():
            raise StageError("Stop the native Program take before changing its voxel scene")
        if self.recording is not None:
            for session in self.recording.list_sessions():
                if str(getattr(session.state, "value", session.state)) not in {"requested", "countdown", "active", "paused"}:
                    continue
                for source_id in session.sources:
                    source = self.recording.cameras.get(source_id)
                    if source and native_video.is_native(source.transport, source.endpoint):
                        raise StageError(f"Stop or cancel take {session.session_id} before changing its voxel scene")

    def _rust_take_refusing(self, rule: str) -> Optional[str]:
        """A running studio take with a Rust camera that may not show a room with this rule, if there is one.

        A Rust camera's picture is the room on air, so changing the room changes what such a take records.
        """
        if self.recording is None or rule not in (NEVER, WITH_PERMISSION):
            return None
        live = {"requested", "countdown", "active", "paused"}
        for session in self.recording.list_sessions():
            if str(getattr(session.state, "value", session.state)) not in live:
                continue
            rust = any(str(getattr(self.recording.cameras.get(source), "endpoint", "")).startswith("rust://")
                       for source in session.sources)
            if rust and (rule == NEVER or not session.host_override):
                return session.session_id
        return None

    async def clear(self) -> dict:
        self._check_voxel_take_change()
        await self.runtime.clear_stage()
        return self.status()
