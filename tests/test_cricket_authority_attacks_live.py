"""Authority attacks on the real host (uvicorn main:app, sign-in required, real accounts and tokens).

Written 2026-12-06 during the every-system debugging pass. Each test is an attack that must fail:
a guest using staff actions, staff acting against the owner, and the owner being reached through a
differently written name (case, spaces, invisible characters), which would slip past a role lookup done on
the exact string while the engine that mutes or bans normalizes the name.
"""
from __future__ import annotations

import pytest

from tests.test_positions_live import ok, seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)

OWNER_NAMES = ["josie", "JOSIE", "Josie", " josie", "josie ", "josie​", "josie\n", "​josie", "josıe"]
STAFF_ACTIONS = [
    ("/api/governance/mute", {"user_id": "{t}", "reason": "attack"}),
    ("/api/governance/chat-ban", {"user_id": "{t}", "reason": "attack"}),
    ("/api/governance/freeze", {"user_id": "{t}", "reason": "attack"}),
    ("/api/governance/kick", {"user_id": "{t}", "reason": "attack"}),
    ("/api/governance/ban", {"user_id": "{t}", "reason": "attack", "duration_seconds": 3600}),
]


def _fill(body, target):
    return {k: (target if v == "{t}" else v) for k, v in body.items()}


@pytest.mark.parametrize("path,body", STAFF_ACTIONS)
def test_a_guest_cannot_use_any_staff_action(host, path, body):
    base, port, data = host
    seed(data, "amy", "ben")
    r = api(base, "POST", path, "amy", "guest", json=_fill(body, "ben"))
    assert r.status_code in (401, 403), (path, r.status_code, r.text[:200])


@pytest.mark.parametrize("path,body", STAFF_ACTIONS)
@pytest.mark.parametrize("target", OWNER_NAMES)
def test_a_moderator_cannot_touch_the_owner_by_any_spelling_of_the_name(host, path, body, target):
    """A spelling may be refused or may land on a different (look-alike) name; either way the owner herself must be untouched."""
    base, port, data = host
    seed_owner(data)
    seed(data, "mo")
    r = api(base, "POST", path, "mo", "mod", json=_fill(body, target))
    assert r.status_code < 500, (path, repr(target), r.status_code, r.text[:200])
    sent = api(base, "POST", "/api/chat/rooms/world/send", "josie", "owner", json={"text": f"owner speaks after {path} on {target!r}"})
    assert sent.status_code == 200, ("owner was affected", path, repr(target), sent.status_code, sent.text[:200])
    me = api(base, "GET", "/api/positions/me", "josie", "owner")
    assert me.status_code == 200, me.text[:200]
