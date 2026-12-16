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
        CREATE INDEX IF NOT EXISTS idx_memory_room ON memory_events(project_id, room_id, ts DESC);
        CREATE INDEX IF NOT EXISTS idx_memory_user ON memory_events(user_id, ts DESC);
        CREATE INDEX IF NOT EXISTS idx_memory_session ON memory_events(session_id, ts DESC);
        ''')
        conn.commit()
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
        conn.commit()
    finally:
        conn.close()
    return event


def recent_for_room(data_dir: Path, *, project_id: str, room_id: str, limit: int = 12) -> List[Dict[str, Any]]:
    init_db(data_dir)
    conn = _conn(data_dir)
    try:
        rows = conn.execute(
            'SELECT * FROM memory_events WHERE project_id=? AND room_id=? ORDER BY ts DESC LIMIT ?',
            (project_id, room_id, limit),
        ).fetchall()
        return [_row(r) for r in rows]
    finally:
        conn.close()


def recent_for_user(data_dir: Path, *, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
    init_db(data_dir)
    conn = _conn(data_dir)
    try:
        rows = conn.execute('SELECT * FROM memory_events WHERE user_id=? ORDER BY ts DESC LIMIT ?', (user_id, limit)).fetchall()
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


def recent_character_memories(data_dir: Path, *, character_id: str, project_id: str = 'pubcast', limit: int = 500) -> List[Dict[str, Any]]:
    """Return the newest rows a character's own memory bank saved; exclude identities with personal-AI evidence anywhere in the log."""
    init_db(data_dir)
    conn = _conn(data_dir)
    try:
        rows = conn.execute(
            "SELECT bank.* FROM memory_events AS bank "
            "WHERE bank.user_id=? AND bank.session_id=? AND bank.project_id=? AND bank.room_id=? "
            "AND NOT EXISTS (SELECT 1 FROM memory_events AS person "
            "WHERE person.user_id=bank.user_id AND " + _PERSON_ROW + ") "
            "ORDER BY bank.ts DESC LIMIT ?",
            (character_id, CHARACTER_MEMORY_SESSION_ID, project_id, f'character_{character_id}',
             PERSONAL_AI_FEATURE_ID, PERSONAL_AI_FEATURE_ID, limit),
        ).fetchall()
        return [_row(r) for r in rows]
    finally:
        conn.close()


def context_summary(data_dir: Path, *, session_id: str, project_id: str, user_id: str, room_id: str) -> Dict[str, Any]:
    room_events = recent_for_room(data_dir, project_id=project_id, room_id=room_id, limit=8)
    user_events = recent_for_user(data_dir, user_id=user_id, limit=8)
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
