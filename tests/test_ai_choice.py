"""The user's AI choice, OK picks the best available and says which, and switching on a usage limit."""
import asyncio
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.ai_choice import (  # noqa: E402
    AIChoiceService, NOTICE, candidate_key, classify_failure, label, public_config)
from modules.pubpartner_provider import ProviderResult  # noqa: E402

LAUNCHER = {"provider": "openai_compatible", "model": "gemma4-e2b", "base_url": "http://127.0.0.1:8081/v1",
            "require_api_key": True}


class FakeManager:
    def __init__(self, rows):
        self.rows = rows

    def list_user_models(self, user_id):
        return list(self.rows)


class FakeDispatcher:
    """Answers by provider; a provider listed in `fail` returns that error instead."""

    def __init__(self, *, chatgpt_models=(), saved=(), fail=None):
        self.chatgpt_models = list(chatgpt_models)
        self.byok_manager = FakeManager(saved)
        self.fail = dict(fail or {})
        self.calls = []

    async def status(self, provider="all", config=None, **_):
        if provider == "chatgpt_plan":
            return {"ok": True, "provider": provider, "available": bool(self.chatgpt_models),
                    "models": self.chatgpt_models}
        return {"ok": True, "provider": provider, "available": False}

    async def dispatch(self, turn, config):
        provider = config.get("provider")
        self.calls.append(dict(config))
        if provider in self.fail:
            return ProviderResult(ok=False, provider=provider, model=str(config.get("model") or ""),
                                  available=False, error=self.fail[provider])
        return ProviderResult(ok=True, provider=provider, model=str(config.get("model") or ""),
                              raw_response=f"reply from {provider}")


class Clock:
    def __init__(self, now=1_800_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


def service(tmp_path, dispatcher, *, internet=True, local=(), clock=None, launcher=None):
    async def net():
        return internet

    async def discover():
        return [dict(item) for item in local]

    async def find_launcher():
        return dict(launcher) if launcher else None

    return AIChoiceService(tmp_path, dispatcher, internet_check=net, discover_local=discover,
                           discover_launcher=find_launcher, clock=clock or Clock(), internet_cache_seconds=0)


def run(coro):
    return asyncio.run(coro)


# ── failure kinds ────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("error,kind", [
    ("provider dispatch failed: ModelResponseError: Hosted provider HTTP 429", "limit"),
    ("provider dispatch failed: ModelResponseError: OpenAI HTTP 429", "limit"),
    ("provider returned no usable text (HTTP 429)", "limit"),
    ("RESOURCE_EXHAUSTED: quota exceeded", "limit"),
    ("missing env/key GEMINI_API_KEY", "no_key"),
    ("provider dispatch failed: ValueError: Reconnect ChatGPT and select a model offered by this account.", "no_key"),
    ("Hosted provider HTTP 401", "no_key"),
    ("provider dispatch failed: ConnectError: [Errno -3] Temporary failure in name resolution", "offline"),
    ("Ollama is not reachable at the configured host", "unreachable"),
    ("Model endpoint returned HTTP 503", "unreachable"),
    ("Gemini blocked this request", "other"),
])
def test_failures_are_told_apart(error, kind):
    assert classify_failure(error) == kind


# ── saved settings never hold a secret ───────────────────────────────────────────────────────

def test_saved_choice_drops_every_secret(tmp_path):
    svc = service(tmp_path, FakeDispatcher())
    svc.set_choice("u1", {"provider": "openai", "model": "gpt-4o-mini", "api_key": "sk-SECRET",
                          "api_key_env": "OPENAI_API_KEY", "allow_inline_key": True,
                          "extra_headers": {"Authorization": "Bearer SECRET"}, "credential_model_id": "cred-1"})
    files = list((tmp_path / "pubpartner" / "ai_choice").glob("*.json"))
    assert len(files) == 1
    text = files[0].read_text(encoding="utf-8")
    assert "SECRET" not in text and "api_key" not in text and "extra_headers" not in text
    assert json.loads(text)["choice"] == {"provider": "openai", "model": "gpt-4o-mini", "credential_model_id": "cred-1"}
    assert "u1" not in files[0].name  # the file name is a hash, not the user's name


def test_no_choice_means_the_notice(tmp_path):
    state = service(tmp_path, FakeDispatcher()).state("u1")
    assert state["needs_choice"] is True and state["notice"] == NOTICE
    assert "OK" in NOTICE and "tell you which" in NOTICE


# ── OK picks the best available and says which ───────────────────────────────────────────────

def test_ok_with_internet_picks_chatgpt_plan_first_then_gemini(tmp_path):
    saved = [{"model_id": "g1", "provider": "gemini", "model_name": "gemini-flash", "status": "ready"},
             {"model_id": "a1", "provider": "anthropic", "model_name": "claude-haiku", "status": "ready"}]
    svc = service(tmp_path, FakeDispatcher(chatgpt_models=["gpt-5"], saved=saved), local=[LAUNCHER])
    report = run(svc.pick_best("u1"))
    assert report["picked"] == {"provider": "chatgpt_plan", "model": "gpt-5"}
    assert report["label"] == "ChatGPT account (gpt-5)"
    assert report["backups"][0] == "Google Gemini (gemini-flash)"
    assert "Picked ChatGPT account (gpt-5)" in report["message"] and "next in line" in report["message"]
    state = svc.state("u1")
    assert state["needs_choice"] is False and state["chosen_by"] == "best_available"


def test_ok_without_chatgpt_picks_gemini(tmp_path):
    saved = [{"model_id": "o1", "provider": "openai", "model_name": "gpt-4o-mini", "status": "ready"},
             {"model_id": "g1", "provider": "gemini", "model_name": "gemini-flash", "status": "ready"}]
    report = run(service(tmp_path, FakeDispatcher(saved=saved), local=[LAUNCHER]).pick_best("u1"))
    assert report["picked"]["provider"] == "gemini"


def test_ok_without_internet_picks_the_local_model(tmp_path):
    saved = [{"model_id": "g1", "provider": "gemini", "model_name": "gemini-flash", "status": "ready"}]
    svc = service(tmp_path, FakeDispatcher(chatgpt_models=["gpt-5"], saved=saved), internet=False, local=[LAUNCHER])
    report = run(svc.pick_best("u1"))
    assert report["picked"]["provider"] == "openai_compatible"
    assert report["label"] == "Local AI on this device (gemma4-e2b)"
    assert "no internet" in report["why"]
    options = run(svc.options("u1"))["options"]
    assert [row["reason"] for row in options if row["provider"] == "gemini"] == ["no internet"]


def test_ok_with_nothing_available_says_so_and_picks_nothing(tmp_path):
    svc = service(tmp_path, FakeDispatcher(), internet=False)
    report = run(svc.pick_best("u1"))
    assert report["picked"] is None
    assert "No AI is available right now" in report["message"] and "no internet" in report["message"]
    assert svc.state("u1")["needs_choice"] is True


def test_a_key_marked_broken_is_not_offered(tmp_path):
    saved = [{"model_id": "g1", "provider": "gemini", "model_name": "gemini-flash", "status": "error"}]
    report = run(service(tmp_path, FakeDispatcher(saved=saved), local=[LAUNCHER]).pick_best("u1"))
    assert report["picked"]["provider"] == "openai_compatible"


# ── switching on a usage limit ───────────────────────────────────────────────────────────────

def test_limit_switches_to_the_next_ai_and_says_so(tmp_path):
    saved = [{"model_id": "g1", "provider": "gemini", "model_name": "gemini-flash", "status": "ready"}]
    dispatcher = FakeDispatcher(chatgpt_models=["gpt-5"], saved=saved,
                                fail={"chatgpt_plan": "provider dispatch failed: ModelResponseError: OpenAI HTTP 429"})
    svc = service(tmp_path, dispatcher, local=[LAUNCHER])
    result, switch = run(svc.dispatch("u1", {}, {"provider": "chatgpt_plan", "model": "gpt-5"}))
    assert result.ok and result.provider == "gemini"
    assert switch["switched"] is True and switch["reason"] == "limit"
    assert switch["message"] == ("ChatGPT account (gpt-5) hit its usage limit, so Google Gemini (gemini-flash) "
                                 "answered instead.")
    assert switch["message"] in result.warnings
    assert svc.state("u1")["last_switch"]["to"] == "Google Gemini (gemini-flash)"


def test_a_limited_ai_is_paused_then_tried_again_after_its_cooldown(tmp_path):
    clock = Clock()
    saved = [{"model_id": "g1", "provider": "gemini", "model_name": "gemini-flash", "status": "ready"}]
    dispatcher = FakeDispatcher(chatgpt_models=["gpt-5"], saved=saved, fail={"chatgpt_plan": "OpenAI HTTP 429"})
    svc = service(tmp_path, dispatcher, local=[LAUNCHER], clock=clock)
    chosen = {"provider": "chatgpt_plan", "model": "gpt-5"}
    run(svc.dispatch("u1", {}, chosen))
    dispatcher.calls.clear()
    # Next turn: the paused AI is not called again; the backup answers straight away.
    result, switch = run(svc.dispatch("u1", {}, chosen))
    assert [call["provider"] for call in dispatcher.calls] == ["gemini"]
    assert "is paused because it hit its usage limit" in switch["message"]
    # After the cooldown the chosen AI is tried first again.
    clock.now += 601
    dispatcher.fail.clear()
    dispatcher.calls.clear()
    result, switch = run(svc.dispatch("u1", {}, chosen))
    assert switch is None and result.provider == "chatgpt_plan"
    assert [call["provider"] for call in dispatcher.calls] == ["chatgpt_plan"]


def test_repeated_limits_wait_longer(tmp_path):
    clock = Clock()
    svc = service(tmp_path, FakeDispatcher(fail={"gemini": "HTTP 429"}), clock=clock)
    config = {"provider": "gemini", "model": "gemini-flash", "credential_model_id": "g1"}
    first = svc._cool("u1", config, "limit")
    second = svc._cool("u1", config, "limit")
    assert second["strikes"] == 2 and second["until"] - clock.now == 2 * (first["until"] - clock.now)


def test_a_refusal_is_reported_not_hidden_by_switching(tmp_path):
    dispatcher = FakeDispatcher(saved=[{"model_id": "g1", "provider": "gemini", "model_name": "m", "status": "ready"}],
                                fail={"anthropic": "Anthropic response did not finish normally"})
    svc = service(tmp_path, dispatcher, local=[LAUNCHER])
    result, switch = run(svc.dispatch("u1", {}, {"provider": "anthropic", "model": "claude-haiku"}))
    assert not result.ok and switch is None
    assert [call["provider"] for call in dispatcher.calls] == ["anthropic"]


def test_nothing_else_available_reports_it_plainly(tmp_path):
    dispatcher = FakeDispatcher(fail={"gemini": "Hosted provider HTTP 429"})
    svc = service(tmp_path, dispatcher)
    result, switch = run(svc.dispatch("u1", {}, {"provider": "gemini", "model": "gemini-flash"}))
    assert not result.ok
    assert switch["switched"] is False
    assert switch["message"] == "Google Gemini (gemini-flash) hit its usage limit, and no other AI could answer."


def test_auto_switch_can_be_turned_off(tmp_path):
    dispatcher = FakeDispatcher(saved=[{"model_id": "g1", "provider": "gemini", "model_name": "m", "status": "ready"}],
                                fail={"openai": "HTTP 429"})
    svc = service(tmp_path, dispatcher, local=[LAUNCHER])
    svc.set_auto_switch("u1", False)
    result, switch = run(svc.dispatch("u1", {}, {"provider": "openai", "model": "gpt-4o-mini"}))
    assert not result.ok and switch is None


def test_choosing_again_clears_that_ai_pause(tmp_path):
    svc = service(tmp_path, FakeDispatcher())
    config = {"provider": "gemini", "model": "gemini-flash"}
    svc._cool("u1", config, "limit")
    assert candidate_key(public_config(config)) in svc.state("u1")["cooling"]
    svc.set_choice("u1", config)
    assert svc.state("u1")["cooling"] == {}


def test_labels_are_plain_words():
    assert label({"provider": "chatgpt_plan", "model": "gpt-5"}) == "ChatGPT account (gpt-5)"
    assert label({"provider": "ollama", "model": "gemma4:e2b"}) == "Ollama (gemma4:e2b)"
    assert label(LAUNCHER) == "Local AI on this device (gemma4-e2b)"
    assert label(None) == "no AI"


# ── the PubPartner turn uses it ──────────────────────────────────────────────────────────────

def test_live_turn_switches_inside_the_spine_and_reports_it(tmp_path):
    from modules.pubpartner_core import PubPartnerSpine
    spine = PubPartnerSpine(tmp_path / "data")
    dispatcher = FakeDispatcher(saved=[{"model_id": "g1", "provider": "gemini", "model_name": "gemini-flash",
                                        "status": "ready"}],
                                fail={"chatgpt_plan": "OpenAI HTTP 429"})
    spine.provider_dispatcher = dispatcher
    spine.ai_choice = service(tmp_path / "data", dispatcher, local=[LAUNCHER])
    result = run(spine.run_turn(user_id="u1", session_id="s1", message="hello",
                                provider={"provider": "chatgpt_plan", "model": "gpt-5"}, allow_fallback=False))
    assert result["provider_result"]["ok"] is True
    assert result["provider_result"]["provider"] == "gemini"
    assert result["provider_switch"]["reason"] == "limit"
    assert result["provenance"]["provider"] == "gemini"  # the record names the AI that really answered


def test_provider_diagnostic_never_switches(tmp_path):
    from modules.pubpartner_core import PubPartnerSpine
    spine = PubPartnerSpine(tmp_path / "data")
    dispatcher = FakeDispatcher(saved=[{"model_id": "g1", "provider": "gemini", "model_name": "m", "status": "ready"}],
                                fail={"openai": "HTTP 429"})
    spine.provider_dispatcher = dispatcher
    spine.ai_choice = service(tmp_path / "data", dispatcher, local=[LAUNCHER])
    result = run(spine.run_turn(user_id="u1", session_id="s1", message="test",
                                provider={"provider": "openai", "model": "gpt-4o-mini"},
                                task={"mode": "provider_diagnostic"}, allow_fallback=False))
    assert result["provider_result"]["ok"] is False and result["provider_switch"] is None


def test_without_the_host_turning_it_on_turns_dispatch_as_before(tmp_path):
    from modules.pubpartner_core import PubPartnerSpine
    spine = PubPartnerSpine(tmp_path / "data")
    assert spine.ai_choice is None


# ── routes ───────────────────────────────────────────────────────────────────────────────────

def _client(tmp_path, monkeypatch, dispatcher, *, internet=True, local=()):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from modules import pubpartner_routes as routes
    from modules.pubpartner_core import PubPartnerSpine
    from modules.route_security import current_identity
    spine = PubPartnerSpine(tmp_path / "data")
    spine.provider_dispatcher = dispatcher
    spine.ai_choice = service(tmp_path / "data", dispatcher, internet=internet, local=local)
    app = FastAPI()
    app.state.pubpartner_spine = spine
    app.dependency_overrides[current_identity] = lambda: {"user_id": "owner1", "role": "owner", "authenticated": True}
    app.include_router(routes.router)
    return TestClient(app), spine


def test_routes_notice_then_ok_then_report(tmp_path, monkeypatch):
    dispatcher = FakeDispatcher(chatgpt_models=["gpt-5"])
    client, spine = _client(tmp_path, monkeypatch, dispatcher, local=[LAUNCHER])
    state = client.get("/api/pubpartner/ai-choice").json()
    assert state["needs_choice"] is True and state["notice"] == NOTICE
    picked = client.post("/api/pubpartner/ai-choice/best", json={}).json()
    assert picked["label"] == "ChatGPT account (gpt-5)" and picked["picked"]["provider"] == "chatgpt_plan"
    assert client.get("/api/pubpartner/ai-choice").json()["needs_choice"] is False
    options = client.get("/api/pubpartner/ai-choice/options").json()
    assert [row["provider"] for row in options["options"]][:2] == ["chatgpt_plan", "openai_compatible"]


def test_route_saves_the_users_own_choice_without_secrets(tmp_path, monkeypatch):
    client, spine = _client(tmp_path, monkeypatch, FakeDispatcher())
    saved = client.post("/api/pubpartner/ai-choice", json={
        "provider": {"provider": "gemini", "model": "gemini-flash", "credential_model_id": "g1", "api_key": "SECRET"},
        "auto_switch": False}).json()
    assert saved["choice"] == {"provider": "gemini", "model": "gemini-flash", "credential_model_id": "g1"}
    assert saved["chosen_by"] == "user" and saved["auto_switch"] is False
    assert client.post("/api/pubpartner/ai-choice", json={"auto_switch": "no"}).status_code == 400
    assert client.post("/api/pubpartner/ai-choice", json={"provider": ""}).status_code == 400


def test_turn_without_a_provider_uses_the_saved_choice(tmp_path, monkeypatch):
    dispatcher = FakeDispatcher()
    client, spine = _client(tmp_path, monkeypatch, dispatcher)
    client.post("/api/pubpartner/ai-choice", json={"provider": {"provider": "gemini", "model": "gemini-flash",
                                                                "credential_model_id": "g1"}})
    response = client.post("/api/pubpartner/turns/live", json={"message": "hi"})
    assert response.status_code == 200, response.text
    assert dispatcher.calls[-1]["provider"] == "gemini" and dispatcher.calls[-1]["credential_model_id"] == "g1"
    assert "ai_choice" not in response.json()


def test_turn_with_no_choice_carries_the_notice(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_LOCAL_MODEL_URL", "http://127.0.0.1:8081/v1")
    monkeypatch.setenv("PUBCAST_LOCAL_MODEL_KEY", "test-only-key")
    dispatcher = FakeDispatcher()
    client, spine = _client(tmp_path, monkeypatch, dispatcher)
    body = client.post("/api/pubpartner/turns/live", json={"message": "hi"}).json()
    assert body["ai_choice"] == {"needs_choice": True, "notice": NOTICE}
    assert dispatcher.calls[-1]["provider"] == "openai_compatible"  # the launcher default, as before


def test_host_switch_is_off_unless_the_host_asks(tmp_path):
    from modules import pubpartner_routes as routes
    off = routes.configure_pubpartner_spine(data_dir=tmp_path / "a")
    assert off.ai_choice is None
    on = routes.configure_pubpartner_spine(data_dir=tmp_path / "b", ai_choice=True)
    assert isinstance(on.ai_choice, AIChoiceService)


def test_local_ollama_choice_carries_its_address_as_host(tmp_path):
    local = [{"provider": "ollama", "model": "gemma4:e2b", "base_url": "http://127.0.0.1:11434"}]
    report = run(service(tmp_path, FakeDispatcher(), internet=False, local=local).pick_best("u1"))
    assert report["picked"] == {"provider": "ollama", "model": "gemma4:e2b", "host": "http://127.0.0.1:11434"}


def test_2i_config_uses_the_same_choice_and_carries_the_notice(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from modules.writers_room import create_writers_room_router
    from modules.route_security import current_identity
    monkeypatch.setenv("PUBCAST_LOCAL_MODEL_URL", "http://127.0.0.1:8081/v1")
    monkeypatch.setenv("PUBCAST_LOCAL_MODEL_KEY", "test-only-key")
    app = FastAPI()
    app.dependency_overrides[current_identity] = lambda: {"user_id": "writer1", "role": "owner", "authenticated": True}
    app.include_router(create_writers_room_router(tmp_path))
    client = TestClient(app)
    first = client.get("/api/writers-room/config").json()
    assert first["provider"]["provider"] == "openai_compatible"  # the launcher default, as before
    assert first["ai_choice"]["needs_choice"] is True and first["ai_choice"]["notice"] == NOTICE
    service(tmp_path, FakeDispatcher()).set_choice("writer1", {"provider": "gemini", "model": "gemini-flash",
                                                               "credential_model_id": "g1"})
    second = client.get("/api/writers-room/config").json()
    assert second["provider"] == {"provider": "gemini", "model": "gemini-flash", "credential_model_id": "g1"}
    assert second["ai_choice"]["needs_choice"] is False


def test_silent_adapters_now_report_their_http_code():
    import httpx
    from modules.llm_framework import GroqBotAdapter

    class Response:
        status_code = 429
        async def aread(self):
            return b"rate limited"
        async def __aenter__(self):
            return self
        async def __aexit__(self, *exc):
            return False

    class Client:
        def __init__(self, *a, **k):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *exc):
            return False
        def stream(self, *a, **k):
            return Response()

    adapter = GroqBotAdapter(api_key="test-key")
    original = httpx.AsyncClient
    httpx.AsyncClient = Client
    try:
        text = run(adapter.complete("hi"))
    finally:
        httpx.AsyncClient = original
    assert text == "" and adapter.last_error == "HTTP 429"
    assert classify_failure("provider returned no usable text (" + adapter.last_error + ")") == "limit"


def test_ok_finds_the_running_launcher_model(tmp_path):
    # Found live 2026-12-02: the launcher's Gemma was running but OK said no AI was available.
    report = run(service(tmp_path, FakeDispatcher(), launcher=LAUNCHER).pick_best("u1"))
    assert report["picked"]["provider"] == "openai_compatible" and report["picked"]["model"] == "gemma4-e2b"
    assert report["label"] == "Local AI on this device (gemma4-e2b)"


def test_launcher_check_asks_the_real_server_with_its_key(monkeypatch):
    import httpx
    from modules import ai_choice
    monkeypatch.setenv("PUBCAST_LOCAL_MODEL_URL", "http://127.0.0.1:8081/v1")
    monkeypatch.setenv("PUBCAST_LOCAL_MODEL_KEY", "k-123")
    monkeypatch.setenv("PUBCAST_LOCAL_MODEL_ALIAS", "gemma4-e2b")
    seen = {}

    class Client:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *e): return False
        async def get(self, url, headers=None):
            seen["url"], seen["auth"] = url, headers.get("Authorization")
            return type("R", (), {"status_code": seen.get("status", 200)})()

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    found = run(ai_choice._launcher_option())
    assert found["model"] == "gemma4-e2b" and seen == {"url": "http://127.0.0.1:8081/v1/models", "auth": "Bearer k-123"}
    seen["status"] = 401
    assert run(ai_choice._launcher_option()) is None
    monkeypatch.delenv("PUBCAST_LOCAL_MODEL_URL")
    assert run(ai_choice._launcher_option()) is None
