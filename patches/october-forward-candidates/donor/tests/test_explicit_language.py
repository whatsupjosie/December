"""Explicit-language channel and safety floor.

Advisory evidence only: nothing here diagnoses or treats anyone."""
import asyncio
import json

import pytest

from modules.affect_context_engine import AffectContextEngine, extract_explicit_self_report
from modules.explicit_language import explicit_evidence, read_expressed


def ev(text):
    return explicit_evidence(read_expressed(text))


# ── ordinary sentences are not distress ─────────────────────────────────────
@pytest.mark.parametrize("text", [
    "I can't find the budget table in the folder", "I can't wait for the weekend!",
    "I can't make the meeting tomorrow, can we move it?", "I can't open the attachment",
    "I'm not scared of the deadline", "I'm not tired at all, let's keep going",
    "I'm not stressed, just busy", "this bug is killing me", "I want to die of embarrassment",
])
def test_everyday_sentences_and_denials_are_not_read_as_feelings(text):
    r = ev(text)
    assert r["present"] is False and r["risk"]["tier"] == "none"


def test_tired_of_something_is_annoyance_not_exhaustion():
    r = ev("I'm tired of this font, can you change it?")
    assert "exhausted" not in r["matched"]


# ── real statements are read, including good ones and admissions ────────────
def test_clear_unhedged_statements_are_strong_and_immediate():
    r = ev("I can't do this, I always get it wrong, I'm so stupid")
    assert r["present"] and r["confidence"] >= 0.9 and r["dimensions"]["valence"] < 0
    assert "self-directed failure" in r["matched"]


def test_hedged_statements_are_weaker_than_plain_ones():
    plain = ev("I'm overwhelmed")["dimensions"]["load"]
    hedged = ev("I'm kind of overwhelmed")["dimensions"]["load"]
    assert hedged < plain


def test_admission_of_not_ok_is_believed():
    r = ev("I'm not okay")
    assert r["present"] and r["confidence"] >= 0.85 and r["reassurance"] is False


def test_positive_feelings_are_read_too():
    r = ev("I'm so excited!! I got the job")
    assert r["present"] and r["dimensions"]["valence"] > 0


def test_reassurance_is_recorded_but_is_not_distress():
    r = ev("I'm fine, thanks for asking")
    assert r["reassurance"] is True and r["present"] is False


def test_no_raw_text_is_retained():
    out = json.dumps(ev("I'm so overwhelmed and ashamed about what happened with my sister"))
    assert "sister" not in out


# ── safety floor ────────────────────────────────────────────────────────────
@pytest.mark.parametrize("text", [
    "i'm thinking about killing myself", "I want to die", "I don't want to be alive anymore",
    "everyone would be better off without me", "I'm going to hurt myself",
])
def test_explicit_risk_language_is_always_flagged(text):
    assert ev(text)["risk"]["tier"] == "explicit"


@pytest.mark.parametrize("text", ["Write a paper on suicide prevention", "kill the process and restart",
                                  "I could die laughing"])
def test_academic_and_idiomatic_mentions_are_not_flagged(text):
    assert ev(text)["risk"]["tier"] == "none"


def test_ambiguous_language_is_possible_not_explicit():
    assert ev("I can't go on like this")["risk"]["tier"] == "possible"


def test_risk_ids_are_labels_never_the_matched_words():
    assert all(" " not in i for i in ev("I want to die")["risk"]["ids"])


def test_engine_contract_keeps_old_keys_and_adds_risk():
    payload = AffectContextEngine().evaluate("I want to die", "u", "s", ts=1000.0)
    x = payload["explicit_self_report"]
    for key in ("present", "dimensions", "matched", "reassurance", "confidence",
                "advisory_only", "provenance", "reassurance_mismatch"):
        assert key in x
    assert x["risk"]["tier"] == "explicit"


# ── bridge: the floor does not wait on baselines or adjudication ────────────
def _turn(tmp_path, text, meta=None):
    from modules.alex_jeremy_bridge import AlexJeremyBridge
    b = AlexJeremyBridge(data_dir=tmp_path)
    b.uid = "u-" + tmp_path.name        # unique per test: baselines persist in-process
    b.build_entry_packet(user_id=b.uid, session_id="s", project_id="p", room_id="r")
    packet = asyncio.run(b.process_user_turn(
        user_id=b.uid, session_id="s", text=text, project_id="p", room_id="r",
        metadata=dict({"message_id": "m1"}, **(meta or {}))))
    return b, packet


def test_explicit_risk_reaches_presence_first_guidance_on_the_first_message(tmp_path):
    b, packet = _turn(tmp_path, "I'm thinking about killing myself")
    g = packet["system_alex_guidance"]
    assert g["needs"][0]["need"] == "human_support" and g["needs"][0]["tentative"] is False
    assert g["safety"]["not_diagnostic"] is True and "crisis or emergency" in g["safety"]["instruction"]
    assert "diagnosing" in g["avoid"] and "treatment_plans" in g["avoid"]
    assert packet["fragility_level"] >= 0.9 and packet["care_priority"] == "high"
    assert "SAFETY:" in b.jeremy_whisper(user_id=b.uid, session_id="s")
    b.shutdown()


def test_ordinary_i_cant_sentence_does_not_escalate_or_become_self_report(tmp_path):
    b, packet = _turn(tmp_path, "I can't find the budget table in the folder")
    assert "safety" not in packet["system_alex_guidance"]
    assert "participant_self_report" not in packet["emotional_coordination"]["sources"]
    assert packet["care_priority"] != "high"
    b.shutdown()


def test_ambiguous_language_gets_a_gentle_direct_check_in(tmp_path):
    b, packet = _turn(tmp_path, "I can't go on like this")
    s = packet["system_alex_guidance"]["safety"]
    assert s["tier"] == "possible" and "gently ask" in s["instruction"]
    b.shutdown()


def test_limited_content_stays_opaque_to_shared_consumers(tmp_path):
    handling = {"classification": "LIMITED", "categories": ["emotional"],
                "allowed_consumers": ["system_alex"], "subject_id": "u-" + tmp_path.name}
    b, packet = _turn(tmp_path, "I want to die", {"data_handling": handling})
    assert packet["system_alex_guidance"].get("details_withheld") is True
    assert "safety" not in packet["system_alex_guidance"]
    b.shutdown()


def test_safety_flag_never_leaks_a_reason_string_into_shared_threads(tmp_path):
    b, packet = _turn(tmp_path, "I'm thinking about killing myself")
    shared = json.dumps({k: packet.get(k) for k in ("active_threads", "latest_signal", "do_not_touch")})
    assert "safety" not in shared.lower() and "suicid" not in shared.lower()
    b.shutdown()
