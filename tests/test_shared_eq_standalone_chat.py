"""The callable standalone chat keeps shared guidance through provider fallback.

These are prompt-boundary checks with synthetic profiles and model responses.
Only temporary conversation logs are written; no host or model is started.
"""

from copy import deepcopy
from dataclasses import asdict
import json
from types import SimpleNamespace

import pytest

from companion_support.eq_foundation import EQ_FOUNDATION, EQ_FOUNDATION_ID
from modules import pub_partner_chat as chat
from modules.ai_runtime import AIProfile, AIRuntimeConfig
from modules.ai_runtime_slots import DEFAULT_MODEL_SLOTS


@pytest.mark.parametrize("role", sorted(chat.SYSTEM_PROMPTS))
@pytest.mark.parametrize("primary_fails", [False, True])
async def test_standalone_primary_and_fallback_keep_role_source_and_advisory(
    tmp_path, monkeypatch, role, primary_fails
):
    names = {slot[key] for slot in DEFAULT_MODEL_SLOTS.values()
             for key in ("profile", "fallback_profile")}
    config = AIRuntimeConfig(
        config_path=tmp_path / "synthetic_profiles.json",
        active_profile=DEFAULT_MODEL_SLOTS["alex"]["profile"],
        default_options={},
        profiles={name: AIProfile(name=name, backend="ollama", model=name) for name in names},
    )
    original_config = asdict(config)
    original_prompts = dict(chat.SYSTEM_PROMPTS)
    monkeypatch.setattr(chat, "load_ai_runtime_config", lambda root: config)
    advisory = "Quiet advisory: give the person room to finish."
    bridge = SimpleNamespace(
        current_packet=lambda **kwargs: {"private_internal_marker": "synthetic internal data"},
        jeremy_whisper=lambda **kwargs: advisory,
    )
    calls = []

    async def generate(runtime_config, profile, message, *, system, overrides):
        assert runtime_config is config
        calls.append({"profile": profile.name, "message": message, "system": system,
                      "overrides": deepcopy(overrides)})
        if primary_fails and len(calls) == 1:
            raise RuntimeError("Synthetic primary failure")
        return SimpleNamespace(text="Provider response", model=profile.model, backend=profile.backend)

    monkeypatch.setattr(chat, "generate_with_profile", generate)
    # A marker mentioned by the person is source text, not system guidance.
    source = f"The room changed.\nKeep this marker literal: {EQ_FOUNDATION_ID}."
    body = {"role": role, "message": source, "user_id": "synthetic_owner",
            "session_id": "standalone", "options": {"temperature": 0.4}}
    original_body = deepcopy(body)
    result = await chat.chat_with_pub_partner(
        repo_root=tmp_path, data_dir=tmp_path / "runtime", body=body,
        alex_bridge=bridge, spine=None,
    )
    slot = chat.ROLE_TO_SLOT[role]
    assert result["ok"] is True
    assert result["role"] == result["requested_role"] == role
    assert result["slot"] == slot
    assert result["fallback_used"] is primary_fails
    assert result["reply"] == "Provider response"
    assert result["jeremy_whisper"] == advisory
    assert len(calls) == (2 if primary_fails else 1)
    expected_profiles = [DEFAULT_MODEL_SLOTS[slot]["profile"]]
    if primary_fails:
        expected_profiles.append(DEFAULT_MODEL_SLOTS[slot]["fallback_profile"])
    assert [call["profile"] for call in calls] == expected_profiles
    assert result["profile"] == expected_profiles[-1]
    assert result["error"].startswith("primary_failed:") if primary_fails else result["error"] == ""
    for call in calls:
        assert call["message"] == source
        assert call["system"].startswith(original_prompts[role])
        assert call["system"].count(advisory) == 1
        assert call["system"].count(EQ_FOUNDATION) == 1
        assert "synthetic internal data" not in call["system"]
        assert call["overrides"] == body["options"]
    if primary_fails:
        assert calls[0]["system"] == calls[1]["system"]
    if role == "pub_partner_alex":
        assert "Remember: this is the user's Pub partner Alex" in calls[0]["system"]
    assert body == original_body
    assert asdict(config) == original_config
    assert chat.SYSTEM_PROMPTS == original_prompts
    history_files = list((tmp_path / "runtime" / "pub_partner_chat").glob("*.jsonl"))
    assert len(history_files) == 1
    history_text = history_files[0].read_text(encoding="utf-8")
    rows = [json.loads(line) for line in history_text.splitlines()]
    assert rows[0]["direction"] == "user" and rows[0]["message"] == source
    assert rows[1]["direction"] == "assistant" and rows[1]["reply"] == "Provider response"
    assert EQ_FOUNDATION not in history_text
