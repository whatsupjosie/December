"""DECISION-2026-12-01-VDI-CHAT: people's chat as one extra input to the installed VDI.

Numbers below were worked out by hand from the installed engine's own formulas
(see the comments), not copied from a run.
"""
import asyncio
import hashlib
import time
from pathlib import Path
from unittest.mock import Mock
from types import SimpleNamespace

import pytest

from modules import vdi_chat_input as vci
from modules.evo.evo_integration import EVOOrchestrator
from modules.evo.vdi_engine import VDIEngine, VDISignals

ROOT = Path(__file__).resolve().parents[1]

# Default VDISignals through the installed engine, by hand:
#   audience .45 (x .40), audio .25 (x .25), session .35 (x .20), performer .32 (x .15)
#   = .18 + .0625 + .07 + .048 = .3605
DEFAULT_RAW = 0.3605


@pytest.fixture(autouse=True)
def _fresh_input(monkeypatch):
    for name in ("PUBCAST_VDI_CHAT", "PUBCAST_VDI_CHAT_WEIGHT"):
        monkeypatch.delenv(name, raising=False)
    vci.reset_input()
    yield
    vci.reset_input()


# ── the parked engine came in unchanged ──────────────────────────────────────

def test_the_chat_engine_is_the_parked_file_byte_for_byte():
    data = (ROOT / "modules" / "vdi_chat_engine.py").read_bytes().replace(b"\r\n", b"\n")
    blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    assert blob == "6e13c184d2b816afee25d0847672a6b30d930a43"      # parts-assembly 7e5b6d0, modules/vdi_engine.py


# ── the installed engine: unchanged without chat, a weighted share with it ───

def test_without_chat_the_installed_vdi_gives_the_same_number_it_always_did():
    assert VDIEngine().update(VDISignals()).vdi_score == DEFAULT_RAW
    # a weight set but no chat heard: still exactly the old number
    heard_nothing = VDIEngine(chat_weight=0.2).update(VDISignals(chat_score=None))
    assert heard_nothing.vdi_score == DEFAULT_RAW
    assert heard_nothing.chat_score is None and heard_nothing.chat_weight == 0.0
    # chat present but weight 0 (the engine's default): ignored
    ignored = VDIEngine().update(VDISignals(chat_score=0.9))
    assert ignored.vdi_score == DEFAULT_RAW and ignored.chat_score is None


def test_with_chat_the_weight_share_comes_from_chat():
    report = VDIEngine(chat_weight=0.2).update(VDISignals(chat_score=0.9))
    assert report.vdi_score == pytest.approx(0.4684, abs=1e-9)         # .3605 x .8 + .9 x .2
    assert report.chat_score == 0.9 and report.chat_weight == 0.2
    assert report.dominant_signal == "chat"                            # |.9 - .5| beats every other component
    over = VDIEngine(chat_weight=0.2).update(VDISignals(chat_score=7.0))
    assert over.chat_score == 1.0 and over.vdi_score == pytest.approx(0.4884, abs=1e-9)


# ── the adapter ──────────────────────────────────────────────────────────────

def test_only_real_lines_from_real_speakers_count():
    chat = vci.ChatVDIInput()
    assert chat.observe("", "hello") is False
    assert chat.observe("anon", "hello") is False
    assert chat.observe("josie", "   ") is False
    assert chat.observe("josie", None) is False
    assert chat.score() is None                                        # nothing heard yet
    assert chat.observe("josie", "hello everyone") is True
    assert chat.snapshot()["people_heard"] == 1


def test_recent_chatters_are_counted_where_the_engine_alone_reads_zero():
    chat = vci.ChatVDIInput()
    for i in range(5):
        chat.observe(f"u{i}", "this is great, love it")
    assert chat.snapshot()["recent_chatters"] == 5
    assert chat.engine.get_vdi().active_users == 0                     # why the donor read 0 while five people chatted


def test_score_is_a_number_in_range_while_chat_is_recent_and_none_when_it_is_not():
    chat = vci.ChatVDIInput()
    chat.observe("a", "hello there", timestamp=time.time())
    value = chat.score()
    assert isinstance(value, float) and 0.0 <= value <= 1.0
    old = vci.ChatVDIInput()
    old.observe("a", "hello there", timestamp=time.time() - 120.0)       # beyond the one-minute window
    assert old.score() is None


def test_bond_strength_is_the_engines_default_for_an_unknown_audience():
    chat = vci.ChatVDIInput()
    chat.observe("a", "hello there")
    chat.score()
    assert chat.snapshot()["last_cbs"] == 0.2                           # no session records were invented


def test_reading_the_snapshot_does_not_move_the_engine():
    chat = vci.ChatVDIInput()
    chat.observe("a", "hello there")
    chat.score()
    before = chat.engine._lai_computer._lai_smoothed
    for _ in range(5):
        chat.snapshot()
    assert chat.engine._lai_computer._lai_smoothed == before
    assert chat.snapshot()["decision"] == vci.DECISION_ID


def test_people_not_heard_for_ten_minutes_drop_off_the_recent_list():
    chat = vci.ChatVDIInput()
    chat.observe("a", "hello", timestamp=time.time() - 700.0)
    chat.observe("b", "hello", timestamp=time.time())
    assert chat.snapshot()["recent_chatters"] == 1


# ── the switches ─────────────────────────────────────────────────────────────

def test_on_unless_switched_off(monkeypatch):
    assert vci.enabled() is True
    for off in ("0", "off", "False", "no", " OFF "):
        monkeypatch.setenv("PUBCAST_VDI_CHAT", off)
        assert vci.enabled() is False, off
    monkeypatch.setenv("PUBCAST_VDI_CHAT", "1")
    assert vci.enabled() is True


def test_weight_default_override_and_bad_values(monkeypatch):
    assert vci.weight() == 0.20
    monkeypatch.setenv("PUBCAST_VDI_CHAT_WEIGHT", "0.35")
    assert vci.weight() == 0.35
    monkeypatch.setenv("PUBCAST_VDI_CHAT_WEIGHT", "0")
    assert vci.weight() == 0.0                                          # 0 is allowed: chat is heard but counts for nothing
    for bad in ("abc", "2", "-1", "1.01"):
        monkeypatch.setenv("PUBCAST_VDI_CHAT_WEIGHT", bad)
        assert vci.weight() == 0.20, bad


# ── the chat callback wrapper ────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_the_original_callback_runs_first_and_its_result_is_kept():
    order = []
    chat = vci.ChatVDIInput()
    real_observe = chat.observe
    chat.observe = lambda *a, **k: (order.append("vdi"), real_observe(*a, **k))[1]

    async def original(payload):
        order.append("original")
        return "kept"

    seen = vci.make_chat_observer(original, chat_input=chat)
    assert await seen({"user_id": "josie", "text": "hello", "room": "r"}) == "kept"
    assert order == ["original", "vdi"]
    # a plain (non-async) original works too
    assert await vci.make_chat_observer(lambda p: 7, chat_input=chat)({"user_id": "x", "text": "hi"}) == 7


@pytest.mark.asyncio
async def test_bots_are_never_read_as_the_audience():
    chat = vci.ChatVDIInput()
    seen = vci.make_chat_observer(None, skip_user=lambda uid: uid == "bot-1", chat_input=chat)
    await seen({"user_id": "bot-1", "text": "I am a character speaking", "room": "r"})
    await seen({"user_id": "josie", "text": "hello", "room": "r"})
    await seen({"user": "friend", "text": "hi", "room": "r"})           # the older key name
    snap = chat.snapshot()
    assert snap["people_heard"] == 2 and snap["recent_chatters"] == 2


@pytest.mark.asyncio
async def test_a_failure_in_the_vdi_never_breaks_chat():
    broken = SimpleNamespace(observe=Mock(side_effect=RuntimeError("boom")))
    seen = vci.make_chat_observer(lambda p: "still delivered", chat_input=broken)
    assert await seen({"user_id": "josie", "text": "hello"}) == "still delivered"
    assert broken.observe.called


# ── the EVO orchestrator ─────────────────────────────────────────────────────

def _performer(orchestrator):
    from modules.evo.prosody_engine import EmotionalState
    orchestrator.facial_orchestrator.tick = Mock(return_value=SimpleNamespace(
        performer_state=EmotionalState(valence=0.6, arousal=0.4, tension_score=0.3),
        audience_signals=VDISignals(),
    ))


@pytest.mark.asyncio
async def test_a_tick_takes_chat_in_when_chat_was_heard_and_ignores_a_quiet_room():
    chat = vci.ChatVDIInput()
    for i in range(3):
        chat.observe(f"u{i}", "wow that was amazing")
    with_chat = EVOOrchestrator()
    _performer(with_chat)
    with_chat.attach_chat_input(chat, 0.2)
    tick = await with_chat.tick("hello", performer_frame=object())
    assert tick.vdi_report.chat_score is not None and tick.vdi_report.chat_weight == 0.2

    quiet = EVOOrchestrator()
    _performer(quiet)
    quiet.attach_chat_input(vci.ChatVDIInput(), 0.2)                    # attached, nobody has spoken
    plain = EVOOrchestrator()
    _performer(plain)                                                   # never attached
    quiet_tick = await quiet.tick("hello", performer_frame=object())
    plain_tick = await plain.tick("hello", performer_frame=object())
    assert quiet_tick.vdi_report.chat_score is None
    assert quiet_tick.vdi_report.vdi_score == plain_tick.vdi_report.vdi_score == DEFAULT_RAW


def test_a_manual_injection_means_exactly_what_was_injected():
    chat = vci.ChatVDIInput()
    chat.observe("a", "wow that was amazing")
    orchestrator = EVOOrchestrator()
    orchestrator.attach_chat_input(chat, 0.2)
    report = orchestrator.inject_signals(VDISignals())
    assert report.chat_score is None and report.vdi_score == DEFAULT_RAW


def test_the_status_shows_the_chat_input_only_when_it_is_attached():
    orchestrator = EVOOrchestrator()
    assert "chat_vdi" not in orchestrator.get_current_state()
    orchestrator.attach_chat_input(vci.ChatVDIInput(), 0.2)
    shown = orchestrator.get_current_state()["chat_vdi"]
    assert shown["decision"] == vci.DECISION_ID and shown["weight"] == 0.2 and shown["in_last_report"] is False


# ── the real host ────────────────────────────────────────────────────────────
# Each boot is its own process with its own temporary data folder: two boots in
# one process share leftover state, and a boot on the repo's own data folder
# rewrites the tracked Alex vessel file.

_BOOT = """
import json
from fastapi.testclient import TestClient
import main
from modules import vdi_chat_input as v
with TestClient(main.app, raise_server_exceptions=False) as c:
    o = main.evo_orchestrator
    st = c.get("/api/evo/status").json()
    print("VDI_RESULT:" + json.dumps({
        "callback_module": main.hub.on_chat_callback.__module__,
        "shared_input_attached": bool(o is not None and o.chat_vdi_input is v.get_input()),
        "has_input": bool(o is not None and o.chat_vdi_input is not None),
        "weight": None if o is None else o.vdi_engine.chat_weight,
        "status_decision": (st.get("chat_vdi") or {}).get("decision"),
    }))
"""


def _boot_host(tmp_path, **env):
    import json, os, subprocess, sys
    full = {**os.environ, "PUBCAST_DATA_DIR": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"}
    for name in ("PUBCAST_VDI_CHAT", "PUBCAST_VDI_CHAT_WEIGHT"):
        full.pop(name, None)
    full.update(env)
    run = subprocess.run([sys.executable, "-c", _BOOT], cwd=ROOT, env=full, capture_output=True, text=True, timeout=240)
    lines = [l for l in run.stdout.splitlines() if l.startswith("VDI_RESULT:")]
    assert lines, run.stdout[-1500:] + run.stderr[-1500:]
    return json.loads(lines[-1][len("VDI_RESULT:"):])


def test_the_host_wires_chat_into_the_vdi_and_shows_it_on_the_status_route(tmp_path):
    shown = _boot_host(tmp_path)
    assert shown["callback_module"] == "modules.vdi_chat_input"
    assert shown["shared_input_attached"] is True
    assert shown["weight"] == 0.20
    assert shown["status_decision"] == vci.DECISION_ID


def test_the_host_leaves_chat_out_of_the_vdi_when_switched_off(tmp_path):
    shown = _boot_host(tmp_path, PUBCAST_VDI_CHAT="off")
    assert shown["callback_module"] != "modules.vdi_chat_input"
    assert shown["has_input"] is False
    assert shown["weight"] == 0.0
    assert shown["status_decision"] is None


def test_the_host_takes_the_weight_from_its_switch(tmp_path):
    shown = _boot_host(tmp_path, PUBCAST_VDI_CHAT_WEIGHT="0.35")
    assert shown["weight"] == 0.35
