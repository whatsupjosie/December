"""A trailing denial keeps its literal witness and reaches the existing consumers."""
import hashlib
import json

import pytest

from modules.cre_eq.engine import AffectiveHypothesisEngine, ObservationExtractor
from modules.cre_eq.models import ObservationPacket
from modules.cre_eq.text_evidence import attribute_text
from modules.peq.state import PEQStateEngine


@pytest.mark.parametrize("text,term", [
    ("I am exhausted no longer.", "exhausted"),
    ("I'm tired no longer!", "tired"),
    ("We feel sad no longer.", "sad"),
    ("Exhausted no longer.", "exhausted"),
    ("I feel very sad no longer today.", "sad"),
    ("I am tired NO\u00a0LONGER now.", "tired"),
])
def test_attached_postposed_denial_preserves_witness_and_neutralizes_actual_readers(text, term):
    evidence = attribute_text(text, subject_id="reader", source_id="turn2", scope_id="private:p:alex")
    mention, = evidence.mentions([term])
    assert mention.denied and not mention.eligible
    assert mention.polarity == "denied" and mention.status == "current"
    assert text[mention.start:mention.end] == mention.literal
    assert (mention.subject_id, mention.source_id, mention.scope_id) == ("reader", "turn2", "private:p:alex")
    packet = ObservationPacket(subject_id="reader", is_primary_user=True, text=text,
                               context={"source_id": "turn2", "scope_id": "private:p:alex"})
    peq = PEQStateEngine().assess(packet)
    cre = AffectiveHypothesisEngine().generate(packet, ObservationExtractor().extract(packet))
    assert peq.leading_state == cre[0].label == "neutral"
    assert evidence.literal == packet.text == text


@pytest.mark.parametrize("text", [
    "I am exhausted and no longer waiting for the bus.",
    "I am exhausted from no longer sleeping well.",
    "I am exhausted, but no longer sad.",
    "I am exhausted no longer than Morgan.",
    "I am exhausted no longer waiting for the bus.",
    'I am exhausted "no longer".',
])
def test_unattached_or_quoted_no_longer_does_not_deny_the_current_predicate(text):
    mention, = attribute_text(text).mentions(["exhausted"])
    assert mention.eligible and not mention.denied
    packet = ObservationPacket(subject_id="reader", is_primary_user=True, text=text)
    assert PEQStateEngine().assess(packet).leading_state == "fatigue"
    assert AffectiveHypothesisEngine().generate(packet, ObservationExtractor().extract(packet))[0].label == "fatigue"


@pytest.mark.parametrize("text", [
    "Morgan is exhausted no longer.",
    "She said, I am exhausted no longer.",
    'The script says "I am exhausted no longer."',
    "I was exhausted no longer.",
    "Perhaps I am exhausted no longer.",
    "If I am exhausted no longer, I can help.",
])
def test_trailing_denial_keeps_subject_and_current_state_boundaries(text):
    evidence = attribute_text(text, subject_id="reader", source_id="turn2", scope_id="private:p:alex")
    mention, = evidence.mentions(["exhausted"])
    assert not mention.eligible and not mention.denied
    assert evidence.literal == text and text[mention.start:mention.end] == mention.literal


def test_trailing_denial_from_another_source_does_not_correct_the_assessed_subject():
    mention, = attribute_text("I am exhausted no longer.", subject_id="reader", speaker_id="other",
                              source_id="turn2", scope_id="private:p:alex").mentions(["exhausted"])
    assert mention.subject == "other" and not mention.denied and not mention.eligible
    assert (mention.subject_id, mention.source_id, mention.scope_id) == ("reader", "turn2", "private:p:alex")


@pytest.mark.parametrize("text", [
    "I am not exhausted no longer.",
    "I am never tired no longer.",
    "I am no longer sad no longer.",
])
def test_prefix_and_postposed_negation_remain_unresolved(text):
    mention, = attribute_text(text).mentions(["exhausted", "tired", "sad"])
    assert mention.polarity == mention.status == "unresolved"
    assert not mention.denied and not mention.eligible


@pytest.mark.parametrize("text,tired_denied,sad_denied", [
    ("I am tired no longer. I am sad.", True, False),
    ("I am tired no longer and am sad.", True, False),
    ("I am tired and I am sad no longer.", False, True),
    ("I am tired, but no longer sad.", False, True),
])
def test_denial_does_not_cross_into_an_independent_current_predicate(text, tired_denied, sad_denied):
    evidence = attribute_text(text)
    tired, = evidence.mentions(["tired"])
    sad, = evidence.mentions(["sad"])
    assert tired.denied is tired_denied and tired.eligible is not tired_denied
    assert sad.denied is sad_denied and sad.eligible is not sad_denied


@pytest.mark.asyncio
@pytest.mark.parametrize("correction,expected_fatigue", [
    ("I am exhausted no longer.", 0.0),
    ("I am no longer exhausted.", 0.0),
    ("I am exhausted and no longer waiting for the bus.", 1.0),
    ("I am exhausted from no longer sleeping well.", 1.0),
    ("I am exhausted, but no longer sad.", 1.0),
    ("Morgan is exhausted no longer.", 1.0),
    ("She said, I am exhausted no longer.", 1.0),
    ('The script says "I am exhausted no longer."', 1.0),
    ("I was exhausted no longer.", 1.0),
])
async def test_current_owner_correction_reaches_canonical_state_and_both_actual_prompts(tmp_path, correction, expected_fatigue):
    from modules.alex_jeremy_bridge import AlexJeremyBridge
    from modules.pubpartner_core import PubPartnerSpine
    from modules.pubpartner_provider import _starter_prompt
    from modules.smollm_prompt import render_chat

    user = tmp_path.name
    literal = correction + " Please help me edit the scene."
    bridge = AlexJeremyBridge(tmp_path)
    spine = PubPartnerSpine(tmp_path, alex_bridge=bridge, scoped_memory=True)
    kwargs = dict(user_id=user, session_id="one", friend={"friend_id": "alex"},
                  project_id="p", room_id="room", provider={"provider": "mock"})
    expected_scope = hashlib.sha256(json.dumps([user, "alex", "p", "room", "shared"],
                                               ensure_ascii=False).encode("utf-8")).hexdigest()
    try:
        first = await spine.build_turn_packet(**kwargs, message="I am exhausted.")
        assert first["fcp1"]["alex"]["emotional_coordination"]["dimensions"]["fatigue"] == 1.0
        turn = await spine.build_turn_packet(**kwargs, message=literal)
        alex = turn["fcp1"]["alex"]
        assert alex["emotional_coordination"]["dimensions"]["fatigue"] == expected_fatigue
        assert alex["emotional_coordination"]["selected_source"]["fatigue"] == "participant_self_report"
        assert alex["user_battery"] == first["fcp1"]["alex"]["user_battery"]
        source, system, _, receipt = render_chat(turn)
        assert source == literal and receipt["source_preserved_exactly"] is True
        starter = _starter_prompt(turn, "")
        assert "Please help me edit the scene." in starter
        for prompt in (system, starter):
            assert ("The person currently denies fatigue." in prompt) is (expected_fatigue == 0.0)
        evidence = bridge.alex_for(user)._last_text_state_evidence
        assert evidence.literal == literal and evidence.subject_id == user
        assert evidence.source_id == turn["fcp1"]["msg"]["ref"]["id"]
        assert evidence.scope_id == expected_scope
        assert (turn["fcp1"]["u"]["id"], turn["fcp1"]["f"]["id"],
                turn["fcp1"]["proj"]["id"], turn["fcp1"]["proj"]["room"]) == (user, "alex", "p", "room")
    finally:
        bridge.shutdown()


@pytest.mark.asyncio
@pytest.mark.parametrize("correction", ["I am sad no longer.", "I am no longer sad."])
async def test_denial_persists_as_exact_scoped_diary_witness_after_reopen(tmp_path, correction):
    from modules.alex_core import AlexCore

    user = tmp_path.name
    literal = correction + " This is about the rehearsal."
    core = AlexCore(user_id=user, data_dir=tmp_path)
    try:
        await core.process_message(literal, metadata={"source_id": "turn2", "recall_scope": "private:p:alex"})
    finally:
        core.shutdown()
    reopened = AlexCore(user_id=user, data_dir=tmp_path)
    try:
        rows = [m for m in reopened.memory.recall(query="rehearsal", recall_scope="private:p:alex")
                if m.content == literal]
        assert rows, "The exact current report must survive a real diary reopen"
        assert all(m.emotional_valence == 0.0 and "negative" not in m.emotional_tags for m in rows)
        assert reopened.memory.recall(query="rehearsal", recall_scope="private:other:alex") == []
    finally:
        reopened.shutdown()
