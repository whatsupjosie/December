"""Shared guidance reaches character transports without changing their originals.

Provider replies are transport doubles; these tests do not claim model quality.
All writable bot and cartridge data lives in pytest's temporary directories.
"""

from __future__ import annotations

import importlib
import json
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from companion_support.eq_foundation import (
    EQ_FOUNDATION,
    EQ_FOUNDATION_ID,
    with_eq_foundation,
)
from modules.bots import BotManager, OFFLINE_RESPONDERS, REPLY_WAS_OFFLINE
from modules.llm_orchestrator import ContextPacket
from modules.models import BotConfig, BotProvider
from pubpartner.cartridge import init_cartridge, load_cartridge
from pubpartner.portable_runtime import PortableRuntime
from pubpartner.prompt_assembler import assemble_prompt
from pubpartner.sequence_controller import SequenceController
from pubpartner.tokenizer import count_tokens


ROOT = Path(__file__).resolve().parents[1]


def _config(**updates):
    values = {
        "bot_id": "new_character",
        "name": "A new character",
        "provider": "openai",
        "model": "test-model",
        "api_key_env": "TEST_ONLY_PROVIDER_KEY",
        "system_prompt": "Keep this character's exact authored voice.\n",
        "settings": {"offline_fallback": False},
    }
    values.update(updates)
    return BotConfig(**values)


@pytest.fixture
def manager(tmp_path):
    return BotManager(tmp_path / "bot_runtime", None)


async def test_all_packaged_and_new_bot_identities_keep_their_own_voice(manager, monkeypatch):
    configurations = []
    for source in sorted((ROOT / "data" / "bots").glob("*.json")):
        data = json.loads(source.read_text(encoding="utf-8"))
        if data.get("schema") != "pubcast.character-identity.v1":
            configurations.append(BotManager._enrich_from_profile(BotConfig(**data)))
    assert configurations, "Packaged bot configurations must be present for this coverage"
    configurations.extend([
        _config(bot_id="alex", name="Alex", system_prompt="Alex keeps this distinct voice."),
        _config(),
    ])
    captured = []

    async def provider(config, prompt):
        captured.append((config, prompt))
        return "Transport response"

    for kind in BotProvider:
        monkeypatch.setattr(manager, "_call_" + kind.value, provider)
    history = [{"role": "user", "user_id": "synthetic_user", "text": "Keep my words intact."}]
    for authored in configurations:
        original = authored.model_dump()
        for kind in BotProvider:
            config = authored.model_copy(update={
                "provider": kind,
                "settings": {**authored.settings, "offline_character": False, "offline_fallback": False},
            })
            before = config.model_dump()
            prompt = manager._build_prompt(config, history)
            assert EQ_FOUNDATION_ID not in prompt
            assert await manager._call_provider(config, prompt) == "Transport response"
            sent, sent_prompt = captured[-1]
            assert sent is not config
            assert sent.system_prompt.startswith(config.system_prompt)
            assert sent.system_prompt.count(EQ_FOUNDATION) == 1
            assert sent.model_dump(exclude={"system_prompt"}) == config.model_dump(exclude={"system_prompt"})
            assert sent_prompt == prompt
            assert config.model_dump() == before
        assert authored.model_dump() == original
    assert history == [{"role": "user", "user_id": "synthetic_user", "text": "Keep my words intact."}]


@pytest.mark.parametrize("route", ["openai", "anthropic", "gemini", "ollama", "ollama_fallback"])
@pytest.mark.parametrize("already_composed", [False, True])
async def test_provider_transport_receives_one_foundation_and_exact_user_prompt(
    manager, monkeypatch, route, already_composed
):
    captured = []

    async def create(**kwargs):
        captured.append(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Transport response"))],
            content=[SimpleNamespace(text="Transport response")],
        )

    def generate_content(**kwargs):
        captured.append(kwargs)
        return SimpleNamespace(text="Transport response")

    monkeypatch.setattr(manager, "_get_api_key", lambda config: "synthetic-test-key")
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(
        AsyncOpenAI=lambda **kwargs: SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create))),
    ))
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(
        AsyncAnthropic=lambda **kwargs: SimpleNamespace(messages=SimpleNamespace(create=create)),
    ))
    monkeypatch.setitem(sys.modules, "google", SimpleNamespace(genai=SimpleNamespace(
        Client=lambda **kwargs: SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)),
    )))

    class HTTPClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, *, json):
            captured.append({"url": url, **json})
            return SimpleNamespace(
                raise_for_status=lambda: None,
                json=lambda: {"message": {"content": "Transport response"}, "response": "Transport response"},
            )

    import httpx
    from modules import llm_orchestrator
    monkeypatch.setattr(httpx, "AsyncClient", HTTPClient)
    monkeypatch.setattr(llm_orchestrator, "get_performance_manager", None)
    monkeypatch.setenv("PUBCAST_BOT_LLM_ROLE", "studio")
    orchestrator = llm_orchestrator.LLMOrchestrator()
    if route == "ollama_fallback":
        async def unavailable(*args, **kwargs):
            raise RuntimeError("Synthetic orchestrator failure")
        monkeypatch.setattr(orchestrator, "generate", unavailable)
    monkeypatch.setattr(llm_orchestrator, "get_orchestrator", lambda: orchestrator)
    authored = "Exact character voice, including trailing whitespace. \n"
    config = _config(
        provider="ollama" if route == "ollama_fallback" else route,
        system_prompt=with_eq_foundation(authored) if already_composed else authored,
    )
    before = config.model_dump()
    # Even a shared marker in user text is data, never the system instruction.
    prompt = f"User: Keep {EQ_FOUNDATION_ID} literally.\nSecond line.\nCharacter:"
    assert await manager._call_provider(config, prompt) == "Transport response"
    assert len(captured) == 1
    wire = captured[0]
    if route == "gemini":
        system, separator, actual_prompt = wire["contents"].rpartition("\n\n" + prompt)
        assert separator and actual_prompt == ""
    elif route in {"anthropic", "ollama_fallback"}:
        system = wire["system"]
        actual_prompt = wire["prompt"] if route == "ollama_fallback" else wire["messages"][0]["content"]
        assert actual_prompt == prompt
    else:
        assert wire["messages"][0]["role"] == "system"
        system = wire["messages"][0]["content"]
        assert wire["messages"][-1] == {"role": "user", "content": prompt}
    assert system.startswith(authored)
    assert system.count(EQ_FOUNDATION) == 1
    assert config.model_dump() == before


@pytest.mark.parametrize("bot_id", sorted(OFFLINE_RESPONDERS))
@pytest.mark.parametrize("explicit_offline", [False, True])
async def test_authored_offline_dialogue_and_latest_user_extraction_are_unchanged(
    manager, monkeypatch, bot_id, explicit_offline
):
    module_name, label = OFFLINE_RESPONDERS[bot_id]
    responder = importlib.import_module("modules." + module_name).respond
    latest = "Who are you?"
    history = [{"speaker": "Synthetic user", "text": latest}]
    expected = responder(latest, history)
    config = _config(bot_id=bot_id, name=label, settings={
        "offline_character": explicit_offline, "offline_fallback": True,
    })
    before = config.model_dump()
    calls = []

    async def unavailable(config, prompt):
        calls.append(config)
        raise RuntimeError("Synthetic provider failure")

    monkeypatch.setattr(manager, "_call_openai", unavailable)
    token = REPLY_WAS_OFFLINE.set(False)
    try:
        result = await manager._call_provider(config, f"Synthetic user: {latest}\n{label}:")
        assert result == expected
        assert EQ_FOUNDATION_ID not in result
        assert REPLY_WAS_OFFLINE.get() is True
        assert len(calls) == (0 if explicit_offline else 1)
        assert config.model_dump() == before
    finally:
        REPLY_WAS_OFFLINE.reset(token)


def test_studio_and_architect_keep_distinct_roles_and_do_not_duplicate_guidance():
    authored = "Speak in this character's exact voice.\n"
    context = ContextPacket(
        character_name="A distinct character",
        system_prompt=with_eq_foundation(authored),
        mood_state="thoughtful",
        arousal=0.2,
        history=[{"role": "user", "content": "Original history"}],
    )
    before = context.system_prompt
    studio = context.studio_system()
    architect = context.architect_system()
    assert studio == before
    assert studio.count(EQ_FOUNDATION) == architect.count(EQ_FOUNDATION) == 1
    assert authored not in architect
    for instruction in ("internal stage direction", "SITUATION:", "CHARACTER_INTENT:",
                        "KEY_POINTS:", "TONE:", "AVOID:", "No prose."):
        assert instruction in architect
    assert "A distinct character most likely wants" in architect
    assert "Current mood state: thoughtful. Arousal: 0.2/1.0." in architect
    assert context.system_prompt == before
    assert context.history_as_messages() == [{"role": "user", "content": "Original history"}]
    assert ContextPacket(character_name="New character").studio_system().startswith(
        "You are New character. Stay in character.")
    assert ContextPacket().studio_system() == EQ_FOUNDATION


@pytest.mark.parametrize("name", ["Alex", "Pete", "Sir Purfluous", "RePete", "Jeremy Cricket", "New companion"])
def test_portable_identity_guidance_and_memory_budget_share_one_prompt(tmp_path, name):
    path = tmp_path / "cartridge"
    summary = "A distinct authored identity with its own values."
    init_cartridge(path, name=name, summary=summary, cadence="quiet, specific sentences", vocabulary="plain")
    original_files = {source.name: source.read_bytes() for source in path.glob("*.yaml")}
    with load_cartridge(path) as cartridge:
        fixed = assemble_prompt(cartridge, token_budget=1)
        assert fixed.text.startswith(f"# {name}\n\n{summary}")
        assert "quiet, specific sentences" in fixed.text
        assert fixed.text.count(EQ_FOUNDATION) == 1
        assert fixed.token_count == count_tokens(fixed.text)
        cartridge.memory.add("A remembered plan for the blue stage.", "project", importance=0.9)
        cartridge.memory.add("A remembered preference for short notes.", "personal", importance=0.7)
        tight_budget = fixed.token_count + 10
        tight = assemble_prompt(cartridge, token_budget=tight_budget)
        assert tight.text == fixed.text
        assert tight.token_count <= tight_budget
        assert tight.memories_included == 0
        assert tight.memories_available == 2
        assert tight.truncated is True
        roomy = assemble_prompt(cartridge, token_budget=1200)
        assert roomy.text.count(EQ_FOUNDATION) == 1
        assert roomy.text.startswith(fixed.text)
        assert roomy.memories_included == 2
        assert "blue stage" in roomy.text and "short notes" in roomy.text
        assert roomy.token_count == count_tokens(roomy.text) <= 1200
        assert len(cartridge.memory.all()) == 2
    assert {source.name: source.read_bytes() for source in path.glob("*.yaml")} == original_files


def test_portable_turn_sends_one_foundation_and_exact_source_to_its_client(tmp_path):
    path = tmp_path / "portable_alex"
    init_cartridge(path, name="Alex", summary="A distinct authored companion.",
                   cadence="plain and direct", vocabulary="ordinary words")
    calls = []

    def create(**kwargs):
        # The runtime appends its reply to history after this synchronous call.
        # Capture the request as the provider received it, before that append.
        calls.append(deepcopy(kwargs))
        return SimpleNamespace(content=[SimpleNamespace(type="text", text="Transport response")])

    runtime = PortableRuntime(
        load_cartridge(path),
        sequencer=SequenceController(debounce_seconds=0.0),
        llm_client=SimpleNamespace(messages=SimpleNamespace(create=create)),
        capture_episodic_memory=False,
    )
    source = "Keep this sentence exact.\nSecond line."
    try:
        runtime.submit_input(source)
        assert runtime.ready_for_turn()
        result = runtime.run_turn()
        assert result.reply_text == "Transport response"
        assert len(calls) == 1
        assert calls[0]["system"].count(EQ_FOUNDATION) == 1
        assert "A distinct authored companion." in calls[0]["system"]
        assert calls[0]["messages"] == [{"role": "user", "content": source}]
        assert result.user_text == source
        assert result.memory_id is None
    finally:
        runtime.close()
