"""Ethereal (neon) avatar routes on the real host (uvicorn main:app, sign-in required).

Written 2026-12-06 in the every-system debugging pass. Before the fix any signed-in guest could create, recolor,
re-mood, toggle or export another person's avatar by naming them, and the export used the name as a file name.
"""
from __future__ import annotations

from pathlib import Path

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)


def test_a_guest_changes_only_their_own_avatar_and_staff_may_change_anyones(host):
    base, port, data = host
    seed(data, "amy", "ben")
    seed_owner(data)
    make = lambda who, role, name: api(base, "POST", "/api/avatars/ethereal/create", who, role, json={"user_id": name, "neon_color": "blue"})
    assert make("ben", "guest", "ben").status_code == 200
    spoof_create = make("amy", "guest", "ben2")
    assert spoof_create.status_code == 403, spoof_create.text
    for path, body in [("color", {"color": "pink"}), ("mood", {"mood": "angry"}), ("gesture", {"gesture": "wave"}), ("energy-flow", {}), ("export", {})]:
        hit = api(base, "POST", f"/api/avatars/ethereal/ben/{path}", "amy", "guest", json=body)
        assert hit.status_code == 403, (path, hit.status_code, hit.text)
    skin = api(base, "GET", "/api/avatars/ethereal/ben", "amy", "guest").json()
    assert skin["neon_color"] == "blue" and skin["mood"] != "angry" and skin["current_gesture"] != "wave", skin
    own = api(base, "POST", "/api/avatars/ethereal/ben/color", "ben", "guest", json={"color": "pink"})
    assert own.status_code == 200, own.text
    staff = api(base, "POST", "/api/avatars/ethereal/ben/mood", "josie", "owner", json={"mood": "calm"})
    assert staff.status_code == 200, staff.text


def test_avatar_names_must_be_plain_and_nothing_is_written_outside_the_exports_folder(host):
    base, port, data = host
    seed(data, "cat")
    seed_owner(data)
    before = {p for p in Path(data).parent.rglob("*_skeleton.json")} | {p for p in Path(data).rglob("*_skeleton.json")}
    for bad in ["a\\..\\b", "..", "x" * 200, "has space", "a/b"]:
        got = api(base, "POST", "/api/avatars/ethereal/create", "josie", "owner", json={"user_id": bad})
        assert got.status_code in (400, 404), (bad, got.status_code, got.text)
    junk = api(base, "POST", "/api/avatars/ethereal/create", "cat", "guest", content="not json")
    assert junk.status_code == 400, junk.text
    after = {p for p in Path(data).parent.rglob("*_skeleton.json")} | {p for p in Path(data).rglob("*_skeleton.json")}
    assert after == before
