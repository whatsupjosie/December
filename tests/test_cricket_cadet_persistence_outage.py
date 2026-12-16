"""Emergency stop must revoke runtime authority even if order persistence is unavailable."""
import asyncio
import sqlite3

import pytest

from modules.cricket_cadets import CadetError, LET_GO, STOPPED, WAITING_FOR_CUE, read_lines
from tests.test_cricket_cadets import Rig, settle
from tests.test_cricket_cadets_judgment import world


async def start_follow(rig):
    rig.walkers.put("dana")
    rig.stage.put("dana", (1.0, 0.0, 2.0))
    rig.aware.poll()
    rig.corps.put_on("Pip", "switcher", "dee")
    order = rig.corps.give("Pip", "dee", read_lines("follow cam_b dana\ncue"), {}, 1, True)
    await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
    return order, rig.corps._tasks["pip"]


@pytest.mark.parametrize("unchanged", [True, False])
def test_manual_takeover_during_order_db_outage(tmp_path, unchanged):
    async def run():
        rig = world(tmp_path)
        real_db = rig.corps._db

        def offline():
            raise sqlite3.OperationalError("injected order storage outage")

        try:
            order, task = await start_follow(rig)
            rig.corps._db = offline
            assert rig.cameras.set_program_source("cam_a" if unchanged else "cam_c")
            assert rig.follower.following("cam_b") is None
            assert task.cancelling()
            assert rig.corps._state(order["id"]) == LET_GO
            assert not rig.corps._still_going(order["id"])
            with pytest.raises(CadetError) as exc:
                rig.corps.give("Pip", "dee", read_lines("cue"), {}, 1, False)
            assert exc.value.status == 503
            await asyncio.gather(task, return_exceptions=True)
            rig.corps._db = real_db
            result = rig.corps.order(order["id"])
            assert result["state"] == LET_GO and not result["persistence_pending"]
            assert not rig.corps._order_claims
        finally:
            rig.corps._db = real_db
            await rig.corps.stop_all()
            await rig.aware.stop()
    asyncio.run(run())


def test_actual_sqlite_write_lock_does_not_defeat_manual_takeover(tmp_path):
    async def run():
        rig = world(tmp_path)
        blocker = None
        try:
            order, task = await start_follow(rig)
            blocker = sqlite3.connect(rig.corps.path)
            blocker.execute("BEGIN IMMEDIATE")
            rig.cameras.set_program_source("cam_a")
            assert rig.follower.following("cam_b") is None and task.cancelling()
            pending = rig.corps.order(order["id"])
            assert pending["state"] == LET_GO and pending["persistence_pending"]
            assert "not yet saved" in pending["state_words"]
            assert blocker.execute("SELECT state FROM orders WHERE id = ?", (order["id"],)).fetchone()[0] == WAITING_FOR_CUE
            blocker.rollback()
            await asyncio.gather(task, return_exceptions=True)
            result = rig.corps.order(order["id"])
            assert result["state"] == LET_GO and not result["persistence_pending"]
        finally:
            if blocker is not None:
                blocker.rollback()
                blocker.close()
            await rig.corps.stop_all()
            await rig.aware.stop()
    asyncio.run(run())


@pytest.mark.parametrize("operation", ["halt", "stand_down", "shutdown"])
def test_public_stop_operations_revoke_authority_before_persistence(tmp_path, operation):
    async def run():
        rig = world(tmp_path)
        real_db = rig.corps._db

        def offline():
            raise sqlite3.OperationalError("injected order storage outage")

        try:
            order, task = await start_follow(rig)
            rig.corps._db = offline
            if operation == "shutdown":
                await asyncio.wait_for(rig.corps.stop_all(), 2)
            else:
                with pytest.raises(CadetError) as exc:
                    getattr(rig.corps, operation)("Pip", "dee")
                assert exc.value.status == 503
            assert rig.follower.following("cam_b") is None
            await asyncio.gather(task, return_exceptions=True)
            assert rig.corps._state(order["id"]) == STOPPED
            rig.corps._db = real_db
            result = rig.corps.order(order["id"])
            assert result["state"] == STOPPED and not result["persistence_pending"]
            if operation == "stand_down":
                rig.corps.stand_down("Pip", "dee")
                assert not rig.corps.all()
        finally:
            rig.corps._db = real_db
            await rig.corps.stop_all()
            await rig.aware.stop()
    asyncio.run(run())


def test_manual_takeover_before_order_starts(tmp_path):
    async def run():
        rig = Rig(tmp_path)
        try:
            rig.cameras.set_program_source("cam_a")
            rig.corps.put_on("Pip", "switcher", "dee")
            order = rig.corps.give("Pip", "dee", read_lines("take cam_c"), {}, 1, False)
            task = rig.corps._tasks["pip"]
            rig.cameras.set_program_source("cam_a")
            await asyncio.gather(task, return_exceptions=True)
            assert rig.corps.order(order["id"])["state"] == LET_GO
            assert rig.cameras.get_program_source().source_id == "cam_a"
        finally:
            await rig.corps.stop_all()
    asyncio.run(run())


def test_cadet_db_closes_connections_after_commit_and_rollback(tmp_path):
    rig = Rig(tmp_path)
    try:
        with rig.corps._db() as db:
            db.execute("CREATE TABLE close_probe (value TEXT)")
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            db.execute("SELECT 1")
        with pytest.raises(RuntimeError, match="abort"):
            with rig.corps._db() as aborted:
                aborted.execute("INSERT INTO close_probe VALUES ('not committed')")
                raise RuntimeError("abort")
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            aborted.execute("SELECT 1")
        with rig.corps._db() as check:
            assert check.execute("SELECT COUNT(*) FROM close_probe").fetchone()[0] == 0
    finally:
        asyncio.run(rig.corps.stop_all())
