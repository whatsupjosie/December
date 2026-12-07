"""Malformed requests on the real host (uvicorn main:app, sign-in required).

Written 2026-12-06 in the every-system debugging pass. A sweep of every write route with eight kinds of broken body found
105 routes that answered with a server error. Most came from one cause (a body that is not JSON, or not an object);
the rest were one-off crashes. These tests keep the representative ones from coming back.
"""
from __future__ import annotations

import httpx
import pytest

from tests.test_positions_live import seed, seed_owner  # noqa: F401
from tests.test_two_player_world import host, tok  # noqa: F401  (host is the running-server fixture)

BAD_BODIES = [
    (b"[]", "application/json"), (b'"x"', "application/json"), (b"null", "application/json"), (b"123", "application/json"),
    (b"{", "application/json"), (b"not json at all", "application/json"), (b"\xff\xfe\x00", "application/json"),
    (b"\xff\xfe\x00", "text/plain"), (b'{"name":123,"text":["x"],"user_id":{"x":1},"prompt":[1],"shot":5}', "application/json"),
]
ROUTES = [
    ("POST", "/api/vault/projects"), ("POST", "/api/vault/open"), ("POST", "/api/vault/files"), ("DELETE", "/api/vault/files/x"),
    ("POST", "/api/avatar-studio/camera/follow"), ("POST", "/api/avatar-studio/architect/plan"), ("POST", "/api/avatar-studio/slot"),
    ("POST", "/api/inference/tts"), ("POST", "/api/pubworld/scenes"), ("POST", "/api/bots"), ("POST", "/api/bots/x/speak"),
    ("POST", "/api/bridge/connect"), ("POST", "/pubworld/api/hotspot"), ("POST", "/api/foresight/files/export"),
    ("POST", "/api/writers-room/documents/x/fork"), ("POST", "/api/foresight/workspace/file"), ("POST", "/api/twin/command"),
]


def send(base, method, path, who, role, body, content_type):
    return httpx.request(method, base + path, content=body, timeout=20,
                         headers={"Authorization": "Bearer " + tok(who, role), "Content-Type": content_type})


@pytest.mark.parametrize("method,path", ROUTES)
def test_a_broken_body_gets_a_plain_refusal_never_a_server_error(host, method, path):
    base, port, data = host
    seed_owner(data)
    for body, content_type in BAD_BODIES:
        got = send(base, method, path, "josie", "owner", body, content_type)
        assert got.status_code < 500 or got.status_code == 503, (method, path, body[:20], content_type, got.status_code, got.text[:200])


def test_a_body_that_says_it_is_json_but_is_not_is_a_400_with_a_clear_message(host):
    base, port, data = host
    seed(data, "amy")
    got = send(base, "POST", "/api/memory/events", "amy", "guest", b"{", "application/json")
    assert got.status_code == 400 and got.json()["detail"] == "Malformed JSON body", got.text


def test_good_json_still_passes_however_the_browser_labels_it(host):
    base, port, data = host
    seed(data, "amy")
    as_json = send(base, "POST", "/api/avatar-studio/slot", "amy", "guest", b'{"user_id":"amy","position":[1,0,0]}', "application/json")
    as_text = send(base, "POST", "/api/avatar-studio/slot", "amy", "guest", b'{"user_id":"amy","position":[2,0,0]}', "text/plain;charset=UTF-8")
    empty = send(base, "POST", "/api/avatar-studio/slot", "amy", "guest", b"", "application/json")
    assert [as_json.status_code, as_text.status_code, empty.status_code] == [200, 200, 400]


def test_the_vault_listings_are_for_staff_only(host):
    base, port, data = host
    seed(data, "amy", "mo")
    seed_owner(data)
    for path in ("/api/vault/status", "/api/vault/files", "/api/vault/projects", "/api/vault/events", "/api/vault/integrity"):
        assert httpx.get(base + path, timeout=15).status_code == 401, path
        assert httpx.get(base + path, headers={"Authorization": "Bearer " + tok("amy", "guest")}, timeout=15).status_code == 403, path
        assert httpx.get(base + path, headers={"Authorization": "Bearer " + tok("mo", "mod")}, timeout=15).status_code == 200, path


def test_bridge_connect_answers_honestly_instead_of_crashing(host):
    base, port, data = host
    seed_owner(data)
    got = send(base, "POST", "/api/bridge/connect", "josie", "owner", b"{}", "application/json")
    assert got.status_code in (200, 503), got.text
    if got.status_code == 200:
        assert got.json()["ok"] is True and got.json()["connected"] in (True, False)
