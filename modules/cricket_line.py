"""The private line between a person and the studio, through their own Cricket.

Josie, 2026-11-23: the crickets are "everybody's individual connection to the system": through the Cricket a person can
get basic help, go to Jeremy, flag security or ask for the host, and "they are able to do that privately".

Josie, 2026-12-04: everything goes to the owner unless the owner delegated it (modules/positions.py); every request
goes into the security log; who reported and who or what it concerns are recorded apart; nobody is asked who it is
about; a mission-critical matter goes first, and a simple request that has waited about twenty seconds goes ahead of
an important one that is not critical.

This module is the one owner of that conversation. It keeps every report and answer on disk (nothing is deleted),
decides who may read or answer each one, orders the desk, and does Jeremy Cricket's first pattern spotting: reports
that read like the same problem are linked as *possibly* related, while each stays private with its own words.

Rules proposed by Claude and not yet confirmed (handoffs/CRICKET_PLAN_2026-12-04.md): a report about someone is hidden
from them; one about a moderator account or a position holder is read by the owner alone; after one waited small
request an important one takes the next turn.

No AI is used and nothing here operates any control: a Cricket carries the message and brings back the answer.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Iterator, List, Optional, Sequence, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request

from .cricket_manual import CricketManual, is_how_to
from .request_address import current as current_address, using as using_address
from .route_security import current_identity

logger = logging.getLogger("pubcast.cricket_line")

KINDS = ("help", "jeremy", "host", "owner", "password", "security", "maintenance")
KIND_WORDS = {"help": "asked for help", "jeremy": "asked for Jeremy", "host": "asked for whoever is in charge",
              "owner": "asked for the owner", "password": "has a password question", "security": "flagged security",
              "maintenance": "flagged a system problem"}
# Which authority lets someone other than the owner read and answer each kind. None: the owner alone.
KIND_AUTHORITY: Dict[str, Optional[str]] = {
    "help": "answer_help", "jeremy": "answer_host", "host": "answer_host", "owner": None,
    "password": "answer_passwords", "security": "answer_security", "maintenance": None,
}

# A talking-to is a conversation the studio opens for someone in the waiting room. Nobody can send one as a report,
# and who may answer it is decided for that one conversation (`CricketLine.may_talk`), not by a kind of authority.
TALK = "talk"

WAITING, ANSWERED, CLOSED = "waiting", "answered", "closed"
CRITICAL, IMPORTANT, SMALL = "critical", "important", "small"
URGENCIES = (CRITICAL, IMPORTANT, SMALL)
AGED_AFTER = 20.0               # a simple request that has waited this long goes ahead of an important one
# Words that say the program itself is failing. Changed 2026-12-07: "keeps freezing", "locked up", "the program quit"
# and "went black" were ranked small; a crash told in a later message was ignored (see first_urgency and reply).
_SUBJECT = r"(?:it|pubcast|the studio|studio|the program|program|the app|app|the game|game|the page|page|my screen|" \
           r"the screen|screen|my computer|my laptop|computer|laptop|everything|the mouse|my mouse|the keyboard|my keyboard)"
_CRITICAL_WORDS = re.compile(
    r"\b(crash(?:ed|es|ing)?|freez(?:es|ing)|froze|frozen|lock(?:s|ed|ing)? up|"
    + _SUBJECT + r" (?:hung|hangs|keeps hanging|quit|quits|closed|shut down|shut itself down|died|"
    r"(?:is |'s |keeps )?(?:not responding|unresponsive)|isn't responding|stopped responding|"
    r"(?:won't|will not|can't|cannot) (?:load|open|start))|"
    r"stopped working|quit on me|closed on me|shut down on me|"
    r"went (?:black|blank|white)|(?:black|blank|white) screen|"
    r"nothing(?: is|'s)? (?:working|works|loads|responds)|everything(?: is|'s)? (?:down|broken)|"
    r"(?:the )?(?:system|server|studio|pubcast)(?: is)? down|"
    r"lost (?:the|my|our|all|all the|all my|everyone's) (?:recordings?|takes?|work|footage|files?))\b", re.I)
# Phrases that use those words without anything failing. Taken out before the search above:
#   being Frozen by staff ("why am I frozen?"), and ordinary English ("crash course", "freeze frame").
_NOT_FAILING = re.compile(
    r"\b(?:crash(?:-| )?(?:course|pad|test|landing|cymbal)s?|freeze(?:-| )?frames?|"
    r"(?:i am|i'm|im|am i|i've been|ive been|i have been|i was|was i|i got|got me|you) frozen|frozen by|"
    r"(?:i|i've|ive) froze|unfreeze|lock (?:it|this|that|them|the door) up)\b", re.I)
_RANK = {"critical": 0, "important": 1, "small": 2}

# Different words people use for the same problem, so Jeremy Cricket can see three mic complaints are one problem.
# Phrases first ("cutting out", "turned my mic off"), then single words. [C] Claude's list, 2026-12-07; add to it.
_SAME_PHRASE = (
    (re.compile(r"\b(?:turn|turns|turned|turning|switch|switches|switched|switching|shut|shuts|shutting)\s+"
                r"(?:my|the|his|her|their|our|your|everyone's)\s+(?:mic|mics|mike|microphone|microphones)\s+off\b"),
     " mute mic "),
    (re.compile(r"\b(?:cut|cuts|cutting|turn|turns|turned|turning|switch|switches|switched|switching|"
                r"shut|shuts|shutting|drop|drops|dropped|dropping)\s+(?:off|out)\b"), " mute "),
    (re.compile(r"\bcan(?:'t|not| not)\s+hear\b"), " audio "),
)
_SAME_WORD = {}
for _canon, _words in {
    "mic": "mic mics mike mikes microphone microphones",
    "mute": "mute muted mutes muting silenced silences silencing",
    "audio": "audio sound sounds",
    "camera": "cam cams camera cameras",
    "crash": "crash crashed crashes crashing",
    "freeze": "freeze freezes freezing froze frozen",
    "everyone": "everyone everybody anyone anybody",
}.items():
    for _w in _words.split():
        _SAME_WORD[_w] = _canon

MAX_TEXT = 1000
MAX_MESSAGES = 200
MAX_OPEN = 10                   # reports one person may have open at once
MAX_OPEN_SECURITY = 20          # security flags are counted apart, so a full help queue never blocks a safety report
SECURITY_WINDOW = 10 * 60.0     # and no more than that many new flags from one person in this long
MIN_GAP = 3.0                   # seconds between two new reports from one person (not applied to security)
RELATED_WINDOW = 30 * 60.0      # how far back Jeremy Cricket looks for the same problem
LIST_LIMIT = 50                 # closed reports shown; open ones are always all shown

_ID = re.compile(r"[A-Za-z0-9._-]{1,80}")
_WORD = re.compile(r"[a-z0-9']+")
_PLAIN = frozenset("""
a about after again all also am an and any are as at be because been but by can cannot can't could did do does doesn't
don't for from get got had has have help here how i i'm if in into is isn't it it's its just me my no not now of on one
or our out please so some someone something that the their them then there these they thing this to too up us very
want was we what when where which who why will with won't would you your
""".split())


class CricketLineError(Exception):
    """A request the line refuses, with the HTTP status that says why."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@dataclass(frozen=True)
class Viewer:
    """Who is looking. `reach` maps an authority to the rooms it covers; None means everywhere."""
    user: str
    is_owner: bool = False
    reach: Dict[str, Optional[frozenset]] = field(default_factory=dict)

    def may_handle(self, kind: str, room: str) -> bool:
        if self.is_owner:
            return True
        authority = KIND_AUTHORITY.get(kind)
        if authority is None or authority not in self.reach:
            return False
        rooms = self.reach[authority]
        return rooms is None or not room or room in rooms

    @property
    def staff(self) -> bool:
        return self.is_owner or any(a in self.reach for a in KIND_AUTHORITY.values() if a)


MANUAL_SENDER = "~manual"        # marks the Cricket's answers from the user manual; no account name can start with "~"


def cricket_name(display_name: str) -> str:
    """Each Cricket is named for its person ("Curtsey Cricket", "Sarah Cricket")."""
    words = str(display_name or "").split()
    return f"{words[0][:24]} Cricket" if words else "Your Cricket"


def significant_words(text: str) -> frozenset:
    lowered = str(text).lower().replace("\u2019", "'")
    for pattern, same in _SAME_PHRASE:
        lowered = pattern.sub(same, lowered)
    words = (_SAME_WORD.get(w, w) for w in _WORD.findall(lowered))
    return frozenset(w for w in words if (len(w) > 2 or w in _SAME_WORD.values()) and w not in _PLAIN)


def looks_alike(a: str, b: str) -> bool:
    """Two reports read like the same problem: at least two shared meaningful words, and a large share of all of them.
    Deliberately cautious; the result is only ever shown to staff as "may be the same problem"."""
    one, two = significant_words(a), significant_words(b)
    shared = one & two
    return len(shared) >= 2 and len(shared) / len(one | two) >= 0.4


def first_urgency(kind: str, text: str) -> str:
    """A starting guess that staff can change: words about a crash are critical, security is important."""
    if _CRITICAL_WORDS.search(_NOT_FAILING.sub(" ", str(text).replace("\u2019", "'"))):
        return CRITICAL
    return IMPORTANT if kind == "security" else SMALL


def people_named(text: str, people: Sequence[Tuple[str, Sequence[str]]], reporter: str) -> List[str]:
    """Which known people the words name (whole words, any of their names). The reporter is never one of them."""
    lowered = str(text).casefold()
    found = []
    for user, names in people:
        if user.casefold() == reporter.casefold():
            continue
        if any(len(n.strip()) >= 3 and re.search(r"(?<![\w])" + re.escape(n.strip().casefold()) + r"(?![\w])", lowered)
               for n in names):
            found.append(user)
    return found


def service_order(waiting: List[Dict[str, Any]], now: float, last_was_waited_small: bool) -> List[Dict[str, Any]]:
    """The order the waiting reports should be taken in.

    Critical first. Then waited small requests and important ones take turns, starting with a waited small one unless
    the last turn already went to one. Fresh small requests follow. Longest waiting first within each group."""
    by_age = sorted(waiting, key=lambda r: r["waiting_since"])
    critical = [r for r in by_age if r["urgency"] == CRITICAL]
    important = [r for r in by_age if r["urgency"] == IMPORTANT]
    aged = [r for r in by_age if r["urgency"] == SMALL and now - r["waiting_since"] >= AGED_AFTER]
    fresh = [r for r in by_age if r["urgency"] == SMALL and now - r["waiting_since"] < AGED_AFTER]
    first, second = (important, aged) if last_was_waited_small else (aged, important)
    turns: List[Dict[str, Any]] = []
    for i in range(max(len(first), len(second))):
        turns += first[i:i + 1] + second[i:i + 1]
    return critical + turns + fresh


def _text(value: Any) -> str:
    if not isinstance(value, str):
        raise CricketLineError(400, "Say what is going on in words.")
    value = value.replace("\x00", "").strip()
    if not value:
        raise CricketLineError(400, "Say what is going on in words.")
    if len(value) > MAX_TEXT:
        raise CricketLineError(400, f"That is longer than {MAX_TEXT} characters. Send it in two parts.")
    return value


Log = Callable[[str, str, Optional[str], str], None]


class CricketLine:
    def __init__(self, db_path: Path, clock: Callable[[], float] = time.time, log: Optional[Log] = None) -> None:
        """`log(action, actor, target, details)` writes to the security log. The words are not copied into it."""
        self.path, self.clock, self.log = Path(db_path), clock, log
        self.may_talk: Callable[[str, str, bool], bool] = lambda report_id, user, is_owner: is_owner
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY, reporter_key TEXT NOT NULL, reporter TEXT NOT NULL, name TEXT NOT NULL,
                    kind TEXT NOT NULL, room TEXT NOT NULL, view TEXT NOT NULL, status TEXT NOT NULL,
                    created REAL NOT NULL, updated REAL NOT NULL, waiting_since REAL NOT NULL, urgency TEXT NOT NULL,
                    concerning TEXT NOT NULL DEFAULT '', unclear TEXT NOT NULL DEFAULT '[]',
                    restricted INTEGER NOT NULL DEFAULT 0, sessions TEXT NOT NULL DEFAULT '[]',
                    incident TEXT NOT NULL DEFAULT '', request_id TEXT NOT NULL DEFAULT '',
                    closed_by TEXT NOT NULL DEFAULT '', logged INTEGER NOT NULL DEFAULT 0);
                CREATE UNIQUE INDEX IF NOT EXISTS reports_once ON reports(reporter_key, request_id) WHERE request_id != '';
                CREATE TABLE IF NOT EXISTS messages (
                    n INTEGER PRIMARY KEY AUTOINCREMENT, report_id TEXT NOT NULL REFERENCES reports(id), at REAL NOT NULL,
                    from_user TEXT NOT NULL, from_name TEXT NOT NULL, from_staff INTEGER NOT NULL, text TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS messages_of ON messages(report_id, n);
                CREATE TABLE IF NOT EXISTS desk_state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)
            columns = {c["name"] for c in db.execute("PRAGMA table_info(reports)")}
            if "protocol_answer" not in columns:
                # NULL means a report from before answer provenance was recorded.
                db.execute("ALTER TABLE reports ADD COLUMN protocol_answer INTEGER")
            if "working" not in columns:      # added 2026-12-07; an older file gains the column, nothing else changes
                db.execute("ALTER TABLE reports ADD COLUMN working TEXT NOT NULL DEFAULT ''")
            if "routed" not in columns:       # added 2026-12-13: whose Jeremy Cricket decided it is (host, security, owner)
                db.execute("ALTER TABLE reports ADD COLUMN routed TEXT NOT NULL DEFAULT ''")
            if "address" not in columns:      # added 2026-12-13: the connection it was sent from, for the security log
                db.execute("ALTER TABLE reports ADD COLUMN address TEXT NOT NULL DEFAULT ''")

            if "maintenance_symptom" not in columns:
                db.execute("ALTER TABLE reports ADD COLUMN maintenance_symptom TEXT NOT NULL DEFAULT ''")
            if "maintenance_scope" not in columns:
                db.execute("ALTER TABLE reports ADD COLUMN maintenance_scope TEXT NOT NULL DEFAULT ''")
            if "maintenance_delivered" not in columns:
                db.execute("ALTER TABLE reports ADD COLUMN maintenance_delivered INTEGER NOT NULL DEFAULT 0")
            db.execute("CREATE INDEX IF NOT EXISTS cricket_maintenance_pending ON reports(created) "
                       "WHERE maintenance_symptom<>'' AND maintenance_delivered=0")

    def undelivered_maintenance(self):
        with self._db() as db:
            return [dict(row) for row in db.execute(
                "SELECT id,created,maintenance_symptom,maintenance_scope FROM reports WHERE maintenance_symptom<>'' "
                "AND maintenance_delivered=0 ORDER BY created LIMIT 24")]

    def ack_maintenance(self, report_id):
        with self._db() as db:
            db.execute("UPDATE reports SET maintenance_delivered=1 WHERE id=? AND maintenance_symptom<>''",
                       (report_id,))

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        """One transaction: everything in it is written, or nothing is."""
        with self._lock:
            db = sqlite3.connect(self.path, timeout=10.0)
            db.row_factory = sqlite3.Row
            try:
                with db:
                    yield db
            finally:
                db.close()

    # ---- the security log -------------------------------------------------------------------------------------
    def flush_log(self) -> None:
        """Write every request not yet in the security log. A failed write is kept and tried again."""
        if self.log is None:
            return
        with self._db() as db:
            for row in db.execute("SELECT * FROM reports WHERE logged = 0 ORDER BY created").fetchall():
                try:
                    with using_address(row["address"]):      # the address it was sent from, even on a retried write
                        self.log("REQUEST_" + row["kind"].upper(), row["reporter"], row["concerning"] or None,
                                 f"request={row['id']}" + (f" incident={row['incident']}" if row["incident"] else "")
                                 + f" urgency={row['urgency']} room={row['room'] or '-'}"
                                 + f" sessions={'; '.join(json.loads(row['sessions'])) or '-'}")
                except Exception:
                    logger.exception("the security log did not accept request %s; it will be tried again", row["id"])
                    return
                db.execute("UPDATE reports SET logged = 1 WHERE id = ?", (row["id"],))

    def _note(self, action: str, actor: str, target: Optional[str], details: str) -> None:
        if self.log is None:
            return
        try:
            self.log(action, actor, target, details)
        except Exception:
            logger.exception("the security log did not accept %s", action)

    # ---- reading ----------------------------------------------------------------------------------------------
    @staticmethod
    def _row(db: sqlite3.Connection, report_id: str) -> sqlite3.Row:
        row = db.execute("SELECT * FROM reports WHERE id = ?", (str(report_id),)).fetchone()
        if row is None:
            raise CricketLineError(404, "There is no such report.")
        return row

    def _handles(self, row: sqlite3.Row, viewer: Viewer) -> bool:
        if row["reporter_key"] == viewer.user.casefold():
            return False
        if row["kind"] == TALK:
            return self.may_talk(row["id"], viewer.user, viewer.is_owner)
        if viewer.is_owner:
            return True
        if row["restricted"] or (row["concerning"] and row["concerning"].casefold() == viewer.user.casefold()):
            return False
        return viewer.may_handle(row["routed"] or row["kind"], row["room"])

    def _access(self, row: sqlite3.Row, viewer: Viewer) -> bool:
        """True when the viewer is answering someone else's report, False when it is their own. Anyone else is told it
        does not exist, so report numbers reveal nothing."""
        if row["reporter_key"] == viewer.user.casefold():
            return False
        if self._handles(row, viewer):
            return True
        raise CricketLineError(404, "There is no such report.")

    def _view(self, db: sqlite3.Connection, row: sqlite3.Row, viewer: Optional[Viewer]) -> Dict[str, Any]:
        """`viewer` set means the staff view; None is the sender's own view."""
        said = db.execute("SELECT at, from_user, from_name, from_staff, text FROM messages WHERE report_id = ? ORDER BY n",
                          (row["id"],)).fetchall()
        out: Dict[str, Any] = {
            "id": row["id"], "kind": row["kind"], "status": row["status"], "created": row["created"],
            "updated": row["updated"], "room": row["room"], "view": row["view"],
            "messages": [{"at": m["at"], "from": m["from_name"], "staff": bool(m["from_staff"]), "text": m["text"],
                          "cricket": m["from_user"] == MANUAL_SENDER} for m in said],
        }
        if row["maintenance_symptom"]:
            out["maintenance_symptom"] = row["maintenance_symptom"]
            out["maintenance_scope"] = row["maintenance_scope"]
            out["maintenance_delivered"] = bool(row["maintenance_delivered"])
        if viewer is not None:            # who sent it, who it concerns and what is related are for staff alone
            related = []
            if row["incident"]:
                related = [r["id"] for r in db.execute(
                    "SELECT * FROM reports WHERE incident = ? AND id != ? AND status != ? ORDER BY created",
                    (row["incident"], row["id"], CLOSED)) if self._handles(r, viewer)]
            out.update({"user": row["reporter"], "name": row["name"], "incident": row["incident"], "related": related,
                        "urgency": row["urgency"], "concerning": row["concerning"], "unclear": json.loads(row["unclear"]),
                        "sessions": json.loads(row["sessions"]), "waiting_since": row["waiting_since"],
                        "working": row["working"], "routed": row["routed"]})
        return out

    def answer_from_manual(self, report_id: str, cricket: str, text: str, title: str) -> None:
        """The person's own Cricket answers from the user manual (2026-12-08). Counts as answered; if they write back,
        it goes to people and they keep the place in line they had from the start. Not a turn on the desk."""
        self.answer_by_cricket(report_id, cricket, text, "CASE_MANUAL_ANSWER", f"manual={title[:80]}")

    def answer_by_cricket(self, report_id: str, cricket: str, text: str, action: str, detail: str) -> bool:
        """The person's own Cricket answers, from the manual or in a few words of its own (a greeting, a thanks).
        Answered the same way as a manual answer: if they write back, it goes to people."""
        now = self.clock()
        with self._db() as db:
            row = self._row(db, report_id)
            if row["status"] != WAITING:
                return False
            db.execute("INSERT INTO messages (report_id, at, from_user, from_name, from_staff, text) VALUES (?,?,?,?,?,?)",
                       (report_id, now, MANUAL_SENDER, str(cricket)[:40], 1, text))
            db.execute("UPDATE reports SET status = ?, updated = ?, working = '', protocol_answer = ? WHERE id = ?",
                       (ANSWERED, now, int(action == "CASE_PROTOCOL_ANSWER"), report_id))
        self._note(action, "cricket", row["concerning"] or None, f"request={report_id} {detail}")
        return True

    def route_to(self, report_id: str, kind: str, why: str) -> None:
        """Jeremy Cricket decided whose request this is (modules/jeremy_queue.route). From now on it is read by whoever
        answers that kind, and the owner. Only Help me and Ask for Jeremy are ever moved, and never one that names
        someone: those keep the rules they were sent under."""
        if kind not in KINDS:
            raise CricketLineError(400, "No such place to send it.")
        with self._db() as db:
            row = self._row(db, report_id)
            if row["kind"] not in ("help", "jeremy") or row["restricted"] or row["concerning"] or row["unclear"] != "[]":
                return
            db.execute("UPDATE reports SET routed = ? WHERE id = ?", (kind if kind != row["kind"] else "", report_id))
            if kind == "security" and row["urgency"] == SMALL:      # security starts important, as when sent as security
                db.execute("UPDATE reports SET urgency = ? WHERE id = ?", (IMPORTANT, report_id))
        self._note("CASE_ROUTED", "jeremy_cricket", None, f"request={report_id} to={kind} why={why[:120]}")

    def only_the_manual_answered(self, report_id: str) -> bool:
        """True while every answer so far came from the manual, and only one of them (so a second "still stuck"
        does not ping the hosts again)."""
        with self._db() as db:
            said = [m["from_user"] for m in db.execute(
                "SELECT from_user FROM messages WHERE report_id = ? AND from_staff = 1", (report_id,))]
            people = db.execute("SELECT COUNT(*) FROM messages WHERE report_id = ? AND from_staff = 0",
                                (report_id,)).fetchone()[0]
        # A Cricket that first asked which of two entries was meant, then answered, has answered twice
        # (modules/question_chooser.py); the person's next message is still the first that needs a person.
        return bool(said) and all(s == MANUAL_SENDER for s in said) and people == len(said) + 1

    def manual_only_and_not_written_back(self, report_id: str) -> bool:
        """Only the manual has answered, and the person has not written again since they asked."""
        with self._db() as db:
            said = [m["from_user"] for m in db.execute(
                "SELECT from_user FROM messages WHERE report_id = ? AND from_staff = 1", (report_id,))]
            people = db.execute("SELECT COUNT(*) FROM messages WHERE report_id = ? AND from_staff = 0",
                                (report_id,)).fetchone()[0]
        return bool(said) and all(s == MANUAL_SENDER for s in said) and people == len(said)

    def urgency_of(self, report_id: str) -> str:
        with self._db() as db:
            return self._row(db, report_id)["urgency"]

    def manual_miss(self, report_id: str, words: str) -> None:
        """A how-to question the manual could not answer, written down so the manual can grow (2026-12-08)."""
        self._note("CASE_MANUAL_MISS", "cricket", None, f"request={report_id} asked={' '.join(str(words).split())[:200]}")

    def get(self, report_id: str, viewer: Viewer) -> Dict[str, Any]:
        with self._db() as db:
            row = self._row(db, report_id)
            return self._view(db, row, viewer if self._access(row, viewer) else None)

    def mine(self, user: str) -> List[Dict[str, Any]]:
        with self._db() as db:
            key = user.casefold()
            rows = db.execute("SELECT * FROM reports WHERE reporter_key = ? AND status != ? ORDER BY updated DESC",
                              (key, CLOSED)).fetchall()
            rows += db.execute("SELECT * FROM reports WHERE reporter_key = ? AND status = ? ORDER BY updated DESC LIMIT ?",
                               (key, CLOSED, LIST_LIMIT)).fetchall()
            return [self._view(db, r, None) for r in rows]

    def desk(self, viewer: Viewer) -> List[Dict[str, Any]]:
        """Other people's reports this viewer may answer: waiting ones in the order to take them, then answered ones,
        then recently closed ones."""
        with self._db() as db:
            if not viewer.staff and db.execute("SELECT 1 FROM reports WHERE kind = ? LIMIT 1", (TALK,)).fetchone() is None:
                return []
            live = [r for r in db.execute("SELECT * FROM reports WHERE status != ? ORDER BY created", (CLOSED,))
                    if self._handles(r, viewer)]
            closed = [r for r in db.execute("SELECT * FROM reports WHERE status = ? ORDER BY updated DESC LIMIT 500",
                                            (CLOSED,)) if self._handles(r, viewer)][:LIST_LIMIT]
            last = db.execute("SELECT value FROM desk_state WHERE key = 'last_was_waited_small'").fetchone()
            waiting = [self._view(db, r, viewer) for r in live if r["status"] == WAITING]
            ordered = service_order(waiting, self.clock(), bool(last and last["value"] == "1"))
            return ordered + [self._view(db, r, viewer) for r in live if r["status"] != WAITING] \
                + [self._view(db, r, viewer) for r in closed]

    def about(self, report_id: str) -> Dict[str, Any]:
        with self._db() as db:
            row = self._row(db, report_id)
            return {"user": row["reporter"], "name": row["name"], "kind": row["kind"], "incident": row["incident"],
                    "room": row["room"], "concerning": row["concerning"], "urgency": row["urgency"],
                    "unclear": json.loads(row["unclear"])}

    def may_see(self, report_id: str, viewer: Viewer) -> bool:
        with self._db() as db:
            return self._handles(self._row(db, report_id), viewer)

    def incident_people(self, report_id: str) -> Optional[Dict[str, Any]]:
        """The open reports Jeremy Cricket linked with this one as the same problem: the incident, its kind and room,
        when the first came, and the different people who sent them, first sender first. None when it stands alone.
        For the investigation at three reports (modules/investigation.py)."""
        with self._db() as db:
            row = self._row(db, report_id)
            if not row["incident"]:
                return None
            rows = db.execute("SELECT reporter, kind, room, created FROM reports WHERE incident = ? AND status != ?"
                              " ORDER BY created", (row["incident"], CLOSED)).fetchall()
        people: Dict[str, str] = {}
        for r in rows:
            people.setdefault(r["reporter"].casefold(), r["reporter"])
        return {"incident": row["incident"], "kind": row["kind"], "room": row["room"],
                "first": rows[0]["created"] if rows else row["created"], "people": list(people.values())}

    # ---- writing ----------------------------------------------------------------------------------------------
    def open(self, user: str, name: str, kind: Any, text: Any, room: Any = "", view: Any = "", request_id: Any = "",
             *, concerning: str = "", unclear: Sequence[str] = (), restricted: bool = False,
             sessions: Sequence[str] = (), private_dialogue: bool = False, maintenance_symptom: str = "", maintenance_scope: str = "") -> Dict[str, Any]:
        """A person tells their Cricket something. Returns {"report": their view, "new": bool, "grouped": count}.
        The same `request_id` sent twice (a retry after a dropped connection) is one report, not two."""
        if kind not in KINDS:
            raise CricketLineError(400, "Choose help, Jeremy, whoever is in charge, the owner, a password, security or maintenance.")
        text = _text(text)
        if kind == "maintenance":
            from .jeeves_maintenance import AUDIO_DESK_REF, SYMPTOMS
            if not isinstance(maintenance_symptom, str) or maintenance_symptom not in SYMPTOMS:
                raise CricketLineError(400, "Choose a supported system symptom.")
            signal = SYMPTOMS[maintenance_symptom]
            if signal.dependency == "program_audio":
                if not isinstance(maintenance_scope, str) or not AUDIO_DESK_REF.fullmatch(maintenance_scope):
                    raise CricketLineError(400, "Enter the affected audio desk’s maintenance code.")
            elif maintenance_scope:
                raise CricketLineError(400, "A bridge flag does not take an audio desk code.")
            urgency = signal.priority
        elif maintenance_symptom or maintenance_scope:
            raise CricketLineError(400, "A maintenance symptom requires a maintenance report.")
        else:
            urgency = SMALL if private_dialogue else first_urgency(kind, text)
        request_id = request_id if isinstance(request_id, str) and _ID.fullmatch(request_id) else ""
        room, view = (str(v or "")[:80] if isinstance(v, str) else "" for v in (room, view))
        key, now = user.casefold(), self.clock()
        with self._db() as db:
            if request_id:
                old = db.execute("SELECT * FROM reports WHERE reporter_key = ? AND request_id = ?", (key, request_id)).fetchone()
                if old is not None:
                    if (old["maintenance_symptom"], old["maintenance_scope"]) != (maintenance_symptom, maintenance_scope):
                        raise CricketLineError(409, "This request already identifies a different maintenance flag.")
                    return {"report": self._view(db, old, None), "new": False, "grouped": 0}
            security = kind == "security"
            same_queue = "kind = 'security'" if security else "kind NOT IN ('security', 'talk')"
            count = db.execute(f"SELECT COUNT(*) FROM reports WHERE reporter_key = ? AND status != ? AND {same_queue}",
                               (key, CLOSED)).fetchone()[0]
            if security:
                count = max(count, db.execute("SELECT COUNT(*) FROM reports WHERE reporter_key = ? AND kind = 'security'"
                                              " AND created >= ?", (key, now - SECURITY_WINDOW)).fetchone()[0])
            if count >= (MAX_OPEN_SECURITY if security else MAX_OPEN):
                raise CricketLineError(429, "You already have several open. Add to one of those." if security else
                                       "You already have several open. Add to one of those, or close one.")
            if not security:
                last = db.execute("SELECT MAX(created) FROM reports WHERE reporter_key = ? AND kind != 'talk'",
                                  (key,)).fetchone()[0]
                if last is not None and now - last < MIN_GAP:
                    raise CricketLineError(429, "One moment, then send that again.")
            report_id = "C-" + secrets.token_hex(6)
            db.execute("INSERT INTO reports (id, reporter_key, reporter, name, kind, room, view, status, created, updated,"
                       " waiting_since, urgency, concerning, unclear, restricted, sessions, request_id, address, maintenance_symptom, maintenance_scope)"
                       " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (report_id, key, user, str(name or user)[:40], kind, room, view, WAITING, now, now, now,
                        urgency, concerning, json.dumps(list(unclear)[:10]),
                        int(restricted or private_dialogue),
                        json.dumps(list(sessions)[:20]), request_id, current_address(), maintenance_symptom, maintenance_scope))
            db.execute("INSERT INTO messages (report_id, at, from_user, from_name, from_staff, text) VALUES (?,?,?,?,0,?)",
                       (report_id, now, user, str(name or user)[:40], text))
            grouped = 0 if private_dialogue or maintenance_symptom else self._relate(db, report_id, key, kind, text, now)
            made = {"report": self._view(db, self._row(db, report_id), None), "new": True, "grouped": grouped}
        self.flush_log()
        return made

    def open_talk(self, user: str, name: str, room: str = "") -> str:
        """Open the private conversation for a talking-to. It starts empty; either side may write first."""
        report_id, now = "C-" + secrets.token_hex(6), self.clock()
        with self._db() as db:
            db.execute("INSERT INTO reports (id, reporter_key, reporter, name, kind, room, view, status, created, updated,"
                       " waiting_since, urgency, logged) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)",
                       (report_id, user.casefold(), user, str(name or user)[:40], TALK, str(room or "")[:80], "",
                        WAITING, now, now, now, IMPORTANT))          # the waiting room itself is in the security log
        return report_id

    def end_talk(self, report_id: str, by: str) -> None:
        """The talking-to is over: its conversation is kept, closed."""
        with self._db() as db:
            db.execute("UPDATE reports SET status = ?, updated = ?, closed_by = ? WHERE id = ? AND kind = ?",
                       (CLOSED, self.clock(), by, report_id, TALK))

    def _relate(self, db: sqlite3.Connection, report_id: str, key: str, kind: str, text: str, now: float) -> int:
        """Jeremy Cricket's pattern spotting, for help and security reports. Reports are only linked with others of
        the same kind. Returns how many open reports are now linked with this one, itself included (0 when alone)."""
        if kind not in ("help", "security"):
            return 0
        others = db.execute(
            "SELECT r.id, r.incident, m.text FROM reports r JOIN messages m ON m.n ="
            " (SELECT MIN(n) FROM messages WHERE report_id = r.id)"
            " WHERE r.kind = ? AND r.status != ? AND r.id != ? AND r.reporter_key != ? AND r.created >= ?"
            " ORDER BY r.created", (kind, CLOSED, report_id, key, now - RELATED_WINDOW)).fetchall()
        match = next((o for o in others if looks_alike(text, o["text"])), None)
        if match is None:
            return 0
        incident = match["incident"] or "I-" + secrets.token_hex(4)
        if not match["incident"]:                     # the earlier one gains the number: note that in the log too
            db.execute("UPDATE reports SET logged = 0 WHERE id = ?", (match["id"],))
        db.execute("UPDATE reports SET incident = ? WHERE id IN (?, ?)", (incident, match["id"], report_id))
        return db.execute("SELECT COUNT(*) FROM reports WHERE incident = ? AND status != ?", (incident, CLOSED)).fetchone()[0]

    def reply(self, report_id: str, viewer: Viewer, name: str, text: Any, to_group: bool = False,
              hold: bool = False) -> List[str]:
        """Add a message. Staff may send one answer to every open report linked with this one that they may handle;
        each person gets it in their own private report and learns nothing about the others.

        Changed 2026-12-07 (Josie's GO, 21:42):
        - `hold` is staff's "Still working on it": the message goes to the person, and the report stays waiting in
          the same place in line. Without it a staff message counts as answered.
        - A person writing back keeps the place in line they first had; their wait is never restarted.
        - Words in a person's later message can raise how urgent it is, never lower it. Staff can still change it."""
        text = _text(text)
        now = self.clock()
        user = viewer.user
        raised: List[Tuple[str, str, Optional[str]]] = []
        with self._db() as db:
            row = self._row(db, report_id)
            staff = self._access(row, viewer)
            if row["status"] == CLOSED:
                raise CricketLineError(409, "That one is closed. Send a new one.")
            if hold and not staff:
                raise CricketLineError(403, "Only staff can say they are still working on it.")
            rows = [row]
            if to_group:
                if not staff:
                    raise CricketLineError(403, "Only staff can answer several people at once.")
                if row["incident"]:
                    rows += [r for r in db.execute("SELECT * FROM reports WHERE incident = ? AND id != ? AND status != ?",
                                                   (row["incident"], row["id"], CLOSED)) if self._handles(r, viewer)]
            for target in rows:
                if db.execute("SELECT COUNT(*) FROM messages WHERE report_id = ?", (target["id"],)).fetchone()[0] >= MAX_MESSAGES:
                    raise CricketLineError(429, "This conversation is full. Close it and start a new one.")
                db.execute("INSERT INTO messages (report_id, at, from_user, from_name, from_staff, text) VALUES (?,?,?,?,?,?)",
                           (target["id"], now, user, str(name or user)[:40], int(staff), text))
                if staff and hold:
                    db.execute("UPDATE reports SET status = ?, updated = ?, working = ?, closed_by = '' WHERE id = ?",
                               (WAITING, now, str(name or user)[:40], target["id"]))
                elif staff:
                    db.execute("UPDATE reports SET status = ?, updated = ?, working = '', closed_by = '' WHERE id = ?",
                               (ANSWERED, now, target["id"]))
                else:
                    urgency = target["urgency"]
                    said = first_urgency(target["kind"], text)
                    if _RANK.get(said, 2) < _RANK.get(urgency, 2):
                        urgency = said
                        raised.append((target["id"], said, target["concerning"] or None))
                    db.execute("UPDATE reports SET status = ?, updated = ?, urgency = ?, closed_by = '' WHERE id = ?",
                               (WAITING, now, urgency, target["id"]))
            if staff and not hold and row["status"] == WAITING and row["urgency"] != CRITICAL:   # whose turn was that?
                waited_small = row["urgency"] == SMALL and now - row["waiting_since"] >= AGED_AFTER
                if waited_small or row["urgency"] == IMPORTANT:
                    db.execute("INSERT INTO desk_state VALUES ('last_was_waited_small', ?)"
                               " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (str(int(waited_small)),))
            written = [t["id"] for t in rows]
        for rid, urgency, concerning in raised:
            self._note("CASE_URGENCY", "system", concerning, f"request={rid} urgency={urgency} from=their own words")
        if staff and hold:
            for rid in written:
                self._note("CASE_STILL_WORKING", user, row["concerning"] or None, f"request={rid}")
        return written

    def close(self, report_id: str, viewer: Viewer) -> None:
        with self._db() as db:
            row = self._row(db, report_id)
            self._access(row, viewer)
            if row["status"] == CLOSED:
                return
            if row["kind"] == TALK:
                raise CricketLineError(409, "A talking-to ends when they are let in or let go.")
            db.execute("UPDATE reports SET status = ?, updated = ?, closed_by = ? WHERE id = ?",
                       (CLOSED, self.clock(), viewer.user, row["id"]))
        self._note("CASE_CLOSED", viewer.user, row["concerning"] or None, f"request={report_id}")

    def mark(self, report_id: str, viewer: Viewer, *, urgency: Any = None, concerning: Optional[str] = None,
             restricted: bool = False) -> None:
        """Staff correct how urgent a report is, or record who it concerns."""
        with self._db() as db:
            row = self._row(db, report_id)
            if not self._access(row, viewer):
                raise CricketLineError(403, "Only staff can change that.")
            if urgency is not None:
                if urgency not in URGENCIES:
                    raise CricketLineError(400, "Urgency is critical, important or small.")
                db.execute("UPDATE reports SET urgency = ? WHERE id = ?", (urgency, report_id))
            if concerning is not None:
                db.execute("UPDATE reports SET concerning = ?, unclear = '[]', restricted = ? WHERE id = ?",
                           (concerning, int(restricted), report_id))
        if urgency is not None:
            self._note("CASE_URGENCY", viewer.user, row["concerning"] or None, f"request={report_id} urgency={urgency}")
        if concerning is not None:
            self._note("REQUEST_ABOUT", viewer.user, concerning or None, f"request={report_id}")


@dataclass
class LineHost:
    """What the host program supplies. Every answer comes from the server's own records, never from the page."""
    viewer: Callable[[Dict[str, Any]], Viewer]
    may_send: Callable[[str, str], Optional[str]]           # why this person may not start a report, or None
    barred: Callable[[str], bool]                           # True for someone who may not write at all (booted)
    name_of: Callable[[str], Awaitable[str]]
    people: Callable[[], Awaitable[List[Tuple[str, Sequence[str]]]]]   # (account, names it goes by)
    senior: Callable[[str], Awaitable[bool]]                # owner, moderator account or position holder
    in_charge: Callable[[str], Dict[str, Any]]              # room -> {"title", "users", "sessions"}
    on_change: Callable[[str, str, Dict[str, Any]], Awaitable[None]]
    # room -> (session id, session name) of the session a person there is in; None for the standing everyday one
    session_here: Optional[Callable[[str], Optional[Tuple[str, str]]]] = None
    # an item just went into Jeremy's intake: Jeremy takes his first look and says so on the host line
    on_jeremy: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None
    # one line into Jeremy's case memory when an intake item is done
    record_case: Optional[Callable[[str, Dict[str, Any]], Awaitable[Any]]] = None
    # Jeremy's case memory (modules/jeremy_cases.JeremyCases): tries, results and odds
    cases: Any = None
    # cases inside each person's own book (modules/person_cases.PersonCases): what helped this person, so their
    # Cricket does not offer them again a manual entry that did not get them there
    person_cases: Any = None
    # Jeremy's protocols (modules/jeremy_protocols.py): his SystemMemory, read when a rule question reaches him
    protocols: Any = None
    consult_alex_dialogue: Optional[Callable[[str, str, str, bool], Awaitable[Dict[str, Any]]]] = None


async def deliver_intake_result(cases, intake, item, record_case):
    """Reconcile the intake and acknowledge the case note only after it is saved."""
    item = await asyncio.to_thread(cases.reconcile_intake, intake, item)
    try_id = item["done_try"]
    if try_id is None or not cases.pending_intake_note(item["id"], try_id):
        return item
    if record_case is not None:
        from .jeremy_queue import case_line
        try:
            await record_case(case_line(item), item)
        except Exception:
            cases.defer_intake(item["id"])
            logger.exception("Jeremy's case memory could not save the case note for %s", item["id"])
            return item
    cases.finish_intake_note(item["id"], try_id)
    return item


async def recover_intake_results(cases, intake, record_case) -> None:
    """Drain a bounded batch, isolating a stalled item from unrelated work."""
    for item_id in await asyncio.to_thread(cases.pending_intakes):
        try:
            item = await asyncio.to_thread(intake.get, item_id)
            if item is None:
                cases.defer_intake(item_id)
                logger.warning("Jeremy has a recovery receipt for missing intake item %s", item_id)
                continue
            await deliver_intake_result(cases, intake, item, record_case)
        except Exception:
            logger.exception("Jeremy could not reconcile intake item %s", item_id)
            try:
                cases.defer_intake(item_id)
            except Exception:
                logger.exception("Jeremy could not defer the intake receipt for %s", item_id)


def intake_summary(kind: str, why: str) -> str:
    """The line For Jeremy shows for a request Jeremy Cricket passed to Jeremy. Only the first letter is raised, so
    "asked for Jeremy" keeps his name ("Asked for Jeremy", not "Asked for jeremy")."""
    words = KIND_WORDS.get(kind, kind)
    return f"{words[:1].upper()}{words[1:]}; Jeremy Cricket's reading: {why}."


def went_to(kind: str, title: str) -> str:
    """What the sender is told about where it went. `title` is who is in charge ("owner", "director", "host")."""
    lead = "" if title == "owner" else title
    return {
        "help": f"The {lead} and the owner can read it." if lead else "The owner can read it.",
        # Shown only when Jeremy's intake is not running; otherwise Jeremy Cricket passes it to his intake.
        "jeremy": "It is for Jeremy. His intake is not running right now, so it went to "
                  + (f"the {lead} and the owner." if lead else "the owner."),
        "host": f"Sent to the {lead}. The owner can read it too." if lead else "Sent to the owner.",
        "owner": "Sent to the owner.",
        "password": "Sent to the owner. Never type a password here.",
        "security": "Sent to security and the owner.",
        "maintenance": "The owner can read your report.",
    }[kind]


def create_cricket_router(line: CricketLine, host: LineHost, manual: Optional[CricketManual] = None,
                          roster: Any = None, places: Any = None, intake: Any = None,
                          door_for: Optional[Callable[[str, Optional[str], str], str]] = None,
                          investigate: Optional[Callable[[str], Awaitable[Any]]] = None, maintenance=None) -> APIRouter:
    """``roster`` (modules/cricket_roster.CricketRoster) issues each person their own Cricket for the session they are
    in; ``places`` (modules/manual_map.ManualMap) is the manual's machine copy, for Show me and Take me there. Both are
    optional, so the line keeps working on its own.

    A Cricket has the same permissions as the user it is assigned to (the user, 2026-12-13), no more: everything it
    does goes through that user's own sign-in, and ``door_for(user, role, room)`` ("in", "knock" or "closed") tells
    it, before Take me there, whether that user may walk into the room the manual names.

    ``investigate(report_id)`` is called when a new report is linked with others as the same problem; it opens the
    investigation once three different people have sent one (modules/investigation.py)."""
    router = APIRouter(prefix="/api/cricket", tags=["cricket"])
    from .jeeves_maintenance import SYMPTOMS, TARGETS, IncidentChanged

    router.line = line  # type: ignore[attr-defined]
    manual = manual or CricketManual()
    router.manual = manual  # type: ignore[attr-defined]
    router.roster = roster  # type: ignore[attr-defined]
    router.places = places  # type: ignore[attr-defined]
    def with_door(found: Optional[Dict[str, Any]], identity: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """The user's own door at the room the manual names: the Cricket never offers to go where they can't."""
        if found is None or not found.get("room") or door_for is None:
            return found
        try:
            door = door_for(identity["user_id"], identity.get("role"), found["room"])
        except Exception:
            door = "closed"                                        # if it can't be told, don't offer the walk
        return dict(found, door=door)

    network = None
    if roster is not None:
        from .cricket_network import CricketNetwork
        from .cricket_roster import small_talk

        async def what_the_cricket_knows(binding, question: str) -> Dict[str, Any]:
            # Only the manual and the Cricket's own few words. No private memory, no AI: an answer it does not have
            # goes to a person (Jeremy Cricket's queue), never to a guess.
            mine = asked.get(binding.binding_id, {})
            said = small_talk(question, mine.get("name", "your Cricket"), seed=mine.get("seed", ""))
            if said:
                return {"local_answer": said, "source_ids": ["talk"]}
            found = manual.answer(question, seed=mine.get("seed", ""), voice=mine.get("voice"), skip=mine.get("skip"))
            if found:
                return {"local_answer": found["text"], "source_ids": ["manual:" + found["title"]]}
            return {"source_ids": []}

        asked: Dict[str, Dict[str, Any]] = {}               # per binding, for the one consultation under way
        network = CricketNetwork(resolve=roster.binding, context=what_the_cricket_knows)
    router.network = network  # type: ignore[attr-defined]

    def session_of(room: str) -> Tuple[str, str]:
        found = host.session_here(room[:80]) if host.session_here else None
        if found:
            return found
        from .cricket_roster import STANDING, STANDING_NAME
        return STANDING, STANDING_NAME

    async def issue(user: str, room: str) -> Optional[Dict[str, Any]]:
        if roster is None:
            return None
        try:
            name = cricket_name(await host.name_of(user))
            sid, sname = session_of(room)
            return roster.issue(user, name, sid, sname)
        except Exception:                                   # a broken cartridge must not take the private line down
            logger.exception("Could not issue a Cricket")
            return None

    async def consult(user: str, cricket: Dict[str, Any], words: str, seed: str,
                      skip: Optional[Callable[[str], bool]] = None) -> Optional[Dict[str, Any]]:
        """The person's own Cricket answers, through the network (its binding is checked first), or None."""
        if network is None or not cricket:
            return None
        asked[cricket["binding_id"]] = {"name": cricket["name"], "seed": seed, "voice": cricket.get("voice"),
                                        "skip": skip}
        try:
            guidance = await network.consult(user, cricket["binding_id"], words)
        except (PermissionError, ValueError):
            return None
        finally:
            asked.pop(cricket["binding_id"], None)
        if guidance.status != "local_guidance" or not guidance.text:
            return None
        source = guidance.source_ids[0] if guidance.source_ids else ""
        return {"text": guidance.text, "title": source[len("manual:"):] if source.startswith("manual:") else "",
                "talk": source == "talk"}

    async def jeremy_cricket_reads(user: str, rid: str, kind: str, words: str, title: str, *,
                                       private_dialogue: bool = False) -> Optional[Dict[str, Any]]:
        """Jeremy Cricket reads a request the person's own Cricket could not answer and decides whose it is
        (modules/jeremy_queue.route): the host, security, the owner or Jeremy. A request for Jeremy goes into his
        intake (with a crash still on the help desk, so people answer at once). Returns where it went, or None."""
        from .jeremy_queue import JEREMY, route
        try:
            decided = ((JEREMY, "the owner explicitly requested a private script consult") if private_dialogue
                       else route(kind, words, line.urgency_of(rid)))
        except Exception:
            logger.exception("Jeremy Cricket could not read request %s", rid)
            return None
        if decided is None:
            return None
        to, why = decided
        if to != JEREMY:
            line.route_to(rid, to, why)
            told = {"host": "Jeremy Cricket sent it to whoever is in charge. The owner can read it too.",
                    "security": "Jeremy Cricket sent it to security. The owner can read it too.",
                    "owner": "Jeremy Cricket sent it to the owner."}[to]
            return {"to": to, "told": told}
        if intake is None:
            return None
        from .jeremy_queue import CRICKET_REQUEST_SOURCE
        item = intake.raise_item("jeremy_cricket", f"request {rid}", line.urgency_of(rid),
                                 intake_summary(kind, why), rid, report_source=CRICKET_REQUEST_SOURCE)
        if (item.get("new") or item.get("urgency_raised") or item.get("summary_changed") or item.get("report_added")) and host.on_jeremy is not None:
            try:
                await host.on_jeremy({**item, "private_dialogue": True} if private_dialogue else item)
            except Exception:
                logger.exception("Jeremy did not take his first look at %s", item["id"])
        lead = "" if title == "owner" else title
        also = went_to("help", title) if kind == "help" else \
            (f"The {lead} and the owner can read it too." if lead else "The owner can read it too.")
        return {"to": JEREMY, "told": "Jeremy Cricket passed it to Jeremy. " + also, "item_id": item["id"]}

    # ---- A rule question that reaches Jeremy is answered from his protocols (2026-12-15) ---------------------------
    # The rule as he holds it, with no model, and the answer kept as a try in his case memory and the person's own book.
    # It counts as answered: writing back is a "didn't work" and sends it where Jeremy Cricket would have sent it;
    # Recover only from the authorized report and its own original attempt.
    def protocol_answer(report: Dict[str, Any]) -> bool:
        with line._db() as db:
            marker = line._row(db, report["id"])["protocol_answer"]
        if marker is not None:
            return bool(marker)
        if host.cases is None:
            return False
        case = host.cases.find("cricket", report["id"])
        return any(t["action"] == "protocol" and t["by"] == "jeremy"
                   for t in (case or {}).get("tries", []))

    async def jeremy_answers_rule(user: str, rid: str, kind: str, words: str, title: str) -> Optional[Dict[str, Any]]:
        """Only Help me and Ask for Jeremy, never a crash, and never one Jeremy Cricket would send to the host, security
        or the owner (a ban appeal stays the owner's). Returns what the person is told, or None."""
        if host.protocols is None or kind not in ("help", "jeremy"):
            return None
        from .jeremy_cases import UNKNOWN, course_key
        from .jeremy_protocols import (answer_text, held_rule, protocol_course, protocol_situation,
                                       rule_question)
        from .jeremy_queue import JEREMY, route
        urgency = line.urgency_of(rid)
        if urgency == CRITICAL:
            return None
        decided = route(kind, words, urgency)
        if decided is not None and decided[0] != JEREMY:
            return None
        topic = rule_question(words)
        rule = await held_rule(host.protocols, topic)
        if rule is None:
            return None
        situation, course = protocol_situation(topic), protocol_course(rule["content"])
        if host.person_cases is not None and course_key(course) in host.person_cases.failed_for(user):
            return None                                # it did not get this person there before: a person instead
        if not line.answer_by_cricket(rid, "Jeremy", answer_text(rule), "CASE_PROTOCOL_ANSWER", f"protocol={topic}"):
            return None
        if host.cases is not None:
            try:
                case = host.cases.open_case("cricket", rid, situation,
                                            incident_source="cricket_request", incident_ref=rid)
                host.cases.record_try(case["id"], course, UNKNOWN, "", "jeremy", action="protocol",
                                      actor="system:jeremy")
            except Exception:
                logger.exception("Jeremy's case memory did not take the rule answer to %s", rid)
        if host.person_cases is not None:
            try:
                host.person_cases.tried(user, situation, course, rid)
            except Exception:
                logger.exception("The person's own book did not take the rule answer to %s", rid)
        return {"topic": topic, "told": "Jeremy answered from the rules he holds. Write back if you still need a person."}

    # ---- "Did that get you there?" (cricket_manual.CLOSER) becomes a result in Jeremy's case memory --------------
    # The blueprint (section 9.2): "Its answer should be recorded as an outcome." Writing back for a person means the
    # manual's entry did not get them there; closing it themselves without writing back means it did. Silence stays
    # "not known". Only the entry's title is kept, never the question.
    def manual_tried(rid: str, title: str) -> None:
        from .jeremy_cases import UNKNOWN, manual_course, manual_situation
        if host.cases is not None:
            try:
                case = host.cases.open_case("cricket", rid, manual_situation(title),
                                            incident_source="cricket_request", incident_ref=rid)
                host.cases.record_try(case["id"], manual_course(title), UNKNOWN, "", "cricket", action="manual_entry",
                                      actor="system:cricket")
            except Exception:
                logger.exception("Jeremy's case memory did not take the manual answer to %s", rid)
        if host.person_cases is not None:              # the same try, in the person's own book
            try:
                host.person_cases.tried(line.about(rid)["user"], manual_situation(title), manual_course(title), rid)
            except Exception:
                logger.exception("The person's own book did not take the manual answer to %s", rid)

    def manual_result(rid: str, result: str, how: str) -> None:
        case = None
        if host.cases is not None:
            try:
                case = host.cases.find("cricket", rid)
                pending = [t for t in (case or {}).get("tries", []) if t["result"] == "unknown"]
                if pending:
                    host.cases.settle(pending[-1]["id"], result, how)
            except Exception:
                logger.exception("Jeremy's case memory did not take the result for %s", rid)
        if host.person_cases is not None and case and case.get("tries"):
            try:
                from .jeremy_cases import manual_situation
                course = case["tries"][-1]["course"]
                if course.startswith("the manual's entry “"):
                    situation = manual_situation(course[len("the manual's entry “"):-1])
                else:                                  # one of Jeremy's protocols: the case says which
                    situation = case["situation"]
                host.person_cases.result(line.about(rid)["user"], situation, course, result, rid, how)
            except Exception:
                logger.exception("The person's own book did not take the result for %s", rid)

    def not_again_for(user: str) -> Optional[Callable[[str], bool]]:
        """Entries that did not get this person there before, from their own book: not offered to them again."""
        if host.person_cases is None:
            return None
        from .jeremy_cases import course_key, manual_course
        failed = host.person_cases.failed_for(user)
        return (lambda title: course_key(manual_course(title)) in failed) if failed else None

    # The one question chooser (modules/question_chooser.py, blueprint 9.4): when two manual entries answer about as
    # well, the Cricket asks which one is meant, and the person's answer picks the entry. Kept in memory only: after a
    # restart an unanswered question simply goes to a person, as before.
    clarifying: Dict[str, Dict[str, Any]] = {}

    def ask_which(rid: str, words: str, skip: Optional[Callable[[str], bool]]) -> Optional[str]:
        from .question_chooser import Possibility, choose
        found, tie = manual.find_or_tie(words, skip)
        if found is not None or tie is None:
            return None
        a, b = tie.titles
        chosen = choose([Possibility(a, tie.scores[0]), Possibility(b, tie.scores[1])], said=words,
                        ask_between="Is it “{a}” you're after, or “{b}”")
        if not chosen["ask"]:
            return None
        clarifying[rid] = {"options": [a, b], "why": chosen["why"]}
        return (f"{chosen['question']} Both are in the manual. Just say which, and I'll show you that one. "
                "If it's neither, say so and I'll find someone who can sort it out.")

    def person(identity: Dict[str, Any]) -> tuple:
        # 403, not 401: a page that is not signed in must not be bounced to the login screen for having a Cricket on it
        if not identity.get("authenticated"):
            raise HTTPException(403, "Sign in first: a private line needs to know who you are.")
        return str(identity["user_id"]), str(identity.get("role") or "guest")

    def writer(identity: Dict[str, Any]) -> tuple:
        user, role = person(identity)
        if host.barred(user):
            raise HTTPException(403, "You can't send from here.")
        return user, role

    async def body_of(request: Request) -> Dict[str, Any]:
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "body must be JSON") from None
        if not isinstance(body, dict):
            raise HTTPException(400, "body must be an object")
        return body

    def refused(exc: CricketLineError) -> HTTPException:
        return HTTPException(exc.status, exc.message)

    def desk_viewer(identity: Dict[str, Any]) -> Viewer:
        viewer = host.viewer(identity)
        return Viewer(viewer.user) if host.barred(viewer.user) else viewer      # a booted person holds nothing

    @router.get("")
    async def read(room: str = "", identity: Dict[str, Any] = Depends(current_identity)):
        user, role = person(identity)
        name = await host.name_of(user)
        viewer = desk_viewer(identity)
        line.flush_log()
        charge = host.in_charge(room[:80])
        desk = line.desk(viewer)
        mine = await issue(user, room)
        issued = None if mine is None else {"session": mine["session_name"], "greeting": mine["greeting"],
                                            "skills": mine["skills"], "new": mine["new"]}
        return {"ok": True, "user": user, "name": name, "cricket": cricket_name(name), "staff": viewer.staff or bool(desk),
                "maintenance_symptoms": {key: {"title": symptom.title, "desk": symptom.dependency == "program_audio"}
                                         for key, symptom in SYMPTOMS.items()} if maintenance else {},
                "in_charge": charge["title"], "cannot_send": host.may_send(user, role),
                "mine": line.mine(user), "desk": desk, "issued": issued,
                "jeremy": [with_library(i) for i in intake.items()] if intake is not None and viewer.is_owner else None}

    @router.post("/reports")
    async def report(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        user, role = writer(identity)
        body = await body_of(request)
        why = host.may_send(user, role)
        if why:
            raise HTTPException(403, why)
        room = body.get("room") if isinstance(body.get("room"), str) else ""
        words = body.get("text") if isinstance(body.get("text"), str) else ""
        symptom, maintenance_scope = "", ""
        if body.get("kind") == "maintenance":
            if maintenance is None:
                raise HTTPException(503, "Maintenance is unavailable.")
            symptom = body.get("maintenance_symptom")
            maintenance_scope = body.get("maintenance_scope", "")
            if not isinstance(symptom, str) or symptom not in SYMPTOMS:
                raise HTTPException(400, "Choose a supported system symptom.")
            if not isinstance(maintenance_scope, str):
                raise HTTPException(400, "Use the audio desk’s maintenance code.")
        cards_only = words.lower().startswith("dialogue cards:")
        dialogue_prefix = "dialogue cards:" if cards_only else "dialogue consult:"
        dialogue = body.get("kind") == "jeremy" and words.lower().startswith(dialogue_prefix)
        if dialogue and not desk_viewer(identity).is_owner:
            raise HTTPException(403, "Only the owner can ask Jeremy for a dialogue consult.")
        if dialogue and not words[len(dialogue_prefix):].strip():
            raise HTTPException(400, "Add a fictional scene brief after the dialogue prefix.")
        named = [] if dialogue else people_named(words, await host.people(), user)
        concerning = named[0] if len(named) == 1 else ""
        charge = host.in_charge(room[:80])
        # naming anyone who helps run things sends it to the owner alone, however many people the words name
        senior_named = False
        for one in named:
            if await host.senior(one):
                senior_named = True
        try:
            made = line.open(user, await host.name_of(user), body.get("kind"), body.get("text"), room, body.get("view"),
                             body.get("request_id"), concerning=concerning, unclear=named if len(named) > 1 else (),
                             restricted=senior_named, sessions=charge["sessions"], private_dialogue=dialogue,
                             maintenance_symptom=symptom, maintenance_scope=maintenance_scope)
        except CricketLineError as exc:
            raise refused(exc) from None
        told = went_to(made["report"]["kind"], charge["title"])
        if senior_named and made["report"]["kind"] not in ("owner", "password"):
            told = "Sent to the owner only, because of who it names."
        manual_title = ""
        rid = made["report"]["id"]
        if symptom and not made["report"]["maintenance_delivered"]:
            try:
                await maintenance.accept(rid, symptom, maintenance_scope, made["report"]["created"])
                await asyncio.to_thread(line.ack_maintenance, rid)
                made["report"] = line.get(rid, Viewer(user))
            except Exception:
                logger.exception("Maintenance report %s awaits delivery", rid)
        if symptom:
            told = ("Your Cricket flagged Jeeves and reported the symptom to Jeremy Cricket."
                    if made["report"]["maintenance_delivered"] else
                    "Your report is saved. The maintenance flag is waiting for delivery.")
        # "How do I" goes to the manual first (Josie, 2026-12-04 and 2026-12-08). Never a crash, never a report that
        # names someone, never anything but Help me.
        place = None
        answered = False
        if made["new"] and made["report"]["kind"] == "help" and not named and line.urgency_of(rid) == SMALL:
            mine = await issue(user, room)
            skip = not_again_for(user)
            said = await consult(user, mine, words, rid, skip) if mine else None
            if said is None and mine is None:                # no roster: the manual directly, as before
                found = manual.answer(words, seed=rid, skip=skip)
                said = {"text": found["text"], "title": found["title"], "talk": False} if found else None
            which = ask_which(rid, words, skip) if said is None else None
            if which:
                line.answer_by_cricket(rid, mine["name"] if mine else cricket_name(await host.name_of(user)), which,
                                       "CASE_CRICKET_CLARIFY", "asked which manual entry")
                made["report"] = line.get(rid, Viewer(user))
                answered = True
                told = "Your Cricket asked which part of the manual you mean. Write back to say."
            elif said and said["talk"]:
                line.answer_by_cricket(rid, mine["name"], said["text"], "CASE_CRICKET_TALK", "talk")
                made["report"] = line.get(rid, Viewer(user))
                answered = True
                told = "Your Cricket answered. Write back if you need a person."
            elif said:
                line.answer_from_manual(rid, cricket_name(await host.name_of(user)), said["text"], said["title"])
                made["report"] = line.get(rid, Viewer(user))
                manual_tried(rid, said["title"])
                manual_title = said["title"]
                answered = True
                place = with_door(places.place(said["title"]), identity) if places is not None else None
                told = "Your Cricket found it in the manual. Write back if you still need a person."
            elif is_how_to(words):
                line.manual_miss(rid, words)
            if skip is not None and not answered:
                plain = manual.find(words)
                if plain is not None and skip(plain.piece.title):
                    told += (f" Your Cricket didn't offer “{plain.piece.title}” again, because it didn't get you "
                             "there last time.")
        routed = None
        rule_answer = None
        if made["new"] and not answered and not named and not senior_named and not dialogue:
            rule_answer = await jeremy_answers_rule(user, rid, made["report"]["kind"], words, charge["title"])
            if rule_answer is not None:
                answered = True
                told = rule_answer["told"]
                made["report"] = line.get(rid, Viewer(user))
        if made["new"] and not answered and not named and not senior_named:
            routed = await jeremy_cricket_reads(user, rid, made["report"]["kind"], words, charge["title"],
                                                  private_dialogue=dialogue)
            if routed is not None:
                told = routed["told"]
                made["report"] = line.get(rid, Viewer(user))
        dialogue_result = None
        if dialogue and routed and routed["to"] == "jeremy":
            dialogue_result = {"status": "unavailable"}
            if host.consult_alex_dialogue is not None:
                try:
                    result = await host.consult_alex_dialogue(
                        user, rid, words[len(dialogue_prefix):].strip(), cards_only)
                    evidence = {k: result[k] for k in ("input_kind", "eq_model", "peq") if k in result}
                    dialogue_result.update(stage=result.get("stage", "model"), **evidence)
                    reply = str(result.get("reply") or "").strip()
                    if result.get("ok") and reply and line.answer_by_cricket(
                            rid, "Jeremy", reply, "CASE_DIALOGUE_CONSULT", "editor=jeremy consulted=alex"):
                        answered = True
                        intake.done(routed["item_id"], "jeremy", "Jeremy selected a dialogue response after consulting Alex.")
                        dialogue_result = {"status": "answered", "model": result.get("model", ""), "cards": result.get("cards", []),
                                           "selected_from": result.get("selected_from", "not_uniquely_matched"),
                                           "response_source": result.get("response_source", "model"),
                                           **({"drafts": result["drafts"]} if "drafts" in result else {}), **evidence}
                except Exception:
                    logger.exception("Alex dialogue consult failed for request %s", rid)
            told = (("Jeremy chose between two cue-card responses. No model generated this answer."
                     if dialogue_result.get("response_source") == "cue_cards" else
                     "Jeremy and Alex drafted alternatives. Jeremy’s selection is in this request.") if answered else
                    "No complete dialogue consult came back. The request remains open.")
            made["report"] = line.get(rid, Viewer(user))
        if made["new"] and made["grouped"] >= 3 and investigate is not None:
            try:
                await investigate(rid)
            except Exception:
                logger.exception("the investigation for %s did not open", rid)
        if made["new"]:
            # answered from the manual: pages are told, the hosts are not pinged; that waits until a person is needed
            await host.on_change("message" if answered else "new", rid, {"grouped": made["grouped"]})
        return {"ok": True, "report": made["report"], "went_to": told, "manual": manual_title, "place": place,
                "routed": routed["to"] if routed else "", "rule": rule_answer["topic"] if rule_answer else "",
                **({"dialogue_consult": dialogue_result} if dialogue_result is not None else {})}

    # ---- Show me and Take me there: where a manual entry sends a person (static/cricket_show_me.js) ------------
    @router.get("/place")
    async def place_of(title: str = "", identity: Dict[str, Any] = Depends(current_identity)):
        person(identity)
        if places is None:
            raise HTTPException(404, "The systems map is not running.")
        found = places.place(title[:200])
        if found is None:
            raise HTTPException(404, "That manual entry names no page or room.")
        return with_door(found, identity)

    # ---- Jeremy's intake: what Jeremy Cricket, Alex, the Pub Manager and E-Pete put in front of Jeremy -------------
    # Read and closed by the owner for now ("Jeremy's time is valuable"; who else may is the owner's decision).
    def jeremy_reader(identity: Dict[str, Any]) -> str:
        person(identity)
        viewer = desk_viewer(identity)
        if intake is None:
            raise HTTPException(404, "Jeremy's intake is not running.")
        if not viewer.is_owner:
            raise HTTPException(403, "Only the owner reads Jeremy's intake.")
        return viewer.user

    @router.get("/maintenance")
    async def maintenance_log(identity: Dict[str, Any] = Depends(current_identity)):
        jeremy_reader(identity)
        if maintenance is None:
            raise HTTPException(404, "Maintenance is unavailable.")
        return {"incidents": await asyncio.to_thread(maintenance.list), "targets": TARGETS,
                "symptoms": {key: symptom.title for key, symptom in SYMPTOMS.items()}}

    @router.post("/maintenance/{incident_id}")
    async def maintenance_action(incident_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        actor = jeremy_reader(identity)
        if maintenance is None:
            raise HTTPException(404, "Maintenance is unavailable.")
        body = await body_of(request)
        action, target, revision = body.get("action"), body.get("target"), body.get("revision")
        if action not in ("diagnose", "redirect", "verify", "escalate") or type(revision) is not int or revision < 1:
            raise HTTPException(400, "Choose a maintenance action and its current revision.")
        if target is not None and not isinstance(target, str):
            raise HTTPException(400, "Choose a documented diagnostic target.")
        try:
            return {"incident": await maintenance.act(incident_id, revision, action, actor, target=target)}
        except KeyError:
            raise HTTPException(404, "There is no such maintenance incident.") from None
        except IncidentChanged as exc:
            raise HTTPException(409, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None

    def with_library(item: Dict[str, Any]) -> Dict[str, Any]:
        """An intake item with its tries so far and, while it is open, what worked before for this kind of matter."""
        if host.cases is None:
            return item
        from .jeremy_cases import detail_for_intake, situation_for_intake
        case = host.cases.find("intake", item["id"])
        out = dict(item, tried=case["tries"] if case else [])
        if maintenance is not None:
            verification = maintenance.verification_for_case(item)
            if verification is not None:
                out["maintenance_verification"] = verification
        if item["status"] == "waiting":
            out["suggest"] = host.cases.suggest(situation_for_intake(item), case["id"] if case else "",
                                                urgency=item.get("urgency") or "medium", up_to="you, the owner",
                                                detail=detail_for_intake(item))
        return out

    async def reconcile_green(item: Dict[str, Any]) -> Dict[str, Any]:
        return await deliver_intake_result(host.cases, intake, item, host.record_case)

    @router.get("/jeremy")
    async def jeremy_items(identity: Dict[str, Any] = Depends(current_identity)):
        jeremy_reader(identity)
        return {"items": [with_library(i) for i in intake.items()]}

    @router.post("/jeremy/{item_id}/incident")
    async def jeremy_incident(item_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        """The owner identifies one physical occurrence, shared by any reports of it."""
        by = jeremy_reader(identity)
        if host.cases is None:
            raise HTTPException(404, "Jeremy's case memory is not running.")
        body = await body_of(request)
        if not isinstance(body.get("reason"), str):
            raise HTTPException(400, "Say why these reports belong to this incident.")
        try:
            item = intake.bind_incident(item_id, body.get("incident_source"), body.get("incident_ref"),
                                        by=by, reason=body["reason"], expected_revision=body.get("revision"))
        except KeyError:
            raise HTTPException(404, "There is no such item.") from None
        except ValueError as exc:
            raise HTTPException(409 if "changed" in str(exc) else 400, str(exc)) from None
        case = host.cases.open_intake(item)
        return {"ok": True, "item": with_library(item), "case": case["id"]}

    @router.post("/jeremy/{item_id}/evidence-correction")
    async def jeremy_evidence_correction(item_id: str, request: Request,
                                         identity: Dict[str, Any] = Depends(current_identity)):
        """An attributed correction is separate from editing today's case description."""
        by = jeremy_reader(identity)
        if host.cases is None:
            raise HTTPException(404, "Jeremy's case memory is not running.")
        from .jeremy_cases import NotYet
        body = await body_of(request)
        case = host.cases.find("intake", item_id)
        attempt = next((t for t in (case or {}).get("tries", []) if type(body.get("try")) is int
                        and t["n"] == body["try"]), None)
        if attempt is None:
            raise HTTPException(404, "There is no such attempt.")
        try:
            corrected = host.cases.correct_evidence(attempt["id"], by=by, reason=body.get("reason"),
                expected=body.get("expected"), incident_source=body.get("incident_source"),
                incident_ref=body.get("incident_ref"), situation=body.get("situation"), detail=body.get("detail"))
        except NotYet as exc:
            raise HTTPException(409, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        return {"ok": True, "evidence": corrected, "item": with_library(intake.get(item_id))}

    @router.post("/jeremy/{item_id}/tried")
    async def jeremy_tried(item_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        """Josie, 2026-12-12: "if we get the green light, then we are done. And if we get another red light, then we go
        on to the next." Worked closes the item. Didn't work or partly keeps it open, with the try kept, for the next
        one. An unknown outcome stays open until the existing attempt is settled."""
        by = jeremy_reader(identity)
        if host.cases is None:
            raise HTTPException(404, "Jeremy's case memory is not running.")
        from .jeremy_cases import GREEN, RESULTS, UNKNOWN, NotYet, Refused, detail_for_intake, situation_for_intake, profile_of
        body = await body_of(request)
        course, result = body.get("course"), body.get("result")
        if not isinstance(course, str) or not isinstance(result, str) or result not in RESULTS:
            raise HTTPException(400, "Say what was tried, and whether it worked (green, red, partial or unknown).")
        action = body.get("action") if isinstance(body.get("action"), str) else ""
        undo = body.get("undo") if isinstance(body.get("undo"), str) else None
        item = intake.get(item_id[:40])
        if item is None:
            raise HTTPException(404, "There is no such item.")
        expected_revision = body.get("revision")
        operation = None
        if "operation_id" in body:
            operation_id = body["operation_id"]
            if not isinstance(operation_id, str) or not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,80}", operation_id):
                raise HTTPException(400, "A valid attempt operation ID is required.")
            if type(expected_revision) is not int or expected_revision < 1:
                raise HTTPException(400, "An attempt operation ID requires the incident revision.")
            action = action.strip()
            operation = (operation_id, json.dumps(
                [" ".join(course.split())[:400], result, action[:40],
                 None if undo is None else undo[:200], expected_revision], ensure_ascii=False))
        item = await reconcile_green(item)
        case = host.cases.find("intake", item["id"])
        if operation is not None and case is not None:
            try:
                receipt = host.cases.intake_receipt(case["id"], operation)
            except NotYet as exc:
                raise HTTPException(409, str(exc)) from None
            if receipt is not None:
                return {"ok": True, "item": with_library(item), "tried": receipt, "case": case["id"],
                        "kept_open": item["status"] == "waiting"}
        if "revision" in body and (type(expected_revision) is not int or expected_revision != item["revision"]):
            raise HTTPException(409, "This incident changed. Reload the intake before recording another attempt.")
        last = (case or {}).get("tries", [])[-1:]
        profile = profile_of(action[:40], undo)
        same_green = (last and result == GREEN and last[0]["result"] == GREEN
                      and last[0]["course"] == " ".join(course.split())[:400]
                      and last[0]["action"] == profile["action"]
                      and last[0]["undo"] == str(profile["undo"] or "")[:200])
        if item["status"] != "waiting":
            if operation is None and same_green and last[0]["undone"] is None and item["done_try"] == last[0]["id"]:
                return {"ok": True, "item": with_library(item), "tried": last[0],
                        "case": case["id"], "kept_open": False}
            raise HTTPException(409, "That item is already done.")
        if (same_green and expected_revision is None
                and (last[0]["undone"] is not None or last[0]["intake_revision"] != item["revision"])):
            raise HTTPException(409, "That result belongs to an earlier incident. Reload before recording a new attempt.")
        case = host.cases.open_intake(item)
        try:
            tried = host.cases.record_try(case["id"], course, result, "the owner's account", by, action=action[:40],
                                          undo=undo, intake_revision=item["revision"], operation=operation, intake_item=item)
        except NotYet as exc:
            raise HTTPException(409, str(exc)) from None
        except Refused as exc:
            raise HTTPException(403, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        if result == GREEN:
            item = await reconcile_green(item)
        else:
            item = intake.get(item["id"]) or item
        return {"ok": True, "item": with_library(item), "tried": tried, "case": case["id"],
                "kept_open": item["status"] == "waiting"}

    @router.post("/jeremy/{item_id}/settle")
    async def jeremy_settle(item_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        """Resolve an existing pending attempt, without recording another execution."""
        by = jeremy_reader(identity)
        if host.cases is None:
            raise HTTPException(404, "Jeremy's case memory is not running.")
        from .jeremy_cases import GREEN, RED, PARTIAL, NotYet
        body = await body_of(request)
        n, result = body.get("try"), body.get("result")
        if type(n) is not int or result not in (GREEN, RED, PARTIAL):
            raise HTTPException(400, "Choose an attempt and a known outcome.")
        item = intake.get(item_id[:40])
        case = host.cases.find("intake", item_id[:40])
        chosen = next((t for t in (case or {}).get("tries", []) if t["n"] == n), None)
        if item is None or chosen is None:
            raise HTTPException(404, "There is no such attempt.")
        item = await reconcile_green(item)
        if item["status"] != "waiting":
            if chosen["result"] == result:
                return {"ok": True, "item": with_library(item), "tried": chosen, "kept_open": False}
            raise HTTPException(409, "That item is already done.")
        try:
            tried = host.cases.settle(chosen["id"], result, "the owner's account", pending_only=True, by=by)
        except NotYet as exc:
            raise HTTPException(409, str(exc)) from None
        if result == GREEN:
            item = await reconcile_green(item)
        return {"ok": True, "item": with_library(item), "tried": tried,
                "kept_open": item["status"] == "waiting"}

    @router.post("/jeremy/{item_id}/undone")
    async def jeremy_undone(item_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        """A failed try was taken back (blueprint 9.3: "a failed try is undone before the next"). Owner only."""
        by = jeremy_reader(identity)
        if host.cases is None:
            raise HTTPException(404, "Jeremy's case memory is not running.")
        body = await body_of(request)
        case = host.cases.find("intake", item_id[:40])
        tries = (case or {}).get("tries", [])
        n = body.get("try")
        chosen = [t for t in tries if t["n"] == n] if isinstance(n, int) else tries[-1:]
        if not chosen:
            raise HTTPException(404, "There is no such try.")
        how = body.get("how") if isinstance(body.get("how"), str) else ""
        done = host.cases.undone(chosen[0]["id"], by, how)
        item = intake.get(item_id[:40])
        return {"ok": True, "tried": done, "item": with_library(await reconcile_green(item)) if item else None}

    @router.get("/jeremy/findings")
    async def private_findings(before: Optional[int] = None, identity: Dict[str, Any] = Depends(current_identity)):
        from fastapi.responses import JSONResponse
        from .jeremy_curiosity import messages
        if not identity.get("authenticated") or identity.get("role") != "owner":
            raise HTTPException(403, "Private owner messages require owner sign-in.")
        actor = jeremy_reader(identity)
        if host.cases is None:
            raise HTTPException(404, "Case memory unavailable.")
        if before is not None and not 0 < before < 2**63:
            raise HTTPException(400, "Invalid blueprint page.")
        rows = await asyncio.to_thread(messages, host.cases, before)
        if before is not None or any("blueprint" in row or "interpretation" in row for row in rows):
            from . import userdb
            if not await asyncio.to_thread(userdb.is_owner, actor):
                if before is not None:
                    raise HTTPException(403, "Current owner account required.")
                rows = [row for row in rows if "interpretation" not in row]
                for row in rows:
                    row.pop("blueprint", None)
        return JSONResponse({"messages": rows},
                            headers={"Cache-Control": "private, no-store"})

    @router.post("/jeremy/blueprints")
    async def blueprint_review(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        from . import jeremy_blueprints
        if not identity.get("authenticated") or identity.get("role") != "owner":
            raise HTTPException(403, "Owner sign-in required.")
        actor = jeremy_reader(identity)
        from . import userdb
        if not await asyncio.to_thread(userdb.is_owner, actor):
            raise HTTPException(403, "Only a current owner account can decide or request a blueprint.")
        if host.cases is None:
            raise HTTPException(404, "Case memory unavailable.")
        if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
            raise HTTPException(415, "Use the private blueprint controls.")
        payload = await body_of(request)
        try:
            if set(payload) == {"project_id", "version"}:
                queued = await asyncio.to_thread(jeremy_blueprints.request_review, host.cases,
                                                 payload["project_id"], payload["version"])
                result = "queued" if queued else None
            else:
                result = await asyncio.to_thread(jeremy_blueprints.decide, host.cases, actor, payload)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        except sqlite3.OperationalError:
            raise HTTPException(503, "Case memory busy. Refresh before retrying.") from None
        if not result:
            raise HTTPException(409, "This revision or decision changed. Refresh the blueprint.")
        return {"state": result, "started": False}

    @router.get("/jeremy/curiosity")
    async def curiosity(offset: int = 0, identity: Dict[str, Any] = Depends(current_identity)):
        from .jeremy_curiosity import entries
        jeremy_reader(identity)
        if host.cases is None:
            raise HTTPException(404, "Case memory unavailable.")
        if not 0 <= offset <= 2147483647:
            raise HTTPException(400, "Invalid page.")
        page = await asyncio.to_thread(entries, host.cases, offset)
        return {"entries": page[:50], "more": len(page) > 50}

    @router.post("/jeremy/curiosity")
    async def move_followup(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        from .jeremy_curiosity import schedule, shelve
        jeremy_reader(identity)
        if host.cases is None:
            raise HTTPException(404, "Case memory unavailable.")
        data = await body_of(request)
        try:
            if "project" in data:
                await asyncio.to_thread(shelve, host.cases, data["project"], data.get("lane"))
                return {"ok": True}
            changed = await asyncio.to_thread(schedule, host.cases, data.get("id"),
                                              data.get("version"), data.get("lane"))
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        if not changed:
            raise HTTPException(409, "The entry changed. Refresh Curiosity before moving it.")
        return {"ok": True}

    @router.get("/jeremy/library")
    async def jeremy_library(identity: Dict[str, Any] = Depends(current_identity)):
        """What Jeremy has learned: each kind of matter with its courses' odds, and the latest cases. Owner only."""
        jeremy_reader(identity)
        if host.cases is None:
            raise HTTPException(404, "Jeremy's case memory is not running.")
        return {"ok": True, "counts": host.cases.counts(), "situations": host.cases.situations(),
                "recent": host.cases.recent()}

    @router.post("/jeremy/{item_id}/done")
    async def jeremy_done(item_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        by = jeremy_reader(identity)
        body = await body_of(request)
        try:
            item = intake.done(item_id[:40], by, body.get("outcome") if isinstance(body.get("outcome"), str) else "")
        except KeyError:
            raise HTTPException(404, "There is no such item.") from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        case = None
        if host.record_case is not None:
            from .jeremy_queue import case_line
            try:
                case = await host.record_case(case_line(item), item)
            except Exception:
                logger.exception("Jeremy's case memory did not take item %s", item["id"])
        return {"ok": True, "item": item, "case": case}

    @router.get("/issued")
    async def issued_now(identity: Dict[str, Any] = Depends(current_identity)):
        """Who has a Cricket now, in which session. Staff only. Never anyone's conversation."""
        person(identity)
        viewer = desk_viewer(identity)
        if roster is None or not (viewer.is_owner or viewer.staff):
            raise HTTPException(403, "Only staff can see who has a Cricket.")
        return {"crickets": roster.issued()}

    @router.post("/reports/{report_id}/messages")
    async def message(report_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        user, role = writer(identity)
        body = await body_of(request)
        to_group, hold = body.get("to_group", False), body.get("hold", False)
        if not isinstance(to_group, bool) or not isinstance(hold, bool):
            raise HTTPException(400, "to_group and hold must be true or false")
        viewer = desk_viewer(identity)
        try:
            written = line.reply(report_id, viewer, await host.name_of(user), body.get("text"), to_group, hold)
            after = line.get(report_id, viewer)
        except CricketLineError as exc:
            raise refused(exc) from None
        for rid in written:
            asker = line.about(rid)["user"].casefold() == user.casefold()
            pending = clarifying.pop(rid, None) if asker else None
            if pending is not None:                        # they said which manual entry they meant
                from .question_chooser import match_answer
                picked = match_answer(str(body.get("text") or ""), pending["options"])
                said = manual.answer_with(picked, seed=rid) if picked else None
                if said is not None:
                    line.answer_from_manual(rid, cricket_name(await host.name_of(user)), said["text"], said["title"])
                    manual_tried(rid, said["title"])
                    await host.on_change("message", rid, {})
                    continue
            # the first time a request the manual answered needs a person, the hosts hear of it as a new one
            first = asker and line.only_the_manual_answered(rid) and after.get("status") == WAITING
            if first:
                by_rule = protocol_answer(after)
                manual_result(rid, "red", "they wrote back for a person")
                if by_rule:
                    try:
                        await jeremy_cricket_reads(user, rid, after["kind"], after["messages"][0]["text"],
                                                   host.in_charge(after["room"])["title"])
                    except Exception:
                        logger.exception("Jeremy Cricket could not read %s after the rule answer", rid)
            await host.on_change("new" if first else "message", rid, {})
        return {"ok": True, "report": line.get(report_id, viewer), "sent_to": len(written)}

    @router.post("/reports/{report_id}/mark")
    async def mark(report_id: str, request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        writer(identity)
        body = await body_of(request)
        concerning = body.get("concerning")
        restricted = False
        if concerning is not None:
            if not isinstance(concerning, str) or len(concerning) > 128:
                raise HTTPException(400, "Say who it is about by name.")
            wanted = concerning.strip()
            if wanted:
                matches = [u for u, names in await host.people()
                           if wanted.casefold() in {u.casefold(), *(n.casefold() for n in names)}]
                if len(matches) > 1:
                    raise HTTPException(409, "More than one person goes by that. Use their account name.")
                wanted = matches[0] if matches else wanted       # it may be a thing or a system, not a person
                restricted = bool(matches) and await host.senior(wanted)
            concerning = wanted
        viewer = desk_viewer(identity)
        try:
            line.mark(report_id, viewer, urgency=body.get("urgency"), concerning=concerning, restricted=restricted)
        except CricketLineError as exc:
            raise refused(exc) from None
        await host.on_change("marked", report_id, {})
        return {"ok": True, "report": line.get(report_id, viewer) if line.may_see(report_id, viewer) else None}

    @router.post("/reports/{report_id}/close")
    async def close(report_id: str, identity: Dict[str, Any] = Depends(current_identity)):
        user, _ = writer(identity)
        viewer = desk_viewer(identity)
        try:
            # the person who asked closes it, and only the manual ever answered: the manual's entry got them there
            got_there = line.about(report_id)["user"].casefold() == user.casefold() \
                and line.manual_only_and_not_written_back(report_id)
            line.close(report_id, viewer)
            after = line.get(report_id, viewer)
        except CricketLineError as exc:
            raise refused(exc) from None
        by_rule = got_there and protocol_answer(after)
        if got_there:
            manual_result(report_id, "green", "they closed it themselves after Jeremy's rule" if by_rule
                          else "they closed it themselves after the manual's answer")
        await host.on_change("closed", report_id, {})
        return {"ok": True, "report": after}

    return router


__all__ = ["CricketLine", "CricketLineError", "LineHost", "Viewer", "create_cricket_router", "cricket_name",
           "intake_summary",
           "looks_alike", "first_urgency", "people_named", "service_order", "went_to", "KINDS", "KIND_WORDS",
           "KIND_AUTHORITY", "WAITING", "ANSWERED", "CLOSED", "CRITICAL", "IMPORTANT", "SMALL", "AGED_AFTER"]
