"""Routes that answer without a sign-in, on the real host (uvicorn main:app, sign-in required).

Written 2026-12-06 in the every-system debugging pass. The host adds many routers while it starts, so a list taken from
the imported app misses most of them; this reads the running host's own /openapi.json.
"""
from __future__ import annotations

import re

import httpx

from tests.test_positions_live import ok, seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)


def test_no_route_on_the_live_host_crashes_on_an_anonymous_empty_request(host):
    base, port, data = host
    spec = httpx.get(base + "/openapi.json", timeout=30).json()
    crashed = []
    for path, ops in spec["paths"].items():
        for method in ops:
            if method.upper() not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
                continue
            url = base + re.sub(r"\{[^}]+\}", "probe1", path)
            body = {"json": {}} if method.upper() in ("POST", "PUT", "PATCH") else {}
            r = httpx.request(method.upper(), url, timeout=20, **body)
            if r.status_code >= 500 and r.status_code != 503:
                crashed.append((method.upper(), path, r.status_code))
    assert crashed == [], crashed
    assert httpx.get(base + "/health", timeout=15).status_code == 200      # and the host is still up


def test_the_twin_engine_writes_need_a_moderator_and_bad_input_is_a_400(host):
    base, port, data = host
    seed(data, "amy")
    seed_owner(data)
    writes = [("/api/twin/scene", {"scene_id": "s1"}), ("/api/twin/camera/activate", {"camera_id": "wide_shot"}),
              ("/api/twin/camera/pose", {"camera_id": "wide_shot"}), ("/api/twin/command", {"action": "health"})]
    for path, body in writes:
        assert httpx.post(base + path, json=body, timeout=15).status_code == 401, path
        assert api(base, "POST", path, "amy", "guest", json=body).status_code == 403, path
    # a moderator gets through, and missing or malformed input is a 400, not a crash
    assert api(base, "POST", "/api/twin/camera/activate", "josie", "mod", json={"camera_id": "wide_shot"}).status_code == 200
    for path in ("/api/twin/scene", "/api/twin/camera/activate", "/api/twin/camera/pose", "/api/twin/command"):
        assert api(base, "POST", path, "josie", "mod", json={}).status_code == 400, path
    bad = api(base, "POST", "/api/twin/camera/activate", "josie", "mod", json={"camera_id": "wide_shot", "transition": "zoomzoom"})
    assert bad.status_code == 400, bad.text
    assert httpx.get(base + "/api/twin/status", timeout=15).status_code == 200      # status stays public


def test_the_thinking_context_status_is_an_answer_and_not_a_crash(host):
    base, port, data = host
    r = httpx.get(base + "/thinking-context/status", timeout=15)
    assert r.status_code in (200, 503), (r.status_code, r.text[:200])
