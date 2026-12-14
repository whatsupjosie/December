"""The user, 2026-12-13, on "host":

    "If we say host in terms of who is hosting the session, then in that sense the host cannot be banned. Otherwise the
    entire session crashes. If we use host just to mean who is hosting the party, the event, well, if they're just
    hosting and the owner is there and it's their program and it's the one hosting the feed, then in that case the host
    can be banned."

So the owner, whose program carries the session, can't be banned, booted or banned from chat by anyone. A person who
only holds the Host or Director position can be. On the real host, sign-in enforced, temporary data folder.
"""
from __future__ import annotations

import pytest

from tests.test_positions_live import invite, ok, owner, seed, seed_owner
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)


def test_the_one_whose_program_hosts_the_session_cannot_be_banned_by_anyone(host):
    base, port, data = host
    seed(data, "modmo")
    seed_owner(data)                       # the owner's real account, as setup makes it
    invite(base, "modmo")
    attempts = [("/api/governance/ban", {"user_id": "josie", "ban_type": "permanent"}),
                ("/api/governance/ban", {"user_id": "JOSIE", "ban_type": "session"}),
                ("/api/governance/kick", {"user_id": "josie"}),
                ("/api/governance/chat-ban", {"user_id": "josie"})]
    for presser, role in (("josie", "owner"), ("modmo", "mod")):      # not even by the owner's own slip
        for path, body in attempts:
            r = api(base, "POST", path, presser, role, json=body)
            refused = (400, 403) if path.endswith("chat-ban") else (403,)    # banning yourself from chat answers 400
            assert r.status_code in refused, (presser, path, body, r.status_code, r.text)
    assert api(base, "GET", "/api/positions/me", "josie", "owner").status_code == 200     # the session is still theirs


@pytest.mark.parametrize("kind,position", [("gathering", "host"), ("shoot", "director")])
def test_someone_only_hosting_the_event_can_be_banned(host, kind, position):
    base, port, data = host
    who = f"lead{position}"
    seed(data, who)
    invite(base, who)
    session = ok(owner(base, "POST", "/api/positions/sessions", json={"name": f"the {kind}", "kind": kind}), 201)
    ok(owner(base, "POST", f"/api/positions/sessions/{session['session']['id']}/grants",
             json={"user": who, "position": position}), 201)
    ok(owner(base, "POST", "/api/governance/chat-ban", json={"user_id": who}))
    ok(owner(base, "POST", "/api/governance/ban", json={"user_id": who, "ban_type": "permanent"}))
    assert api(base, "GET", "/api/positions/me", who, "guest").status_code == 403
