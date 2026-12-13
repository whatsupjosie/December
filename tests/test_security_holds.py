"""Automatic security acting on trouble with the system, and drafting for trouble with people (modules/security_holds.py
and modules/auto_security.py), without a server.

The user, 2026-12-13: "let it act alone on trouble with the system, not on trouble with people, and never let it do
anything that can't be undone." And: "After any of these it logs itself as the one who acted, tells security or Jeremy,
and a person can reverse it with one press."
"""
from __future__ import annotations

import asyncio

from modules import auto_security as A
from modules.security_holds import (ACTOR, COMMANDS, CONTROL, SIGN_IN, SLOW, SLOW_SECONDS, SecurityHolds,
                                    suspicious_file)


class Clock:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def _store(tmp_path, clock=None):
    lines = []
    holds = SecurityHolds(tmp_path / "holds.db", lambda *a: lines.append(a), clock=clock or Clock())
    return holds, lines


def test_a_file_that_runs_when_opened_is_suspicious_and_a_document_is_not():
    assert suspicious_file("song.mp3", b"ID3\x03") == ""
    assert suspicious_file("notes.txt", b"hello") == ""
    assert "runs when opened" in suspicious_file("setup.EXE", b"MZ\x90\x00")
    assert "ends in a document name" in suspicious_file("invoice.pdf.js", b"var a")
    assert "a program, whatever its name says" in suspicious_file("photo.jpg", b"MZ\x90\x00")
    assert "a program" in suspicious_file("clip.mov", b"\x7fELF\x02")


def test_the_log_shows_what_it_acts_on_and_only_trouble_with_the_system():
    now = 5000.0
    entries = []
    entries += [{"action": "SIGN_IN_FAILED", "timestamp": now - i, "address": "10.0.0.9", "target_id": "josie"}
                for i in range(10)]
    entries += [{"action": "CONTROL_REFUSED", "timestamp": now - i, "address": "10.0.0.7", "target_id": "switcher",
                 "actor_id": "someone"} for i in range(5)]
    entries += [{"action": "CONTROL_UNSIGNED", "timestamp": now - 1, "address": a, "target_id": "stage"}
                for a in ("10.1.0.1", "10.1.0.2", "10.1.0.3")]
    entries += [{"action": "CHAT_FLOOD_REFUSED", "timestamp": now - i * 5, "actor_id": "Spammy"} for i in range(3)]
    entries += [{"action": "MUTE", "timestamp": now - i, "actor_id": "mod1", "target_id": f"g{i}"} for i in range(9)]
    found = {(a["kind"], a["key"]): a for a in A.acts(entries, now)}
    assert set(found) == {(SIGN_IN, "10.0.0.9"), (COMMANDS, "10.0.0.7"), (CONTROL, "stage"), (SLOW, "spammy")}
    assert found[(SLOW, "spammy")]["who"] == "Spammy"
    assert found[(CONTROL, "stage")]["count"] == 3
    # one fewer of each: nothing
    fewer = [e for e in entries if not (e["timestamp"] == now - 9 and e["action"] == "SIGN_IN_FAILED")]
    assert (SIGN_IN, "10.0.0.9") not in {(a["kind"], a["key"]) for a in A.acts(fewer, now)}
    # what happened before a person lifted a hold does not count towards putting it back
    lifted = lambda kind, key: now if kind == SIGN_IN else 0.0
    assert (SIGN_IN, "10.0.0.9") not in {(a["kind"], a["key"]) for a in A.acts(entries, now, lifted)}
    assert "one press on the Positions page" in A.act_words(found[(COMMANDS, "10.0.0.7")])


def test_it_holds_tells_and_logs_itself_once_and_a_person_undoes_it_with_one_press(tmp_path):
    clock = Clock()
    holds, lines = _store(tmp_path, clock)
    log = [{"log_id": i + 1, "action": "SIGN_IN_FAILED", "timestamp": clock.t - i, "address": "10.0.0.9",
            "target_id": "josie"} for i in range(10)]
    told = []

    async def tell(finding, words):
        told.append((finding, words))

    async def protected(user):
        return False

    sec = A.AutoSecurity(lambda since, limit=None: list(log), lambda *a: lines.append(a), tell, clock, holds=holds, protected=protected)
    def held(found):
        return [d["kind"] for d in found if "hold" in d]

    did = asyncio.run(sec.look())
    assert held(did) == [SIGN_IN]
    assert holds.sign_in_refusal("10.0.0.9") and not holds.sign_in_refusal("10.0.0.8")
    assert told[-1][0]["acted"] and told[-1][1].startswith("Automatic security is holding sign-ins")
    acted = [l for l in lines if l[0] == "AUTO_SECURITY_ACTED"]
    assert len(acted) == 1 and acted[0][1] == ACTOR and acted[0][2] == "10.0.0.9"
    # a second look does nothing more
    assert held(asyncio.run(sec.look())) == []
    assert len([l for l in lines if l[0] == "AUTO_SECURITY_ACTED"]) == 1
    # one press
    hold = holds.all()[0]
    assert holds.lift(hold["id"], "josie")["new"] and holds.sign_in_refusal("10.0.0.9") == ""
    assert [l for l in lines if l[0] == "AUTO_SECURITY_UNDONE"][0][1:3] == ("josie", "10.0.0.9")
    assert holds.lift(hold["id"], "josie")["new"] is False
    # the old failures do not put it back; new ones do
    clock.t += 1
    assert held(asyncio.run(sec.look())) == []
    log.extend({"log_id": 100 + i, "action": "SIGN_IN_FAILED", "timestamp": clock.t, "address": "10.0.0.9",
                "target_id": "x"} for i in range(10))
    assert held(asyncio.run(sec.look())) == [SIGN_IN]


def test_this_computer_a_trusted_connection_and_protected_accounts_are_never_held(tmp_path):
    clock = Clock()
    holds, lines = _store(tmp_path, clock)
    holds.trust("10.0.0.5", "owner signed in")
    log = [{"action": "SIGN_IN_FAILED", "timestamp": clock.t, "address": a, "target_id": "x"}
           for a in ("127.0.0.1", "10.0.0.5") for _ in range(12)]
    log += [{"action": "CHAT_FLOOD_REFUSED", "timestamp": clock.t, "actor_id": "hosty"} for _ in range(4)]

    async def tell(finding, words):
        pass

    async def protected(user):
        return user == "hosty"

    sec = A.AutoSecurity(lambda since, limit=None: list(log), lambda *a: None, tell, clock, holds=holds, protected=protected)
    assert [d for d in asyncio.run(sec.look()) if "hold" in d] == []
    assert holds.all() == []


def test_what_each_hold_refuses_and_who_it_never_refuses(tmp_path):
    clock = Clock()
    holds, _ = _store(tmp_path, clock)
    holds.hold(COMMANDS, "10.0.0.7", "unknown_commands", "w")
    holds.hold(CONTROL, "switcher", "tampered_control", "w")
    assert "holding commands" in holds.command_refusal("10.0.0.7", "stage", "mod")
    assert holds.command_refusal("10.0.0.7", "stage", "owner") == ""             # never the owner
    assert "locked the switcher" in holds.command_refusal("10.0.0.8", "switcher", "guest")
    assert holds.command_refusal("10.0.0.8", "switcher", "mod") == ""            # staff still use a locked control
    assert holds.command_refusal("10.0.0.8", "stage", "guest") == ""
    holds.hold(SLOW, "Spammy", "chat_flood", "w")
    assert holds.chat_refusal("spammy") == ""                                    # one message goes
    assert "one every" in holds.chat_refusal("Spammy")                           # the next waits
    clock.t += SLOW_SECONDS
    assert holds.chat_refusal("spammy") == ""
    assert holds.chat_refusal("someone_else") == ""


def test_there_is_no_setting_that_lets_it_send_warnings_by_itself(tmp_path):
    # The user: "There's never going to be nobody there because the hosts always there otherwise nobody turns the
    # program on." So no per-room nobody-on-duty choice exists; a person always sends a drafted warning.
    import modules.security_holds as sh
    for gone in ("room_choice", "set_room_choice", "room_choices"):
        assert not hasattr(sh.SecurityHolds, gone)
    for gone in ("ROOM_CHOICES", "ROOM_CHOICE_WORDS", "NOTICE", "WARNINGS"):
        assert not hasattr(sh, gone)
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    main = (root / "main.py").read_text(encoding="utf-8")
    assert "nobody_on_duty_room_rule" not in main and "sent a warning itself" not in main
    routes = (root / "modules" / "security_holds_routes.py").read_text(encoding="utf-8")
    assert '"/rooms"' not in routes

def test_people_trouble_gets_one_draft_per_event_and_nothing_is_done_to_anyone(tmp_path):
    now = 9000.0
    entries = [
        {"log_id": 7, "action": "INVESTIGATION_DECIDED", "timestamp": now - 5, "target_id": "dex",
         "details": "investigation=V-1 incident=I-1 outcome=on_purpose"},
        {"log_id": 8, "action": "INVESTIGATION_DECIDED", "timestamp": now - 5, "target_id": None,
         "details": "investigation=V-2 incident=I-2 outcome=virus"},
        {"log_id": 9, "action": "AUTO_SECURITY_FLAG", "timestamp": now - 5, "target_id": "malm",
         "details": "rule=burst key=malm count=6 window=60"},
        {"log_id": 10, "action": "INVESTIGATION_DECIDED", "timestamp": now - 4000, "target_id": "old",
         "details": "outcome=on_purpose"},
    ]
    got = A.people_anchors(entries, now)
    # only after a person decided it was on purpose; a burst is told, never drafted (it is always staff)
    assert [(g["target"], g["why"]) for g in got] == [("dex", "investigation")]
    holds, lines = _store(tmp_path)
    first = holds.suggest(7, "dex", "why", 1, "You are misbehaving.", "Send the first warning")
    assert first["status"] == "open" and holds.suggest(7, "dex", "why", 1, "x", "y") is None
    assert [l for l in lines if l[0] == "AUTO_SECURITY_DRAFTED"][0][1:3] == (ACTOR, "dex")
    assert holds.decide(first["id"], "sent", "hosty")["changed"] and not holds.decide(first["id"], "sent", "x")["changed"]
    # nothing in the store bans, boots, mutes or reads anything
    assert not [l for l in lines if l[0] in ("BAN", "MUTE", "FREEZE", "SYSTEM_WARNING")]


def test_the_positions_page_shows_holds_with_undo_and_drafts_with_send():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    page = (root / "static" / "positions.html").read_text(encoding="utf-8")
    script = (root / "static" / "positions.js").read_text(encoding="utf-8")
    for wanted in ('id="autoSection"', 'id="autoHolds"', 'id="autoDrafts"'):
        assert wanted in page
    assert 'id="autoRooms"' not in page and "When nobody is on duty" not in page
    assert "/api/security/rooms" not in script
    for wanted in ("'/api/security/holds'", "/api/security/holds/${encodeURIComponent(h.id)}/lift",
                   "/api/security/suggestions/${encodeURIComponent(s.id)}/send",
                   "textContent: 'Undo'", "textContent: 'Send this warning'", "await renderAuto();"):
        assert wanted in script


def test_a_connection_the_owner_once_used_is_not_trusted_for_ever(tmp_path):
    """A café or a hotel shares one connection address among many people. Trusted for ever after one sign-in by the
    owner or a staff account, it would never be held again, whoever guessed passwords from it. Trust now lasts
    TRUST_SECONDS from the last such sign-in (review, 2026-12-13)."""
    from modules.security_holds import TRUST_SECONDS

    clock = Clock()
    holds, _ = _store(tmp_path, clock)
    holds.trust("10.0.0.5", "owner signed in")
    assert holds.trusted("10.0.0.5")
    clock.t += TRUST_SECONDS + 1
    assert not holds.trusted("10.0.0.5")
    holds.trust("10.0.0.5", "owner signed in")                                  # signing in again renews it
    assert holds.trusted("10.0.0.5") and holds.trusted("127.0.0.1")
