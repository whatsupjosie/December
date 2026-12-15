"""A character's stored memories are not public (written 2026-12-06; updated 2026-12-15 for main-assembly's rule).

Before: GET /api/memory/{character}/recent and /search answered anyone with no sign-in, and POST /api/memory/store let
any signed-in guest write memories for any character. Josie's rule: what Alex remembers about a person never reaches
the public. Main-assembly's rule (modules/memory_routes.py, chosen 2026-12-12 while the owner left the choice open):
the owner and staff (moderator and up) may read and add; a guest may not.
"""
from __future__ import annotations

import httpx
import pytest

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)

READS = ["/api/memory/pete/recent", "/api/memory/pete/search?query=anything"]


@pytest.mark.parametrize("path", READS)
def test_character_memory_reads_need_staff(host, path):
    base, port, data = host
    seed(data, "amy")
    assert httpx.get(base + path, timeout=15).status_code == 401
    assert api(base, "GET", path, "amy", "guest").status_code == 403
    for role in ("mod", "admin"):
        assert api(base, "GET", path, "amy", role).status_code in (200, 503), role


def test_character_memory_store_needs_staff(host):
    base, port, data = host
    seed(data, "amy")
    body = {"character_id": "pete", "content": "planted", "importance": 0.5}
    assert httpx.post(base + "/api/memory/store", json=body, timeout=15).status_code == 401
    assert api(base, "POST", "/api/memory/store", "amy", "guest", json=body).status_code == 403
