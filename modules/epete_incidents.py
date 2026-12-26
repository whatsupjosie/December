"""E-Pete's durable observations of one continuous severe runtime episode.

This is the runtime producer's state, not Jeremy's interpretation or outcome
memory. CRITICAL and EMERGENCY belong to the same episode until an actual
nonsevere health sample closes it. A process restart is not a recovery.

The ledger also keeps immutable source reports and their delivery receipts.
It supplies identity, never a successful repair, permission, or root cause.
"""
from __future__ import annotations

import math
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator


SOURCE = "e_pete.twin_engine_health"
SEVERE = frozenset({"critical", "emergency"})
HEALTH_VALUES = SEVERE | {"perfect", "excellent", "good", "degraded"}


class HealthIncidents:
    """The sole durable owner of E-Pete health episodes in this data directory.

    SQLite serializes episode transitions, including two callers starting at
    once. Each operation closes its connection; shutdown never closes an open
    incident. Storage errors propagate to E-Pete, which reports unqualified
    observations instead of inventing a replacement identity in memory.
    """

    def __init__(self, path: Path, prior_reports: Callable[[], bool] | None = None):
        self.path = Path(path)
        self._prior_reports = prior_reports
        self._lock = threading.RLock()
        self._known_file = False

    def _may_initialize(self) -> None:
        if self._prior_reports is None:
            return
        known = self._prior_reports()
        if type(known) is not bool:
            raise OSError("Jeremy's existing source receipts cannot be checked yet.")
        if known:
            raise OSError("E-Pete source receipts exist but its incident ledger is missing; restore that ledger.")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            if self._known_file and not self.path.is_file():
                raise OSError("The E-Pete incident ledger disappeared; its identity must be restored.")
            if not self.path.exists():
                self._may_initialize()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            db = sqlite3.connect(self.path, timeout=0.25)
            db.row_factory = sqlite3.Row
            try:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("PRAGMA synchronous=FULL")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    version = db.execute("PRAGMA user_version").fetchone()[0]
                    if version == 0:
                        self._may_initialize()
                        # Never mistake an unrelated/partial database for a new
                        # ledger and silently replace its producer identity.
                        tables = db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                        if tables:
                            raise ValueError("The E-Pete incident ledger has an unrecognized schema.")
                        db.execute("CREATE TABLE producer (id TEXT PRIMARY KEY)")
                        db.execute("INSERT INTO producer VALUES (?)", (secrets.token_hex(16),))
                        db.execute("""CREATE TABLE occurrences (
                            id INTEGER PRIMARY KEY, ref TEXT NOT NULL UNIQUE,
                            opened_at REAL NOT NULL, closed_at REAL,
                            health TEXT NOT NULL, transition INTEGER NOT NULL,
                            changed_at REAL NOT NULL)""")
                        db.execute("CREATE UNIQUE INDEX one_open_occurrence ON occurrences((1)) WHERE closed_at IS NULL")
                        db.execute("""CREATE TABLE reports (
                            id INTEGER PRIMARY KEY, ref TEXT NOT NULL UNIQUE,
                            occurrence TEXT NOT NULL REFERENCES occurrences(ref),
                            event TEXT NOT NULL, subject TEXT NOT NULL,
                            urgency TEXT NOT NULL, summary TEXT NOT NULL,
                            recorded_at REAL NOT NULL, delivered_at REAL,
                            UNIQUE(occurrence,event))""")
                        db.execute("CREATE INDEX pending_reports ON reports(delivered_at,id)")
                        db.execute("PRAGMA user_version=1")
                    elif version != 1:
                        raise ValueError("The E-Pete incident ledger version is not supported.")
                    producers = db.execute("SELECT id FROM producer").fetchall()
                    if len(producers) != 1 or len(producers[0][0]) != 32:
                        raise ValueError("The E-Pete producer identity is missing or invalid.")
                    yield db
                self._known_file = True
            finally:
                db.close()

    @staticmethod
    def _time(value: float) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("An observation needs a finite nonnegative timestamp.")
        return float(value)

    def observe(self, health: str, observed_at: float) -> dict:
        """Persist a measured health transition and return its current binding.

        Call only after metrics were collected successfully. Missing metrics,
        constructor defaults, shutdown and retry counters are not observations.
        Times describe when this producer observed a state, not when a physical
        fault began. A backwards wall clock cannot manufacture a new episode.
        """
        if health not in HEALTH_VALUES:
            raise ValueError("An occurrence needs a recognized health observation.")
        now = self._time(observed_at)
        with self._db() as db:
            current = db.execute("SELECT * FROM occurrences WHERE closed_at IS NULL").fetchone()
            if health in SEVERE:
                if current is None:
                    producer = db.execute("SELECT id FROM producer").fetchone()[0]
                    number = db.execute("SELECT COALESCE(MAX(id),0)+1 FROM occurrences").fetchone()[0]
                    ref = f"{producer}:episode:{number}"
                    db.execute("INSERT INTO occurrences VALUES(?,?,?,NULL,?,1,?)", (number, ref, now, health, now))
                else:
                    ref = current["ref"]
                    if health != current["health"]:
                        db.execute("UPDATE occurrences SET health=?,transition=transition+1,changed_at=? WHERE ref=?",
                                   (health, max(now, current["changed_at"]), ref))
                current = db.execute("SELECT * FROM occurrences WHERE ref=?", (ref,)).fetchone()
                return {"status": "open", "incident_source": SOURCE, "incident_ref": ref,
                        "transition": current["transition"], "opened_at": current["opened_at"], "health": health}
            if current is not None:
                when = max(now, current["changed_at"])
                db.execute("UPDATE occurrences SET closed_at=?,changed_at=?,health=?,transition=transition+1 WHERE ref=?",
                           (when, when, health, current["ref"]))
            return {"status": "clear", "incident_source": "", "incident_ref": "", "health": health}

    def report(self, occurrence: dict, event: str, subject: str, urgency: str, summary: str, recorded_at: float) -> dict:
        """Keep one immutable source report for a specific observed transition.

        Replaying that event, including after restart, returns the saved words
        and report ID. A different transition has a different report ID, while
        retaining the same incident until measured recovery.
        """
        now = self._time(recorded_at)
        if occurrence.get("incident_source") != SOURCE or not occurrence.get("incident_ref"):
            raise ValueError("An identified report needs this producer's saved occurrence.")
        if not isinstance(event, str) or not event or len(event) > 100:
            raise ValueError("A report needs a bounded event key.")
        ref = occurrence["incident_ref"]
        with self._db() as db:
            row = db.execute("SELECT * FROM reports WHERE occurrence=? AND event=?", (ref, event)).fetchone()
            if row is None:
                producer = db.execute("SELECT id FROM producer").fetchone()[0]
                number = db.execute("SELECT COALESCE(MAX(id),0)+1 FROM reports").fetchone()[0]
                report_ref = f"{producer}:report:{number}"
                db.execute("INSERT INTO reports VALUES(?,?,?,?,?,?,?,?,NULL)",
                           (number, report_ref, ref, event, subject, urgency, summary, now,))
                row = db.execute("SELECT * FROM reports WHERE id=?", (number,)).fetchone()
            return self._report_out(row)

    @staticmethod
    def _report_out(row) -> dict:
        return {"report_id": row["ref"], "incident_source": SOURCE, "incident_ref": row["occurrence"],
                "subject": row["subject"], "urgency": row["urgency"], "summary": row["summary"],
                "recorded_at": row["recorded_at"], "delivered_at": row["delivered_at"]}

    def pending(self) -> dict | None:
        """The oldest unacknowledged report; delivery is bounded by the monitor."""
        with self._db() as db:
            row = db.execute("SELECT * FROM reports WHERE delivered_at IS NULL ORDER BY id LIMIT 1").fetchone()
            return self._report_out(row) if row else None

    def delivered(self, report_id: str, at: float) -> None:
        now = self._time(at)
        with self._db() as db:
            db.execute("UPDATE reports SET delivered_at=COALESCE(delivered_at,?) WHERE ref=?", (now, report_id))
