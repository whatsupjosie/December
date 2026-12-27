"""Prompt-delivery regressions; recorded providers are not behavioral evaluations."""

import copy
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from companion_support.eq_foundation import (
    EQ_FOUNDATION,
    EQ_FOUNDATION_ID,
    EQ_READER_GUIDANCE,
    with_eq_foundation,
)
from modules.affect_form_filler import COMPACT_INSTRUCTIONS, FormFiller, compact_prompt
from modules.pubpartner_provider import PubPartnerProviderDispatcher, _friend_generation_contract
from modules.pubpartner_rephrase import AlexRephrasingEngine, REPHRASE_RULES
from modules.situation_reading import FORM_INSTRUCTIONS, build_form_prompt
from modules.smollm_prompt import render_chat


def turn(name="Alex"):
    source = "I laughed, but I still miss them.  Please help with the invitation.\n"
    packet = {
        "f": {"name": name, "role": "Keep your assigned responsibility", "tone": "own voice"},
        "msg": {"text": source, "ref": {"sha256": hashlib.sha256(source.encode()).hexdigest()}},
        "history": [{"role": "user", "content": "We are planning a memorial."}],
        "alex": {"emotional_coordination": {"private_internal": "not for the model"}},
        "m": [{"txt": "Use the blue invitation design.", "src": "user"}],
        "out": "One practical next step",
    }
    return {"fcp1": packet, "llm_prompt_json": json.dumps(packet),
            "llm_prompt_text": "@FCP1\n" + json.dumps(packet),
            "prompt_policy": {"include_source_text": True}}


def test_composition_preserves_authored_text_and_does_not_trust_a_label_alone():
    authored = f"  Keep this voice exactly.\nMention [{EQ_FOUNDATION_ID}] in the manual.\n"
    composed = with_eq_foundation(authored)
    assert composed.startswith(authored)
    assert composed.count(EQ_FOUNDATION) == 1
    assert with_eq_foundation(composed) == composed
    assert with_eq_foundation("") == EQ_FOUNDATION


@pytest.mark.parametrize("name", ["Alex", "Jeremy", "Pete", "Horus", "Security", "New guest character"])
@pytest.mark.parametrize("profile", ["full", "compact"])
def test_local_profiles_deliver_same_foundation_with_exact_source_and_role(name, profile):
    data = turn(name)
    before = copy.deepcopy(data)
    source, system, history, evidence = render_chat(data, profile=profile)
    assert system.count(EQ_FOUNDATION) == 1
    assert name in system and "Keep your assigned responsibility" in system
    assert "One practical next step" in system
    assert "private_internal" not in system
    assert source == data["fcp1"]["msg"]["text"]
    assert history == data["fcp1"]["history"]
    assert EQ_FOUNDATION_ID not in source
    assert EQ_FOUNDATION_ID not in json.dumps(history)
    assert data == before
    assert evidence["eq_foundation"] == EQ_FOUNDATION_ID
    wire = json.dumps([{"role": "system", "content": system}, *history,
                       {"role": "user", "content": source}], ensure_ascii=False, separators=(",", ":"))
    assert evidence["effective_messages_sha256"] == hashlib.sha256(wire.encode()).hexdigest()


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["openai", "anthropic", "gemini", "mistral", "groq", "xai", "opencode_zen"])
async def test_universal_dispatch_delivers_guidance_in_system_without_rewriting_packet(monkeypatch, provider):
    from modules import llm_framework

    captured = AsyncMock(return_value="Synthetic transport reply.")
    adapter = SimpleNamespace(is_available=lambda: True, complete=captured)
    monkeypatch.setattr(llm_framework, "get_adapter_for_provider", lambda *a, **k: adapter)
    dispatcher = PubPartnerProviderDispatcher()
    monkeypatch.setattr(dispatcher, "_resolve_credentials", lambda *a, **k: (provider, "test-only", "test-model", "test"))
    data = turn("Security")
    before = copy.deepcopy(data)
    result = await dispatcher.dispatch(data, {"provider": provider, "model": "test-model"})
    assert result.ok, result.error
    assert captured.await_count == 1
    assert captured.call_args.args[0] == data["llm_prompt_text"]
    assert captured.call_args.kwargs["system"].count(EQ_FOUNDATION) == 1
    assert "Security's established voice" in captured.call_args.kwargs["system"]
    assert data == before


@pytest.mark.asyncio
@pytest.mark.parametrize("model", ["ordinary-local", "smollm2:360m-instruct-q4_K_M"])
async def test_ollama_including_starter_replacement_retains_foundation(monkeypatch, model):
    from modules import ollama_provider

    captured = AsyncMock(return_value="Synthetic transport reply.")
    monkeypatch.setattr(ollama_provider, "call_ollama", captured)
    dispatcher = PubPartnerProviderDispatcher()
    monkeypatch.setattr(dispatcher, "status", AsyncMock(return_value={"alive": True}))
    data = turn("Horus")
    result = await dispatcher.dispatch(data, {"provider": "ollama", "model": model})
    assert result.ok, result.error
    prompt = captured.call_args.args[0]
    assert prompt.count(EQ_FOUNDATION) == 1
    assert "Horus" in prompt
    if model.startswith("smollm2:"):
        assert prompt.endswith("User: " + data["fcp1"]["msg"]["text"])
        assert "@FCP1" not in prompt
    else:
        assert prompt.endswith(data["llm_prompt_text"])


@pytest.mark.asyncio
async def test_starter_fallback_keeps_already_composed_contract(monkeypatch):
    from modules import ollama_provider

    captured = AsyncMock(return_value="Synthetic transport reply.")
    monkeypatch.setattr(ollama_provider, "call_ollama", captured)
    dispatcher = PubPartnerProviderDispatcher()
    monkeypatch.setattr(dispatcher, "status", AsyncMock(return_value={"alive": True}))
    data = turn()
    del data["llm_prompt_json"]
    result = await dispatcher.dispatch(data, {"provider": "ollama", "model": "smollm2:360m-instruct-q4_K_M"})
    assert result.ok, result.error
    from modules.twoi_wordnet import OFFER
    assert captured.call_args.args[0] == _friend_generation_contract(dict(data, _word_reference=OFFER)) + "\n\n" + data["llm_prompt_text"]


@pytest.mark.asyncio
@pytest.mark.parametrize("explicit_limit", [False, True])
async def test_ollama_context_reserves_space_for_guidance_and_long_identity(monkeypatch, explicit_limit):
    from modules import ollama_provider

    captured = AsyncMock(return_value="Synthetic transport reply.")
    monkeypatch.setattr(ollama_provider, "call_ollama", captured)
    dispatcher = PubPartnerProviderDispatcher()
    monkeypatch.setattr(dispatcher, "status", AsyncMock(return_value={"alive": True}))
    data = turn("A" * 80)
    data["token_estimate"] = {"estimated_tokens": 3440}
    config = {"provider": "ollama", "model": "ordinary-local", "max_tokens": 256}
    if explicit_limit:
        config["num_ctx"] = 4096
    result = await dispatcher.dispatch(data, config)
    assert result.ok, result.error
    if explicit_limit:
        assert captured.call_args.kwargs["num_ctx"] == 4096
        assert "model context may be too small for full friend memory and reply" in result.warnings
    else:
        assert captured.call_args.kwargs["num_ctx"] > 4096
        assert not result.warnings


def test_reader_context_stays_an_observation_form_not_a_conversational_prompt():
    source = "I laughed, but I'm not okay.  No jokes; help with the invitations.\n"
    prior = ["Their friend died."]
    rejected = ["happy"]
    for prompt, instructions in (
        (compact_prompt(source, recent_turns=prior, rejected_readings=rejected), COMPACT_INSTRUCTIONS),
        (build_form_prompt(source, recent_turns=prior, rejected_readings=rejected), FORM_INSTRUCTIONS),
    ):
        assert prompt.count(EQ_READER_GUIDANCE) == 1
        assert EQ_FOUNDATION not in prompt
        assert instructions in prompt
        assert prompt.index(EQ_READER_GUIDANCE) < prompt.index(instructions)
        assert prompt.endswith("The message to read:\n" + source)
        assert prior[0] in prompt and "happy" in prompt
    assert prior == ["Their friend died."] and rejected == ["happy"]


def test_form_filler_transmits_guidance_and_preserves_parser_grammar_and_cache(monkeypatch):
    calls = []
    response = "E=my friend died => loss,someone_close,heavy,days\nS=mixed,yes\nT=joking\nA=task,no\nL=no\nC=none\nU=none"

    def completion(**kwargs):
        calls.append(kwargs)
        return {"choices": [{"message": {"content": response}}]}

    filler = FormFiller()
    filler._llm = SimpleNamespace(create_chat_completion=completion)
    filler._grammar = object()
    monkeypatch.setattr(filler, "_load", lambda: True)
    source = "My friend died. I have mixed feelings; I joked, but please help with the invitations."
    first = filler.fill(source)
    assert first["events"][0]["kind"] == "loss"
    assert first["self_report"] == "mixed" and first["asked_for"] == "task"
    assert calls[0]["messages"][0]["content"].count(EQ_READER_GUIDANCE) == 1
    assert calls[0]["messages"][0]["content"].endswith("The message to read:\n" + source)
    assert calls[0]["grammar"] is filler._grammar
    assert filler.fill(source) == first and len(calls) == 1


def test_rephrase_keeps_foundation_once_and_preserves_fidelity_rules():
    calls = []

    def generate(system, user):
        calls.append((system, user))
        return "The deadline is March 14 and the fee is $65."

    voice = "You are Alex. Warm and direct."
    engine = AlexRephrasingEngine(generate)
    result = engine.restore("Certainly, the deadline is March 14 and the fee is $65. Hope this helps!",
                            voice_prompt=with_eq_foundation(voice))
    assert calls and calls[0][0].count(EQ_FOUNDATION) == 1
    assert voice in calls[0][0] and REPHRASE_RULES in calls[0][0]
    assert EQ_FOUNDATION_ID not in calls[0][1]
    assert "March 14" in result.friend_response and "$65" in result.friend_response
