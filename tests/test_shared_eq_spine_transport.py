"""Real spine and loopback HTTP delivery, with a synthetic streaming endpoint.

This checks what leaves PubPartner and persistence across reconstruction. The
endpoint is deliberately not a language model or an emotional-behavior test.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from companion_support.eq_foundation import EQ_FOUNDATION
from modules.pubpartner_core import PubPartnerSpine


@pytest.fixture
def capture_endpoint():
    requests = []

    class Capture(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers.get("Content-Length", "0"))
            requests.append({"path": self.path, "body": json.loads(self.rfile.read(size))})
            body = (
                'data: {"choices":[{"delta":{"content":"Synthetic transport receipt."},"finish_reason":null}]}\n\n'
                'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
                'data: [DONE]\n\n'
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass  # no request contents or synthetic credentials in test output

    server = ThreadingHTTPServer(("127.0.0.1", 0), Capture)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        assert not thread.is_alive()


@pytest.mark.asyncio
async def test_foundation_reaches_http_provider_after_spine_reconstruction(tmp_path, capture_endpoint, monkeypatch):
    endpoint, requests = capture_endpoint
    # Do not inherit a developer's launcher configuration or credentials.
    monkeypatch.delenv("PUBCAST_LOCAL_MODEL_URL", raising=False)
    monkeypatch.delenv("PUBCAST_LOCAL_MODEL_KEY", raising=False)
    monkeypatch.setenv("NO_PROXY", "*")
    monkeypatch.setenv("no_proxy", "*")
    config = {"provider": "openai_compatible", "model": "synthetic-endpoint",
              "base_url": endpoint, "require_api_key": False, "timeout": 5}
    sources = ["Please use the blue invitation.\n", "No jokes; help me finish the invitation.\n"]
    source_ids = []
    for source in sources:
        # Construct a fresh spine against the same disposable files for each
        # turn: a persisted conversation does not need a stored policy copy.
        spine = PubPartnerSpine(tmp_path)
        result = await spine.run_turn(user_id="synthetic-user", session_id="synthetic-session",
                                     message=source, provider=config, allow_fallback=False,
                                     friend={"id": "synthetic-director", "name": "Synthetic Director"})
        assert result["provider_result"]["ok"], result["provider_result"].get("error")
        assert result["friend_response"] == "Synthetic transport receipt."
        assert result["fcp1"]["msg"]["text"] == source
        source_ids.append(result["fcp1"]["msg"]["ref"]["id"])

    assert len(requests) == 2
    for request in requests:
        assert request["path"] == "/v1/chat/completions"
        messages = request["body"]["messages"]
        assert messages[0]["role"] == "system"
        assert messages[0]["content"].count(EQ_FOUNDATION) == 1
        assert "Synthetic Director" in messages[0]["content"]
        assert all(EQ_FOUNDATION not in row["content"] for row in messages[1:])
        assert request["body"]["stream"] is True
    # The exact source survives the on-disk vault, rather than being replaced
    # by the newly composed system guidance.
    for source_id, source in zip(source_ids, sources):
        saved = spine.vault.load(user_id="synthetic-user", session_id="synthetic-session", source_id=source_id)
        assert saved.text == source
