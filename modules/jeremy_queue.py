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

import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from .cricket_line import CRITICAL, IMPORTANT, SMALL, URGENCIES, service_order

HOST, SECURITY, OWNER, JEREMY = "host", "security", "owner", "jeremy"
DESTINATIONS = (HOST, SECURITY, OWNER, JEREMY)
# Who may speak to Jeremy directly (the user, 2026-12-04). Everyone else goes through Jeremy Cricket.
DIRECT = {"jeremy_cricket": "Jeremy Cricket", "alex": "Alex", "pub_manager": "the Pub Manager", "e_pete": "E-Pete"}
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
            """)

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

    @staticmethod
    def _out(row: sqlite3.Row) -> Dict[str, Any]:
        return {"id": row["id"], "from": DIRECT.get(row["sender"], row["sender"]), "sender": row["sender"],
                "subject": row["subject"], "summary": row["summary"], "urgency": row["urgency"],
                "report_id": row["report_id"], "created": row["created"], "waiting_since": row["waiting_since"],
                "times": row["times"], "check": row["check_note"], "status": row["status"], "done_at": row["done_at"],
                "done_by": row["done_by"], "outcome": row["outcome"]}

    def raise_item(self, sender: str, subject: str, urgency: str, summary: str, report_id: str = "") -> Dict[str, Any]:
        """Put something in front of Jeremy. Only the senders in DIRECT may. An open item from the same sender with
        the same subject and source reference is counted again. Distinct reports retain their own evidence.

        For a repeat, ``summary_changed`` and ``urgency_raised`` tell the host what needs another look."""
        if sender not in DIRECT:
            raise PermissionError("Only Jeremy Cricket, Alex, the Pub Manager and E-Pete talk to Jeremy directly.")
        urgency = urgency if urgency in URGENCIES else SMALL
        subject, summary = str(subject)[:120], " ".join(str(summary).split())[:400]
        report_id = str(report_id or "")[:40]
        now = self.clock()
        summary_changed = urgency_raised = False
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT * FROM intake WHERE status = 'waiting' AND sender = ? AND subject = ? AND report_id = ?",
                             (sender, subject, report_id)).fetchone()
            if old is not None:
                summary_changed = summary != old["summary"]
                urgency_raised = URGENCIES.index(urgency) < URGENCIES.index(old["urgency"])
                worse = urgency if urgency_raised else old["urgency"]
                db.execute("UPDATE intake SET times = times + 1, urgency = ?, summary = ? WHERE id = ?",
                           (worse, summary, old["id"]))
                made, new = self._out(db.execute("SELECT * FROM intake WHERE id = ?", (old["id"],)).fetchone()), False
            else:
                item_id = "J-" + secrets.token_hex(5)
                db.execute("INSERT INTO intake (id, sender, subject, summary, urgency, report_id, created, waiting_since)"
                           " VALUES (?,?,?,?,?,?,?,?)", (item_id, sender, subject, summary, urgency, report_id, now, now))
                made, new = self._out(db.execute("SELECT * FROM intake WHERE id = ?", (item_id,)).fetchone()), True
        if new:
            self._note("JEREMY_INTAKE", sender, f"item={made['id']} urgency={made['urgency']}"
                       + (f" request={report_id}" if report_id else "") + f" subject={subject[:80]}")
        return dict(made, new=new, summary_changed=summary_changed, urgency_raised=urgency_raised)

    def attach_check(self, item_id: str, note: str) -> None:
        """Jeremy's own first look (for a failing system, which parts are running), kept with the item."""
        with self._db() as db:
            db.execute("UPDATE intake SET check_note = ? WHERE id = ?", (str(note)[:600], str(item_id)))

    def waiting(self) -> List[Dict[str, Any]]:
        """The open items, in the order to take them."""
        with self._db() as db:
            rows = [self._out(r) for r in db.execute("SELECT * FROM intake WHERE status = 'waiting' ORDER BY created")]
            last = db.execute("SELECT value FROM intake_state WHERE key = 'last_was_waited_small'").fetchone()
        return service_order(rows, self.clock(), bool(last and last["value"] == "1"))

    def items(self, done_limit: int = 30) -> List[Dict[str, Any]]:
        with self._db() as db:
            done = [self._out(r) for r in db.execute(
                "SELECT * FROM intake WHERE status = 'done' ORDER BY done_at DESC LIMIT ?", (int(done_limit),))]
        return self.waiting() + done

    def get(self, item_id: str) -> Optional[Dict[str, Any]]:
        with self._db() as db:
            row = db.execute("SELECT * FROM intake WHERE id = ?", (str(item_id),)).fetchone()
        return None if row is None else self._out(row)

    def done(self, item_id: str, by: str, outcome: str) -> Dict[str, Any]:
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
            if row["status"] == "done":
                return self._out(row)
            waited_small = row["urgency"] == SMALL and now - row["waiting_since"] >= 20.0
            db.execute("UPDATE intake SET status = 'done', done_at = ?, done_by = ?, outcome = ? WHERE id = ?",
                       (now, str(by)[:80], outcome, row["id"]))
            if row["urgency"] != CRITICAL:
                db.execute("INSERT INTO intake_state (key, value) VALUES ('last_was_waited_small', ?) "
                           "ON CONFLICT(key) DO UPDATE SET value = excluded.value", ("1" if waited_small else "0",))
            made = self._out(db.execute("SELECT * FROM intake WHERE id = ?", (row["id"],)).fetchone())
        self._note("JEREMY_DONE", str(by)[:80], f"item={made['id']} urgency={made['urgency']}"
                   + (f" request={made['report_id']}" if made["report_id"] else ""))
        return made


def case_line(item: Dict[str, Any]) -> str:
    """What goes into Jeremy's case memory (SystemMemory) when an item is done: who raised it, what kind of matter,
    how urgent, how long it waited and what was done. Never anyone's own words."""
    waited = max(0, int((item.get("done_at") or item["created"]) - item["created"]))
    return (f"{item['from']} raised: {item['subject']}. Urgency {item['urgency']}, raised {item['times']} time(s), "
            f"waited {waited} s. Done by {item['done_by']}: {item['outcome']}")


__all__ = ["HOST", "SECURITY", "OWNER", "JEREMY", "DESTINATIONS", "DIRECT", "ROUTABLE", "route", "JeremyIntake",
           "case_line", "CRITICAL", "IMPORTANT", "SMALL"]
