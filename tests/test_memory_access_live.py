"""Asking to see one memory, on the real host (uvicorn main:app, sign-in enforced, temporary data folder, real HTTP).
The user, 2026-12-13: "nobody else can read the memories unless they have access to them, and that includes the
crickets. If they want access to a specific memory, they can request it from Jeremy. And Jeremy can raise it to the
person. And if the person authorizes it, then they can see it." """
from __future__ import annotations

import sqlite3
from pathlib import Path

from tests.test_positions_live import seed
from tests.test_two_player_world import api, host  # noqa: F401  (host is the running-server fixture)

WORDS = "Pip remembers that the quiz night ended early because of the storm."


def ok(r):
    assert r.status_code == 200, (r.status_code, r.text)
    return r.json()


def test_one_memory_opens_only_through_jeremy_and_the_persons_yes(host):
    base, port, data = host
    seed(data, "mana", "mben", "mcy")
    ok(api(base, "POST", "/api/memory/store", "josie", "owner", json={"character_id": "pip", "content": WORDS}))
    assert api(base, "GET", "/api/memory/pip/recent", "mana", "guest").status_code == 403      # no access of her own

    asked = ok(api(base, "POST", "/api/memory/access", "mana", "guest",
                   json={"character": "pip", "why": "what Pip remembers about the quiz night"}))
    rid = asked["request"]["id"]
    assert asked["told"].startswith("Jeremy Cricket passed your request to Jeremy")
    # Jeremy Cricket raised it to Jeremy, with no memory words and no asker's words
    item = [i for i in ok(api(base, "GET", "/api/cricket/jeremy", "josie", "owner"))["items"]
            if i["subject"] == f"memory request {rid}"]
    assert len(item) == 1 and item[0]["from"] == "Jeremy Cricket" and "storm" not in item[0]["summary"]
    assert api(base, "GET", f"/api/memory/access/{rid}/memory", "mana", "guest").status_code == 404
    assert api(base, "POST", f"/api/memory/access/{rid}/decide", "mben", "guest", json={"allow": True}).status_code == 404
    assert api(base, "POST", f"/api/memory/access/{rid}/raise", "mana", "guest",
               json={"person": "mben"}).status_code == 403                                  # only Jeremy raises
    assert ok(api(base, "GET", "/api/memory/access", "mana", "guest"))["to_raise"] is None

    # Jeremy settles which memory it is, and whose
    mid = ok(api(base, "GET", "/api/memory/pip/recent", "josie", "owner"))["memories"][0]["memory_id"]
    assert api(base, "POST", f"/api/memory/access/{rid}/raise", "josie", "owner",
               json={"person": "nobody-here", "memory": mid}).status_code == 404
    ok(api(base, "POST", f"/api/memory/access/{rid}/raise", "josie", "owner", json={"person": "mben", "memory": mid}))
    done = [i for i in ok(api(base, "GET", "/api/cricket/jeremy", "josie", "owner"))["items"] if i["id"] == item[0]["id"]]
    assert done[0]["status"] == "done"

    # only the person decides; they see the memory they are deciding about
    waiting = ok(api(base, "GET", "/api/memory/access", "mben", "guest"))["to_decide"]
    assert [w["id"] for w in waiting] == [rid] and waiting[0]["content"] == WORDS
    assert ok(api(base, "GET", "/api/memory/access", "mcy", "guest"))["to_decide"] == []
    assert api(base, "POST", f"/api/memory/access/{rid}/decide", "mcy", "guest", json={"allow": True}).status_code == 404
    assert api(base, "POST", f"/api/memory/access/{rid}/decide", "mana", "guest", json={"allow": True}).status_code == 404
    ok(api(base, "POST", f"/api/memory/access/{rid}/decide", "mben", "guest", json={"allow": True}))

    # the asker sees that one memory; nobody else does, and the rest stay closed
    assert ok(api(base, "GET", f"/api/memory/access/{rid}/memory", "mana", "guest"))["memory"]["content"] == WORDS
    assert api(base, "GET", f"/api/memory/access/{rid}/memory", "mcy", "guest").status_code == 404
    assert api(base, "GET", "/api/memory/pip/recent", "mana", "guest").status_code == 403

    with sqlite3.connect(Path(data) / "governance" / "governance.db") as db:
        rows = db.execute("SELECT action, actor_id, target_id, details FROM audit_log WHERE action LIKE 'MEMORY_ACCESS_%'"
                          " ORDER BY log_id").fetchall()
    assert [r[0] for r in rows] == ["MEMORY_ACCESS_ASKED", "MEMORY_ACCESS_RAISED", "MEMORY_ACCESS_ALLOWED",
                                   "MEMORY_ACCESS_READ"]
    assert rows[0][1] == "mana" and rows[2][1] == "mben"
    assert not any("storm" in (r[3] or "") or "quiz" in (r[3] or "") for r in rows)

    page = api(base, "GET", "/static/cricket_line.js", "mana", "guest").text
    for words in ("Memory requests", "Ask Jeremy", "Allow", "Decline", "Open it", "Ask them"):
        assert words in page, words


def test_asking_does_not_tell_anyone_whether_a_memory_exists(host):
    """Memory ids are made from the memory's own words, so anyone could make the id of a sentence they guess. If
    asking for a made-up id were refused and a real one accepted, asking would tell them what a character remembers.
    Both are taken the same way; only Jeremy, who settles which memory it is, finds out (review, 2026-12-13)."""
    import hashlib

    base, port, data = host
    seed(data, "oana")
    ok(api(base, "POST", "/api/memory/store", "josie", "owner", json={"character_id": "pip", "content": WORDS}))
    real = hashlib.sha256(WORDS.encode("utf-8")).hexdigest()[:16]
    guess = hashlib.sha256(b"Pip remembers something that never happened.").hexdigest()[:16]
    answers = []
    for mid in (real, guess):
        r = api(base, "POST", "/api/memory/access", "oana", "guest", json={"character": "pip", "memory": mid})
        answers.append((r.status_code, sorted(r.json()), r.json().get("told")))
    assert answers[0] == answers[1] and answers[0][0] == 200, answers
    # Jeremy still finds out when he settles it: a made-up memory can't be raised
    rid = [m["id"] for m in ok(api(base, "GET", "/api/memory/access", "oana", "guest"))["mine"] if m["memory"] == guess]
    assert api(base, "POST", f"/api/memory/access/{rid[0]}/raise", "josie", "owner",
               json={"person": "oana"}).status_code == 404
