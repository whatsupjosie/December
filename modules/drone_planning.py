"""Virtual-set planning primitives. No real aircraft, no camera writes.

Point-path/straight-segment validation only. Renderer visibility, rig swept
volume, permission evaluation, speed/acceleration and approval are separate
integration gates. A clean result is PROVISIONAL, never flight authorization.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math

EPS = 1e-9


def _finite(values):
    return all(math.isfinite(v) for v in values)


def _xyz(p):
    p = tuple(p)
    if len(p) != 3 or not _finite(p):
        raise ValueError("expected finite XYZ")
    return p


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def _lerp(a, b, u):
    return tuple(x+(y-x)*u for x, y in zip(a, b))


def _on_edge(p, a, b):
    return (abs(_cross(_sub(b, a), _sub(p, a))) <= EPS and
            all(min(x, y)-EPS <= z <= max(x, y)+EPS
                for x, y, z in zip(a, b, p)))


@dataclass(frozen=True)
class Polygon:
    """Closed XZ polygon; square-grid selections are rectangular polygons.

    Concavity supported. Holes/multipolygons require separate region support.
    Caller must supply a simple, non-self-intersecting boundary.
    """
    points: tuple

    def __post_init__(self):
        points = tuple(tuple(p) for p in self.points)
        if (len(points) < 3 or len(set(points)) != len(points) or
                any(len(p) != 2 or not _finite(p) for p in points)):
            raise ValueError("invalid polygon")
        edges = tuple(zip(points, points[1:]+points[:1]))
        if abs(sum(_cross(a, b) for a, b in edges)) <= EPS:
            raise ValueError("degenerate polygon")
        for i, (a, b) in enumerate(edges):
            for j, (c, d) in enumerate(edges):
                if j <= i+1 or (i == 0 and j == len(edges)-1):
                    continue
                u, v = _sub(b, a), _sub(d, c)
                det = _cross(u, v)
                if abs(det) <= EPS:
                    if any(_on_edge(p, q, r) for p, q, r in
                           ((a,c,d),(b,c,d),(c,a,b),(d,a,b))):
                        raise ValueError("self-intersecting polygon")
                else:
                    t = _cross(_sub(c,a),v)/det
                    s = _cross(_sub(c,a),u)/det
                    if -EPS <= t <= 1+EPS and -EPS <= s <= 1+EPS:
                        raise ValueError("self-intersecting polygon")
        object.__setattr__(self, "points", points)

    def contains(self, p):
        x, z = p
        inside = False
        for a, b in zip(self.points, self.points[1:]+self.points[:1]):
            if _on_edge(p, a, b):
                return True
            if (a[1] > z) != (b[1] > z):
                if x < a[0]+(z-a[1])*(b[0]-a[0])/(b[1]-a[1]):
                    inside = not inside
        return inside

    def cuts(self, a, b):
        direction = _sub(b, a)
        for p, q in zip(self.points, self.points[1:]+self.points[:1]):
            edge = _sub(q, p)
            denom = _cross(direction, edge)
            if abs(denom) > EPS:
                yield _cross(_sub(p, a), edge)/denom
            else:
                # Collinear edge endpoints are relevant, including tangencies.
                length2 = sum(v*v for v in direction)
                if length2 > EPS:
                    for v in (p, q):
                        yield sum(x*y for x,y in zip(_sub(v,a),direction))/length2


@dataclass(frozen=True)
class Sector:
    """XZ annular wedge. Bearing zero = -Z, increasing toward +X."""
    center: tuple
    start: float
    sweep: float
    outer: float
    inner: float = 0.0

    def __post_init__(self):
        center = tuple(self.center)
        if (len(center) != 2 or not _finite((*center, self.start, self.sweep,
                self.inner, self.outer)) or not 0 < self.sweep <= 360 or
                not 0 <= self.inner < self.outer):
            raise ValueError("invalid sector")
        object.__setattr__(self, "center", center)

    def contains(self, p):
        x, z = _sub(p, self.center)
        radius = math.hypot(x, z)
        if radius < self.inner-EPS or radius > self.outer+EPS:
            return False
        if radius <= EPS or self.sweep == 360:
            return True
        delta = (math.degrees(math.atan2(x,-z))-self.start) % 360
        return delta <= self.sweep+EPS or delta >= 360-EPS

    def cuts(self, a, b):
        a = _sub(a, self.center)
        d = _sub(_sub(b, self.center), a)
        aa = sum(v*v for v in d)
        if aa <= EPS:
            return
        bb = 2*sum(x*y for x,y in zip(a,d))
        for radius in (self.inner, self.outer):
            cc = sum(v*v for v in a)-radius*radius
            disc = bb*bb-4*aa*cc
            if disc >= -EPS:
                root = math.sqrt(max(0,disc))
                yield (-bb-root)/(2*aa)
                yield (-bb+root)/(2*aa)
        for angle in (self.start, self.start+self.sweep):
            rad = math.radians(angle)
            ray = (math.sin(rad), -math.cos(rad))
            denom = _cross(d, ray)
            if abs(denom) > EPS:
                yield -_cross(a, ray)/denom


class Rule(str, Enum):
    NO_ENTRY = "no_entry"
    NO_OPERATE = "no_operate"
    NO_SHOOT_FROM = "no_shoot_from"
    NO_SHOOT_IN = "no_shoot_in"
    NO_VISIBILITY = "no_visibility"


@dataclass(frozen=True)
class Region:
    region_id: str
    shape: Polygon | Sector
    rules: frozenset
    height: tuple | None = None
    active: tuple | None = None
    camera_ids: frozenset = frozenset()

    def __post_init__(self):
        if not self.region_id or not isinstance(self.shape, (Polygon, Sector)):
            raise ValueError("invalid region")
        rules = frozenset(Rule(r) for r in self.rules)
        if not rules:
            raise ValueError("region needs a rule")
        object.__setattr__(self, "rules", rules)
        object.__setattr__(self, "camera_ids", frozenset(self.camera_ids))
        for name in ("height", "active"):
            bounds = getattr(self, name)
            if bounds is not None:
                bounds = tuple(bounds)
                if len(bounds) != 2 or not _finite(bounds) or bounds[0] > bounds[1]:
                    raise ValueError("invalid "+name)
                object.__setattr__(self, name, bounds)

    def hits(self, segment):
        """Test the continuous centerline including boundaries, time and height."""
        if self.camera_ids and segment.camera_id not in self.camera_ids:
            return False
        a,b = segment.start,segment.end
        cuts = [0.0,1.0,*self.shape.cuts((a[0],a[2]),(b[0],b[2]))]
        for bounds, start, end in ((self.height,a[1],b[1]),
                                   (self.active,segment.t0,segment.t1)):
            if bounds is not None and end != start:
                cuts.extend((v-start)/(end-start) for v in bounds)
        cuts = sorted({max(0,min(1,u)) for u in cuts if -EPS <= u <= 1+EPS})
        probes = cuts+[(x+y)/2 for x,y in zip(cuts,cuts[1:])]
        for u in probes:
            x,y,z = _lerp(a,b,u)
            t = segment.t0+(segment.t1-segment.t0)*u
            if self.height and not self.height[0]-EPS <= y <= self.height[1]+EPS:
                continue
            if self.active and not self.active[0]-EPS <= t <= self.active[1]+EPS:
                continue
            if self.shape.contains((x,z)):
                return True
        return False


@dataclass(frozen=True)
class Segment:
    camera_id: str
    t0: float
    t1: float
    start: tuple
    end: tuple
    operating: bool = True
    exposed: bool = True

    def __post_init__(self):
        if not self.camera_id or not _finite((self.t0,self.t1)) or self.t1 <= self.t0:
            raise ValueError("invalid segment identity/time")
        if type(self.operating) is not bool or type(self.exposed) is not bool:
            raise ValueError("explicit operating/exposure flags required")
        object.__setattr__(self,"start",_xyz(self.start))
        object.__setattr__(self,"end",_xyz(self.end))

    def at(self,t):
        return _lerp(self.start,self.end,(t-self.t0)/(self.t1-self.t0))


def closest_distance(a,b):
    """Exact simultaneous centerline separation for two linear segments."""
    lo,hi = max(a.t0,b.t0), min(a.t1,b.t1)
    if hi < lo:
        return None
    p = _sub(a.at(lo),b.at(lo))
    q = _sub(a.at(hi),b.at(hi))
    d = _sub(q,p)
    den = sum(v*v for v in d)
    u = max(0,min(1,-sum(x*y for x,y in zip(p,d))/den)) if den > EPS else 0
    return math.sqrt(sum(v*v for v in _lerp(p,q,u)))


@dataclass(frozen=True)
class CandidateReview:
    policy_revision: str
    crew_revision: str
    distance: float
    violations: tuple
    unresolved: tuple

    @property
    def status(self):
        return "blocked" if self.violations else "provisional"


def review_candidate(segments, regions, crew_segments, *,
                     policy_revision, crew_revision, clearance):
    """Review supplied virtual path; never authorize or execute it."""
    segments, regions, crew_segments = tuple(segments), tuple(regions), tuple(crew_segments)
    if (not segments or not policy_revision or not crew_revision or
            not math.isfinite(clearance) or clearance <= 0):
        raise ValueError("missing path/revisions/positive clearance")
    camera = segments[0].camera_id
    violations = []
    unresolved = {"renderer_visibility", "swept_rig_volume", "set_geometry",
                  "motion_limits", "filming_permissions", "director_approval",
                  "coverage_and_continuity", "positive_operating_zones"}
    distance = 0.0
    for i, s in enumerate(segments):
        if s.camera_id != camera:
            raise ValueError("candidate must describe one camera")
        if i and (abs(segments[i-1].t1-s.t0)>EPS or
                  math.dist(segments[i-1].end,s.start)>EPS):
            violations.append("discontinuous_path:"+str(i))
        distance += math.dist(s.start,s.end)
        for region in regions:
            if region.camera_ids and camera not in region.camera_ids:
                continue
            # View/target restrictions require renderer and subject geometry.
            if region.rules & {Rule.NO_SHOOT_IN, Rule.NO_VISIBILITY}:
                unresolved.add("view_policy:"+region.region_id)
            if not region.hits(s):
                continue
            for rule in (Rule.NO_ENTRY, Rule.NO_OPERATE, Rule.NO_SHOOT_FROM):
                applies = (rule == Rule.NO_ENTRY or
                           rule == Rule.NO_OPERATE and s.operating or
                           rule == Rule.NO_SHOOT_FROM and s.exposed)
                if applies and rule in region.rules:
                    violations.append(f"{i}:{region.region_id}:{rule.value}")
        for other in crew_segments:
            if other.camera_id == camera:
                continue
            sep = closest_distance(s,other)
            if sep is not None and sep <= clearance:
                violations.append(f"{i}:crew_clearance:{other.camera_id}")
    return CandidateReview(policy_revision,crew_revision,distance,
                           tuple(violations),tuple(sorted(unresolved)))


def offset_follow_candidate(camera_id, samples, offset):
    """Generate an unapproved straight-segment candidate from authored XYZ samples.

    Offset is world-relative, not actor-facing. No extrapolation or obstacle
    detours. Endpoint interpolation is only a candidate, not the actor's true
    between-sample trajectory or a smooth flight solution.
    """
    offset = _xyz(offset)
    points = [(t,tuple(x+y for x,y in zip(_xyz(p),offset))) for t,p in samples]
    if len(points)<2:
        raise ValueError("at least two authored samples required")
    return tuple(Segment(camera_id,t,u,p,q) for (t,p),(u,q) in zip(points,points[1:]))
