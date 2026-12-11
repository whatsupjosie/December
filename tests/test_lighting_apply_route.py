"""POST /api/lighting/apply changes the live lighting engine.

Found on the real launcher (2026-12-11): every request answered 400 "'LightingEngine' object has no
attribute 'apply_preset'", so no preset could ever be applied through the route.
"""
from modules.auth import create_access_token


def _owner():
    return {"Authorization": "Bearer " + create_access_token({"sub": "owner-lighting", "role": "owner"})}


def test_a_known_preset_reaches_the_engine(client, main_module):
    r = client.post("/api/lighting/apply", json={"preset": "NOIR"}, headers=_owner())
    assert r.status_code == 200, r.text
    assert r.json()["preset"] == "NOIR"
    active = client.get("/api/lighting/active").json()["state"]["presets"]
    assert set(active.values()) == {"NOIR"}


def test_one_layer_can_change_alone(client, main_module):
    client.post("/api/lighting/apply", json={"preset": "STUDIO_NEUTRAL"}, headers=_owner())
    r = client.post("/api/lighting/apply", json={"preset": "GOLDEN_HOUR", "layer": "background"}, headers=_owner())
    assert r.status_code == 200, r.text
    active = client.get("/api/lighting/active").json()["state"]["presets"]
    assert active["background"] == "GOLDEN_HOUR"
    assert active["avatar"] == "STUDIO_NEUTRAL"


def test_an_unknown_preset_is_refused_and_changes_nothing(client, main_module):
    client.post("/api/lighting/apply", json={"preset": "STUDIO_NEUTRAL"}, headers=_owner())
    r = client.post("/api/lighting/apply", json={"preset": "NOT_A_PRESET"}, headers=_owner())
    assert r.status_code == 400
    active = client.get("/api/lighting/active").json()["state"]["presets"]
    assert set(active.values()) == {"STUDIO_NEUTRAL"}


def test_a_transition_arrives_without_a_tick_loop():
    """Nothing in the host calls LightingEngine.update(); a transition must still finish."""
    import time
    from modules.lighting_engine import LightingEngine
    engine = LightingEngine()
    engine.set_preset("NOIR", layer="background", transition_seconds=0.2)
    assert engine.serialize()["presets"]["background"] == "STUDIO_NEUTRAL"  # under way
    time.sleep(0.3)
    snap = engine.serialize()
    assert snap["presets"]["background"] == "NOIR"
    want = engine.resolver.resolve("NOIR").__dict__
    got = snap["layers"]["background"]
    for key, value in want.items():
        if isinstance(value, float):
            assert abs(got[key] - value) < 1e-9, key
        elif isinstance(value, list):
            assert all(abs(a - b) < 1e-9 for a, b in zip(got[key], value)), key
        else:
            assert got[key] == value, key
