"""Linked copies on two real hosts (two uvicorn main:app servers, sign-in enforced, each with its own temporary data
folder, real HTTP between them), one of them stopped and started again.

The user, 2026-12-04: "multiple owners are hosting multiple sessions, and one person is given authority in all of them
and hopping between them, managing the situation because it's all collectively for the same cause." And: "if one owner
is hosting 3 different sessions, then they need to give that same person security authority in each session".
CRICKET_PLAN item 8: "Across linked copies: several owners, one security person, everyone warned, one press to boot."
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import httpx

from tests.test_cricket_roster_live import ROOT, _free_port
from tests.test_positions_live import seed, warned
from tests.test_two_player_world import api, host_line


def ok(r, status=200):
    assert r.status_code == status, f"{r.status_code} {r.text}"
    return r.json()


class Copy:
    def __init__(self, data):
        from modules import auth as auth_module
        self.data, self.port, self.proc = data, _free_port(), None
        self.env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1",
                        PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")

    @property
    def base(self):
        return f"http://127.0.0.1:{self.port}"

    def start(self):
        self.proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port",
                                      str(self.port)], cwd=str(ROOT), env=self.env, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
        for _ in range(240):
            try:
                if httpx.get(self.base + "/health", timeout=1).status_code < 500:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        raise AssertionError("the server did not start")

    def stop(self):
        if self.proc is None:
            return
        self.proc.terminate()
        try:
            self.proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.proc = None

    def owner(self, method, path, **kw):
        return api(self.base, method, path, "josie", "owner", **kw)

    def log(self):
        return ok(self.owner("GET", "/api/positions/log?limit=500"))["entries"]

    def said(self, words):
        return [m["text"] for m in host_line(self.base) if words in m["text"]]

    def security(self, who):
        session = ok(self.owner("POST", "/api/positions/sessions", json={"name": "Benefit night", "kind": "event",
                                                                            "rooms": []}), 201)["session"]
        return ok(self.owner("POST", f"/api/positions/sessions/{session['id']}/grants",
                             json={"user": who, "position": "security_manager"}), 201)["id"], session["id"]


def test_one_security_person_boots_on_every_linked_copy_with_one_press(tmp_path):
    a, b = Copy(tmp_path / "a"), Copy(tmp_path / "b")
    for c in (a, b):
        c.data.mkdir()
    try:
        a.start()
        b.start()
        seed(a.data, "sam", "trol", "trol3", "trol4", "gus")
        seed(b.data, "sam", "trol", "trol3", "trol4")
        a.security("sam")
        b_grant, b_session = b.security("sam")

        # Who may see and do what
        assert api(a.base, "GET", "/api/linked-copies", "gus", "guest").status_code == 403
        seen = ok(api(a.base, "GET", "/api/linked-copies", "sam", "guest"))
        assert seen == {"links": [], "may_link": False, "may_boot": True}
        assert api(a.base, "POST", "/api/linked-copies/offer", "sam", "guest",
                   json={"name": "Studio B"}).status_code == 403

        # The owners link the two copies with a code that works once
        code = ok(a.owner("POST", "/api/linked-copies/offer", json={"name": "Studio B", "address": a.base}), 201)["code"]
        assert code.startswith("PUBCAST-LINK:")
        made = ok(b.owner("POST", "/api/linked-copies/join", json={"code": code, "name": "Studio A",
                                                                     "address": b.base}), 201)
        assert made["link"]["state"] == "linked" and made["link"]["address"] == a.base
        assert [(l["name"], l["state"], l["address"]) for l in ok(a.owner("GET", "/api/linked-copies"))["links"]] \
            == [("Studio B", "linked", b.base)]
        again = b.owner("POST", "/api/linked-copies/join", json={"code": code, "name": "Studio A", "address": b.base})
        assert again.status_code == 409
        assert a.said("now linked to Studio B") and b.said("now linked to Studio A")
        assert not any(code[13:] in str(e) for e in a.log() + b.log())                   # the code is never logged
        assert ok(api(a.base, "GET", "/api/linked-copies", "sam", "guest"))["links"] == [
            {"id": made["link"]["id"], "name": "Studio B", "state": "linked"}]           # no address, no code for sam

        # Someone without the link's secret is turned away
        forged = httpx.post(b.base + "/api/linked-copies/remote/boot", timeout=10,
                            json={"by": "sam", "target": "trol", "reason": ""},
                            headers={"X-Pubcast-Link": made["link"]["id"], "X-Pubcast-Time": str(int(time.time())),
                                     "X-Pubcast-Nonce": "abcdefgh12345678", "X-Pubcast-Sign": "0" * 64})
        assert forged.status_code == 403
        assert any(e["action"] == "LINK_CALL_REFUSED" for e in b.log())

        # The warnings come first, here as for any boot. Then one press boots here and on the linked copy.
        boot = lambda who, role, target: api(a.base, "POST", "/api/linked-copies/boot", who, role,
                                             json={"user_id": target, "reason": "spamming the stage"})
        early = boot("sam", "guest", "trol")
        assert early.status_code == 409 and "both system warnings" in early.json()["detail"]
        assert api(a.base, "POST", "/api/linked-copies/boot", "gus", "guest",
                   json={"user_id": "trol"}).status_code == 403
        warned(a.base, a.data, "trol")
        done = ok(boot("sam", "guest", "trol"))
        assert done == {"ok": True, "here": "booted", "copies": [{"name": "Studio B", "result": "booted"}]}
        for c in (a, b):
            bans = [e for e in c.log() if e["action"] == "BAN" and e["target_id"] == "trol"]
            assert len(bans) == 1 and bans[0]["actor_id"] == "sam", c.base
        assert a.said("sam booted trol here and asked every linked copy to boot them too (1 of 1 did)")
        assert b.said("sam, from Studio A, booted trol from every linked copy, this one included.")

        # Each copy's own host lets them back in, there only.
        ok(b.owner("POST", "/api/governance/unban", json={"user_id": "trol"}))
        assert [e for e in b.log() if e["action"] == "UNBAN" and e["target_id"] == "trol"]
        assert not [e for e in a.log() if e["action"] == "UNBAN" and e["target_id"] == "trol"]

        # The link survives a restart of the copy at the other end.
        b.stop()
        b.start()
        warned(a.base, a.data, "trol3")
        assert ok(boot("sam", "guest", "trol3"))["copies"] == [{"name": "Studio B", "result": "booted"}]

        # Without a position there, the boot stops at that copy, even for the owner of the other copy.
        warned(a.base, a.data, "trol4")
        owner_press = ok(a.owner("POST", "/api/linked-copies/boot", json={"user_id": "trol4"}))
        assert owner_press["copies"] == [{"name": "Studio B",
                                          "result": "refused: josie hasn't been given the power to boot on this copy."}]
        ok(b.owner("POST", f"/api/positions/grants/{b_grant}/revoke"))
        refused = ok(boot("sam", "guest", "trol4"))
        assert refused["copies"] == [{"name": "Studio B",
                                      "result": "refused: sam hasn't been given the power to boot on this copy."}]
        assert not [e for e in b.log() if e["action"] == "BAN" and e["target_id"] == "trol4"]
        assert [e for e in b.log() if e["action"] == "LINKED_BOOT_REFUSED" and e["target_id"] == "trol4"]

        # Either owner ends the link, and the other copy is told.
        assert ok(b.owner("DELETE", f"/api/linked-copies/{made['link']['id']}")) == {"ok": True, "told": True}
        assert ok(a.owner("GET", "/api/linked-copies"))["links"] == []
        assert a.said("Studio B ended its link with this copy.")
        ok(api(a.base, "POST", "/api/governance/unban", "josie", "owner", json={"user_id": "trol"}))
        warned(a.base, a.data, "trol")
        assert ok(boot("sam", "guest", "trol"))["copies"] == []
    finally:
        a.stop()
        b.stop()


def test_the_positions_page_has_the_linked_copies_section():
    page = (ROOT / "static" / "positions.html").read_text(encoding="utf-8")
    script = (ROOT / "static" / "positions.js").read_text(encoding="utf-8")
    for needle in ('id="linkSection"', 'id="linkOffer"', 'id="linkJoin"', 'id="linkBoot"',
                   "Boot here and on every linked copy"):
        assert needle in page
    for needle in ("/api/linked-copies", "/api/linked-copies/boot", "renderLinks"):
        assert needle in script
