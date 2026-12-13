"""The investigation that starts when three different people report the same problem.

The user, 2026-12-04 (handoffs/CRICKET_PLAN_2026-12-04.md): "that's a great question to elevate to security. And if
security, and if not security, Jeremy Cricket. And if security or Jeremy Cricket has gotten 3 other reports, just like
of, you know, someone also screwing with their mics, you know, then they start looking into it, just like, is this a
system error? Is this a hack job? Is this a virus? And they start going through that checklist. And eventually, if they
say, okay, this originated from a command that came from this IP address who is hosting this individual, well, now it's
linked to an account number. And then it has to be determined, is this something that they did intentionally? Or is
this something, a virus that they caught and are spreading unknowingly?"

What this file does:

* ``Investigations.consider`` opens one investigation for an incident (reports Jeremy Cricket linked as the same
  problem, modules/cricket_line.py) once ``INVESTIGATE_AT`` different people have sent one. More people joining later
  are added to it. It goes to security; with no one from security on duty it also goes into Jeremy's intake.
* ``trace`` reads the security log for commands that reached those people around that time, and groups them by the
  account and connection address they came from. ``accounts_at`` lists the accounts seen at one address: that is the
  link from an address to an account. The words are always "came from this account", never "did it".
* The checklist (her three questions) and the decision are marked by security or the owner. Each mark is a line in the
  security log, with no one's words in it.

Claude's readings, the user's to change: three *different* people start it (one person sending three reports does
not); the trace looks from half an hour before the first report until now.
"""
from __future__ import annotations

import json
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional

INVESTIGATE_AT = 3                      # different people reporting the same problem
LOOK_BACK = 30 * 60.0                   # the trace starts this long before the first report
OPEN, DECIDED = "open", "decided"
CHECKS = {                               # her checklist, in her order and her words
    "system_error": "Is this a system error?",
    "hack": "Is this a hack job?",
    "virus": "Is this a virus?",
}
ANSWERS = ("yes", "no", "")              # "" = not checked yet
OUTCOMES = {
    "system_error": "A system error",
    "hack": "A hack",
    "on_purpose": "Done on purpose from this account",
    "virus": "A virus this account caught and spread without knowing",
    "not_found": "Not found",
}
NEEDS_ACCOUNT = ("on_purpose", "virus")  # "now it's linked to an account number"
# security-log lines that are paperwork, not commands that act on someone
_PAPERWORK = ("REQUEST", "CASE_", "LOG_READ", "JEREMY_", "INVESTIGATION", "MEMORY_ACCESS", "ACTOR_DIFFERS",
              "ENTRY_REQUEST", "CONSENT", "SIGN_IN_FAILED", "AUTO_SECURITY", "LINK")
_ACCOUNT = re.compile(r"[A-Za-z0-9._@-]{1,80}")

Log = Callable[[str, str, Optional[str], str], Any]


class InvestigationError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def _same(a: Any, b: Any) -> bool:
    return bool(a) and bool(b) and str(a).casefold() == str(b).casefold()


def is_command(entry: Dict[str, Any]) -> bool:
    action = str(entry.get("action") or "")
    return bool(action) and not action.startswith(_PAPERWORK) and bool(entry.get("target_id")) \
        and not _same(entry.get("actor_id"), entry.get("target_id"))


def trace(entries: Iterable[Dict[str, Any]], people: Iterable[str], since: float) -> List[Dict[str, Any]]:
    """Commands in the security log that reached any of ``people`` since ``since``, grouped by the account and the
    connection address they came from. The account that reached the most of them comes first."""
    wanted = {str(p).casefold() for p in people}
    groups: Dict[tuple, Dict[str, Any]] = {}
    for entry in entries:
        if float(entry.get("timestamp") or 0) < since or not is_command(entry):
            continue
        if str(entry["target_id"]).casefold() not in wanted:
            continue
        key = (str(entry.get("actor_id") or "").casefold(), str(entry.get("address") or ""))
        group = groups.setdefault(key, {"account": entry.get("actor_id") or "", "address": entry.get("address") or "",
                                        "people": set(), "actions": set(), "count": 0,
                                        "first": entry["timestamp"], "last": entry["timestamp"]})
        group["people"].add(str(entry["target_id"]))
        group["actions"].add(str(entry["action"]))
        group["count"] += 1
        group["first"] = min(group["first"], entry["timestamp"])
        group["last"] = max(group["last"], entry["timestamp"])
    out = [dict(g, people=sorted(g["people"], key=str.casefold), actions=sorted(g["actions"]))
           for g in groups.values()]
    out.sort(key=lambda g: (-len(g["people"]), -g["count"], g["first"]))
    return out


def accounts_at(entries: Iterable[Dict[str, Any]], address: str) -> List[str]:
    """Every account the security log has seen at one connection address."""
    if not address:
        return []
    seen: Dict[str, str] = {}
    for entry in entries:
        if entry.get("address") == address and entry.get("actor_id"):
            seen.setdefault(str(entry["actor_id"]).casefold(), str(entry["actor_id"]))
    return sorted(seen.values(), key=str.casefold)


def reading(found: List[Dict[str, Any]], people: List[str]) -> str:
    """One plain line on what the trace shows. A starting point for the checklist, never a verdict."""
    if not found:
        return "No command in the security log reached these people in this time. That points to a system error, " \
               "but check."
    top = found[0]
    where = f" from address {top['address']}" if top["address"] else ""
    if len(top["people"]) == len(people) and len(people) > 1:
        return f"Commands that reached all {len(people)} of them came from account {top['account']}{where}."
    return f"Commands that reached {len(top['people'])} of the {len(people)} came from account {top['account']}{where}."


class Investigations:
    def __init__(self, db_path: Path, log: Optional[Log] = None, clock: Callable[[], float] = time.time) -> None:
        self.path, self.log, self.clock = Path(db_path), log, clock
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS investigations (
                    id TEXT PRIMARY KEY, incident TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, room TEXT NOT NULL,
                    opened REAL NOT NULL, first_report REAL NOT NULL, people TEXT NOT NULL, status TEXT NOT NULL,
                    checks TEXT NOT NULL, outcome TEXT NOT NULL DEFAULT '', account TEXT NOT NULL DEFAULT '',
                    decided_by TEXT NOT NULL DEFAULT '', decided_at REAL)""")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            db = sqlite3.connect(self.path, timeout=10.0)
            db.row_factory = sqlite3.Row
            try:
                with db:
                    yield db
            finally:
                db.close()

    def _note(self, action: str, actor: str, target: Optional[str], details: str) -> None:
        if self.log is not None:
            self.log(action, actor, target, details)

    @staticmethod
    def _view(row: sqlite3.Row) -> Dict[str, Any]:
        return {"id": row["id"], "incident": row["incident"], "kind": row["kind"], "room": row["room"],
                "opened": row["opened"], "first_report": row["first_report"], "people": json.loads(row["people"]),
                "status": row["status"], "checks": json.loads(row["checks"]), "outcome": row["outcome"],
                "outcome_words": OUTCOMES.get(row["outcome"], ""), "account": row["account"],
                "decided_by": row["decided_by"], "decided_at": row["decided_at"]}

    def _row(self, db: sqlite3.Connection, investigation_id: str) -> sqlite3.Row:
        row = db.execute("SELECT * FROM investigations WHERE id = ?", (str(investigation_id),)).fetchone()
        if row is None:
            raise InvestigationError(404, "There is no such investigation.")
        return row

    def consider(self, incident: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """``incident`` is CricketLine.incident_people. Returns {"investigation", "new"} once enough different people
        have reported it, else None."""
        if not incident or not incident.get("incident"):
            return None
        people = list(dict.fromkeys(incident["people"]))
        if len({p.casefold() for p in people}) < INVESTIGATE_AT:
            return None
        with self._db() as db:
            row = db.execute("SELECT * FROM investigations WHERE incident = ?", (incident["incident"],)).fetchone()
            if row is not None:
                known = json.loads(row["people"])
                added = [p for p in people if p.casefold() not in {k.casefold() for k in known}]
                if added:
                    db.execute("UPDATE investigations SET people = ? WHERE id = ?", (json.dumps(known + added), row["id"]))
                    self._note("INVESTIGATION_JOINED", "jeremy_cricket", None,
                               f"investigation={row['id']} incident={row['incident']} people={len(known) + len(added)}")
                return {"investigation": self._view(self._row(db, row["id"])), "new": False}
            investigation_id = "V-" + secrets.token_hex(5)
            db.execute("INSERT INTO investigations (id, incident, kind, room, opened, first_report, people, status, checks)"
                       " VALUES (?,?,?,?,?,?,?,?,?)",
                       (investigation_id, incident["incident"], incident.get("kind") or "", incident.get("room") or "",
                        self.clock(), float(incident.get("first") or self.clock()), json.dumps(people), OPEN,
                        json.dumps({k: "" for k in CHECKS})))
            self._note("INVESTIGATION_OPENED", "jeremy_cricket", None,
                       f"investigation={investigation_id} incident={incident['incident']} people={len(people)}")
            return {"investigation": self._view(self._row(db, investigation_id)), "new": True}

    def get(self, investigation_id: str) -> Dict[str, Any]:
        with self._db() as db:
            return self._view(self._row(db, investigation_id))

    def all(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM investigations WHERE status = ? ORDER BY opened", (OPEN,)).fetchall()
            rows += db.execute("SELECT * FROM investigations WHERE status != ? ORDER BY decided_at DESC LIMIT ?",
                               (OPEN, limit)).fetchall()
            return [self._view(r) for r in rows]

    def check(self, investigation_id: str, by: str, item: Any, answer: Any) -> Dict[str, Any]:
        if item not in CHECKS:
            raise InvestigationError(400, "Choose system error, hack or virus.")
        if answer not in ANSWERS:
            raise InvestigationError(400, "Answer yes, no, or leave it unchecked.")
        with self._db() as db:
            row = self._row(db, investigation_id)
            if row["status"] != OPEN:
                raise InvestigationError(409, "That investigation is already decided.")
            checks = json.loads(row["checks"])
            checks[item] = answer
            db.execute("UPDATE investigations SET checks = ? WHERE id = ?", (json.dumps(checks), row["id"]))
            self._note("INVESTIGATION_CHECK", by, None,
                       f"investigation={row['id']} incident={row['incident']} {item}={answer or 'unchecked'}")
            return self._view(self._row(db, row["id"]))

    def decide(self, investigation_id: str, by: str, outcome: Any, account: Any = "") -> Dict[str, Any]:
        if outcome not in OUTCOMES:
            raise InvestigationError(400, "Choose what it was.")
        account = account.strip() if isinstance(account, str) else ""
        if outcome in NEEDS_ACCOUNT and not _ACCOUNT.fullmatch(account):
            raise InvestigationError(400, "Name the account the commands came from.")
        if outcome not in NEEDS_ACCOUNT:
            account = ""
        with self._db() as db:
            row = self._row(db, investigation_id)
            if row["status"] != OPEN:
                raise InvestigationError(409, "That investigation is already decided.")
            db.execute("UPDATE investigations SET status = ?, outcome = ?, account = ?, decided_by = ?, decided_at = ?"
                       " WHERE id = ?", (DECIDED, outcome, account, by, self.clock(), row["id"]))
            self._note("INVESTIGATION_DECIDED", by, account or None,
                       f"investigation={row['id']} incident={row['incident']} outcome={outcome}")
            return self._view(self._row(db, row["id"]))


__all__ = ["Investigations", "InvestigationError", "trace", "accounts_at", "reading", "is_command", "INVESTIGATE_AT",
           "LOOK_BACK", "CHECKS", "OUTCOMES", "NEEDS_ACCOUNT", "OPEN", "DECIDED"]
