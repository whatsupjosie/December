import pytest
from modules.bubble_stack_pikpc.core import AABB, Vec3, OrderEvent, OrderEventType
from modules.bubble_stack_pikpc.engine import BubbleStackEngine, FrameObject

@pytest.mark.parametrize('count', [0,1,4])
@pytest.mark.parametrize('event_count', [0,1,5])
def test_scene_time_independent_of_attention_and_population(count,event_count):
    engine = BubbleStackEngine()
    for frame in range(30):
        objects = [FrameObject(str(i), AABB.from_center_radius(Vec3(i+.5,.5,.5), .05)) for i in range(count)]
        result = engine.step(objects, 1/30)
        assert result.time_seconds == pytest.approx((frame+1)/30)
        for _ in range(event_count):
            result = engine.apply_external_event(OrderEvent(OrderEventType.SPEECH, Vec3(.5,.5,.5), .1))
            assert result.dt == 0
            assert result.time_seconds == pytest.approx((frame+1)/30)
        assert set(engine.objects) == {str(i) for i in range(count)}
    assert engine.time_seconds == pytest.approx(1)
