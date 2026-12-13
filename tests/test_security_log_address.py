"""Step 3 of the Cricket network (2026-12-13): the security log records the connection address each entry came from,
keeps reporter and subject apart, shows the address only to the owner and to people allowed to read the log, labels
entries from the same address as belonging together, and older entries written before the address existed still check
out. The real server is driven in tests/test_security_log_address_live.py."""
from __future__ import annotations

import json
import sqlite3

from modules import security_log
from modules.cricket_line import CricketLine
from modules.governance import GovernanceEngine
from modules.request_address import current, using


def test_the_address_is_recorded_and_covered_by_the_chain(tmp_path):
    engine = GovernanceEngine(tmp_path)
    engine._audit("TEST", "ana", None, "outside any request")
    with using("203.0.113.7"):
        assert current() == "203.0.113.7"
        engine._audit("REQUEST_SECURITY", "ana", "ben", "request=C-1")
    assert current() == ""
    rows = {e["details"]: e for e in engine.get_audit_log(10)}
    assert rows["outside any request"]["address"] == ""
    entry = rows["request=C-1"]
    assert entry["address"] == "203.0.113.7"
    assert entry["actor_id"] == "ana" and entry["target_id"] == "ben"          # reporter and subject kept apart
    assert engine.verify_audit()["ok"] is True
    conn = sqlite3.connect(engine._db_path)                                    # changing the address shows
    conn.execute("UPDATE audit_log SET address='198.51.100.1' WHERE log_id=?", (entry["log_id"],))
    conn.commit()
    conn.close()
    assert engine.verify_audit() == {"ok": False, "checked": 1, "unchecked": 0, "broken_at": entry["log_id"]}


def test_entries_written_before_the_address_existed_still_check_out(tmp_path):
    engine = GovernanceEngine(tmp_path)
    conn = sqlite3.connect(engine._db_path)
    # an older log: the chain exists, the address column does not, entries chained without it
    conn.execute("ALTER TABLE audit_log DROP COLUMN address")
    before = ""
    for n in range(3):
        at, details = 100.0 + n, f"old {n}"
        chain = GovernanceEngine._chain(before, at, "OLD", "ana", None, details)
        conn.execute("INSERT INTO audit_log (timestamp, action, actor_id, target_id, details, prev_hash, chain)"
                     " VALUES (?,?,?,?,?,?,?)", (at, "OLD", "ana", None, details, "", chain))
        before = chain
    conn.commit()
    conn.close()
    with using("192.0.2.4"):
        engine._audit("NEW", "ana", None, "new")
    assert engine.verify_audit() == {"ok": True, "checked": 4, "unchecked": 0, "broken_at": None}
    assert [e["address"] for e in engine.get_audit_log(10)] == ["192.0.2.4", "", "", ""]


def test_only_the_owner_and_log_readers_see_addresses():
    entries = [{"log_id": 2, "action": "REQUEST_HELP", "actor_id": "vic", "target_id": None, "details": "request=C-2",
                "timestamp": 10.0, "address": "203.0.113.9"},
               {"log_id": 1, "action": "MUTE", "actor_id": "mo", "target_id": "vic", "details": "",
                "timestamp": 0.0, "address": "203.0.113.5"}]
    assert [e.get("address") for e in security_log.visible(entries, "josie", True, True)] == ["203.0.113.9", "203.0.113.5"]
    assert [e.get("address") for e in security_log.visible(entries, "sec", False, True)] == ["203.0.113.9", "203.0.113.5"]
    own = security_log.visible(entries, "vic", False, False)
    assert [e["log_id"] for e in own] == [2] and "address" not in own[0]
    assert entries[0]["address"] == "203.0.113.9"                              # the stored entry is untouched


def test_entries_from_the_same_address_belong_together():
    entry = lambda i, action, actor, target, address, at: {"log_id": i, "action": action, "actor_id": actor,
                                                          "target_id": target, "details": "", "timestamp": at,
                                                          "address": address}
    entries = [entry(4, "MIXER_MUTE", "zed", "ana", "203.0.113.20", 90000),
               entry(3, "MUTE", "yan", "bo", "203.0.113.20", 50000),
               entry(2, "BAN", "josie", "cy", "", 50100),
               entry(1, "LOG_READ", "josie", None, "203.0.113.20", 50000)]
    found = {e["log_id"]: e["why"] for e in security_log.related(entries, 3)}
    assert found == {3: "this one", 4: "same connection", 2: "same time"}     # no address never matches no address
    assert {e["log_id"]: e["why"] for e in security_log.related(entries, 2)} == {2: "this one", 3: "same time"}


def test_a_report_keeps_the_address_it_was_sent_from_even_when_written_later(tmp_path):
    log = []
    from modules import request_address

    def write(*entry):
        log.append(entry + (request_address.current(),))

    line = CricketLine(tmp_path / "line.db", log=write)
    with using("203.0.113.33"):
        report = line.open("p-vic", "vic", "security", "someone keeps shouting")["report"]
    line.flush_log()                                                             # written outside the request
    action, actor, _target, details, address = log[-1]
    assert action == "REQUEST_SECURITY" and actor == "p-vic" and address == "203.0.113.33"
    assert f"request={report['id']}" in details
    assert "someone keeps shouting" not in json.dumps(log)                       # the person's words stay out of the log
