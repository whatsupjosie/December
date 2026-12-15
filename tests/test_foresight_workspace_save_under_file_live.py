"""Saving a workspace file below a name that is already a file answers 409, not a server error (written 2026-12-06).

Found by probing the real host: save "a", then save "a/b" -> mkdir failed and the route answered 500.
"""
from __future__ import annotations

import base64

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)

DATA = base64.b64encode(b"x").decode()


def test_saving_beneath_an_existing_file_is_refused_clearly(host):
    base, port, data = host
    seed(data, "amy")
    seed_owner(data)
    first = api(base, "POST", "/api/foresight/workspace/file", "amy", "guest", json={"path": "Notes", "data": DATA})
    assert first.status_code == 200
    for path in ("Notes/draft.txt", "Notes/deeper/draft.txt"):
        r = api(base, "POST", "/api/foresight/workspace/file", "amy", "guest", json={"path": path, "data": DATA})
        assert r.status_code == 409, (path, r.status_code, r.text[:120])
        assert "is a file" in r.json()["detail"]
    # the original file is untouched and ordinary nested saves still work
    listing = api(base, "GET", "/api/foresight/workspace/files", "amy", "guest").json()["files"]
    assert [f["path"] for f in listing] == ["Notes"]
    ok = api(base, "POST", "/api/foresight/workspace/file", "amy", "guest", json={"path": "Scripts/a/b.py", "data": DATA})
    assert ok.status_code == 200
