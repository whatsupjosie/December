"""A character's stored memories are not public (written 2026-12-06).

Before: GET /api/memory/{character}/recent and /search answered anyone with no sign-in, and POST /api/memory/store let
any signed-in guest write memories for any character. Josie's rule: what Alex remembers about a person never reaches
the public.
"""
from __future__ import annotations

import httpx
import pytest

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)

READS = ["/api/memory/pete/recent", "/api/memory/pete/search?query=anything"]


@pytest.mark.parametrize("path", READS)
def test_character_memory_reads_need_an_administrator(host, path):
    base, port, data = host
    seed(data, "amy")
    assert httpx.get(base + path, timeout=15).status_code == 401
    for role in ("guest", "mod"):
        assert api(base, "GET", path, "amy", role).status_code == 403, role
    assert api(base, "GET", path, "amy", "admin").status_code in (200, 503)


def test_character_memory_store_needs_an_administrator(host):
    base, port, data = host
    seed(data, "amy")
    body = {"character_id": "pete", "content": "planted", "importance": 0.5}
    assert httpx.post(base + "/api/memory/store", json=body, timeout=15).status_code == 401
    for role in ("guest", "mod"):
        assert api(base, "POST", "/api/memory/store", "amy", role, json=body).status_code == 403, role
