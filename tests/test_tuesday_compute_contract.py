"""Recovered Tuesday compute request policy, exercising the real HTTP client.

The loopback peer is a protocol test double, not a real Ollama model.
"""
import asyncio
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import pytest

from modules import llm_orchestrator as llm
from modules.inference import InferenceManager


@contextmanager
def ollama_peer(architect_reply='SITUATION: ready'):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            requests.append((self.path, body))
            if body['model'] == llm._ARCH_MODEL:
                # A thinking-only response is a valid HTTP response, but not a
                # usable planning result. The real caller must not mark it good.
                content = architect_reply
            else:
                content = 'Spoken response'
            raw = json.dumps({'message': {'content': content, 'thinking': 'private'}}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}', requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        assert not thread.is_alive()


@pytest.fixture
def local_inference(monkeypatch):
    monkeypatch.setattr(llm, 'get_performance_manager', lambda: None)
    monkeypatch.setattr(llm, '_arch_available', True)
    monkeypatch.setattr(llm, '_arch_llm', None)
    monkeypatch.setattr(llm, '_ARCH_PATH', '')
    monkeypatch.setattr(llm, '_ARCH_MODEL', 'architect-test-model')
    monkeypatch.setattr(llm, '_STUDIO_MODEL', 'studio-test-model')
    monkeypatch.setattr(llm, '_ARCH_KEEP_ALIVE', '0')
    monkeypatch.setattr(llm, '_ARCH_CTX', 2048)
    monkeypatch.setattr(llm, '_orchestrator', None)
    monkeypatch.delenv('PUBCAST_COMPUTE_THINK', raising=False)
    return InferenceManager


@pytest.mark.parametrize('think_setting,expected', [(None, False), ('true', True), ('false', False)])
def test_compute_think_policy_reaches_real_http_boundary(monkeypatch, local_inference, think_setting, expected):
    if think_setting is not None:
        monkeypatch.setenv('PUBCAST_COMPUTE_THINK', think_setting)
    with ollama_peer() as (host, captured):
        monkeypatch.setattr(llm, '_OLLAMA_HOST', host)
        inference = local_inference()
        result = asyncio.run(inference.generate_text('Plan the scene.', requested_route='architect', max_tokens=83))
        assert result['text'] == 'SITUATION: ready'
        assert result['provider'] == 'architect'
        assert result['fallback_occurred'] is False
        assert len(captured) == 1
        path, payload = captured[0]
        assert path == '/api/chat'
        assert payload['think'] is expected
        assert payload['keep_alive'] == '0'
        assert payload['model'] == 'architect-test-model'
        assert payload['options']['num_predict'] == 83
        assert payload['options']['num_ctx'] == 2048
        assert payload['messages'][-1] == {'role': 'user', 'content': 'Plan the scene.'}


def test_blank_architect_reply_records_failure_and_uses_existing_studio_fallback(monkeypatch, local_inference):
    with ollama_peer(architect_reply='  ') as (host, captured):
        monkeypatch.setattr(llm, '_OLLAMA_HOST', host)
        inference = local_inference()
        result = asyncio.run(inference.generate_text('Plan the scene.', requested_route='architect'))
        assert result['fallback_occurred'] is True
        assert result['provider'] == 'studio'
        assert result['text'] == 'Spoken response'
        assert len(captured) == 2
        assert captured[0][1]['model'] == 'architect-test-model'
        assert captured[1][1]['model'] == 'studio-test-model'
        assert 'think' not in captured[1][1]
        status = inference.status()['architect']
        assert status['calls'] == 0
        assert status['circuit_breaker']['failures'] == 1
