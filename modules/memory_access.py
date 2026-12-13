"""Asking to see one memory (the user's decision, 2026-12-13, her words):

    "nobody else can read the memories unless they have access to them, and that includes the crickets. If they want
    access to a specific memory, they can request it from Jeremy. And Jeremy can raise it to the person. And if the
    person authorizes it, then they can see it."

So the path is fixed and has three steps, each by a different hand:

1. **Asked.** A signed-in person who can't read a memory asks to see one memory: a character and either the memory's
   own id or, since they can't see the memories to pick one, a few words saying which memory they mean. The request goes into Jeremy's intake (modules/jeremy_queue.py), raised by Jeremy Cricket. A Cricket has no
   access of its own and asks nothing on its own: it has its user's permissions and no more.
2. **Raised.** Jeremy (whoever reads Jeremy's intake; the owner for now) settles which one memory it is, names the
   person the memory belongs to and raises the request to them. The person asking never chooses who decides.
3. **Decided.** Only that person allows or declines. Allowing opens that one memory to that one asker; nothing else.

Every step goes to the security log with who and which memory, never the memory's words. The asker's reason is kept
here for Jeremy and the person; it is not written to the log either.
"""
from __future__ import annotations

import hashlib
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

ASKED, RAISED, ALLOWED, DECLINED = "asked", "raised", "allowed", "declined"
MAX_OPEN_PER_ASKER = 10
MAX_WHY = 400

Log = Callable[[str, str, Optional[str], str], None]


def memory_id(content: str) -> str:
    """A memory's own id: stable across restarts, because a character's bank holds each line once and reloads it
    from the same words (modules/universal_memory_system.py load_from_db)."""
    return hashlib.sha256(str(content).encode("utf-8")).hexdigest()[:16]


class MemoryAccessError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def _key(user: Any) -> str:
    if not isinstance(user, str) or not user.strip() or len(user) > 128:
        raise MemoryAccessError(400, "Who? A person's name is needed.")
    return user.strip().casefold()


class MemoryAccess:
    def __init__(self, db_path: Path, log: Optional[Log] = None, clock: Callable[[], float] = time.time) -> None:
        self.path, self.log, self.clock = Path(db_path), log or (lambda *entry: None), clock
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS requests (
                    id TEXT PRIMARY KEY, asker_key TEXT NOT NULL, asker TEXT NOT NULL, character TEXT NOT NULL,
                    memory TEXT NOT NULL, why TEXT NOT NULL, status TEXT NOT NULL, asked REAL NOT NULL,
                    intake_id TEXT NOT NULL DEFAULT '', person_key TEXT NOT NULL DEFAULT '', person TEXT NOT NULL DEFAULT '',
                    raised_by TEXT NOT NULL DEFAULT '', raised REAL, decided REAL);
                CREATE INDEX IF NOT EXISTS idx_requests_asker ON requests(asker_key, status);
                CREATE INDEX IF NOT EXISTS idx_requests_person ON requests(person_key, status);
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

    @staticmethod
    def _out(row: sqlite3.Row) -> Dict[str, Any]:
        return {"id": row["id"], "asker": row["asker"], "character": row["character"], "memory": row["memory"],
                "why": row["why"], "status": row["status"], "asked": row["asked"], "intake_id": row["intake_id"],
                "person": row["person"], "raised_by": row["raised_by"], "raised": row["raised"],
                "decided": row["decided"]}

    def get(self, request_id: str) -> Optional[Dict[str, Any]]:
        with self._db() as db:
            row = db.execute("SELECT * FROM requests WHERE id = ?", (str(request_id),)).fetchone()
        return None if row is None else self._out(row)

    def _must(self, request_id: str) -> Dict[str, Any]:
        found = self.get(request_id)
        if found is None:
            raise MemoryAccessError(404, "There is no such request.")
        return found

    def ask(self, asker: str, character: str, memory: str, why: str = "") -> Dict[str, Any]:
        """Step 1. Asking again for the same memory while the first request is open returns the first one."""
        a = _key(asker)
        character, memory = str(character or "").strip(), str(memory or "").strip()
        why = str(why or "").strip()[:MAX_WHY]
        if not character or len(character) > 128 or len(memory) > 64 or not (memory or why):
            raise MemoryAccessError(400, "Which memory? Name the character, and say which memory you mean.")
        with self._db() as db:
            open_one = db.execute("SELECT * FROM requests WHERE asker_key = ? AND character = ? AND memory = ?"
                                  " AND why = ? AND status IN (?, ?)", (a, character, memory, why, ASKED, RAISED)).fetchone()
            if open_one is not None:
                return dict(self._out(open_one), new=False)
            if db.execute("SELECT COUNT(*) FROM requests WHERE asker_key = ? AND status IN (?, ?)",
                          (a, ASKED, RAISED)).fetchone()[0] >= MAX_OPEN_PER_ASKER:
                raise MemoryAccessError(429, "You have ten requests waiting already. Wait for an answer first.")
            request_id = "MA-" + uuid.uuid4().hex[:10]
            db.execute("INSERT INTO requests (id, asker_key, asker, character, memory, why, status, asked)"
                       " VALUES (?,?,?,?,?,?,?,?)", (request_id, a, asker.strip(), character, memory, why, ASKED,
                                                    self.clock()))
        self.log("MEMORY_ACCESS_ASKED", asker.strip(), character, f"request={request_id} memory={memory or '-'}")
        return dict(self.get(request_id), new=True)

    def attach_intake(self, request_id: str, intake_id: str) -> None:
        with self._db() as db:
            db.execute("UPDATE requests SET intake_id = ? WHERE id = ?", (str(intake_id), str(request_id)))

    def raise_to(self, request_id: str, by: str, person: str, memory: str = "") -> Dict[str, Any]:
        """Step 2: Jeremy settles which one memory it is, names the person it belongs to and asks them."""
        found = self._must(request_id)
        p = _key(person)
        if found["status"] != ASKED:
            raise MemoryAccessError(409, "That request has already been raised or answered.")
        if p == _key(found["asker"]):
            raise MemoryAccessError(400, "The person asking can't be the one who decides.")
        memory = str(memory or "").strip()[:64] or found["memory"]
        if not memory:
            raise MemoryAccessError(400, "Say which one memory it is before raising it.")
        if found["memory"] and memory != found["memory"]:
            raise MemoryAccessError(409, "They asked for a different memory than that one.")
        with self._db() as db:
            db.execute("UPDATE requests SET status = ?, person_key = ?, person = ?, raised_by = ?, raised = ?, memory = ?"
                       " WHERE id = ? AND status = ?", (RAISED, p, person.strip(), by, self.clock(), memory, request_id,
                                                         ASKED))
        self.log("MEMORY_ACCESS_RAISED", by, person.strip(), f"request={request_id} memory={memory}")
        return self._must(request_id)

    def decide(self, request_id: str, person: str, allow: bool) -> Dict[str, Any]:
        """Step 3: only the person it was raised to answers."""
        found = self._must(request_id)
        if found["status"] != RAISED or _key(person) != _key(found["person"] or "-"):
            raise MemoryAccessError(404, "There is no such request waiting on you.")
        status = ALLOWED if allow else DECLINED
        with self._db() as db:
            db.execute("UPDATE requests SET status = ?, decided = ? WHERE id = ? AND status = ?",
                       (status, self.clock(), request_id, RAISED))
        self.log("MEMORY_ACCESS_ALLOWED" if allow else "MEMORY_ACCESS_DECLINED", person.strip(), found["asker"],
                 f"request={request_id} memory={found['memory']}")
        return self._must(request_id)

    def may_see(self, request_id: str, asker: str) -> Dict[str, Any]:
        """The one memory an allowed request opens, to the one person who asked."""
        found = self.get(request_id)
        if found is None or _key(asker) != _key(found["asker"]) or found["status"] != ALLOWED:
            raise MemoryAccessError(404, "There is no memory opened to you under that request.")
        return found

    def opened(self, request_id: str, asker: str) -> None:
        found = self.get(request_id) or {}
        self.log("MEMORY_ACCESS_READ", asker, found.get("character"), f"request={request_id} memory={found.get('memory')}")

    def mine(self, asker: str) -> List[Dict[str, Any]]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM requests WHERE asker_key = ? ORDER BY asked DESC LIMIT 50",
                              (_key(asker),)).fetchall()
        return [self._out(r) for r in rows]

    def to_decide(self, person: str) -> List[Dict[str, Any]]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM requests WHERE person_key = ? AND status = ? ORDER BY raised",
                              (_key(person), RAISED)).fetchall()
        return [self._out(r) for r in rows]

    def to_raise(self) -> List[Dict[str, Any]]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM requests WHERE status = ? ORDER BY asked", (ASKED,)).fetchall()
        return [self._out(r) for r in rows]


__all__ = ["MemoryAccess", "MemoryAccessError", "memory_id", "ASKED", "RAISED", "ALLOWED", "DECLINED"]
