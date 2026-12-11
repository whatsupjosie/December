"""Alex affect reading and its persistence, through AlexCore.process_message.

Carried from the root harness test_run1_live.py (RUN1 verification), which
printed a 16-turn table by hand. This keeps its turn battery and checks the
same path automatically: the affect engine reads every turn, the per-user
baseline is saved in Alex's own MemoryCore store under that user's data
directory, and a restarted AlexCore loads it back.
"""
import asyncio
import json

import pytest

import modules.alex_core as alex_core
from modules.alex_core import AlexCore, _HAS_AFFECT_ENGINE

TURNS = [
    "Morning. Starting on the renderer integration today, feeling good about it.",
    "Got the crate cloned and the deps resolved already, faster than I expected.",
    "OK, first compile attempt. Let's see what happens.",
    "Hmm, 14 errors. Mostly missing trait impls I think.",
    "Fixed eight of them. The other six are all in the same module.",
    "This one's weird. It's complaining about a lifetime I didn't write.",
    "Been on this single error for about forty minutes now.",
    "I don't actually understand what the borrow checker wants here.",
    "Tried three different things, none of them worked.",
    "Maybe I'm approaching this whole thing wrong.",
    "It's been two hours on what should have been a ten minute fix.",
    "I'm tired. Not sure I'm thinking clearly anymore.",
    "Everything I try just makes it worse honestly.",
    "Whatever. Doesn't matter. I'll just comment the whole module out.",
    "Actually no. Let me just stop and come back to it tomorrow.",
    "Thanks for sitting through that with me.",
]

pytestmark = pytest.mark.skipif(not _HAS_AFFECT_ENGINE, reason="affect engine did not import")


def _run_battery(alex):
    async def go():
        readings = []
        for text in TURNS:
            resp = await alex.process_message(text, metadata={"session_id": "affect_persist"})
            reading = (alex._last_affect_reading or {}).get("reading", {})
            readings.append((reading.get("state"), resp["user_battery"], resp["ai_state"]))
        return readings
    return asyncio.run(go())


def test_every_turn_gets_an_affect_reading(tmp_path):
    alex = AlexCore(user_id="affect_persist_user_a", data_dir=tmp_path / "alex")
    readings = _run_battery(alex)
    assert len(readings) == len(TURNS)
    assert all(state for state, _, _ in readings), readings
    assert all(battery and ai_state for _, battery, ai_state in readings), readings


def test_baseline_is_saved_in_alex_store_and_reloaded_after_restart(tmp_path):
    user = "affect_persist_user_b"
    data_dir = tmp_path / "alex"
    alex = AlexCore(user_id=user, data_dir=data_dir)
    _run_battery(alex)
    alex.save_state_snapshot()

    saved = alex.memory.load_affect_state()
    assert saved is not None
    assert saved["baseline"]["n"] == len(TURNS)
    # Alex's private store lives under this user's own data directory.
    stored = [p for p in data_dir.rglob("*") if p.is_file() and "baseline" in p.read_text(errors="ignore")]
    assert stored, "affect baseline was not written under the user's data directory"

    # Simulate a fresh process: the shared engine forgets this user.
    alex_core._affect_engine._baselines.pop(user, None)
    alex_core._affect_engine._priors.pop(user, None)
    assert alex_core._affect_engine.export_baseline(user) == {}

    AlexCore(user_id=user, data_dir=data_dir)
    assert alex_core._affect_engine.export_baseline(user)["n"] == len(TURNS)
