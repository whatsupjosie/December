"""Mic cough, mic profiles and media intake on the real host (sign-in required).

Written 2026-12-06 in the every-system debugging pass. Before it:
- POST /api/media/intake took files up to 256 MB, code included, from anyone with no sign-in.
- POST /api/mic/cough let anyone with no sign-in mark any user as coughing (and so silence them), with no limit
  on how many users it remembered.
- POST /api/mic/profiles let a moderator write a .json file outside the mic folder through the profile id.
"""
from __future__ import annotations

import httpx

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)

COUGH = {"type": "cough", "payload": {"user_id": "mic_1", "display_name": "Host", "active": True}}


def test_media_intake_needs_a_moderator(host):
    base, port, data = host
    seed(data, "amy")
    files = {"file": ("note.py", b"print(1)", "text/plain")}
    assert httpx.post(base + "/api/media/intake", files=files, timeout=15).status_code == 401
    assert api(base, "POST", "/api/media/intake", "amy", "guest", files=files).status_code == 403
    ok = api(base, "POST", "/api/media/intake", "amy", "mod", files=files)
    assert ok.status_code == 200, ok.text
    assert ok.json()["kind"] == "code_asset"
    # the file goes under the host's configured data folder, not into ./data beside the code
    from pathlib import Path
    assert any(Path(data, "media_intake").rglob("note_*.py")), list(Path(data).rglob("note_*"))


def test_cough_needs_a_moderator_and_checks_its_input(host):
    base, port, data = host
    seed(data, "amy")
    assert httpx.post(base + "/api/mic/cough", json=COUGH, timeout=15).status_code == 401
    assert api(base, "POST", "/api/mic/cough", "amy", "guest", json=COUGH).status_code == 403
    assert api(base, "POST", "/api/mic/cough", "amy", "mod", json=COUGH).status_code == 200
    for bad in ({"user_id": {"x": 1}, "active": True}, {"user_id": "../x", "active": True},
                {"user_id": "mic_1", "active": "yes"}, {"user_id": "mic_1", "display_name": [1], "active": True}):
        r = api(base, "POST", "/api/mic/cough", "amy", "mod", json={"type": "cough", "payload": bad})
        assert r.status_code == 400, (bad, r.status_code, r.text)
    # release so the next test starts clean
    off = {"type": "cough", "payload": {"user_id": "mic_1", "active": False}}
    assert api(base, "POST", "/api/mic/cough", "amy", "mod", json=off).status_code == 200


def test_mic_profile_id_cannot_leave_the_mic_folder(host):
    base, port, data = host
    seed(data, "amy")
    for bad in ("../../escaped", "a/b", "a\\b", "x" * 65, "", "a b", "a:b"):
        r = api(base, "POST", "/api/mic/profiles", "amy", "mod", json={"id": bad, "name": "x", "role": "guest"})
        assert r.status_code in (400, 422), (bad, r.status_code)
    assert not list(data.rglob("escaped.json"))
    good = api(base, "POST", "/api/mic/profiles", "amy", "mod", json={"id": "mic_1796595726000", "name": "Amy", "role": "guest"})
    assert good.status_code == 200, good.text
