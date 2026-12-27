"""Real offline browser failure paths: a missing actor must not become a valid PNG.

The cast, assets, renderer and prepare/cache code are real. One test deliberately
injects a draw exception to verify that a renderer failure reaches the export
boundary; its subsequent frame uses the restored, unmodified renderer.
"""
from __future__ import annotations

import asyncio
import base64
from copy import deepcopy
import gzip
from io import BytesIO
import json
import shutil
import subprocess

import pytest

pytest.importorskip("playwright")

from modules.reconstruction import RenderHost, ShowTimeline, find_browser
from modules import reconstruction as rc


STAGE = {
    "package": "news",
    "performers": [{"id": "review-pete", "slot": "anchor",
                    "avatar_url": "/assets/pete_avatar_pubcast_v56.glb",
                    "position": [0.5, 0.82], "jaw": 0.0}],
}


def frame(stamp=0):
    return {"stamp": stamp, "scene": deepcopy(STAGE), "dt": 0,
            "shot": {"center": [0.5, 0.5], "zoom": 1}}


def browser_info():
    browser = find_browser()
    if not browser.get("available"):
        pytest.skip("Rendering browser unavailable: " + str(browser.get("reason")))
    return browser


@pytest.mark.parametrize("failure", ["cleared", "exception", "declined"])
def test_failed_actor_render_is_an_error_without_picture_and_can_recover(failure):
    async def check():
        async with RenderHost(browser_info()) as host:
            await host.prepare(STAGE)
            baseline = (await host.render([frame()], fmt="png", quality=1))[0]
            assert baseline.get("data") and "error" not in baseline
            if failure == "cleared":
                await host.page.evaluate("PubCastGLB.clear('review-pete')")
            else:
                await host.page.evaluate("""mode => {
                    window.originalDraw = PubCastGLB.draw;
                    PubCastGLB.draw = mode === 'exception'
                        ? () => { throw Error('deliberate renderer failure'); }
                        : () => false;
                }""", failure)
            result = (await host.render([frame(1)], fmt="png", quality=1))[0]
            assert result.get("error"), "A missing/failed actor was silently exported as a valid picture"
            assert "data" not in result
            if failure == "cleared":
                await host.page.evaluate("PubCastGLB.load('review-pete', '/assets/pete_avatar_pubcast_v56.glb', 'anchor')")
            else:
                await host.page.evaluate("PubCastGLB.draw = window.originalDraw")
            recovered = (await host.render([frame(2)], fmt="png", quality=1))[0]
            assert "error" not in recovered and recovered.get("data")
            assert recovered["data"] == baseline["data"]
    asyncio.run(check())


def test_failed_scene_prepare_invalidates_cache_and_previous_scene_can_reload():
    async def check():
        async with RenderHost(browser_info()) as host:
            await host.prepare(STAGE)
            baseline = (await host.render([frame()], fmt="png", quality=1))[0]
            changed = deepcopy(STAGE)
            changed["performers"] = []
            changed["assets"] = {"back": "/static/review-missing-set-image.png"}
            with pytest.raises(Exception, match="Set image could not be read"):
                await host.prepare(changed)
            assert host._prepared is None, "Failed setup left the prior signature marked as loaded"
            with pytest.raises(Exception, match=r"prepare\(\) first"):
                await host.render([frame(1)], fmt="png", quality=1)
            report = await host.prepare(STAGE)
            assert report["performers"][0]["id"] == "review-pete"
            recovered = (await host.render([frame(2)], fmt="png", quality=1))[0]
            assert "error" not in recovered
            assert recovered["data"] == baseline["data"]
    asyncio.run(check())


def test_stopping_selected_real_gesture_clears_its_pose_and_cached_picture_only():
    async def check():
        stage = {"package": "news", "performers": [
            {"id": "selected", "avatar": "male", "position": [0.35, 0.82]},
            {"id": "unselected", "avatar": "male", "position": [0.65, 0.82]},
        ]}
        async with RenderHost(browser_info()) as host:
            await host.prepare(stage)
            result = await host.page.evaluate("""() => {
                const c = document.createElement('canvas'); c.width = 500; c.height = 400;
                const ctx = c.getContext('2d');
                const draw = (id, dt, stamp, reuse = false) => {
                    ctx.clearRect(0, 0, 500, 400);
                    PubCastGLB.draw(ctx, id, 250, 380, 320,
                        {dt, cacheFrame: true, frameStamp: stamp, reuseFrame: reuse});
                    return c.toDataURL('image/png');
                };
                const rest = draw('selected', 0, 0);
                if (!PubCastGLB.playClip('selected', 'Wave') || !PubCastGLB.playClip('unselected', 'Wave'))
                    throw Error('The actual male asset must contain its Wave animation');
                for (let i = 0; i < 6; i++) {
                    draw('selected', .05, i + 1); draw('unselected', .05, i + 1);
                }
                const selectedBefore = draw('selected', 0, 7);
                const otherBefore = draw('unselected', 0, 7);
                const stopped = PubCastGLB.stopClip?.('selected');
                // An explicit cached draw must not reuse the pre-reset gesture.
                const selectedAfter = draw('selected', 0, 7, true);
                const otherAfter = draw('unselected', 0, 7, true);
                return {changed: selectedBefore !== rest, cleared: selectedAfter === rest,
                    otherUnchanged: otherBefore === otherAfter, stopped,
                    selectedGesture: PubCastGLB.info('selected').gesture,
                    otherGesture: PubCastGLB.info('unselected').gesture};
            }""")
            assert result["changed"], "The real Wave must visibly change the avatar before reset"
            assert result["cleared"], "The selected actor retained its old gesture or cached pixels after reset"
            assert result["stopped"] is True
            assert result["otherUnchanged"] is True
            assert result["selectedGesture"] is None
            assert result["otherGesture"]["clip"] == "Wave"
    asyncio.run(check())


def test_recorded_reset_and_gestures_keep_their_order_and_reset_only_selected_actor(tmp_path):
    stage = {"package": "news", "performers": [
        {"id": "selected", "avatar": "male", "position": [0.35, 0.82]},
        {"id": "unselected", "avatar": "male", "position": [0.65, 0.82]},
    ]}
    events = [
        {"header": True, "schema": "pubcast-show-data/1", "utc_origin": 1000.0},
        {"t": 0.0, "kind": "performance.frame", "data": {"stage": stage, "gestures": [
            {"performer": "selected", "clip": "Wave"}, {"performer": "unselected", "clip": "Wave"}]}},
        {"t": 0.3, "kind": "performance.frame", "data": {"stage": stage,
            "control": {"action": "back_to_one", "scope": "selected", "performer_ids": ["selected"]}}},
        {"t": 0.3, "kind": "performance.frame", "data": {"stage": stage,
            "gestures": [{"performer": "selected", "clip": "Wave"}]}},
        {"t": 0.4, "kind": "performance.frame", "data": {"stage": stage,
            "control": {"action": "back_to_one", "scope": "all", "performer_ids": []}}},
        {"footer": True, "closed_utc": 1000.5},
    ]
    take = tmp_path / "show_data.jsonl.gz"
    with gzip.open(take, "wt", encoding="utf-8") as out:
        for item in events:
            out.write(json.dumps(item) + "\n")
    timeline = ShowTimeline.read(take)
    ordered = getattr(timeline, "animation_events", [])
    assert [event["kind"] for _, event in ordered] == ["gesture", "gesture", "reset", "gesture", "reset"]

    async def check():
        async with RenderHost(browser_info()) as host:
            await host.prepare(stage)
            def pose(stamp, dt=0, commands=()):
                return {"stamp": stamp, "scene": stage, "dt": dt,
                        "shot": {"center": [0.5, 0.5], "zoom": 1}, "animation_events": list(commands)}
            await host.render([pose(0, commands=[event for t, event in ordered if t == 0])], fmt="png", quality=1)
            await host.render([pose(i + 1, .05) for i in range(6)], fmt="png", quality=1)
            await host.render([pose(7, commands=[ordered[2][1]])], fmt="png", quality=1)
            state = await host.page.evaluate("['selected','unselected'].map(id=>PubCastGLB.info(id).gesture)")
            assert state[0] is None and state[1]["clip"] == "Wave"
            # Equal timestamps still retain the file's command order: a new
            # cue following a reset starts, and a later all reset stops both.
            await host.render([pose(8, commands=[ordered[3][1]])], fmt="png", quality=1)
            assert await host.page.evaluate("PubCastGLB.info('selected').gesture.clip") == "Wave"
            await host.render([pose(9, commands=[ordered[4][1]])], fmt="png", quality=1)
            assert await host.page.evaluate("['selected','unselected'].map(id=>PubCastGLB.info(id).gesture)") == [None, None]
    asyncio.run(check())


@pytest.mark.parametrize("cast_change", [False, True])
def test_external_program_cuts_keep_animation_resets_and_cast_changes_through_a_pause(tmp_path, monkeypatch, cast_change):
    """Drive the real planner, browser and encoder; inspect its generated frames."""
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg and ffprobe are required for actual reconstruction")
    Image = pytest.importorskip("PIL.Image")
    stage = {"package": "news", "performers": [
        {"id": "selected", "avatar": "male", "position": [0.3, 0.82]},
        {"id": "continuing", "avatar": "male", "position": [0.5, 0.82]},
    ]}
    joined = deepcopy(stage)
    if cast_change:
        joined["performers"].append({"id": "joining", "avatar": "male", "position": [0.7, 0.82]})
        joined["assets"] = {"back": "/static/world/rooms/control_room.jpg"}
    events = [
        {"header": True, "schema": "pubcast-show-data/1", "utc_origin": 1000.0, "program": "p25d_news_wide"},
        {"t": 2 / 24, "kind": "performance.frame", "data": {"stage": stage, "gestures": [
            {"performer": "selected", "clip": "Wave"}, {"performer": "continuing", "clip": "Wave"}]}},
        {"t": 3 / 24, "kind": "camera.switch", "data": {"destination": "program", "source_id": "external-camera"}},
        {"t": 4 / 24, "kind": "performance.frame", "data": {"stage": stage,
            "control": {"action": "back_to_one", "scope": "selected", "performer_ids": ["selected"]}}},
        {"t": 5 / 24, "kind": "performance.frame", "data": {"stage": joined,
            "gestures": [{"performer": "joining", "clip": "Wave"}] if cast_change else []}},
        {"t": 6 / 24, "kind": "take.paused", "data": {}},
        {"t": 12 / 24, "kind": "take.resumed", "data": {}},
        {"t": 13 / 24, "kind": "camera.switch", "data": {"destination": "program", "source_id": "p25d_news_wide"}},
        {"footer": True, "closed_utc": 1000.0 + 16 / 24},
    ]
    with gzip.open(tmp_path / "show_data.jsonl.gz", "wt", encoding="utf-8") as out:
        for event in events:
            out.write(json.dumps(event) + "\n")
    observed = {"frames": [], "gestures": []}

    class ObservedHost(RenderHost):
        async def render(self, frames, **options):
            # The production render method, scene, GLBs, canvas and FFmpeg are
            # unchanged. This observer only reads their actual results.
            results = await super().render(frames, **options)
            for planned, result in zip(frames, results):
                assert "error" not in result, result
                picture = Image.open(BytesIO(base64.b64decode(result["data"]))).convert("RGB")
                observed["frames"].append({"stamp": result["stamp"],
                    "black": all(high == 0 for _, high in picture.getextrema()),
                    "events": planned.get("animation_events", [])})
            observed["gestures"].append(await self.page.evaluate("""() => Object.fromEntries(
                ['selected','continuing','joining'].map(id => [id, PubCastGLB.info(id)?.gesture || null]))"""))
            return results

    monkeypatch.setattr(rc, "RenderHost", ObservedHost)
    manifest = asyncio.run(rc.reconstruct(tmp_path, rc.Request(camera="program", fps=24, audio="none", quality="master")))
    print(json.dumps({"observed": observed, "frames": manifest["frames"], "stretches": manifest["stretches"]}))
    assert manifest["frames"] == 10
    assert manifest["take"]["paused_seconds"] == pytest.approx(.25)
    assert [f["stamp"] for f in observed["frames"] if f["black"]] == [0, 1, 3, 4, 5, 6]
    # The selected reset occurs while Program is away; the other actor's clip
    # must keep advancing, including when a third actor joins off camera.
    last = observed["gestures"][-1]
    assert last["selected"] is None
    assert last["continuing"] is not None, "Changing a set or cast reset the existing actor's gesture"
    assert last["continuing"]["clip"] == "Wave"
    assert last["continuing"]["elapsed"] == pytest.approx(8 / 24)
    if cast_change:
        assert last["joining"] is not None, "The new actor's off-camera cue was lost"
        assert last["joining"]["clip"] == "Wave"
        assert last["joining"]["elapsed"] == pytest.approx(5 / 24)
    else:
        assert last["joining"] is None
    # Independently decode the encoded video, not just the browser canvases.
    raw = subprocess.check_output([shutil.which("ffmpeg"), "-v", "error", "-i", str(tmp_path / manifest["file"]),
        "-f", "rawvideo", "-pix_fmt", "gray", "-"], timeout=30)
    pixels = 1280 * 720
    assert len(raw) == 10 * pixels
    for index in [0, 1, 3, 4, 5, 6]:
        assert max(raw[index * pixels:(index + 1) * pixels]) <= 2


def test_playback_catches_up_the_rig_without_changing_live_camera_timing():
    async def check():
        stage = {"package": "news", "performers": [
            {"id": "replay", "avatar": "male", "position": [0.35, 0.82]},
            {"id": "live", "avatar": "male", "position": [0.65, 0.82]},
        ]}
        async with RenderHost(browser_info()) as host:
            await host.prepare(stage)
            values = await host.page.evaluate("""scene => {
                for (const actor of scene.performers)
                    if (!PubCastGLB.playClip(actor.id, 'Wave')) throw Error("Wave unavailable");
                PubCastReconstruct.inspectFrame({scene:{...scene,performers:[scene.performers[0]]},
                    shot:{center:[.5,.5],zoom:1},stamp:1,dt:.45});
                const ctx = document.createElement("canvas").getContext("2d");
                if (!PubCastGLB.draw(ctx, 'live', 150, 145, 120, {dt:.45}))
                    throw Error("Live actor unavailable");
                return scene.performers.map(actor => PubCastGLB.info(actor.id).gesture.elapsed);
            }""", stage)
            assert values == pytest.approx([.45, .1])
    asyncio.run(check())
