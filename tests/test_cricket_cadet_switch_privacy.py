"""Recheck camera privacy at automated dispatch, not only at order acceptance."""
import asyncio

import pytest

from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.cricket_cadets import CadetCorps, FAILED, WAITING_FOR_CUE, read_lines
from modules.studio_console_actions import execute_studio_action
from tests.test_cricket_cadets import Rig, settle


def source(sid, private=False):
    return CameraSource(sid, sid, "virtual", "", CameraTransport.VIRTUAL, "virtual://" + sid, is_private=private)


@pytest.fixture
def rig(tmp_path):
    cameras = CameraManager()
    for sid in ("a", "b", "c"):
        cameras.register(source(sid))
    cameras.set_program_source("a")
    cameras.set_preview_source("b")
    events = []
    cameras.subscribe(events.append)

    def perform(action_id, body, actor):
        return execute_studio_action(action_id, body, cameras=cameras, recording=None, audio_state=None, actor=actor)

    corps = CadetCorps(tmp_path / "cadets.db", cameras, perform, log=lambda *args: None)
    return corps, cameras, events


@pytest.mark.parametrize("action", ["camera.switch.program", "camera.switch.preview"])
@pytest.mark.parametrize("replace", [False, True])
def test_private_named_camera_rejected_at_dispatch(rig, action, replace):
    corps, cameras, events = rig
    if replace:
        cameras.register(source("c", True))
    else:
        cameras.get("c").is_private = True
    with pytest.raises(ValueError, match="private"):
        corps._switch(action, {"source_id": "c"}, "cadet:Pip")
    assert cameras.get_program_source().source_id == "a"
    assert cameras.get_preview_source().source_id == "b"
    assert not events and not corps._acting


@pytest.mark.parametrize("sid", ["a", "b"])
def test_cut_refuses_private_implicit_source(rig, sid):
    corps, cameras, events = rig
    cameras.get(sid).is_private = True
    with pytest.raises(ValueError, match="private"):
        corps._switch("camera.cut", {}, "cadet:Pip")
    assert cameras.get_program_source().source_id == "a"
    assert cameras.get_preview_source().source_id == "b"
    assert not events and not corps._acting


def test_public_switches_and_transition_preserved(rig):
    corps, cameras, events = rig
    corps._switch("camera.switch.preview", {"source_id": "c"}, "cadet:Pip")
    corps._switch("camera.cut", {"transition": {"type": "dissolve", "duration_ms": 500}}, "cadet:Pip")
    assert cameras.get_program_source().source_id == "c"
    assert cameras.get_preview_source().source_id == "a"
    assert events[1].transition == {"type": "dissolve", "duration_ms": 500}
    assert not corps._acting


def test_removed_camera_rejected(rig):
    corps, cameras, events = rig
    cameras.remove("c")
    with pytest.raises(ValueError, match="not found"):
        corps._switch("camera.switch.program", {"source_id": "c"}, "cadet:Pip")
    assert cameras.get_program_source().source_id == "a" and not events and not corps._acting


def test_order_refuses_camera_that_becomes_private_after_preflight(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        try:
            rig.corps.put_on("Pip", "switcher", "dee")
            rig.corps.give("Pip", "dee", read_lines("take cam_a\ncue\ntake cam_c"), {}, 1, False)
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            rig.cameras.get("cam_c").is_private = True
            rig.corps.cue("Pip", "dee")
            failed = await settle(rig.corps, "Pip", {FAILED})
            assert "private" in failed["note"]
            assert rig.cameras.get_program_source().source_id == "cam_a"
        finally:
            await rig.corps.stop_all()
    asyncio.run(run())
