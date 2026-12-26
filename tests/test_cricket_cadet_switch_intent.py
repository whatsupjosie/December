"""Manual switch intent is distinct from the broadcast change-event stream."""
import asyncio

import pytest

from modules.cricket_cadets import LET_GO, WAITING_FOR_CUE, read_lines
from tests.test_cricket_cadets import Rig, settle


@pytest.mark.parametrize("operation", ["program", "preview", "take"])
@pytest.mark.parametrize("unchanged", [True, False])
def test_manual_switch_command_revokes_order_even_without_change(tmp_path, operation, unchanged):
    async def run():
        rig = Rig(tmp_path)
        c = rig.cameras
        try:
            c.set_program_source("cam_a")
            c.set_preview_source("cam_a" if operation == "take" and unchanged else "cam_b")
            rig.corps.put_on("Pip", "switcher", "dee")
            order = rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            rig.switches.clear()
            if operation == "program":
                assert c.set_program_source("cam_a" if unchanged else "cam_c")
            elif operation == "preview":
                assert c.set_preview_source("cam_b" if unchanged else "cam_c")
            else:
                assert c.take()
            assert rig.corps.order(order["id"])["state"] == LET_GO
            assert len(rig.switches) == (0 if unchanged else 2 if operation == "take" else 1)
        finally:
            await rig.corps.stop_all()
    asyncio.run(run())


def test_invalid_commands_and_cadet_own_switches_do_not_revoke(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        try:
            c = rig.cameras
            c.set_program_source("cam_a")
            c.set_preview_source("cam_b")
            rig.corps.put_on("Pip", "switcher", "dee")
            order = rig.corps.give("Pip", "dee", read_lines("take cam_a\npreview cam_c\ncut\ncue"), {}, 1, False)
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            assert c.get_program_source().source_id == "cam_c"
            rig.switches.clear()
            assert not c.set_program_source("missing")
            assert not c.set_preview_source("missing")
            with pytest.raises(ValueError):
                c.take(transition={"type": "unknown"})
            assert rig.corps.order(order["id"])["state"] == WAITING_FOR_CUE
            assert not rig.switches
        finally:
            await rig.corps.stop_all()
    asyncio.run(run())


def test_switch_intent_is_once_per_accepted_command_and_unsubscribes(tmp_path):
    rig = Rig(tmp_path)
    c = rig.cameras
    try:
        c.set_program_source("cam_a")
        c.set_preview_source("cam_b")
        rig.switches.clear()
        notices = []
        token = c.subscribe_switch_intent(lambda: notices.append("intent"))
        c.set_program_source("cam_a")
        c.set_preview_source("cam_b")
        c.take()
        assert len(notices) == 3
        assert len(rig.switches) == 2
        c.unsubscribe_switch_intent(token)
        c.take()
        assert len(notices) == 3
        assert len(rig.switches) == 4
    finally:
        asyncio.run(rig.corps.stop_all())
