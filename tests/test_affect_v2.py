"""Affect v2 (modules/affect_context_engine_v2.py) and its form filler. No model needed: a fake filler
stands in for the model, and the real-model results are in tools/alex_eq_testkit/AFFECT_V2_RESULTS_2026-11-30.txt."""
import copy
import json

import pytest

from modules import affect_form_filler as aff
from modules.affect_context_engine import AffectContextEngine
from modules.affect_context_engine_v2 import AffectContextEngineV2, style_only_payload


def form(**over):
    base = {"events": [], "self_report": "none", "self_report_plain": False, "tone": "plain",
            "asked_for": "none", "asked_for_resources": False, "worry_loop": False,
            "correction": {"present": False, "rejected": "", "stated_instead": ""}, "unclear_referent": ""}
    base.update(over)
    return base


class FakeFiller:
    """Answers from a table keyed by the message; records every call."""
    unavailable_reason = None
    last_seconds = 0.0

    def __init__(self, answers=None, raise_on=None):
        self.answers, self.raise_on, self.calls = answers or {}, raise_on, []

    def fill(self, text, recent_turns=None, rejected_readings=None):
        self.calls.append((text, list(recent_turns or []), list(rejected_readings or [])))
        if text == self.raise_on:
            raise RuntimeError("model fell over")
        ans = self.answers.get(text, form())
        return json.dumps(ans) if isinstance(ans, dict) else ans


class NoModel:
    unavailable_reason = "model file not found"
    last_seconds = None

    def fill(self, *a, **k):
        return None


LOSS = form(events=[{"kind": "loss", "whose": "theirs", "weight": "heavy", "when": "days",
                     "summary": "their dad died last week"}])


def test_without_a_model_v2_returns_exactly_what_v1_returns():
    v1, v2 = AffectContextEngine(), AffectContextEngineV2(filler=NoModel())
    msgs = ["morning", "need the report", "ok", "this is still broken why", "fine. whatever. done."]
    for i, m in enumerate(msgs):
        a = v1.evaluate(m, "u", "s", ts=1000.0 + 60 * i)
        b = v2.evaluate(m, "u", "s", ts=1000.0 + 60 * i)
        assert b.pop("situation") == {"v": 1, "meaning": "unavailable", "why": "model file not found"}
        assert a == b
        assert AffectContextEngineV2.to_legacy_battery(b) == AffectContextEngine.to_legacy_battery(a)


def test_a_stranger_saying_something_heavy_is_read_on_the_first_message():
    v1 = AffectContextEngine().evaluate("my dad died last week", "u", "s", ts=1000.0)
    assert v1["reading"]["state"] in ("observing", "steady")          # v1 cannot see it
    out = AffectContextEngineV2(filler=FakeFiller({"my dad died last week": LOSS})).evaluate(
        "my dad died last week", "u", "s", ts=1000.0)
    s = out["situation"]
    assert s["meaning"] == "observed" and s["band"] == "strong" and s["move"] == "acknowledge"
    assert AffectContextEngineV2.to_legacy_battery(out) == "low"
    assert out["reading"]["meet_them_at"] == s["card_outside"]        # reaches Alex's operating note


def test_exit_words_stop_at_once_and_no_model_is_asked():
    filler = FakeFiller()
    out = AffectContextEngineV2(filler=filler).evaluate("Stop. Go lucid.", "u", "s", ts=1000.0)
    assert out["situation"]["move"] == "stop_now" and filler.calls == []
    assert AffectContextEngineV2.to_legacy_battery(out) is None


def test_a_model_failure_is_meaning_unavailable_and_v1_stands():
    eng = AffectContextEngineV2(filler=FakeFiller(raise_on="hello"))
    out = eng.evaluate("hello", "u", "s", ts=1000.0)
    assert out["situation"]["meaning"] == "unavailable"
    assert out["reading"] == AffectContextEngine().evaluate("hello", "u", "s", ts=1000.0)["reading"]


def test_the_model_sees_the_conversation_so_far_and_the_readings_this_person_rejected():
    corr = form(correction={"present": True, "rejected": "ashamed", "stated_instead": "furious"})
    filler = FakeFiller({"No. I wasn't ashamed.": corr})
    eng = AffectContextEngineV2(filler=filler)
    for i, m in enumerate(["first", "second", "No. I wasn't ashamed.", "third"]):
        eng.evaluate(m, "u", "s", ts=1000.0 + i)
    assert filler.calls[2][1] == ["first", "second"]
    assert filler.calls[3][2] == ["ashamed"]


def test_the_checks_only_take_away_claims_the_message_does_not_back_up():
    from modules.affect_context_engine_v2 import ground_form
    invented = form(events=[{"kind": "rupture", "whose": "theirs", "weight": "heavy", "when": "now",
                             "summary": "traffic"}], self_report="fine", self_report_plain=True,
                    correction={"present": True, "rejected": "", "stated_instead": ""},
                    asked_for_resources=True, unclear_referent="notes")
    g, removed = ground_form(invented, "Morning. Can you pull up the files from yesterday?")
    assert g["events"] == [] and g["self_report"] == "none" and g["correction"]["present"] is False
    assert g["asked_for_resources"] is False and g["unclear_referent"] == "" and len(removed) == 5
    backed = form(events=[{"kind": "loss", "whose": "theirs", "weight": "heavy", "when": "days",
                           "summary": "my dad died"}], self_report="not_fine", self_report_plain=True,
                  correction={"present": True, "rejected": "ashamed", "stated_instead": ""})
    g, removed = ground_form(backed, "No. My dad died and I'm not okay, I wasn't ashamed.")
    assert removed == [] and g == backed


def test_word_lists_no_longer_steer_the_reading_only_length_and_pace_do():
    payload = AffectContextEngine().evaluate("fine. whatever. done.", "u", "s", ts=1000.0)
    payload["reading"]["state"] = "disengagement"
    payload["affect"]["drivers"] = [{"feature": "negation_density", "z": 3.0},
                                    {"feature": "msg_length", "z": -2.0}, {"feature": "latency", "z": 1.5}]
    styled = style_only_payload(copy.deepcopy(payload))
    assert styled["reading"]["state"] == "steady"
    assert [d["feature"] for d in styled["affect"]["drivers"]] == ["msg_length", "latency"]


def test_good_news_is_charged_and_a_correction_leaves_the_battery_alone():
    good = form(events=[{"kind": "good_news", "whose": "theirs", "weight": "medium", "when": "now",
                         "summary": "first take worked"}])
    corr = form(correction={"present": True, "rejected": "shame", "stated_instead": "anger"})
    eng = AffectContextEngineV2(filler=FakeFiller({"It worked!": good, "No, that's wrong.": corr}))
    out = eng.evaluate("It worked!", "u", "s", ts=1000.0)
    assert out["situation"]["move"] == "celebrate"
    assert AffectContextEngineV2.to_legacy_battery(out) == "charged"
    out = eng.evaluate("No, that's wrong.", "u", "s", ts=1060.0)
    assert out["situation"]["move"] == "accept_correction"
    assert AffectContextEngineV2.to_legacy_battery(out) is None


def test_the_outside_card_carries_no_private_text():
    eng = AffectContextEngineV2(filler=FakeFiller({"my dad died last week": LOSS}))
    s = eng.evaluate("my dad died last week", "u", "s", ts=1000.0)["situation"]
    assert "dad" not in s["card_outside"]
    assert "dad" in s["card_local"]


def test_situation_state_round_trips_per_person():
    eng = AffectContextEngineV2(filler=FakeFiller({"my dad died last week": LOSS}))
    eng.evaluate("my dad died last week", "u", "s", ts=1000.0)
    saved = eng.export_situation("u")
    fresh = AffectContextEngineV2(filler=FakeFiller())
    fresh.import_situation("u", saved)
    assert fresh.export_situation("u") == saved
    assert fresh.export_situation("someone-else") == {}


def test_the_filler_is_unavailable_with_a_reason_and_never_downloads(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_MODELS_DIR", str(tmp_path))
    missing = aff.FormFiller(alias="llama3.2-3b")
    assert missing.available is False and "not found" in missing.unavailable_reason
    assert missing.fill("hello") is None
    unknown = aff.FormFiller(alias="no-such-model")
    assert unknown.available is False and "unknown model" in unknown.unavailable_reason
    (tmp_path / "Llama-3.2-3B-Instruct-Q4_K_M.gguf").write_bytes(b"not the model")
    wrong = aff.FormFiller(alias="llama3.2-3b")
    if wrong.available is False and "llama-cpp-python" in (wrong.unavailable_reason or ""):
        pytest.skip("llama-cpp-python not installed; the checksum check runs after that import")
    assert wrong.available is False and "checksum" in wrong.unavailable_reason


def test_the_compact_grammar_allows_exactly_situation_readings_values():
    from modules import situation_reading as sr
    for values in (sr.EVENT_KINDS, sr.WHOSE, tuple(sr.WEIGHT_WORDS), tuple(sr.WHEN_AGE_S), sr.SELF_REPORTS,
                   sr.TONES, sr.ASKED_FOR):
        line = " | ".join(f'"{v}"' for v in values)
        assert line in aff.COMPACT_GRAMMAR


def test_a_compact_answer_becomes_situation_readings_form():
    from modules import situation_reading as sr
    answer = ("E=their dad died => loss,theirs,heavy,days; sister passed exam => good_news,someone_close,light,today\n"
              "S=fine,yes\nT=flat\nA=task,no\nL=no\nC=yes:ashamed\nU=none")
    f = aff.parse_compact(answer)
    clean, problems = sr.validate_form(f)
    assert problems == []
    assert [e["kind"] for e in clean["events"]] == ["loss", "good_news"]
    assert clean["events"][0]["summary"] == "their dad died"
    assert clean["self_report"] == "fine" and clean["self_report_plain"] is True
    assert clean["asked_for"] == "task" and clean["correction"] == {"present": True, "rejected": "ashamed",
                                                                     "stated_instead": ""}
    nothing = aff.parse_compact("E=nothing\nS=none,no\nT=plain\nA=none,no\nL=no\nC=no\nU=none")
    assert nothing["events"] == [] and nothing["unclear_referent"] == ""
    assert aff.parse_compact("I think they are sad") is None


def test_alex_core_uses_v2_unless_switched_off(monkeypatch, tmp_path):
    # 2026-12-01: the owner switched affect v2 on ("Turn them both on"); it was off unless PUBCAST_AFFECT_V2=1 before.
    from modules import alex_core
    monkeypatch.setenv("PUBCAST_AFFECT_V2", "0")
    assert type(alex_core._make_affect_engine()).__name__ == "AffectContextEngine"
    monkeypatch.delenv("PUBCAST_AFFECT_V2", raising=False)
    monkeypatch.setenv("PUBCAST_MODELS_DIR", str(tmp_path))       # no model file: v2 must act as v1
    v2 = alex_core._make_affect_engine()
    assert type(v2).__name__ == "AffectContextEngineV2"
    a = AffectContextEngine().evaluate("need the report", "u", "s", ts=1000.0)
    b = v2.evaluate("need the report", "u", "s", ts=1000.0)
    assert b.pop("situation")["meaning"] == "unavailable" and a == b


def test_the_reader_defaults_to_gemma_e2b_and_swaps_by_setting(monkeypatch):
    monkeypatch.delenv("PUBCAST_AFFECT_MODEL", raising=False)
    assert aff.FormFiller().alias == "gemma4-e2b"
    monkeypatch.setenv("PUBCAST_AFFECT_MODEL", "llama3.2-3b")
    assert aff.FormFiller().alias == "llama3.2-3b"
    assert aff.FormFiller(alias="gemma4-e2b-q6").alias == "gemma4-e2b-q6"
