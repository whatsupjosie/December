"""Avatar-studio slots and the hotspot trigger on the real host (uvicorn main:app, sign-in required).

Written 2026-12-06 in the every-system debugging pass. Before the fix both routes took the person from the request body, so
a guest could place or resize someone else's avatar for everyone to see, or fire a hotspot as someone else; bad numbers
in a slot gave a server error; and the slot table had no limit.
"""
from __future__ import annotations

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)


def test_a_guest_places_only_their_own_avatar_slot_and_staff_may_place_anyones(host):
    base, port, data = host
    seed(data, "amy", "ben")
    seed_owner(data)
    place = lambda who, role, name, **kw: api(base, "POST", "/api/avatar-studio/slot", who, role, json={"user_id": name, **kw})
    assert place("ben", "guest", "ben", position=[1, 0, 0]).status_code == 200
    spoof = place("amy", "guest", "ben", position=[9, 9, 9])
    assert spoof.status_code == 403, spoof.text
    state = api(base, "GET", "/api/avatar-studio/state", "amy", "guest").json()
    slots = {slot["user_id"]: slot for slot in state["slots"]}
    assert slots["ben"]["position"] == [1.0, 0.0, 0.0], slots
    assert place("josie", "owner", "ben", position=[2, 0, 0]).status_code == 200


def test_bad_slot_numbers_are_refused_not_a_server_error(host):
    base, port, data = host
    seed(data, "cat")
    for bad in [{"position": "left"}, {"position": [1, 2]}, {"position": [1, 2, "x"]}, {"scale": [1e308, 1, 1]},
                {"rotation": [True, 0, 0]}, {"position": [0, 0, None]}]:
        got = api(base, "POST", "/api/avatar-studio/slot", "cat", "guest", json={"user_id": "cat", **bad})
        assert got.status_code == 400, (bad, got.status_code, got.text)
    junk = api(base, "POST", "/api/avatar-studio/slot", "cat", "guest", content="not json")
    assert junk.status_code == 400, junk.text


def test_a_guest_cannot_fire_a_hotspot_as_someone_else(host):
    base, port, data = host
    seed(data, "amy", "ben")
    seed_owner(data)
    fire = lambda who, role, name: api(base, "POST", "/api/hotspots/trigger", who, role, json={"room": "vortex_bar", "hotspot_id": "none", "user_id": name})
    spoof = fire("amy", "guest", "ben")
    assert spoof.status_code == 403, spoof.text
    own = fire("amy", "guest", "amy")
    assert own.status_code == 404, own.text                    # it is her own request; there is simply no such hotspot
    staff = fire("josie", "owner", "ben")
    assert staff.status_code == 404, staff.text
