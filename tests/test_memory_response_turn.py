"""Conversation integration across a fresh spine and the real prompt renderers."""
import pytest

from modules.pubpartner_core import PubPartnerSpine
from modules.pubpartner_provider import _starter_prompt
from modules.smollm_prompt import render_chat
from companion_support.eq_disambiguation_engine import personal_state_evidence


def test_keep_the_speaker_in_a_mixed_report():
    text = personal_state_evidence('The battery is drained and I feel confused. She said "I am tired".')
    assert "drained" not in text and "tired" not in text and "confused" in text


@pytest.mark.asyncio
async def test_linked_memory_and_preference_choice(tmp_path):
    def reopen():
        return PubPartnerSpine(tmp_path, scoped_memory=True, stones_enabled=True)

    async def send(spine, message, session, room="phone"):
        return await spine.build_turn_packet(
            user_id="u", friend={"friend_id": "alex"}, session_id=session,
            message=message, project_id="p", room_id=room, provider={"provider": "mock"})

    first = reopen()
    await send(first, "My friend Mireya booked the ferry.", "one")
    await send(first, "Mireya prefers window seats.", "two")
    question = "The ferry is boarding."
    linked = await send(reopen(), question, "three")
    assert any(m.get("txt") == "Mireya prefers window seats." for m in linked["fcp1"]["m"])
    assert any(g.get("kind") == "consider" for g in linked["fcp1"]["guide"])
    public = await send(reopen(), question, "four", "lobby")
    assert "Mireya" not in public["llm_prompt_json"]
    assert "turn_choice" not in public["llm_prompt_json"]

    scope = dict(user_id="u", friend_id="alex")
    first.guidance_store.add(**scope, text="I prefer early departures.")
    first.relationship.add_lesson(**scope, text="I prefer late departures.",
                                  status="confirmed", confidence=1)
    turn = await send(reopen(), "Which departures would I like?", "five")
    for prompt in (turn["llm_prompt_json"], _starter_prompt(turn, ""), render_chat(turn)[1]):
        assert "ask one short question" in prompt
        assert "early departures" in prompt and "late departures" in prompt


@pytest.mark.asyncio
async def test_witness_leaves_optional_questions_for_later(tmp_path):
    from modules.alex_jeremy_bridge import AlexJeremyBridge

    spine = PubPartnerSpine(tmp_path, alex_bridge=AlexJeremyBridge(tmp_path), scoped_memory=True)
    scope = dict(user_id="u", friend_id="alex")
    spine.guidance_store.add(**scope, text="I prefer early departures.")
    spine.relationship.add_lesson(**scope, text="I prefer late departures.",
                                  status="confirmed", confidence=1)
    turn = await spine.build_turn_packet(
        user_id="u", session_id="one", friend={"friend_id": "alex"},
        project_id="p", room_id="phone", provider={"provider": "mock"},
        message="I am exhausted and overwhelmed. Please just listen. Departures can wait.")
    assert turn["fcp1"]["alex"]["alex_state"] == "witness"
    assert "Leave optional observations and preference questions for later" in _starter_prompt(turn, "")
