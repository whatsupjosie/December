"""The user, 2026-12-13: "You can't mute the host." Then, the same day, on who that is: "All guests can be muted. The one
person who is not a guest can't be muted." So only the owner, whose program hosts the session, can't be put on anyone's
mute list. A guest holding the Host position can. On the real host (uvicorn main:app, sign-in enforced, temporary data
folder, real HTTP and websocket)."""
from __future__ import annotations

import asyncio

from tests.test_positions_live import seed, seed_owner
from tests.test_two_player_world import Walker, api, host  # noqa: F401  (host is the running-server fixture)


def test_the_host_cannot_be_muted_on_the_real_server(host):
    base, port, data = host
    seed(data, "mana", "mhal", "mcy")
    seed_owner(data)

    async def run():
        josie = await Walker.open(port, "hm-josie", "josie", "owner")
        r = api(base, "POST", "/api/positions/sessions", "josie", "owner", json={"name": "Quiz", "kind": "gathering", "rooms": []})
        sid = r.json()["session"]["id"]
        mute = lambda who: api(base, "POST", "/api/speech/mutes", "mana", "guest", json={"user_id": who})
        assert mute("mhal").status_code == 200                    # not hosting yet
        r = api(base, "POST", f"/api/positions/sessions/{sid}/grants", "josie", "owner",
                json={"user": "mhal", "position": "host"})
        assert r.status_code in (200, 201), r.text
        assert api(base, "DELETE", "/api/speech/mutes/mhal", "mana", "guest").status_code == 200
        assert mute("mhal").status_code == 200                    # holding the Host position, still a guest
        refused = mute("josie")                                   # the owner's program hosts the session
        assert refused.status_code == 403 and refused.json()["detail"] == "You can't mute the host."
        assert mute("mcy").status_code == 200
        listed = {m["user"] for m in api(base, "GET", "/api/speech/mutes", "mana", "guest").json()["mutes"]}
        assert listed == {"mcy", "mhal"}
        await josie.ws.close()
        await asyncio.sleep(0.5)                                  # no walker window open: still the registered owner
        away = mute("josie")
        assert away.status_code == 403 and away.json()["detail"] == "You can't mute the host.", away.text

    asyncio.run(run())
