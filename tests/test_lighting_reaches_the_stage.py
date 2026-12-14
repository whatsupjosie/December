"""A look chosen in the Lighting Explorer must reach the studio and the 3D stage: the server takes
the preset, a mix and hand-changed settings, and the pages listen for the name the server sends."""
from pathlib import Path

import pytest

from modules.lighting_engine import LightingEngine

STATIC = Path(__file__).resolve().parents[1] / "static"


def avatar(client):
    return client.get("/api/lighting/active").json()["state"]["layers"]["avatar"]


def test_preset_mix_and_hand_settings_are_applied(client):
    assert client.post("/api/lighting/apply", json={"preset": "NOIR"}).status_code == 200
    assert avatar(client)["saturation"] == 0
    changed = client.post("/api/lighting/apply", json={"preset": "NOIR", "settings": {"rim_intensity": 1.5}})
    assert changed.status_code == 200 and avatar(client)["rim_intensity"] == 1.5
    mixed = client.post("/api/lighting/apply",
                        json={"preset": "SPIELBERG", "mix_with": "CANDLELIGHT", "blend": 0.5})
    assert mixed.status_code == 200
    assert avatar(client)["key_kelvin"] == pytest.approx((4800 + 1900) / 2)
    client.post("/api/lighting/apply", json={"preset": "STUDIO_NEUTRAL"})


@pytest.mark.parametrize("body", [
    {"preset": "NOIR", "settings": {"no_such_setting": 1}},
    {"preset": "NOIR", "settings": {"rim_intensity": "bright"}},
    {"preset": "NOIR", "settings": {"shadow_hue": [1]}},
    {"preset": "NOIR", "settings": [1, 2]},
    {"preset": "NOIR", "mix_with": "NOT_A_LOOK"},
    {"preset": "NOIR", "mix_with": "HORROR", "blend": "half"},
])
def test_bad_requests_change_nothing(client, body):
    before = avatar(client)
    assert client.post("/api/lighting/apply", json=body).status_code == 400
    assert avatar(client) == before


def test_an_instant_look_is_not_overwritten_by_a_fade_still_running():
    engine = LightingEngine()
    engine.set_preset("HORROR", transition_seconds=60)
    engine.set_preset("NOIR")
    assert engine.serialize()["presets"]["avatar"] == "NOIR"
    assert engine.get_state("avatar").saturation == 0


def test_the_pages_send_and_hear_the_right_names():
    explorer = (STATIC / "pubcast_lighting_explorer.html").read_text(encoding="utf-8")
    assert "fetch('/api/lighting/apply'" in explorer and 'id="apply-studio"' in explorer
    stage = (STATIC / "pubworld_stage.html").read_text(encoding="utf-8")
    assert "fetch('/api/lighting/active')" in stage and "ev.type === 'lighting_preset'" in stage
    assert "lighting_update" not in (STATIC / "launch.html").read_text(encoding="utf-8")
