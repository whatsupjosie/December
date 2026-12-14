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

No AI. No network. Works offline. Built by Claude Opus 5.5 (AI, Anthropic), 2026-12-14.
"""
from __future__ import annotations

import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

GREEN, RED, PARTIAL, UNKNOWN = "green", "red", "partial", "unknown"
RESULTS = (GREEN, RED, PARTIAL, UNKNOWN)
RESULT_WORDS = {GREEN: "worked", RED: "didn't work", PARTIAL: "partly worked", UNKNOWN: "not known yet"}

CLOSE_MATCH = 0.5          # share of situation words two situations must have in common to count as similar

_SCHEMA = """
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
"""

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
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(_SCHEMA)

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

    # ---- writing ---------------------------------------------------------------------------------------------------

    def open_case(self, source: str, ref: str, situation: str, led_from: str = "") -> Dict[str, Any]:
        """The case for this item, made the first time it is asked for. ``source`` and ``ref`` say where it came from
        (an intake item, a Cricket request); the same pair always gives back the same case."""
        source, ref = str(source)[:40], str(ref)[:80]
        with self._db() as db:
            row = db.execute("SELECT * FROM cases WHERE source = ? AND ref = ?", (source, ref)).fetchone()
            if row is None:
                case_id = "C-" + secrets.token_hex(5)
                db.execute("INSERT INTO cases (id, source, ref, situation, created, led_from) VALUES (?,?,?,?,?,?)",
                           (case_id, source, ref, " ".join(str(situation).split())[:200], self.clock(),
                            str(led_from)[:40]))
                row = db.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
            return self._case(db, row)

    def find(self, source: str, ref: str) -> Optional[Dict[str, Any]]:
        with self._db() as db:
            row = db.execute("SELECT * FROM cases WHERE source = ? AND ref = ?", (str(source)[:40], str(ref)[:80])).fetchone()
            return None if row is None else self._case(db, row)

    def record_try(self, case_id: str, course: str, result: str, confirmed: str = "", by: str = "") -> Dict[str, Any]:
        """One try and how it turned out. A green result closes the case ("if we get the green light, then we are
        done"); any other result leaves it open for the next try."""
        course = " ".join(str(course).split())[:400]
        if not course_key(course):
            raise ValueError("Say what was tried.")
        if result not in RESULTS:
            raise ValueError("The result is green, red, partial or unknown.")
        now = self.clock()
        with self._db() as db:
            row = db.execute("SELECT * FROM cases WHERE id = ?", (str(case_id),)).fetchone()
            if row is None:
                raise KeyError(case_id)
            n = db.execute("SELECT COUNT(*) FROM case_tries WHERE case_id = ?", (row["id"],)).fetchone()[0] + 1
            cur = db.execute("INSERT INTO case_tries (case_id, n, course, course_key, result, confirmed, by, at) "
                             "VALUES (?,?,?,?,?,?,?,?)", (row["id"], n, course, course_key(course), result,
                                                          str(confirmed)[:200], str(by)[:80], now))
            if result == GREEN and row["status"] != "closed":
                db.execute("UPDATE cases SET status = 'closed', closed = ? WHERE id = ?", (now, row["id"]))
            return self._try(db.execute("SELECT * FROM case_tries WHERE id = ?", (cur.lastrowid,)).fetchone())

    def settle(self, try_id: int, result: str, confirmed: str) -> Dict[str, Any]:
        """A try whose result was not known yet is now known. The earlier result is kept beside the new one."""
        if result not in RESULTS:
            raise ValueError("The result is green, red, partial or unknown.")
        now = self.clock()
        with self._db() as db:
            row = db.execute("SELECT * FROM case_tries WHERE id = ?", (int(try_id),)).fetchone()
            if row is None:
                raise KeyError(try_id)
            if row["result"] != result:
                db.execute("UPDATE case_tries SET result = ?, confirmed = ?, was = ?, changed = ? WHERE id = ?",
                           (result, str(confirmed)[:200], (row["was"] + " " if row["was"] else "") + row["result"],
                            now, row["id"]))
                if result == GREEN:
                    db.execute("UPDATE cases SET status = 'closed', closed = ? WHERE id = ? AND status != 'closed'",
                               (now, row["case_id"]))
            return self._try(db.execute("SELECT * FROM case_tries WHERE id = ?", (row["id"],)).fetchone())

    def close(self, case_id: str, summary: str = "") -> Dict[str, Any]:
        """The matter is dealt with, whatever the last result was. ``summary`` is the program's own one-line account."""
        with self._db() as db:
            row = db.execute("SELECT * FROM cases WHERE id = ?", (str(case_id),)).fetchone()
            if row is None:
                raise KeyError(case_id)
            db.execute("UPDATE cases SET status = 'closed', closed = COALESCE(closed, ?), summary = ? WHERE id = ?",
                       (self.clock(), " ".join(str(summary or row["summary"]).split())[:600], row["id"]))
            return self._case(db, db.execute("SELECT * FROM cases WHERE id = ?", (row["id"],)).fetchone())

    # ---- reading ---------------------------------------------------------------------------------------------------

    @staticmethod
    def _try(row: sqlite3.Row) -> Dict[str, Any]:
        return {"id": row["id"], "n": row["n"], "course": row["course"], "result": row["result"],
                "result_words": RESULT_WORDS[row["result"]], "confirmed": row["confirmed"], "by": row["by"],
                "at": row["at"], "was": row["was"].split() if row["was"] else []}

    def _case(self, db: sqlite3.Connection, row: sqlite3.Row) -> Dict[str, Any]:
        tries = [self._try(t) for t in db.execute("SELECT * FROM case_tries WHERE case_id = ? ORDER BY n", (row["id"],))]
        return {"id": row["id"], "source": row["source"], "ref": row["ref"], "situation": row["situation"],
                "summary": row["summary"], "status": row["status"], "created": row["created"], "closed": row["closed"],
                "led_from": row["led_from"], "tries": tries}

    def _similar(self, db: sqlite3.Connection, situation: str) -> tuple:
        """The situations to learn from: the same one if it has been seen, otherwise ones sharing most of its words."""
        situation = " ".join(str(situation).split())[:200]
        seen = [r["situation"] for r in db.execute("SELECT DISTINCT situation FROM cases")]
        if situation in seen:
            return [situation], "the same kind of matter"
        mine = _words(situation)
        close = []
        for other in seen:
            theirs = _words(other)
            if mine and theirs and len(mine & theirs) / len(mine | theirs) >= CLOSE_MATCH:
                close.append(other)
        return close, "similar matters"

    @staticmethod
    def chance(green: int, red: int, partial: int) -> float:
        """Chance of working, counted from results and starting from an even first guess (one imagined success and
        one imagined failure), so one lucky result is not read as a sure thing. A partial result counts as half."""
        return (green + 0.5 * partial + 1.0) / (green + red + partial + 2.0)

    @staticmethod
    def how_sure(known: int) -> str:
        if known == 0:
            return "no result known yet"
        if known < 3:
            return f"only {known} result{'s' if known > 1 else ''} so far, too few to lean on"
        if known < 10:
            return f"a rough guess from {known} results"
        return f"from {known} results"

    def odds(self, situation: str) -> Dict[str, Any]:
        """Every course tried in this situation (or similar ones), with how often it worked."""
        with self._db() as db:
            situations, basis = self._similar(db, situation)
            if not situations:
                return {"basis": "nothing like it yet", "situations": [], "courses": []}
            marks = ",".join("?" * len(situations))
            rows = db.execute(f"SELECT t.course, t.course_key, t.result, t.at FROM case_tries t JOIN cases c "
                              f"ON c.id = t.case_id WHERE c.situation IN ({marks}) ORDER BY t.at", situations).fetchall()
        courses: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            c = courses.setdefault(r["course_key"], {"course": r["course"], GREEN: 0, RED: 0, PARTIAL: 0, UNKNOWN: 0})
            if r["result"] == GREEN or not c.get("green_wording"):  # shown as last written when it worked
                c["course"] = r["course"]
                c["green_wording"] = c.get("green_wording") or r["result"] == GREEN
            c[r["result"]] += 1
        out = []
        for key, c in courses.items():
            known = c[GREEN] + c[RED] + c[PARTIAL]
            p = self.chance(c[GREEN], c[RED], c[PARTIAL])
            out.append({"course": c["course"], "key": key, "worked": c[GREEN], "failed": c[RED],
                        "partly": c[PARTIAL], "not_known": c[UNKNOWN], "chance": round(p, 3),
                        "how_sure": self.how_sure(known),
                        "said": f"worked {c[GREEN]} of {known} time{'s' if known > 1 else ''}"
                                + (f" ({c[PARTIAL]} partly)" if c[PARTIAL] else "")
                                if known else "tried, result not known yet"})
        out.sort(key=lambda c: (-c["chance"], -(c["worked"] + c["failed"] + c["partly"]), c["course"]))
        return {"basis": basis, "situations": situations, "courses": out}

    def suggest(self, situation: str, case_id: str = "", limit: int = 5) -> Dict[str, Any]:
        """What to try next, best chance first. Anything already tried on this case without a green light goes to the
        end, marked, so a course that failed here is never offered first again."""
        found = self.odds(situation)
        here: Dict[str, str] = {}
        if case_id:
            with self._db() as db:
                for t in db.execute("SELECT course_key, result FROM case_tries WHERE case_id = ? ORDER BY n", (case_id,)):
                    here[t["course_key"]] = t["result"]
        fresh = [c for c in found["courses"] if c["key"] not in here]
        done_here = [dict(c, here=RESULT_WORDS[here[c["key"]]]) for c in found["courses"] if c["key"] in here]
        ranked = fresh[:limit] + done_here
        return {"basis": found["basis"], "courses": ranked, "said": self.explain(ranked, found["basis"])}

    @staticmethod
    def explain(courses: List[Dict[str, Any]], basis: str) -> str:
        """The ranking in plain words, so a person can read why."""
        if not courses:
            return "Nothing like this has been dealt with before, so there is nothing to go on yet."
        lines = []
        for i, c in enumerate(courses, 1):
            tail = f"; already tried on this one: {c['here']}" if c.get("here") else ""
            lines.append(f"{i}. {c['course']} ({c['said']}, {c['how_sure']}{tail})")
        return f"From {basis}, best chance first:\n" + "\n".join(lines)

    def recent(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._db() as db:
            return [self._case(db, r) for r in db.execute("SELECT * FROM cases ORDER BY created DESC LIMIT ?", (int(limit),))]

    def situations(self) -> List[Dict[str, Any]]:
        """Each kind of matter, how often it came up and its courses' odds: the library's overview."""
        with self._db() as db:
            rows = db.execute("SELECT situation, COUNT(*) AS n, SUM(status = 'open') AS open FROM cases "
                              "GROUP BY situation ORDER BY n DESC").fetchall()
        return [{"situation": r["situation"], "cases": r["n"], "open": r["open"],
                 "courses": self.odds(r["situation"])["courses"]} for r in rows]

    def counts(self) -> Dict[str, Any]:
        with self._db() as db:
            cases = db.execute("SELECT status, COUNT(*) FROM cases GROUP BY status").fetchall()
            tries = db.execute("SELECT result, COUNT(*) FROM case_tries GROUP BY result").fetchall()
        return {"cases": {r[0]: r[1] for r in cases}, "tries": {r[0]: r[1] for r in tries}}


__all__ = ["JeremyCases", "situation_for_intake", "manual_situation", "manual_course", "course_key",
           "GREEN", "RED", "PARTIAL", "UNKNOWN", "RESULTS", "RESULT_WORDS"]
