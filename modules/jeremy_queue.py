"""Jeremy Cricket's queue: where a request goes when a person's own Cricket can't answer it, and Jeremy's intake.

The user, 2026-12-04 (handoffs/CRICKET_PLAN_2026-12-04.md, section 8):

    "Jeremy can talk to anybody. Jeremy has to talk to pretty much everybody at some point. But the difference is,
    like, Jeremy's time is valuable. So typically Jeremy talks to other people. Other people don't talk directly to
    Jeremy, except for Alex and the pub manager and EP. You know, EP as the orchestrator and engine control operator
    and the AI. Most everyone else is filtered through by Jeremy Cricket, who helps determine the order of importance
    and urgency."

    "So yeah, Jeremy Cricket should be able to look at the request and identify whether it's like, okay, this is a
    question for the host, this is a question for security, this is a question for the owner, this is a question for
    Jeremy."

    "if you let the little tasks get buried, then you're still causing a systems crash because the system isn't
    working and nothing is happening."

The user, 2026-12-13: "for answers that they do not have or more advanced questions that they need assistance with,
that they can raise an item in the queue with Jeremy Cricket, who will then check to see if Jeremy Cricket is having
some problem, and then raise it up to Jeremy Cricket, raise it up to Jeremy himself, who will then deal with the
problem."

Two parts:

- ``route`` is Jeremy Cricket reading a request that the person sent as Help me or Ask for Jeremy and deciding whose it
  is: the host, security, the owner or Jeremy. Nothing else is rerouted: a person who chose the owner, security,
  whoever is in charge or a password question chose who reads it. The word lists are Claude's [C]; add to them.
- ``JeremyIntake`` is Jeremy's own inbox. Only Jeremy Cricket, Alex, the Pub Manager and E-Pete may put anything in
  it. It is taken in the same order as the Cricket desk (modules/cricket_line.service_order): a crash first, then a
  small item that has waited twenty seconds and an important one take turns, so neither is buried.

No AI is used. Nothing here operates a control. The person's own words stay with their request and are never copied
into the intake, the security log or the case memory.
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
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from .cricket_line import CRITICAL, IMPORTANT, SMALL, URGENCIES, service_order
from .epete_incidents import SOURCE as EPETE_HEALTH_SOURCE
from .jeremy_evidence import identity as incident_identity

HOST, SECURITY, OWNER, JEREMY = "host", "security", "owner", "jeremy"
DESTINATIONS = (HOST, SECURITY, OWNER, JEREMY)
# Who may speak to Jeremy directly (the user, 2026-12-04). Everyone else goes through Jeremy Cricket.
DIRECT = {"jeremy_cricket": "Jeremy Cricket", "alex": "Alex", "pub_manager": "the Pub Manager", "e_pete": "E-Pete"}
CRICKET_REQUEST_SOURCE = "jeremy_cricket.request"
CADET_ORDER_SOURCE = "jeremy_cricket.cadet"
MAINTENANCE_REPORT_SOURCE = "jeremy_cricket.maintenance"
ROUTABLE = ("help", "jeremy")          # the kinds where the person left the choice to Jeremy Cricket

_MIC = r"(?:mic|mics|mike|microphone|microphones|camera|cameras|cam|audio|sound|feed|stream)"
# [C] Claude's lists, 2026-12-13. Security is read first: a safety matter never waits on a help desk.
_SECURITY = re.compile(
    r"\b(?:hack(?:ed|er|ers|ing)?|virus|malware|phish(?:ing)?|scam(?:med|mer)?|spam(?:ming|med)?|"
    r"harass(?:ed|es|ing|ment)?|threat(?:en|ened|ening|s)?|stalk(?:ed|er|ing)?|"
    r"stole|stolen|steal(?:ing)?|impersonat\w*|pretending to be|"
    r"(?:logged|signed) in as me|someone (?:else )?(?:is |was )?(?:using|in) my account|my account (?:was |got )?taken|"
    r"suspicious|keeps? (?:muting|cutting|turning off|switching off) (?:my|our|the|everyone's) " + _MIC + r"|"
    r"some(?:one|body) (?:keeps |is |has been )?(?:muting|cutting|turning off|switching off|messing with) "
    r"(?:my|our|the|everyone's) " + _MIC + r")\b", re.I)
_OWNER = re.compile(
    r"\b(?:appeal(?:ing)?|unban(?:ned)?|(?:i was|i got|i'm|i am|why am i|why was i) banned|ban(?:ned)? me|"
    r"privileges?|permissions?|promot(?:e|ed|ion)|"
    r"complain(?:t)? about (?:the )?(?:host|director|security|moderator|staff)|"
    r"(?:the )?(?:host|director|moderator|security manager) (?:is|was) (?:being )?(?:rude|unfair|abusive))\b", re.I)
_HOST = re.compile(
    r"\b(?:boot(?:ed)?|kick(?:ed)?(?: out)?|let (?:me|us|them|him|her) in|(?:the )?door|knock(?:ed|ing)?|"
    r"(?:room|stage|booth) (?:is |was )?locked|locked out of|who(?:'s| is) in charge|"
    r"password for the|can i (?:go|get) on (?:stage|camera|the stage)|my turn|seat(?:ing)?|"
    r"invite (?:someone|my friend|a friend)|swear(?:ing|s)?|acting up|ruin(?:ed|ing|s)? (?:the |my |our )?takes?)\b",
    re.I)
_FOR_JEREMY = re.compile(
    r"\b(?:remember(?:ed|s)?|memory|memories|forgot|forgets|character(?:s)? (?:is|are|keeps?) |"
    r"conductor|whisper(?:s|ed)?|bot (?:is|keeps?) |pete|sir purfluous)\b", re.I)


def route(kind: str, text: str, urgency: str) -> Optional[Tuple[str, str]]:
    """Whose request this is, by Jeremy Cricket's reading: (destination, reason), or None to leave it where it went.

    Only Help me and Ask for Jeremy are read. A crash is Jeremy's (the system), and it also stays on the help desk so
    people answer at once; that is decided by the caller."""
    if kind not in ROUTABLE:
        return None
    words = " ".join(str(text or "").replace("’", "'").split())
    if _SECURITY.search(words):
        return SECURITY, "it reads like someone may be tampering, or like a safety matter"
    if urgency == CRITICAL:
        return JEREMY, "the system itself may be failing"
    if _OWNER.search(words):
        return OWNER, "it is about a ban, an appeal or someone's authority"
    if _HOST.search(words):
        return HOST, "it is about people, doors or rooms, which the host runs"
    if kind == "jeremy" or _FOR_JEREMY.search(words):
        return JEREMY, "it is about the characters, their memory or the system"
    return None


class JeremyIntake:
    """Jeremy's inbox, kept on disk. Nothing in it is ever deleted; done items keep their outcome."""

    def __init__(self, db_path: Path, clock: Callable[[], float] = time.time,
                 log: Optional[Callable[[str, str, Optional[str], str], None]] = None) -> None:
        self.path, self.clock, self.log = Path(db_path), clock, log
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS intake (
                    id TEXT PRIMARY KEY, sender TEXT NOT NULL, subject TEXT NOT NULL, summary TEXT NOT NULL,
                    urgency TEXT NOT NULL, report_id TEXT NOT NULL DEFAULT '', created REAL NOT NULL,
                    waiting_since REAL NOT NULL, times INTEGER NOT NULL DEFAULT 1, check_note TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'waiting', done_at REAL, done_by TEXT NOT NULL DEFAULT '',
                    outcome TEXT NOT NULL DEFAULT '');
                CREATE INDEX IF NOT EXISTS intake_open ON intake(status, subject);
                CREATE TABLE IF NOT EXISTS intake_state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS intake_reports (
                    item_id TEXT NOT NULL, source TEXT NOT NULL, ref TEXT NOT NULL, recorded REAL,
                    PRIMARY KEY(source,ref));
                CREATE TABLE IF NOT EXISTS intake_incident_bindings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,item_id TEXT NOT NULL,
                    incident_source TEXT NOT NULL,incident_ref TEXT NOT NULL,
                    recorded REAL NOT NULL,by TEXT NOT NULL,reason TEXT NOT NULL);
            """)
            db.execute("BEGIN IMMEDIATE")
            columns = {row[1] for row in db.execute("PRAGMA table_info(intake)")}
            for name, kind in {
                "operating_context": "TEXT NOT NULL DEFAULT '{}'",
                "revision": "INTEGER NOT NULL DEFAULT 1",
                "latest_report": "TEXT NOT NULL DEFAULT ''",
                "done_try": "INTEGER",
                "report_source": "TEXT NOT NULL DEFAULT ''",
                "incident_source": "TEXT NOT NULL DEFAULT ''",
                "incident_ref": "TEXT NOT NULL DEFAULT ''",
            }.items():
                if name not in columns:
                    db.execute(f"ALTER TABLE intake ADD COLUMN {name} {kind}")
                    if name == "latest_report":
                        db.execute("UPDATE intake SET latest_report = report_id")
            # Preserve known old IDs, but do not invent intervening report IDs or
            # times, nor infer a physical incident from a subject or queue ID.
            db.execute("INSERT OR IGNORE INTO intake_reports SELECT id,COALESCE(NULLIF(report_source,''),sender),report_id,created FROM intake "
                       "WHERE report_id<>''")
            db.execute("INSERT OR IGNORE INTO intake_reports SELECT id,COALESCE(NULLIF(report_source,''),sender),latest_report,NULL FROM intake "
                       "WHERE latest_report<>''")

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

    def _note(self, action: str, actor: str, details: str) -> None:
        if self.log is None:
            return
        try:
            self.log(action, actor, None, details)
        except Exception:                                    # the item is already saved; the log line is not essential
            pass

    def has_incident_source(self, source: str) -> bool:
        """Read-only receipt existence check, never an assignment of episode identity.

        A producer restoring partial data must not create a fresh namespace
        when its earlier identified reports still exist in Jeremy's intake.
        Done reports and explicit binding history count too.
        """
        if not isinstance(source, str) or not source.strip():
            raise ValueError("A source receipt lookup needs a source name.")
        with self._db() as db:
            return bool(db.execute("SELECT EXISTS(SELECT 1 FROM intake WHERE incident_source=?) "
                                   "OR EXISTS(SELECT 1 FROM intake_incident_bindings WHERE incident_source=?)",
                                   (source, source)).fetchone()[0])

    @staticmethod
    def _out(row: sqlite3.Row, db=None) -> Dict[str, Any]:
        return {"id": row["id"], "from": DIRECT.get(row["sender"], row["sender"]), "sender": row["sender"],
                "subject": row["subject"], "summary": row["summary"], "urgency": row["urgency"],
                "report_id": row["report_id"], "created": row["created"], "waiting_since": row["waiting_since"],
                "times": row["times"], "check": row["check_note"], "status": row["status"], "done_at": row["done_at"],
                "done_by": row["done_by"], "outcome": row["outcome"],
                "revision": row["revision"], "done_try": row["done_try"], "latest_report": row["latest_report"],
                "incident_source": row["incident_source"], "incident_ref": row["incident_ref"],
                "report_source": row["report_source"],
                "reports": [] if db is None else [dict(r) for r in db.execute(
                    "SELECT source,ref,recorded FROM intake_reports WHERE item_id=? ORDER BY recorded,source,ref", (row["id"],))],
                "operating_context": json.loads(row["operating_context"])}

    def raise_item(self, sender: str, subject: str, urgency: str, summary: str, report_id: str = "", *,
                   incident_source: str = "", incident_ref: str = "", report_source: str = "",
                   once_per_report: bool = False) -> Dict[str, Any]:
        """Put something in front of Jeremy. Only the senders in DIRECT may. The same open subject from the same sender
        in the same producer namespace is counted again rather than added twice, so a part that keeps failing cannot
        fill the inbox. A report ID is local to its producer, not to its forwarding sender."""
        if once_per_report and not report_id:
            raise ValueError("A one-time delivery requires a stable report ID")
        if sender not in DIRECT:
            raise PermissionError("Only Jeremy Cricket, Alex, the Pub Manager and E-Pete talk to Jeremy directly.")
        urgency = urgency if urgency in URGENCIES else SMALL
        subject, summary = str(subject)[:120], " ".join(str(summary).split())[:400]
        if not isinstance(report_id, str) or len(report_id) > 160:
            raise ValueError("A report ID must be text of up to 160 characters.")
        if not isinstance(report_source, str) or (report_source and (
                sender != "jeremy_cricket" or not report_id or report_source not in
                (CRICKET_REQUEST_SOURCE, CADET_ORDER_SOURCE, MAINTENANCE_REPORT_SOURCE))):
            raise ValueError("An explicit report source must be a known Jeremy Cricket producer with a report ID.")
        if report_source == CRICKET_REQUEST_SOURCE and subject != f"request {report_id}":
            raise ValueError("A private-line report must identify its request in the subject.")
        if report_source == CADET_ORDER_SOURCE and not (subject.startswith("Cadet ") and
                                                        subject.endswith(" could not finish an order")):
            raise ValueError("A Cadet report must identify its failed order subject.")
        if report_source == MAINTENANCE_REPORT_SOURCE and (
                incident_source != MAINTENANCE_REPORT_SOURCE or incident_ref != report_id
                or subject != f"maintenance incident {report_id}"):
            raise ValueError("A maintenance escalation must identify its incident.")
        incident_source, incident_ref = incident_identity(incident_source, incident_ref)
        now = self.clock()
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            replay = None
            if report_id:
                replay = db.execute("SELECT i.* FROM intake i JOIN intake_reports r ON r.item_id=i.id "
                                    "WHERE r.source=? AND r.ref=? AND i.sender=? AND i.report_source=?",
                                    (report_source or sender, report_id, sender, report_source)).fetchone()
                if replay is None and report_source:
                    # Legacy receipts have only the forwarding sender. Preserve their
                    # original namespace and timestamp; only an exact producer-shaped
                    # subject can replay that receipt, never a different subject.
                    replay = db.execute("SELECT i.* FROM intake i JOIN intake_reports r ON r.item_id=i.id "
                                        "WHERE r.source=? AND r.ref=? AND i.sender=? AND i.report_source='' "
                                        "AND i.subject=?", (sender, report_id, sender, subject)).fetchone()
                if replay is not None:
                    if incident_source and (replay["incident_source"], replay["incident_ref"]) != (incident_source, incident_ref):
                        raise ValueError("That report ID already belongs to a different incident binding.")
                    # An exact retransmission after closure is still the same
                    # report, never another successful physical occurrence.
                    # Some producers retry delivery of a single event. Preserve
                    # the original revision even after another event was observed.
                    if once_per_report and replay["subject"] != subject:
                        raise ValueError("That report already identifies another subject")
                    if once_per_report or replay["status"] == "done":
                        return dict(self._out(replay, db), new=False, summary_changed=False, urgency_raised=False)
            old = replay
            if old is None:
                # An unqualified observation may repeat another unqualified
                # report, but it cannot inherit an earlier bound occurrence.
                condition = " AND incident_source=? AND incident_ref=? AND report_source=?"
                params = (sender, subject, incident_source, incident_ref, report_source)
                # Unknown producers cannot establish a shared order namespace.
                # Exact report retries were resolved above. Qualified Cadet
                # producers retain their existing grouping and receipt history.
                if sender == "jeremy_cricket" and report_id and not report_source:
                    condition += " AND report_id=?"
                    params += (report_id,)
                old = db.execute("SELECT * FROM intake WHERE status='waiting' AND sender=? AND subject=?" + condition
                                 + " ORDER BY created DESC,id LIMIT 1", params).fetchone()
            if old is not None:
                worse = urgency if URGENCIES.index(urgency) < URGENCIES.index(old["urgency"]) else old["urgency"]
                latest_report = report_id or old["latest_report"]
                changed = summary != old["summary"] or worse != old["urgency"] or latest_report != old["latest_report"]
                db.execute("UPDATE intake SET times = times + 1, urgency = ?, summary = ?, latest_report = ?, "
                           "revision = revision + ? WHERE id = ?",
                           (worse, summary, latest_report, int(changed), old["id"]))
                made, new = self._out(db.execute("SELECT * FROM intake WHERE id = ?", (old["id"],)).fetchone()), False
            else:
                item_id = "J-" + secrets.token_hex(5)
                db.execute("INSERT INTO intake (id, sender, subject, summary, urgency, report_id, latest_report, "
                           "created, waiting_since,incident_source,incident_ref,report_source) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                           (item_id, sender, subject, summary, urgency, report_id, report_id, now, now,
                            incident_source, incident_ref, report_source))
                made, new = self._out(db.execute("SELECT * FROM intake WHERE id = ?", (item_id,)).fetchone()), True
            report_added = False
            if report_id:
                report_added = db.execute(
                    "INSERT OR IGNORE INTO intake_reports VALUES(?,?,?,?)",
                    (made["id"], made["report_source"] or sender, report_id, now)
                ).rowcount == 1
            made = self._out(db.execute("SELECT * FROM intake WHERE id=?", (made["id"],)).fetchone(), db)
        if new:
            self._note("JEREMY_INTAKE", sender, f"item={made['id']} urgency={made['urgency']}"
                       + (f" request={report_id}" if report_id else "") + f" subject={subject[:80]}")
        return dict(made, new=new, report_added=report_added,
                    summary_changed=not new and summary != old["summary"],
                    urgency_raised=not new and worse != old["urgency"])

    def bind_incident(self, item_id: str, source: str, ref: str, *, by: str, reason: str,
                      expected_revision: int) -> Dict[str, Any]:
        """Owner-attested occurrence identity, with every binding kept and revisions checked."""
        source, ref = incident_identity(source, ref)
        if not by or not reason.strip() or type(expected_revision) is not int:
            raise ValueError("An incident binding needs an actor, reason and current intake revision.")
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM intake WHERE id=?", (item_id,)).fetchone()
            if row is None:
                raise KeyError(item_id)
            if row["revision"] != expected_revision:
                raise ValueError("This incident changed. Reload before linking it.")
            db.execute("INSERT INTO intake_incident_bindings(item_id,incident_source,incident_ref,recorded,by,reason) "
                       "VALUES(?,?,?,?,?,?)", (item_id, source, ref, self.clock(), by[:80], reason[:600]))
            db.execute("UPDATE intake SET incident_source=?,incident_ref=?,revision=revision+1 WHERE id=?",
                       (source, ref, item_id))
            return self._out(db.execute("SELECT * FROM intake WHERE id=?", (item_id,)).fetchone(), db)

    def attach_check(self, item_id: str, note: str) -> None:
        """Jeremy's own first look (for a failing system, which parts are running), kept with the item."""
        with self._db() as db:
            db.execute("UPDATE intake SET check_note = ? WHERE id = ?", (str(note)[:600], str(item_id)))

    def attach_operating_context(self, item_id: str, context: Dict[str, Any]) -> bool:
        """Keep the first observation only. A retry cannot re-date the original evidence."""
        from .jeremy_operating_context import clean_context
        encoded = json.dumps(clean_context(context), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        if len(encoded.encode("utf-8")) > 32768:
            raise ValueError("The operating observation is too large.")
        with self._db() as db:
            if not db.execute("SELECT 1 FROM intake WHERE id = ?", (str(item_id),)).fetchone():
                raise KeyError(item_id)
            changed = db.execute("UPDATE intake SET operating_context = ? WHERE id = ? AND operating_context = '{}'",
                                 (encoded, str(item_id)))
            return changed.rowcount == 1

    def has_foreground_work(self) -> bool:
        """Standing E-Pete diagnostics are telemetry, including durable source reports.

        Provenance identifies an observation; it does not turn it into an
        assignment. Keep the legacy unqualified diagnostic exception, but
        require a retained producer receipt for identified observations. Critical
        items (including an escalated episode) and all other waiting work win.
        """
        try:
            db = sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0)
            try:
                return db.execute("""SELECT 1 FROM intake AS i WHERE i.status='waiting'
                    AND NOT (i.sender='e_pete' AND i.subject='twin engine health' AND i.urgency='important'
                        AND ((i.incident_source='' AND i.incident_ref='' AND i.report_id='' AND i.latest_report='')
                             OR (i.incident_source=? AND i.incident_ref<>'' AND i.latest_report<>''
                                 AND EXISTS (SELECT 1 FROM intake_reports AS r
                                     WHERE r.item_id=i.id AND r.source=i.sender AND r.ref=i.latest_report))))
                    LIMIT 1""", (EPETE_HEALTH_SOURCE,)).fetchone() is not None
            finally:
                db.close()
        except (OSError, sqlite3.Error):
            return True

    def waiting_ids_after(self, cursor: str = "") -> List[str]:
        """One recovery page. Reads no dialogue and leaves service order untouched."""
        with self._db() as db:
            return [row["id"] for row in db.execute(
                "SELECT id FROM intake WHERE status='waiting' AND id>? ORDER BY id LIMIT 32", (cursor,))]

    def waiting(self) -> List[Dict[str, Any]]:
        """The open items, in the order to take them."""
        with self._db() as db:
            rows = [self._out(r, db) for r in db.execute("SELECT * FROM intake WHERE status = 'waiting' ORDER BY created")]
            last = db.execute("SELECT value FROM intake_state WHERE key = 'last_was_waited_small'").fetchone()
        return service_order(rows, self.clock(), bool(last and last["value"] == "1"))

    def items(self, done_limit: int = 30) -> List[Dict[str, Any]]:
        with self._db() as db:
            done = [self._out(r, db) for r in db.execute(
                "SELECT * FROM intake WHERE status = 'done' ORDER BY done_at DESC LIMIT ?", (int(done_limit),))]
        return self.waiting() + done

    def get(self, item_id: str) -> Optional[Dict[str, Any]]:
        with self._db() as db:
            row = db.execute("SELECT * FROM intake WHERE id = ?", (str(item_id),)).fetchone()
            return None if row is None else self._out(row, db)

    def done(self, item_id: str, by: str, outcome: str, expected_revision: Optional[int] = None,
             try_id: Optional[int] = None) -> Dict[str, Any]:
        """The item is dealt with. Records whether the turn went to a small item that had waited, so the next turn
        goes to an important one (the same rule as the desk)."""
        outcome = " ".join(str(outcome or "").split())[:400]
        if not outcome:
            raise ValueError("Say what was done.")
        now = self.clock()
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM intake WHERE id = ?", (str(item_id),)).fetchone()
            if row is None:
                raise KeyError(item_id)
            if row["status"] == "done" or (expected_revision is not None and row["revision"] != expected_revision):
                return self._out(row, db)
            waited_small = row["urgency"] == SMALL and now - row["waiting_since"] >= 20.0
            db.execute("UPDATE intake SET status = 'done', done_at = ?, done_by = ?, outcome = ?, done_try = ? "
                       "WHERE id = ?", (now, str(by)[:80], outcome, try_id, row["id"]))
            if row["urgency"] != CRITICAL:
                db.execute("INSERT INTO intake_state (key, value) VALUES ('last_was_waited_small', ?) "
                           "ON CONFLICT(key) DO UPDATE SET value = excluded.value", ("1" if waited_small else "0",))
            made = self._out(db.execute("SELECT * FROM intake WHERE id = ?", (row["id"],)).fetchone(), db)
        self._note("JEREMY_DONE", str(by)[:80], f"item={made['id']} urgency={made['urgency']}"
                   + (f" request={made['report_id']}" if made["report_id"] else ""))
        return made

    def reopen_reversed(self, item_id: str, try_id: int) -> Dict[str, Any]:
        """Reopen only the closure attributed to the reversed attempt."""
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE intake AS previous SET status = 'waiting', done_at = NULL, done_by = '', outcome = '', "
                       "done_try = NULL, revision = revision + 1, waiting_since = ? "
                       "WHERE id = ? AND status = 'done' AND done_try = ? AND NOT EXISTS ("
                       "SELECT 1 FROM intake AS current WHERE current.status = 'waiting' "
                       "AND current.sender = previous.sender AND current.subject = previous.subject)",
                       (self.clock(), item_id, try_id))
            # A later occurrence already covers the reopened work. Acknowledge the
            # reversal on the previous item so it cannot reopen after that work ends.
            db.execute("UPDATE intake SET done_try = NULL WHERE id = ? AND status = 'done' AND done_try = ?",
                       (item_id, try_id))
            row = db.execute("SELECT * FROM intake WHERE id = ?", (item_id,)).fetchone()
            if row is None:
                raise KeyError(item_id)
            return self._out(row, db)

    def invalidate_result(self, item_id: str, revision: int) -> Dict[str, Any]:
        """Prevent a result reversed before delivery from being reused for the same incident revision."""
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE intake SET revision = revision + 1 WHERE id = ? AND revision = ? AND status = 'waiting'",
                       (item_id, revision))
            row = db.execute("SELECT * FROM intake WHERE id = ?", (item_id,)).fetchone()
            if row is None:
                raise KeyError(item_id)
            return self._out(row, db)


def case_line(item: Dict[str, Any]) -> str:
    """What goes into Jeremy's case memory (SystemMemory) when an item is done: who raised it, what kind of matter,
    how urgent, how long it waited and what was done. Never anyone's own words."""
    waited = max(0, int((item.get("done_at") or item["created"]) - item["created"]))
    return (f"{item['from']} raised: {item['subject']}. Urgency {item['urgency']}, raised {item['times']} time(s), "
            f"waited {waited} s. Done by {item['done_by']}: {item['outcome']}")


__all__ = ["HOST", "SECURITY", "OWNER", "JEREMY", "DESTINATIONS", "DIRECT", "ROUTABLE", "route", "JeremyIntake",
           "case_line", "CRITICAL", "IMPORTANT", "SMALL"]
