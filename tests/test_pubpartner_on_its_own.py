"""PubPartner on its own (run_pubpartner.py + pubpartner_app.py): the startup switch and the shared sign-in.

The owner's design (December 10, 2026), the same as 2i's: identical code at the same paths, a startup
switch that opens PubPartner inside PubCast when PubCast is running, and "of course the sign-in have to
match". Every test here starts the real launcher as its own process on loopback and talks to it over HTTP.
No browser.
"""
from __future__ import annotations

import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "run_pubpartner.py"
PASSWORD = "Standalone-PubPartner-Writer-77"

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _request(port, method, path, body=None, token=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    conn.request(method, path, None if body is None else json.dumps(body), headers)
    response = conn.getresponse()
    raw = response.read()
    conn.close()
    try:
        data = json.loads(raw) if raw else None
    except ValueError:
        data = raw.decode("utf-8", "replace")
    return response.status, data, {k.lower(): v for k, v in response.getheaders()}


def _clean_env():
    return {k: v for k, v in os.environ.items()
            if not k.startswith("PUBCAST_") and not k.startswith("PUBPARTNER_")}


class Launcher:
    def __init__(self, data_dir, *, pubcast_port=None):
        self.port = _free_port()
        command = [sys.executable, str(LAUNCHER), "--no-browser", "--port", str(self.port),
                   "--pubcast-port", str(pubcast_port or _free_port()), "--data-dir", str(data_dir)]
        # A file, not a pipe: nothing reads a pipe while we wait, and a full one stops the launcher (seen on Windows
        # Python, where the buffer is small).
        self._log = tempfile.TemporaryFile()
        self.process = subprocess.Popen(command, cwd=ROOT, env=_clean_env(), stdout=self._log,
                                        stderr=subprocess.STDOUT)
        self.output = ""

    def _read(self):
        self._log.seek(0)
        return self._log.read().decode("utf-8", "replace")

    def wait_ready(self, timeout=90.0):
        stop = time.monotonic() + timeout
        while time.monotonic() < stop:
            if self.process.poll() is not None:
                self.output = self._read()
                raise AssertionError("launcher exited:\n" + self.output)
            try:
                if _request(self.port, "GET", "/api/auth/status")[0] < 500:
                    return self
            except OSError:
                time.sleep(0.2)
        raise AssertionError("launcher did not answer")

    def stop(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(30)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.output = self._read()


class _FakePubCast(BaseHTTPRequestHandler):
    """Answers /api/auth/status the way PubCast (main.py) does, with no standalone-host mark."""

    def do_GET(self):
        body = json.dumps({"ok": True, "auth_enforced": True, "setup_required": False}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def fake_pubcast():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakePubCast)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "reach_userdata"


def test_when_pubcast_is_running_pubpartner_opens_inside_it_and_starts_nothing(data_dir, fake_pubcast):
    own_port = _free_port()
    run = subprocess.run([sys.executable, str(LAUNCHER), "--no-browser", "--port", str(own_port),
                          "--pubcast-port", str(fake_pubcast), "--data-dir", str(data_dir)],
                         cwd=ROOT, env=_clean_env(), capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stdout + run.stderr
    assert f"http://127.0.0.1:{fake_pubcast}/pubpartner" in run.stdout
    assert not data_dir.exists()  # nothing of its own was started or written
    with pytest.raises(OSError):
        _request(own_port, "GET", "/api/auth/status")


def test_on_its_own_it_marks_itself_so_it_is_never_taken_for_pubcast(data_dir):
    first = Launcher(data_dir).wait_ready()
    try:
        status, body, headers = _request(first.port, "GET", "/api/auth/status")
        assert status == 200 and body["setup_required"] is True
        assert headers.get("x-pubpartner-host") == "pubpartner-standalone"
        from modules.pubcast_presence import pubcast_running
        assert pubcast_running(first.port) is False
        # A second PubPartner told to look for PubCast on the first one's port starts on its own.
        second = Launcher(data_dir.parent / "second_folder", pubcast_port=first.port).wait_ready()
        try:
            assert _request(second.port, "GET", "/api/auth/status")[0] == 200
        finally:
            second.stop()
        assert "inside it" not in second.output
    finally:
        first.stop()


def test_pubcast_presence_tells_pubcast_from_nothing_and_from_standalone_hosts(fake_pubcast):
    from modules.pubcast_presence import pubcast_running

    assert pubcast_running(fake_pubcast) is True
    assert pubcast_running(_free_port()) is False


def test_on_its_own_it_keeps_accounts_in_the_folder_and_with_the_secret_pubcast_uses(data_dir):
    host = Launcher(data_dir).wait_ready()
    try:
        status, body, _ = _request(host.port, "POST", "/api/auth/setup",
                                   {"username": "writer", "password": PASSWORD, "confirm_password": PASSWORD})
        assert status == 201, body
        token = body["access_token"]
        assert _request(host.port, "GET", "/api/auth/verify", token=token)[0] == 200
    finally:
        host.stop()
    assert (data_dir / "users.db").is_file()
    secret_file = data_dir / "secure" / "jwt_secret.txt"
    assert secret_file.is_file()
    assert not (data_dir / "pubpartner" / "secure" / "jwt_secret.txt").exists()
    # PubCast (run_reach.py) reads its secret from the same place in the same folder.
    reach = (ROOT / "run_reach.py").read_text(encoding="utf-8")
    assert 'root / "reach_userdata"' in reach and 'data / "secure" / "jwt_secret.txt"' in reach
    # Restart: the same account signs in, and the token from before still works.
    again = Launcher(data_dir).wait_ready()
    try:
        assert _request(again.port, "GET", "/api/auth/verify", token=token)[0] == 200
        status, body, _ = _request(again.port, "POST", "/api/auth/login",
                                   {"username": "writer", "password": PASSWORD})
        assert status == 200, body
    finally:
        again.stop()


def test_its_default_folder_and_port_are_pubcasts_folder_and_not_pubcasts_port():
    import importlib.util

    spec = importlib.util.spec_from_file_location("run_pubpartner_under_test", LAUNCHER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.OWN_PORT not in (8000, 28742, 28743)
    source = LAUNCHER.read_text(encoding="utf-8")
    assert 'root / "reach_userdata"' in source
    assert 'data_dir / "secure" / "jwt_secret.txt"' in source


def test_the_local_model_launcher_starts_pubpartner_in_a_copy_with_only_pubpartner(tmp_path, monkeypatch):
    """START_GEMMA_WINDOWS.bat runs run_smollm.py. In the pubpartner program's copy (no run_reach.py, no 2i), it starts
    PubPartner on its own beside the model, with PubCast's model ("2b in pub", 2026-12-11)."""
    from types import SimpleNamespace

    import run_smollm

    def args(**kw):
        return SimpleNamespace(**{"twoi": False, "pubpartner": False, "port": None, "model": None,
                                  "twoi_model": None, **kw})

    # This folder (main-assembly) holds PubCast: PubCast starts, unless a flag says otherwise.
    assert run_smollm.choose_app(args()).port == 8000
    chosen = run_smollm.choose_app(args(pubpartner=True))
    assert chosen.pubpartner and not chosen.twoi and chosen.port == 28744
    command = run_smollm.host_command(SimpleNamespace(twoi=False, pubpartner=True, port=28744, no_browser=True), tmp_path)
    assert command[1].endswith("run_pubpartner.py")
    assert command[2:] == ["--port", "28744", "--data-dir", str(tmp_path), "--no-browser"]
    # A copy with only PubPartner's launcher.
    copy = tmp_path / "copy"
    copy.mkdir()
    (copy / "run_pubpartner.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(run_smollm, "ROOT", copy)
    alone = run_smollm.choose_app(args())
    assert alone.pubpartner and not alone.twoi and alone.port == 28744
    (copy / "models").mkdir()
    assert run_smollm.model_alias(SimpleNamespace(twoi=False, model="gemma4-e2b", twoi_model="gemma4-e4b")) == "gemma4-e2b"
    # A copy with 2i (and no PubCast) still starts 2i.
    (copy / "2i").mkdir()
    (copy / "2i" / "open_2i.py").write_text("", encoding="utf-8")
    twoi = run_smollm.choose_app(args())
    assert twoi.twoi and not twoi.pubpartner and twoi.port == 28742
