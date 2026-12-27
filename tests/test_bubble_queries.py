"""Bubble inspection is read-only, even outside the previously observed region."""

from math import inf, nan, sqrt

import pytest

from modules.bubble_stack_pikpc.core import (
    AABB, BubbleConfig, BubbleState, OrderEvent, OrderEventType, Vec3,
)
from modules.bubble_stack_pikpc.engine import BubbleStackEngine, FrameObject


def test_empty_query_preserves_the_response_contract_without_allocating():
    engine = BubbleStackEngine()
    query = engine.query_point(Vec3(.25, .5, .75))
    assert query == {
        'coarse_address': '(0,0,0)', 'deepest_address': '(0,0,0)', 'depth': 1,
        'bubble_size': 1.0, 'local_position': (-.5, 0.0, .5),
        'nucleus_distance': pytest.approx(sqrt(.5)),
        'joule_load': 0.0, 'state': 'stable', 'occupants': [],
        'path': ['(0,0,0)'],
    }
    assert not engine.stack.roots
    assert engine.time_seconds == 0.0


def test_many_empty_queries_do_not_consume_the_active_budget_or_history():
    engine = BubbleStackEngine(BubbleConfig(max_active_bubbles=2))
    for i in range(-500, 500):
        query = engine.query_point(Vec3(i + .25, .5, .75))
        assert query['coarse_address'] == f'({i},0,0)'
        assert query['occupants'] == []
    assert engine.stack.active_count() == 0
    assert engine.validate_invariants().ok
    assert engine.time_seconds == 0.0
    assert not engine.objects and not engine.last_events and not engine.last_transfers


def test_query_uses_existing_refinement_and_occupancy_without_changing_them():
    engine = BubbleStackEngine()
    center = Vec3(.5, .5, .5)
    engine.step([FrameObject('performer', AABB.from_center_radius(center, .05))])
    engine.apply_external_event(OrderEvent(OrderEventType.SEMANTIC_ATTENTION, center, 10.0))
    containing = [
        bubble for bubble in engine.stack.all_bubbles()
        if all(lo <= point < hi for lo, point, hi in zip(
            bubble.bounds.min.as_tuple(), center.as_tuple(), bubble.bounds.max.as_tuple()))
    ]
    deepest = max(containing, key=lambda bubble: bubble.address.depth)
    assert deepest.address.depth > 1
    before = (engine.time_seconds, engine.snapshots(False), dict(engine.objects),
              list(engine.last_events), list(engine.last_transfers))
    query = engine.query_point(center)
    assert query['deepest_address'] == str(deepest.address)
    assert query['depth'] == deepest.address.depth
    assert query['occupants'] == ['performer']
    assert query['joule_load'] == round(deepest.joule_load, 5)
    assert query['state'] == deepest.state.value
    assert (engine.time_seconds, engine.snapshots(False), engine.objects,
            engine.last_events, engine.last_transfers) == before


def test_query_into_an_unrefined_branch_does_not_add_a_child():
    engine = BubbleStackEngine()
    root = engine.stack.get_or_create_root((0, 0, 0))
    child = root.get_or_create_child((0, 0, 0), 3)
    child.state = BubbleState.WATCHING
    before = engine.snapshots(False)
    query = engine.query_point(Vec3(.9, .9, .9))
    assert query['path'] == ['(0,0,0)']
    assert query['depth'] == 1
    assert engine.snapshots(False) == before


@pytest.mark.parametrize('point,address', [
    (Vec3(-0.0, 0.0, 0.0), '(0,0,0)'),
    (Vec3(1.0, 0.0, 0.0), '(1,0,0)'),
    (Vec3(-1.0, 0.0, 0.0), '(-1,0,0)'),
    (Vec3(-.0001, 0.0, 0.0), '(-1,0,0)'),
])
def test_query_boundary_addresses_keep_the_existing_convention(point, address):
    engine = BubbleStackEngine()
    assert engine.query_point(point)['coarse_address'] == address
    assert not engine.stack.roots


@pytest.mark.parametrize('coordinate', [nan, inf, -inf])
@pytest.mark.parametrize('axis', range(3))
def test_nonfinite_queries_fail_before_touching_existing_state(axis, coordinate):
    engine = BubbleStackEngine()
    engine.stack.get_or_create_root((0, 0, 0))
    before = engine.snapshots(False)
    components = [.5, .5, .5]
    components[axis] = coordinate
    with pytest.raises(ValueError, match='finite'):
        engine.query_point(Vec3(*components))
    assert engine.snapshots(False) == before
    assert engine.time_seconds == 0.0


def test_query_rejects_an_unrepresentable_cell_without_allocating():
    engine = BubbleStackEngine()
    with pytest.raises(ValueError, match='representable'):
        engine.query_point(Vec3(1e20, .5, .5))
    assert not engine.stack.roots
    assert engine.time_seconds == 0.0
