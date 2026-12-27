"""Jeremy's case memory: what was tried, how it turned out, and the odds that come from it.

Josie, 2026-12-12 (START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md, section 2):

    "Let's try the slightly quantifiable ones first and see what they do. And if we get the green light, then we are
    done. And if we get another red light, then we go on to the next."

    "We haven't been talking about thinking AI. We've been talking about AI with a big enough memory to look back on
    history and not repeat the same mistakes."

    "Higher end it can still be programmatic. It can just be programmed to basically try to operate through metaphor,
    logicking its way through accurate examples, determining a best probabilistic course."

This is the whole-copy home of the case memory in the blueprint (section 9.3): cases that belong to the program rather
than to one person's book, such as what was done about an item in Jeremy's intake, and whether a Cricket's answer from
the manual got the person there. It is not a new database: the tables live in Jeremy's own store,
data/system/system_memory.db, next to SystemMemory's protocols and insights (modules/system_memory.py).

What it keeps, for each case:
  - the situation, in the program's own words (never a person's words);
  - each try in order: the course, its result (green, red, partial or unknown), how the result was known, who made
    it and when;
  - a result that changes later keeps the earlier one beside it, so a correction never erases what was thought.

What it gives back:
  - the odds for each course in a situation, counted from results, starting from an even first guess, with the
    uncertainty said in plain words when there are few results;
  - the courses ranked by chance of working, with any course that already failed on this case put last.

Ranking is by chance of working, then by how much evidence stands behind it. The blueprint also asks for the value of
fixing it and the cost and disruption of each course; none of those is recorded anywhere yet, so they are not
guessed at here. Nothing in this file decides or acts: it records and it ranks, and a person chooses.

The rest of the reasoning chapter (blueprint 9.3), added 2026-12-15:
  - The safety gate on tries: Pub Manager's decision classes (modules/pub_manager_decision.ACTION_POLICIES). A course
    may name a Pub Manager action or one of Jeremy's own harmless courses (an invitation a character may decline,
    pointing a person to a manual entry). An automatic actor ("system:...") may record a try only where the class
    lets it: never class D, class C only with a person's approval, classes A and B only with Pub Manager's approved
    decision, and a course nobody has described never. One try at a time: a try whose result is not known yet is
    settled before the next. A failed try is undone before the next, when it has something to undo.
  - Unknown courses go last, and are offered only when harmless and undoable. When the list runs out, it is passed
    up with everything that was tried.
  - Verify-or-ask: each offered course says whether to lean on it, check first (it worked on another build of the
    program, or long ago) or ask (too few results, or a close call), and the one question chooser
    (modules/question_chooser.py) picks the question. A priority limit decides how far to dig and whether asking is
    worth the time.
  - Trails of association beyond one step: what led to a case and what it led to (led_from), and other matters where
    the same course worked. Each step says why it was taken.
  - The build each try happened on is kept with it.

Matters alike to each other, added 2026-12-16 (her stepping stones and the series of Venn diagrams):
  - Every case keeps its stepping-stone shape (modules/case_shape.py): who, what, where, when, why and how, from the
    situation and, where the program wrote one, its own account of what is happening (``detail_for_intake``).
  - A new matter learns from every case alike enough to it, closest first, each counted by how alike it is: the same
    shape counts 1, a near one less, one below CLOSE_ENOUGH not at all. Rare shared details count most, so two how-to
    questions are not alike just because both came to a Cricket. Each course says which matter it was learned from and
    why the two are alike. This replaces the earlier rule that a matter was similar when half its words were the same.

No AI. No network. Works offline. Built by Claude Opus 5.5 (AI, Anthropic), 2026-12-14 and 2026-12-15.
"""
from __future__ import annotations

import os
import json
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from .case_shape import CLOSE_ENOUGH, READER_VERSION as SHAPE_READER, Rarity, Shape, closeness, shape_of
from .system_memory import protocol_course_text, protocol_reference, read_protocol_views
from . import jeremy_evidence as evidence

GREEN, RED, PARTIAL, UNKNOWN = "green", "red", "partial", "unknown"
RESULTS = (GREEN, RED, PARTIAL, UNKNOWN)
RESULT_WORDS = {GREEN: "worked", RED: "didn't work", PARTIAL: "partly worked", UNKNOWN: "not known yet"}

STALE_DAYS = 180           # a result older than this is checked before it is leaned on
LEAN_ON = 3                # known results a course needs before it is leaned on without asking

# The priority limit on how far to dig (blueprint 9.3, from her November 27 design): how many steps of association
# to follow, and whether a question to a person is worth their time at this urgency. A critical matter is not held
# up by a question; a small one does not take a person's time.
DIG = {"low": 1, "medium": 2, "high": 3, "critical": 3}
ASK = {"low": False, "medium": True, "high": True, "critical": False}

# Jeremy's own courses, which change nothing that can't be taken back.
JEREMY_COURSES = {
    "invite": "an invitation a character may decline",
    "manual_entry": "pointing a person to an entry of the user manual",
    "protocol": "telling a person the rule Jeremy holds on it (modules/jeremy_protocols.py, 2026-12-15)",
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS case_origins (
    kind TEXT NOT NULL, record_id TEXT NOT NULL, node TEXT NOT NULL, recorded REAL NOT NULL,
    PRIMARY KEY(kind, record_id));
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY, source TEXT NOT NULL, ref TEXT NOT NULL, situation TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'open', created REAL NOT NULL,
    closed REAL, led_from TEXT NOT NULL DEFAULT '');
CREATE UNIQUE INDEX IF NOT EXISTS cases_ref ON cases(source, ref);
CREATE INDEX IF NOT EXISTS cases_situation ON cases(situation);
CREATE TABLE IF NOT EXISTS case_tries (
    id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL REFERENCES cases(id), n INTEGER NOT NULL,
    course TEXT NOT NULL, course_key TEXT NOT NULL, result TEXT NOT NULL, confirmed TEXT NOT NULL DEFAULT '',
    by TEXT NOT NULL DEFAULT '', at REAL NOT NULL, was TEXT NOT NULL DEFAULT '', changed REAL);
CREATE INDEX IF NOT EXISTS tries_of ON case_tries(case_id, n);
CREATE INDEX IF NOT EXISTS tries_course ON case_tries(course_key);
CREATE INDEX IF NOT EXISTS cases_led ON cases(led_from);
CREATE TABLE IF NOT EXISTS case_shapes (
    case_id TEXT PRIMARY KEY REFERENCES cases(id), shape_key TEXT NOT NULL, shape TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '', reader INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS shapes_key ON case_shapes(shape_key);
CREATE TABLE IF NOT EXISTS course_profiles (
    course_key TEXT PRIMARY KEY, course TEXT NOT NULL, action TEXT NOT NULL DEFAULT '', harmless INTEGER,
    undo TEXT, source TEXT NOT NULL DEFAULT '', at REAL NOT NULL);
"""
# Columns added after the first version; added to an older store when it is opened. Nothing is dropped.
_LATER_COLUMNS = {"build": "TEXT NOT NULL DEFAULT ''", "action": "TEXT NOT NULL DEFAULT ''",
                  "undo": "TEXT NOT NULL DEFAULT ''", "undone": "REAL", "undone_by": "TEXT NOT NULL DEFAULT ''",
                  "undone_how": "TEXT NOT NULL DEFAULT ''", "actor": "TEXT NOT NULL DEFAULT ''",
                  "intake_revision": "INTEGER", "settled_by": "TEXT NOT NULL DEFAULT ''",
                  "operation_id": "TEXT", "operation_request": "TEXT"}


class NotYet(ValueError):
    """A try that must wait: the last try's result is not known, or a failed try has not been undone."""


class Refused(PermissionError):
    """Pub Manager's decision classes do not let this actor make this try."""


_BUILD: Optional[str] = None


def current_build() -> str:
    """The build of the program running now: PUBCAST_BUILD if set, else Git, else verified packaged source, else "unknown"."""
    global _BUILD
    if _BUILD is None:
        found = os.environ.get("PUBCAST_BUILD", "").strip()
        if not found:
            git = Path(__file__).resolve().parents[1] / ".git"
            try:
                head = (git / "HEAD").read_text(encoding="utf-8").strip()
                if head.startswith("ref: "):
                    ref = head[5:]
                    loose = git / ref
                    if loose.is_file():
                        found = loose.read_text(encoding="utf-8").strip()
                    else:
                        for line in (git / "packed-refs").read_text(encoding="utf-8").splitlines():
                            if line.endswith(" " + ref):
                                found = line.split()[0]
                else:
                    found = head
            except OSError:
                found = ""
            if not found and not git.exists():
                from .jeremy_source import archive_identity
                found = archive_identity(git.parent)
        _BUILD = (found[:10] if found else "unknown")
    return _BUILD


def is_automatic(actor: str) -> bool:
    return str(actor).startswith("system:")


def profile_of(action: str, undo: Optional[str] = None) -> Dict[str, Any]:
    """What is known about a course from its action: who may do it, whether it is harmless, and how it is undone.
    ``harmless`` and ``undo`` are None when nobody has said."""
    action = str(action or "").strip()
    if action in JEREMY_COURSES:
        return {"action": action, "class": "jeremy", "harmless": True, "undo": "" if undo is None else undo,
                "words": JEREMY_COURSES[action]}
    try:
        from .pub_manager_decision import ACTION_POLICIES
    except Exception:                                       # pragma: no cover - the policy file is part of the build
        ACTION_POLICIES = {}
    policy = ACTION_POLICIES.get(action)
    if policy is not None:
        rollback = policy.rollback_action or ""
        return {"action": action, "class": policy.authority_class, "harmless": False,
                "undo": rollback if undo is None else undo, "reversible": policy.reversible,
                "words": policy.description}
    return {"action": "", "class": "", "harmless": None, "undo": undo, "words": ""}


def gate(action: str, actor: str, decision: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Pub Manager's decision classes as the safety gate (blueprint 9.3). Says who may make this try and why.
    ``decision`` is Pub Manager's own (PubManagerDecisionEngine.evaluate) when an automatic actor has one."""
    p = profile_of(action)
    automatic = is_automatic(actor)
    if p["class"] == "jeremy":
        return {"may": True, "who": "Jeremy", "class": "jeremy", "why": f"{p['words']}: harmless and undoable"}
    if p["class"] == "D":
        return {"may": not automatic, "who": "a person", "class": "D",
                "why": "Pub Manager's class D: a person must do this, never anything automatic"}
    if p["class"] == "C":
        ok = (not automatic) or bool(decision and decision.get("approved"))
        return {"may": ok, "who": "a person's approval", "class": "C",
                "why": "Pub Manager's class C: never automatic without a person's approval"}
    if p["class"] in ("A", "B"):
        approved = bool(decision and decision.get("approved"))
        ok = (not automatic) or approved
        return {"may": ok, "who": "Pub Manager's approval" if automatic else "a person", "class": p["class"],
                "why": f"Pub Manager's class {p['class']}: automatic only when Pub Manager approves it"
                       + (" (it did)" if approved else (" (it has not)" if automatic else ""))}
    return {"may": not automatic, "who": "a person", "class": "",
            "why": "nobody has said whether it is harmless and undoable, so only a person may try it"}


_IDS = re.compile(r"\b[A-Za-z]{1,4}[-_][0-9a-f]{4,}\b")
_WORD = re.compile(r"[a-z0-9]+")
_SKIP = frozenset("a an and are as at be by for from in into is it of on or the their this to was with".split())


def course_key(course: str) -> str:
    """Two courses written slightly differently ("Restarted the page." / "restarted the page") count as one."""
    return " ".join(_WORD.findall(str(course).casefold()))


def _words(situation: str) -> set:
    return {w for w in _WORD.findall(situation.casefold()) if w not in _SKIP and not w.isdigit()}


def situation_for_intake(item: Dict[str, Any]) -> str:
    """What kind of matter an item in Jeremy's intake is, in the program's own words, with its numbers taken out, so
    the next item of the same kind is matched to it. Never a person's words: subjects are written by the program
    (modules/jeremy_queue.py), and a request's summary is Jeremy Cricket's own reading of it."""
    sender = str(item.get("sender") or "")
    subject = " ".join(_IDS.sub("", str(item.get("subject") or "")).split()).strip(" :")
    if subject.startswith("automatic security"):
        # "automatic security: <rule> <key>": the key can name an account or an address, so only the rule is kept
        rest = subject[len("automatic security"):].strip(" :").split()
        subject = "automatic security" + (f": {rest[0]}" if rest else "")
    if subject == "request":
        summary = str(item.get("summary") or "")
        reading = summary.split("Jeremy Cricket's reading:", 1)
        kind = summary.split(";", 1)[0].strip()
        subject = f"request ({kind.casefold()})" + (f": {reading[1].strip(' .')}" if len(reading) == 2 else "")
    return f"{sender}: {subject}"[:200]


def detail_for_intake(item: Dict[str, Any]) -> str:
    """The program's own account of what is happening in an intake item, for the "how" of its stepping-stone shape.

    Only from senders whose summary the program writes itself: E-Pete's account of the twin engine, and the error that
    stopped a Cadet. For a Cadet only the error text after the step is kept, because the step's wording can carry the
    director's typed cue note. Nothing from requests (a person's own words stay with their request; Jeremy Cricket's
    reading is already in the situation) and nothing from automatic security (its wording can name an account)."""
    sender = str(item.get("sender") or "")
    subject = str(item.get("subject") or "")
    summary = " ".join(str(item.get("summary") or "").split())
    if sender == "e_pete":
        return summary[:400]
    if sender == "jeremy_cricket" and subject.startswith("Cadet ") and subject.endswith("could not finish an order"):
        _, sep, error = summary.rpartition("): ")
        return error[:400] if sep else ""
    return ""


def manual_situation(title: str) -> str:
    """A how-to question that the Cricket answered from one entry of the user manual."""
    return f"how-to answered from the manual: {str(title)[:150]}"


def manual_course(title: str) -> str:
    return f"the manual's entry “{str(title)[:150]}”"


class JeremyCases:
    """Jeremy's case memory, kept on disk next to his other records. Nothing is ever deleted."""

    def __init__(self, db_path: Path, clock: Callable[[], float] = time.time) -> None:
        self.path, self.clock = Path(db_path), clock
        self._lock = threading.RLock()
        self._cleanup_lock = threading.Lock()
        self._cleanup_cursor = 0
        from .memory_engine import local_node_id
        root = self.path.parent
        self._node = local_node_id(root.parent if root.name == "system" else root)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            from . import jeremy_curiosity
            db.executescript(_SCHEMA + jeremy_curiosity.SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            have = {r[1] for r in db.execute("PRAGMA table_info(case_tries)")}
            for name, kind in {**_LATER_COLUMNS, **evidence.COLUMNS}.items():
                if name not in have:
                    db.execute(f"ALTER TABLE case_tries ADD COLUMN {name} {kind}")
            # No historical attempt is populated from a mutable present-day case.
            # Empty additive columns mean the original evidence was not recorded.
            db.executescript(evidence.SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            lead_columns = {r[1] for r in db.execute("PRAGMA table_info(curiosity_lead_sources)")}
            if "evidence_revision" not in lead_columns:
                db.execute("ALTER TABLE curiosity_lead_sources ADD COLUMN evidence_revision TEXT NOT NULL DEFAULT ''")
            jeremy_curiosity.backfill(db)
            db.execute("INSERT OR IGNORE INTO case_reports(case_id,source,ref,recorded) "
                       "SELECT id,source,ref,created FROM cases")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS tries_operation "
                       "ON case_tries(case_id, operation_id) WHERE operation_id IS NOT NULL")
            case_columns = {r[1] for r in db.execute("PRAGMA table_info(cases)")}
            if "closing_try" not in case_columns:
                db.execute("ALTER TABLE cases ADD COLUMN closing_try INTEGER")
            if "intake_sync_at" not in case_columns:
                db.execute("ALTER TABLE cases ADD COLUMN intake_sync_at REAL")
                db.execute("UPDATE cases SET intake_sync_at = created WHERE source = 'intake' AND closing_try IS NOT NULL")
            db.execute("CREATE INDEX IF NOT EXISTS cases_intake_sync ON cases(intake_sync_at, id) "
                       "WHERE intake_sync_at IS NOT NULL")
            # Every case gets its stepping-stone shape (modules/case_shape.py). A store made before shapes existed is
            # filled in here, from each case's own situation; a shape read by an older reader is read again with the
            # detail kept beside it. Nothing is dropped.
            for row in db.execute("SELECT c.id, c.situation, s.detail FROM cases c LEFT JOIN case_shapes s "
                                  "ON s.case_id = c.id WHERE s.case_id IS NULL OR s.reader < ?",
                                  (SHAPE_READER,)).fetchall():
                self._put_shape(db, row["id"], row["situation"], row["detail"] or "")

    @staticmethod
    def _put_shape(db: sqlite3.Connection, case_id: str, situation: str, detail: str = "") -> None:
        detail = " ".join(str(detail or "").split())[:400]
        shape = shape_of(situation, detail)
        db.execute("INSERT OR REPLACE INTO case_shapes (case_id, shape_key, shape, detail, reader) VALUES (?,?,?,?,?)",
                   (case_id, shape.key(), shape.to_json(), detail, SHAPE_READER))

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            db = sqlite3.connect(self.path, timeout=10.0)
            db.row_factory = sqlite3.Row
            try:
                # Connection-local triggers capture every intake path in the same
                # transaction. A copied database never installs the sender's ID.
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='case_origins'").fetchone():
                    db.create_function("resident_node", 0, lambda: self._node)
                    db.executescript("""
                        CREATE TEMP TRIGGER case_origin AFTER INSERT ON main.cases BEGIN
                          INSERT INTO case_origins VALUES ('case', NEW.id, resident_node(), NEW.created);
                        END;
                        CREATE TEMP TRIGGER try_origin AFTER INSERT ON main.case_tries BEGIN
                          INSERT INTO case_origins VALUES ('try', NEW.id, resident_node(), NEW.at);
                        END;
                    """)
                with db:
                    yield db
            finally:
                db.close()

    # ---- writing ---------------------------------------------------------------------------------------------------

    def retire_crickets(self, session_id, positions, roster):
        """Jeremy sends only the case reference and verifies the result against the roster."""
        from . import jeeves
        from .cricket_roster import STANDING
        if not session_id or session_id == STANDING or not positions.is_closed(session_id):
            return False
        with self._cleanup_lock:
            case = self.find("cricket_cleanup", session_id)
            if case is None:
                if not roster.has_live_issues(session_id):
                    return True
                case = self.open_case("cricket_cleanup", session_id,
                                      "Retire Cricket assignments after session close")
            if case["status"] == "closed":
                return not roster.has_live_issues(session_id)
            if roster.has_live_issues(session_id):
                receipt = jeeves.retire_crickets(
                    {k: case[k] for k in ("id", "ref", "source", "status")}, positions, roster)
                if receipt.case_id != case["id"] or receipt.session_id != session_id:
                    return False
                summary = f"Jeeves retired {receipt.retired} Cricket assignments."
            else:
                # The effect survived an interruption. Never invent an actor or count.
                summary = "Recovered pending Cricket cleanup. No further work needed."
            if roster.has_live_issues(session_id):
                return False
            self.close(case["id"], summary + " Jeremy verified no live assignments for the closed session.")
            return True

    def recover_crickets(self, positions, roster):
        """Reuse the existing recovery tick. A closed session and a live issue
        also recover an interruption before the case was written."""
        import logging
        with self._db() as db:
            pending = [r[0] for r in db.execute(
                "SELECT ref FROM cases WHERE source='cricket_cleanup' AND status='open'")]
        outstanding = list(dict.fromkeys(pending + roster.issued_sessions()))
        if not outstanding:
            return
        start = self._cleanup_cursor % len(outstanding)
        batch = (outstanding[start:] + outstanding[:start])[:8]
        self._cleanup_cursor = start + len(batch)
        for sid in batch:
            try:
                self.retire_crickets(sid, positions, roster)
            except Exception:
                logging.getLogger(__name__).exception("Cricket retirement deferred for %s", sid)

    def open_case(self, source: str, ref: str, situation: str, led_from: str = "", detail: str = "", *,
                  incident_source: str = "", incident_ref: str = "") -> Dict[str, Any]:
        """The case for this item, made the first time it is asked for. ``source`` and ``ref`` say where it came from
        (an intake item, a Cricket request); the same pair always gives back the same case.

        ``detail`` is the program's own account of what is happening (``detail_for_intake``), never a person's words.
        It fills the "how" of the case's stepping-stone shape. A later, different account replaces it (an item that
        is raised again keeps only its newest summary, so the case follows what is happening now); opening the case
        again without one changes nothing."""
        incident_source, incident_ref = evidence.identity(incident_source, incident_ref)
        source, ref = str(source)[:40], str(ref)[:80]
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM cases WHERE source = ? AND ref = ?", (source, ref)).fetchone()
            if row is None:
                case_id = "C-" + secrets.token_hex(5)
                db.execute("INSERT INTO cases (id, source, ref, situation, created, led_from) VALUES (?,?,?,?,?,?)",
                           (case_id, source, ref, " ".join(str(situation).split())[:200], self.clock(),
                            str(led_from)[:40]))
                row = db.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
                self._put_shape(db, row["id"], row["situation"], detail)
            elif detail:
                kept = db.execute("SELECT detail FROM case_shapes WHERE case_id = ?", (row["id"],)).fetchone()
                if kept is None or kept["detail"] != " ".join(str(detail).split())[:400]:
                    self._put_shape(db, row["id"], row["situation"], detail)
            db.execute("INSERT OR IGNORE INTO case_reports(case_id,source,ref,recorded) VALUES(?,?,?,?)",
                       (row["id"], source, ref, self.clock()))
            if incident_source:
                kept = evidence.binding(db, row["id"])
                if kept is not None and (kept["incident_source"], kept["incident_ref"]) != (incident_source, incident_ref):
                    raise ValueError("That report already names a different incident. Use an explicit correction.")
                evidence.bind(db, row["id"], incident_source, incident_ref, self.clock(), source, "source occurrence")
            return self._case(db, row)

    def open_refs(self, source: str) -> List[str]:
        """Return the references their source still needs to reconcile."""
        with self._db() as db:
            return [row["ref"] for row in db.execute(
                "SELECT ref FROM cases WHERE source = ? AND status = 'open' ORDER BY ref", (str(source)[:40],)
            )]

    def open_intake(self, item: Dict[str, Any], led_from: str = "") -> Dict[str, Any]:
        """Open the real intake report, copying its explicit provenance, never guessing it.

        Intake owns its current binding. Attempts retain their original binding;
        changing this report's binding does not relabel an earlier observation.
        """
        case = self.open_case("intake", item["id"], situation_for_intake(item), led_from,
                              detail_for_intake(item))
        source, ref = evidence.identity(item.get("incident_source", ""), item.get("incident_ref", ""))
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            evidence.bind(db, case["id"], source, ref, self.clock(), "intake", "intake provenance")
            for report in item.get("reports", []):
                db.execute("INSERT OR IGNORE INTO case_reports(case_id,source,ref,recorded) VALUES(?,?,?,?)",
                           (case["id"], report["source"], report["ref"], report["recorded"]))
            return self._case(db, db.execute("SELECT * FROM cases WHERE id=?", (case["id"],)).fetchone())

    def correct_evidence(self, try_id: int, *, by: str, reason: str, expected: int,
                         incident_source: Optional[str] = None, incident_ref: Optional[str] = None,
                         situation: Optional[str] = None, detail: Optional[str] = None) -> Dict[str, Any]:
        """Append a dated, attributed correction; retain the original attempt and every earlier correction.

        The caller is responsible for the owner authority boundary (the mounted
        Cricket route enforces it). Optimistic revision prevents a lost correction.
        A correction cannot re-date an attempt or change the procedure it executed.
        """
        if not isinstance(by, str) or not by.strip() or not isinstance(reason, str) or not reason.strip():
            raise ValueError("An evidence correction needs an actor and a reason.")
        if type(expected) is not int or expected < 0:
            raise ValueError("Supply the current evidence correction revision.")
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT * FROM jeremy_attempt_evidence WHERE attempt=?", (int(try_id),)).fetchone()
            if old is None:
                raise KeyError(try_id)
            if old["correction"] != expected:
                raise NotYet("This evidence changed. Reload it before correcting it.")
            if (incident_source is None) != (incident_ref is None):
                raise ValueError("Supply both incident identifiers.")
            source, ref = evidence.identity(old["incident_source"] if incident_source is None else incident_source,
                                            old["incident_ref"] if incident_ref is None else incident_ref)
            context = old["evidence_context"]
            if situation is not None or detail is not None:
                if not isinstance(situation, str) or not situation.strip() or not isinstance(detail, str):
                    raise ValueError("A corrected context needs both its situation and detail.")
                context = evidence.context(situation, detail)
            db.execute("INSERT INTO case_evidence_corrections(attempt,evidence_context,incident_source,incident_ref,"
                       "recorded,by,reason) VALUES(?,?,?,?,?,?,?)",
                       (int(try_id), context, source, ref, self.clock(), by[:80], reason[:600]))
            return dict(db.execute("SELECT * FROM jeremy_attempt_evidence WHERE attempt=?", (int(try_id),)).fetchone())

    def missing_intakes(self, ids):
        """Keep existing case bindings, including previously closed cases."""
        if not ids:
            return []
        with self._db() as db:
            marks = ",".join("?" for _ in ids)
            existing = {row["ref"] for row in db.execute(
                f"SELECT ref FROM cases WHERE source='intake' AND ref IN ({marks})", tuple(ids))}
        return [key for key in ids if key not in existing]

    def find(self, source: str, ref: str) -> Optional[Dict[str, Any]]:
        with self._db() as db:
            row = db.execute("SELECT * FROM cases WHERE source = ? AND ref = ?", (str(source)[:40], str(ref)[:80])).fetchone()
            return None if row is None else self._case(db, row)

    @staticmethod
    def _operation_receipt(db: sqlite3.Connection, case_id: str, operation: Tuple[str, str]) -> Optional[sqlite3.Row]:
        operation_id, request = operation
        receipt = db.execute("SELECT * FROM case_tries WHERE case_id = ? AND operation_id = ?",
                             (case_id, operation_id)).fetchone()
        if receipt is not None and receipt["operation_request"] != request:
            raise NotYet("This operation ID already belongs to a different attempt.")
        return receipt

    def intake_receipt(self, case_id: str, operation: Tuple[str, str]) -> Optional[Dict[str, Any]]:
        with self._db() as db:
            receipt = self._operation_receipt(db, case_id, operation)
            return None if receipt is None else self._try(receipt)

    def record_try(self, case_id: str, course: str, result: str, confirmed: str = "", by: str = "", *,
                   action: str = "", undo: Optional[str] = None, actor: str = "",
                   decision: Optional[Dict[str, Any]] = None, intake_revision: Optional[int] = None,
                   operation: Optional[Tuple[str, str]] = None, intake_item: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """One try and how it turned out. A green result closes the case ("if we get the green light, then we are
        done"); any other result leaves it open for the next try.

        ``action`` names what kind of course it is (a Pub Manager action or one of Jeremy's own), ``undo`` how it is
        taken back if it fails (for a Pub Manager action, its rollback), ``actor`` who made the try when that is not
        ``by`` (an automatic actor starts with "system:"), and ``decision`` Pub Manager's decision for it.
        Raises Refused when the gate does not let the actor make it, and NotYet when the last try must be settled
        or undone first."""
        course = " ".join(str(course).split())[:400]
        if not course_key(course):
            raise ValueError("Say what was tried.")
        if result not in RESULTS:
            raise ValueError("The result is green, red, partial or unknown.")
        actor = str(actor or by)[:80]
        allowed = gate(action, actor, decision)
        if not allowed["may"]:
            raise Refused(f"{actor or 'This actor'} may not try that: {allowed['why']}.")
        profile = profile_of(action, undo)
        now = self.clock()
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM cases WHERE id = ?", (str(case_id),)).fetchone()
            if row is None:
                raise KeyError(case_id)
            if operation is not None:
                if row["source"] != "intake":
                    raise ValueError("Operation receipts belong to Jeremy's intake.")
                receipt = self._operation_receipt(db, row["id"], operation)
                if receipt is not None:
                    return self._try(receipt)
            last = db.execute("SELECT * FROM case_tries WHERE case_id = ? ORDER BY n DESC LIMIT 1", (row["id"],)).fetchone()
            if row["status"] == "closed":
                legacy_unbound = (row["source"] == "intake" and intake_revision is not None
                                  and row["closing_try"] is None and last is not None
                                  and last["intake_revision"] is None and last["result"] == GREEN)
                if not legacy_unbound:
                    raise NotYet("That case is already closed.")
                db.execute("UPDATE cases SET status = 'open', closed = NULL WHERE id = ?", (row["id"],))
            pending = db.execute("SELECT * FROM case_tries WHERE case_id = ? AND "
                                 "(result = ? OR (result IN (?, ?) AND undo != '' AND undone IS NULL)) "
                                 "ORDER BY n LIMIT 1", (row["id"], UNKNOWN, RED, PARTIAL)).fetchone()
            if pending is not None:
                if pending["result"] == UNKNOWN:
                    raise NotYet(f"One try at a time: try {pending['n']} ({pending['course']}) has no result yet. "
                                 "Say how it turned out first.")
                raise NotYet(f"A failed try is undone before the next: undo try {pending['n']} ({pending['course']}) "
                             f"with {pending['undo']} first, then record that it was undone.")
            n = (last["n"] if last is not None else 0) + 1
            shape = db.execute("SELECT detail FROM case_shapes WHERE case_id=?", (row["id"],)).fetchone()
            context = evidence.context(row["situation"], shape["detail"] if shape else "")
            incident = evidence.binding(db, row["id"])
            if intake_item is not None:
                if (row["source"] != "intake" or intake_item["id"] != row["ref"]
                        or intake_item["revision"] != intake_revision):
                    raise ValueError("The attempted context must belong to this intake revision.")
                context = evidence.context(situation_for_intake(intake_item), detail_for_intake(intake_item))
                source, ref = evidence.identity(intake_item.get("incident_source", ""), intake_item.get("incident_ref", ""))
                incident = {"incident_source": source, "incident_ref": ref}
            procedure, revision = evidence.procedure(course_key(course), profile["action"],
                                                     profile["undo"], profile["harmless"])
            cur = db.execute("INSERT INTO case_tries (case_id, n, course, course_key, result, confirmed, by, at, build, "
                             "action, undo, actor, intake_revision, operation_id, operation_request, "
                             "evidence_context,incident_source,incident_ref,procedure_context,procedure_revision) "
                             "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             (row["id"], n, course, course_key(course), result, str(confirmed)[:200], str(by)[:80],
                              now, current_build(), profile["action"], str(profile["undo"] or "")[:200], actor,
                              intake_revision if row["source"] == "intake" else None,
                              *(operation or (None, None)), context,
                              incident["incident_source"] if incident else "", incident["incident_ref"] if incident else "",
                              procedure, revision))
            if profile["action"] or undo is not None:
                self._profile_tx(db, course, profile, "a try")
            if result == GREEN:
                db.execute("UPDATE cases SET status = 'closed', closed = ?, closing_try = ?, intake_sync_at = ? "
                           "WHERE id = ?", (now, cur.lastrowid, now if row["source"] == "intake" else None, row["id"]))
            return self._try(db.execute("SELECT * FROM case_tries WHERE id = ?", (cur.lastrowid,)).fetchone())

    def undone(self, try_id: int, by: str, how: str = "") -> Dict[str, Any]:
        """Preserve the attempt and record that its effects were taken back."""
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM case_tries WHERE id = ?", (int(try_id),)).fetchone()
            if row is None:
                raise KeyError(try_id)
            if row["undone"] is None:
                db.execute("UPDATE case_tries SET undone = ?, undone_by = ?, undone_how = ? WHERE id = ?",
                           (self.clock(), str(by)[:80], " ".join(str(how or row["undo"] or "undone").split())[:200],
                            row["id"]))
                db.execute("UPDATE cases SET status = 'open', closed = NULL, intake_sync_at = ? "
                           "WHERE id = ? AND source = 'intake' AND closing_try = ?",
                           (self.clock(), row["case_id"], row["id"]))
            return self._try(db.execute("SELECT * FROM case_tries WHERE id = ?", (row["id"],)).fetchone())

    def reconcile_intake(self, intake, item: Dict[str, Any]) -> Dict[str, Any]:
        """Apply a persisted result only to the intake revision it addressed.

        Lock order is cases then intake. A restart can repeat the comparison
        after either commit, and a reversal cannot race through the comparison.
        """
        with self._db() as db:
            case = db.execute("SELECT * FROM cases WHERE source = 'intake' AND ref = ?", (item["id"],)).fetchone()
            if case is None or (case["closing_try"] is None and item["done_try"] is None):
                return item
            db.execute("BEGIN IMMEDIATE")
            case = db.execute("SELECT * FROM cases WHERE id = ?", (case["id"],)).fetchone()
            item = intake.get(item["id"])
            try_id = item["done_try"] if item["status"] == "done" else case["closing_try"]
            if try_id is None:
                if item["status"] == "done":
                    db.execute("UPDATE cases SET closing_try = NULL, intake_sync_at = NULL WHERE id = ?", (case["id"],))
                return item
            attempt = db.execute("SELECT * FROM case_tries WHERE id = ? AND case_id = ?",
                                 (try_id, case["id"])).fetchone()
            if attempt is None:
                return item
            if item["status"] == "done":
                if attempt["undone"] is not None or attempt["result"] != GREEN:
                    item = intake.reopen_reversed(item["id"], try_id)
                    db.execute("UPDATE cases SET closing_try = NULL, intake_sync_at = NULL WHERE id = ? AND closing_try = ?",
                               (case["id"], try_id))
                return item
            revision = attempt["intake_revision"]
            if revision is not None and (attempt["undone"] is not None or attempt["result"] != GREEN):
                item = intake.invalidate_result(item["id"], revision)
            elif attempt["result"] == GREEN and revision is not None:
                item = intake.done(item["id"], attempt["settled_by"] or attempt["by"], attempt["course"],
                                   revision, try_id)
                if item["status"] == "done":
                    return item
            db.execute("UPDATE cases SET status = 'open', closed = NULL, closing_try = NULL, intake_sync_at = NULL "
                       "WHERE id = ? AND closing_try = ?", (case["id"], try_id))
            return item

    def pending_intakes(self, limit: int = 24) -> List[str]:
        with self._db() as db:
            return [row["ref"] for row in db.execute("SELECT ref FROM cases WHERE intake_sync_at IS NOT NULL "
                                                     "ORDER BY intake_sync_at, id LIMIT ?", (limit,))]

    def pending_intake_note(self, item_id: str, try_id: int) -> bool:
        with self._db() as db:
            return db.execute("SELECT 1 FROM cases WHERE source = 'intake' AND ref = ? AND closing_try = ? "
                              "AND status = 'closed' AND intake_sync_at IS NOT NULL", (item_id, try_id)).fetchone() is not None

    def finish_intake_note(self, item_id: str, try_id: int) -> None:
        with self._db() as db:
            db.execute("UPDATE cases SET intake_sync_at = NULL WHERE source = 'intake' AND ref = ? "
                       "AND closing_try = ? AND status = 'closed'", (item_id, try_id))

    def defer_intake(self, item_id: str) -> None:
        with self._db() as db:
            db.execute("UPDATE cases SET intake_sync_at = ? WHERE source = 'intake' AND ref = ? "
                       "AND intake_sync_at IS NOT NULL", (self.clock(), item_id))

    def describe_course(self, course: str, *, action: str = "", harmless: Optional[bool] = None,
                        undo: Optional[str] = None, source: str = "") -> Dict[str, Any]:
        """Say what a course is: its action, whether it is harmless, how it is undone ("" when nothing needs undoing).
        The starting library uses this for the manual's entries; a person may describe a course of their own."""
        profile = profile_of(action, undo)
        if harmless is not None and profile["class"] in ("", "jeremy"):
            profile["harmless"] = bool(harmless)
        with self._db() as db:
            self._profile_tx(db, course, profile, source)
        return self.profile(course)

    def _profile_tx(self, db: sqlite3.Connection, course: str, profile: Dict[str, Any], source: str) -> None:
        key = course_key(course)
        if not key:
            raise ValueError("Say what the course is.")
        old = db.execute("SELECT * FROM course_profiles WHERE course_key = ?", (key,)).fetchone()
        harmless = profile.get("harmless")
        undo = profile.get("undo")
        if old is not None:
            harmless = old["harmless"] if harmless is None else harmless
            undo = old["undo"] if undo is None else undo
            action = profile["action"] or old["action"]
        else:
            action = profile["action"]
        db.execute("INSERT OR REPLACE INTO course_profiles (course_key, course, action, harmless, undo, source, at) "
                   "VALUES (?,?,?,?,?,?,?)", (key, " ".join(str(course).split())[:400], action,
                                              None if harmless is None else int(bool(harmless)),
                                              None if undo is None else str(undo)[:200],
                                              (old["source"] if old is not None and not source else str(source)[:80]),
                                              self.clock()))

    def profile(self, course: str) -> Dict[str, Any]:
        with self._db() as db:
            row = db.execute("SELECT * FROM course_profiles WHERE course_key = ?", (course_key(course),)).fetchone()
        if row is None:
            return {"action": "", "harmless": None, "undo": None, "source": "", "class": ""}
        p = profile_of(row["action"], row["undo"])
        return {"action": row["action"], "class": p["class"],
                "harmless": None if row["harmless"] is None else bool(row["harmless"]),
                "undo": row["undo"], "source": row["source"]}

    def settle(self, try_id: int, result: str, confirmed: str, *, pending_only: bool = False,
               by: str = "") -> Dict[str, Any]:
        """A try whose result was not known yet is now known. The earlier result is kept beside the new one."""
        if result not in RESULTS:
            raise ValueError("The result is green, red, partial or unknown.")
        now = self.clock()
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM case_tries WHERE id = ?", (int(try_id),)).fetchone()
            if row is None:
                raise KeyError(try_id)
            if pending_only and row["result"] not in (UNKNOWN, result):
                raise NotYet("That attempt already has a different recorded outcome.")
            if row["result"] != result:
                db.execute("UPDATE case_tries SET result = ?, confirmed = ?, was = ?, changed = ?, settled_by = ? "
                           "WHERE id = ?",
                           (result, str(confirmed)[:200], (row["was"] + " " if row["was"] else "") + row["result"],
                            now, str(by)[:80], row["id"]))
                if result == GREEN and row["undone"] is None:
                    db.execute("UPDATE cases SET status = 'closed', closed = ?, closing_try = ?, "
                               "intake_sync_at = CASE WHEN source = 'intake' THEN ? ELSE NULL END "
                               "WHERE id = ? AND status != 'closed'", (now, row["id"], now, row["case_id"]))
                elif result != GREEN:
                    db.execute("UPDATE cases SET status = 'open', closed = NULL, intake_sync_at = ? "
                               "WHERE id = ? AND source = 'intake' AND closing_try = ?", (now, row["case_id"], row["id"]))
            return self._try(db.execute("SELECT * FROM case_tries WHERE id = ?", (row["id"],)).fetchone())

    def close(self, case_id: str, summary: str = "", *, closing_try: Optional[int] = None) -> Dict[str, Any]:
        """The matter is dealt with, whatever the last result was. ``summary`` is the program's own one-line account."""
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM cases WHERE id = ?", (str(case_id),)).fetchone()
            if row is None:
                raise KeyError(case_id)
            if closing_try is not None and (row["closing_try"] != closing_try or row["status"] != "closed"):
                return self._case(db, row)
            db.execute("UPDATE cases SET status = 'closed', closed = COALESCE(closed, ?), summary = ?, "
                       "closing_try = ?, intake_sync_at = CASE WHEN ? IS NULL THEN NULL ELSE intake_sync_at END WHERE id = ?",
                       (self.clock(), " ".join(str(summary or row["summary"]).split())[:600],
                        closing_try, closing_try, row["id"]))
            return self._case(db, db.execute("SELECT * FROM cases WHERE id = ?", (row["id"],)).fetchone())

    def seed_many(self, records: List[Dict[str, Any]]) -> Dict[str, int]:
        """The starting library (blueprint 9.3), in one transaction. Each record: ``source`` (where it comes from, in
        words: "the user manual", "Jeremy's protocols", "the test kit"), ``ref`` (stable, so seeding again adds
        nothing), ``situation``, ``course``, ``result`` (green or red where the source says so, else unknown),
        ``note`` and optionally ``action``/``harmless``/``undo`` for the course's profile. Library entries are kept
        apart from real results: they are written by "library:<source>", counted only as a modest first guess, and
        never as a result that was seen. Nothing is deleted when a source drops an entry."""
        added = skipped = 0
        now = self.clock()
        with self._db() as db:
            for r in records:
                situation = " ".join(str(r["situation"]).split())[:200]
                course = " ".join(str(r["course"]).split())[:400]
                key = course_key(course)
                if not key or not situation:
                    skipped += 1
                    continue
                ref = f"{r['ref']}"[:80]
                row = db.execute("SELECT * FROM cases WHERE source = 'library' AND ref = ?", (ref,)).fetchone()
                if row is None:
                    case_id = "L-" + secrets.token_hex(5)
                    db.execute("INSERT INTO cases (id, source, ref, situation, summary, status, created, closed) "
                               "VALUES (?, 'library', ?, ?, ?, 'closed', ?, ?)",
                               (case_id, ref, situation, f"from the starting library: {r['source']}"[:600], now, now))
                    self._put_shape(db, case_id, situation, "")
                else:
                    case_id = row["id"]
                if db.execute("SELECT 1 FROM case_tries WHERE case_id = ? AND course_key = ?", (case_id, key)).fetchone():
                    skipped += 1
                    continue
                n = db.execute("SELECT COUNT(*) FROM case_tries WHERE case_id = ?", (case_id,)).fetchone()[0] + 1
                result = r.get("result", UNKNOWN)
                result = result if result in RESULTS else UNKNOWN
                procedure, revision = evidence.procedure(key, r.get("action") or "", r.get("undo"), r.get("harmless"))
                db.execute("INSERT INTO case_tries (case_id, n, course, course_key, result, confirmed, by, at, build, "
                           "action,evidence_context,procedure_context,procedure_revision) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (case_id, n, course, key, result, str(r.get("note") or "")[:200],
                            f"library:{r['source']}"[:80], now, current_build(), str(r.get("action") or "")[:40],
                            evidence.context(situation), procedure, revision))
                if r.get("action") or r.get("harmless") is not None or r.get("undo") is not None:
                    profile = profile_of(r.get("action") or "", r.get("undo"))
                    if r.get("harmless") is not None and profile["class"] in ("", "jeremy"):
                        profile["harmless"] = bool(r["harmless"])
                    self._profile_tx(db, course, profile, f"library:{r['source']}")
                added += 1
        return {"added": added, "skipped": skipped}

    def library_counts(self) -> Dict[str, int]:
        with self._db() as db:
            return {r[0][len("library:"):]: r[1] for r in db.execute(
                "SELECT by, COUNT(*) FROM case_tries WHERE by LIKE 'library:%' GROUP BY by")}

    # ---- reading ---------------------------------------------------------------------------------------------------

    @staticmethod
    def _try(row: sqlite3.Row) -> Dict[str, Any]:
        keys = row.keys()
        get = (lambda k, d="": row[k] if k in keys else d)
        return {"id": row["id"], "n": row["n"], "course": row["course"], "result": row["result"],
                "result_words": RESULT_WORDS[row["result"]], "confirmed": row["confirmed"], "by": row["by"],
                "at": row["at"], "was": row["was"].split() if row["was"] else [], "build": get("build"),
                "action": get("action"), "undo": get("undo"), "undone": get("undone", None),
                "undone_how": get("undone_how"), "actor": get("actor"),
                "intake_revision": get("intake_revision", None), "settled_by": get("settled_by"),
                "original_evidence": {"context": evidence.read_context(get("evidence_context")),
                                      "incident_source": get("incident_source"), "incident_ref": get("incident_ref"),
                                      "procedure_revision": get("procedure_revision"),
                                      "procedure": json.loads(get("procedure_context")) if get("procedure_context") else None}}

    def _case(self, db: sqlite3.Connection, row: sqlite3.Row) -> Dict[str, Any]:
        tries = [self._try(t) for t in db.execute("SELECT * FROM case_tries WHERE case_id = ? ORDER BY n", (row["id"],))]
        for attempt in tries:
            attempt["evidence"] = dict(db.execute("SELECT * FROM jeremy_attempt_evidence WHERE attempt=?",
                                                 (attempt["id"],)).fetchone())
            attempt["evidence"]["corrections"] = [dict(r) for r in db.execute(
                "SELECT * FROM case_evidence_corrections WHERE attempt=? ORDER BY id", (attempt["id"],))]
        origin = evidence.binding(db, row["id"])
        return {"id": row["id"], "source": row["source"], "ref": row["ref"], "situation": row["situation"],
                "summary": row["summary"], "status": row["status"], "created": row["created"], "closed": row["closed"],
                "led_from": row["led_from"], "tries": tries,
                "incident_source": origin["incident_source"] if origin else "",
                "incident_ref": origin["incident_ref"] if origin else "",
                "reports": [dict(r) for r in db.execute("SELECT source,ref,recorded FROM case_reports WHERE case_id=? "
                                                        "ORDER BY recorded,source,ref", (row["id"],))]}

    # ---- how alike two matters are (her stepping stones and the series of Venn diagrams) ----------------------------

    @staticmethod
    def _groups(db: sqlite3.Connection) -> Dict[str, Any]:
        """Every shape of matter Jeremy holds, with its cases, and how rare each detail is among them."""
        groups: Dict[str, Dict[str, Any]] = {}
        for r in db.execute("SELECT s.shape_key, s.shape, c.id, c.situation FROM case_shapes s "
                            "JOIN cases c ON c.id = s.case_id"):
            g = groups.setdefault(r["shape_key"], {"shape": Shape.from_json(r["shape"]), "situations": [], "ids": []})
            g["ids"].append(r["id"])
            if r["situation"] not in g["situations"]:
                g["situations"].append(r["situation"])
        return {"groups": groups, "rarity": Rarity([g["shape"] for g in groups.values()])}

    def _query_shape(self, db: sqlite3.Connection, situation: str, detail: str = "", case_id: str = "") -> Shape:
        """The shape to compare: the program's current account when one is given, else the case's kept shape."""
        if case_id and not detail:
            row = db.execute("SELECT shape FROM case_shapes WHERE case_id = ?", (str(case_id),)).fetchone()
            if row is not None:
                return Shape.from_json(row["shape"])
        return shape_of(" ".join(str(situation).split())[:200], detail)

    def _near(self, db: sqlite3.Connection, situation: str, detail: str = "", case_id: str = "",
              index: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """The matters to learn from, closest first: the same shape (alike 1.0), then every other shape at least
        CLOSE_ENOUGH alike, each with how alike it is and why. Josie, 2026-11-27: "a proximity search", not "just a
        word search", "like a series of Venn diagrams"."""
        index = index or self._groups(db)
        mine = self._query_shape(db, situation, detail, case_id)
        near = []
        for key, g in index["groups"].items():
            c = closeness(mine, g["shape"], index["rarity"])
            if c.score >= CLOSE_ENOUGH:
                near.append({"key": key, "situations": g["situations"], "ids": g["ids"], "alike": c})
        near.sort(key=lambda n: (-n["alike"].score, n["situations"][0]))
        return near

    def alike(self, situation: str, detail: str = "", case_id: str = "", limit: int = 10) -> List[Dict[str, Any]]:
        """The matters alike to this one, for a person to read: each situation, how alike, and why."""
        with self._db() as db:
            return [{"situation": n["situations"][0], "cases": len(n["ids"]), "alike": round(n["alike"].score, 2),
                     "said": n["alike"].said()} for n in self._near(db, situation, detail, case_id)[:limit]]

    @staticmethod
    def chance(green: int, red: int, partial: int, library_fits: int = 0, library_misses: int = 0) -> float:
        """Chance of working, counted from results and starting from an even first guess (one imagined success and
        one imagined failure), so one lucky result is not read as a sure thing. A partial result counts as half.
        What the starting library says (its own cases, not results seen here) moves the first guess at half weight."""
        return ((green + 0.5 * partial + 0.5 * library_fits + 1.0)
                / (green + red + partial + 0.5 * (library_fits + library_misses) + 2.0))

    @staticmethod
    def how_sure(known: int) -> str:
        if known == 0:
            return "no result known yet"
        if known < 3:
            return f"only {known} result{'s' if known > 1 else ''} so far, too few to lean on"
        if known < 10:
            return f"a rough guess from {known} results"
        return f"from {known} results"

    def odds(self, situation: str, *, exact: bool = False, detail: str = "", case_id: str = "") -> Dict[str, Any]:
        """Every course tried in this matter and in matters alike to it, with how often it worked.

        Each case counts by how alike its matter is (1 for the same shape, less for a near one, nothing below
        CLOSE_ENOUGH), so the same matter always weighs more than a similar one, and a course that failed in this very
        matter is never outweighed by a near one at the same count. ``worked``, ``failed`` and ``partly`` are the plain
        counts; ``chance`` comes from the weighted ones. ``exact`` keeps to the one situation (used when following a
        trail, where each step is its own matter)."""
        with self._db() as db:
            weight: Dict[str, float] = {}
            alike_of: Dict[str, Any] = {}
            # Match observations to their own recorded context, not to a report's
            # editable current description. Legacy context stays explicitly unknown.
            held = []
            groups = {}
            unattributed = 0 if not exact else None
            exact_situation = " ".join(str(situation).split())[:200]
            prefix = evidence.EXACT_CANDIDATES if exact else ""
            restriction = " WHERE t.id IN (SELECT id FROM candidates)" if exact else ""
            for saved in db.execute(prefix + "SELECT t.*,c.situation,c.source AS case_source,c.ref AS case_ref,"
                                    "e.evidence_context AS learned_context,e.incident_source AS learned_source,"
                                    "e.incident_ref AS learned_ref,e.correction "
                                    "FROM case_tries t JOIN cases c ON c.id=t.case_id "
                                    "JOIN jeremy_attempt_evidence e ON e.attempt=t.id" + restriction,
                                    (exact_situation, exact_situation) if exact else ()):
                row = dict(saved)
                context = evidence.read_context(row["learned_context"])
                if context:
                    row["situation"] = context["situation"]
                    shape = Shape.from_json(context["shape"])
                else:
                    if unattributed is not None:
                        unattributed += 1
                    continue  # history remains on its case, but its original context is unknown
                group = groups.setdefault(shape.key(), {"shape": shape, "situations": [], "ids": []})
                group["ids"].append(row["id"])
                if row["situation"] not in group["situations"]:
                    group["situations"].append(row["situation"])
                held.append(row)
            held.sort(key=lambda r: (r["at"], r["id"]))
            if exact:
                situations, basis = [" ".join(str(situation).split())[:200]], "that matter"
                ids = [r["id"] for r in held if r["situation"] == situations[0]]
                weight = {i: 1.0 for i in ids}
            else:
                near = self._near(db, situation, detail, case_id,
                                  index={"groups": groups, "rarity": Rarity([g["shape"] for g in groups.values()])})
                for n in near:
                    for i in n["ids"]:
                        weight[i] = n["alike"].score
                        alike_of[i] = n
            if not weight:
                return {"basis": "nothing like it yet", "situations": [], "courses": [],
                        "unattributed_history": unattributed}
            rows = [r for r in held if r["id"] in weight]
            # Past rule answers and library seeds remain historical evidence. Only the
            # owner's complete current wording is eligible as a protocol recommendation.
            # Explicit non-protocol actions on the same case keep their ordinary behavior.
            def is_protocol(row):
                return (row["by"] == "library:Jeremy's protocols" or row["action"] == "protocol"
                        or (not row["action"] and row["situation"].startswith("protocol: ")))
            if any(is_protocol(r) for r in rows):
                current_refs, current_situations = {}, {}
                for view in read_protocol_views(db):
                    course = (" ".join(protocol_course_text(view["content"]).split())
                              if view["status"] == "active" else None)
                    if course is not None:
                        current_refs[protocol_reference(view)] = course
                    situation_key = " ".join(f"protocol: {view['topic']}".split())
                    # Cases normalize whitespace and bound their situation. A collision or
                    # lost topic tail cannot honestly identify which rule an old try used.
                    bounded_key = situation_key[:200]
                    current_situations[bounded_key] = (
                        None if len(situation_key) > 200 or bounded_key in current_situations else course)
                def eligible(row):
                    if not is_protocol(row):
                        return True
                    if row["by"] == "library:Jeremy's protocols":
                        return (row["case_source"] == "library"
                                and current_refs.get(row["case_ref"]) == row["course"])
                    return current_situations.get(row["situation"]) == row["course"]
                rows = [r for r in rows if eligible(r)]
            rows.sort(key=lambda r: (r["at"], r["id"]))
            profiles = {r["course_key"]: r for r in db.execute("SELECT * FROM course_profiles")}
        if not exact:
            # Said from where something was actually tried: a case opened just now, with nothing tried on it yet,
            # is not yet anything to learn from.
            tried = {r["id"] for r in rows}
            same = [n for n in near if n["alike"].score >= 1.0 and tried & set(n["ids"])]
            others = [n for n in near if n["alike"].score < 1.0 and tried & set(n["ids"])]
            situations = [x for n in same + others for x in n["situations"]]
            if same and others:
                basis = f"the same kind of matter and {len(others)} similar one{'s' if len(others) > 1 else ''}"
            elif same:
                basis = "the same kind of matter"
            elif others:
                basis = "similar matters"
            else:
                return {"basis": "nothing like it yet", "situations": [], "courses": []}
        # The original outcome counts are history. A current recommendation gets
        # at most one vote per independently identified incident and procedure.
        # Every report is retained. Unlinked reports, conflicting reports, stale
        # copies and unknown legacy context cannot manufacture independent evidence.
        build, now = current_build(), self.clock()
        last_on_build = {}
        if build != "unknown":
            for row in held:
                if (row["build"] == build and row["result"] != UNKNOWN
                        and not str(row["by"]).startswith("library:")):
                    last_on_build[(row["course_key"], row["case_id"], row["learned_source"], row["learned_ref"])] = row
        qualified, incidents, excluded = {}, {}, {}
        for (key, case, source, ref), row in last_on_build.items():
            why = ""
            prof = profiles.get(key)
            policy = profile_of(prof["action"] if prof else "", prof["undo"] if prof else None)
            harmless = policy["harmless"] if prof is None or prof["harmless"] is None else bool(prof["harmless"])
            _, revision = evidence.procedure(key, policy["action"], policy["undo"], harmless)
            if not row["learned_source"] or not row["learned_ref"]:
                why = "incident identity not established"
            elif not row["learned_context"] or not row["procedure_revision"]:
                why = "original context or procedure not recorded"
            elif row["procedure_revision"] != revision:
                why = "procedure revision differs"
            if why:
                if row["id"] in weight:
                    excluded.setdefault(key, {}).setdefault(why, 0)
                    excluded[key][why] += 1
                continue
            incidents.setdefault((key, row["learned_source"], row["learned_ref"]), []).append(row)
        for (key, source, ref), reports in incidents.items():
            # All reports of an incident must agree; a later copied report cannot
            # refresh the age or erase a reversed/contradictory observation.
            if not any(r["id"] in weight for r in reports):
                continue
            reason = ("conflicting incident contexts" if len({r["learned_context"] for r in reports}) != 1 else
                      "conflicting incident reports" if len({r["result"] for r in reports}) != 1 else
                      "reversed incident observation" if any(r["undone"] is not None for r in reports) else
                      "stale or future incident observation" if any(not 0 <= now-r["at"] <= STALE_DAYS*86400
                                                                     for r in reports) else "")
            if reason:
                excluded.setdefault(key, {}).setdefault(reason, 0)
                excluded[key][reason] += 1
                continue
            representative = min(reports, key=lambda r: (r["at"], r["id"]))
            qualified.setdefault(key, []).append((representative, min(weight[r["id"]] for r in reports)))
        courses: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            w = weight[r["id"]]
            c = courses.setdefault(r["course_key"], {"course": r["course"], GREEN: 0, RED: 0, PARTIAL: 0, UNKNOWN: 0,
                                                     "w": {GREEN: 0.0, RED: 0.0, PARTIAL: 0.0},
                                                     "worked_on": set(), "last_known": None,
                                                     "lib": {GREEN: 0, RED: 0, PARTIAL: 0, UNKNOWN: 0},
                                                     "lib_w": {GREEN: 0.0, RED: 0.0}, "lib_from": set(),
                                                     "alike": {}, "on_similar": 0})
            near = alike_of.get(r["id"])
            if near is not None and near["alike"].score < 1.0:
                c["alike"].setdefault(near["key"], near)
            if str(r["by"]).startswith("library:"):        # the starting library: a first guess, never a seen result
                c["lib"][r["result"]] += 1
                if r["result"] in (GREEN, RED):
                    c["lib_w"][r["result"]] += w
                c["lib_from"].add(r["by"][len("library:"):])
                continue
            if r["result"] == GREEN or not c.get("green_wording"):  # shown as last written when it worked
                c["course"] = r["course"]
                c["green_wording"] = c.get("green_wording") or r["result"] == GREEN
            c[r["result"]] += 1
            if r["result"] in c["w"]:
                c["w"][r["result"]] += w
                if w < 1.0:
                    c["on_similar"] += 1
            if r["result"] == GREEN:
                c["worked_on"].add(r["build"] or "unknown")
            if r["result"] != UNKNOWN:
                c["last_known"] = r["at"]
        out = []
        for key, c in courses.items():
            known = c[GREEN] + c[RED] + c[PARTIAL]
            known_w = round(c["w"][GREEN] + c["w"][RED] + c["w"][PARTIAL], 3)
            lib = c["lib"]
            observations = qualified.get(key, [])
            current_counts = {result: 0 for result in (GREEN, RED, PARTIAL)}
            current_weights = {result: 0.0 for result in current_counts}
            for observation, similarity in observations:
                current_counts[observation["result"]] += 1
                current_weights[observation["result"]] += similarity
            p = self.chance(current_weights[GREEN], current_weights[RED], current_weights[PARTIAL],
                            c["lib_w"][GREEN], c["lib_w"][RED])
            current = {
                "build": build, "known_cases": len(observations), "known_w": round(sum(current_weights.values()), 3),
                "known_incidents": len(observations), "excluded": excluded.get(key, {}),
                "worked": current_counts[GREEN], "failed": current_counts[RED], "partly": current_counts[PARTIAL],
                "observed_chance": round(self.chance(current_weights[GREEN], current_weights[RED],
                                                     current_weights[PARTIAL]), 3),
            }
            prof = profiles.get(key)
            p_action = prof["action"] if prof is not None else ""
            p_undo = prof["undo"] if prof is not None else None
            base = profile_of(p_action, p_undo)
            harmless = base["harmless"] if prof is None or prof["harmless"] is None else bool(prof["harmless"])
            sure = self.how_sure(len(observations)) + f" from independently identified incidents; {known} historical attempt reports kept"
            if c["on_similar"]:
                sure += (f", {c['on_similar']} of them on similar matters, counted by how alike they are "
                         f"(worth {known_w:g} results together)")
            alike = [{"situation": n["situations"][0], "alike": round(n["alike"].score, 2), "said": n["alike"].said()}
                     for n in sorted(c["alike"].values(), key=lambda n: -n["alike"].score)][:3]
            out.append({"course": c["course"], "key": key, "worked": c[GREEN], "failed": c[RED],
                        "partly": c[PARTIAL], "not_known": c[UNKNOWN], "chance": round(p, 3),
                        "current_evidence": current,
                        "how_sure": sure, "known": known, "known_w": known_w, "on_similar": c["on_similar"],
                        "alike": alike,
                        "worked_on": sorted(c["worked_on"]), "last_known": c["last_known"],
                        "action": base["action"], "harmless": harmless, "undo": base["undo"],
                        "library": {"fits": lib[GREEN], "misses": lib[RED], "from": sorted(c["lib_from"])},
                        "said": (f"{c[GREEN]} recorded successes in {known} historical attempt reports"
                                 + (f" ({c[PARTIAL]} partly)" if c[PARTIAL] else "")
                                 if known else
                                 f"never tried for real; the starting library ({', '.join(sorted(c['lib_from']))}) "
                                 f"has it fit {lib[GREEN]} of {lib[GREEN] + lib[RED]} of its cases"
                                 if lib[GREEN] + lib[RED] else
                                 f"in the starting library ({', '.join(sorted(c['lib_from']))}), not tried yet"
                                 if c["lib_from"] and not c[UNKNOWN] else "tried, result not known yet")
                                + (f"; the starting library has it fit {lib[GREEN]} of {lib[GREEN] + lib[RED]} of its cases"
                                   if known and lib[GREEN] + lib[RED] else "")
                                + (f"; learned from {alike[0]['situation']}, {alike[0]['said']}" if alike else "")})
        out.sort(key=lambda c: (-c["chance"], -c["current_evidence"]["known_w"], c["course"]))
        return {"basis": basis, "situations": situations, "courses": out, "unattributed_history": unattributed}

    # ---- verify-or-ask, trails and the safety gate when choosing ---------------------------------------------------

    @staticmethod
    def _current_score(course: Dict[str, Any]) -> float:
        evidence = course.get("current_evidence", {})
        return evidence["observed_chance"] if evidence.get("known_cases") else 0.5

    def check(self, course: Dict[str, Any]) -> Dict[str, str]:
        """Verify-or-ask for one course: lean on it, check first, or ask. Always with the reason."""
        if not course["known"]:
            return {"do": "untried", "why": "no result is known for it yet"}
        build = current_build()
        if course["worked"] and (build == "unknown" or build not in course["worked_on"]):
            return {"do": "check first",
                    "why": f"it worked on build {', '.join(course['worked_on'])}, and this is {build}; "
                           "current applicability has not been established"}
        if course["last_known"] is not None:
            days = (self.clock() - course["last_known"]) / 86400.0
            if days > STALE_DAYS:
                return {"do": "check first", "why": f"its last known result is {int(days)} days old"}
        if "current_evidence" in course:
            evidence = course["current_evidence"]
            if build == "unknown" or evidence["build"] != build or not evidence["known_cases"]:
                reasons = "; ".join(evidence.get("excluded", {}))
                return {"do": "check first", "why": "no recent, unreversed outcome qualifies on the running build"
                        + (f": {reasons}" if reasons else "")}
            if course["known"] < LEAN_ON:
                return {"do": "ask", "why": f"only {course['known']} recorded outcomes, fewer than {LEAN_ON}"}
            if evidence["known_cases"] < LEAN_ON or evidence["known_w"] < LEAN_ON:
                return {"do": "ask", "why": f"{evidence['known_cases']} independently identified incidents, worth "
                        f"{evidence['known_w']:g} similar cases together; {LEAN_ON} are needed"}
            if not evidence["worked"] or evidence["observed_chance"] <= 0.5:
                return {"do": "ask", "why": "the recorded outcomes on this build do not support a successful course"}
            return {"do": "lean on it", "why": f"current results across {evidence['known_cases']} independently identified incidents "
                    f"on build {build}"}
        if course["known"] < LEAN_ON:
            return {"do": "ask", "why": f"only {course['known']} result{'s' if course['known'] > 1 else ''}, "
                                        f"fewer than {LEAN_ON}"}
        if course.get("known_w", course["known"]) < LEAN_ON:
            # Results on matters only alike to this one count by how alike they are, so they need more of them.
            return {"do": "ask", "why": f"{course['known']} results, but {course.get('on_similar', 0)} of them on "
                                        f"similar matters only, worth {course['known_w']:g} together, fewer than {LEAN_ON}"}
        return {"do": "lean on it", "why": self.how_sure(course["known"])}

    def trail(self, situation: str, case_id: str = "", depth: int = 2, limit: int = 12) -> List[Dict[str, Any]]:
        """Trails of association beyond one step ("Every memory is a stepping stone to and from somewhere"): what led
        to a case and what it led to, and other matters where the same course worked. Each step says why it was
        taken. Breadth first, at most ``depth`` steps and ``limit`` matters."""
        start = " ".join(str(situation).split())[:200]
        found: List[Dict[str, Any]] = []
        seen = {start}
        frontier = [(start, str(case_id or ""))]
        with self._db() as db:
            seen.update(x for n in self._near(db, start, case_id=str(case_id or "")) for x in n["situations"])
            for step in range(1, max(0, int(depth)) + 1):
                nxt: List[tuple] = []
                for here, one_case in frontier:
                    ids = [one_case] if one_case else [r["id"] for r in db.execute(
                        "SELECT id FROM cases WHERE situation = ? ORDER BY created DESC LIMIT 50", (here,))]
                    links: List[tuple] = []
                    for cid in ids:
                        row = db.execute("SELECT led_from FROM cases WHERE id = ?", (cid,)).fetchone()
                        if row is not None and row["led_from"]:
                            src = db.execute("SELECT id, situation FROM cases WHERE id = ?", (row["led_from"],)).fetchone()
                            if src is not None:
                                links.append((src["situation"], src["id"], f"what led to it: case {src['id']}"))
                        for led in db.execute("SELECT id, situation FROM cases WHERE led_from = ? LIMIT 20", (cid,)):
                            links.append((led["situation"], led["id"], f"what it led to: case {led['id']}"))
                    worked = [r["course_key"] for r in db.execute(
                        "SELECT DISTINCT t.course_key FROM case_tries t JOIN cases c ON c.id = t.case_id "
                        "WHERE c.situation = ? AND t.result = 'green' AND t.by NOT LIKE 'library:%'", (here,))]
                    for key in worked[:10]:
                        for other in db.execute(
                                "SELECT DISTINCT c.situation, t.course FROM case_tries t JOIN cases c ON c.id = t.case_id "
                                "WHERE t.course_key = ? AND t.result = 'green' AND c.situation != ? "
                                "AND t.by NOT LIKE 'library:%' LIMIT 20",
                                (key, here)):
                            links.append((other["situation"], "", f"“{other['course']}” worked both there and here"))
                    for there, cid, why in links:
                        if there in seen:
                            continue
                        seen.add(there)
                        found.append({"situation": there, "step": step, "why": why, "from": here})
                        nxt.append((there, cid))
                        if len(found) >= limit:
                            return found
                frontier = nxt
                if not frontier:
                    break
        return found

    def suggest(self, situation: str, case_id: str = "", limit: int = 5, *, urgency: str = "medium",
                actor: str = "a person", up_to: str = "the owner", detail: str = "") -> Dict[str, Any]:
        """What to try next, best chance first, through the safety gate.

        Courses with known results come first, ranked by chance. A course already tried on this case without a green
        light goes to the end, marked, so it is never offered first again. A course whose result has never been
        known goes after every known one, and is offered only when it is harmless and undoable. When the near
        matters give fewer than two courses, trails are followed as far as the urgency allows. Each offered course
        says whether to lean on it, check first or ask; ``next`` says what to do now, and when the list has run out,
        ``investigation`` carries everything that was tried and the held courses."""
        from .pub_manager_decision import canonical_urgency
        urgency = canonical_urgency(urgency)
        found = self.odds(situation, case_id=case_id, detail=detail)
        here: Dict[str, str] = {}
        tried_here: List[Dict[str, Any]] = []
        if case_id:
            with self._db() as db:
                for t in db.execute("SELECT * FROM case_tries WHERE case_id = ? ORDER BY n", (case_id,)):
                    here[t["course_key"]] = t["result"]
                    tried_here.append(self._try(t))

        def marked(c: Dict[str, Any], via: str = "", step: int = 0) -> Dict[str, Any]:
            g = gate(c["action"], actor)
            c = dict(c, gate=g, check=self.check(c))
            if via:
                c.update(via=via, step=step)
            if not g["may"]:
                c["offered"], c["not_offered_because"] = False, g["why"]
            elif not c["known"] and not (c["harmless"] and c["undo"] is not None):
                c["offered"] = False
                c["not_offered_because"] = "its result has never been known, and it is not known to be harmless and undoable"
            else:
                c["offered"] = True
            return c

        known = [marked(c) for c in found["courses"] if c["key"] not in here and c["known"]]
        unknown = [marked(c) for c in found["courses"] if c["key"] not in here and not c["known"]]
        done_here = [dict(marked(c), here=RESULT_WORDS[here[c["key"]]], offered=False)
                     for c in found["courses"] if c["key"] in here]
        dug: Dict[str, Any] = {"allowed": DIG[urgency], "steps": 0, "trail": []}
        trail_known: List[Dict[str, Any]] = []
        if sum(1 for c in known + unknown if c["offered"]) < 2:
            steps = self.trail(situation, case_id, depth=DIG[urgency])
            dug["trail"] = steps
            dug["steps"] = max((s["step"] for s in steps), default=0)
            have = {c["key"] for c in found["courses"]}
            for s in steps:
                for c in self.odds(s["situation"], exact=True)["courses"]:
                    if c["key"] in have or c["key"] in here or not c["known"]:
                        continue
                    have.add(c["key"])
                    trail_known.append(marked(c, via=f"from a related matter ({s['why']})", step=s["step"]))
        dug["said"] = (f"Priority {urgency} allows {DIG[urgency]} step{'s' if DIG[urgency] > 1 else ''} of association"
                       + (f"; {dug['steps']} taken" if dug["trail"] else "; none needed" if len(known + unknown) >= 2
                          else "; nothing further along"))
        # What led to this case, and what it led to, is always shown, even when no digging was needed for courses.
        dug["came_from"] = [s for s in (dug["trail"] or (self.trail(situation, case_id, depth=1) if case_id else []))
                            if s["step"] == 1 and s["why"].startswith(("what led to it", "what it led to"))]
        if dug["came_from"]:
            dug["said"] += "; " + "; ".join(f"{s['why'].split(':')[0]}: “{s['situation']}”" for s in dug["came_from"])
        def relevance(course: Dict[str, Any]):
            return (course["check"]["do"] == "lean on it", self._current_score(course), course["chance"])

        known.sort(key=relevance, reverse=True)
        trail_known.sort(key=lambda c: (c["step"], *(-float(x) for x in relevance(c))))
        ranked = known[:limit] + trail_known[:limit] + [c for c in unknown if c["offered"]][:limit] + done_here
        not_offered = [c for c in known + trail_known + unknown if not c["offered"]]
        ranked = [c for c in ranked if c["offered"] or c.get("here")]
        result = {"basis": found["basis"], "courses": ranked, "not_offered": not_offered, "urgency": urgency,
                  "dug": dug, "unattributed_history": found.get("unattributed_history", 0)}
        result["next"] = self._next(ranked, urgency, tried_here, up_to, not_offered=not_offered, situation=situation, case_id=case_id)
        result["pass_up"] = result["next"].get("pass_up")
        held = ""
        if not ranked and not_offered:
            held = (f"\nThe record lists {len(not_offered)} course{'s' if len(not_offered) > 1 else ''} for this, but "
                    "none is offered: " + "; ".join(f"{c['course']} ({c['not_offered_because']})"
                                                     for c in not_offered[:3])
                    + (f"; and {len(not_offered) - 3} more" if len(not_offered) > 3 else "") + ".")
        first = (self.explain(ranked, found["basis"]) if ranked or not not_offered
                 else "Nothing like this has been tried for real yet.")
        result["said"] = first + held + "\n" + result["next"]["said"]
        return result

    def _next(self, ranked: List[Dict[str, Any]], urgency: str, tried_here: List[Dict[str, Any]],
              up_to: str, *, not_offered=(), situation: str = "", case_id: str = "") -> Dict[str, Any]:
        """Choose a course or request investigation without granting execution authority."""
        pending = [t for t in tried_here if t["result"] == UNKNOWN or
                   (t["result"] in (RED, PARTIAL) and t.get("undo") and t.get("undone") is None)]
        if pending:
            return {"do": "await outcome", "said": "Resolve outstanding outcomes or required undo before another attempt.",
                    "pending": pending}
        fresh = [c for c in ranked if c["offered"] and not c.get("here")]
        if not fresh:
            # The intake sender is a routing hint, not evidence of the cause or permission to act.
            sender = situation.partition(":")[0].strip().casefold()
            consult = {"e_pete": "E-Pete", "alex": "Alex", "pub_manager": "Pub Manager"}.get(sender)
            if consult is None and urgency == "critical":
                consult = "E-Pete"
            said = ("Known eligible courses exhausted. Continue investigation; preserve the objective and "
                    "unaffected operations. " + (f"Consult {consult}. " if consult else
                    "Determine the relevant specialist from additional evidence. ") +
                    "Refer unresolved production decisions to the Pub Manager; retain the designated escalation route.")
            return {"do": "investigate", "said": said, "investigation": {
                "situation": situation, "case_id": case_id, "tried": tried_here,
                "held": [{"course": c["course"], "reason": c["not_offered_because"]} for c in not_offered],
                "consult": consult, "decision_referral": "Pub Manager", "escalation_destination": up_to,
                "execution_authorized": False, "status": "proposed"}}
        top = fresh[0]
        ask_ok = ASK[urgency]
        if top["check"]["do"] in ("ask", "check first") and ask_ok:
            from .question_chooser import Possibility, Question, choose
            options = [c for c in fresh if c["known"]][:3] or fresh[:2]
            questions = [Question(f"Has “{top['course']}” already been tried on this, outside the record",
                                  {"yes": [c["course"] for c in options if c is not top], "no": [c["course"] for c in options]},
                                  legibility=0.9, reversibility=1.0)]
            chosen = choose([Possibility(c["course"], self._current_score(c)) for c in options], questions,
                            ask_between="Which should go first: {a}, or {b}")
            if chosen["ask"]:
                return {"do": "ask", "question": chosen["question"], "chooser": chosen,
                        "said": f"Ask before trying: {chosen['question']} ({top['course']}: {top['check']['why']}; "
                                f"{chosen['why']}.)"}
            return {"do": "try", "course": top["course"], "chooser": chosen,
                    "said": f"Try {top['course']} next, but {top['check']['do']}: {top['check']['why']}. "
                            f"No question asked: {chosen['why']}."}
        if top["check"]["do"] in ("ask", "check first"):
            return {"do": "try", "course": top["course"],
                    "said": f"Try {top['course']} next ({top['check']['do']}: {top['check']['why']}). At {urgency} "
                            "priority no question is asked: "
                            + ("a critical matter is not held up by one." if urgency == "critical"
                               else "a small matter does not take a person's time.")}
        if top["check"]["do"] == "untried":
            return {"do": "try", "course": top["course"],
                    "said": f"Try {top['course']} next. It has never been tried, but it is harmless and "
                            f"{'can be undone' if top.get('undo') else 'leaves nothing to undo'}."}
        return {"do": "try", "course": top["course"],
                "said": f"Try {top['course']} next: lean on it ({top['check']['why']})."}

    @staticmethod
    def explain(courses: List[Dict[str, Any]], basis: str) -> str:
        """The ranking in plain words, so a person can read why."""
        if not courses:
            return "Nothing like this has been dealt with before, so there is nothing to go on yet."
        lines = []
        for i, c in enumerate(courses, 1):
            tail = f"; already tried on this one: {c['here']}" if c.get("here") else ""
            via = f"; {c['via']}" if c.get("via") else ""
            check = f"; {c['check']['do']}" if c.get("check") and not c.get("here") else ""
            lines.append(f"{i}. {c['course']} ({c['said']}, {c['how_sure']}{via}{check}{tail})")
        return f"From {basis}, best chance first:\n" + "\n".join(lines)

    def recent(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._db() as db:
            return [self._case(db, r) for r in db.execute(
                "SELECT * FROM cases WHERE source != 'library' ORDER BY created DESC LIMIT ?", (int(limit),))]

    def situations(self) -> List[Dict[str, Any]]:
        """Each kind of matter, how often it came up and its courses' odds: the library's overview."""
        with self._db() as db:
            rows = db.execute("SELECT situation, SUM(source != 'library') AS n, "
                              "SUM(status = 'open' AND source != 'library') AS open, SUM(source = 'library') AS lib "
                              "FROM cases GROUP BY situation ORDER BY n DESC, situation").fetchall()
        # Each kind of matter with its own record only. Matters alike to one another are weighed on the item in front of
        # Jeremy (suggest); here they would count the same result in several rows, and the alike search for every row
        # took 28 seconds on a store of 3,000 cases (measured 2026-12-16). Counted alone it is a plain lookup.
        return [{"situation": r["situation"], "cases": r["n"], "open": r["open"], "from_the_library": r["lib"],
                 "courses": self.odds(r["situation"], exact=True)["courses"]} for r in rows]

    def counts(self) -> Dict[str, Any]:
        with self._db() as db:
            cases = db.execute("SELECT status, COUNT(*) FROM cases WHERE source != 'library' GROUP BY status").fetchall()
            tries = db.execute("SELECT result, COUNT(*) FROM case_tries WHERE by NOT LIKE 'library:%' "
                               "GROUP BY result").fetchall()
        return {"cases": {r[0]: r[1] for r in cases}, "tries": {r[0]: r[1] for r in tries},
                "library": self.library_counts()}


__all__ = ["JeremyCases", "situation_for_intake", "detail_for_intake", "manual_situation", "manual_course", "course_key", "gate",
           "profile_of", "current_build", "is_automatic", "NotYet", "Refused", "DIG", "ASK", "JEREMY_COURSES",
           "GREEN", "RED", "PARTIAL", "UNKNOWN", "RESULTS", "RESULT_WORDS"]
