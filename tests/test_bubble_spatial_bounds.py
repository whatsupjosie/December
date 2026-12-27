"""Spatial indexing against actual cell intervals, including very thin surfaces."""

from itertools import product
from math import inf, nan, nextafter
import random

import pytest

from modules.bubble_stack_pikpc.core import AABB, BubbleConfig, BubbleStack, Vec3
from modules.bubble_stack_pikpc.engine import BubbleStackEngine, FrameObject


def _box_on_x(lo, hi, size=1.0):
    return AABB(Vec3(lo, size * .25, size * .25),
                Vec3(hi, size * .75, size * .75))


def _brute_roots(bounds, size, candidates):
    """Independent interval-overlap oracle; no division or endpoint epsilon."""
    axes = []
    for lower, upper in zip(bounds.min.as_tuple(), bounds.max.as_tuple()):
        if lower == upper:
            return []
        axes.append([
            i for i in candidates
            if max(lower, i * size) < min(upper, i * size + size)
        ])
    return list(product(*axes))


@pytest.mark.parametrize("size,lo,hi,expected", [
    (1.0, 0.0, 1e-13, [(0, 0, 0)]),
    (1.0, 1.0, nextafter(1.0, inf), [(1, 0, 0)]),
    (1.0, -1.0, nextafter(-1.0, inf), [(-1, 0, 0)]),
    (1.0, -1e-13, -0.0, [(-1, 0, 0)]),
    (1.0, -0.0, 1e-13, [(0, 0, 0)]),
    (1.0, 1e12, 1e12 + 1, [(10**12, 0, 0)]),
    (1.0, -1e12, -1e12 + 1, [(-10**12, 0, 0)]),
    (1e-15, 0.0, 1e-15, [(0, 0, 0)]),
])
def test_thin_bounds_and_exact_endpoints(size, lo, hi, expected):
    stack = BubbleStack(BubbleConfig(root_bubble_size=size))
    assert stack.root_indices_for_bounds(_box_on_x(lo, hi, size)) == expected
    assert not stack.roots  # Indexing never allocates observed state.


@pytest.mark.parametrize("axis", range(3))
@pytest.mark.parametrize("coordinate", [.2, 0.0, -0.0, -1.0])
def test_zero_extent_bounds_are_empty(axis, coordinate):
    lower, upper = [0.0] * 3, [1.0] * 3
    lower[axis] = upper[axis] = coordinate
    stack = BubbleStack(BubbleConfig())
    assert stack.root_indices_for_bounds(AABB(Vec3(*lower), Vec3(*upper))) == []


def test_half_open_boxes_touching_a_face_do_not_share_a_cell():
    stack = BubbleStack(BubbleConfig())
    left = stack.root_indices_for_bounds(_box_on_x(-1, 0))
    right = stack.root_indices_for_bounds(_box_on_x(0, 1))
    assert left == [(-1, 0, 0)]
    assert right == [(0, 0, 0)]


@pytest.mark.parametrize("size", [1e-15, .1, .7, 1.0, 1e12])
def test_index_matches_brute_cell_intersections_across_scales(size):
    stack = BubbleStack(BubbleConfig(root_bubble_size=size))
    rng = random.Random(713)
    boxes = []
    # Stress both sides of rounded boundaries, including nonbinary cell sizes.
    for index in range(-8, 9):
        boundary = index * size
        points = [nextafter(boundary, -inf), boundary, nextafter(boundary, inf)]
        boxes.extend(_box_on_x(a, b, size) for a, b in zip(points, points[1:]))
    for _ in range(100):
        lo = [rng.uniform(-7, 6) * size for _ in range(3)]
        hi = [v + rng.uniform(.01, 1.8) * size for v in lo]
        boxes.append(AABB(Vec3(*lo), Vec3(*hi)))
    for bounds in boxes:
        assert stack.root_indices_for_bounds(bounds) == _brute_roots(bounds, size, range(-12, 13)), bounds


def test_point_addresses_stay_compatible_with_rounded_root_geometry():
    stack = BubbleStack(BubbleConfig(root_bubble_size=.1))
    point = Vec3(.5, .05, .05)
    assert stack.root_index_for(point) == (5, 0, 0)
    assert stack.root_indices_for_bounds(_box_on_x(.5, nextafter(.5, inf), .1)) == [(5, 0, 0)]


def test_exact_budget_is_accepted_and_oversize_rejected_without_state():
    stack = BubbleStack(BubbleConfig(occupancy_scan_limit=8))
    assert len(stack.root_indices_for_bounds(AABB(Vec3(0, 0, 0), Vec3(2, 2, 2)))) == 8
    for bounds in [
        AABB(Vec3(0, 0, 0), Vec3(3, 2, 2)),
        AABB(Vec3(0, 0, 0), Vec3(1e100, 1, 1)),
        AABB(Vec3(-1e100, -1e100, -1e100), Vec3(1e100, 1e100, 1e100)),
    ]:
        with pytest.raises(RuntimeError, match="too many roots"):
            stack.root_indices_for_bounds(bounds)
    assert not stack.roots


@pytest.mark.parametrize('size', [1e-300, 5e-324])
def test_finite_coordinate_division_overflow_is_bounded_before_allocation(size):
    stack = BubbleStack(BubbleConfig(root_bubble_size=size, occupancy_scan_limit=8))
    bounds = AABB(Vec3(0, 0, 0), Vec3(1e200, size, size))
    with pytest.raises(RuntimeError, match='too many roots'):
        stack.root_indices_for_bounds(bounds)
    assert not stack.roots


@pytest.mark.parametrize("coordinate", [nan, inf, -inf])
def test_nonfinite_bounds_are_rejected_before_enumeration(coordinate):
    stack = BubbleStack(BubbleConfig())
    bounds = AABB(Vec3(coordinate, 0, 0), Vec3(coordinate, 1, 1))
    with pytest.raises(ValueError, match="finite"):
        stack.root_indices_for_bounds(bounds)
    assert not stack.roots


def test_unrepresentable_root_spacing_is_an_error_not_empty_occupancy():
    stack = BubbleStack(BubbleConfig())
    bounds = _box_on_x(1e20, nextafter(1e20, inf))
    with pytest.raises(ValueError, match="representable"):
        stack.root_indices_for_bounds(bounds)
    assert not stack.roots


def test_engine_reports_a_thin_surface_on_the_first_frame():
    engine = BubbleStackEngine()
    bounds = _box_on_x(0.0, 1e-13)
    report = engine.step([FrameObject("thin_surface", bounds)]).object_reports["thin_surface"]
    assert report.occupied_bubbles
    assert {record.bubble_address for record in report.occupied_bubbles} == {"(0,0,0)"}
    assert sum(record.intersection_volume for record in report.occupied_bubbles) == bounds.volume
    assert engine.validate_invariants().ok


def test_invalid_spatial_frame_preserves_clock_history_and_occupancy():
    engine = BubbleStackEngine()
    engine.step([FrameObject("existing", _box_on_x(.2, .4))])
    before = (engine.time_seconds, engine.snapshots(), dict(engine.objects))
    invalid = FrameObject("invalid", _box_on_x(1e20, nextafter(1e20, inf)))
    with pytest.raises(ValueError, match="representable"):
        engine.step([invalid])
    assert (engine.time_seconds, engine.snapshots(), engine.objects) == before
