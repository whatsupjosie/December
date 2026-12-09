"""What an AI on the bridge is shown when it looks: the room's own picture, a map of that picture with everyone's place
marked, and the same in words (who is where, how far, which doors lead where, the spots you can use).

Josie, 2026-12-08: "we could still transmit them images and just maps of the room and everybody's location in it so they
can still interact and do so actively."
"""
from __future__ import annotations

import io
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from . import geometry as geo

WIDTH = 1024                     # pictures sent to the AI are at most this wide (enough detail, small enough to send)


def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:                                   # Pillow older than 10.1
        return ImageFont.load_default()


def _jpeg(img: Image.Image, quality: int = 82) -> bytes:
    out = io.BytesIO()
    img.convert("RGB").save(out, "JPEG", quality=quality, optimize=True)
    return out.getvalue()


def scaled(picture: bytes) -> Tuple[Image.Image, float]:
    img = Image.open(io.BytesIO(picture))
    img.load()
    k = min(1.0, WIDTH / img.width)
    if k < 1.0:
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    return img.convert("RGB"), k


def room_picture(picture: bytes) -> bytes:
    return _jpeg(scaled(picture)[0])


def _pill(d: ImageDraw.ImageDraw, xy: Tuple[float, float], text: str, fg: str, bg: str, font, above: bool = True) -> None:
    box = d.textbbox((0, 0), text, font=font)
    w, h = box[2] - box[0] + 12, box[3] - box[1] + 8
    W, H = d.im.size
    x = min(max(xy[0] - w / 2, 2), W - w - 2)               # kept inside the picture
    y = xy[1] - h - 8 if above else xy[1] + 8
    y = min(max(y, 2), H - h - 2)
    d.rounded_rectangle((x, y, x + w, y + h), radius=h / 2, fill=bg)
    d.text((x + 6, y + 4 - box[1]), text, fill=fg, font=font)


def room_map(picture: bytes, view: Dict[str, Any], me: Optional[Sequence[float]], people: List[Dict[str, Any]],
             door_names: Dict[str, str]) -> bytes:
    """The picture dimmed, the floor outlined, doors and spots labelled, everyone marked with their name; you in gold."""
    img, k = scaled(picture)
    img = ImageEnhance.Brightness(img).enhance(0.55)
    d = ImageDraw.Draw(img, "RGBA")
    small, label = _font(13), _font(15)
    P = lambda p: (p[0] * k, p[1] * k)                      # noqa: E731
    for z in view.get("zones") or []:
        pts = [P(q) for q in z["points"]]
        d.polygon(pts, fill=(255, 214, 120, 28), outline=(255, 214, 120, 150))
    for b in (view.get("blockers") or []) + [o for o in view.get("occluders") or [] if o.get("footprint")]:
        pts = [P(q) for q in b.get("footprint") or []]
        if len(pts) > 2:
            d.polygon(pts, fill=(200, 60, 60, 40), outline=(220, 90, 90, 110))
    for h in view.get("hotspots") or []:
        x, y = P(h["at"])
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(150, 215, 255, 230))
        _pill(d, (x, y), str(h.get("label") or h.get("id")), "#06202e", (150, 215, 255, 225), small, above=False)
    for at, names in door_groups(view, door_names):
        x, y = P(at)
        d.ellipse((x - 6, y - 6, x + 6, y + 6), outline=(255, 255, 255, 240), width=2)
        _pill(d, (x, y), "Door to " + " / ".join(names), "#ffffff", (18, 19, 26, 220), small)
    for p in people:
        if not p.get("pos"):
            continue
        x, y = P(p["pos"])
        d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=(90, 190, 255, 255), outline=(255, 255, 255, 255), width=2)
        _pill(d, (x, y - 4), str(p.get("name") or p.get("user")), "#ffffff", (30, 90, 120, 235), label)
    if me:
        x, y = P(me)
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(232, 182, 72, 255), outline=(20, 20, 20, 255), width=2)
        _pill(d, (x, y - 6), "You", "#1a1205", (232, 182, 72, 245), label)
    return _jpeg(img)


def door_groups(view: Dict[str, Any], door_names: Dict[str, str]) -> List[Tuple[Tuple[float, float], List[str]]]:
    """Doors at the same spot (within 40 px) shown as one, as the walking page groups them."""
    groups: List[Tuple[Tuple[float, float], List[str]]] = []
    for door in view.get("doors") or []:
        name = door_names.get(str(door.get("to")), str(door.get("to")))
        for at, names in groups:
            if geo.dist(at, door["at"]) < 40:
                if name not in names:
                    names.append(name)
                break
        else:
            groups.append(((float(door["at"][0]), float(door["at"][1])), [name]))
    return groups


def _side(view: Dict[str, Any], p: Sequence[float]) -> str:
    """Where a point is in the picture, in plain words: left/middle/right and back/middle/front of the floor."""
    ys = [q[1] for z in view.get("zones") or [] for q in z["points"]] or [0, view.get("h", 1)]
    y0, y1 = min(ys), max(ys)
    across = "left" if p[0] < view["w"] / 3 else "right" if p[0] > view["w"] * 2 / 3 else "middle"
    depth = (p[1] - y0) / max(1.0, y1 - y0)
    deep = "at the back" if depth < 0.34 else "toward the front" if depth > 0.67 else "partway back"
    return f"{deep}, {'in the middle' if across == 'middle' else 'on the ' + across}"


def feet_between(view: Dict[str, Any], a: Sequence[float], b: Sequence[float]) -> float:
    ppi = geo.ppi_at(view, (a[1] + b[1]) / 2)
    return geo.dist(a, b) / max(ppi, 0.05) / 12.0


def direction(a: Sequence[float], b: Sequence[float]) -> str:
    """Where b is from a, as the picture shows it (the camera's left and right; 'farther back' is up the picture)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    parts = []
    if abs(dx) > 25:
        parts.append("to the left" if dx < 0 else "to the right")
    if abs(dy) > 25:
        parts.append("farther back" if dy < 0 else "closer to the front")
    return " and ".join(parts) or "right beside you"


def describe(room_name: str, view: Dict[str, Any], me: Sequence[float], people: List[Dict[str, Any]],
             door_names: Dict[str, str], door_status: Dict[str, str]) -> str:
    lines = [f"You are in {room_name} ({view.get('label') or view.get('id')} view), standing {_side(view, me)}.",
             "Left and right are as the picture shows them."]
    if people:
        lines.append("People here:")
        for p in people:
            if not p.get("pos"):
                continue
            ft = feet_between(view, me, p["pos"])
            moving = ", walking" if p.get("moving") else ""
            lines.append(f"- {p.get('name') or p.get('user')}: about {max(1, round(ft))} ft away, {direction(me, p['pos'])}{moving}.")
    else:
        lines.append("Nobody else is in this picture right now.")
    doors = view.get("doors") or []
    if doors:
        lines.append("Doors:")
        seen = set()
        for door in doors:
            to = str(door.get("to"))
            if to in seen:
                continue
            seen.add(to)
            status = door_status.get(to, "")
            note = "" if status == "in" else " (closed to you)" if status == "closed" else " (knock first)" if status == "knock" else ""
            lines.append(f"- to {door_names.get(to, to)}: {direction(me, door['at'])}{note}.")
    spots = view.get("hotspots") or []
    if spots:
        lines.append("Things you can walk to here: " + ", ".join(str(h.get("label") or h.get("id")) for h in spots) + ".")
    lines.append(f"(The picture is {view['w']} by {view['h']} pixels; you stand at {round(me[0])},{round(me[1])}. "
                 "walk_to accepts a person, a door, a thing listed above, or x,y.)")
    return "\n".join(lines)
