"""Linked copies (modules/linked_copies.py): the link code, the signature on every call between copies, and the rules
that keep a link to the one thing it is for."""
from __future__ import annotations

import asyncio
import json

import pytest

from modules.linked_copies import (LINKED, LinkError, LinkedCopies, clean_address, make_code, read_code, sign)


def test_a_link_code_carries_the_address_and_nothing_breaks_it_quietly():
    code = make_code("http://10.0.0.2:8000", "L-0123456789abcdef", "s" * 43)
    assert read_code(" " + code[:20] + "\n" + code[20:]) == {"address": "http://10.0.0.2:8000",
                                                              "id": "L-0123456789abcdef", "secret": "s" * 43}
    for bad in ("hello", "PUBCAST-LINK:@@@", code[:-6]):
        with pytest.raises(LinkError):
            read_code(bad)
    assert clean_address("https://studio.example.com/") == "https://studio.example.com"
    for bad in ("ftp://x", "http://user:pw@x", "http://x/path", "http://x?q=1", "studio"):
        with pytest.raises(LinkError):
            clean_address(bad)


def make(tmp_path, name, network, clock):
    async def send(method, url, headers, body):
        address, path = url.split("/api/", 1)
        return await network[address]("POST", "/api/" + path, headers, body)
    log = []
    return LinkedCopies(tmp_path / f"{name}.db", send, lambda *a: log.append(a), clock=lambda: clock[0]), log


def test_two_copies_link_once_and_only_signed_fresh_calls_get_through(tmp_path):
    clock, network = [1_000_000.0], {}
    a, a_log = make(tmp_path, "a", network, clock)
    b, b_log = make(tmp_path, "b", network, clock)

    def serve(copy, states_for):
        async def handle(method, path, headers, body):
            try:
                row = copy.check({k.lower(): v for k, v in headers.items()}, method, path, body, states_for(path))
            except LinkError as exc:
                return exc.status, {"detail": exc.message}
            if path.endswith("/hello"):
                copy.hello(row["id"], json.loads(body)["address"])
            return 200, {"ok": True}
        return handle

    states = lambda path: ("offered",) if path.endswith("/hello") else (LINKED,)
    network["http://a:1"], network["http://b:2"] = serve(a, states), serve(b, states)

    async def run():
        offered = a.offer("Studio B", "http://a:1", "josie")
        assert offered["link"]["state"] == "offered" and a_log[-1][0] == "LINK_OFFERED"
        with pytest.raises(LinkError):                          # the code is for the other copy
            await a.join(offered["code"], "Studio A", "http://a:1", "josie")
        made = await b.join(offered["code"], "Studio A", "http://b:2", "pat")
        assert made["link"]["state"] == LINKED and made["link"]["address"] == "http://a:1"
        assert [(l["state"], l["address"]) for l in a.all()] == [(LINKED, "http://b:2")]
        assert "secret" not in a.all()[0]
        with pytest.raises(LinkError) as again:                 # a code works once
            await b.join(offered["code"], "Studio A", "http://b:2", "pat")
        assert again.value.status == 409

        # A signed boot from a to b gets through once; a repeat, an old call and a wrong signature do not.
        row = a.linked()[0]
        body = b'{"by":"sam","target":"trol","reason":""}'
        headers = {"X-Pubcast-Link": row["id"], "X-Pubcast-Time": str(int(clock[0])), "X-Pubcast-Nonce": "n" * 16,
                   "X-Pubcast-Sign": sign(row["secret"], "POST", "/api/linked-copies/remote/boot", str(int(clock[0])),
                                          "n" * 16, body)}
        handle = network["http://b:2"]
        assert (await handle("POST", "/api/linked-copies/remote/boot", headers, body))[0] == 200
        status, said = await handle("POST", "/api/linked-copies/remote/boot", headers, body)
        assert status == 403 and said["detail"] == "That call was already received."
        changed = dict(headers, **{"X-Pubcast-Nonce": "m" * 16})
        assert (await handle("POST", "/api/linked-copies/remote/boot", changed, body))[0] == 403   # signature covers it
        assert (await handle("POST", "/api/linked-copies/remote/boot", headers, body + b" "))[0] == 403
        clock[0] += 400
        assert (await handle("POST", "/api/linked-copies/remote/boot", headers, body))[1]["detail"].startswith(
            "The call is too old")
        assert any(e[0] == "LINK_CALL_REFUSED" for e in b_log)

        results = await a.boot_everywhere("sam", "trol", "spam")
        assert results == [{"id": row["id"], "name": "Studio B", "result": "booted"}]

        # Ending forgets the secret on both sides; nothing more gets through.
        out = await a.end(row["id"], "josie")
        b.ended_by_other(row["id"])
        assert out["told"] is True and a.all() == [] and b.all() == [] and a.linked() == []
        assert await a.boot_everywhere("sam", "trol", "") == []

    asyncio.run(run())


def test_one_press_asks_every_copy_at_once_so_a_slow_one_does_not_hold_up_the_rest(tmp_path):
    """Each copy can take up to ten seconds to answer. Asked one after another, five slow copies would keep the person
    pressing Boot everywhere waiting most of a minute. They are asked together, and the answers keep the copies'
    order (review, 2026-12-13)."""
    import sqlite3
    import time

    async def send(method, url, headers, body):
        await asyncio.sleep(0.4)
        if "slow-c" in url:
            raise OSError("no answer")
        return (200, {"ok": True}) if "copy-a" in url else (403, {"detail": "Not here."})

    links = LinkedCopies(tmp_path / "x.db", send, lambda *a: None)
    with sqlite3.connect(tmp_path / "x.db") as db:
        for i, name in enumerate(("copy-a", "copy-b", "slow-c")):
            db.execute("INSERT INTO links (id, name, address, secret, state, side, made_at) VALUES (?,?,?,?,?,?,?)",
                       (f"L-{i}", name, f"http://{name}:8000", "s" * 43, LINKED, "offered", float(i)))
    start = time.monotonic()
    results = asyncio.run(links.boot_everywhere("sam", "trol", "spam"))
    assert time.monotonic() - start < 0.9
    assert [(r["name"], r["result"]) for r in results] == [
        ("copy-a", "booted"), ("copy-b", "refused: Not here."), ("slow-c", "did not answer")]
