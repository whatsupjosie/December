"""Prompt delivery for optional wired roles and the host's Evo Pete route.

These tests inspect real builders and routing with a recorded inference
boundary. They do not assert the behavior of a live language model.
"""

from dataclasses import asdict

import pytest

from companion_support.eq_foundation import EQ_FOUNDATION, EQ_FOUNDATION_ID
from modules.wired.wired_orchestrator import (
    AgentConfig as RoomAgentConfig,
    CareLevel,
    ConversationTurn,
    WiredOrchestrator,
)


@pytest.mark.parametrize("agent_id", ["pete", "sheila", "horace", "custom-alex"])
def test_wired_gpt_preserves_each_voice_and_receives_shared_foundation(agent_id):
    # The wired GPT adapter deliberately requires this optional provider SDK.
    # Other secondary-path tests remain runnable without it.
    pytest.importorskip("openai")
    from modules.wired.gpt_adapter import AgentConfig, DEFAULT_AGENTS, GPTAdapter

    if agent_id == "custom-alex":
        agent = AgentConfig(
            agent_id=agent_id,
            name="Alex",
            role="Emotional reader",
            personality="Observant and direct",
            system_prompt_template=(
                "You are Alex. Give an advisory reading, not a decision.\n"
                "{eq_context}\n{memory_context}\n{tone_guidance}"
            ),
        )
    else:
        agent = DEFAULT_AGENTS[agent_id]
    before = asdict(agent)
    eq_result = {
        "prompt_injection": "Observation is tentative.",
        "memory_context": "A permitted test memory about a prop.",
        "routing": {"care_name": "ATTENTIVE"},
    }
    # This builder has no client dependency; do not create a paid provider.
    prompt = GPTAdapter._build_system_prompt(None, agent, eq_result)
    authored = agent.system_prompt_template.format(
        eq_context=eq_result["prompt_injection"],
        memory_context=eq_result["memory_context"],
        tone_guidance="Show genuine attention. The person needs to feel heard.",
    )

    assert prompt.startswith(authored)
    assert prompt.count(EQ_FOUNDATION) == 1
    assert asdict(agent) == before
    assert eq_result["memory_context"] in prompt


@pytest.mark.parametrize("name", ["Alex", "Jeremy", "Visiting director"])
def test_wired_room_adds_foundation_before_unmodified_context(name):
    agent = RoomAgentConfig("test-role", name, specialties=["production"])
    history = [ConversationTurn("prior", "user", "guest", "I laughed, but it still hurt.")]
    source = "No jokes. Help me set the next shot."
    memory = "Authorized context only: a camera is on the left."
    prompt = WiredOrchestrator._build_prompt(
        None, agent, source, CareLevel.ATTENTIVE, memory, history,
    )

    assert prompt.startswith(f"You are {name}, a character")
    assert prompt.count(EQ_FOUNDATION) == 1
    assert prompt.index(EQ_FOUNDATION) < prompt.index(memory)
    assert f"guest: {history[0].text}" in prompt
    assert f"User just said: {source}" in prompt
    assert prompt.endswith(f"Respond as {name} would, staying in character. Be concise but warm.")
    assert EQ_FOUNDATION_ID not in source
    assert history[0].text == "I laughed, but it still hurt."


@pytest.mark.asyncio
async def test_evo_pete_host_route_receives_one_system_foundation_without_prompt_duplication():
    from modules.evo.epete import EPete, SystemAlert
    from modules.evo.pete import PETE_SYSTEM_PROMPT, PeteCharacter
    from modules.evo_host import EVOInferenceBackend

    recorded = []

    class RecordingInference:
        async def generate_text(self, prompt, **kwargs):
            # Exercise the same ContextPacket system builder the host's
            # Studio route uses; replace only the language-model boundary.
            recorded.append((prompt, kwargs["context"].studio_system(), kwargs))
            return {"text": "Recorded provider reply."}

    engine = EPete(llm_backend=EVOInferenceBackend(RecordingInference()))
    pete = PeteCharacter(engine)
    pete._receive_system_alert(SystemAlert(
        condition="test-alert",
        level="info",
        pete_prompt="Tell the user that the microphone is ready.",
        facts={"microphone_ready": True},
    ))

    await pete.speak("Please give me the next shot.")

    assert len(recorded) == 2  # ordinary speech and the pending spoken alert
    assert recorded[0][0].startswith(PETE_SYSTEM_PROMPT)
    assert recorded[1][0] == "Tell the user that the microphone is ready."
    for prompt, system, kwargs in recorded:
        assert EQ_FOUNDATION not in prompt
        assert system.count(EQ_FOUNDATION) == 1
        assert kwargs["requested_route"] == "studio"
        assert kwargs["allow_fallback"] is False


@pytest.mark.asyncio
async def test_optional_companion_runner_streams_with_foundation_and_exact_user_turn():
    from modules.wired.companion_runner import BASE_IDENTITY, CompanionRunner

    recorded = []

    class RecordingAdapter:
        async def stream(self, **kwargs):
            recorded.append(kwargs)
            yield "Start with the next camera position."

    runner = CompanionRunner(RecordingAdapter(), user_id="test-user", session_id="test-session")
    source = "No jokes. Help me plan the next shot.\nKeep it brief."
    response = "".join([part async for part in runner.chat(source)])

    assert response == "Start with the next camera position."
    assert len(recorded) == 1
    assert recorded[0]["system"].startswith(BASE_IDENTITY)
    assert recorded[0]["system"].count(EQ_FOUNDATION) == 1
    assert recorded[0]["prompt"] == source
    assert recorded[0]["history"] == []


@pytest.mark.parametrize("already_composed", [False, True])
def test_optional_response_composer_payload_keeps_foundation_once_and_source(already_composed, monkeypatch):
    from companion_support.eq_foundation import with_eq_foundation
    from modules.wired.pubcast_runtime import PubCastRuntime
    from modules.wired.response_composer import ResponseComposer

    authored = ResponseComposer.IDENTITY
    if already_composed:
        monkeypatch.setattr(ResponseComposer, "IDENTITY", with_eq_foundation(authored))
    runtime = PubCastRuntime("test-user", "test-session", autonomous=False)
    source = "I want to finish the camera plan.  Can you help?\n"
    prompt = runtime.process_to_prompt(source)
    payload = prompt.to_api_payload()

    assert prompt.system_prompt.startswith(authored)
    assert prompt.system_prompt.count(EQ_FOUNDATION) == 1
    assert payload["system"] == prompt.system_prompt
    assert payload["messages"] == [{"role": "user", "content": source}]
    assert "## WHAT YOU KNOW RIGHT NOW" in prompt.system_prompt
    assert payload["max_tokens"] == prompt.max_tokens
    assert payload["temperature"] == prompt.temperature
