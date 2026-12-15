"""A banned person cannot open, join or keep a participant microphone slot (written 2026-12-06).

Before this, ban only stopped chat and sign-in paths; a banned person who already held a token could still
reserve a microphone slot on an open audio desk.
"""
from __future__ import annotations

import struct

from fastapi import FastAPI
from fastapi.testclient import TestClient

import modules.participant_audio as pa
from modules.auth import create_access_token
from modules.participant_audio import create_participant_audio_router
from modules.route_security import current_identity
from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)


def test_banned_person_is_refused_on_the_live_host(host):
    base, port, data = host
    seed(data, "ben")
    seed_owner(data)
    desk = api(base, "POST", "/api/participant-audio/rooms", "josie", "owner")
    assert desk.status_code == 201, desk.text
    rid = desk.json()["room"]
    join = "/api/participant-audio/rooms/%s/peers" % rid
    # not banned: the desk is simply not listening yet (409), which proves the request got past sign-in
    assert api(base, "POST", join, "ben", "guest", json={"consent": True}).status_code == 409
    assert api(base, "POST", "/api/governance/ban", "josie", "owner",
               json={"user_id": "ben", "reason": "test", "duration_seconds": 3600}).status_code == 200
    r = api(base, "POST", join, "ben", "guest", json={"consent": True})
    assert r.status_code == 403, (r.status_code, r.text)


def test_a_ban_drops_a_connected_microphone(monkeypatch):
    removed = set()
    monkeypatch.setattr(pa, "REMOVED", lambda user: user in removed)
    actor = {"user_id": "director", "role": "owner", "authenticated": True}
    app = FastAPI()
    app.dependency_overrides[current_identity] = lambda: dict(actor)
    app.include_router(create_participant_audio_router(clock=lambda: 100.0))
    client = TestClient(app)
    host_res = client.post("/api/participant-audio/rooms").json()

    def path(r):
        return "/api/participant-audio/rooms/%s/peers/%s" % (r["room"], r["peer"])

    def headers(user, role="owner"):
        return {"Authorization": "Bearer " + create_access_token({"sub": user, "role": role}), "Origin": "http://testserver"}

    with client.websocket_connect(path(host_res) + "/media", headers=headers("director")) as h:
        h.send_json({"key": host_res["key"], "sample_rate": 48000})
        assert h.receive_json() == {"ok": True}
        actor["user_id"] = "performer"
        guest = client.post("/api/participant-audio/rooms/%s/peers" % host_res["room"], json={"consent": True}).json()
        with client.websocket_connect(path(guest) + "/media", headers=headers("performer", "guest")) as g:
            g.send_json({"key": guest["key"], "sample_rate": 48000})
            assert g.receive_json() == {"ok": True}
            h.receive_json()  # source announcement
            first = struct.pack("<Ihhh", 0, 1, 2, 3)
            g.send_bytes(first)
            assert h.receive_bytes() == bytes.fromhex(guest["peer"]) + first
            removed.add("performer")
            g.send_bytes(struct.pack("<Ihhh", 1, 1, 2, 3))
            left = h.receive_json()
            assert left == {"type": "left", "peer": guest["peer"]}
