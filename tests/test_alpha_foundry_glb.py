"""Alpha must be a real library-compatible GLB, not an illustration."""
import io
import json
import math
import struct
import pytest
from modules.alpha_foundry import forge, recipe
from modules.avatar_imports import parse_glb, measure_glb, check_canonical_height

@pytest.mark.parametrize("look", [
    {},
    {"color":"#ff75cb","halo":"#ffb4e4","accessory":"lashes","pattern":"vortex","mood":"happy","diameter":18,"float_speed":0},
    {"accessory":"bow","mood":"laugh","diameter":36},
])
def test_real_alpha_glb(look):
    data,d=forge(look)
    j,b=parse_glb(data)
    measured=measure_glb(data)
    check_canonical_height(measured,d["diameter"])
    assert measured["width_m"] == pytest.approx(measured["height_m"],rel=.01)
    assert measured["depth_m"] == pytest.approx(measured["height_m"],rel=.01)
    assert j["asset"]["extras"]["pubcast"]["recipe"] == d
    assert len(j["meshes"])>=5
    assert len(j["animations"])==8
    face=next(m for m in j["meshes"] if m["name"]=="Expression")
    assert len(face["primitives"][0]["targets"])==6
    assert "vis_open_ah" in face["extras"]["targetNames"]
    idle=next(a for a in j["animations"] if a["name"]=="Idle")
    assert any(c["target"]["path"]=="weights" for c in idle["channels"])
    assert any(c["target"]["path"]=="rotation" for c in idle["channels"])
    assert any(c["target"]["path"]=="translation" for c in idle["channels"]) == (d["float_speed"]>0)
    for view in j["bufferViews"]:
        assert view.get("byteOffset",0)+view["byteLength"]<=len(b)

@pytest.mark.parametrize("bad",[{"diameter":100},{"color":"red"},{"hover":0},{"travel":float("nan")},{"mood":"invalid"}])
def test_invalid_recipe(bad):
    with pytest.raises(ValueError):
        recipe(bad)
