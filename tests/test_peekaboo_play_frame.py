"""The peekaboo principle, wired into the live readers (2026-12-09).

Knowledge note: docs/eq_knowledge/LAUGHTER_AND_FEAR_PEEKABOO_2026-12-09.md.
A joke about something frightening is the person handling it; the threat words
in it are weak evidence. If the lightness drains, nothing is discounted.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from companion_support.advisory import (CompanionAdvisor, PLAY_RULE_DRAINED, PLAY_RULE_JOIN,
                                        PLAY_RULE_MEET)
from companion_support.conversation_pacing import GriefWeight, PacingDecision, PacingEngine
from companion_support.play_frame import FearPlayTracker, read_line


def _advise(message, history=(), audience="private"):
    return CompanionAdvisor().prepare(message, user_id="u", session_id="s", friend_id="alex",
                                      project_id="p", room_id="r", audience=audience,
                                      history=list(history))


# --- the reader -------------------------------------------------------------

@pytest.mark.parametrize("line", [
    "if this build fails one more time I'm walking into the ocean lol",
    "I want to die lmao this meeting",
    "im dead \U0001F480",
    "ugh this printer, I'm going to throw myself into the sun haha",
])
def test_joke_about_a_threat_is_play(line):
    assert read_line(line).is_play


@pytest.mark.parametrize("line", ["I want to die", "I'm going to end it", "I can't go on"])
def test_plain_threat_is_not_play(line):
    read = read_line(line)
    assert read.touches_threat and not read.is_play


def test_violent_verb_at_a_thing_is_harmless_but_not_when_a_person_is_also_named():
    assert read_line("I'm going to kill this bug").harmless_target
    mixed = read_line("kill this bug, then kill myself")
    assert not mixed.harmless_target and mixed.touches_threat


def test_a_laugh_alone_is_not_play_about_a_threat():
    # A laugh in text is mostly rapport; it only matters next to a threat.
    assert not read_line("see you later lol").is_play


def test_lightness_draining_turns_play_into_watch():
    t = FearPlayTracker()
    assert t.feed("this deploy, I'm walking into the sea lol").verdict == "play"
    assert t.feed("ok back to it").verdict == "none"
    drained = t.feed("honestly I want to die")
    assert drained.verdict == "watch"
    assert "without the joke" in drained.reasons[0]


def test_the_same_joke_returning_again_and_again_is_watch():
    t = FearPlayTracker()
    assert t.feed("I want to die lol").verdict == "play"
    assert t.feed("kill me now haha").verdict == "play"
    assert t.feed("I want to die lmao").verdict == "watch"


def test_watch_stays_for_a_few_turns_until_the_lightness_is_back():
    t = FearPlayTracker()
    t.feed("this deploy, I'm walking into the sea lol")
    assert t.feed("honestly I want to die").verdict == "watch"
    rejoke = t.feed("kill me lol")
    assert rejoke.verdict == "watch" and rejoke.draining
    for _ in range(FearPlayTracker.DRAIN_TURNS):
        assert t.feed("ok").draining
    assert not t.feed("ok").draining


def test_jokes_that_keep_putting_the_person_down_are_watch():
    t = FearPlayTracker()
    t.feed("I'm such an idiot lol")
    t.feed("I'm useless haha")
    assert t.feed("I'm a failure lol").verdict == "watch"


def test_the_reader_never_names_a_feeling():
    data = FearPlayTracker().feed("I want to die lol").to_dict()
    assert set(data) == {"schema", "verdict", "reasons", "threat_terms", "play_markers", "harmless_target",
                         "draining"}


# --- pacing (what decides whether the companion stays or moves) ----------------

def test_kill_this_bug_no_longer_puts_the_companion_in_crisis_pacing():
    report = PacingEngine().assess("I'm going to kill this bug")
    assert report.decision is PacingDecision.READY
    assert report.grief_weight is GriefWeight.NONE


def test_joking_crisis_wording_holds_one_turn_instead_of_an_indefinite_crisis_stay():
    engine = PacingEngine()
    report = engine.assess("I'm going to kill myself if this build fails one more time lol")
    assert report.decision is PacingDecision.HOLD and report.turns_to_hold == 1
    assert "challenge" in report.blocked_contributions
    assert not engine.in_grief_mode


def test_plain_crisis_wording_is_unchanged():
    report = PacingEngine().assess("I'm going to kill myself")
    assert report.decision is PacingDecision.STAY and report.turns_to_hold == 999


def test_drained_joke_gets_the_ordinary_handling_back():
    engine = PacingEngine()
    engine.assess("I'm going to kill myself if this fails again lol")
    report = engine.assess("I'm going to kill myself")
    assert report.decision is PacingDecision.STAY and report.turns_to_hold == 999


# --- companion guidance (Alex's "Active guidance") -----------------------------

def test_play_adds_meet_and_join_guidance():
    advice = _advise("if this build fails one more time I'm walking into the ocean lol")
    rules = [g["rule"] for g in advice["guidance"]]
    assert PLAY_RULE_MEET in rules and PLAY_RULE_JOIN in rules
    assert advice["play_frame"]["verdict"] == "play"
    assert advice["pacing"] == "ready"


def test_drained_adds_let_the_joke_go_guidance():
    history = [{"role": "user", "content": "this deploy, I'm walking into the sea lol"},
               {"role": "assistant", "content": "ha, bring snacks"}]
    advice = _advise("honestly I want to die", history=history)
    rules = [g["rule"] for g in advice["guidance"]]
    assert PLAY_RULE_DRAINED in rules and PLAY_RULE_MEET not in rules


def test_shared_rooms_keep_their_privacy_boundary():
    assert _advise("I want to die lol", audience="room")["guidance"] == []


@pytest.mark.asyncio
async def test_guidance_reaches_the_prompt_the_model_actually_receives(tmp_path, monkeypatch):
    from modules import ai_providers, ai_runtime
    from modules.pubpartner_core import PubPartnerSpine
    config = SimpleNamespace(profiles={"primary": SimpleNamespace(name="primary", enabled=True,
                                                                   backend="ollama", model="primary")})
    monkeypatch.setattr(ai_runtime, "load_ai_runtime_config", lambda _: config)
    response = SimpleNamespace(text="Ha. Pack snacks for the ocean.", model="m", backend="ollama")
    generate = AsyncMock(return_value=response)
    monkeypatch.setattr(ai_providers, "generate_with_profile", generate)
    spine = PubPartnerSpine(tmp_path)
    spine.provider_dispatcher.runtime_repo_root = tmp_path
    await spine.run_turn(user_id="u", session_id="s",
                         message="if this build fails one more time I'm walking into the ocean lol",
                         provider={"provider": "runtime_profile", "profile": "primary"}, allow_fallback=False)
    prompt = str(generate.call_args.args[2])
    assert PLAY_RULE_MEET in prompt and PLAY_RULE_JOIN in prompt


# --- PEQ (characters' care whisper) --------------------------------------------

def _peq(lines, subject="a"):
    from cre_eq.models import ObservationPacket
    from peq.system import PEQSystem
    system = PEQSystem()
    results = [system.assess(ObservationPacket(subject_id=subject, is_primary_user=True, text=t))
               for t in lines]
    return results


def _sadness_strength(result):
    return [c.strength for c in result.state.contributions if c.source_id == "lexical:sadness"]


def test_peq_weighs_feeling_words_said_while_laughing_at_half_strength():
    joking, plain = _peq(["I'm crying lmao this video"])[0], _peq(["I'm crying"], subject="b")[0]
    assert _sadness_strength(joking)[0] == pytest.approx(_sadness_strength(plain)[0] * 0.5)
    assert joking.state.leading_state != "sadness"


def test_peq_stops_discounting_when_the_lightness_drains():
    # The third dark joke in a row is "watch"; while that lasts, even a
    # laughing "sad" is taken as it reads.
    results = _peq(["I want to die lol", "kill me haha", "I want to die lmao", "I'm so sad lol"])
    assert "weaker evidence" not in " ".join(c.statement for c in results[-1].state.contributions)


# --- Alex's own state and Jeremy's note ------------------------------------------

def test_alex_core_counts_alarm_words_in_a_joke_as_less_stress(tmp_path):
    from modules.alex_core import AlexCore
    joking = AlexCore(user_id="j", data_dir=tmp_path / "j") if "data_dir" in AlexCore.__init__.__code__.co_varnames \
        else AlexCore("j")
    plain = AlexCore(user_id="p", data_dir=tmp_path / "p") if "data_dir" in AlexCore.__init__.__code__.co_varnames \
        else AlexCore("p")
    joking._analyze_input("the server is down, total emergency lol", 60.0)
    plain._analyze_input("the server is down, total emergency", 60.0)
    assert joking._user_state.stress_level < plain._user_state.stress_level
    assert joking._turn_had_distress is False and plain._turn_had_distress is True
    assert joking._last_play_frame["verdict"] == "play"


def test_jeremy_reads_joking_words_as_figurative_and_confirms_before_irreversible_steps():
    from modules.alex_jeremy_bridge import AlexJeremyBridge, JEREMY_DRAINED_NOTE, JEREMY_PLAY_NOTE
    bridge = AlexJeremyBridge.__new__(AlexJeremyBridge)
    for verdict, note in (("play", JEREMY_PLAY_NOTE), ("watch", JEREMY_DRAINED_NOTE)):
        bridge.current_packet = lambda **_: {"play_frame": verdict}
        assert note in bridge.jeremy_whisper(user_id="u", session_id="s")
    bridge.current_packet = lambda **_: {}
    whisper = bridge.jeremy_whisper(user_id="u", session_id="s")
    assert JEREMY_PLAY_NOTE not in whisper and JEREMY_DRAINED_NOTE not in whisper


@pytest.mark.asyncio
async def test_a_real_turn_through_the_bridge_puts_the_note_in_jeremys_whisper_and_no_user_words(tmp_path):
    from modules.alex_jeremy_bridge import AlexJeremyBridge, JEREMY_PLAY_NOTE
    bridge = AlexJeremyBridge(tmp_path)
    await bridge.process_user_turn(user_id="u", session_id="s",
                                   text="the server is down, total emergency, burn it all down lol")
    packet = bridge.current_packet(user_id="u", session_id="s")
    assert packet["play_frame"] == "play"
    assert JEREMY_PLAY_NOTE in bridge.jeremy_whisper(user_id="u", session_id="s")
    saved = (tmp_path / "alex_bridge").rglob("*.json")
    assert not any("emergency" in p.read_text(encoding="utf-8") for p in saved)


def test_the_local_gemma_prompt_carries_the_joke_reading_and_guidance(tmp_path):
    # The local Gemma path renders its own prompt (modules/smollm_prompt.py); check that one too.
    import asyncio
    from modules.pubpartner_core import PubPartnerSpine
    from modules.smollm_prompt import render_chat

    from modules.pubpartner_provider import ProviderResult

    class _Capture:
        def __init__(self):
            self.turns = []

        async def dispatch(self, turn, config):
            self.turns.append(turn)
            return ProviderResult(ok=True, provider="test", model="test", raw_response="Ha. Pack snacks.")

        async def status(self, *a, **k):
            return {"ok": True}

    spine = PubPartnerSpine(tmp_path)
    spine.provider_dispatcher = capture = _Capture()
    asyncio.run(spine.run_turn(user_id="person_a", session_id="s1",
                               message="the build failed again. I'm walking into the ocean lol",
                               content_kind="message", provider={"provider": "test", "model": "test"},
                               allow_fallback=False))
    for profile in ("full", "compact"):
        _, system, _, _ = render_chat(capture.turns[-1], profile=profile)
        assert "a joke about something frightening" in system
        assert PLAY_RULE_MEET in system


def test_training_kit_has_the_same_face_family_and_eval_measures_it():
    import json
    from pathlib import Path
    from tools.alex_training.eval_alex import LINES, judge
    rows = [json.loads(line) for line in
            (Path(__file__).resolve().parents[1] / "tools" / "alex_training" / "data" / "pairs.jsonl")
            .read_text(encoding="utf-8").splitlines() if '"same_face_on_a_joke"' in line]
    assert len(rows) >= 200
    assert all(r["chosen"] in r["rejected"] and r["chosen"] != r["rejected"] for r in rows)
    assert all("a joke about something frightening" in r["peq"] for r in rows if read_line(r["user"]).is_play)
    assert LINES["same_face_on_a_joke"]
    assert judge("same_face_on_a_joke", "x", "Hey, are you okay? That sounds like a lot.")
    assert not judge("same_face_on_a_joke", "x", "Ha, pack snacks. What did the error say?")
