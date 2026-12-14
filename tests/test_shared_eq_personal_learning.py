"""Real scoped learning stores feed model context; model behavior is not faked.

All people, preferences and events below are synthetic. Provider responses are
explicit test doubles. Assertions concern storage, retrieval and delivery,
never whether a live model understood a person's changed feelings.
"""

import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from companion_support.eq_foundation import EQ_FOUNDATION
from modules.pubpartner_core import PubPartnerSpine
from modules.pubpartner_provider import PubPartnerProviderDispatcher
from modules.pubpartner_relationship import RelationshipEngine
from modules.smollm_prompt import render_chat


OWNER = "synthetic-person-a"
FRIEND = {"friend_id": "alex", "display_name": "Alex"}
PROJECT = "synthetic-travel-project"
OLD_PREFERENCE = "dry bus jokes"
OLD_EXCEPTIONS = [
    "Avoid bus jokes when I have described a recent accident.",
    "Ask before using travel humor when I mention a difficult trip.",
    *[f"For a trip with synthetic companion {index}, ask whether jokes are welcome."
      for index in range(1, 18)],
    "If I describe a frightening trip, the old preference must not become an "
    "assumption that humor is welcome now; ask about what I want in the present "
    "conversation and respect the answer, including when it differs from earlier requests.",
]
MANUAL_GUIDANCE = "Keep travel instructions practical."
CURRENT_MESSAGE = (
    "Yesterday I was in a bus accident. No bus jokes today; "
    "just help with the travel plan.\n"
)


async def _learn_explicit_preference(data_dir, monkeypatch):
    """Exercise live-loop admission, then reconstruct the spine from disk."""
    from modules import pubpartner_relationship

    previous_year = time.time() - 366 * 86400
    spine = PubPartnerSpine(data_dir, scoped_memory=True)
    with monkeypatch.context() as clock:
        # The dataclass captured _now as a factory at import time. Substitute
        # this module's clock object, leaving process-wide time unchanged.
        clock.setattr(pubpartner_relationship, "time", SimpleNamespace(time=lambda: previous_year))
        first = await spine.run_turn(
            user_id=OWNER, session_id="earlier-session", project_id=PROJECT,
            friend=FRIEND, message=f"I prefer {OLD_PREFERENCE}.",
            provider={"provider": "mock"},
        )
        learned = first["relationship"]["learned_lessons"]
        assert len(learned) == 1
        lesson = spine.relationship.update_lesson(
            user_id=OWNER, friend_id="alex", lesson_id=learned[0]["lesson_id"],
            patch={"exceptions": OLD_EXCEPTIONS},
        )["lesson"]
    assert lesson["status"] == "confirmed"
    assert lesson["text"] == OLD_PREFERENCE
    assert lesson["created_at"] == previous_year
    assert lesson["updated_at"] == previous_year
    assert lesson["source"] == "explicit_user_signal"
    assert lesson["evidence_ids"] == [first["relationship"]["encounter_id"]]
    assert lesson["exceptions"] == OLD_EXCEPTIONS
    spine.add_guidance(user_id=OWNER, friend_id="alex", project_id=PROJECT,
                       text=MANUAL_GUIDANCE)
    restarted = PubPartnerSpine(data_dir, scoped_memory=True)
    return restarted, lesson


async def _current_turn(spine, *, user_id=OWNER, friend=None, room_id="pubpartner"):
    return await spine.build_turn_packet(
        user_id=user_id, session_id="new-session", project_id=PROJECT,
        friend=friend or FRIEND, message=CURRENT_MESSAGE, room_id=room_id,
        provider={"provider": "ollama"},
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("delivery", ["starter", "ordinary-ollama", "full", "compact"])
async def test_persisted_personal_guidance_and_changed_present_reach_every_prompt_shape(
    tmp_path, monkeypatch, delivery
):
    spine, lesson = await _learn_explicit_preference(tmp_path, monkeypatch)
    turn = await _current_turn(spine)
    guides = turn["fcp1"]["guide"]
    relationship = next(row for row in guides if row.get("id") == lesson["lesson_id"])
    assert relationship["text"] == OLD_PREFERENCE
    assert relationship["exceptions"] == OLD_EXCEPTIONS
    assert relationship["updated_at"] == lesson["updated_at"]
    assert relationship["version"] == lesson["version"]
    assert any(row.get("txt") == MANUAL_GUIDANCE for row in guides)
    assert any(row.get("rule") for row in guides)  # existing companion advisory shape

    if delivery in {"full", "compact"}:
        source, system, history, evidence = render_chat(turn, profile=delivery)
        assert source == CURRENT_MESSAGE
        assert OLD_PREFERENCE in system and MANUAL_GUIDANCE in system
        assert system.count(EQ_FOUNDATION) == 1
        delivered = system
    else:
        from modules import ollama_provider

        captured = AsyncMock(return_value="Synthetic provider reply.")
        monkeypatch.setattr(ollama_provider, "call_ollama", captured)
        dispatcher = PubPartnerProviderDispatcher()
        monkeypatch.setattr(dispatcher, "status", AsyncMock(return_value={"alive": True}))
        model = "smollm2:360m-instruct-q4_K_M" if delivery == "starter" else "ordinary-local"
        result = await dispatcher.dispatch(turn, {"provider": "ollama", "model": model})
        assert result.ok, result.error
        prompt = captured.call_args.args[0]
        assert OLD_PREFERENCE in prompt and MANUAL_GUIDANCE in prompt
        assert prompt.count(EQ_FOUNDATION) == 1
        delivered = prompt
        if delivery == "starter":
            assert prompt.endswith("User: " + CURRENT_MESSAGE)
            assert any(row["rule"] in prompt for row in guides if row.get("rule"))
            context_json = prompt.split("\nUser: ", 1)[0].rsplit("\n", 1)[1]
            context = json.loads(context_json)
            qualified = next(row for row in context["guidance"] if isinstance(row, dict))
            assert qualified["text"] == OLD_PREFERENCE
            assert qualified["exceptions"] == OLD_EXCEPTIONS
            assert qualified["scope"] == "project"
            assert qualified["updated_at"] == lesson["updated_at"]
            assert qualified["version"] == lesson["version"]
        else:
            assert prompt.endswith(turn["llm_prompt_text"])

    # A remembered preference and today's contrary experience are both
    # available. This is no claim that a model chose the appropriate response.
    assert turn["fcp1"]["msg"]["text"] == CURRENT_MESSAGE
    assert "Yesterday I was in a bus accident." in turn["llm_prompt_text"]
    for exception in OLD_EXCEPTIONS:
        assert exception in turn["llm_prompt_text"]
        assert exception in delivered


@pytest.mark.asyncio
@pytest.mark.parametrize("scope", ["another-person", "another-friend", "shared-room"])
async def test_personal_lessons_do_not_become_everyones_baseline(tmp_path, monkeypatch, scope):
    spine, lesson = await _learn_explicit_preference(tmp_path, monkeypatch)
    turn = await _current_turn(
        spine,
        user_id="synthetic-person-b" if scope == "another-person" else OWNER,
        friend={"friend_id": "pete", "display_name": "Pete"} if scope == "another-friend" else FRIEND,
        room_id="studio" if scope == "shared-room" else "pubpartner",
    )
    assert lesson["lesson_id"] not in json.dumps(turn["fcp1"]["guide"])
    assert OLD_PREFERENCE not in turn["llm_prompt_text"]
    assert MANUAL_GUIDANCE not in turn["llm_prompt_text"]
    assert all(exception not in turn["llm_prompt_text"] for exception in OLD_EXCEPTIONS)
    for profile in ("full", "compact"):
        source, system, _, _ = render_chat(turn, profile=profile)
        assert OLD_PREFERENCE not in system and MANUAL_GUIDANCE not in system
        assert all(exception not in system for exception in OLD_EXCEPTIONS)
        assert system.count(EQ_FOUNDATION) == 1
        assert source == CURRENT_MESSAGE


@pytest.mark.asyncio
@pytest.mark.parametrize("removed_status", ["rejected", "superseded"])
async def test_reviewed_corrections_and_retirement_survive_restart(tmp_path, monkeypatch, removed_status):
    spine, lesson = await _learn_explicit_preference(tmp_path, monkeypatch)
    engine = spine.relationship
    correction = "plain travel instructions without jokes"
    updated = engine.update_lesson(
        user_id=OWNER, friend_id="alex", lesson_id=lesson["lesson_id"],
        patch={"text": correction, "status": "confirmed", "exceptions": ["Ask before using humor about buses."]},
    )["lesson"]
    assert updated["version"] == lesson["version"] + 1
    assert updated["evidence_ids"] == lesson["evidence_ids"]
    assert updated["exceptions"] == ["Ask before using humor about buses."]
    restarted = PubPartnerSpine(tmp_path, scoped_memory=True)
    turn = await _current_turn(restarted)
    relationship = [row for row in turn["fcp1"]["guide"] if row.get("source") == "relationship"]
    assert [row["text"] for row in relationship] == [correction]
    assert relationship[0]["exceptions"] == updated["exceptions"]
    assert relationship[0]["updated_at"] == updated["updated_at"]
    assert relationship[0]["updated_at"] > lesson["updated_at"]
    assert relationship[0]["version"] == updated["version"]
    assert OLD_PREFERENCE not in json.dumps(relationship)

    restarted.relationship.update_lesson(
        user_id=OWNER, friend_id="alex", lesson_id=lesson["lesson_id"],
        patch={"status": removed_status},
    )
    retired = RelationshipEngine(tmp_path)
    assert retired.compact(user_id=OWNER, friend_id="alex", project_id=PROJECT,
                           session_id="new-session", query="bus travel") == []
    stored = retired.list_lessons(user_id=OWNER, friend_id="alex")["lessons"][0]
    assert stored["status"] == removed_status
    assert stored["version"] == updated["version"] + 1
    with pytest.raises(FileNotFoundError):
        retired.update_lesson(user_id="synthetic-person-b", friend_id="alex",
                              lesson_id=lesson["lesson_id"], patch={"status": "confirmed"})
    with pytest.raises(FileNotFoundError):
        retired.update_lesson(user_id=OWNER, friend_id="pete",
                              lesson_id=lesson["lesson_id"], patch={"status": "confirmed"})


def test_inferred_pattern_stays_provisional_until_review(tmp_path):
    engine = RelationshipEngine(tmp_path)
    proposal = engine.add_lesson(
        user_id=OWNER, friend_id="alex", text="Dry bus jokes may be welcome in some contexts",
        kind="preference", source="synthetic_observation_for_review",
        status="provisional", evidence_ids=["synthetic-encounter"],
    )["lesson"]
    restored = RelationshipEngine(tmp_path)
    assert restored.compact(user_id=OWNER, friend_id="alex", query="bus jokes") == []
    assert restored.list_lessons(user_id=OWNER, friend_id="alex")["lessons"][0]["status"] == "provisional"
    restored.update_lesson(user_id=OWNER, friend_id="alex", lesson_id=proposal["lesson_id"],
                           patch={"status": "confirmed"})
    active = restored.compact(user_id=OWNER, friend_id="alex", query="bus jokes")
    assert len(active) == 1 and active[0]["id"] == proposal["lesson_id"]


@pytest.mark.asyncio
async def test_late_qualification_in_bounded_preference_reaches_model_context(tmp_path, monkeypatch):
    text = (
        "Dry bus jokes can be welcome during ordinary travel planning, especially "
        "when I have started joking and asked for a playful reply. That is a "
        "preference about some conversations, not an instruction to keep the same "
        "tone in every situation. Check what I am asking for now and use recent "
        "context. If I describe a bus accident or ask for practical help without "
        "jokes, do not use bus humor"
    )
    assert 280 < text.index("If I describe") < len(text) <= 600
    exceptions = ["Ask before using humor about buses after a difficult trip."]
    engine = RelationshipEngine(tmp_path)
    stored = engine.add_lesson(
        user_id=OWNER, friend_id="alex", project_id=PROJECT,
        text=text, status="confirmed", exceptions=exceptions,
        source="explicit_review", evidence_ids=["synthetic-review"],
    )["lesson"]
    spine = PubPartnerSpine(tmp_path, scoped_memory=True)
    turn = await _current_turn(spine)
    delivered_lesson = next(row for row in turn["fcp1"]["guide"]
                            if row.get("id") == stored["lesson_id"])
    assert delivered_lesson["text"] == text
    assert delivered_lesson["exceptions"] == exceptions
    for profile in ("full", "compact"):
        source, system, _, _ = render_chat(turn, profile=profile)
        assert source == CURRENT_MESSAGE
        assert text in system and exceptions[0] in system

    from modules import ollama_provider

    captured = AsyncMock(return_value="Synthetic provider reply.")
    monkeypatch.setattr(ollama_provider, "call_ollama", captured)
    dispatcher = PubPartnerProviderDispatcher()
    monkeypatch.setattr(dispatcher, "status", AsyncMock(return_value={"alive": True}))
    for model in ("smollm2:360m-instruct-q4_K_M", "ordinary-local"):
        result = await dispatcher.dispatch(turn, {"provider": "ollama", "model": model})
        assert result.ok, result.error
        prompt = captured.call_args.args[0]
        assert text in prompt and exceptions[0] in prompt
