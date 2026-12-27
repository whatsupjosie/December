from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional


def _db_path(data_dir: Path) -> Path:
    p = Path(data_dir) / 'memory'
    p.mkdir(parents=True, exist_ok=True)
    return p / 'pubcast_memory.db'


def _conn(data_dir: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(_db_path(data_dir)), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(data_dir: Path) -> None:
    conn = _conn(data_dir)
    try:
        conn.executescript('''
        CREATE TABLE IF NOT EXISTS memory_events (
            event_id TEXT PRIMARY KEY,
            ts REAL NOT NULL,
            session_id TEXT,
            project_id TEXT,
            user_id TEXT,
            room_id TEXT,
            feature_id TEXT,
            event_type TEXT,
            speaking_style TEXT,
            mood_trace TEXT,
            summary TEXT,
            payload_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS memory_installation (
            slot INTEGER PRIMARY KEY, node TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS memory_event_origins (
            event_id TEXT PRIMARY KEY, node TEXT NOT NULL, application TEXT NOT NULL
        );
        CREATE TRIGGER IF NOT EXISTS remove_memory_origin AFTER DELETE ON memory_events
        BEGIN
            DELETE FROM memory_event_origins WHERE event_id=OLD.event_id;
        END;
        CREATE INDEX IF NOT EXISTS idx_memory_room ON memory_events(project_id, room_id, ts DESC);
        CREATE INDEX IF NOT EXISTS idx_memory_user ON memory_events(user_id, ts DESC);
        CREATE INDEX IF NOT EXISTS idx_memory_session ON memory_events(session_id, ts DESC);
        ''')
        conn.commit()
    finally:
        conn.close()


def _local_node(conn, data_dir):
    row = conn.execute("SELECT node FROM memory_installation WHERE slot=1").fetchone()
    if row:
        return row[0]
    legacy = Path(data_dir) / "pubpartner" / "docking" / "identity.json"
    node = (json.loads(legacy.read_text())["node_id"] if legacy.is_file()
            else "resident-" + uuid.uuid4().hex)
    conn.execute("INSERT OR IGNORE INTO memory_installation VALUES(1,?)", (node,))
    return conn.execute("SELECT node FROM memory_installation WHERE slot=1").fetchone()[0]


def local_node_id(data_dir):
    """The same installation ID is used before and after opting into docking."""
    init_db(data_dir)
    conn = _conn(data_dir)
    try:
        with conn:
            return _local_node(conn, data_dir)
    finally:
        conn.close()


def record_event(
    data_dir: Path,
    *,
    session_id: str,
    project_id: str,
    user_id: str,
    room_id: str,
    feature_id: str = '',
    event_type: str,
    summary: str,
    speaking_style: str = '',
    mood_trace: str = '',
    payload: Optional[Dict[str, Any]] = None,
    character_entry: bool = False,
) -> Dict[str, Any]:
    init_db(data_dir)
    event = {
        'event_id': uuid.uuid4().hex[:16],
        'ts': time.time(),
        'session_id': session_id,
        'project_id': project_id,
        'user_id': user_id,
        'room_id': room_id,
        'feature_id': feature_id,
        'event_type': event_type,
        'speaking_style': speaking_style,
        'mood_trace': mood_trace,
        'summary': summary,
        'payload': payload or {},
    }
    conn = _conn(data_dir)
    try:
        conn.execute(
            'INSERT INTO memory_events (event_id, ts, session_id, project_id, user_id, room_id, feature_id, event_type, speaking_style, mood_trace, summary, payload_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                event['event_id'], event['ts'], event['session_id'], event['project_id'], event['user_id'], event['room_id'], event['feature_id'],
                event['event_type'], event['speaking_style'], event['mood_trace'], event['summary'], json.dumps(event['payload'], ensure_ascii=False),
            )
        )
        # Store provenance atomically but outside the payload sent to model providers.
        conn.execute("INSERT INTO memory_event_origins VALUES(?,?,?)",
                     (event["event_id"], _local_node(conn, data_dir), "PubCast local"))
        if character_entry:
            # Inside the insert transaction: only a first occurrence can inherit
            # the old text address. Repetitions get distinct stable addresses.
            from .memory_access import memory_id
            previous = conn.execute(
                "SELECT 1 FROM memory_events WHERE user_id=? AND project_id=? AND session_id=? "
                "AND room_id=? AND summary=? AND event_id<>? LIMIT 1",
                (user_id, project_id, session_id, room_id, summary, event['event_id']),
            ).fetchone()
            address = event['event_id'] if previous else memory_id(summary)
            event['payload'] = dict(event['payload'], bank_address=address)
            conn.execute("UPDATE memory_events SET payload_json=? WHERE event_id=?",
                         (json.dumps(event['payload'], ensure_ascii=False), event['event_id']))
        conn.commit()
    finally:
        conn.close()
    return event


# Private handoffs have historically used either marker. Shared room/prompt
# readers must recognize both without rewriting old rows. COALESCE retains
# ordinary rows whose optional fields or valid JSON source are absent.
_PRIVATE_EVENT_SQL = ("COALESCE((feature_id=? OR CASE WHEN json_valid(payload_json) "
                      "THEN json_extract(payload_json, '$.source') END = ?), 0)")


def is_personal_event(event: Dict[str, Any]) -> bool:
    """Recognize both private-handoff markers in canonical or legacy rows."""
    if event.get('feature_id') == PERSONAL_AI_FEATURE_ID:
        return True
    for payload in (event.get('payload'), event.get('payload_json')):
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except (TypeError, ValueError):
                continue
        if isinstance(payload, dict) and payload.get('source') == PERSONAL_AI_FEATURE_ID:
            return True
    return False


def recent_for_room(data_dir: Path, *, project_id: str, room_id: str, limit: int = 12) -> List[Dict[str, Any]]:
    init_db(data_dir)
    conn = _conn(data_dir)
    try:
        rows = conn.execute(
            'SELECT * FROM memory_events WHERE project_id=? AND room_id=? AND NOT '
            + _PRIVATE_EVENT_SQL + ' ORDER BY ts DESC LIMIT ?',
            (project_id, room_id, PERSONAL_AI_FEATURE_ID, PERSONAL_AI_FEATURE_ID, limit),
        ).fetchall()
        return [_row(r) for r in rows]
    finally:
        conn.close()


def recent_for_user(data_dir: Path, *, user_id: str, limit: int = 20,
                    project_id: Optional[str] = None, include_personal: bool = True) -> List[Dict[str, Any]]:
    init_db(data_dir)
    conn = _conn(data_dir)
    try:
        where, values = 'user_id=?', [user_id]
        if project_id is not None:
            where += ' AND project_id=?'
            values.append(project_id)
        if not include_personal:
            where += ' AND NOT ' + _PRIVATE_EVENT_SQL
            values.extend((PERSONAL_AI_FEATURE_ID, PERSONAL_AI_FEATURE_ID))
        rows = conn.execute('SELECT * FROM memory_events WHERE ' + where + ' ORDER BY ts DESC LIMIT ?',
                            (*values, limit)).fetchall()
        return [_row(r) for r in rows]
    finally:
        conn.close()


# Character memory banks (modules/universal_memory_system.py) write through to this log
# under the character's own id, in a room named for it. The two readers below return only
# those rows, so other events filed under the same id (a hotspot click, a person's event
# log) never become a character's memory, and an id holding personal-AI rows is a person,
# never a character. PERSONAL_AI_FEATURE_ID matches ContextSource.PERSONAL_AI (tested).
CHARACTER_MEMORY_SESSION_ID = 'persistent'
PERSONAL_AI_FEATURE_ID = 'personal_ai'

# What marks a row as a person's. Found 2026-12-16 with tools/probe_character_memory.py: the real personal-AI writer
# (modules/memory_ingestor.py) never sets feature_id; it leaves it empty and records the source in payload_json
# ({"source": "personal_ai"}). A test that inserts feature_id='personal_ai' by hand proves nothing about real rows, and
# a filter on feature_id alone let a person be listed (and registered) as a character. So a row is a person's when
# either marker is there. json_valid() guards rows whose payload is not JSON; json_extract would raise on those.
_PERSON_ROW = ("(person.feature_id=? OR CASE WHEN json_valid(person.payload_json) "
               "THEN json_extract(person.payload_json, '$.source') END = ?)")


def character_memory_ids(data_dir: Path, *, project_id: str = 'pubcast') -> List[str]:
    """Return the ids of characters whose memory bank saved rows; never a person's id."""
    init_db(data_dir)
    conn = _conn(data_dir)
    try:
        rows = conn.execute(
            "SELECT DISTINCT bank.user_id FROM memory_events AS bank "
            "WHERE bank.session_id=? AND bank.project_id=? AND bank.room_id = 'character_' || bank.user_id "
            "AND NOT EXISTS (SELECT 1 FROM memory_events AS person "
            "WHERE person.user_id=bank.user_id AND " + _PERSON_ROW + ") "
            "ORDER BY bank.user_id",
            (CHARACTER_MEMORY_SESSION_ID, project_id, PERSONAL_AI_FEATURE_ID, PERSONAL_AI_FEATURE_ID),
        ).fetchall()
        return [str(r['user_id']) for r in rows if r['user_id']]
    finally:
        conn.close()


def recent_character_memories(data_dir: Path, *, character_id: str, project_id: str = 'pubcast', limit: int = 500, working_set: bool = False) -> List[Dict[str, Any]]:
    """Return the newest rows a character's own memory bank saved; exclude identities with personal-AI evidence anywhere in the log."""
    init_db(data_dir)
    conn = _conn(data_dir)
    try:
        order = "bank.ts DESC"
        columns = "bank.*"
        if working_set:
            # Within the authorized bank only. Never map an ambiguous pre-upgrade
            # content grant onto an arbitrary one of several older observations.
            columns += ", count(*) OVER (PARTITION BY bank.summary) AS occurrences"
            order = ("CAST(COALESCE(json_extract(bank.payload_json,'$.importance'),0.5) AS REAL) DESC, "
                     "bank.ts DESC, bank.rowid DESC")
        rows = conn.execute(
            "SELECT " + columns + " FROM memory_events AS bank "
            "WHERE bank.user_id=? AND bank.session_id=? AND bank.project_id=? AND bank.room_id=? "
            "AND NOT EXISTS (SELECT 1 FROM memory_events AS person "
            "WHERE person.user_id=bank.user_id AND " + _PERSON_ROW + ") "
            "ORDER BY " + order + " LIMIT ?",
            (character_id, CHARACTER_MEMORY_SESSION_ID, project_id, f'character_{character_id}',
             PERSONAL_AI_FEATURE_ID, PERSONAL_AI_FEATURE_ID, limit),
        ).fetchall()
        return [_row(r) for r in rows]
    finally:
        conn.close()


def context_summary(data_dir: Path, *, session_id: str, project_id: str, user_id: str, room_id: str) -> Dict[str, Any]:
    room_events = recent_for_room(data_dir, project_id=project_id, room_id=room_id, limit=8)
    user_events = recent_for_user(data_dir, user_id=user_id, limit=8, include_personal=False)
    motifs = []
    seen = set()
    for ev in room_events + user_events:
        for key in (ev.get('mood_trace'), ev.get('speaking_style'), ev.get('event_type')):
            if key and key not in seen:
                motifs.append(key)
                seen.add(key)
    return {
        'session_id': session_id,
        'project_id': project_id,
        'user_id': user_id,
        'room_id': room_id,
        'recent_room_events': room_events,
        'recent_user_events': user_events,
        'motifs': motifs[:12],
    }


def _row(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    d['payload'] = json.loads(d.pop('payload_json') or '{}')
    return d
