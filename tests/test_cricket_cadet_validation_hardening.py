"""Structured Cadet order validation: reproduce malformed JSON, coercion and duration defects."""
import pytest
from pydantic import ValidationError
from modules import cricket_cadets as m

@pytest.mark.parametrize('step', [
    {'do': []},
    {'do': {'name': 'cut'}},
    {'do': 'decide', 'style': {'name': 'calm'}},
    {'do': 'decide', 'style': []},
    {'do': 'if', 'person': 'Dana', 'event': ['talks'], 'then': [{'do': 'cut'}]},
    {'do': 'decide', 'preview': 'false'},
    {'do': 'decide', 'seconds': 0},
    {'do': 'decide', 'seconds': .001},
    {'do': 'hold', 'seconds': True},
    {'do': 'hold', 'seconds': 10**1000},
    {'do': 'if', 'person': 'Dana', 'event': 'talks', 'then': [{'do': 'follow', 'person': 'Dana', 'camera': 'cam_a', 'until': 'cue'}]},
    {'do': 'follow', 'person': 'Dana', 'camera': 'cam_a', 'until': 'unknown'},
    {'do': 'cut', 'until': 'cue'},
])
def test_invalid_steps_are_rejected(step):
    with pytest.raises(m.CadetError) as e:
        m.check_order([step], {}, 1, True)
    assert e.value.status == 400

@pytest.mark.parametrize('style', [[], 'cut', True])
def test_malformed_order_style_rejected(style):
    with pytest.raises(m.CadetError):
        m.check_order([{'do': 'cut'}], style, 1, False)

@pytest.mark.parametrize('value', [True, '1', 1.0])
def test_repeat_type_at_api_boundary(value):
    with pytest.raises(ValidationError):
        m.Order(text='cut', repeat=value)

@pytest.mark.parametrize('value', [False, '0', 0.0])
def test_choice_type_at_api_boundary(value):
    with pytest.raises(ValidationError):
        m.Answer(question='Q-test', choice=value)

@pytest.mark.parametrize('step,expected', [
    ({'do': 'decide'}, {'do': 'decide', 'style': 'talk_show', 'preview': False}),
    ({'do': 'decide', 'preview': True, 'seconds': 2.5}, {'do': 'decide', 'style': 'talk_show', 'preview': True, 'seconds': 2.5}),
    ({'do': 'hold', 'seconds': '0.5'}, {'do': 'hold', 'seconds': 0.5}),
    ({'do': 'hold', 'seconds': 0}, {'do': 'hold', 'seconds': 0.0}),
    ({'do': 'follow', 'person': 'Dana', 'camera': 'cam_a', 'until': 'cue'}, {'do': 'follow', 'person': 'Dana', 'camera': 'cam_a', 'framing': 'medium_shot', 'pan': 'smooth', 'until': 'cue'}),
    ({'do': 'if', 'person': 'Dana', 'event': 'talks', 'then': [{'do': 'cut'}]}, {'do': 'if', 'person': 'Dana', 'event': 'talks', 'then': [{'do': 'cut'}]}),
])
def test_valid_steps_preserved(step, expected):
    assert m.check_order([step], {}, 1, True)['steps'] == [expected]

@pytest.mark.parametrize('steps,style', [
    ([{'do':'program','camera':'cam_a'},{'do':'hold','seconds':0}],{}),
    ([{'do':'when','person':'Dana','event':'talks','then':[{'do':'program','camera':'cam_a'}]}],{}),
    ([{'do':'preview','camera':'cam_a'}],{'hold_after_take':1}),
])
def test_existing_pacing_protection(steps,style):
    with pytest.raises(m.CadetError):
        m.check_order(steps,style,2,False)

def test_valid_repeat_and_choice():
    assert m.Order(text='cut',repeat=1).repeat == 1
    assert m.Answer(question='Q-test',choice=0).choice == 0
    assert m.check_order([{'do':'program','camera':'cam_a'}],{'hold_after_take':1},2,False)['repeat']==2
    assert m.check_order([{'do':'cut'},{'do':'hold','seconds':1}],{},2,False)['repeat']==2
