"""The user, 2026-12-13: "the host can't be banned. The host can't be banned."

Whoever holds the host position of a gathering or event, or the director position of a shoot (she, 2026-12-04: the
director is basically the host during a shoot), cannot be banned, booted or banned from chat by anyone while they hold
it. The owner takes the position back first. On the real host, sign-in enforced, temporary data folder.
"""
from __future__ import annotations

import pytest

from tests.test_positions_live import invite, ok, owner, seed
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)


@pytest.mark.parametrize("kind,position", [("gathering", "host"), ("shoot", "director")])
def test_the_one_in_charge_cannot_be_banned_by_anyone(host, kind, position):
    base, port, data = host
    who = f"lead{position}"
    seed(data, who, "modmo")
    invite(base, who)
    session = ok(owner(base, "POST", "/api/positions/sessions", json={"name": f"the {kind}", "kind": kind}), 201)
    grant = ok(owner(base, "POST", f"/api/positions/sessions/{session['session']['id']}/grants",
                     json={"user": who, "position": position}), 201)["id"]

    attempts = [("/api/governance/ban", {"user_id": who, "ban_type": "permanent"}),
                ("/api/governance/ban", {"user_id": who.upper(), "ban_type": "session"}),
                ("/api/governance/kick", {"user_id": who}),
                ("/api/governance/chat-ban", {"user_id": who})]
    for presser, role in (("josie", "owner"), ("modmo", "mod")):
        for path, body in attempts:
            r = api(base, "POST", path, presser, role, json=body)
            if role == "owner":            # the owner passes every other rule, so only this one can refuse
                assert r.status_code == 403 and f"The {position} can't be banned" in r.text, (path, body, r.text)
            else:                          # a moderator is also held by the warnings-first rule (409)
                assert r.status_code in (403, 409), (path, body, r.status_code, r.text)
    assert api(base, "GET", "/api/positions/me", who, "guest").status_code == 200     # still in

    ok(owner(base, "POST", f"/api/positions/grants/{grant}/revoke"))
    ok(owner(base, "POST", "/api/governance/chat-ban", json={"user_id": who}))
    ok(owner(base, "POST", "/api/governance/ban", json={"user_id": who, "ban_type": "permanent"}))
    assert api(base, "GET", "/api/positions/me", who, "guest").status_code == 403


def test_a_director_cannot_be_muted_either(host):
    """The same one meaning of "host" covers the user's other rule of that day, "You can't mute the host." """
    base, port, data = host
    seed(data, "dira", "watcher")
    invite(base, "dira", "watcher")
    session = ok(owner(base, "POST", "/api/positions/sessions", json={"name": "night shoot", "kind": "shoot"}), 201)
    ok(owner(base, "POST", f"/api/positions/sessions/{session['session']['id']}/grants",
             json={"user": "dira", "position": "director"}), 201)
    r = api(base, "POST", "/api/speech/mutes", "watcher", "guest", json={"user_id": "dira"})
    assert r.status_code == 403 and "mute the host" in r.text, r.text
