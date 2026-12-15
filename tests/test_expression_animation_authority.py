import pytest
from modules.animation_authority import AnimationAuthority
from runtime.spine.performers.animation_authority import AnimationAuthority as SpineAuthority

def test_one_authority_class_and_independent_expression_channels():
    assert SpineAuthority is AnimationAuthority
    a=AnimationAuthority()
    a.submit("alpha","eq",{"weights":{"happy":.7,"sad":.2},"energy":{"brightness":.8},"bones":{"head":{"rotation":[1,0,0]}}},priority=30,weight=.8)
    a.submit("alpha","director",{"weights":{"happy":.1},"gesture":"wave"},priority=50)
    a.submit("alpha","disabled",{"weights":{"happy":1},"bones":{"head":{"rotation":[90,0,0]}}},priority=100,weight=0)
    p=a.resolve("alpha")
    assert p["channels"]["weights"]=={"happy":.1,"sad":.2}
    assert p["channels"]["energy"]=={"brightness":.8}
    assert p["channels"]["gesture"]=="wave"
    assert p["bones"]["head"]["rotation"]==[1,0,0]
    assert p["owners"]["weights.happy"]["layer"]=="director"
    assert p["owners"]["weights.sad"]["weight"]==.8
    assert a.resolve("other")["channels"]=={}
    a.clear_layer("alpha","director")
    assert a.resolve("alpha")["channels"]["weights"]["happy"]==.7
    with pytest.raises(ValueError):
        a.submit("alpha","bad",{},weight=float("nan"))
