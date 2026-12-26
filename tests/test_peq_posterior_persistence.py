"""Stage-one: the mounted saved-chat watcher retains PEQ's actual posterior privately.

No model calls or hardware. The real PEQ inference engine and real watcher are used.
"""
from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

import pytest

from modules import peq_integration as pi
from modules.peq_broker import PEQObservation
from modules.peq_observer import person_folder
from tests.test_peq_observer import _room
from tests.test_peq_observer_pubpartner_page import _say, _spine

ROOT = Path(__file__).resolve().parents[1]


def _folder(data_dir, uid):
    return data_dir / "peq" / "people" / person_folder(uid)


async def _wait_for(path, *, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.is_file():
            return
        await asyncio.sleep(0.05)
    pytest.fail(f"watcher did not retain {path.name}")


def _start(monkeypatch, data_dir):
    monkeypatch.setattr(pi, "_broker", None)
    assert pi.start_for_host(ROOT / "modules")
    observer = pi.start_observer(data_dir)
    assert observer is not None
    return observer, pi.get_broker()


def test_saved_chat_reaches_internal_posterior_storage(monkeypatch, tmp_path):
    # The real private-turn writer and normal saved-room log are the inputs.
    # The observer starts with an empty history; the inference engine is real.
    spine = _spine(tmp_path)
    uid = "posterior-private-account"
    private_words = "I am thrilled about my private watercolor project"
    public_words = "I am frustrated that the public microphone broke"

    async def run():
        observer, broker = _start(monkeypatch, tmp_path)
        received = []
        broker.subscribe_jeremy(received.append)
        try:
            await asyncio.to_thread(_say, spine, private_words, uid, "private-session")
            _room(tmp_path / "logs" / "posterior-room.jsonl", uid, public_words, time.time())
            folder = _folder(tmp_path, uid)
            await _wait_for(folder / "posterior-private.json")
            await _wait_for(folder / "posterior-room.json")
            # The actual computed distributions remain behind the broker wall.
            private = json.loads((folder / "posterior-private.json").read_text())
            room = json.loads((folder / "posterior-room.json").read_text())
            assert private["source"] == "observer:pubpartner_page"
            assert room["source"] == "observer:room_log"
            assert private["scope"] == "private" and room["scope"] == "room"
            for record in (private, room):
                assert record["schema"] == "pubcast.peq.posterior.v1"
                assert set(record["posterior_distribution"]) == set(broker._peq.state_engine.STATES)
                assert sum(record["posterior_distribution"].values()) == pytest.approx(1.0, abs=0.00001)
                text = json.dumps(record)
                for value in (uid, private_words, public_words, "private-session", "posterior-room"):
                    assert value not in text
            assert private["posterior_distribution"] != room["posterior_distribution"]
            assert not (_folder(tmp_path, "other-account") / "posterior-private.json").exists()
            from modules.pubpartner_memory_map import build_memory_map
            catalog = build_memory_map(tmp_path)
            entry = next(s for s in catalog["stores"] if s["id"] == "peq")
            assert entry["counts"]["posterior_private"] == 1
            assert entry["counts"]["posterior_room"] == 1
            assert entry["ok"] is True
            assert "posterior_distribution" not in json.dumps(catalog)
            assert private_words not in json.dumps(catalog)
            assert public_words not in json.dumps(catalog)
            assert uid not in json.dumps(catalog)
            assert received
            assert all("posterior_distribution" not in s.to_dict() for s in received)
            assert "posterior_distribution" not in broker.current_signal(uid).to_dict()
            assert "posterior_distribution" not in json.dumps(broker.stats())
        finally:
            await observer.stop()
    asyncio.run(run())


def test_restart_retains_newer_posterior_and_never_fabricates_a_record(monkeypatch, tmp_path):
    uid = "restart-account"
    folder = _folder(tmp_path, uid)
    path = folder / "posterior-private.json"

    async def run():
        observer, broker = _start(monkeypatch, tmp_path)
        try:
            signal = await broker.submit(PEQObservation(subject_id=uid, source="observer:pubpartner_page",
                text="I am excited", context={"observed_at": 100.0}))
            assert signal.confidence > 0
            assert path.is_file(), "normal real PEQ assessment was not persisted"
            initial = path.read_bytes()
        finally:
            await observer.stop()
        # A new actual engine and watcher instance, same persisted data folder.
        observer, broker = _start(monkeypatch, tmp_path)
        try:
            assert broker.current_signal(uid) is None  # no stale signal replay to consumers
            await broker.submit(PEQObservation(subject_id=uid, source="observer:pubpartner_page",
                text="I am sad", context={"observed_at": 99.0}))
            assert path.read_bytes() == initial, "older observation overwrote the restored newer record"
            await broker.submit(PEQObservation(subject_id=uid, source="observer:pubpartner_page",
                text="I am sad", context={"observed_at": 101.0}))
            current = json.loads(path.read_bytes())
            assert current["observed_at"] == 101.0
            assert path.read_bytes() != initial
            # Unknown callers and missing timestamps are not persisted as trusted watcher evidence.
            await broker.submit(PEQObservation(subject_id="untrusted", source="unverified", text="I am sad",
                context={"observed_at": 102.0}))
            await broker.submit(PEQObservation(subject_id="missing-time", source="observer:pubpartner_page",
                text="I am sad"))
            assert not (_folder(tmp_path, "untrusted") / "posterior-private.json").exists()
            assert not (_folder(tmp_path, "missing-time") / "posterior-private.json").exists()
        finally:
            await observer.stop()
    asyncio.run(run())


def test_damaged_posterior_is_preserved_and_reported_without_contents(monkeypatch, tmp_path):
    from modules.pubpartner_memory_map import build_memory_map

    uid = "damaged-private-account"
    path = _folder(tmp_path, uid) / "posterior-private.json"
    path.parent.mkdir(parents=True)
    damaged = b'{"private_damaged_contents": "private-sensitive-token"}'
    path.write_bytes(damaged)

    async def run():
        observer, broker = _start(monkeypatch, tmp_path)
        try:
            signal = await broker.submit(PEQObservation(subject_id=uid, source="observer:pubpartner_page",
                text="I am sad", context={"observed_at": 101.0}))
            assert signal.confidence > 0
            assert path.read_bytes() == damaged
            report = build_memory_map(tmp_path)
            entry = next(s for s in report["stores"] if s["id"] == "peq")
            assert entry["counts"]["posterior_private"] == 0
            assert entry["ok"] is False
            assert "posterior_private: 1 damaged record(s) skipped" in entry["problems"]
            assert "private-sensitive-token" not in json.dumps(report)
            assert uid not in json.dumps(report)
        finally:
            await observer.stop()
    asyncio.run(run())
