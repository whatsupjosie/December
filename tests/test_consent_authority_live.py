"""Consent and the waiting-room lists, on the real host (uvicorn main:app, sign-in required, real accounts and tokens).

Written 2026-12-06 in the every-system debugging pass. Before this, with no login at all, anyone could record or revoke
consent for any person (POST /api/governance/consent) and read the names, ids and consents of everyone waiting.
"""
from __future__ import annotations

import httpx
import pytest

from tests.test_positions_live import ok, seed, seed_owner  # noqa: F401
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)

AIRLOCK_ID = "user_k3j9x2ab"      # what static/waiting_room.html makes in the browser: "user_" + 8 letters or digits
TYPES = ("tos", "recording", "ai_disclosure", "data_processing")


def consent(base, user, kind="tos", granted=True, who=None, role="guest", token=None):
    body = {"user_id": user, "consent_type": kind, "granted": granted}
    if who:
        return api(base, "POST", "/api/governance/consent", who, role, json=body)
    headers = {"Authorization": "Bearer " + token} if token else {}
    return httpx.post(base + "/api/governance/consent", json=body, headers=headers, timeout=15)


def test_a_stranger_cannot_record_or_revoke_consent_for_a_named_person(host):
    base, port, data = host
    seed(data, "amy")
    for kind in TYPES:
        assert consent(base, "amy", kind).status_code == 401
        assert consent(base, "amy", kind, granted=False).status_code == 401
    assert httpx.get(base + "/api/governance/consent/amy", timeout=15).status_code == 401
    assert httpx.get(base + "/api/governance/consent/amy/check", timeout=15).status_code == 401
    assert httpx.get(base + "/api/governance/consent/someone-else", timeout=15).status_code == 401
    # nothing was written for amy
    owner_view = ok(api(base, "GET", "/api/governance/consent/amy", "josie", "owner"))
    assert not any(owner_view.values()), owner_view


def test_a_signed_in_person_answers_only_for_themself_and_staff_for_anyone(host):
    base, port, data = host
    seed(data, "amy", "ben")
    seed_owner(data)
    for kind in TYPES:
        ok(consent(base, "amy", kind, who="amy"))
    assert consent(base, "ben", "tos", who="amy").status_code == 403          # not on someone's behalf
    assert consent(base, "ben", "tos", granted=False, who="amy").status_code == 403
    assert api(base, "GET", "/api/governance/consent/ben", "amy", "guest").status_code == 403
    assert ok(api(base, "GET", "/api/governance/consent/amy/check", "amy", "guest"))["allowed"] is True
    ok(consent(base, "ben", "tos", who="josie", role="owner"))                  # staff may
    assert ok(api(base, "GET", "/api/governance/consent/ben", "josie", "owner"))["tos"] is True
    assert consent(base, "amy", "tos", token="not-a-real-token").status_code == 401


def test_the_airlock_visitor_with_no_account_can_still_answer_for_their_own_random_id(host):
    base, port, data = host
    for kind in TYPES:
        assert consent(base, AIRLOCK_ID, kind).status_code == 200
    check = httpx.get(base + f"/api/governance/consent/{AIRLOCK_ID}/check", timeout=15)
    assert check.status_code == 200 and check.json()["allowed"] is True, check.text
    # and a made-up name that is not the airlock's shape is not accepted
    for bad in ("user_short", "USER_K3J9X2AB", "user_k3j9x2abc", "josie", "u_1234567890abcdef1234"):
        assert consent(base, bad).status_code == 401, bad
    r = httpx.post(base + "/api/governance/waiting-room/request", timeout=15,
                   json={"user_id": AIRLOCK_ID, "display_name": "A visitor", "target_room": "studio", "consents": {k: True for k in TYPES}})
    assert r.status_code == 200 and r.json()["ok"] is True, r.text
    assert httpx.get(base + "/api/governance/waiting-room/host?state=pending", timeout=15).status_code == 200


def test_who_is_waiting_is_for_staff_only(host):
    base, port, data = host
    seed(data, "amy", "mo")
    seed_owner(data)
    httpx.post(base + "/api/governance/waiting-room/request", timeout=15,
               json={"user_id": "user_zz11yy22", "display_name": "Visitor Q", "target_room": "studio", "consents": {k: True for k in TYPES}})
    for path in ("/api/governance/waiting-room", "/api/governance/waiting-room/pending"):
        assert httpx.get(base + path, timeout=15).status_code == 401, path
        assert api(base, "GET", path, "amy", "guest").status_code == 403, path
        listed = ok(api(base, "GET", path, "mo", "mod"))
        rows = listed.get("waiting") or listed.get("pending")
        assert any(r["user_id"] == "user_zz11yy22" and r["display_name"] == "Visitor Q" for r in rows), (path, listed)
