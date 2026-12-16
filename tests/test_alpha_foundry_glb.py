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
    assert measured["depth_m"] < measured["height_m"]
    assert measured["depth_m"] > .7*measured["height_m"]
    assert j["asset"]["extras"]["pubcast"]["recipe"] == d
    assert len(j["meshes"])>=5
    assert len(j["animations"])==12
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

def test_foundry_registers_and_serves_real_glb(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from modules.avatar_imports import create_avatar_import_router, current_identity
    app=FastAPI()
    app.dependency_overrides[current_identity]=lambda: {"user_id":"alpha-test"}
    app.include_router(create_avatar_import_router(tmp_path))
    with TestClient(app) as client:
        look={"name":"Alpha proof","color":"#ffce21","diameter":24}
        preview=client.post("/api/avatars/foundry/alpha/preview",json=look)
        assert preview.status_code==200,preview.text[:200]
        assert preview.content.startswith(b"glTF")
        created=client.post("/api/avatars/foundry/alpha",json=look)
        assert created.status_code==201,created.text
        asset=created.json()["avatar"]
        fetched=client.get(asset["url"])
        assert fetched.status_code==200
        assert fetched.content==preview.content
        assert any(a["id"]==asset["id"] for a in client.get("/api/avatars/imports").json()["avatars"])


def test_gloves_only_visible_during_actions():
    data,_=forge({})
    j,b=parse_glb(data)
    nodes=j["nodes"]
    hands=[i for i,n in enumerate(nodes) if n["name"] in ("LeftGlove","RightGlove")]
    assert len(hands)==2
    for i in hands:
        assert nodes[i]["scale"]==[0,0,0]
    for name in ("Wave","Point","Clap","HandshakeOffer"):
        clip=next(a for a in j["animations"] if a["name"]==name)
        for ch in clip["channels"]:
            if ch["target"]["path"]!="scale": continue
            assert ch["target"]["node"] in hands
            acc=j["accessors"][clip["samplers"][ch["sampler"]]["output"]]
            view=j["bufferViews"][acc["bufferView"]]
            vals=struct.unpack_from("<"+"f"*acc["count"]*3,b,view.get("byteOffset",0)+acc.get("byteOffset",0))
            assert vals[:3]==vals[-3:]==(0.,0.,0.)
            assert max(vals)==1.

def test_rear_ring_and_translucent_palette():
    data,d=forge({"color":"#ff0000"})
    j,_=parse_glb(data)
    assert d["halo"]=="#00ffff"
    meta=j["asset"]["extras"]["pubcast"]
    assert meta["eyes"]=={"pupils":False,"iris":False,"sclera":False}
    assert meta["rear_ring"]["clockwise"] is True
    assert meta["rear_ring"]["plane"]=="XY"
    meshes={m["name"]:m for m in j["meshes"]}
    def bounds(name):
        return j["accessors"][meshes[name]["primitives"][0]["attributes"]["POSITION"]]
    body,ring=bounds("EnergySphere"),bounds("RearEnergyRing")
    assert ring["max"][2]<body["min"][2]
    assert ring["max"][0]>body["max"][0]
    assert ring["max"][1]>body["max"][1]
    for name in ("Flowing energy","Face filaments","Glove energy","Rear ring energy"):
        m=next(m for m in j["materials"] if m["name"]==name)
        assert m["alphaMode"]=="BLEND"
    assert not any("HaloShell" in n["name"] for n in j["nodes"])


def test_sketch_stroke_topology_and_transparency():
    import numpy as np
    from modules.alpha_foundry import face, MOODS
    d=recipe({})
    p,ix,c=face(d,"smile")
    assert len(p)>5000
    assert 0<=c[:,3].min()<.04
    assert np.std(c[:,3])>.08
    # Updated 2026-12-15 to the owner's direction: the eyes are solid filled ovals ("No pupil", "filled in dots,
    # well, ovals"), brighter than the strokes; the strokes stay translucent and all one colour.
    eye=np.all(np.isclose(c[:,:3],c[0,:3]),axis=1)            # face() writes the eyes first
    assert eye.sum()==2*(1+10*64) and eye[:2*(1+10*64)].all()
    assert (c[eye,3]>=.99).sum()==2*(1+8*64)                  # solid inside, a thin fading edge (2 of 10 rings)
    strokes=c[~eye]
    assert np.allclose(strokes[:,:3],strokes[0,:3]) and strokes[:,3].max()<=1
    assert c[0,0]>=.99 and c[0,:3].max()-c[0,:3].min()>=strokes[0,:3].max()-strokes[0,:3].min()   # full, saturated neon
    for mood in (*MOODS,"vis_open_ah"):
        q,j,col=face(d,mood)
        assert q.shape==p.shape
        assert j==ix
        assert np.isfinite(q).all()
        assert np.array_equal(col,c)
    raw,_=forge({})
    j,_=parse_glb(raw)
    for name in ("RearEnergyRing","EnergyThreads","Expression"):
        m=next(x for x in j["meshes"] if x["name"]==name)
        assert m["primitives"][0]["mode"]==4
        assert "COLOR_0" in m["primitives"][0]["attributes"]


def test_every_number_in_the_file_is_finite():
    """Added 2026-12-15: the aura's edge once wrote NaN transparency (sin(pi) is a hair below 0); the position
    checks above did not catch it, so every float the file holds is checked here."""
    import numpy as np
    raw,_=forge({})
    n=struct.unpack_from("<I",raw,12)[0];j=json.loads(raw[20:20+n]);binary=20+n+8
    for acc in j["accessors"]:
        if acc["componentType"]!=5126:continue
        view=j["bufferViews"][acc["bufferView"]];k={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4,"MAT4":16}[acc["type"]]
        values=np.frombuffer(raw,dtype="<f4",count=acc["count"]*k,offset=binary+view.get("byteOffset",0)+acc.get("byteOffset",0))
        assert np.isfinite(values).all(),acc.get("name",acc["bufferView"])
