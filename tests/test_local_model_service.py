"""Local process lifecycle tests, using a labelled protocol fixture, not an LLM.

The fixture is a real child process on loopback. Model files, native-runtime
paths, account data and logs are disposable. No weights or packages download.
The full-host continuity probe is kept with the integration evidence separately.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import pytest

import run_smollm
from modules.ai_choice import AIChoiceService


FIXTURE_SERVER = r'''
import argparse, json, os, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument('--alias'); parser.add_argument('--host'); parser.add_argument('--port', type=int)
parser.add_argument('-c', type=int)
args, _ = parser.parse_known_args()
events = Path(os.environ['LOCAL_MODEL_TEST_EVENTS'])
previous = len(events.read_text().splitlines()) if events.exists() else 0
with events.open('a') as stream:
    stream.write(json.dumps({'pid': os.getpid(), 'alias': args.alias, 'event': 'started'}) + '\n')
mode = os.getenv('LOCAL_MODEL_TEST_BEHAVIOR', 'normal')
if mode == 'exit' or (mode == 'fail_restarts' and previous):
    sys.exit(17)
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if mode != 'no_auth' and self.headers.get('Authorization') != 'Bearer ' + os.environ['LLAMA_API_KEY']:
            self.send_response(401); self.end_headers(); return
        if self.path == '/health':
            if mode == 'never_ready':
                self.send_response(503); self.end_headers(); return
            payload = {'status': 'ok'}
        elif self.path == '/props':
            if mode == 'reflect_secret':
                self.send_error(500, os.environ['LLAMA_API_KEY']); return
            payload = {'model_alias': 'wrong' if mode == 'wrong_alias' else args.alias,
                       'default_generation_settings': {'n_ctx': 1234 if mode == 'wrong_context' else args.c}}
        elif self.path == '/v1/models':
            payload = {'data': [{'id': args.alias}]}
        else:
            self.send_response(404); self.end_headers(); return
        body = json.dumps(payload).encode()
        self.send_response(200); self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *args): pass
server = ThreadingHTTPServer((args.host,args.port),Handler)
try: server.serve_forever()
except KeyboardInterrupt: pass
finally: server.server_close()
'''


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    for key in ("PUBCAST_LOCAL_MODEL_URL", "PUBCAST_LOCAL_MODEL_KEY", "PUBCAST_LOCAL_MODEL_ALIAS",
                "PUBCAST_MODEL_REGISTRY", "PUBCAST_DEFAULT_MODEL", "LLAMA_API_KEY",
                "LOCAL_MODEL_TEST_EVENTS", "LOCAL_MODEL_TEST_BEHAVIOR"):
        monkeypatch.delenv(key, raising=False)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def installed_fixture(tmp_path, monkeypatch):
    root = tmp_path / "installed"
    models = root / "models"
    runtime = root / "runtime" / ("windows-x64" if os.name == "nt" else "linux-x64")
    models.mkdir(parents=True); runtime.mkdir(parents=True)
    model = models / "protocol-fixture.gguf"
    model.write_bytes(b"synthetic model protocol fixture, not model weights")
    # The subprocess command uses Python below so this fixture is portable;
    # the production command still invokes the installed native runtime.
    native = runtime / ("llama-server.exe" if os.name == "nt" else "llama-server")
    native.write_text("synthetic native-runtime path for the process test")
    script = root / "protocol_server.py"
    script.write_text(FIXTURE_SERVER)
    registry = root / "registry.json"
    registry.write_text(json.dumps({"models": {"process-fixture": {
        "display_name": "Synthetic process protocol fixture", "runtime": "launcher",
        "tier": "tiny_local", "context_tokens": 8192, "reply_tokens": 512,
        "file": model.name, "sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
    }}}))
    events = root / "events.jsonl"
    monkeypatch.setenv("PUBCAST_MODEL_REGISTRY", str(registry))
    monkeypatch.setenv("LOCAL_MODEL_TEST_EVENTS", str(events))
    monkeypatch.setattr(run_smollm, "ROOT", root)
    production_command = run_smollm.LocalModelService._command
    monkeypatch.setattr(run_smollm.LocalModelService, "_command",
                        lambda service: [sys.executable, str(script), *production_command(service)[1:]])
    services = []

    def create(**options):
        settings = {"alias": "process-fixture", "port": free_port(),
                    "restart_delays": (.05, .1, .2), "ready_timeout": 3}
        settings.update(options)
        service = run_smollm.LocalModelService(root / "user-data", **settings)
        services.append(service)
        return service

    yield create, root, model, native, events
    for service in reversed(services):
        service.close()
        assert service._process is None or service._process.poll() is not None
        assert service._thread is None or not service._thread.is_alive()


def wait_state(service, expected, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if service.snapshot()["state"] == expected:
            return service.snapshot()
        time.sleep(.02)
    pytest.fail(f"Expected {expected}; observed {service.snapshot()}")


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def test_missing_model_is_reported_without_process_network_or_download(tmp_path, monkeypatch):
    monkeypatch.setattr(run_smollm, "ROOT", tmp_path)
    def forbidden(*args, **kwargs):
        pytest.fail("Missing assets must not start a process or make a network request")
    monkeypatch.setattr(run_smollm.subprocess, "Popen", forbidden)
    service = run_smollm.LocalModelService(tmp_path / "data")
    monkeypatch.setattr(service._http, "open", forbidden)
    result = service.start()
    assert result["state"] == "unavailable" and result["error_kind"] == "missing_model"
    assert not result["ready"] and not result["managed"]
    assert "PUBCAST_LOCAL_MODEL_URL" not in os.environ
    assert not (tmp_path / "data").exists()
    service.close()


def test_disabled_start_does_not_load_an_installed_model(installed_fixture):
    create, _, _, _, events = installed_fixture
    service = create(enabled=False)
    assert service.start()["state"] == "disabled"
    assert not events.exists() and "PUBCAST_LOCAL_MODEL_KEY" not in os.environ


def test_existing_endpoint_keeps_its_configuration_and_owner(installed_fixture, monkeypatch):
    create, _, _, _, events = installed_fixture
    supplied = {"PUBCAST_LOCAL_MODEL_URL":"http://127.0.0.1:19091/v1",
                "PUBCAST_LOCAL_MODEL_KEY":"synthetic-existing-key",
                "PUBCAST_LOCAL_MODEL_ALIAS":"smollm2"}
    for key, value in supplied.items(): monkeypatch.setenv(key, value)
    service = create()
    assert service.start()["state"] == "externally_managed"
    assert service.snapshot()["model_alias"] == "smollm2"
    service.close()
    assert not events.exists()
    assert {key:os.environ[key] for key in supplied} == supplied


@pytest.mark.parametrize("missing", ["runtime", "checksum"])
def test_missing_runtime_or_bad_weights_never_launch(installed_fixture, missing):
    create, _, model, native, events = installed_fixture
    if missing == "runtime": native.unlink()
    else: model.write_bytes(b"different synthetic bytes")
    service = create()
    status = service.start()
    assert status["state"] == "unavailable"
    assert status["error_kind"] == ("missing_runtime" if missing == "runtime" else "checksum_mismatch")
    assert not events.exists() and "PUBCAST_LOCAL_MODEL_URL" not in os.environ


def test_occupied_model_port_is_not_adopted_or_stopped(installed_fixture):
    create, _, _, _, events = installed_fixture
    with socket.socket() as existing:
        existing.bind(("127.0.0.1", 0)); existing.listen()
        service = create(port=existing.getsockname()[1])
        assert service.start()["error_kind"] == "port_unavailable"
        service.close()
        assert existing.getsockname()[1] > 0
        assert not events.exists()


@pytest.mark.parametrize("behavior,kind", [
    ("wrong_alias", "identity_mismatch"), ("wrong_context", "identity_mismatch"),
    ("no_auth", "authentication_failed"), ("never_ready", "startup_timeout"),
    ("exit", "process_exit"),
])
def test_unready_or_untrusted_child_is_stopped_without_advertising_it(installed_fixture, monkeypatch, behavior, kind):
    create, _, _, _, events = installed_fixture
    monkeypatch.setenv("LOCAL_MODEL_TEST_BEHAVIOR", behavior)
    service = create(ready_timeout=.8)
    status = service.start()
    assert status["state"] == "unavailable" and status["error_kind"] == kind
    assert not status["ready"] and service._process.poll() is not None
    assert len(rows(events)) == 1
    assert "PUBCAST_LOCAL_MODEL_URL" not in os.environ


def test_public_status_and_diagnostics_do_not_reflect_private_key(installed_fixture, monkeypatch, capsys):
    create, _, _, _, _ = installed_fixture
    monkeypatch.setenv("LOCAL_MODEL_TEST_BEHAVIOR", "reflect_secret")
    service = create()
    status = service.start()
    key = service._configuration["PUBCAST_LOCAL_MODEL_KEY"]
    assert status["state"] == "unavailable"
    assert key not in json.dumps(status)
    assert key not in capsys.readouterr().out
    assert set(status) == {"state", "ready", "managed", "model_alias", "restart_attempts",
                           "restart_limit", "message", "error_kind"}


@pytest.mark.asyncio
async def test_live_process_is_discovered_by_existing_ai_choice_without_cloud_key(installed_fixture, monkeypatch):
    create, root, _, _, _ = installed_fixture
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    service = create()
    assert service.start()["ready"]
    async def offline(): return False
    async def no_other_local(): return []
    choices = AIChoiceService(root / "choices", internet_check=offline, discover_local=no_other_local)
    found = await choices.options("synthetic-owner")
    available = [row for row in found["options"] if row["available"]]
    assert len(available) == 1 and available[0]["config"]["model"] == "process-fixture"
    assert available[0]["config"]["provider"] == "openai_compatible"
    assert found["internet"] is False
    assert service._configuration["PUBCAST_LOCAL_MODEL_KEY"] not in json.dumps(found)
    assert not {"api_key", "key", "authorization"}.intersection(available[0]["config"])


def test_recovery_reuses_endpoint_and_key_after_real_process_exit(installed_fixture):
    create, _, _, _, events = installed_fixture
    service = create()
    assert service.start()["ready"]
    first = service._process
    configuration = dict(service._configuration)
    first.kill(); first.wait(timeout=5)
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if len(rows(events)) == 2 and service.snapshot()["ready"]: break
        time.sleep(.02)
    assert len(rows(events)) == 2
    assert service.snapshot()["ready"] and service.snapshot()["restart_attempts"] == 1
    assert service._process.pid != first.pid
    assert service._configuration == configuration
    assert all(os.environ[key] == value for key, value in configuration.items())
    service.close(); service.close()
    assert service._process.poll() == 0
    assert all(key not in os.environ for key in configuration)


def test_recovery_is_bounded_when_every_restart_fails(installed_fixture, monkeypatch):
    create, _, _, _, events = installed_fixture
    monkeypatch.setenv("LOCAL_MODEL_TEST_BEHAVIOR", "fail_restarts")
    service = create()
    assert service.start()["ready"]
    service._process.kill(); service._process.wait(timeout=5)
    status = wait_state(service, "exhausted")
    assert status["restart_attempts"] == status["restart_limit"] == 3
    assert len(rows(events)) == 4
    assert not status["ready"] and service._process.poll() is not None
    time.sleep(.5)
    assert len(rows(events)) == 4


def test_quit_cancels_pending_backoff_without_spawning_again(installed_fixture):
    create, _, _, _, events = installed_fixture
    service = create(restart_delays=(20,))
    assert service.start()["ready"]
    service._process.kill(); service._process.wait(timeout=5)
    wait_state(service, "restarting")
    started = time.monotonic()
    service.close()
    assert time.monotonic() - started < 2
    assert len(rows(events)) == 1 and not service._thread.is_alive()


def test_ordinary_start_can_use_an_announced_installed_fallback(installed_fixture, capsys):
    create, _, _, _, _ = installed_fixture
    service = create(alias=None, allow_installed_fallback=True)
    assert service.start()["ready"]
    assert service.alias == "process-fixture"
    assert "using installed process-fixture for this run" in capsys.readouterr().out


def test_explicit_model_choice_is_not_replaced_by_available_fixture(installed_fixture):
    create, _, _, _, events = installed_fixture
    service = create(alias="smollm2", allow_installed_fallback=True)
    assert service.start()["error_kind"] == "missing_model"
    assert service.alias == "smollm2" and not events.exists()


def test_hosted_setup_dispatch_keeps_local_model_start_disabled(tmp_path, monkeypatch):
    import setup_smollm
    environment = tmp_path / ".venv"
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python.parent.mkdir(parents=True); python.write_text("synthetic interpreter path")
    requirements = tmp_path / "requirements.txt"; requirements.write_text("synthetic-existing-requirements")
    (environment / ".pubcast-requirements-sha256").write_text(hashlib.sha256(requirements.read_bytes()).hexdigest())
    calls = []
    monkeypatch.setattr(setup_smollm, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["setup_smollm.py", "--hosted", "--no-browser"])
    monkeypatch.setattr(setup_smollm.subprocess, "run",
                        lambda command, **kwargs: calls.append(command) or subprocess.CompletedProcess(command, 0))
    monkeypatch.setattr(setup_smollm.os, "chdir", lambda path: None)
    monkeypatch.setattr(setup_smollm.os, "execv", lambda executable, command: calls.append(command))
    setup_smollm.main()
    dispatched = calls[-1]
    assert dispatched[1] == str(tmp_path / "run_reach.py")
    assert "--no-local-model" in dispatched and "--hosted" not in dispatched
    assert not any("install" in command for command in calls)
