"""The REST hotspot route and the TV hotspot, on the real host (uvicorn main:app, sign-in required).

Written 2026-12-06 in the every-system debugging pass. The route took `client_id` from the request body and wrote a
memory event under that name, so a guest could write events into someone else's memory record; and the TV hotspot kept
one entry per room name the client chose, without a limit.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import httpx

from tests.test_positions_live import ok, seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)


def events_for(data, user):
    rows = []
    for db in Path(data).rglob("*.db"):
        try:
            with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as c:
                rows += c.execute("SELECT user_id, feature_id, room_id FROM memory_events WHERE user_id = ?", (user,)).fetchall()
        except sqlite3.Error:
            continue
    return rows


def test_a_guest_cannot_write_hotspot_events_into_someone_elses_record(host):
    base, port, data = host
    seed(data, "amy", "ben")
    seed_owner(data)
    hit = lambda who, role, **body: api(base, "POST", "/pubworld/api/hotspot", who, role, json={"room": "vortex_bar", "action": "tv", "data": {}, **body})
    assert httpx.post(base + "/pubworld/api/hotspot", json={"client_id": "ben", "room": "x", "action": "tv"}, timeout=15).status_code == 401
    spoof = hit("amy", "guest", client_id="ben")
    assert spoof.status_code == 403, spoof.text
    assert events_for(data, "ben") == []
    mine = hit("amy", "guest", client_id="amy")
    assert mine.status_code == 200 and mine.json()["status"] == "ok", mine.text
    plain = hit("amy", "guest")                                                   # no client_id: it is the caller
    assert plain.status_code == 200, plain.text
    assert len(events_for(data, "amy")) >= 2
    assert events_for(data, "ben") == []
    staff = hit("josie", "owner", client_id="ben")                                # staff may act for someone
    assert staff.status_code == 200, staff.text


def test_the_tv_hotspot_does_not_grow_without_limit():
    from modules import pubworld_hotspots as hs
    for n in range(5000):
        hs._handle_tv("amy", f"made-up-room-{n}", {})
    assert len(hs._tv_state) <= 256, len(hs._tv_state)
    hs._handle_tv("amy", "made-up-room-4999", {})
    assert hs._tv_state["made-up-room-4999"] != "off"          # the most recent rooms are the ones kept
