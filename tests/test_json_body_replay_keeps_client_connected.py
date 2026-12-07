"""A handler that waits on request.receive() must not be told the caller left while the caller is still there.

Written 2026-12-06. The malformed-JSON check in main.BodySizeLimitMiddleware read the body and replayed it, then
answered every later receive() with a made-up "http.disconnect". Speech routes watch receive() to stop work for a
caller who has gone, so every JSON speech request was canceled (HTTP 499) at once.
"""
from __future__ import annotations

import asyncio

import httpx
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

import main
from tests.test_positions_live import seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)


def _app():
    app = FastAPI()
    app.add_middleware(main.BodySizeLimitMiddleware)

    @app.post("/watch")
    async def watch(request: Request):
        await request.body()
        try:
            message = await asyncio.wait_for(request.receive(), 0.4)
        except asyncio.TimeoutError:
            return {"saw": "nothing"}      # right: the caller is still connected
        return {"saw": message["type"]}

    return app


def test_replayed_json_body_is_not_followed_by_a_made_up_disconnect():
    with TestClient(_app()) as client:
        for kind, kwargs in (("json", {"json": {"text": "hi"}}), ("text", {"content": '{"a":1}', "headers": {"content-type": "text/plain"}})):
            r = client.post("/watch", **kwargs)
            assert r.status_code == 200, (kind, r.text)
            assert r.json() == {"saw": "nothing"}, kind


def test_local_speech_request_is_not_canceled_on_the_live_host(host):
    base, port, data = host
    seed_owner(data)
    status = api(base, "GET", "/api/tts/status", "josie", "owner")
    if status.status_code != 200 or not status.json().get("available"):
        import pytest
        pytest.skip("The host has no local speech provider")
    r = api(base, "POST", "/api/tts/synthesize", "josie", "owner", json={"text": "The studio is live."})
    assert r.status_code != 499, r.text
    assert r.status_code == 200, (r.status_code, r.text[:200])
    assert r.headers["content-type"].startswith("audio/wav")
