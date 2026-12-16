"""Adversarial lifecycle regressions for Cadet order ownership.

Use the existing real CameraManager/CadetCorps test rigs. The follow tests
use the existing stand-in renderer boundary; no live native renderer is claimed.
"""
import asyncio

import pytest

from modules.cricket_cadets import FAILED, LET_GO, STOPPED, WAITING_FOR_CUE, WAITING_FOR_HELP, CadetError, read_lines
from tests.test_cricket_cadets import Rig, settle
from tests.test_cricket_cadets_judgment import world


@pytest.mark.parametrize("system_fault", [False, True])
def test_failed_follow_releases_camera_before_reporting(tmp_path, system_fault):
    async def run():
        rig = world(tmp_path, help_wait=1.0)
        entered, finish = asyncio.Event(), asyncio.Event()
        old_task = None

        async def report(*args):
            entered.set()
            await finish.wait()

        try:
            rig.walkers.put("dana")
            rig.stage.put("dana", (1.0, 0.0, 2.0))
            rig.aware.poll()
            rig.corps.put_on("Pip", "switcher", "dee")
            real_perform = rig.corps.perform

            def perform(action, body, actor):
                if body.get("source_id") == "cam_c":
                    if system_fault:
                        raise RuntimeError("injected subsystem failure")
                    raise ValueError("injected refusal")
                return real_perform(action, body, actor)

            rig.corps.perform = perform
            rig.corps.tell_director = report
            rig.corps.to_jeremy = report
            old = rig.corps.give("Pip", "dee", read_lines("follow cam_b dana\ntake cam_c"), {}, 1, True)
            old_task = rig.corps._tasks["pip"]
            await asyncio.wait_for(entered.wait(), 2)
            assert rig.corps.order(old["id"])["state"] == FAILED
            assert rig.follower.following("cam_b") is None
            new = rig.corps.give("Pip", "dee", read_lines("follow cam_b dana\ncue"), {}, 1, True)
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            finish.set()
            await old_task
            assert rig.corps.order(new["id"])["state"] == WAITING_FOR_CUE
            assert rig.follower.following("cam_b") is not None
        finally:
            finish.set()
            await rig.corps.stop_all()
            if old_task is not None:
                await asyncio.gather(old_task, return_exceptions=True)
            await rig.aware.stop()

    asyncio.run(run())


def test_late_terminal_notification_cannot_cancel_new_order(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        try:
            rig.corps.put_on("Pip", "switcher", "dee")
            old = rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            rig.corps.halt("Pip", "dee")
            new = rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            task = rig.corps._tasks["pip"]
            rig.corps._let_go(old["id"], "pip", "Pip", "late notification", "late")
            await asyncio.sleep(0)
            assert rig.corps.order(new["id"])["state"] == WAITING_FOR_CUE
            assert not task.done()
            rig.corps._set(old["id"], state=WAITING_FOR_HELP)
            assert rig.corps.order(old["id"])["state"] == STOPPED
        finally:
            await rig.corps.stop_all()

    asyncio.run(run())


def test_manual_override_releases_follow_even_if_audit_fails(tmp_path):
    async def run():
        rig = world(tmp_path)
        try:
            rig.walkers.put("dana")
            rig.stage.put("dana", (1.0, 0.0, 2.0))
            rig.aware.poll()
            rig.corps.put_on("Pip", "switcher", "dee")
            order = rig.corps.give("Pip", "dee", read_lines("follow cam_b dana\ncue"), {}, 1, True)
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            task = rig.corps._tasks["pip"]
            old_log = rig.corps.log

            def audit(*args):
                if args[0] == "CADET_LET_GO":
                    raise OSError("injected audit failure")
                old_log(*args)

            rig.corps.log = audit
            rig.cameras.set_program_source("cam_c")
            # Verify synchronous release, not eventual cleanup by the order coroutine.
            assert rig.follower.following("cam_b") is None
            await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), 2)
            assert rig.corps.order(order["id"])["state"] == LET_GO
            assert rig.follower.following("cam_b") is None
            assert task.done()
        finally:
            await rig.corps.stop_all()
            await rig.aware.stop()

    asyncio.run(run())


def test_shutdown_reaps_cancelled_order_after_replacement(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        sleeping, cancelling, finish = asyncio.Event(), asyncio.Event(), asyncio.Event()
        old = None

        async def slow_sleep(seconds):
            sleeping.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelling.set()
                await finish.wait()

        try:
            rig.corps.sleep = slow_sleep
            rig.corps.put_on("Pip", "switcher", "dee")
            rig.corps.give("Pip", "dee", read_lines("hold 10"), {}, 1, False)
            old = rig.corps._tasks["pip"]
            await asyncio.wait_for(sleeping.wait(), 2)
            rig.corps.halt("Pip", "dee")
            await asyncio.wait_for(cancelling.wait(), 2)
            rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
            new = rig.corps._tasks["pip"]
            await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
            await asyncio.wait_for(rig.corps.stop_all(), 2)
            assert old.done() and new.done()
        finally:
            finish.set()
            if old is not None:
                await asyncio.gather(old, return_exceptions=True)
            await rig.corps.stop_all()

    asyncio.run(run())


def test_prestart_cancellation_and_admission_audit_failure(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        try:
            rig.corps.put_on("Pip", "switcher", "dee")
            old_log = rig.corps.log

            def audit(*args):
                if args[0] == "CADET_ORDER":
                    raise OSError("injected audit failure")
                old_log(*args)

            rig.corps.log = audit
            with pytest.raises(CadetError) as e:
                rig.corps.give("Pip", "dee", read_lines("take cam_a"), {}, 1, False)
            assert e.value.status == 503
            assert rig.corps.cadet("Pip")["current"] is None
            assert rig.corps.cadet("Pip")["recent"][0]["state"] == FAILED
            assert not rig.switches and not rig.corps._tasks
            rig.corps.log = old_log
            new = rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
            task = rig.corps._tasks["pip"]
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await asyncio.sleep(0)
            assert rig.corps.order(new["id"])["state"] == STOPPED
            assert not rig.corps._tasks and not rig.corps._cues
        finally:
            await rig.corps.stop_all()

    asyncio.run(run())


def test_stalled_failure_notification_is_bounded(tmp_path):
    async def run():
        rig = Rig(tmp_path, help_wait=0.05)
        entered = asyncio.Event()

        async def report(*args):
            entered.set()
            await asyncio.Event().wait()

        try:
            rig.corps.tell_director = report
            rig.corps.put_on("Pip", "switcher", "dee")
            rig.refuse = ("cam_b", "injected refusal")
            order = rig.corps.give("Pip", "dee", read_lines("take cam_b"), {}, 1, False)
            task = rig.corps._tasks["pip"]
            await asyncio.wait_for(entered.wait(), 2)
            await asyncio.wait_for(asyncio.shield(task), 1)
            assert rig.corps.order(order["id"])["state"] == FAILED
        finally:
            await rig.corps.stop_all()

    asyncio.run(run())


def test_order_without_execution_loop_is_refused_before_persistence(tmp_path):
    rig = Rig(tmp_path)
    rig.corps.put_on("Pip", "switcher", "dee")
    try:
        with pytest.raises(CadetError) as e:
            rig.corps.give("Pip", "dee", read_lines("take cam_a"), {}, 1, False)
        assert e.value.status == 503
        assert rig.corps.cadet("Pip")["recent"] == []
        assert not rig.switches and not rig.corps._tasks
    finally:
        asyncio.run(rig.corps.stop_all())
