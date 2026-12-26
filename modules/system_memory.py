# PubCast AI — system_memory.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rear View Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""
system_memory.py — Jeremy Cricket's operational process store.

Jeremy Cricket is the system's public-facing voice. He is not a character.
He has no avatar, no seat in the room, no story presence. He is background
process infrastructure that speaks when the system needs to reach a person
directly — warmly, personally, in the moment.

This module is his store. It holds:

  PROTOCOLS       — rules and how-tos (timeout rules, entry procedures, etc.)
  COACHING        — what Jeremy observed coaching individuals (cross-session)
  SYSTEM_INSIGHT  — patterns Jeremy synthesized across sessions for the host

Jeremy reads from this store when:
  - A guest asks a rule question
  - An AI needs coaching guidance
  - The Room Conductor needs a pre-session briefing
  - Governance needs a pattern report

Jeremy does NOT store here:
  - Error logs, rendering state, frame rates — that is e-PETE's domain
  - Character memories — those live in CricketKeeper per-character SQLite
  - Bans, consents, audit records — those live in governance.db

Architecture
------------
  SQLite at data/system/system_memory.db
  Thread-safe via asyncio.to_thread
  No external dependencies beyond stdlib
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import re
import sqlite3
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("pubcast.system_memory")


# ── Entry types ───────────────────────────────────────────────────────────────

class SystemEntryType(str, Enum):
    PROTOCOL       = "protocol"        # rules and procedures (governance-adjacent)
    COACHING       = "coaching"        # what Jeremy observed helping an individual
    SYSTEM_INSIGHT = "system_insight"  # patterns synthesized across sessions


# ── Schema ────────────────────────────────────────────────────────────────────

_SCHEMA = """
CREATE TABLE IF NOT EXISTS system_memory (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_type   TEXT    NOT NULL,
    topic        TEXT    NOT NULL,          -- e.g. "timeout", "proving_ground", "entry"
    content      TEXT    NOT NULL,
    importance   INTEGER NOT NULL DEFAULT 5,
    tags         TEXT    NOT NULL DEFAULT '[]',
    created_at   REAL    NOT NULL,
    updated_at   REAL    NOT NULL,
    session_id   TEXT    DEFAULT NULL,      -- which session this came from (if any)
    subject_id   TEXT    DEFAULT NULL       -- guest_id or ai_id if coaching record
);

CREATE INDEX IF NOT EXISTS idx_entry_type ON system_memory (entry_type);
CREATE INDEX IF NOT EXISTS idx_topic      ON system_memory (topic);
CREATE INDEX IF NOT EXISTS idx_subject    ON system_memory (subject_id);
CREATE INDEX IF NOT EXISTS idx_importance ON system_memory (importance DESC);

-- Additive revision declarations. The original entry and its exact words stay in system_memory.
CREATE TABLE IF NOT EXISTS protocol_revisions (
    entry_id INTEGER PRIMARY KEY REFERENCES system_memory(id),
    operation TEXT NOT NULL,
    target_ids TEXT NOT NULL DEFAULT '[]',
    scope TEXT NOT NULL DEFAULT 'global',
    expected_revision INTEGER,
    source TEXT NOT NULL,
    effective_from REAL NOT NULL,
    effective_until REAL
);
CREATE INDEX IF NOT EXISTS idx_protocol_scope ON protocol_revisions(scope, entry_id);
"""


# ── Entry dataclass ───────────────────────────────────────────────────────────

@dataclass
class SystemEntry:
    id:          int
    entry_type:  SystemEntryType
    topic:       str
    content:     str
    importance:  int
    tags:        List[str]
    created_at:  float
    updated_at:  float
    session_id:  Optional[str]
    subject_id:  Optional[str]
    # A retrieved protocol may consist of several unchanged source entries. Consumers which
    # authorize by record must authorize every source, not just this projection's representative ID.
    source_ids: List[int] = field(default_factory=list)
    source_entries: List["SystemEntry"] = field(default_factory=list, repr=False)
    protocol_scope: str = "global"
    protocol_revision: int = 0

    @classmethod
    def from_row(cls, row: tuple) -> "SystemEntry":
        (id_, entry_type, topic, content, importance,
         tags_json, created_at, updated_at, session_id, subject_id) = row
        return cls(
            id=id_,
            entry_type=SystemEntryType(entry_type),
            topic=topic,
            content=content,
            importance=importance,
            tags=json.loads(tags_json),
            created_at=created_at,
            updated_at=updated_at,
            session_id=session_id,
            subject_id=subject_id,
        )

    def relevance_score(self, query_tokens: List[str]) -> float:
        """Score relevance to a query by keyword overlap + importance."""
        text = (self.topic + " " + self.content + " " + " ".join(self.tags)).lower()
        overlap = sum(1 for t in query_tokens if t in text)
        if not overlap and query_tokens:
            return 0.0
        importance_weight = (self.importance / 10) ** 2
        return overlap * importance_weight


class ProtocolRevisionConflict(ValueError):
    """The caller's displayed topic/scope revision is no longer current."""

    def __init__(self, expected_revision: int, current_revision: int) -> None:
        self.expected_revision = expected_revision
        self.current_revision = current_revision
        super().__init__(f"Protocol revision changed: expected {expected_revision}, current {current_revision}")


_PROTOCOL_OPERATIONS = frozenset({"establish", "supplement", "replace", "retract", "archive", "clarify"})
_ENTRY_COLUMNS = ("id", "entry_type", "topic", "content", "importance", "tags", "created_at", "updated_at",
                  "session_id", "subject_id")


def _timestamp(value: Optional[float], default: float, name: str) -> float:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite nonnegative timestamp")
    return float(value)


def _protocol_history(db: sqlite3.Connection, topic: Optional[str] = None,
                      scope: str = "global") -> List[Dict[str, Any]]:
    """Read old and declared records without assigning missing legacy intent."""
    tables = {r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('system_memory', 'protocol_revisions')")}
    if "system_memory" not in tables:
        return []
    declared = "protocol_revisions" in tables
    columns = ", ".join("s." + name for name in _ENTRY_COLUMNS)
    if declared:
        columns += ", r.operation, r.target_ids, r.scope, r.expected_revision, r.source, r.effective_from, r.effective_until"
    sql = f"SELECT {columns} FROM system_memory s"
    if declared:
        sql += " LEFT JOIN protocol_revisions r ON r.entry_id = s.id"
    sql += " WHERE s.entry_type = 'protocol'"
    args: list = []
    if topic is not None:
        sql += " AND s.topic = ?"
        args.append(topic)
    if declared:
        sql += " AND COALESCE(r.scope, 'global') = ?"
        args.append(scope)
    elif scope != "global":
        return []
    sql += " ORDER BY s.id"
    records = []
    for row in db.execute(sql, args).fetchall():
        record = dict(zip(_ENTRY_COLUMNS, tuple(row)[:10]))
        record["tags"] = json.loads(record["tags"])
        if declared and row[10] is not None:
            record.update(operation=row[10], target_ids=json.loads(row[11]), scope=row[12],
                          expected_revision=row[13], source=row[14], effective_from=row[15], effective_until=row[16])
        else:
            record.update(operation="legacy", target_ids=[], scope="global", expected_revision=None,
                          source="legacy_unknown", effective_from=record["created_at"], effective_until=None)
        record["declared"] = record["operation"] != "legacy"
        records.append(record)
    return records


def _protocol_view(records: List[Dict[str, Any]], topic: str, scope: str,
                   as_of: float, known_at: float) -> Dict[str, Any]:
    known = [r for r in records if r["created_at"] <= known_at]
    active: Dict[int, Dict[str, Any]] = {}
    clarifications: Dict[int, Dict[str, Any]] = {}
    unresolved: Dict[int, Dict[str, Any]] = {}
    first_known_id = min((r["id"] for r in known), default=0)
    applicable = [r for r in known if r["effective_from"] <= as_of
                  and (r["effective_until"] is None or as_of < r["effective_until"])]
    for record in sorted(applicable, key=lambda r: (r["effective_from"], r["id"])):
        entry_id, operation = record["id"], record["operation"]
        targets = set(record["target_ids"])
        reason = ""
        if operation == "archive":
            continue
        if operation in ("legacy", "establish"):
            if active or unresolved or (operation == "legacy" and entry_id != first_known_id):
                reason = ("No replacement, supplement or archive intent was declared." if operation == "legacy"
                          else "An established rule already applies at this time.")
            else:
                active[entry_id] = record
        elif operation in ("supplement", "clarify"):
            if not targets or not targets <= active.keys():
                reason = "A named rule does not apply at this time."
            elif operation == "supplement":
                active[entry_id] = record
            else:
                clarifications[entry_id] = record
        elif operation in ("replace", "retract"):
            eligible = active.keys() | unresolved.keys()
            if operation == "retract":
                eligible |= clarifications.keys()
            if not targets or not targets <= eligible:
                reason = "A named revision is no longer current at this time."
            else:
                for target in targets:
                    active.pop(target, None)
                    unresolved.pop(target, None)
                    clarifications.pop(target, None)
                if operation == "replace":
                    active[entry_id] = record
        else:
            reason = "The stored revision operation is not recognized."
        if reason:
            unresolved[entry_id] = dict(record, reason=reason)
    # A clarification belongs to the named wording, and stops applying when that wording is withdrawn.
    clarifications = {key: r for key, r in clarifications.items() if set(r["target_ids"]) <= active.keys()}
    source_records = list(active.values()) + list(clarifications.values())
    status = "ambiguous" if unresolved else "active" if active else "empty"
    content = "\n\n".join(r["content"] for r in active.values())
    if clarifications:
        content += "\n\nClarification:\n" + "\n\n".join(r["content"] for r in clarifications.values())
    # Optimistic writes compare the retained ledger head, independently of a historical
    # knowledge cutoff or an imported row's incorrect future clock. Never advertise a
    # version token which is guaranteed to conflict with this same stored snapshot.
    return {"topic": topic, "scope": scope, "revision": max((r["id"] for r in records), default=0),
            "known_revision": max((r["id"] for r in known), default=0),
            "status": status, "content": content if status == "active" else "",
            "active_ids": list(active), "clarification_ids": list(clarifications),
            "unresolved_ids": list(unresolved), "history_ids": [r["id"] for r in known],
            "clauses": list(active.values()), "clarifications": list(clarifications.values()),
            "unresolved": list(unresolved.values()), "source_records": source_records,
            "source_ids": [r["id"] for r in source_records], "as_of": as_of, "known_at": known_at,
            "legacy_intent": any(not r["declared"] for r in source_records)}


def read_protocol_views(db: sqlite3.Connection, *, topic: Optional[str] = None, scope: str = "global",
                        as_of: Optional[float] = None, known_at: Optional[float] = None) -> List[Dict[str, Any]]:
    """One read-only projection, shared by SystemMemory and its library consumers.

    Scope matching is exact. Intervals are [from, until); expiry removes that revision's
    effect, so a temporary replacement exposes the earlier rule again. Known-at limits
    recorded knowledge, independently of the time at which a rule applies.
    """
    now = time.time()
    as_of = _timestamp(as_of, now, "as_of")
    known_at = _timestamp(known_at, now, "known_at")
    groups: Dict[str, List[Dict[str, Any]]] = {}
    if topic is not None:
        groups[topic] = []
    for record in _protocol_history(db, topic, scope):
        groups.setdefault(record["topic"], []).append(record)
    return [_protocol_view(rows, name, scope, as_of, known_at) for name, rows in groups.items()]


def protocol_reference(view: Dict[str, Any]) -> str:
    """Stable library identity for the complete applicable wording, never an archive's ID."""
    if view["scope"] == "global" and len(view["source_ids"]) == 1:
        return f"protocol:{view['source_ids'][0]}"
    key = json.dumps([view["topic"], view["scope"], view["source_ids"]], separators=(",", ":"))
    return "protocol-set:" + hashlib.sha256(key.encode("utf-8")).hexdigest()


def protocol_course_text(content: str) -> str:
    """A bounded case identity must not turn a cut-off qualification into a whole rule."""
    content = str(content)
    if len(content) <= 400:
        return content
    return "Complete protocol text (SHA-256 " + hashlib.sha256(content.encode("utf-8")).hexdigest() + ")."


def _source_entry(record: Dict[str, Any]) -> SystemEntry:
    return SystemEntry(**{name: (SystemEntryType(record[name]) if name == "entry_type" else record[name])
                          for name in _ENTRY_COLUMNS}, protocol_scope=record["scope"],
                       protocol_revision=record["id"])


# ── SystemMemory ──────────────────────────────────────────────────────────────

class SystemMemory:
    """
    Jeremy Cricket's operational process store.

    Not a character. Not a governance record. Jeremy's working memory
    for protocols, coaching observations, and system-level insights.

    Usage
    -----
        system_mem = SystemMemory(data_dir=Path("data/system"))
        await system_mem.init()

        # Store a protocol
        await system_mem.store_protocol(
            topic="timeout",
            content="First offense: 5 minute cooldown. Repeated: manual review required.",
            importance=9,
            tags=["timeout", "discipline", "entry"],
        )

        # Jeremy assists a guest
        rules = await system_mem.get_protocols(query="timeout rule")

        # Jeremy logs a coaching observation
        await system_mem.log_coaching(
            subject_id="ai_pete_01",
            session_id="sess_abc",
            topic="proving_ground",
            content="AI struggled with rotation. Overshot turns 3 times. Responded well to slower cue.",
            importance=6,
        )

        # Jeremy synthesizes for Room Conductor
        insights = await system_mem.get_insights(topic="proving_ground")
    """

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self._db_path = data_dir / "system_memory.db"
        self._conn: Optional[sqlite3.Connection] = None
        self._lock = asyncio.Lock()

    async def init(self) -> None:
        self._data_dir.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(self._sync_init)
        logger.info("SystemMemory ready at %s", self._db_path)

    def _sync_init(self) -> None:
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    async def close(self) -> None:
        async with self._lock:
            if self._conn:
                await asyncio.to_thread(self._conn.close)
                self._conn = None

    # ── Write ─────────────────────────────────────────────────────────────────

    async def store_protocol(
        self,
        topic: str,
        content: str,
        importance: int = 8,
        tags: Optional[List[str]] = None,
        *,
        operation: Optional[str] = None,
        target_ids: Optional[List[int]] = None,
        scope: str = "global",
        expected_revision: Optional[int] = None,
        source: str = "legacy_api",
        effective_from: Optional[float] = None,
        effective_until: Optional[float] = None,
    ) -> int:
        """Append exact wording with declared revision meaning; never overwrite history.

        Explicit changes require the topic/scope revision the caller read. Replace and
        retract affect only target_ids. Archive is reference-only. Clarify adds labeled
        explanation to its named rule. The authenticated caller supplies source; this
        store records provenance and never grants execution authority.

        Old callers may still append without an operation. One such entry remains
        usable with legacy provenance; competing untyped entries are unresolved.
        """
        for name, value, limit in (("topic", topic, 256), ("scope", scope, 120), ("source", source, 200)):
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                raise ValueError(f"{name} must be nonempty text of at most {limit} characters")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("content must be nonempty text")
        if operation is not None and (not isinstance(operation, str) or operation not in _PROTOCOL_OPERATIONS):
            raise ValueError("Unknown protocol revision operation")
        if tags is not None and (not isinstance(tags, (list, tuple)) or any(not isinstance(tag, str) for tag in tags)):
            raise ValueError("tags must be a list of text labels")
        if target_ids is not None and not isinstance(target_ids, (list, tuple)):
            raise ValueError("target_ids must be a list of entry IDs")
        if expected_revision is not None and (type(expected_revision) is not int or expected_revision < 0):
            raise ValueError("expected_revision must be a nonnegative integer")
        if operation is not None and expected_revision is None:
            raise ValueError("Explicit protocol revisions require expected_revision")
        targets = list(target_ids or [])
        if any(type(i) is not int or i < 1 for i in targets) or len(targets) != len(set(targets)):
            raise ValueError("target_ids must be distinct positive entry IDs")
        needs_targets = operation in {"supplement", "replace", "retract", "clarify"}
        if needs_targets != bool(targets):
            raise ValueError("This operation requires named targets" if needs_targets else "This operation has no targets")
        now = time.time()
        begins = _timestamp(effective_from, now, "effective_from")
        ends = None if effective_until is None else _timestamp(effective_until, now, "effective_until")
        if ends is not None and ends <= begins:
            raise ValueError("effective_until must be later than effective_from")
        async with self._lock:
            task = asyncio.create_task(asyncio.to_thread(
                self._sync_store_protocol, topic, content, max(1, min(10, importance)),
                json.dumps(tags or []), operation or "legacy", targets, scope, expected_revision, source, begins, ends))
            try:
                return await asyncio.shield(task)
            except asyncio.CancelledError:
                # SQLite is still executing in its worker. Keep the connection lock until
                # commit/rollback finishes before allowing another operation or shutdown.
                while not task.done():
                    try:
                        await asyncio.shield(task)
                    except asyncio.CancelledError:
                        continue
                task.result()  # Also retrieve a failure from the worker before releasing its connection.
                raise

    def _sync_store_protocol(self, topic: str, content: str, importance: int, tags_json: str,
                             operation: str, targets: List[int], scope: str, expected_revision: Optional[int],
                             source: str, begins: float, ends: Optional[float]) -> int:
        if self._conn is None:
            raise RuntimeError("SystemMemory is not initialized")
        # The database lock also serializes two independent SystemMemory instances.
        self._conn.execute("BEGIN IMMEDIATE")
        try:
            records = _protocol_history(self._conn, topic, scope)
            revision = max((r["id"] for r in records), default=0)
            if expected_revision is not None and expected_revision != revision:
                raise ProtocolRevisionConflict(expected_revision, revision)
            now = time.time()
            view = _protocol_view(records, topic, scope, begins, now)
            if operation == "establish" and (view["active_ids"] or view["unresolved_ids"]):
                raise ValueError("This topic already has a rule; name a supplement, replacement or retraction")
            if targets:
                eligible = set(view["active_ids"])
                if operation in {"replace", "retract"}:
                    eligible.update(view["unresolved_ids"])
                if operation == "retract":
                    eligible.update(view["clarification_ids"])
                if not set(targets) <= eligible:
                    raise ValueError("Every target must be current in this topic, scope and effective time")
            cursor = self._conn.execute(
                "INSERT INTO system_memory (entry_type, topic, content, importance, tags, created_at, updated_at) "
                "VALUES ('protocol', ?, ?, ?, ?, ?, ?)", (topic, content, importance, tags_json, now, now))
            row_id = cursor.lastrowid
            self._conn.execute(
                "INSERT INTO protocol_revisions "
                "(entry_id, operation, target_ids, scope, expected_revision, source, effective_from, effective_until) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (row_id, operation, json.dumps(targets), scope, expected_revision, source, begins, ends))
            self._conn.commit()
            return row_id
        except BaseException:
            self._conn.rollback()
            raise

    async def log_coaching(
        self,
        subject_id: str,
        session_id: str,
        topic: str,
        content: str,
        importance: int = 5,
        tags: Optional[List[str]] = None,
    ) -> int:
        """Log a coaching observation Jeremy made about an individual."""
        return await self._write(
            entry_type=SystemEntryType.COACHING,
            topic=topic,
            content=content,
            importance=importance,
            tags=tags or [subject_id, topic],
            session_id=session_id,
            subject_id=subject_id,
        )

    async def store_insight(
        self,
        topic: str,
        content: str,
        importance: int = 7,
        tags: Optional[List[str]] = None,
        session_id: Optional[str] = None,
    ) -> int:
        """Store a system-level insight Jeremy synthesized across sessions."""
        return await self._write(
            entry_type=SystemEntryType.SYSTEM_INSIGHT,
            topic=topic,
            content=content,
            importance=importance,
            tags=tags or [topic],
            session_id=session_id,
            subject_id=None,
        )

    async def _write(
        self,
        entry_type: SystemEntryType,
        topic: str,
        content: str,
        importance: int,
        tags: List[str],
        session_id: Optional[str],
        subject_id: Optional[str],
    ) -> int:
        importance = max(1, min(10, importance))
        now = time.time()
        async with self._lock:
            row_id = await asyncio.to_thread(
                self._sync_insert,
                entry_type.value, topic, content, importance,
                json.dumps(tags), now, session_id, subject_id,
            )
        logger.debug(
            "SystemMemory stored [%s | %s | importance=%d]: %s",
            entry_type.value, topic, importance, content[:80]
        )
        return row_id

    def _sync_insert(
        self,
        entry_type: str, topic: str, content: str, importance: int,
        tags_json: str, now: float,
        session_id: Optional[str], subject_id: Optional[str],
    ) -> int:
        cur = self._conn.execute(
            """INSERT INTO system_memory
               (entry_type, topic, content, importance, tags,
                created_at, updated_at, session_id, subject_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (entry_type, topic, content, importance, tags_json,
             now, now, session_id, subject_id),
        )
        self._conn.commit()
        return cur.lastrowid

    # ── Read ──────────────────────────────────────────────────────────────────

    async def get_protocols(
        self,
        query: str = "",
        topic: Optional[str] = None,
        max_results: int = 10,
        *,
        scope: str = "global",
        as_of: Optional[float] = None,
        known_at: Optional[float] = None,
    ) -> List[SystemEntry]:
        """Retrieve complete, unambiguous current rules. Importance ranks topics, never revisions."""
        async with self._lock:
            views = await asyncio.to_thread(read_protocol_views, self._conn, topic=topic, scope=scope,
                                            as_of=as_of, known_at=known_at)
        entries = []
        for view in views:
            if view["status"] != "active":
                continue
            sources = [_source_entry(r) for r in view["source_records"]]
            entries.append(SystemEntry(
                id=max(view["active_ids"]), entry_type=SystemEntryType.PROTOCOL, topic=view["topic"],
                content=view["content"], importance=max(r.importance for r in sources),
                tags=list(dict.fromkeys(tag for r in sources for tag in r.tags)),
                created_at=min(r.created_at for r in sources), updated_at=max(r.updated_at for r in sources),
                session_id=None, subject_id=None, source_ids=view["source_ids"], source_entries=sources,
                protocol_scope=scope, protocol_revision=view["revision"]))
        tokens = _tokenize(query) if query.strip() else []
        matched = [e for e in entries if e.relevance_score(tokens) > 0] if tokens else []
        if matched:
            matched.sort(key=lambda e: e.relevance_score(tokens), reverse=True)
            return matched[:max_results]
        entries.sort(key=lambda e: e.importance, reverse=True)
        return entries[:max_results]

    async def get_protocol_view(self, topic: str, *, scope: str = "global", as_of: Optional[float] = None,
                                known_at: Optional[float] = None) -> Dict[str, Any]:
        """Expose applicable wording, missing legacy intent, lineage and optimistic revision."""
        async with self._lock:
            views = await asyncio.to_thread(read_protocol_views, self._conn, topic=topic, scope=scope,
                                            as_of=as_of, known_at=known_at)
        return views[0]

    async def get_protocol_history(self, topic: Optional[str] = None, *, scope: str = "global") -> List[Dict[str, Any]]:
        """Every original record and its declaration, including withdrawn and unresolved entries."""
        async with self._lock:
            return await asyncio.to_thread(_protocol_history, self._conn, topic, scope)

    async def get_coaching_history(
        self,
        subject_id: str,
        query: str = "",
        max_results: int = 10,
    ) -> List[SystemEntry]:
        """
        Retrieve coaching history for a specific individual.
        Jeremy reads these when someone returns across sessions.
        """
        return await self._fetch(
            entry_type=SystemEntryType.COACHING,
            query=query,
            topic=None,
            subject_id=subject_id,
            max_results=max_results,
        )

    async def get_insights(
        self,
        topic: Optional[str] = None,
        query: str = "",
        max_results: int = 10,
    ) -> List[SystemEntry]:
        """
        Retrieve system-level insights.
        Jeremy reads these when briefing the Room Conductor or host.
        """
        return await self._fetch(
            entry_type=SystemEntryType.SYSTEM_INSIGHT,
            query=query,
            topic=topic,
            subject_id=None,
            max_results=max_results,
        )

    async def _fetch(
        self,
        entry_type: SystemEntryType,
        query: str,
        topic: Optional[str],
        subject_id: Optional[str],
        max_results: int,
    ) -> List[SystemEntry]:
        async with self._lock:
            entries = await asyncio.to_thread(
                self._sync_fetch, entry_type.value, topic, subject_id
            )
        if not entries:
            return []

        if query.strip():
            tokens = _tokenize(query)
            if tokens:
                # Real keywords — score and filter
                scored = [(e.relevance_score(tokens), e) for e in entries]
                scored.sort(key=lambda x: x[0], reverse=True)
                matched = [e for score, e in scored if score > 0]
                if matched:
                    return matched[:max_results]
                # No keyword matches — fall through to importance sort
            # Empty tokens (all stopwords) or no keyword matches — return by importance
            entries.sort(key=lambda e: e.importance, reverse=True)
            return entries[:max_results]
        else:
            # No query at all — return by importance
            entries.sort(key=lambda e: e.importance, reverse=True)
            return entries[:max_results]

    def _sync_fetch(
        self,
        entry_type: str,
        topic: Optional[str],
        subject_id: Optional[str],
    ) -> List[SystemEntry]:
        sql = "SELECT * FROM system_memory WHERE entry_type=?"
        params: list = [entry_type]
        if topic:
            sql += " AND topic=?"
            params.append(topic)
        if subject_id:
            sql += " AND subject_id=?"
            params.append(subject_id)
        rows = self._conn.execute(sql, params).fetchall()
        return [SystemEntry.from_row(r) for r in rows]

    async def delete(self, entry_id: int) -> None:
        """Remove a non-protocol entry. Protocol withdrawal is an explicit retained revision."""
        async with self._lock:
            await asyncio.to_thread(self._sync_delete, entry_id)

    def _sync_delete(self, entry_id: int) -> None:
        row = self._conn.execute("SELECT entry_type FROM system_memory WHERE id = ?", (entry_id,)).fetchone()
        if row and row[0] == SystemEntryType.PROTOCOL.value:
            raise ValueError("Protocol history is retained; use retract with expected_revision")
        self._conn.execute("DELETE FROM system_memory WHERE id = ?", (entry_id,))
        self._conn.commit()

    # ── Diagnostics ───────────────────────────────────────────────────────────

    async def health(self) -> Dict:
        async with self._lock:
            rows = await asyncio.to_thread(
                self._conn.execute,
                """SELECT entry_type, COUNT(*) as cnt, AVG(importance) as avg_imp
                   FROM system_memory GROUP BY entry_type"""
            )
            results = rows.fetchall()
        by_type = {r[0]: {"count": r[1], "avg_importance": round(r[2], 2)} for r in results}
        total = sum(v["count"] for v in by_type.values())
        return {
            "db_path": str(self._db_path),
            "total_entries": total,
            "by_type": by_type,
        }


# ── Utility ───────────────────────────────────────────────────────────────────

_STOP_WORDS = frozenset({
    "a", "an", "the", "is", "it", "in", "on", "at", "to", "for",
    "of", "and", "or", "but", "i", "me", "my", "you", "your", "we",
    "do", "did", "was", "are", "be", "been", "has", "have", "had",
    "this", "that", "with", "from", "by", "about", "what", "how",
    "when", "where", "who", "which", "so", "just", "can", "will",
    "not", "no", "as", "if", "then", "than", "up", "out", "get",
})

def _tokenize(text: str) -> List[str]:
    words = re.findall(r"[a-z]{3,}", text.lower())
    return [w for w in words if w not in _STOP_WORDS]


__all__ = ["SystemMemory", "SystemEntry", "SystemEntryType", "ProtocolRevisionConflict",
           "read_protocol_views", "protocol_reference", "protocol_course_text"]
