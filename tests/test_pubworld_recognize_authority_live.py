"""POST /api/pubworld/recognize needs a sign-in and survives an infinite coordinate (written 2026-12-06).

Before: it answered anyone with no login (it lists the studio's saved prototype names and does real matching work), and
a block with x = 1e999 (JSON reads that as infinity) crashed the shared block reader with a 500.
"""
from __future__ import annotations

import httpx

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host, tok  # noqa: F401  (host is the running-server fixture)

URL = "/api/pubworld/recognize"
BLOCKS = b'{"blocks":[{"x":0,"y":0,"z":0},{"x":1,"y":0,"z":0}]}'


def test_recognize_needs_a_sign_in(host):
    base, port, data = host
    assert httpx.post(base + URL, content=BLOCKS, headers={"content-type": "application/json"}, timeout=15).status_code == 401
    seed(data, "amy")
    seed_owner(data)
    ok = httpx.post(base + URL, content=BLOCKS, timeout=15,
                    headers={"content-type": "application/json", "Authorization": "Bearer " + tok("amy", "guest")})
    assert ok.status_code == 200 and ok.json()["ok"] is True


def test_infinite_coordinate_is_refused_at_the_door_and_skipped_by_the_reader(host):
    """Raw 1e999 is now refused by the shared JSON check (400). The block reader itself also survives an infinite
    coordinate handed to it directly (it used to raise OverflowError and answer 500)."""
    base, port, data = host
    seed(data, "amy")
    seed_owner(data)
    raw = b'{"blocks":[{"x":1e999,"y":0,"z":0},{"x":0,"y":0,"z":0}]}'
    r = httpx.post(base + URL, content=raw, timeout=15,
                   headers={"content-type": "application/json", "Authorization": "Bearer " + tok("amy", "guest")})
    assert r.status_code == 400, (r.status_code, r.text[:120])
    import main
    rows = main._generated_blocks_to_pubworld_blocks([{"x": float("inf"), "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0}])
    assert len(rows) == 1 and rows[0]["x"] == 0
