"""The user, 2026-12-13: each Cricket has the same permissions as the user it is assigned to. On the real host
(uvicorn main:app, sign-in enforced, temporary data folder, real HTTP): a guest's Cricket can't open what the guest
can't (the issued list, Jeremy's intake), and before Take me there it tells the guest whether their own door at the
room is open, closed or a knock; the owner's Cricket gets the owner's doors."""
from __future__ import annotations

import urllib.parse

from tests.test_positions_live import seed
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)

TITLE = "Pausing a take"                      # a manual entry that names a room (the control room)


def place(base, who, role):
    r = api(base, "GET", "/api/cricket/place?title=" + urllib.parse.quote(TITLE), who, role)
    assert r.status_code == 200, r.text
    return r.json()


def test_a_cricket_goes_only_where_its_user_can(host):
    base, port, data = host
    seed(data, "pina", "pobi")
    assert place(base, "josie", "owner")["door"] == "in"
    outside = place(base, "pina", "guest")
    assert outside["room"] == "control_room" and outside["door"] in ("knock", "closed")
    assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
               json={"door": "_place", "user_id": "pobi", "invited": True}).status_code == 200
    assert place(base, "pobi", "guest")["door"] == "in"             # let into the place, the room's door is theirs too
    # what the user can't open, their Cricket can't either
    assert api(base, "GET", "/api/cricket/issued", "pina", "guest").status_code == 403
    assert api(base, "GET", "/api/cricket/jeremy", "pina", "guest").status_code == 403
    assert api(base, "GET", "/api/cricket", "pina", "guest").json()["jeremy"] is None
    # looking things up in the manual is open to everyone
    assert api(base, "GET", "/api/cricket/place", "pina", "guest", params={"title": "Name tags"}).status_code == 200
    page = api(base, "GET", "/static/cricket_show_me.js", "pina", "guest").text
    assert "closed to you right now" in page and "knock when you get there" in page
