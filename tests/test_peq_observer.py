"""PEQ watches the saved chat (modules/peq_observer.py). Owner's design, 2026-12-01: nothing hands PEQ chat;
it observes the chat that is happening, can go back through it, and keeps its own notes."""
from __future__ import annotations

import asyncio
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, List

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "modules") not in sys.path:
    sys.path.append(str(ROOT / "modules"))

from modules.peq_observer import PEQObserver, caps_ratio, measure, person_folder, punctuation_intensity  # noqa: E402


class FakeBroker:
    """Records what the watcher submits; answers with a plain signal-shaped object."""

    def __init__(self) -> None:
        self.seen: List[Any] = []

    async def submit(self, obs):
        self.seen.append(obs)

        class _Signal:
            care_level, response_posture, confidence, is_uncertain = 0, "respond_normally", 0.5, False

        return _Signal()


def _room(path: Path, user: str, text: str, t: float, **extra) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"message_id": f"m{t}", "t": t, "room": path.stem, "user": user, "user_id": user, "text": text, **extra}
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row) + "\n")


def _scan(observer: PEQObserver) -> int:
    return asyncio.run(observer.scan_once())


def _observer(tmp_path: Path, broker=None, **kw) -> PEQObserver:
    return PEQObserver(tmp_path, broker or FakeBroker(), min_samples=kw.pop("min_samples", 3), **kw)


def test_nothing_is_handed_to_peq_it_reads_what_was_saved(tmp_path):
    broker = FakeBroker()
    obs = _observer(tmp_path, broker)
    obs._prime()                                     # an empty data folder
    log = tmp_path / "logs" / "lobby.jsonl"
    _room(log, "josie", "hello there", 1.0)
    _room(log, "sam", "hi", 2.0)
    assert _scan(obs) == 2
    assert [o.subject_id for o in broker.seen] == ["josie", "sam"]
    assert broker.seen[0].text == "hello there"
    assert broker.seen[0].context["room"] == "lobby"


def test_a_half_written_line_waits_for_its_newline(tmp_path):
    broker = FakeBroker()
    obs = _observer(tmp_path, broker)
    obs._prime()
    log = tmp_path / "logs" / "lobby.jsonl"
    log.parent.mkdir(parents=True)
    whole = json.dumps({"t": 1.0, "room": "lobby", "user_id": "josie", "text": "finished thought"})
    log.write_bytes(whole[:25].encode())
    assert _scan(obs) == 0
    with log.open("ab") as handle:
        handle.write(whole[25:].encode() + b"\n")
    assert _scan(obs) == 1
    assert broker.seen[0].text == "finished thought"


def test_characters_system_lines_and_assistant_lines_are_never_read_as_a_person(tmp_path):
    broker = FakeBroker()
    obs = _observer(tmp_path, broker, skip_user=lambda uid: uid == "bot_pete")
    obs._prime()
    log = tmp_path / "logs" / "lobby.jsonl"
    _room(log, "bot_pete", "I am a bot", 1.0)
    _room(log, "jeremy", "welcome", 2.0, system=True)
    _room(log, "josie", "a person", 3.0)
    alex = tmp_path / "pub_partner_chat" / "s1_josie.jsonl"
    alex.parent.mkdir(parents=True)
    alex.write_text(json.dumps({"direction": "assistant", "ts": 4.0, "text": "Alex speaking"}) + "\n", encoding="utf-8")
    assert _scan(obs) == 1
    assert [o.text for o in broker.seen] == ["a person"]


def test_alex_chat_and_room_chat_are_the_same_person_when_the_line_names_them(tmp_path):
    broker = FakeBroker()
    obs = _observer(tmp_path, broker)
    obs._prime()
    _room(tmp_path / "logs" / "lobby.jsonl", "josie", "in the room", 1.0)
    alex = tmp_path / "pub_partner_chat" / "s1_josie.jsonl"
    alex.parent.mkdir(parents=True)
    alex.write_text(json.dumps({"direction": "user", "ts": 2.0, "user_id": "josie", "message": "to Alex"}) + "\n", encoding="utf-8")
    assert _scan(obs) == 2
    assert {o.subject_id for o in broker.seen} == {"josie"}
    assert broker.seen[1].recent_text == ["in the room"]          # one history across both places
    assert {o.source for o in broker.seen} == {"observer:room_log", "observer:pub_partner"}


def test_going_back_builds_history_without_assessing_anything_again(tmp_path):
    log = tmp_path / "logs" / "lobby.jsonl"
    for i in range(5):
        _room(log, "josie", f"earlier line {i}", float(i))
    broker = FakeBroker()
    obs = _observer(tmp_path, broker)
    obs._prime()
    assert broker.seen == []                                      # nothing replayed
    assert obs.recent("josie") == [f"earlier line {i}" for i in range(5)]
    _room(log, "josie", "a new line", 10.0)
    assert _scan(obs) == 1
    assert broker.seen[0].recent_text[-1] == "earlier line 4"     # PEQ is given what came before


def test_the_usual_is_withheld_until_it_has_enough_lines_then_used(tmp_path):
    broker = FakeBroker()
    obs = _observer(tmp_path, broker, min_samples=4)
    obs._prime()
    log = tmp_path / "logs" / "lobby.jsonl"
    for i in range(6):
        _room(log, "josie", f"calm quiet line number {i}", float(i))
    _scan(obs)
    assert [bool(o.baseline) for o in broker.seen] == [False, False, False, False, True, True]
    assert broker.seen[-1].baseline["capitalization_ratio"] == pytest.approx(0.0, abs=1e-9)


def test_a_shouting_line_is_measured_against_that_persons_own_usual(tmp_path):
    """The point of the design: a calm person suddenly in capitals is evidence; the same capitals from someone who
    always writes that way are not. PEQ is given the person's usual and so compares like with like."""
    from cre_eq.models import ObservationPacket
    from modules.peq_broker import PEQBroker
    from peq.models import EvidenceDomain

    broker = PEQBroker(None)
    if broker._peq is None:
        pytest.skip("PEQ engine not importable here")
    obs = _observer(tmp_path, broker, min_samples=4)
    obs._prime()
    log = tmp_path / "logs" / "lobby.jsonl"
    for i in range(6):
        _room(log, "calm", f"just a quiet note about the weather today {i}", float(i))
    _scan(obs)
    line = "OH MY GOD IT WORKED!!!"
    calm_person = obs._person("calm").baseline(4)
    packet = lambda baseline: ObservationPacket(subject_id="x", is_primary_user=True, text=line,
                                                baseline=PEQBroker._baseline_from(baseline, __import__("cre_eq.models", fromlist=["Baseline"]).Baseline))
    with_usual = broker._peq.state_engine.assess(packet(calm_person)) if hasattr(broker._peq, "state_engine") else None
    if with_usual is None:
        pytest.skip("PEQ system does not expose its state engine under a known name")
    without = broker._peq.state_engine.assess(packet({}))
    states = broker._peq.state_engine.STATES
    active = lambda c: any(abs(c.effective_weight(st)) > 0 for st in states)
    domains_with = {c.domain for c in with_usual.contributions if active(c)}
    domains_without = {c.domain for c in without.contributions if active(c)}
    assert EvidenceDomain.INDIVIDUAL_BASELINE in domains_with
    assert EvidenceDomain.INDIVIDUAL_BASELINE not in domains_without


def test_a_truncated_file_is_read_again_from_the_start_and_damage_is_counted_not_fatal(tmp_path):
    broker = FakeBroker()
    obs = _observer(tmp_path, broker)
    obs._prime()
    log = tmp_path / "logs" / "lobby.jsonl"
    _room(log, "josie", "first", 1.0)
    log.open("a", encoding="utf-8").write("{this is not json\n")
    _room(log, "josie", "second", 2.0)
    assert _scan(obs) == 2
    assert obs.skipped_lines == 1
    log.write_text("", encoding="utf-8")
    _room(log, "josie", "after rotation", 3.0)
    assert _scan(obs) == 1
    assert broker.seen[-1].text == "after rotation"


def test_its_own_notes_survive_a_restart_and_hold_no_chat_text(tmp_path):
    broker = FakeBroker()
    first = _observer(tmp_path, broker, min_samples=2)
    first._prime()
    log = tmp_path / "logs" / "lobby.jsonl"
    for i in range(3):
        _room(log, "josie", f"private words number {i}", float(i))
    _scan(first)
    folder = tmp_path / "peq" / "people" / person_folder("josie")
    assert (folder / "state.json").is_file() and (folder / "notes.jsonl").is_file()
    notes = (folder / "notes.jsonl").read_text(encoding="utf-8")
    assert "private words" not in notes and "josie" not in notes
    assert len(first.notes("josie")) == 3

    second = _observer(tmp_path, FakeBroker(), min_samples=2)
    second._prime()
    assert second._person("josie").lines_seen == 3                 # the usual was remembered, not rebuilt from nothing
    assert second._person("josie").baseline(2) != {}


def test_measurements_match_the_ones_peq_itself_uses():
    """The usual only means something if it is measured exactly as PEQ measures the current line."""
    from cre_eq.engine import ObservationExtractor
    for text in ("", "hello", "HELLO!!!", "what?! no way... WOW", "mixed Case words?"):
        assert caps_ratio(text) == pytest.approx(ObservationExtractor._caps_ratio(text))
        assert punctuation_intensity(text) == pytest.approx(ObservationExtractor._punctuation_intensity(text))
    assert measure("a b c")["avg_message_words"] == 3.0
    assert all(math.isfinite(v) for v in measure("x").values())


_HOST_SCRIPT = r"""
import json, os, sys, time
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "modules"))
from pathlib import Path
from fastapi.testclient import TestClient
import main
import modules.peq_integration as peq_integration

out = {}
with TestClient(main.app, raise_server_exceptions=False):
    observer = getattr(main.app.state, "peq_observer", None)
    out["started"] = observer is not None
    if observer is not None:
        broker = peq_integration.get_broker()
        log = Path(main.DATA_DIR) / "logs" / "peq_watch_test.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps({"t": time.time(), "room": "peq_watch_test", "user_id": "peq_watch_person",
                                     "text": "so happy it finally works"}) + "\n")
        for _ in range(150):
            if broker.current_signal("peq_watch_person") is not None:
                break
            time.sleep(0.1)
        out["signal"] = broker.current_signal("peq_watch_person") is not None
        out["recent"] = observer.recent("peq_watch_person")
        out["running"] = observer._task is not None
stopped = getattr(main.app.state, "peq_observer", None)
out["stopped_with_host"] = stopped is not None and stopped._task is None
print("RESULT " + json.dumps(out))
"""


def test_the_real_host_starts_the_watcher_and_a_saved_line_reaches_peq_with_nobody_delivering_it(tmp_path):
    """Boot the actual host in its own process (a host only starts up once per process). Write a line to a room log the
    way the hub saves it, touching no host code. PEQ gets it."""
    import os
    import subprocess
    env = dict(os.environ, PUBCAST_DATA_DIR=str(tmp_path))
    done = subprocess.run([sys.executable, "-c", _HOST_SCRIPT], cwd=str(ROOT), env=env, capture_output=True,
                          text=True, timeout=240)
    line = next((l for l in done.stdout.splitlines() if l.startswith("RESULT ")), None)
    assert line is not None, f"the host did not finish booting:\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}"
    out = json.loads(line[len("RESULT "):])
    assert out["started"], "the host did not start PEQ's watcher"
    assert out["running"] and out["signal"], out
    assert out["recent"] == [] or out["recent"] == ["so happy it finally works"]
    assert out["stopped_with_host"], "the watcher was not stopped with the host"


def test_start_and_stop_in_a_running_loop(tmp_path):
    async def go():
        broker = FakeBroker()
        obs = PEQObserver(tmp_path, broker, poll_seconds=0.05)
        obs.start()
        _room(tmp_path / "logs" / "lobby.jsonl", "josie", "live line", time.time())
        for _ in range(60):
            if broker.seen:
                break
            await asyncio.sleep(0.05)
        await obs.stop()
        return broker.seen

    seen = asyncio.run(go())
    assert [o.text for o in seen] == ["live line"]
