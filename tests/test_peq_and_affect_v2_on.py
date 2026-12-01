"""Alex's EQ is on in the host (2026-12-01, the owner's word: "Turn them both on"): PEQ and affect v2.

What is checked: the real PEQ engine loads from the host's path handling, the chat observer reads people and not bots,
characters receive only the thin care whisper, the off switches restore the old behaviour, and the parts that stay off
(the unauthenticated /api/peq routes, the hub broadcast) are off. Mock provider only; no model file is needed or used."""
from __future__ import annotations

import asyncio
import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def pi(monkeypatch):
    from modules import peq_integration
    monkeypatch.setattr(peq_integration, "_broker", None)
    monkeypatch.delenv("PUBCAST_PEQ", raising=False)
    path_before = list(sys.path)
    yield peq_integration
    sys.path[:] = path_before
    for name in [n for n in sys.modules if n == "peq" or n.startswith("peq.") or n == "cre_eq" or n.startswith("cre_eq.")]:
        sys.modules.pop(name, None)


def test_peq_is_on_unless_switched_off(pi, monkeypatch):
    assert pi.enabled() is True
    for off in ("0", "off", "OFF", "false", "No"):
        monkeypatch.setenv("PUBCAST_PEQ", off)
        assert pi.enabled() is False, off
    monkeypatch.setenv("PUBCAST_PEQ", "1")
    assert pi.enabled() is True


def test_the_real_engine_loads_with_the_modules_folder_at_the_end_of_the_path(pi):
    assert pi.start_for_host(ROOT / "modules") is True
    assert pi.get_broker().stats()["peq_available"] is True
    assert str(ROOT / "modules") in sys.path
    assert sys.path[0] != str(ROOT / "modules")                        # never the front, so nothing in it can shadow anything


def test_without_the_folder_it_runs_degraded_and_says_so(pi, monkeypatch):
    monkeypatch.setitem(sys.modules, "peq", None)                       # makes `import peq` fail
    assert pi.init_peq(None) is False
    sig = pi.get_broker().current_signal("nobody")
    assert sig is None or sig.care_level == 0


def test_observer_reads_people_not_bots_and_never_blocks_the_original_callback(pi):
    pi.start_for_host(ROOT / "modules")
    seen = []

    async def original(payload):
        seen.append(payload["user_id"])
        return "kept"

    async def run():
        obs = pi.make_chat_observer(original, skip_user=lambda uid: uid.startswith("bot:"))
        out = await obs({"user_id": "josie", "text": "we nailed the show tonight", "room": "bar"})
        await obs({"user_id": "bot:alex", "text": "I am a character speaking", "room": "bar"})
        await obs({"user_id": "anon", "text": "hello", "room": "bar"})
        await asyncio.sleep(0.2)                                       # the observations run as background tasks
        return out

    assert asyncio.run(run()) == "kept"
    assert seen == ["josie", "bot:alex", "anon"]                      # every line still reaches the original callback, first
    broker = pi.get_broker()
    assert broker.current_signal("josie") is not None
    assert broker.current_signal("bot:alex") is None                  # a character's own line is never read as a person's state
    assert broker.current_signal("anon") is None


def test_enrich_adds_only_the_thin_whisper_and_is_plain_without_a_signal(pi, tmp_path):
    from modules.jeremy_cricket import CricketKeeper
    pi.start_for_host(ROOT / "modules")

    async def run():
        keeper = CricketKeeper(data_dir=tmp_path / "j")
        await keeper.init()
        cricket = await keeper.get("room_x")
        history = [{"role": "user", "text": "hi"}]
        plain = await cricket.enrich_context("hi", history)
        no_signal = await pi.peq_enrich(cricket, "hi", history, user_id="stranger")
        assert no_signal == plain                                       # identical when PEQ has no signal for this person
        from modules.peq_broker import PEQObservation
        await pi.get_broker().submit(PEQObservation(subject_id="josie", source="hub", text="we nailed the show tonight", context={}))
        with_signal = await pi.peq_enrich(cricket, "hi", history, user_id="josie")
        return plain, with_signal

    plain, with_signal = asyncio.run(run())
    assert len(with_signal) == len(plain) + 1
    whisper = with_signal[0]["text"]
    assert whisper.startswith("=== Emotional context (do not reference directly) ===")
    assert "Emotional posture for this user:" in whisper
    for internal in ("posterior", "hypothesis", "PTSD", "evidence", "psychosis", "trauma"):
        assert internal.lower() not in whisper.lower()                 # never any clinical internals


def test_affect_v2_is_on_unless_switched_off(monkeypatch):
    import modules.alex_core as ac
    monkeypatch.delenv("PUBCAST_AFFECT_V2", raising=False)
    from modules.affect_context_engine_v2 import AffectContextEngineV2
    assert isinstance(ac._make_affect_engine(), AffectContextEngineV2)
    for off in ("0", "off", "False", "no"):
        monkeypatch.setenv("PUBCAST_AFFECT_V2", off)
        engine = ac._make_affect_engine()
        assert not isinstance(engine, AffectContextEngineV2), off
        assert engine is not None
    monkeypatch.setenv("PUBCAST_AFFECT_V2", "1")
    assert isinstance(ac._make_affect_engine(), AffectContextEngineV2)


def test_affect_v2_without_its_model_reads_like_the_standard_engine_and_downloads_nothing(monkeypatch, tmp_path):
    monkeypatch.setenv("PUBCAST_MODELS_DIR", str(tmp_path))            # an empty folder: no model file
    from modules.affect_context_engine_v2 import AffectContextEngineV2
    out = AffectContextEngineV2().evaluate("my dad died last week", "u-eq-on", "s", ts=1000.0)
    assert out is not None
    assert list(tmp_path.iterdir()) == []                              # nothing was written or fetched


def test_the_host_runs_with_peq_on_and_the_open_routes_are_not_mounted(monkeypatch):
    from fastapi.testclient import TestClient
    import main
    import modules.peq_integration as peq_integration
    with TestClient(main.app, raise_server_exceptions=False) as c:
        broker = peq_integration.get_broker()
        assert broker is not None and broker.stats()["peq_available"] is True
        assert c.get("/api/peq/health").status_code in (404, 401, 403)          # the unauthenticated router stays unmounted
        assert c.get("/api/peq/signal/josie").status_code in (404, 401, 403)
        assert c.post("/api/peq/observe", json={"subject_id": "x", "text": "hi"}).status_code in (404, 401, 403, 405)


def test_nothing_broadcasts_a_persons_signal_to_the_hub(pi):
    pi.start_for_host(ROOT / "modules")
    assert pi.get_broker().stats()["total_subscribers"] == 0           # attach_hub_push was never called
