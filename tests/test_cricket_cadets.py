"""Cricket Cadets following orders (modules/cricket_cadets.py), with the real camera manager and the real studio action
registry the director's console uses.

The user, 2026-12-13: Cadets are "capable of autonomously running various bits of programmatic functions, such as
operating a camera, following directions, helping to switch according to how they are directed and according to styles
that they are instructed to follow. Basically, the shift is to follow orders. Complexities of orders."
"""
from __future__ import annotations

import asyncio

import pytest

from modules.cameras import CameraManager, CameraSource, CameraTransport
from modules.cricket_cadets import (DONE, FAILED, LET_GO, RESTART_NOTE, STOPPED, WAITING_FOR_CUE, CadetCorps,
                                    CadetError, check_order, read_lines)
from modules.program_audio import ProgramAudioState
from modules.studio_console_actions import execute_studio_action


def cams():
    manager = CameraManager()
    for sid in ("cam_a", "cam_b", "cam_c"):
        manager.register(CameraSource(source_id=sid, name=sid.upper(), location="virtual", description="",
                                      transport=CameraTransport.VIRTUAL, endpoint="virtual://" + sid))
    return manager


class Rig:
    def __init__(self, tmp_path, frame=None, **more):
        self.cameras = cams()
        self.log, self.director, self.jeremy, self.switches = [], [], [], []
        self.refuse = None
        self.cameras.subscribe(lambda e: self.switches.append(e))

        def perform(action_id, body, actor):
            if self.refuse and body.get("source_id") == self.refuse[0]:
                raise ValueError(self.refuse[1])
            return execute_studio_action(action_id, body, cameras=self.cameras, recording=None,
                                         audio_state=ProgramAudioState(), actor=actor)

        async def tell(order_id, words):
            self.director.append(words)

        async def jeremy(order_id, subject, words):
            self.jeremy.append((subject, words))

        async def no_wait(seconds):
            await asyncio.sleep(0)

        self.corps = CadetCorps(tmp_path / "cadets.db", self.cameras, perform,
                                log=lambda *row: self.log.append(row), frame=frame, let_go=lambda sid: None,
                                tell_director=tell, to_jeremy=jeremy, sleep=no_wait,
                                **{"help_wait": 0.2, **more})
        self.corps.start()


async def settle(corps, name, states):
    for _ in range(400):
        current = corps.cadet(name)["recent"][0]
        if current["state"] in states:
            return current
        await asyncio.sleep(0.005)
    raise AssertionError(corps.cadet(name)["recent"][0])


def test_the_order_is_read_from_plain_lines_and_checked_whole():
    steps = read_lines("preview cam_b\n# a note\ncut\nhold 4\ncue after the intro\ntake cam_c\nwait 2\nlet go cam_c")
    assert [s["do"] for s in steps] == ["preview", "cut", "hold", "cue", "program", "hold", "let_go"]
    with pytest.raises(CadetError, match="doesn't know"):
        read_lines("dance cam_a")
    with pytest.raises(CadetError, match="Line 1: say which camera"):
        read_lines("program")
    checked = check_order(steps, {"transition": "dissolve", "dissolve_ms": 800, "hold_after_take": 3}, 2, False)
    assert checked["style"] == {"transition": "dissolve", "dissolve_ms": 800, "hold_after_take": 3.0}
    with pytest.raises(CadetError) as framing:
        check_order(read_lines("frame cam_a scene1 mark1"), {}, 1, may_frame=False)
    assert framing.value.status == 403
    for bad in ({"transition": "wipe"}, {"dissolve_ms": 9000}, {"hold_after_take": -1}):
        with pytest.raises(CadetError):
            check_order(steps, bad, 1, False)
    with pytest.raises(CadetError):
        check_order(steps, {}, 0, False)


def test_a_cadet_switches_waits_for_the_cue_and_follows_the_style(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        rig.corps.put_on("Pip", "switcher", "dee")
        with pytest.raises(CadetError, match="is on the switcher"):
            rig.corps.put_on("Wren", "switcher", "dee")
        rig.cameras.set_program_source("cam_a")
        rig.switches.clear()
        order = rig.corps.give("pip", "dee", read_lines("preview cam_b\ncut\ncue after the intro\ntake cam_c"),
                               {"transition": "dissolve", "dissolve_ms": 700}, 1, False)
        with pytest.raises(CadetError, match="already following"):
            rig.corps.give("Pip", "dee", read_lines("cut"), {}, 1, False)
        waiting = await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        assert waiting["at_step"] == 3 and rig.cameras.get_program_source().source_id == "cam_b"
        rig.corps.cue("Pip", "dee")
        done = await settle(rig.corps, "Pip", {DONE})
        assert done["id"] == order["id"]
        assert rig.cameras.get_program_source().source_id == "cam_c"
        programs = [e for e in rig.switches if e.destination == "program"]
        assert [e.transition for e in programs] == [{"type": "dissolve", "duration_ms": 700}] * 2
        actions = [row[0] for row in rig.log]
        assert actions == ["CADET_PUT_ON", "CADET_ORDER", "CADET_SWITCH", "CADET_SWITCH", "CADET_CUE",
                           "CADET_SWITCH", "CADET_ORDER_DONE"]
        switch = next(row for row in rig.log if row[0] == "CADET_SWITCH")
        assert switch[1] == "cadet:Pip" and "given_by=dee" in switch[3]
        with pytest.raises(CadetError, match="isn't waiting"):
            rig.corps.cue("Pip", "dee")

    asyncio.run(run())


def test_repeats_run_the_whole_order_again(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        rig.corps.put_on("Pip", "switcher", "dee")
        rig.corps.give("Pip", "dee", read_lines("take cam_a\nhold 1\ntake cam_b"), {}, 3, False)
        done = await settle(rig.corps, "Pip", {DONE})
        assert done["round"] == 3
        assert [e.source_id for e in rig.switches if e.destination == "program"] == ["cam_a", "cam_b"] * 3

    asyncio.run(run())


def test_switching_by_hand_takes_the_switcher_back_at_once(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        rig.corps.put_on("Pip", "switcher", "dee")
        rig.corps.give("Pip", "dee", read_lines("take cam_a\ncue\ntake cam_b"), {}, 1, False)
        await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        rig.cameras.set_program_source("cam_c")                  # the director's own hand on the switcher
        gone = await settle(rig.corps, "Pip", {LET_GO})
        assert "switched by hand" in gone["note"]
        await asyncio.sleep(0.05)
        assert rig.cameras.get_program_source().source_id == "cam_c"
        assert ("CADET_LET_GO", "cadet:Pip", "Pip") == rig.log[-1][:3]

    asyncio.run(run())


def test_a_wrong_order_goes_to_the_director_and_a_broken_part_to_jeremy(tmp_path):
    async def run():
        def broken(source_id, assignment, *, notify):
            raise RuntimeError("Camera Cadet rehearsal is disabled")

        rig = Rig(tmp_path, frame=broken)
        rig.corps.put_on("Pip", "switcher", "dee")
        # a camera that isn't there is refused before anything moves (the plan, step 1a)
        with pytest.raises(CadetError, match="Line 2 \\(program nope\\): there's no camera called nope"):
            rig.corps.give("Pip", "dee", read_lines("take cam_a\ntake nope"), {}, 1, False)
        # a switch the switcher itself refuses still goes to the director
        rig.refuse = ("cam_b", "Camera cam_b is not ready")
        rig.corps.give("Pip", "dee", read_lines("take cam_a\ntake cam_b"), {}, 1, False)
        failed = await settle(rig.corps, "Pip", {FAILED})
        assert failed["at_step"] == 2 and "not ready" in failed["note"]
        assert rig.director and "Cadet Pip stopped. Step 2 (program cam_b)" in rig.director[0] and not rig.jeremy
        rig.refuse = None
        rig.corps.give("Pip", "josie", read_lines("frame cam_a scene1 mark1"), {}, 1, True)
        failed = await settle(rig.corps, "Pip", {FAILED})
        assert rig.jeremy == [("Cadet Pip could not finish an order",
                               "Step 1 (frame cam_a scene1 mark1 medium_shot smooth): Camera Cadet rehearsal is disabled")]

    asyncio.run(run())


def test_stop_stand_down_and_a_restart_never_starts_an_order_by_itself(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        rig.corps.put_on("Pip", "switcher", "dee")
        rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
        await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        stopped = rig.corps.halt("Pip", "dee")
        assert stopped["state"] == STOPPED and stopped["note"] == "Stopped by dee."
        rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
        await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        # the program stops with the order waiting; the next start finds it and does not run it
        for task in list(rig.corps._tasks.values()):
            task.cancel()
        log = []
        again = CadetCorps(tmp_path / "cadets.db", rig.cameras, lambda *a: {}, log=lambda *row: log.append(row))
        latest = again.cadet("Pip")["recent"][0]
        assert latest["state"] == STOPPED and latest["note"] == RESTART_NOTE
        assert again.cadet("Pip")["equipment"] == "switcher"
        assert log[0][0] == "CADET_ORDER_STOPPED" and "reason=restart" in log[0][3]
        again.stand_down("Pip", "dee")
        assert again.all() == []

    asyncio.run(run())


def test_a_long_order_with_no_waits_still_lets_the_program_breathe_and_a_hand_take_it_back(tmp_path):
    """Switches with nothing between them used to run all at once, in one go, holding up the whole program until the
    last one, so nobody could take the switcher back in the middle. The Cadet now gives way after every step, and an
    order repeated with nothing that takes time is refused, because every round would flash past at once
    (review, 2026-12-13)."""
    with pytest.raises(CadetError) as refused:
        check_order(read_lines("take cam_a\ntake cam_b"), {}, 2, False)
    assert refused.value.status == 400 and "hold" in refused.value.message
    check_order(read_lines("take cam_a\ntake cam_b"), {"hold_after_take": 2}, 2, False)     # a hold after each take
    check_order(read_lines("take cam_a\ncue next\ntake cam_b"), {}, 2, False)               # or a cue

    async def run():
        rig = Rig(tmp_path)
        rig.corps.put_on("Pip", "switcher", "dee")
        rig.corps.give("Pip", "dee", read_lines("\n".join(["take cam_a", "take cam_b"] * 40)), {}, 1, False)
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert rig.corps.cadet("Pip")["recent"][0]["state"] != DONE            # still going: it gave way
        rig.cameras.set_program_source("cam_c")                                  # someone takes it by hand
        stopped = await settle(rig.corps, "Pip", {LET_GO})
        assert stopped["at_step"] < 80

    asyncio.run(run())


def test_letting_go_of_a_camera_is_refused_where_there_is_nothing_to_let_go(tmp_path):
    """Without the rehearsal cameras the Cadet has no camera of its own to let go of. It used to write "let go" in the
    log anyway; now the order is refused up front, as framing is (review, 2026-12-13)."""
    async def run():
        rig = Rig(tmp_path)
        rig.corps.let_go_camera = None
        rig.corps.put_on("Pip", "switcher", "dee")
        with pytest.raises(CadetError) as refused:
            rig.corps.give("Pip", "dee", read_lines("take cam_a\nlet go cam_a"), {}, 1, False)
        assert refused.value.status == 409
        assert not [row for row in rig.log if row[0] == "CADET_LET_GO_CAMERA"]

    asyncio.run(run())


def test_every_camera_in_the_order_is_checked_before_anything_moves(tmp_path):
    """Plan step 1a (START_HERE/CRICKET_CADETS_PLAN_2026-12-13.md): an order naming a camera that isn't there used to
    put the first camera on air and then stop. Now the whole order is refused and nothing moves; the director is told
    which line names the missing camera."""
    async def run():
        rig = Rig(tmp_path)
        rig.cameras.register(CameraSource(source_id="dm_cam", name="Private", location="virtual", description="",
                                          transport=CameraTransport.VIRTUAL, endpoint="virtual://dm", is_private=True))
        rig.cameras.set_program_source("cam_a")
        rig.switches.clear()
        rig.corps.put_on("Pip", "switcher", "dee")
        with pytest.raises(CadetError) as refused:
            rig.corps.give("Pip", "dee", read_lines("take cam_b\n\ntake nope"), {}, 1, False)
        assert refused.value.status == 400
        assert "Line 3 (program nope)" in refused.value.message and "cam_a, cam_b, cam_c" in refused.value.message
        with pytest.raises(CadetError, match="private"):
            rig.corps.give("Pip", "dee", read_lines("take dm_cam"), {}, 1, False)
        await asyncio.sleep(0.02)
        assert rig.switches == [] and rig.cameras.get_program_source().source_id == "cam_a"
        assert not [row for row in rig.log if row[0] == "CADET_ORDER"]

    asyncio.run(run())


def test_a_camera_that_goes_away_mid_order_is_said_to_the_director(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        rig.corps.put_on("Pip", "switcher", "dee")
        rig.corps.give("Pip", "dee", read_lines("take cam_a\ncue\ntake cam_c"), {}, 1, False)
        await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        rig.cameras.remove("cam_c")
        rig.corps.cue("Pip", "dee")
        failed = await settle(rig.corps, "Pip", {FAILED})
        assert failed["at_step"] == 3 and "cam_c" in failed["note"]
        # it asked what to do; nobody answered, so the director heard that, and then that it stopped
        assert "nobody answered in 0.2 seconds, so it chose: Stop the order" in rig.director[0]
        assert "Cadet Pip stopped. Step 3 (program cam_c)" in rig.director[1] and not rig.jeremy

    asyncio.run(run())


@pytest.mark.parametrize("order,style", [
    ("take cam_a\nhold 0", {}),
    ("when Dana talks: take cam_a\ntake cam_b", {}),
    ("preview cam_a\npreview cam_b", {"hold_after_take": 1}),
])
def test_repeat_requires_an_unconditional_pacing_step(order, style):
    with pytest.raises(CadetError, match="hold"):
        check_order(read_lines(order), style, 2, False)
    check_order(read_lines("take cam_a\nhold 0.5"), {}, 2, False)


def test_conditional_coverage_does_not_satisfy_decide_preflight(tmp_path):
    from types import SimpleNamespace

    async def run():
        dana = SimpleNamespace(key="dana", name="Dana")
        awareness = SimpleNamespace(poll=lambda: None, find=lambda name: [dana],
                                    why_not=lambda person, **kw: None)
        rig = Rig(tmp_path, awareness=awareness)
        try:
            rig.corps.put_on("Pip", "switcher", "dee")
            for order, message in (
                ("if Dana talks: wide cam_a\ncover cam_b Dana\ndecide talk_show for 1 seconds", "wide shot"),
                ("wide cam_a\nif Dana talks: cover cam_b Dana\ndecide talk_show for 1 seconds", "shows whom"),
            ):
                with pytest.raises(CadetError, match=message):
                    rig.corps.give("Pip", "dee", read_lines(order), {}, 1, False)
            assert rig.corps.cadet("Pip")["recent"] == []
            assert rig.switches == []
        finally:
            await rig.corps.stop_all()
    asyncio.run(run())


def test_shutdown_stops_unstarted_and_running_orders_without_stale_tasks(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        rig.corps.put_on("Pip", "switcher", "dee")
        first = rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
        await rig.corps.stop_all()
        assert rig.corps.order(first["id"])["state"] == STOPPED
        assert rig.corps.cadet("Pip")["current"] is None
        with pytest.raises(CadetError, match="shutting down"):
            rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
        rig.corps.start()
        second = rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
        await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        await rig.corps.stop_all()
        assert rig.corps.order(second["id"])["state"] == STOPPED
        assert not (rig.corps._tasks or rig.corps._runs or rig.corps._cues or rig.corps._questions)
    asyncio.run(run())


def test_help_delivery_and_timeout_notification_cannot_block_safe_stop(tmp_path):
    async def run():
        calls = []

        async def stalled_send(*args):
            await asyncio.Event().wait()

        async def notify(order_id, words):
            calls.append(words)
            if len(calls) == 1:
                await asyncio.Event().wait()

        rig = Rig(tmp_path, ask=stalled_send, help_wait=0.05)
        rig.corps.tell_director = notify
        try:
            rig.corps.put_on("Pip", "switcher", "dee")
            rig.corps.give("Pip", "dee", read_lines("take cam_a\ncue\ntake cam_c"), {}, 1, False)
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            rig.cameras.remove("cam_c")
            rig.corps.cue("Pip", "dee")
            failed = await settle(rig.corps, "Pip", {FAILED})
            assert "cam_c" in failed["note"]
            assert calls and "nobody answered" in calls[0]
            assert rig.cameras.get_program_source().source_id == "cam_a"
        finally:
            await rig.corps.stop_all()
    asyncio.run(run())
