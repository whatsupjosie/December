"""The default AI is chosen in one place and every caller reads it."""
import asyncio
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules import default_model, model_registry as mr  # noqa: E402
from modules.local_model_config import default_provider  # noqa: E402
from modules.pub_partner_chat import chat_with_pub_partner  # noqa: E402


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ("PUBCAST_DEFAULT_MODEL", "PUBCAST_LOCAL_MODEL_ALIAS", "PUBCAST_LOCAL_MODEL_URL",
                 "PUBCAST_LOCAL_MODEL_KEY"):
        monkeypatch.delenv(name, raising=False)


def launcher_on(monkeypatch, alias=None):
    monkeypatch.setenv("PUBCAST_LOCAL_MODEL_URL", "http://127.0.0.1:8081/v1")
    monkeypatch.setenv("PUBCAST_LOCAL_MODEL_KEY", "test-only-key")
    if alias:
        monkeypatch.setenv("PUBCAST_LOCAL_MODEL_ALIAS", alias)


def test_default_is_gemma4_e2b_q4_and_registered_and_verified():
    assert default_model.default_alias() == "gemma4-e2b"
    spec = mr.get_model(default_model.default_alias())
    assert spec.runtime == "launcher"
    assert spec.file == "gemma-4-E2B-it-Q4_0.gguf"
    assert spec.verified and len(spec.sha256) == 64


def test_one_environment_variable_changes_the_default_everywhere(monkeypatch):
    monkeypatch.setenv("PUBCAST_DEFAULT_MODEL", "llama3.2-3b")
    assert default_model.default_alias() == "llama3.2-3b"
    assert mr.launcher_alias() == "llama3.2-3b"
    launcher_on(monkeypatch)
    assert default_provider()["model"] == "llama3.2-3b"


def test_malformed_override_is_ignored_not_trusted(monkeypatch):
    monkeypatch.setenv("PUBCAST_DEFAULT_MODEL", "Bad Alias!")
    assert default_model.default_alias() == "gemma4-e2b"


def test_launcher_script_defaults_to_the_same_alias_and_names_the_installer():
    import run_smollm
    assert run_smollm.default_alias() == default_model.default_alias()
    launcher = (ROOT / "run_smollm.py").read_text(encoding="utf-8")
    assert "args.model or default_alias()" in launcher  # PubCast's model when --model is left out
    with pytest.raises(RuntimeError, match="install_local_model.ps1"):
        run_smollm.resolve_model("gemma4-e2b")  # the model file is never in the test checkout


def test_pubpartner_provider_follows_default_when_launcher_runs(monkeypatch):
    launcher_on(monkeypatch)
    choice = default_provider()
    assert choice["provider"] == "openai_compatible"
    assert choice["model"] == "gemma4-e2b"


def test_smollm2_stays_available_by_name(monkeypatch):
    launcher_on(monkeypatch, alias="smollm2")
    assert default_provider()["model"] == "smollm2"


def _config(root: Path):
    (root / "config").mkdir()
    payload = {"active_profile": "echo_test", "default_options": {"temperature": 0.0, "max_tokens": 64},
               "profiles": {"echo_test": {"backend": "echo", "model": "echo", "enabled": True},
                            "ministral_3b_local": {"backend": "echo", "model": "ministral:3b", "enabled": True},
                            "gemma3_1b_q4_local": {"backend": "echo", "model": "gemma3", "enabled": True},
                            "gemma4_compute_q5_e2b_local": {"backend": "echo", "model": "q5", "enabled": True}}}
    (root / "config" / "ai_runtime.json").write_text(json.dumps(payload), encoding="utf-8")


class RecordingSpine:
    def __init__(self):
        self.providers = []

    async def run_turn(self, **kwargs):
        self.providers.append(kwargs["provider"])
        return {"provider_result": {"ok": True, "model": kwargs["provider"].get("model"), "usage": {}},
                "friend_response": "hello"}


def _chat(tmp_path, role):
    spine = RecordingSpine()
    result = asyncio.run(chat_with_pub_partner(
        repo_root=tmp_path, data_dir=tmp_path / "data", spine=spine,
        body={"role": role, "message": "hi", "user_id": "u1"}))
    return spine, result


def test_alex_and_the_gemma_helper_use_the_one_launcher_model_when_it_runs(tmp_path, monkeypatch):
    # Jeremy is not a chat bot (Josie, 2026-12-15), so the jeremy role no longer reaches a model; the slot that
    # was called "jeremy" is now "gemma". Changed by Claude Opus 5.5 (AI, Anthropic), 2026-12-15.
    _config(tmp_path)
    launcher_on(monkeypatch)
    spine, result = _chat(tmp_path, "jeremy")
    assert spine.providers == [] and result["error"] == "jeremy_is_not_a_chat_bot"
    for role in ("pub_partner_alex", "gemma"):
        spine, result = _chat(tmp_path, role)
        assert spine.providers[0]["provider"] == "openai_compatible"
        assert spine.providers[0]["model"] == "gemma4-e2b"
        assert result["model"] == "gemma4-e2b" and result["backend"] == "launcher"
        assert result["profile"] == "launcher:gemma4-e2b"


def test_background_worker_keeps_its_own_profile_when_the_launcher_runs(tmp_path, monkeypatch):
    _config(tmp_path)
    launcher_on(monkeypatch)
    spine, result = _chat(tmp_path, "background_math")
    assert spine.providers[0]["provider"] == "runtime_profile"
    assert spine.providers[0]["profile"] == "gemma4_compute_q5_e2b_local"


def test_without_a_launcher_the_slot_profiles_answer_as_before(tmp_path):
    _config(tmp_path)
    spine, result = _chat(tmp_path, "pub_partner_alex")
    assert spine.providers[0]["provider"] == "runtime_profile"
    assert spine.providers[0]["profile"] == "ministral_3b_local"


def test_a_broken_launcher_setting_falls_back_to_profiles_instead_of_failing(tmp_path, monkeypatch):
    _config(tmp_path)
    monkeypatch.setenv("PUBCAST_LOCAL_MODEL_URL", "http://example.com/v1")  # not loopback: refused
    spine, result = _chat(tmp_path, "pub_partner_alex")
    assert spine.providers[0]["provider"] == "runtime_profile"
