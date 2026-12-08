"""The walking page's floor rules (static/world_walk.html), in Python, so an AI on the Nudge Connector Bridge stands and
walks exactly where a person's avatar can: on the floor zones, never inside furniture, round obstacles by the same path.

Each function names the page function it follows. Coordinates are the room picture's own pixels, as the page uses.
"""
from __future__ import annotations

import heapq
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

Point = Tuple[float, float]

WALK_IN_PER_S = 54.0                 # world_walk.html: preview walking speed, real inches per second


def dist(a: Sequence[float], b: Sequence[float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _on_segment(p: Sequence[float], a: Sequence[float], b: Sequence[float]) -> bool:      # pointOnSegment
    cross = (p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])
    if abs(cross) > 1e-9:
        return False
    return min(a[0], b[0]) - 1e-9 <= p[0] <= max(a[0], b[0]) + 1e-9 and min(a[1], b[1]) - 1e-9 <= p[1] <= max(a[1], b[1]) + 1e-9


def point_in_polygon(p: Sequence[float], poly: Sequence[Sequence[float]]) -> bool:          # pointInPolygon
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if _on_segment(p, a, b):
            return True
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            inside = not inside
    return inside


def floor_contains(view: Dict[str, Any], p: Sequence[float]) -> bool:                       # floorContains
    return any(point_in_polygon(p, z["points"]) for z in view.get("zones") or [])


def blocked_at(view: Dict[str, Any], p: Sequence[float]) -> bool:                           # blockedAt
    return any(o.get("footprint") and point_in_polygon(p, o["footprint"]) for o in view.get("occluders") or []) or \
        any(point_in_polygon(p, b["footprint"]) for b in view.get("blockers") or [] if b.get("footprint"))


def walkable(view: Dict[str, Any], p: Sequence[float]) -> bool:
    return floor_contains(view, p) and not blocked_at(view, p)


def zone_at(view: Dict[str, Any], p: Sequence[float]) -> Optional[Dict[str, Any]]:          # zoneAt
    inside = [z for z in view.get("zones") or [] if point_in_polygon(p, z["points"])]
    inside.sort(key=lambda z: 0 if z.get("kind") != "floor" else 1)
    return inside[0] if inside else None


def _closest_on_segment(p, a, b) -> Point:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return (a[0] + dx * t, a[1] + dy * t)


def snap_to_floor(view: Dict[str, Any], p: Sequence[float]) -> Optional[Point]:              # snapToFloor
    zones = view.get("zones") or []
    if not zones:
        return None
    if floor_contains(view, p):
        return (p[0], p[1])
    best, bd = None, math.inf
    for z in zones:
        poly = z["points"]
        for i in range(len(poly)):
            c = _closest_on_segment(p, poly[i], poly[(i + 1) % len(poly)])
            d = dist(c, p)
            if d < bd:
                bd, best = d, c
    return best


def nearest_walkable(view: Dict[str, Any], p: Sequence[float], max_r: float = 400) -> Point:   # nearestWalkable
    if walkable(view, p):
        return (p[0], p[1])
    r = 4
    while r <= max_r:
        best, bd = None, math.inf
        for k in range(32):
            a = k / 32 * math.pi * 2
            q = (p[0] + math.cos(a) * r, p[1] + math.sin(a) * r)
            if walkable(view, q):
                d = dist(q, p)
                if d < bd:
                    bd, best = d, q
        if best:
            return best
        r += 4
    return (p[0], p[1])


def _centroid(poly: Sequence[Sequence[float]]) -> Point:
    return (sum(q[0] for q in poly) / len(poly), sum(q[1] for q in poly) / len(poly))


def default_start(view: Dict[str, Any]) -> Optional[Point]:                                   # defaultStart
    zones = view.get("zones") or []
    if not zones:
        return None
    ys = [q[1] for z in zones for q in z["points"]]
    y0, y1 = min(ys), max(ys)

    def main_level(p):
        z = zone_at(view, p)
        return bool(z and z.get("kind") == "floor" and z.get("z_in") == 0)

    for ok in (main_level, lambda p: bool(zone_at(view, p))):
        d = 0.0
        while d <= (y1 - y0):
            base = y0 + 0.78 * (y1 - y0)
            for row in ([base] if d == 0 else [base - d, base + d]):
                xs = [x for x in range(0, int(view["w"]) + 1, 6) if floor_contains(view, (x, row)) and ok((x, row))]
                if xs:
                    xs.sort(key=lambda x: abs(x - view["w"] / 2))
                    return (float(xs[0]), row)
            d += 6
    return snap_to_floor(view, _centroid(zones[0]["points"]))


def start_position(view: Dict[str, Any], from_room: Optional[str]) -> Optional[Point]:      # startPosition
    if not view.get("zones"):
        return None
    home = default_start(view)
    if from_room:
        door = next((d for d in view.get("doors") or [] if d.get("to") == from_room), None)
        if door:
            p = snap_to_floor(view, door["at"])
            dd = dist(p, home)
            if dd > 1:
                k = min(1.0, 28 / dd)
                q = (p[0] + (home[0] - p[0]) * k, p[1] + (home[1] - p[1]) * k)
                if floor_contains(view, q):
                    p = q
            return p
    return home


def find_path(view: Dict[str, Any], a: Sequence[float], b: Sequence[float]) -> Optional[List[Point]]:   # findPath
    CELL = 6
    pts = [q for z in view.get("zones") or [] for q in z["points"]]
    if not pts:
        return None
    x0, y0 = min(q[0] for q in pts) - CELL, min(q[1] for q in pts) - CELL
    W = math.ceil((max(q[0] for q in pts) - x0) / CELL) + 2
    H = math.ceil((max(q[1] for q in pts) - y0) / CELL) + 2
    at = lambda cx, cy: (x0 + cx * CELL, y0 + cy * CELL)        # noqa: E731
    cache: Dict[int, bool] = {}

    def free(cx, cy):
        if cx < 0 or cy < 0 or cx >= W or cy >= H:
            return False
        i = cy * W + cx
        if i not in cache:
            cache[i] = walkable(view, at(cx, cy))
        return cache[i]

    def cell_of(q):
        return (round((q[0] - x0) / CELL), round((q[1] - y0) / CELL))

    def nearest_free(q):
        cx, cy = cell_of(q)
        for r in range(14):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) == r and free(cx + dx, cy + dy):
                        return (cx + dx, cy + dy)
        return None

    s, g = nearest_free(a), nearest_free(b)
    if not s or not g:
        return None

    def h(cx, cy):
        dx, dy = abs(cx - g[0]), abs(cy - g[1])
        return (dx + dy) + (math.sqrt(2) - 2) * min(dx, dy)

    best = {s: 0.0}
    came: Dict[Tuple[int, int], Tuple[int, int]] = {}
    heap = [(h(*s), s)]
    closed = set()
    found = False
    while heap:
        _, cur = heapq.heappop(heap)
        if cur in closed:
            continue
        closed.add(cur)
        if cur == g:
            found = True
            break
        cx, cy = cur
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if not dx and not dy:
                    continue
                nx, ny = cx + dx, cy + dy
                if not free(nx, ny):
                    continue
                if dx and dy and not (free(cx + dx, cy) and free(cx, cy + dy)):
                    continue
                ng = best[cur] + (math.sqrt(2) if dx and dy else 1)
                if ng < best.get((nx, ny), math.inf):
                    best[(nx, ny)] = ng
                    came[(nx, ny)] = cur
                    heapq.heappush(heap, (ng + h(nx, ny), (nx, ny)))
    if not found:
        return None
    cells = []
    c = g
    while True:
        cells.append(at(*c))
        if c == s:
            break
        c = came[c]
    cells.reverse()

    def clear(p, q):
        n = math.ceil(dist(p, q) / 3)
        return all(walkable(view, (p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n)) for k in range(1, n))

    goal = (b[0], b[1]) if walkable(view, b) else cells[-1]
    out: List[Point] = []
    anchor, k = (a[0], a[1]), 0
    while k < len(cells):
        far = k
        for m in range(len(cells) - 1, k, -1):
            if clear(anchor, cells[m]):
                far = m
                break
        out.append(cells[far])
        anchor = cells[far]
        k = far + 1
    if out:
        out[-1] = goal
    else:
        out.append(goal)
    return out


def ppi_at(view: Dict[str, Any], y: float) -> float:
    """Pixels per inch at row y on the main floor (the page's ppiFor without per-zone tuning). Used for walking speed
    and for saying how far away someone is."""
    cam = view.get("camera")
    if cam and cam.get("eye_in"):
        ppi = (y - cam.get("horizon_y", 0)) / cam["eye_in"]
        if ppi > 0:
            return ppi
    samples = view.get("scale") or []
    if not samples:
        return 1.0
    if len(samples) == 1 or len({s["y"] for s in samples}) == 1:
        return max(0.05, sum(s["ppi"] for s in samples) / len(samples))
    my = sum(s["y"] for s in samples) / len(samples)
    mp = sum(s["ppi"] for s in samples) / len(samples)
    var = sum((s["y"] - my) ** 2 for s in samples)
    slope = sum((s["y"] - my) * (s["ppi"] - mp) for s in samples) / var
    return max(0.05, mp + slope * (y - my))


def walk_speed_px(view: Dict[str, Any], p: Sequence[float], dx: float, dy: float) -> float:   # walkSpeedPx
    dl = math.hypot(dx, dy) or 1
    return WALK_IN_PER_S * ppi_at(view, p[1]) * (0.62 + 0.38 * abs(dx) / dl)
