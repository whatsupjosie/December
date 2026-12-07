"""A body nested thousands deep, or holding NaN/Infinity, is refused with 400 at the door (written 2026-12-06).

Before: a 200,000-deep array made the JSON check itself fail (RecursionError, HTTP 500) on every JSON route; and a
document saved with NaN in it was accepted, after which reading it back answered 500 for good, because the server's
own JSON writer refuses NaN. Run against the real host with sign-in enforced.
"""
from __future__ import annotations

from tests.test_positions_live import seed, seed_owner  # noqa: F401
import httpx

from tests.test_two_player_world import api, host, tok  # noqa: F401  (host is the running-server fixture)

HEAD = b'{"title":"t","state":%s,"expected_revision":0}'


def _put(base, who, doc, raw):
    return httpx.put(base + f"/api/writers-room/documents/{doc}", content=raw, timeout=30,
                     headers={"Authorization": "Bearer " + tok(who, "guest"), "content-type": "application/json"})


def test_deeply_nested_body_is_a_400_not_a_crash(host):
    base, port, data = host
    seed(data, "amy")
    seed_owner(data)
    r = _put(base, "amy", "deep", HEAD % (b"[" * 200000 + b"]" * 200000))
    assert r.status_code == 400, (r.status_code, r.text[:120])
    assert api(base, "GET", "/api/writers-room/documents/deep", "amy", "guest").status_code == 404


def test_nan_and_infinity_cannot_be_saved_so_the_document_stays_readable(host):
    base, port, data = host
    seed(data, "amy")
    seed_owner(data)
    for token in (b"NaN", b"Infinity", b"-Infinity"):
        r = _put(base, "amy", "poison", HEAD % (b'{"committed":[],"n":' + token + b"}"))
        assert r.status_code == 400, (token, r.status_code, r.text[:120])
    assert api(base, "GET", "/api/writers-room/documents/poison", "amy", "guest").status_code == 404
    ok = _put(base, "amy", "fine", HEAD % b'{"committed":["a"],"n":1.5}')
    assert ok.status_code == 200
    back = api(base, "GET", "/api/writers-room/documents/fine", "amy", "guest")
    assert back.status_code == 200 and back.json()["state"]["n"] == 1.5


def test_moderately_deep_nesting_and_infinite_numbers_are_a_400_not_a_crash(host):
    """3,000 levels deep is within Python's own parser limit but past the route validators', which then crashed while
    quoting the request back (500). 1e999 is valid JSON text that reads as infinity and cannot be sent back out as JSON."""
    base, port, data = host
    seed(data, "amy")
    seed_owner(data)
    for name, raw in (("deep3000", b'{"a":' * 3000 + b"1" + b"}" * 3000),
                      ("deep101", b'{"a":' * 101 + b"1" + b"}" * 101),
                      ("infinity", HEAD % b'{"committed":[],"n":1e999}'),
                      ("negative infinity", HEAD % b'{"committed":[],"n":-1e999}')):
        r = _put(base, "amy", "x" + name.replace(" ", ""), raw)
        assert r.status_code == 400, (name, r.status_code, r.text[:100])
    # a validation error on a body that names big-but-finite numbers still answers normally (422), and nesting of
    # 50 levels (far more than any page sends) is fine
    ok = _put(base, "amy", "nested50", HEAD % (b'{"committed":[],"deep":' + b'{"a":' * 50 + b"1" + b"}" * 50 + b"}"))
    assert ok.status_code == 200, ok.text[:100]
    big = httpx.post(base + "/api/writers-room/documents/y/fork", timeout=15, content=b'{"source_revision":1e300}',
                     headers={"content-type": "application/json", "Authorization": "Bearer " + tok("amy", "guest")})
    assert big.status_code in (404, 422), big.status_code
