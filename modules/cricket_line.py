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
from .route_security import current_identity

logger = logging.getLogger("pubcast.cricket_line")

KINDS = ("help", "jeremy", "host", "owner", "password", "security")
KIND_WORDS = {"help": "asked for help", "jeremy": "asked for Jeremy", "host": "asked for whoever is in charge",
              "owner": "asked for the owner", "password": "has a password question", "security": "flagged security"}
# Which authority lets someone other than the owner read and answer each kind. None: the owner alone.
KIND_AUTHORITY: Dict[str, Optional[str]] = {
    "help": "answer_help", "jeremy": "answer_host", "host": "answer_host", "owner": None,
    "password": "answer_passwords", "security": "answer_security",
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
            if "working" not in columns:      # added 2026-12-07; an older file gains the column, nothing else changes
                db.execute("ALTER TABLE reports ADD COLUMN working TEXT NOT NULL DEFAULT ''")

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
        return viewer.may_handle(row["kind"], row["room"])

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
        if viewer is not None:            # who sent it, who it concerns and what is related are for staff alone
            related = []
            if row["incident"]:
                related = [r["id"] for r in db.execute(
                    "SELECT * FROM reports WHERE incident = ? AND id != ? AND status != ? ORDER BY created",
                    (row["incident"], row["id"], CLOSED)) if self._handles(r, viewer)]
            out.update({"user": row["reporter"], "name": row["name"], "incident": row["incident"], "related": related,
                        "urgency": row["urgency"], "concerning": row["concerning"], "unclear": json.loads(row["unclear"]),
                        "sessions": json.loads(row["sessions"]), "waiting_since": row["waiting_since"],
                        "working": row["working"]})
        return out

    def answer_from_manual(self, report_id: str, cricket: str, text: str, title: str) -> None:
        """The person's own Cricket answers from the user manual (2026-12-08). Counts as answered; if they write back,
        it goes to people and they keep the place in line they had from the start. Not a turn on the desk."""
        now = self.clock()
        with self._db() as db:
            row = self._row(db, report_id)
            if row["status"] != WAITING:
                return
            db.execute("INSERT INTO messages (report_id, at, from_user, from_name, from_staff, text) VALUES (?,?,?,?,?,?)",
                       (report_id, now, MANUAL_SENDER, str(cricket)[:40], 1, text))
            db.execute("UPDATE reports SET status = ?, updated = ?, working = '' WHERE id = ?", (ANSWERED, now, report_id))
        self._note("CASE_MANUAL_ANSWER", "cricket", row["concerning"] or None, f"request={report_id} manual={title[:80]}")

    def only_the_manual_answered(self, report_id: str) -> bool:
        """True while every answer so far came from the manual, and only one of them (so a second "still stuck"
        does not ping the hosts again)."""
        with self._db() as db:
            said = [m["from_user"] for m in db.execute(
                "SELECT from_user FROM messages WHERE report_id = ? AND from_staff = 1", (report_id,))]
            people = db.execute("SELECT COUNT(*) FROM messages WHERE report_id = ? AND from_staff = 0",
                                (report_id,)).fetchone()[0]
        return said == [MANUAL_SENDER] and people == 2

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

    # ---- writing ----------------------------------------------------------------------------------------------
    def open(self, user: str, name: str, kind: Any, text: Any, room: Any = "", view: Any = "", request_id: Any = "",
             *, concerning: str = "", unclear: Sequence[str] = (), restricted: bool = False,
             sessions: Sequence[str] = ()) -> Dict[str, Any]:
        """A person tells their Cricket something. Returns {"report": their view, "new": bool, "grouped": count}.
        The same `request_id` sent twice (a retry after a dropped connection) is one report, not two."""
        if kind not in KINDS:
            raise CricketLineError(400, "Choose help, Jeremy, whoever is in charge, the owner, a password or security.")
        text = _text(text)
        request_id = request_id if isinstance(request_id, str) and _ID.fullmatch(request_id) else ""
        room, view = (str(v or "")[:80] if isinstance(v, str) else "" for v in (room, view))
        key, now = user.casefold(), self.clock()
        with self._db() as db:
            if request_id:
                old = db.execute("SELECT * FROM reports WHERE reporter_key = ? AND request_id = ?", (key, request_id)).fetchone()
                if old is not None:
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
                       " waiting_since, urgency, concerning, unclear, restricted, sessions, request_id)"
                       " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (report_id, key, user, str(name or user)[:40], kind, room, view, WAITING, now, now, now,
                        first_urgency(kind, text), concerning, json.dumps(list(unclear)[:10]), int(restricted),
                        json.dumps(list(sessions)[:20]), request_id))
            db.execute("INSERT INTO messages (report_id, at, from_user, from_name, from_staff, text) VALUES (?,?,?,?,0,?)",
                       (report_id, now, user, str(name or user)[:40], text))
            grouped = self._relate(db, report_id, key, kind, text, now)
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


def went_to(kind: str, title: str) -> str:
    """What the sender is told about where it went. `title` is who is in charge ("owner", "director", "host")."""
    lead = "" if title == "owner" else title
    return {
        "help": f"The {lead} and the owner can read it." if lead else "The owner can read it.",
        "jeremy": "It is for Jeremy. Until he can receive it, it goes to "
                  + (f"the {lead} and the owner." if lead else "the owner."),
        "host": f"Sent to the {lead}. The owner can read it too." if lead else "Sent to the owner.",
        "owner": "Sent to the owner.",
        "password": "Sent to the owner. Never type a password here.",
        "security": "Sent to security and the owner.",
    }[kind]


def create_cricket_router(line: CricketLine, host: LineHost, manual: Optional[CricketManual] = None) -> APIRouter:
    router = APIRouter(prefix="/api/cricket", tags=["cricket"])
    router.line = line  # type: ignore[attr-defined]
    manual = manual or CricketManual()
    router.manual = manual  # type: ignore[attr-defined]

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
        return {"ok": True, "user": user, "name": name, "cricket": cricket_name(name), "staff": viewer.staff or bool(desk),
                "in_charge": charge["title"], "cannot_send": host.may_send(user, role),
                "mine": line.mine(user), "desk": desk}

    @router.post("/reports")
    async def report(request: Request, identity: Dict[str, Any] = Depends(current_identity)):
        user, role = writer(identity)
        body = await body_of(request)
        why = host.may_send(user, role)
        if why:
            raise HTTPException(403, why)
        room = body.get("room") if isinstance(body.get("room"), str) else ""
        words = body.get("text") if isinstance(body.get("text"), str) else ""
        named = people_named(words, await host.people(), user)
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
                             restricted=senior_named, sessions=charge["sessions"])
        except CricketLineError as exc:
            raise refused(exc) from None
        told = went_to(made["report"]["kind"], charge["title"])
        if senior_named and made["report"]["kind"] not in ("owner", "password"):
            told = "Sent to the owner only, because of who it names."
        manual_title = ""
        rid = made["report"]["id"]
        # "How do I" goes to the manual first (Josie, 2026-12-04 and 2026-12-08). Never a crash, never a report that
        # names someone, never anything but Help me.
        if made["new"] and made["report"]["kind"] == "help" and not named and line.urgency_of(rid) == SMALL:
            said = manual.answer(words, seed=rid)
            if said:
                line.answer_from_manual(rid, cricket_name(await host.name_of(user)), said["text"], said["title"])
                made["report"] = line.get(rid, Viewer(user))
                manual_title = said["title"]
                told = "Your Cricket found it in the manual. Write back if you still need a person."
            elif is_how_to(words):
                line.manual_miss(rid, words)
        if made["new"]:
            # answered from the manual: pages are told, the hosts are not pinged; that waits until a person is needed
            await host.on_change("message" if manual_title else "new", rid, {"grouped": made["grouped"]})
        return {"ok": True, "report": made["report"], "went_to": told, "manual": manual_title}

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
            # the first time a request the manual answered needs a person, the hosts hear of it as a new one
            first = line.about(rid)["user"].casefold() == user.casefold() and line.only_the_manual_answered(rid) \
                and after.get("status") == WAITING
            await host.on_change("new" if first else "message", rid, {})
        return {"ok": True, "report": after, "sent_to": len(written)}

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
        writer(identity)
        viewer = desk_viewer(identity)
        try:
            line.close(report_id, viewer)
            after = line.get(report_id, viewer)
        except CricketLineError as exc:
            raise refused(exc) from None
        await host.on_change("closed", report_id, {})
        return {"ok": True, "report": after}

    return router


__all__ = ["CricketLine", "CricketLineError", "LineHost", "Viewer", "create_cricket_router", "cricket_name",
           "looks_alike", "first_urgency", "people_named", "service_order", "went_to", "KINDS", "KIND_WORDS",
           "KIND_AUTHORITY", "WAITING", "ANSWERED", "CLOSED", "CRITICAL", "IMPORTANT", "SMALL", "AGED_AFTER"]
