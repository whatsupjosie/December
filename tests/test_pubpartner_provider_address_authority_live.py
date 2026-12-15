"""A guest cannot aim the host's model calls at the host itself or at the local network (written 2026-12-06).

Before: POST /api/pubpartner/providers/test (and turns, sessions, GET providers/status) took host/base_url from any
signed-in caller and the host connected to it. Proved with a listener on loopback: the host sent GET / , GET
/api/tags, POST /api/generate and POST /v1/chat/completions to it for a plain guest.
"""
from __future__ import annotations

import socketserver
import threading
import http.server

import pytest

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)


@pytest.fixture()
def listener():
    hits = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            hits.append(("GET", self.path))
            self.send_response(200); self.end_headers(); self.wfile.write(b"{}")

        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            hits.append(("POST", self.path))
            self.send_response(200); self.end_headers(); self.wfile.write(b"{}")

    socketserver.TCPServer.allow_reuse_address = True
    server = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1], hits
    server.shutdown()
    server.server_close()


def _providers(port):
    return [
        {"provider": "ollama", "host": f"http://127.0.0.1:{port}", "model": "x"},
        {"provider": "openai_compatible", "base_url": f"http://127.0.0.1:{port}/v1", "model": "x", "require_api_key": False},
        {"provider": "ollama", "host": f"http://localhost:{port}", "model": "x"},
        {"provider": "ollama", "host": "http://169.254.169.254", "model": "x"},
        {"provider": "ollama", "host": "http://10.0.0.5:11434", "model": "x"},
        {"provider": "ollama", "host": "http://[::1]:11434", "model": "x"},
        {"provider": "ollama", "host": "http://user:pw@example.com", "model": "x"},
        {"provider": "ollama", "host": "file:///etc/passwd", "model": "x"},
        {"provider": "ollama", "host": "intranet-box", "model": "x"},
    ]


def test_guest_cannot_aim_provider_calls_at_private_addresses(host, listener):
    base, port, data = host
    seed(data, "amy")
    seed_owner(data)
    lport, hits = listener
    for provider in _providers(lport):
        r = api(base, "POST", "/api/pubpartner/providers/test", "amy", "guest", json={"provider": provider})
        assert r.status_code == 403, (provider, r.status_code, r.text[:160])
        r = api(base, "POST", "/api/pubpartner/turns", "amy", "guest",
                json={"message": "hi", "generate_response": True, "provider": provider})
        assert r.status_code == 403, (provider, r.status_code)
    status = api(base, "GET", "/api/pubpartner/providers/status", "amy", "guest",
                 params={"provider": "ollama", "host": f"http://127.0.0.1:{lport}"})
    assert status.status_code == 403
    living = api(base, "GET", "/api/pubpartner/living/state", "amy", "guest",
                 params={"provider": "ollama", "host": f"http://127.0.0.1:{lport}"})
    assert living.status_code == 403
    assert hits == [], hits                    # the host never connected to the listener


def test_owner_may_still_point_anywhere_and_guest_may_use_the_hosts_own_model(host, listener):
    base, port, data = host
    seed(data, "amy")
    seed_owner(data)
    lport, hits = listener
    r = api(base, "POST", "/api/pubpartner/providers/test", "josie", "owner",
            json={"provider": {"provider": "ollama", "host": f"http://127.0.0.1:{lport}", "model": "x"}})
    assert r.status_code == 200, r.text[:200]
    assert hits                                  # the owner's own choice was honoured
    # no provider given: the host's configured model, as before
    assert api(base, "POST", "/api/pubpartner/providers/test", "amy", "guest", json={}).status_code == 200
    # the host's own default Ollama address is allowed for everyone
    r = api(base, "POST", "/api/pubpartner/providers/test", "amy", "guest",
            json={"provider": {"provider": "ollama", "host": "http://127.0.0.1:11434", "model": "x"}})
    assert r.status_code == 200
