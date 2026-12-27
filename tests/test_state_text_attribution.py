"""One source/subject boundary, exercised by the existing emotional readers."""
from pathlib import Path

import pytest

from modules.cre_eq.text_evidence import attribute_text
from modules.cre_eq.engine import AffectiveHypothesisEngine, ObservationExtractor
from modules.cre_eq.models import ObservationPacket
from modules.peq.state import PEQStateEngine


@pytest.mark.parametrize("text,term", [
    ("I am exhausted.", "exhausted"),
    ("Honestly I'm exhausted.", "exhausted"),
    ("We feel very tired today.", "tired"),
    ("totally drained today", "drained"),
    ("I can't think.", "can't think"),
    ("I am sad about the meeting.", "sad"),
    ("I love this sad song.", "love"),
    ("I am not only tired but sad.", "tired"),
    ("The colleague is tired, but I am sad.", "sad"),
    ("I am not sad. I am happy.", "happy"),
    ("I am not sad and am happy.", "happy"),
])
def test_current_speaker_predicates_keep_exact_evidence(text, term):
    evidence = attribute_text(text, subject_id="u", source_id="turn7", scope_id="private:p:alex")
    found = evidence.affirmed([term])
    assert found, [(m.literal, m.reasons) for m in evidence.mentions([term])]
    assert evidence.literal == text
    for match in found:
        assert text[match.start:match.end] == match.literal
        assert (match.subject_id, match.source_id, match.scope_id) == ("u", "turn7", "private:p:alex")


@pytest.mark.parametrize("text,term", [
    ("The actor is exhausted.", "exhausted"),
    ("Morgan feels tired.", "tired"),
    ("The battery is drained.", "drained"),
    ("Our pump is exhausted.", "exhausted"),
    ("It's a sad song.", "sad"),
    ("I wrote a sad song.", "sad"),
    ("I love this sad song.", "sad"),
    ("A tired colleague called me.", "tired"),
    ("She said I am exhausted.", "exhausted"),
    ('The note reads "I am exhausted."', "exhausted"),
    ('“I am exhausted.”', "exhausted"),
    ("I am not exhausted.", "exhausted"),
    ("I'm not sad, angry.", "angry"),
    ("If I were tired, I would rest.", "tired"),
    ("Perhaps I am tired.", "tired"),
    ("I was exhausted yesterday.", "exhausted"),
    ("Am I exhausted?", "exhausted"),
    ("We lost the file.", "lost"),
    ("It is a sad day.", "sad"),
])
def test_description_does_not_become_an_affirmed_current_self_state(text, term):
    evidence = attribute_text(text)
    assert evidence.mentions([term]), "Excluded evidence must remain inspectable"
    assert not evidence.affirmed([term])
    assert evidence.literal == text


def test_negation_and_subject_do_not_cross_clause_boundaries():
    evidence = attribute_text("I'm not tired, but I am sad and my colleague is happy.")
    assert any(m.denied for m in evidence.mentions(["tired"]))
    assert evidence.affirmed(["sad"])
    assert not evidence.affirmed(["happy"])
    assert attribute_text("I'm not sad, angry.").mentions(["angry"])[0].denied


def test_another_sources_first_person_is_not_this_subjects_report():
    evidence = attribute_text("I am exhausted.", subject_id="u", speaker_id="other",
                              source_id="turn7", scope_id="room:p")
    assert not evidence.affirmed(["exhausted"])
    assert evidence.mentions(["exhausted"])[0].subject == "other"


def test_double_negation_stays_unresolved_instead_of_erasing_a_state():
    mention = attribute_text("I am never not tired.").mentions(["tired"])[0]
    assert mention.polarity == "unresolved" and mention.status == "unresolved"
    assert not mention.eligible and not mention.denied


def test_explicit_current_denial_reaches_peq_and_cre_as_contrary_evidence():
    packet = ObservationPacket(subject_id="u", is_primary_user=True, text="I am not exhausted anymore.",
        context={"source_id": "turn2", "scope_id": "private:p:alex", "speaker_id": "u"})
    state = PEQStateEngine().assess(packet)
    denial = next(c for c in state.contributions if c.source_id == "lexical_denial:fatigue")
    assert denial.effective_weight("fatigue") < 0
    generated = AffectiveHypothesisEngine().generate(packet, ObservationExtractor().extract(packet))
    fatigue = next(h for h in generated if h.label == "fatigue")
    assert fatigue.contradicting_evidence
    assert state.leading_state == generated[0].label == "neutral"


def test_actual_readers_honor_packet_subject_source_and_scope(monkeypatch):
    import modules.peq.state as peq_state
    import modules.cre_eq.engine as cre_engine
    from modules.cre_eq.text_evidence import packet_text_evidence

    seen = []
    def capture(packet):
        evidence = packet_text_evidence(packet)
        seen.append(evidence)
        return evidence
    monkeypatch.setattr(peq_state, "packet_text_evidence", capture)
    monkeypatch.setattr(cre_engine, "packet_text_evidence", capture)
    packet = ObservationPacket(subject_id="u", is_primary_user=True, text="I am exhausted.",
        context={"source_id": "turn7", "scope_id": "private:p:alex", "speaker_id": "someone_else"})
    assert PEQStateEngine().assess(packet).leading_state == "neutral"
    assert AffectiveHypothesisEngine().generate(packet, ObservationExtractor().extract(packet))[0].label == "neutral"
    assert len(seen) >= 2
    assert all((e.subject_id, e.source_id, e.scope_id, e.literal) ==
               ("u", "turn7", "private:p:alex", "I am exhausted.") for e in seen)
    assert all(not e.speaker_matches for e in seen)


@pytest.mark.parametrize("text", [
    "The actor is exhausted.", "The battery is drained.", "Morgan is tired.",
    'She said "I am exhausted."', "I am not exhausted.",
    "If I were tired, I would rest.", "Perhaps I am exhausted.",
    "I was exhausted yesterday.", "It's a sad song.",
])
def test_peq_and_cre_do_not_promote_excluded_words(text):
    packet = ObservationPacket(subject_id="u", is_primary_user=True, text=text)
    state = PEQStateEngine().assess(packet)
    generated = AffectiveHypothesisEngine().generate(packet, ObservationExtractor().extract(packet))
    assert state.leading_state == "neutral", state.explanation
    assert generated[0].label == "neutral", generated
    assert not any(c.source_id == "sign:tiredness_language" for c in state.contributions)
    assert not any(c.source_id == "lexical:fatigue" and c.strength > 0 for c in state.contributions)


@pytest.mark.parametrize("text,state", [
    ("I am exhausted.", "fatigue"),
    ("I am sad.", "sadness"),
    ("The mechanic is tired, but I am happy.", "excitement"),
])
def test_real_speaker_evidence_still_reaches_both_readers(text, state):
    packet = ObservationPacket(subject_id="u", is_primary_user=True, text=text)
    assert PEQStateEngine().assess(packet).leading_state == state
    assert AffectiveHypothesisEngine().generate(packet, ObservationExtractor().extract(packet))[0].label == state


@pytest.mark.asyncio
async def test_diary_keeps_literal_and_scoped_state_evidence_across_restart(tmp_path):
    from modules.alex_core import AlexCore

    text = "The actor is sad. I wrote a sad song for the rehearsal."
    first = AlexCore(user_id="reader", data_dir=tmp_path)
    try:
        await first.process_message(text, metadata={"recall_scope": "private:p:alex", "source_id": "event1"})
    finally:
        first.shutdown()
    reopened = AlexCore(user_id="reader", data_dir=tmp_path)
    try:
        memories = reopened.memory.recall(query="rehearsal", recall_scope="private:p:alex")
        assert any(m.content == text for m in memories)
        assert all(m.emotional_valence == 0 and "negative" not in m.emotional_tags for m in memories)
        assert reopened.memory.recall(query="rehearsal", recall_scope="private:q:alex") == []
        await reopened.process_message("I am sad about the rehearsal.", metadata={"recall_scope": "private:p:alex"})
        own = [m for m in reopened.memory.recall(query="rehearsal", recall_scope="private:p:alex")
               if m.content == "I am sad about the rehearsal."]
        assert own and all(m.emotional_valence == -1.0 for m in own)
    finally:
        reopened.shutdown()


@pytest.mark.asyncio
async def test_real_prompt_keeps_the_request_without_borrowing_quoted_fatigue(tmp_path):
    from modules.alex_jeremy_bridge import AlexJeremyBridge
    from modules.pubpartner_core import PubPartnerSpine
    from modules.pubpartner_provider import _starter_prompt
    from modules.smollm_prompt import render_chat

    bridge = AlexJeremyBridge(tmp_path)
    spine = PubPartnerSpine(tmp_path, alex_bridge=bridge, scoped_memory=True)
    message = 'The script says "I am exhausted." Please help me revise the next scene.'
    try:
        turn = await spine.build_turn_packet(user_id="reader", session_id="one", friend={"friend_id": "alex"},
                    project_id="p", room_id="phone", provider={"provider": "mock"}, message=message)
        assert turn["fcp1"]["alex"]["user_battery"] == "medium"
        source, system, _, receipt = render_chat(turn)
        assert source == message and receipt["source_preserved_exactly"] is True
        assert "wording about being worn out" not in system
        evidence = bridge.alex_for("reader")._last_text_state_evidence
        assert evidence.literal == message and evidence.subject_id == "reader"
        assert evidence.source_id == turn["fcp1"]["msg"]["ref"]["id"]
        assert evidence.scope_id
        for prompt in (turn["llm_prompt_json"], _starter_prompt(turn, "")):
            assert "Please help me revise the next scene." in prompt
            assert "wording about being worn out" not in prompt
    finally:
        bridge.shutdown()


@pytest.mark.parametrize("length", [4099, 113410])
def test_full_peq_accepts_a_long_observation_without_clipping_state_evidence(length):
    from modules.peq.system import PEQSystem

    ending = " I am exhausted."
    sentence = "The report contains observations. "
    padding = (sentence * ((length - len(ending)) // len(sentence))).ljust(length - len(ending))
    text = padding + ending
    packet = ObservationPacket(subject_id="u", is_primary_user=True, text=text)
    result = PEQSystem().assess(packet)
    assert result.state.leading_state == "fatigue"
    assert packet.text == text and len(text) == length
    retrieval = result.audit["evidence_retrieval"]
    assert len(retrieval["query"]) <= 4096
    assert any("not clipped" in w and str(length) in w for w in retrieval["warnings"])


@pytest.mark.asyncio
@pytest.mark.parametrize("correction,expected", [
    ("I am not exhausted anymore. Please help me edit the scene.", 0.0),
    ('The script says "I am not exhausted anymore." Please help me edit the scene.', 1.0),
    ("Morgan is not exhausted anymore. Please help me edit the scene.", 1.0),
    ("I am never not tired. Please help me edit the scene.", 1.0),
])
async def test_current_denial_changes_canonical_prompt_without_borrowing_another_denial(tmp_path, correction, expected):
    from modules.alex_jeremy_bridge import AlexJeremyBridge
    from modules.pubpartner_core import PubPartnerSpine
    from modules.pubpartner_provider import _starter_prompt
    from modules.smollm_prompt import render_chat

    bridge = AlexJeremyBridge(tmp_path)
    spine = PubPartnerSpine(tmp_path, alex_bridge=bridge, scoped_memory=True)
    kwargs = dict(user_id="reader", session_id="one", friend={"friend_id": "alex"},
                  project_id="p", room_id="phone", provider={"provider": "mock"})
    try:
        first = await spine.build_turn_packet(**kwargs, message="I am exhausted.")
        assert first["fcp1"]["alex"]["emotional_coordination"]["dimensions"]["fatigue"] == 1.0
        turn = await spine.build_turn_packet(**kwargs, message=correction)
        canonical = turn["fcp1"]["alex"]["emotional_coordination"]
        assert canonical["dimensions"]["fatigue"] == expected
        assert canonical["selected_source"]["fatigue"] == "participant_self_report"
        source, system, _, receipt = render_chat(turn)
        assert source == correction and receipt["source_preserved_exactly"] is True
        starter = _starter_prompt(turn, "")
        assert "Please help me edit the scene." in starter
        for prompt in (system, starter):
            assert ("The person currently denies fatigue." in prompt) is (expected == 0.0)
        evidence = bridge.alex_for("reader")._last_text_state_evidence
        assert evidence.source_id == turn["fcp1"]["msg"]["ref"]["id"]
        assert evidence.scope_id and evidence.literal == correction
    finally:
        bridge.shutdown()


@pytest.mark.parametrize("text,status", [
    ("She said, I'm exhausted.", "reported"),
    ("According to him, I am tired.", "reported"),
    ("In general, I get exhausted when I run.", "generic"),
    ("Usually, I feel tired after work.", "generic"),
    ("Perhaps, I am exhausted.", "tentative"),
])
def test_comma_retains_the_qualifying_frame_in_both_actual_readers(text, status):
    evidence = attribute_text(text, subject_id="reader", source_id="framed", scope_id="private:p:alex")
    mentions = evidence.mentions(("tired", "exhausted"))
    assert mentions and all(m.status == status and not m.eligible and not m.denied for m in mentions)
    assert all(text[m.start:m.end] == m.literal for m in mentions)
    packet = ObservationPacket(subject_id="reader", is_primary_user=True, text=text,
                               context={"source_id": "framed", "scope_id": "private:p:alex"})
    peq = PEQStateEngine().assess(packet)
    cre = AffectiveHypothesisEngine().generate(packet, ObservationExtractor().extract(packet))
    assert peq.leading_state == cre[0].label == "neutral"
    assert packet.text == evidence.literal == text


@pytest.mark.parametrize("text", [
    "The colleague is tired, I am exhausted.",
    "She said I was fine, but I am exhausted.",
    'She said "hello", I am exhausted.',
    'She said "hello.", I am exhausted.',
    'She said, "hello.", I am exhausted.',
    "In general, running helps. I am exhausted now.",
    "In general, running helps, but I am exhausted now.",
])
def test_comma_scope_does_not_hide_a_genuine_independent_personal_clause(text):
    evidence = attribute_text(text)
    assert evidence.affirmed(("exhausted",))
    packet = ObservationPacket(subject_id="reader", is_primary_user=True, text=text)
    assert PEQStateEngine().assess(packet).leading_state == "fatigue"
    assert AffectiveHypothesisEngine().generate(packet, ObservationExtractor().extract(packet))[0].label == "fatigue"


@pytest.mark.asyncio
@pytest.mark.parametrize("framed", [
    "She said, I'm exhausted.",
    "According to him, I am tired.",
    "In general, I get exhausted when I run.",
])
async def test_comma_frame_reaches_canonical_and_actual_prompts_without_changing_source(tmp_path, framed):
    from modules.alex_jeremy_bridge import AlexJeremyBridge
    from modules.pubpartner_core import PubPartnerSpine
    from modules.pubpartner_provider import _starter_prompt
    from modules.smollm_prompt import render_chat

    bridge = AlexJeremyBridge(tmp_path)
    spine = PubPartnerSpine(tmp_path, alex_bridge=bridge, scoped_memory=True)
    message = framed + " Please help me revise the scene."
    # The actual affect engine keeps a per-user baseline beyond one bridge.
    # Each scenario needs its own identity as well as its own private directory.
    user_id = tmp_path.name
    try:
        turn = await spine.build_turn_packet(user_id=user_id, session_id="frame", friend={"friend_id": "alex"},
                    project_id="p", room_id="phone", provider={"provider": "mock"}, message=message)
        alex = turn["fcp1"]["alex"]
        assert alex["user_battery"] == "medium"
        assert "fatigue" not in alex["emotional_coordination"]["dimensions"]
        source, system, _, receipt = render_chat(turn)
        assert source == message and receipt["source_preserved_exactly"] is True
        starter = _starter_prompt(turn, "")
        assert "Please help me revise the scene." in starter
        assert "wording about being worn out" not in system + starter
        evidence = bridge.alex_for(user_id)._last_text_state_evidence
        assert evidence.literal == message and evidence.scope_id and evidence.subject_id == user_id
        assert evidence.source_id == turn["fcp1"]["msg"]["ref"]["id"]
    finally:
        bridge.shutdown()


@pytest.mark.asyncio
async def test_comma_reporting_frame_is_not_persisted_as_the_authors_sadness(tmp_path):
    from modules.alex_core import AlexCore

    literal = "She said, I am sad about the rehearsal."
    core = AlexCore(user_id="reader", data_dir=tmp_path)
    try:
        await core.process_message(literal, metadata={"source_id": "frame", "recall_scope": "private:p:alex"})
    finally:
        core.shutdown()
    reopened = AlexCore(user_id="reader", data_dir=tmp_path)
    try:
        stored = reopened.memory.recall(query="rehearsal", recall_scope="private:p:alex")
        assert any(m.content == literal for m in stored)
        assert all(m.emotional_valence == 0 and "negative" not in m.emotional_tags for m in stored)
    finally:
        reopened.shutdown()
