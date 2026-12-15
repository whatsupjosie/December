"""Hostile path and query values on pages that used to answer 500 (written 2026-12-06, found by fuzzing every GET route).

Each case below crashed the live host before: a name longer than the file system allows, '..' as a project name,
and numbers too big for SQLite or for a port.
"""
from __future__ import annotations

import urllib.parse

import pytest

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)

LONG = "a" * 3000
HUGE = "99999999999999999999"

# (path, expected status codes). 4xx means "refused cleanly"; the point is that none of them is a 5xx.
CASES = [
    ("/api/foresight/workspace/file?path=" + "b" * 300, {422}),
    ("/api/foresight/workspace/file?path=Scripts/" + "c" * 300 + ".py", {422}),
    ("/api/projects/" + LONG + "/credits/crawl.txt", {400}),
    ("/api/projects/" + LONG + "/credits/export", {400}),
    ("/api/projects/%2e%2e/credits/export", {400}),
    ("/api/pubworld/scenes/" + LONG, {404}),
    ("/api/vault/events?limit=" + HUGE, {422}),
    ("/api/writers-room/documents/doc1/revisions/" + HUGE, {422}),
]

# Updated 2026-12-15 when this test joined main-assembly. Preflight there no longer reads a host or port from the
# caller at all: it checks the address the server itself is listening on (modules/pubpartner_routes.py, preflight).
# So these values cannot aim it at another machine or crash it; they are ignored.
IGNORED = [
    "/api/pubpartner/preflight?port=" + HUGE,
    "/api/pubpartner/preflight?host=10.1.2.3&port=22",
    "/api/pubpartner/preflight?host=169.254.169.254&port=80",
]


@pytest.mark.parametrize("path", IGNORED)
def test_preflight_ignores_a_caller_chosen_address(host, path):
    base, port, data = host
    seed_owner(data)
    r = api(base, "GET", path, "josie", "owner")
    assert r.status_code == 200, (path, r.status_code, r.text[:200])
    assert "10.1.2.3" not in r.text and "169.254.169.254" not in r.text and HUGE not in r.text


@pytest.mark.parametrize("path,expected", CASES)
def test_hostile_value_is_refused_not_a_server_error(host, path, expected):
    base, port, data = host
    seed_owner(data)
    r = api(base, "GET", path, "josie", "owner")
    assert r.status_code in expected, (path[:90], r.status_code, r.text[:200])


def test_normal_values_still_work(host):
    base, port, data = host
    seed_owner(data)
    assert api(base, "GET", "/api/pubpartner/preflight?host=127.0.0.1&port=8000", "josie", "owner").status_code == 200
    assert api(base, "GET", "/api/projects/my-movie/credits/export", "josie", "owner").status_code == 200
    assert api(base, "GET", "/api/vault/events?limit=5", "josie", "owner").status_code == 200
