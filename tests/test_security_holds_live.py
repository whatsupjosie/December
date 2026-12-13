"""Automatic security acting as the user decided, on the real host (uvicorn main:app, sign-in enforced, temporary data
folder, real HTTP from more than one connection), stopped and started again.

The user, 2026-12-13: "let it act alone on trouble with the system, not on trouble with people, and never let it do
anything that can't be undone." What it may do by itself: "Block a hack, a flood of sign-in attempts, or an unknown
source sending commands to mics, cameras or controls. Lock a control someone is tampering with until a person unlocks
it. Quarantine a suspicious file. Slow down a spam flood. After any of these it logs itself as the one who acted, tells
security or Jeremy, and a person can reverse it with one press." And: "Trouble with people stays with a person ...
Automatic security notices it, logs it, pulls up the related events and suggests the next step on your discipline
ladder. The host decides." For when nobody is on duty: "The owner chooses for each room ... Option one would be the
default."

Other connections are made from 127.0.0.2 to 127.0.0.5 (still this machine, but not the address 127.0.0.1 that
automatic security never holds).
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import time

import httpx

from tests.test_cricket_roster_live import ROOT, _free_port
from tests.test_positions_live import seed, seed_owner
from tests.test_two_player_world import api, host_line, tok


def _from(address):
    return httpx.Client(transport=httpx.HTTPTransport(local_address=address), timeout=15)


def _wait_for(check, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        found = check()
        if found:
            return found
        time.sleep(0.5)
    return check()


def _holds(base, who="josie", role="owner"):
    r = api(base, "GET", "/api/security/holds", who, role)
    assert r.status_code == 200, r.text
    return r.json()["holds"]


def _active(base, kind):
    return [h for h in _holds(base) if h["kind"] == kind and h["active"]]


def _log_rows(data, where):
    db = sqlite3.connect(data / "governance" / "governance.db")
    try:
        return db.execute("SELECT action, actor_id, target_id, details, address FROM audit_log WHERE " + where +
                          " ORDER BY timestamp").fetchall()
    finally:
        db.close()


class Server:
    def __init__(self, data):
        from modules import auth as auth_module
        self.env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1",
                        PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")

    def start(self):
        self.port = _free_port()
        self.proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0",
                                      "--port", str(self.port)], cwd=str(ROOT), env=self.env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.base = f"http://127.0.0.1:{self.port}"
        for _ in range(240):
            try:
                if httpx.get(self.base + "/health", timeout=1).status_code < 500:
                    return self.base
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        self.stop()
        raise AssertionError("the server did not start")

    def stop(self):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def test_system_trouble_is_held_at_once_and_undone_with_one_press(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    server = Server(data)
    base = server.start()
    try:
        seed(data, "gus", "dot", "spam1")
        login = {"username": "gus", "password": "gus-Password-123!"}

        # A flood of failed sign-ins from one connection: sign-ins from it are held, even with the right password.
        with _from("127.0.0.2") as other:
            for i in range(10):
                r = other.post(base + "/api/auth/login", json={"username": "gus", "password": f"wrong-{i}-Pass!"})
                assert r.status_code == 401, r.text
            held = _wait_for(lambda: _active(base, "sign_in"))
            assert len(held) == 1 and held[0]["key"] == "127.0.0.2" and held[0]["rule"] == "guessing_address"
            r = other.post(base + "/api/auth/login", json=login)
            assert r.status_code == 423 and "holding sign-ins" in r.json()["detail"], r.text
        # this computer itself is never held
        assert httpx.post(base + "/api/auth/login", json=login, timeout=15).status_code == 200
        said = _wait_for(lambda: [m for m in host_line(base) if m["text"].startswith("Automatic security is holding sign-ins")])
        assert said[-1]["text"].endswith("A person can undo it with one press on the Positions page. "
                                         "Nobody is on security duty, so it is with Jeremy.")
        assert [i for i in api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]
                if i["subject"].startswith("automatic security: guessing_address")]

        # An unknown source sending commands to the controls: commands from that connection are held. Not the owner.
        with _from("127.0.0.3") as other:
            for _ in range(5):
                r = other.post(base + "/api/switcher/cut", headers={"Authorization": "Bearer " + tok("dot", "guest")})
                assert r.status_code == 403, r.text
                time.sleep(1.05)                    # the guard writes one line a second for a connection and control
            assert _wait_for(lambda: [h for h in _active(base, "commands") if h["key"] == "127.0.0.3"])
            r = other.post(base + "/api/switcher/cut", headers={"Authorization": "Bearer " + tok("mo", "mod")})
            assert r.status_code == 423 and "holding commands" in r.json()["detail"]
            r = other.post(base + "/api/switcher/cut", headers={"Authorization": "Bearer " + tok("josie", "owner")})
            assert r.status_code != 423

        # Several connections trying one control: it is locked for everyone but staff and the owner.
        for address in ("127.0.0.4", "127.0.0.5", "127.0.0.6"):
            with _from(address) as other:
                assert other.post(base + "/api/stage/screen/focus",
                                  headers={"Authorization": "Bearer " + tok("dot", "guest")}).status_code == 403
        locked = _wait_for(lambda: [h for h in _active(base, "control") if h["key"] == "stage"])
        assert locked and "locked the stage" in locked[0]["words"]
        r = api(base, "POST", "/api/stage/screen/focus", "dot", "guest")
        assert r.status_code == 423 and "locked the stage" in r.json()["detail"]
        assert api(base, "POST", "/api/stage/screen/focus", "mo", "mod").status_code != 423

        # A suspicious upload is quarantined, not put in imports.
        files = {"file": ("photos.zip.exe", b"MZ\x90\x00 not a real program", "application/octet-stream")}
        r = httpx.post(base + "/api/upload", files=files, headers={"Authorization": "Bearer " + tok("mo", "mod")},
                       timeout=15)
        assert r.status_code == 200 and r.json().get("quarantined") is True, r.text
        name = r.json()["filename"]
        assert (data / "quarantine" / name).is_file() and not (data / "imports" / name).exists()
        files = {"file": ("notes.txt", b"just notes", "text/plain")}
        r = httpx.post(base + "/api/upload", files=files, headers={"Authorization": "Bearer " + tok("mo", "mod")},
                       timeout=15)
        assert r.status_code == 200 and "quarantined" not in r.json()

        # A spam flood: the account's chat is slowed.
        def say(text):
            return api(base, "POST", "/api/chat/rooms/world/send", "spam1", "guest", json={"text": text})
        sent = [say(f"buy now {i}").status_code for i in range(30)]
        assert set(sent) == {200}, sent
        end = time.time() + 13
        while time.time() < end:
            assert say("buy now again").status_code == 429
            time.sleep(1)
        slow = _wait_for(lambda: [h for h in _active(base, "slow") if h["key"] == "spam1"])
        assert slow and "slowed spam1's chat" in slow[0]["words"]

        # Who sees it and who may undo it.
        assert api(base, "GET", "/api/security/holds", "dot", "guest").status_code == 403
        sign_in = _active(base, "sign_in")[0]
        assert api(base, "POST", f"/api/security/holds/{sign_in['id']}/lift", "dot", "guest").status_code == 403
        acted = _log_rows(data, "action = 'AUTO_SECURITY_ACTED'")
        assert {r[1] for r in acted} == {"system_security"} and len(acted) == 5
    finally:
        server.stop()

    # Holds are kept through a restart until a person lifts them, then each goes with one press.
    base = server.start()
    try:
        with _from("127.0.0.2") as other:
            assert other.post(base + "/api/auth/login", json=login).status_code == 423
            r = api(base, "POST", f"/api/security/holds/{sign_in['id']}/lift", "josie", "owner")
            assert r.status_code == 200 and r.json()["hold"]["lifted_by"] == "josie"
            assert other.post(base + "/api/auth/login", json=login).status_code == 200
        quarantined = [h for h in _active(base, "quarantine")][0]
        assert api(base, "POST", f"/api/security/holds/{quarantined['id']}/lift", "mo", "mod").status_code == 200
        assert (data / "imports" / name).is_file() and not (data / "quarantine" / name).exists()
        stage = [h for h in _active(base, "control")][0]
        assert api(base, "POST", f"/api/security/holds/{stage['id']}/lift", "josie", "owner").status_code == 200
        assert api(base, "POST", "/api/stage/screen/focus", "dot", "guest").status_code == 403    # back to as before
        undone = _log_rows(data, "action = 'AUTO_SECURITY_UNDONE'")
        assert [(r[1], r[2]) for r in undone] == [("josie", "127.0.0.2"), ("mo", name.casefold()), ("josie", "stage")]
        said = [m["text"] for m in host_line(base)]
        assert any(t.startswith("josie undid what automatic security did: sign-ins held") for t in said)
        # nothing it did was a ban, a boot, a mute or a freeze
        assert not _log_rows(data, "actor_id = 'system_security' AND action IN ('BAN','MUTE','FREEZE','KICK')")
    finally:
        server.stop()


def test_people_trouble_is_drafted_for_the_host_and_never_sent_by_itself(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    server = Server(data)
    base = server.start()
    try:
        seed(data, "ana", "ben", "cy", "dex", "eve", "hosty")
        seed_owner(data)
        for guest in ("ana", "ben", "cy", "dex", "eve"):
            assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                       json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200

        def investigation(text, account):
            for who in ("ana", "ben", "cy"):
                r = api(base, "POST", "/api/cricket/reports", who, "guest", json={"kind": "help", "text": text})
                assert r.status_code == 200, r.text
            items = _wait_for(lambda: [i for i in api(base, "GET", "/api/cricket/investigations", "josie", "owner")
                                       .json()["items"] if i["status"] == "open"])
            assert len(items) == 1, items
            r = api(base, "POST", f"/api/cricket/investigations/{items[0]['id']}/decide", "josie", "owner",
                    json={"outcome": "on_purpose", "account": account})
            assert r.status_code == 200, r.text
            time.sleep(3.1)                       # one new report per person every three seconds

        def drafts(who="josie", role="owner"):
            r = api(base, "GET", "/api/security/suggestions", who, role)
            assert r.status_code == 200, r.text
            return r.json()["suggestions"]

        # A draft waits for the host; nothing is sent.
        investigation("someone keeps muting my mic", "dex")
        found = _wait_for(lambda: [s for s in drafts() if s["target"] == "dex"])
        d = found[0]
        assert d["status"] == "open" and d["level"] == 1 and d["text"] == "You are misbehaving."
        assert d["step"] == "Send the first warning" and "decided it was on purpose" in d["why"]
        assert any(e["action"] == "INVESTIGATION_DECIDED" for e in d["related"])
        assert not _log_rows(data, "action = 'SYSTEM_WARNING'")
        assert any("drafted a next step" in m["text"] for m in host_line(base))
        # a guest sees none of it; the host sends it with one press, and the author is automatic security
        assert api(base, "GET", "/api/security/suggestions", "dex", "guest").status_code == 403
        assert api(base, "POST", f"/api/security/suggestions/{d['id']}/send", "dex", "guest").status_code == 403
        r = api(base, "POST", f"/api/security/suggestions/{d['id']}/send", "hosty", "mod")
        assert r.status_code == 200 and r.json()["level"] == 1, r.text
        assert api(base, "POST", f"/api/security/suggestions/{d['id']}/send", "hosty", "mod").status_code == 409
        assert [r[1:3] for r in _log_rows(data, "action = 'SYSTEM_WARNING'")] == [("system_security", "dex")]
        sent = _log_rows(data, "action = 'AUTO_SECURITY_WARNING_SENT'")
        assert sent[0][1] == "system_security" and "pressed_by=hosty" in sent[0][3]

        # Never against the owner: an investigation decided on the owner's account gets no draft.
        investigation("the jukebox keeps skipping songs", "josie")
        time.sleep(7)
        assert not [s for s in drafts() if s["target"] == "josie"]

        # The host is always there (the user: "There's never going to be nobody there because the hosts always
        # there otherwise nobody turns the program on"), so there is no nobody-on-duty setting and automatic
        # security never sends a warning by itself: with no host position held, the draft still waits for a person.
        assert api(base, "GET", "/api/security/rooms", "josie", "owner").status_code == 404
        assert api(base, "POST", "/api/security/rooms", "josie", "owner",
                   json={"room": "_place", "choice": "warnings"}).status_code in (404, 405)
        investigation("the door sign keeps changing by itself", "eve")
        eve = _wait_for(lambda: [s for s in drafts() if s["target"] == "eve"])
        time.sleep(7)
        assert [s["status"] for s in drafts() if s["target"] == "eve"] == ["open"]
        assert not _log_rows(data, "action = 'AUTO_SECURITY_WARNING_SENT' AND target_id = 'eve'")
        assert not _log_rows(data, "action = 'SYSTEM_WARNING' AND target_id = 'eve'")
        assert not any("sent a warning itself" in m["text"] for m in host_line(base))
        r = api(base, "POST", f"/api/security/suggestions/{eve[0]['id']}/send", "josie", "owner")
        assert r.status_code == 200 and r.json()["level"] == 1, r.text
        sent = _log_rows(data, "action = 'AUTO_SECURITY_WARNING_SENT' AND target_id = 'eve'")
        assert sent and sent[0][1] == "system_security" and "pressed_by=josie" in sent[0][3]
        # nothing it did was a ban, a boot, a mute or a freeze
        assert not _log_rows(data, "actor_id = 'system_security' AND action IN ('BAN','MUTE','FREEZE','KICK')")
    finally:
        server.stop()
