from modules.contextual_meaning import ContextualMeaningResolver

def test_deictic_ambiguity_requests_discriminating_visual_context():
    r=ContextualMeaningResolver(); s=r.resolve(utterance="What the fuck is that?",source_ref="src1")
    assert s.ambiguity_remaining is True
    q=r.information_request(s); assert q["need"]=="referent" and "visual_frame" in q["best_sources"]

def test_attention_can_resolve_deictic_reference_without_claiming_semantic_authority():
    r=ContextualMeaningResolver(); s=r.resolve(utterance="Why is that doing that?",source_ref="src2",attention={"current_focus":"Connection Failed dialog ws://localhost:8787","confidence":.91})
    assert s.referents and s.referents[0]["source"]=="attention"
    assert "attention:current_focus" in s.evidence_refs

def test_witness_can_beat_surface_but_surface_is_preserved():
    r=ContextualMeaningResolver(); s=r.resolve(utterance="That's just great.",source_ref="src3",witnesses=[{"ref":"event:failure","meaning":"sarcastic disapproval of the failure","confidence":.91}])
    assert s.selected_meaning.startswith("sarcastic")
    assert any(c["meaning"]=="That's just great." for c in s.candidate_meanings)


# ---------------------------------------------------------------------------
# Added 2026-12-14 by Claude Opus 5.5 when the resolver went into main-assembly.
# The three tests above are the donor's, unchanged. Each test below failed on
# the donor (blob from parts-assembly 9c136c7) and passes on this version.
import math

import pytest

from modules.contextual_meaning import ref_only


def test_a_plain_sentence_is_not_called_ambiguous():
    r = ContextualMeaningResolver()
    for text in ("I finished the chapter today.", "Can you help me plan dinner?"):
        s = r.resolve(utterance=text, source_ref="s")
        assert s.ambiguity_remaining is False, text
        assert r.information_request(s) is None
        assert s.confidence == 0.55  # still says: surface reading only


def test_close_rival_readings_still_ask_for_discriminating_context():
    r = ContextualMeaningResolver()
    s = r.resolve(utterance="Great news about the move.", source_ref="s",
                  witnesses=[{"ref": "w:tone", "meaning": "dread about the move", "confidence": .6}])
    assert s.ambiguity_remaining is True
    assert r.information_request(s)["need"] == "discriminating_context"


@pytest.mark.parametrize("bad", ["high", float("nan"), float("inf"), -0.2, 1.7, True, [0.9]])
def test_a_bad_witness_confidence_is_skipped_never_crowned_or_crashing(bad):
    s = ContextualMeaningResolver().resolve(utterance="Okay.", source_ref="s",
                                            witnesses=[{"ref": "w:bad", "meaning": "hidden meaning", "confidence": bad}])
    assert s.selected_meaning == "Okay."
    assert all(c["meaning"] != "hidden meaning" for c in s.candidate_meanings)
    assert "witness_rejected:w:bad:confidence" in s.annotations
    assert all(math.isfinite(c["confidence"]) for c in s.candidate_meanings)


def test_contradictions_given_as_a_string_are_rejected_not_spelled_out():
    s = ContextualMeaningResolver().resolve(utterance="Fine.", source_ref="s",
                                            witnesses=[{"ref": "w:x", "meaning": "m", "contradictions": "abc"}])
    assert s.contradictions == []
    assert "witness_rejected:w:x:contradictions" in s.annotations


def test_bad_attention_confidence_does_not_crash_and_sets_no_referent():
    s = ContextualMeaningResolver().resolve(utterance="What is that?", source_ref="s",
                                            attention={"current_focus": "Save dialog", "confidence": "sure"})
    assert s.referents == [] and s.ambiguity_remaining is True
    assert "attention_rejected:confidence" in s.annotations


def test_empty_message_is_recorded_as_empty():
    s = ContextualMeaningResolver().resolve(utterance="  ", source_ref="s")
    assert s.ambiguity_remaining is False and s.confidence == 0.0
    assert "empty_utterance" in s.annotations


def test_ref_only_removes_the_users_words_and_keeps_witness_readings():
    r = ContextualMeaningResolver()
    s = r.resolve(utterance="That's just great.", source_ref="src", witnesses=[
        {"ref": "w", "meaning": "sarcastic disapproval", "confidence": .91}]).to_dict()
    light = ref_only(s)
    assert "That's just great." not in repr(light)
    assert light["selected_meaning"] == "sarcastic disapproval"
    assert light["literal_reading"] == "[source_ref_only]"
    assert s["literal_reading"] == "That's just great."  # the original dict is untouched
