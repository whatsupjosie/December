"""Actual offline Three/RenderHost pixels for recorded Influence and speech.

No renderer, GLB, canvas or physics response is mocked. Optional
PUBCAST_INFLUENCE_RECORDED_STAGE points at an actual captured stage JSON. Without
it the same supported Pete/news scene is generated. PNGs and metrics are kept in
PUBCAST_INFLUENCE_RECONSTRUCTION_EVIDENCE, or pytest's disposable directory.
"""
from __future__ import annotations

import asyncio
import base64
from copy import deepcopy
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")
ImageDraw = pytest.importorskip("PIL.ImageDraw")
ImageFilter = pytest.importorskip("PIL.ImageFilter")
pytest.importorskip("playwright")

from modules.performance_capture import PerformanceFrame
from modules.reconstruction import (
    REPO, RENDERER_FILES, RenderHost, _source_asset_manifest, find_browser,
)

PETE = "/assets/pete_avatar_pubcast_v56.glb"


def _recorded_stage():
    source = os.environ.get("PUBCAST_INFLUENCE_RECORDED_STAGE")
    if source:
        return PerformanceFrame.model_validate(json.loads(Path(source).read_text())).stage()
    return PerformanceFrame.model_validate({
        "package": "news", "performers": [{
            "id": "p25d-news-performer-1", "slot": "anchor", "avatar_url": PETE,
            "position": [0.5, 0.8], "jaw": 0.8,
            "influence": {"face_gain": 0.0, "hair_gain": 1.0, "hair_limit_m": 0.03},
            "response": {
                "version": 1, "scene_time_s": 5.0,
                "hair_offset_m": [0.03, 0.0, 0.0], "hair_velocity_mps": [0.0, 0.0, 0.0],
                "face_offset_m": [0.0, 0.0, 0.0], "body_offset_m": [0.0, 0.0, 0.0],
                "body_velocity_mps": [0.0, 0.0, 0.0], "body_force_n": [0.0, 0.0, 0.0],
                "support_force_n": 686.4655, "body_limited": False,
            },
        }],
        "influence": {"version": 1, "enabled": True, "paused": True,
                      "wind_mps": [25.0, 0.0, 0.0], "scene_time_s": 5.0},
    }).stage()


def _variant(recorded, *, hair=True, jaw=0.0, enabled=True, omit=False):
    stage = deepcopy(recorded)
    actor = next(p for p in stage["performers"] if p.get("avatar_url") == PETE)
    # The same recorded camera-space blocking, mass and response are retained.
    # Only the requested visible component changes between comparison pictures.
    actor["jaw"] = jaw
    actor["moving"], actor["vx"], actor["vy"] = False, 0.0, 0.0
    actor["response"]["face_offset_m"] = [0.0, 0.0, 0.0]
    if not hair:
        actor["response"]["hair_offset_m"] = [0.0, 0.0, 0.0]
        actor["response"]["hair_velocity_mps"] = [0.0, 0.0, 0.0]
    stage["influence"]["paused"] = True
    stage["influence"]["enabled"] = enabled
    if not enabled:
        stage["influence"]["wind_mps"] = [0.0, 0.0, 0.0]
    if omit:
        stage["performers"] = [p for p in stage["performers"] if p["id"] != actor["id"]]
    return PerformanceFrame.model_validate(stage).stage()


def _pixels(data):
    return np.asarray(Image.open(BytesIO(base64.b64decode(data))).convert("RGB"))


def _difference(a, b, threshold=8):
    return np.max(np.abs(a.astype(np.int16) - b.astype(np.int16)), axis=2) >= threshold


def _expand(mask, pixels=13):
    return np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(pixels))) > 0


def _diagnostic_panels(pixels, output):
    """A compact overview; the unscaled individual PNGs remain the pixel evidence."""
    labels = [("no_hair_jaw_closed", "No wind deformation / jaw closed"),
              ("hair_jaw_closed", "Recorded hair response / jaw closed"),
              ("hair_jaw_open", "Recorded hair response / jaw open")]
    width, height, heading = 640, 360, 28
    panel = Image.new("RGB", (width * len(labels), height + heading), "#111824")
    draw = ImageDraw.Draw(panel)
    for index, (name, label) in enumerate(labels):
        frame = Image.fromarray(pixels[name]).resize((width, height), Image.Resampling.LANCZOS)
        panel.paste(frame, (index * width, heading))
        draw.text((index * width + 12, 8), label, fill="white")
    panel.save(output / "visible_response_comparison.png")


def _pixel_metrics(pixels):
    still = pixels["no_hair_jaw_closed"]
    hair = pixels["hair_jaw_closed"]
    foreground = _difference(still, pixels["background"], 16)
    r, g, b = [still[:, :, c].astype(np.float32) for c in range(3)]
    y, x = np.indices(r.shape)
    # This fixture's camera centers Pete's head here. Exclude floating hands,
    # clothing and the set: they must not satisfy the visible-face requirement.
    head = (x >= 500) & (x <= 780) & (y >= 230) & (y <= 465)
    # The source's pink material becomes salmon under the actual warm key light
    # (e.g. rendered RGB 248,165,153). The original B > G assumption missed that
    # visible surface. This corrects color classification, not the pixel counts
    # required below. Hair is excluded from the independent face/skin measure.
    pink_hair = foreground & head & (r > 80) & (r > g * 1.20) & (b > g * 0.85)
    skin = foreground & head & (r > 75) & (r > g * 1.08) & (g > b * 1.05) & ~pink_hair
    hair_change = _difference(still, hair)
    jaw_change = _difference(hair, pixels["hair_jaw_open"])
    return {
        "actor_foreground": int(foreground.sum()), "skin_surface": int(skin.sum()),
        "hair_surface": int(pink_hair.sum()),
        "hair_response_changed": int(hair_change.sum()),
        "hair_response_in_visible_hair": int((hair_change & _expand(pink_hair)).sum()),
        "speech_changed": int(jaw_change.sum()),
        "speech_in_visible_skin": int((jaw_change & _expand(skin)).sum()),
    }


async def _render_evidence(recorded, output):
    browser = find_browser()
    if not browser.get("available"):
        pytest.skip("Offline reconstruction browser unavailable: " + str(browser.get("reason")))
    actor = next(p for p in recorded["performers"] if p.get("avatar_url") == PETE)
    shot = {"center": [actor["position"][0], 0.52], "zoom": 4.0}
    scenes = {
        "background": _variant(recorded, omit=True),
        "no_hair_jaw_closed": _variant(recorded, hair=False),
        "hair_jaw_closed": _variant(recorded),
        "hair_jaw_open": _variant(recorded, jaw=1.0),
        "hair_jaw_closed_again": _variant(recorded),
        "live_wind_off_fixed_response": _variant(recorded, enabled=False),
        "no_hair_jaw_closed_again": _variant(recorded, hair=False),
    }
    pixels, report = {}, {"shot": shot, "browser": browser, "source_stage": recorded}
    async with RenderHost(browser) as host:
        report["prepared"] = await host.prepare(recorded)
        # Instrument only the forbidden call. All real response binding, geometry,
        # WebGL, material and mouth rendering functions remain in use.
        await host.page.evaluate("""() => {
          window.__influenceAdvanceCalls = 0;
          window.PubCastInfluence = Object.freeze({...window.PubCastInfluence,
            advance() { window.__influenceAdvanceCalls++; throw Error('Playback must use the recorded response'); }
          });
        }""")
        frames = [{"stamp": index, "scene": scene, "shot": shot, "dt": 0.0}
                  for index, scene in enumerate(scenes.values())]
        results = await host.render(frames, fmt="png", quality=1.0)
        for name, result in zip(scenes, results):
            assert "error" not in result, result
            (output / (name + ".png")).write_bytes(base64.b64decode(result["data"]))
            pixels[name] = _pixels(result["data"])
        report["advance_calls"] = await host.page.evaluate("window.__influenceAdvanceCalls")
        report["loaded_scripts"] = await host.page.evaluate("Array.from(document.scripts, s => s.src).filter(Boolean)")
        report["loaded_resources"] = await host.page.evaluate("performance.getEntriesByType('resource').map(r => r.name)")
        report["console"] = host.console[:]
        report["actor"] = await host.page.evaluate("id => PubCastGLB.info(id)", actor["id"])
    # A new browser and newly loaded original GLB must reproduce the same picture,
    # independently of the previous renderer's retained canvas or mesh objects.
    async with RenderHost(browser) as again:
        await again.prepare(recorded)
        result = (await again.render([{"stamp": 0, "scene": scenes["hair_jaw_closed"],
                                       "shot": shot, "dt": 0.0}], fmt="png", quality=1.0))[0]
        assert "error" not in result, result
        (output / "fresh_host_same_response.png").write_bytes(base64.b64decode(result["data"]))
        pixels["fresh_host_same_response"] = _pixels(result["data"])
    report["source_assets"] = _source_asset_manifest([recorded])
    report["renderer_files"] = {name: hashlib.sha256((REPO / name).read_bytes()).hexdigest()
                                for name in RENDERER_FILES}
    report["pixel_hashes"] = {name: hashlib.sha256(value.tobytes()).hexdigest()
                              for name, value in pixels.items()}
    return pixels, report


@pytest.fixture(scope="module")
def rendered(tmp_path_factory):
    output = Path(os.environ.get("PUBCAST_INFLUENCE_RECONSTRUCTION_EVIDENCE")
                  or tmp_path_factory.mktemp("influence_reconstruction"))
    output.mkdir(parents=True, exist_ok=True)
    stage = _recorded_stage()
    assert any(p.get("avatar_url") == PETE for p in stage["performers"]), "The recorded fixture needs the actual Pete asset"
    pixels, report = asyncio.run(_render_evidence(stage, output))
    report["pixels"] = _pixel_metrics(pixels)
    (output / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    _diagnostic_panels(pixels, output)
    return pixels, report, output


def test_pete_has_visible_face_and_hair_surfaces_before_wind(rendered):
    _, report, output = rendered
    metrics = report["pixels"]
    assert metrics["skin_surface"] >= 1000, f"Pete's visible face/neck skin is missing: {metrics}; PNGs: {output}"
    assert metrics["hair_surface"] >= 300, f"Pete's visible hair surface is missing: {metrics}; PNGs: {output}"


def test_recorded_hair_response_changes_visible_hair_pixels(rendered):
    _, report, output = rendered
    assert report["pixels"]["hair_response_in_visible_hair"] >= 80, f"Wind has no visible hair response: {report['pixels']}; PNGs: {output}"


def test_recorded_jaw_still_changes_visible_face_when_face_wind_is_zero(rendered):
    _, report, output = rendered
    assert report["pixels"]["speech_in_visible_skin"] >= 30, f"Speech is not visibly rendered: {report['pixels']}; PNGs: {output}"


def test_fixed_response_replays_exact_pixels_with_no_live_solver_or_mutation(rendered):
    pixels, report, _ = rendered
    assert report["advance_calls"] == 0
    assert np.array_equal(pixels["hair_jaw_closed"], pixels["hair_jaw_closed_again"])
    assert np.array_equal(pixels["hair_jaw_closed"], pixels["live_wind_off_fixed_response"])
    assert np.array_equal(pixels["hair_jaw_closed"], pixels["fresh_host_same_response"])
    assert np.array_equal(pixels["no_hair_jaw_closed"], pixels["no_hair_jaw_closed_again"])


def test_offline_renderer_and_original_pete_asset_are_identified(rendered):
    _, report, _ = rendered
    assert any(url.endswith("/static/performance_influence.js") for url in report["loaded_scripts"])
    assert "static/performance_influence.js" in report["renderer_files"]
    assert "static/glb_bind_pose_repair.js" in report["renderer_files"]
    assert any(url.endswith("/static/glb_bind_pose_repair.js") for url in report["loaded_resources"])
    original = REPO / PETE.lstrip("/")
    assert report["source_assets"][PETE]["sha256"] == hashlib.sha256(original.read_bytes()).hexdigest()
    assert report["source_assets"][PETE]["bytes"] == original.stat().st_size
    errors = [line for line in report["console"] if "Shader Error" in line or "page error:" in line]
    assert not errors, errors
