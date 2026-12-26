"""Who may decide what: the owner, and the positions the owner hands out.

Josie, 2026-12-04: "All user end responsibilities go to the primary owner of the program that is running the session,
unless they are delegated away." Under the owner are positions (director, host, security manager, moderator) "with
preset authorities that can be assigned to people. But that doesn't mean that the owner is giving away their ability
to take authority over those decisions."

This module is the one owner of that state:

* a **session** is a shoot, a gathering or another event the owner has open;
* a **grant** gives one person one position in one session (three sessions, three grants);
* a **saved assignment** gives it again by itself, in the sessions the owner ticked or in all of them;
* the **owner** holds everything, always, and whatever nobody was given stays with the owner;
* a **boot notice** tells whoever is in charge that someone was put out, so it can be undone.

Authority is never carried in a sign-in token: every check reads this record, so taking a position back works at once.
The position names are the ones in :mod:`modules.security_authority`.

The preset authorities below are a first draft for Josie to correct (handoffs/CRICKET_PLAN_2026-12-04.md).
"""
from __future__ import annotations

import json
import logging
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional, Sequence

from .security_authority import PrincipalRole

logger = logging.getLogger("pubcast.positions")

DIRECTOR = PrincipalRole.DIRECTOR.value.lower()
HOST = PrincipalRole.HOST.value.lower()
SECURITY_MANAGER = PrincipalRole.SECURITY_MANAGER.value.lower()
MODERATOR = PrincipalRole.MODERATOR.value.lower()

# Every authority here is checked by real code. One that nothing enforces does not belong in this list.
AUTHORITIES: Dict[str, str] = {
    "boot": "Boot someone (until the host lets them back in)",
    "ban": "Ban someone for good",
    "ban_day": "Ban someone for a day, after warnings",
    "waiting_room": "Send someone to the waiting room, and bring them back",
    "unban": "Let a booted or banned person back in",
    "mute": "Mute and unmute someone (their chat and their microphone)",
    "chat_ban": "Ban someone from chat, and lift it",
    "open_production": "Open a production slate",
    "answer_help": "Read and answer requests for help",
    "answer_host": "Read and answer requests for whoever is in charge",
    "answer_security": "Read and answer security flags",
    "answer_passwords": "Read and answer password requests",
    "read_log": "Read the security log",
    "record": "Record on their own device, from the studio pages",
    "open_recording": "Let everyone record, and stop it again",
}

# No position comes with "ban" or "chat_ban": those are the owner's, unless the owner gives them to someone by name.
PRESETS: Dict[str, frozenset] = {
    DIRECTOR: frozenset({"boot", "unban", "mute", "waiting_room", "ban_day", "open_production", "answer_help", "answer_host",
                       "record", "open_recording"}),
    HOST: frozenset({"boot", "unban", "mute", "waiting_room", "ban_day", "answer_help", "answer_host",
                     "record", "open_recording"}),
    SECURITY_MANAGER: frozenset({"boot", "unban", "mute", "waiting_room", "ban_day", "answer_security", "read_log"}),
    MODERATOR: frozenset({"boot", "mute", "waiting_room", "ban_day", "answer_help"}),
}
POSITION_NAMES = {DIRECTOR: "Director", HOST: "Host", SECURITY_MANAGER: "Security manager", MODERATOR: "Moderator"}

SESSION_KINDS = ("shoot", "gathering", "event")
LEAD = {"shoot": DIRECTOR, "gathering": HOST, "event": HOST}      # who is in charge of each kind of session
ALL_SESSIONS = "*"
# A standing moderator account (role "mod") already had the moderation routes. For the private line it counts as a
# moderator; anything beyond that now needs a position.
STANDING_ACCOUNT_ROLES = frozenset({"mod", "admin"})

# Josie, 2026-12-04: a day ban "only after multiple violations on the same day, and only after a cooldown period
# with explicit warnings in the waiting room."
WARNING_KINDS = ("timeout", "talk")        # a tune-up is help with a technical problem, not a violation
COOL_DOWN_SECONDS = 300                    # a shorter stay does not count as a cool-down

# Josie, 2026-12-04: the levels of discipline are "a message from the system that you are misbehaving, and a second
# message that" "this can't continue. And then after that, you might be frozen, or you might be booted to the waiting
# room, where you're given a talking to, and if it persists after that, you're banned."
SYSTEM_WARNINGS = ("You are misbehaving.", "This can't continue.")
LADDER_REFUSAL = ("Not yet. They need both system warnings today, and to have received them, before they can be "
                  "frozen, sent to the waiting room or booted.")

# Josie, 2026-12-13: "Guests should not be able to record unless the host lifts that ban. Because the recording is for
# somebody's project, for somebody's work or aspirational hobby or whatever. So unless they say everybody and anybody
# can record and tape whatever the hell they want, yeah, guests should be blocked from recording." Who is not a guest
# here: the owner, a moderator account (it already runs the studio recorder), and whoever holds "record" (the director
# of a shoot and the host of a gathering or event, or anyone the owner gives it to by name). The host lifts the ban
# for one session; the owner also has a switch for anywhere no open session covers.
HOUSE = ""                                  # the owner's own switch, for rooms no open session covers
RECORDING_REFUSED = "Guests can't record here. The host can let everyone record."
DRESSING_ROOM_REFUSED = "Nobody records in the dressing room."

MAX_OPEN_SESSIONS = 20
MAX_NOTICES = 50


class PositionError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def _name(value: Any, what: str, limit: int = 60) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PositionError(400, f"{what} is needed.")
    value = " ".join(value.split())
    if len(value) > limit:
        raise PositionError(400, f"{what} is limited to {limit} characters.")
    return value


def _extras(value: Any) -> List[str]:
    if value in (None, ""):
        return []
    if not isinstance(value, (list, tuple)) or any(v not in AUTHORITIES for v in value):
        raise PositionError(400, "Choose extra authorities from the list.")
    return sorted(set(value))


class Positions:
    def __init__(self, db_path: Path, audit: Callable[[str, str, Optional[str], str], None],
                 clock: Callable[[], float] = time.time) -> None:
        """`audit(action, actor, target, details)` writes to the security log."""
        self.path, self.audit, self.clock = Path(db_path), audit, clock
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, rooms TEXT NOT NULL,
                    opened REAL NOT NULL, opened_by TEXT NOT NULL, closed REAL);
                CREATE TABLE IF NOT EXISTS grants (
                    id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id), user_key TEXT NOT NULL,
                    user TEXT NOT NULL, position TEXT NOT NULL, extras TEXT NOT NULL, granted_by TEXT NOT NULL,
                    at REAL NOT NULL, revoked REAL, revoked_by TEXT NOT NULL DEFAULT '');
                CREATE TABLE IF NOT EXISTS saved (
                    id TEXT PRIMARY KEY, user_key TEXT NOT NULL, user TEXT NOT NULL, position TEXT NOT NULL,
                    extras TEXT NOT NULL, scope TEXT NOT NULL, saved_by TEXT NOT NULL, at REAL NOT NULL, removed REAL);
                CREATE TABLE IF NOT EXISTS notices (
                    id TEXT PRIMARY KEY, at REAL NOT NULL, ban_id TEXT NOT NULL, target TEXT NOT NULL,
                    issued_by TEXT NOT NULL, kind TEXT NOT NULL, reason TEXT NOT NULL,
                    undone REAL, undone_by TEXT NOT NULL DEFAULT '');
                CREATE TABLE IF NOT EXISTS notice_seen (
                    notice_id TEXT NOT NULL, user_key TEXT NOT NULL, PRIMARY KEY (notice_id, user_key));
                CREATE TABLE IF NOT EXISTS waiting (
                    id TEXT PRIMARY KEY, at REAL NOT NULL, user_key TEXT NOT NULL, user TEXT NOT NULL,
                    sent_by TEXT NOT NULL, kind TEXT NOT NULL, warning TEXT NOT NULL, seconds INTEGER NOT NULL,
                    until REAL NOT NULL, seen REAL, ended REAL, ended_by TEXT NOT NULL DEFAULT '');
                CREATE TABLE IF NOT EXISTS house (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS system_warnings (
                    id TEXT PRIMARY KEY, at REAL NOT NULL, user_key TEXT NOT NULL, user TEXT NOT NULL,
                    sent_by TEXT NOT NULL, level INTEGER NOT NULL, seen REAL);
            """)
            if "anyone_records" not in {r["name"] for r in db.execute("PRAGMA table_info(sessions)")}:
                db.execute("ALTER TABLE sessions ADD COLUMN anyone_records INTEGER NOT NULL DEFAULT 0")
            have = {r["name"] for r in db.execute("PRAGMA table_info(waiting)")}
            for column in ("room", "reason", "appointee", "outcome", "talk_report", "owner_sent"):
                if column not in have:
                    db.execute(f"ALTER TABLE waiting ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
            # A restart lets everyone out of a timed stay, so one it cut short was not sat out. A talking-to has no
            # timer and is not over until somebody has had the talk, so it stays open.
            db.execute("UPDATE waiting SET ended = ?, ended_by = 'restart' WHERE ended IS NULL AND kind != 'talk'"
                       " AND (until > ? OR until = 0)", (self.clock(), self.clock()))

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

    # ---- sessions ---------------------------------------------------------------------------------------------
    @staticmethod
    def _session_view(row: sqlite3.Row) -> Dict[str, Any]:
        return {"id": row["id"], "name": row["name"], "kind": row["kind"], "rooms": json.loads(row["rooms"]),
                "opened": row["opened"], "closed": row["closed"], "lead": LEAD[row["kind"]],
                "anyone_records": bool(row["anyone_records"])}

    def sessions(self, open_only: bool = True) -> List[Dict[str, Any]]:
        where = " WHERE closed IS NULL" if open_only else ""
        with self._db() as db:
            return [self._session_view(r) for r in db.execute(f"SELECT * FROM sessions{where} ORDER BY opened DESC LIMIT 200")]

    def open_session(self, name: Any, kind: Any, rooms: Any, by: str) -> Dict[str, Any]:
        name = _name(name, "A session name")
        if kind not in SESSION_KINDS:
            raise PositionError(400, "A session is a shoot, a gathering or an event.")
        if rooms in (None, ""):
            rooms = []
        if not isinstance(rooms, list) or len(rooms) > 40 or any(not isinstance(r, str) or not r or len(r) > 80 for r in rooms):
            raise PositionError(400, "Rooms must be a list of room names.")
        session_id = "S-" + secrets.token_hex(5)
        now = self.clock()
        with self._db() as db:
            live = db.execute("SELECT name FROM sessions WHERE closed IS NULL").fetchall()
            if len(live) >= MAX_OPEN_SESSIONS:
                raise PositionError(409, "Close a session before opening another.")
            if any(r["name"].casefold() == name.casefold() for r in live):
                raise PositionError(409, "A session with that name is already open.")
            db.execute("INSERT INTO sessions (id, name, kind, rooms, opened, opened_by, closed) VALUES (?,?,?,?,?,?,NULL)",
                       (session_id, name, kind, json.dumps(sorted(set(rooms))), now, by))
            row = db.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            auto = [s for s in db.execute("SELECT * FROM saved WHERE removed IS NULL") if self._covers(s, name)]
        self.audit("SESSION_OPEN", by, None, f"session={session_id} kind={kind} name={name}")
        for saved in auto:
            self.audit("POSITION_AUTO_ASSIGN", by, saved["user"],
                       f"session={session_id} position={saved['position']} saved={saved['id']}")
        return self._session_view(row)

    def close_session(self, session_id: str, by: str) -> None:
        with self._db() as db:
            changed = db.execute("UPDATE sessions SET closed = ? WHERE id = ? AND closed IS NULL",
                                 (self.clock(), session_id)).rowcount
        if not changed:
            raise PositionError(404, "There is no open session with that number.")
        self.audit("SESSION_CLOSE", by, None, f"session={session_id}")

    def is_closed(self, session_id: str) -> bool:
        """Confirm a recorded close. An unknown session is never a closed session."""
        with self._db() as db:
            return db.execute("SELECT 1 FROM sessions WHERE id = ? AND closed IS NOT NULL",
                              (session_id,)).fetchone() is not None

    # ---- giving and taking back -------------------------------------------------------------------------------
    @staticmethod
    def _position_for(position: Any, kind: Optional[str] = None) -> str:
        if position not in PRESETS:
            raise PositionError(400, "Choose director, host, security manager or moderator.")
        if kind and position in (DIRECTOR, HOST) and LEAD[kind] != position:
            raise PositionError(400, "A shoot has a director. A gathering or event has a host.")
        return position

    def grant(self, session_id: str, user: Any, position: Any, extras: Any, by: str) -> str:
        user = _name(user, "A person", 128)
        extra = _extras(extras)
        grant_id = "G-" + secrets.token_hex(5)
        with self._db() as db:
            session = db.execute("SELECT * FROM sessions WHERE id = ? AND closed IS NULL", (session_id,)).fetchone()
            if session is None:
                raise PositionError(404, "There is no open session with that number.")
            position = self._position_for(position, session["kind"])
            if db.execute("SELECT 1 FROM grants WHERE session_id = ? AND user_key = ? AND position = ? AND revoked IS NULL",
                          (session_id, user.casefold(), position)).fetchone():
                raise PositionError(409, "They already hold that position in this session.")
            db.execute("INSERT INTO grants (id, session_id, user_key, user, position, extras, granted_by, at)"
                       " VALUES (?,?,?,?,?,?,?,?)",
                       (grant_id, session_id, user.casefold(), user, position, json.dumps(extra), by, self.clock()))
        self.audit("POSITION_GRANT", by, user, f"session={session_id} position={position} extras={','.join(extra)}")
        return grant_id

    def revoke(self, grant_id: str, by: str) -> None:
        with self._db() as db:
            row = db.execute("SELECT * FROM grants WHERE id = ? AND revoked IS NULL", (grant_id,)).fetchone()
            if row is None:
                raise PositionError(404, "There is no such assignment.")
            db.execute("UPDATE grants SET revoked = ?, revoked_by = ? WHERE id = ?", (self.clock(), by, grant_id))
        self.audit("POSITION_REVOKE", by, row["user"], f"session={row['session_id']} position={row['position']}")

    def save_assignment(self, user: Any, position: Any, extras: Any, scope: Any, by: str) -> str:
        user = _name(user, "A person", 128)
        position = self._position_for(position)
        extra = _extras(extras)
        if scope == ALL_SESSIONS:
            names: List[str] = [ALL_SESSIONS]
        else:
            if not isinstance(scope, list) or not scope or len(scope) > 40:
                raise PositionError(400, "Tick the sessions this covers, or choose all of your sessions.")
            names = sorted({_name(n, "A session name") for n in scope})
            if ALL_SESSIONS in names:
                names = [ALL_SESSIONS]
        saved_id = "A-" + secrets.token_hex(5)
        with self._db() as db:
            db.execute("UPDATE saved SET removed = ? WHERE user_key = ? AND position = ? AND removed IS NULL",
                       (self.clock(), user.casefold(), position))          # one saved assignment per person and position
            db.execute("INSERT INTO saved VALUES (?,?,?,?,?,?,?,?,NULL)",
                       (saved_id, user.casefold(), user, position, json.dumps(extra), json.dumps(names), by, self.clock()))
            row = db.execute("SELECT * FROM saved WHERE id = ?", (saved_id,)).fetchone()
            live = [s for s in db.execute("SELECT * FROM sessions WHERE closed IS NULL") if self._covers(row, s["name"])]
        self.audit("POSITION_SAVED", by, user, f"position={position} sessions={','.join(names)} saved={saved_id}")
        for session in live:
            self.audit("POSITION_AUTO_ASSIGN", by, user, f"session={session['id']} position={position} saved={saved_id}")
        return saved_id

    def remove_saved(self, saved_id: str, by: str) -> None:
        with self._db() as db:
            row = db.execute("SELECT * FROM saved WHERE id = ? AND removed IS NULL", (saved_id,)).fetchone()
            if row is None:
                raise PositionError(404, "There is no such saved assignment.")
            db.execute("UPDATE saved SET removed = ? WHERE id = ?", (self.clock(), saved_id))
        self.audit("POSITION_SAVED_REMOVED", by, row["user"], f"position={row['position']} saved={saved_id}")

    def assignments(self) -> List[Dict[str, Any]]:
        """Direct grants in open sessions."""
        with self._db() as db:
            rows = db.execute("SELECT g.* FROM grants g JOIN sessions s ON s.id = g.session_id"
                              " WHERE g.revoked IS NULL AND s.closed IS NULL ORDER BY g.at").fetchall()
        return [{"id": r["id"], "session_id": r["session_id"], "user": r["user"], "position": r["position"],
                 "extras": json.loads(r["extras"])} for r in rows]

    def saved(self) -> List[Dict[str, Any]]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM saved WHERE removed IS NULL ORDER BY at").fetchall()
        return [{"id": r["id"], "user": r["user"], "position": r["position"], "extras": json.loads(r["extras"]),
                 "sessions": json.loads(r["scope"])} for r in rows]

    # ---- who holds what ---------------------------------------------------------------------------------------
    @staticmethod
    def _covers(saved: sqlite3.Row, session_name: str) -> bool:
        names = json.loads(saved["scope"])
        return ALL_SESSIONS in names or session_name.casefold() in {n.casefold() for n in names}

    def holdings(self) -> List[Dict[str, Any]]:
        """Every position anyone holds right now, in an open session, whether granted or auto-assigned."""
        out: List[Dict[str, Any]] = []
        seen = set()
        with self._db() as db:
            live = {r["id"]: r for r in db.execute("SELECT * FROM sessions WHERE closed IS NULL")}
            rows = [(r, r["session_id"], False) for r in db.execute("SELECT * FROM grants WHERE revoked IS NULL")]
            for saved in db.execute("SELECT * FROM saved WHERE removed IS NULL"):
                for session in live.values():
                    kind_fits = saved["position"] not in (DIRECTOR, HOST) or LEAD[session["kind"]] == saved["position"]
                    if kind_fits and self._covers(saved, session["name"]):
                        rows.append((saved, session["id"], True))
        for row, session_id, auto in rows:
            session = live.get(session_id)
            key = (row["user_key"], session_id, row["position"])
            if session is None or (auto and key in seen):
                continue
            seen.add(key)
            out.append({"user": row["user"], "user_key": row["user_key"], "position": row["position"], "saved": auto,
                        "session_id": session_id, "session": session["name"], "kind": session["kind"],
                        "rooms": json.loads(session["rooms"]),
                        "authorities": sorted(PRESETS[row["position"]] | set(json.loads(row["extras"])))})
        return out

    def held(self, user: str) -> List[Dict[str, Any]]:
        return [h for h in self.holdings() if h["user_key"] == str(user).casefold()]

    def authorities(self, user: str, role: Optional[str] = None) -> frozenset:
        if role == "owner":
            return frozenset(AUTHORITIES)
        found: set = set()
        for holding in self.held(user):
            found.update(holding["authorities"])
        if role in STANDING_ACCOUNT_ROLES:
            found.update(PRESETS[MODERATOR])
        return frozenset(found)

    def reach(self, user: str, role: Optional[str] = None) -> Dict[str, Optional[frozenset]]:
        """Each authority held, with the rooms it covers. None means everywhere (the owner, a moderator account, or a
        position in a session that was not limited to rooms)."""
        if role == "owner":
            return {a: None for a in AUTHORITIES}
        out: Dict[str, Optional[frozenset]] = {}
        for holding in self.held(user):
            rooms = frozenset(holding["rooms"]) or None
            for authority in holding["authorities"]:
                if authority not in out:
                    out[authority] = rooms
                elif out[authority] is not None:
                    out[authority] = None if rooms is None else out[authority] | rooms
        if role in STANDING_ACCOUNT_ROLES:
            out.update({a: None for a in PRESETS[MODERATOR]})
        return out

    def can(self, user: str, role: Optional[str], authority: str) -> bool:
        return authority in self.authorities(user, role)

    def may_act_on(self, actor: str, actor_role: Optional[str], target: str, target_role: Optional[str]) -> bool:
        """Nobody but the owner acts against the owner. Someone acting only through a position cannot act against a
        moderator account or another position holder: that is the owner's call."""
        if actor_role == "owner":
            return True
        if target_role == "owner":
            return False
        if actor_role in STANDING_ACCOUNT_ROLES:
            return True
        return target_role not in STANDING_ACCOUNT_ROLES and not self.held(target)

    def session_for(self, room: str) -> Optional[Dict[str, Any]]:
        """The open session a person in `room` is in: the newest one that names the room, else the newest one that
        names no rooms (it covers them all). None when no open session covers the room."""
        live = self.sessions()
        named = [s for s in live if room and room in s["rooms"]]
        return (named or [s for s in live if not s["rooms"]] or [None])[0]

    def in_charge(self, room: str, present: Callable[[str], bool]) -> Dict[str, Any]:
        """Who is in charge of what happens in `room` right now: the director of a shoot or the host of a gathering,
        if one is around. Otherwise the owner (``users`` is then empty and ``title`` is "owner")."""
        live = self.sessions()
        matched = [s for s in live if room and room in s["rooms"]]
        if not matched:
            matched = [s for s in live if not s["rooms"]] if room else live
        ids = {s["id"] for s in matched}
        leads = [h for h in self.holdings()
                 if h["session_id"] in ids and h["position"] == LEAD[h["kind"]] and present(h["user"])]
        if not leads:
            return {"title": "owner", "users": [], "sessions": [s["name"] for s in matched]}
        titles = sorted({POSITION_NAMES[h["position"]].lower() for h in leads})
        return {"title": " and ".join(titles), "users": sorted({h["user"] for h in leads}),
                "sessions": sorted({h["session"] for h in leads})}

    # ---- who may record ---------------------------------------------------------------------------------------
    @staticmethod
    def _names_room(rooms: Sequence[str], room: str) -> bool:
        """The stage pages call the whole studio "studio"; a session that names any studio room (or the control room)
        covers them too."""
        if room in rooms:
            return True
        return room == "studio" and any(r.startswith("studio") or r == "control_room" for r in rooms)

    def recording_session(self, room: str) -> Optional[Dict[str, Any]]:
        """The open session whose host decides about recording in `room`: the newest one that names it, else the
        newest one that names no rooms. None when no open session covers it (the owner's own switch decides then)."""
        live = self.sessions()
        named = [s for s in live if room and self._names_room(s["rooms"], room)]
        return (named or [s for s in live if not s["rooms"]] or [None])[0]

    def house_records(self) -> bool:
        with self._db() as db:
            row = db.execute("SELECT value FROM house WHERE key = 'anyone_records'").fetchone()
        return bool(row and row["value"] == "1")

    def may_switch_recording(self, user: str, role: Optional[str], session_id: str) -> bool:
        """The owner always. For a session, whoever holds "open_recording" in it (its director or host by default)."""
        if role == "owner":
            return True
        return bool(session_id) and any(h["session_id"] == session_id and "open_recording" in h["authorities"]
                                        for h in self.held(user))

    def set_anyone_records(self, session_id: str, on: bool, user: str, role: Optional[str]) -> Dict[str, Any]:
        """Lift the ban on guests recording (on) or put it back (off), for one open session or, with HOUSE, for
        everywhere no open session covers."""
        if not isinstance(on, bool):
            raise PositionError(400, "Say whether everyone may record: true or false.")
        if session_id == HOUSE:
            if role != "owner":
                raise PositionError(403, "Only the owner decides about recording where no session is open.")
            with self._db() as db:
                db.execute("INSERT INTO house VALUES ('anyone_records', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                           ("1" if on else "0",))
            self.audit("RECORDING_OPENED" if on else "RECORDING_CLOSED", user, None, "session=none (owner's own switch)")
            return {"session_id": HOUSE, "session": "", "anyone_records": on}
        with self._db() as db:
            row = db.execute("SELECT * FROM sessions WHERE id = ? AND closed IS NULL", (session_id,)).fetchone()
        if row is None:
            raise PositionError(404, "There is no open session with that number.")
        if not self.may_switch_recording(user, role, session_id):
            raise PositionError(403, "Only the host of this session, or the owner, decides who may record.")
        with self._db() as db:
            db.execute("UPDATE sessions SET anyone_records = ? WHERE id = ?", (1 if on else 0, session_id))
        self.audit("RECORDING_OPENED" if on else "RECORDING_CLOSED", user, None, f"session={session_id} name={row['name']}")
        return {"session_id": session_id, "session": row["name"], "anyone_records": on}

    def recording_switches(self, user: str, role: Optional[str]) -> List[Dict[str, Any]]:
        """The switches this person may flip: each open session they decide for, and the owner's own switch."""
        out = [{"session_id": s["id"], "session": s["name"], "anyone_records": s["anyone_records"]}
               for s in self.sessions() if self.may_switch_recording(user, role, s["id"])]
        if role == "owner":
            out.append({"session_id": HOUSE, "session": "", "anyone_records": self.house_records()})
        return out

    def may_record(self, user: str, role: Optional[str], room: str) -> Dict[str, Any]:
        """May this person record, on their own device, in `room`? With the reason when not, in plain words."""
        from .cadet_awareness import is_dressing_room        # the one place that is never filmed
        session = self.recording_session(room)
        anyone = session["anyone_records"] if session else self.house_records()
        base = {"session": session["name"] if session else "", "session_id": session["id"] if session else HOUSE,
                "anyone_records": anyone}
        if room and is_dressing_room(room):
            return dict(base, allowed=False, reason=DRESSING_ROOM_REFUSED)
        if role == "owner" or role in STANDING_ACCOUNT_ROLES:
            return dict(base, allowed=True, reason="")
        reach = self.reach(user, role)
        if "record" in reach and (reach["record"] is None or self._names_room(reach["record"], room)):
            return dict(base, allowed=True, reason="")
        if anyone:
            return dict(base, allowed=True, reason="")
        return dict(base, allowed=False, reason=RECORDING_REFUSED)

    # ---- boot notices -----------------------------------------------------------------------------------------
    def record_boot(self, ban_id: str, target: str, issued_by: str, kind: str, reason: str) -> str:
        notice_id = "N-" + secrets.token_hex(5)
        with self._db() as db:
            db.execute("INSERT INTO notices (id, at, ban_id, target, issued_by, kind, reason) VALUES (?,?,?,?,?,?,?)",
                       (notice_id, self.clock(), ban_id, target, issued_by, kind, str(reason or "")[:512]))
        return notice_id

    def hears_of_boots(self, user: str) -> bool:
        """Directors, hosts and security managers of any open session: everyone in charge is warned."""
        return any(h["position"] in (DIRECTOR, HOST, SECURITY_MANAGER) for h in self.held(user))

    def notices_for(self, user: str, role: Optional[str]) -> List[Dict[str, Any]]:
        if role != "owner" and not self.hears_of_boots(user):
            return []
        key = str(user).casefold()
        with self._db() as db:
            rows = db.execute("SELECT * FROM notices n WHERE target != ? COLLATE NOCASE AND NOT EXISTS"
                              " (SELECT 1 FROM notice_seen s WHERE s.notice_id = n.id AND s.user_key = ?)"
                              " ORDER BY at DESC LIMIT ?", (user, key, MAX_NOTICES)).fetchall()
        return [{"id": r["id"], "at": r["at"], "target": r["target"], "by": r["issued_by"], "kind": r["kind"],
                 "reason": r["reason"], "undone": r["undone"] is not None, "undone_by": r["undone_by"]} for r in rows]

    def notice(self, notice_id: str) -> Dict[str, Any]:
        with self._db() as db:
            row = db.execute("SELECT * FROM notices WHERE id = ?", (notice_id,)).fetchone()
        if row is None:
            raise PositionError(404, "There is no such notice.")
        return dict(row)

    def mark_seen(self, notice_id: str, user: str) -> None:
        self.notice(notice_id)
        with self._db() as db:
            db.execute("INSERT OR IGNORE INTO notice_seen VALUES (?,?)", (notice_id, str(user).casefold()))

    def mark_undone(self, target: str, by: str, waiting: bool = False) -> None:
        """Close the notices that were undone: boots and bans, or (``waiting``) stays in the waiting room, a
        talking-to included."""
        with self._db() as db:
            db.execute("UPDATE notices SET undone = ?, undone_by = ? WHERE target = ? COLLATE NOCASE AND undone IS NULL"
                       f" AND kind {'IN' if waiting else 'NOT IN'} ('waiting', 'talking')", (self.clock(), by, target))

    # ---- the two messages from the system, before anything stronger ------------------------------------------
    def _system_warnings(self, target: str) -> List[sqlite3.Row]:
        today = time.localtime(self.clock())[:3]
        with self._db() as db:
            rows = db.execute("SELECT * FROM system_warnings WHERE user_key = ? ORDER BY at",
                              (str(target).casefold(),)).fetchall()
        return [r for r in rows if time.localtime(r["at"])[:3] == today]

    def system_warnings_today(self, target: str) -> Dict[str, int]:
        rows = self._system_warnings(target)
        return {"sent": len(rows), "received": sum(1 for r in rows if r["seen"] is not None)}

    def warn(self, target: str, by: str) -> Dict[str, Any]:
        """Record the next of today's two system messages. The second can only follow a first that arrived."""
        with self._lock:
            rows = self._system_warnings(target)
            if any(r["seen"] is None for r in rows):
                raise PositionError(409, "The last warning hasn't reached them yet. It will when they reconnect.")
            level = len(rows) + 1
            if level > len(SYSTEM_WARNINGS):
                raise PositionError(409, "They have had both warnings today. Freeze them or send them to the waiting room.")
            warning_id = "Y-" + secrets.token_hex(5)
            self.audit("SYSTEM_WARNING", by, target, f"level={level}")
            with self._db() as db:
                db.execute("INSERT INTO system_warnings VALUES (?,?,?,?,?,?,NULL)",
                           (warning_id, self.clock(), str(target).casefold(), target, by, level))
        return {"id": warning_id, "level": level, "text": SYSTEM_WARNINGS[level - 1]}

    def unreceived_warnings(self, target: str) -> List[Dict[str, Any]]:
        return [{"id": r["id"], "level": r["level"], "text": SYSTEM_WARNINGS[r["level"] - 1]}
                for r in self._system_warnings(target) if r["seen"] is None]

    def warning_received(self, warning_id: str) -> None:
        with self._db() as db:
            db.execute("UPDATE system_warnings SET seen = ? WHERE id = ? AND seen IS NULL", (self.clock(), warning_id))

    def ladder_refusal(self, actor: str, actor_role: Optional[str], target: str) -> Optional[str]:
        """Why this person may not yet freeze, send away or boot `target`, or None. The owner, and anyone the owner
        gave "ban", are not held to it (the same people who need no warnings before a day ban)."""
        if self.can(actor, actor_role, "ban"):
            return None
        return None if self.system_warnings_today(target)["received"] >= len(SYSTEM_WARNINGS) else LADDER_REFUSAL

    # ---- the waiting room: warnings and cool-downs ------------------------------------------------------------
    # A stay with until = 0 has no timer: a talking-to ends when the talk does, a tune-up when they are sorted.
    def record_wait(self, target: str, by: str, kind: str, warning: str, seconds: int, room: str = "",
                    reason: str = "", owner_sent: bool = False) -> str:
        wait_id, now = "W-" + secrets.token_hex(5), self.clock()
        with self._db() as db:
            db.execute("UPDATE waiting SET ended = ?, ended_by = ? WHERE user_key = ? AND ended IS NULL"
                       " AND (until > ? OR until = 0)", (now, by, target.casefold(), now))   # sent again before it ended
            db.execute("INSERT INTO waiting (id, at, user_key, user, sent_by, kind, warning, seconds, until, room, reason,"
                       " owner_sent) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       (wait_id, now, target.casefold(), target, by, kind, str(warning or "")[:512], seconds,
                        now + seconds if seconds else 0, str(room or "")[:80], str(reason or "")[:512],
                        "1" if owner_sent else ""))
        return wait_id

    def wait_seen(self, target: str) -> None:
        """Their page received the waiting-room screen, so they have been given the warning."""
        now = self.clock()
        with self._db() as db:
            db.execute("UPDATE waiting SET seen = ? WHERE user_key = ? AND seen IS NULL AND ended IS NULL"
                       " AND (until > ? OR until = 0)", (now, target.casefold(), now))

    def end_wait(self, target: str, by: str) -> None:
        with self._db() as db:
            db.execute("UPDATE waiting SET ended = ?, ended_by = ? WHERE user_key = ? AND ended IS NULL",
                       (self.clock(), by, target.casefold()))

    def open_talks(self) -> List[Dict[str, Any]]:
        """Everyone still waiting for a talking-to, oldest first."""
        with self._db() as db:
            return [dict(r) for r in db.execute("SELECT * FROM waiting WHERE kind = 'talk' AND ended IS NULL ORDER BY at")]

    def open_talk(self, target: str) -> Optional[Dict[str, Any]]:
        return next((t for t in self.open_talks() if t["user_key"] == str(target).casefold()), None)

    def talk_by_report(self, report_id: str) -> Optional[Dict[str, Any]]:
        with self._db() as db:
            row = db.execute("SELECT * FROM waiting WHERE talk_report = ? AND kind = 'talk'", (str(report_id),)).fetchone()
        return dict(row) if row else None

    def set_talk_report(self, wait_id: str, report_id: str) -> None:
        with self._db() as db:
            db.execute("UPDATE waiting SET talk_report = ? WHERE id = ?", (report_id, wait_id))

    def hosts_talks(self, user: str, role: Optional[str]) -> bool:
        """The owner, or the host of anything open (its director, during a shoot): they hold talking-tos and may
        appoint someone else to hold one. No other position does, unless appointed."""
        return role == "owner" or any(h["position"] in (HOST, DIRECTOR) for h in self.held(user))

    def may_talk(self, user: str, role: Optional[str], talk: Dict[str, Any]) -> bool:
        """May this person talk with them and decide? An owner-sent talking-to is the owner's, or whoever the owner
        appoints. Nobody holds their own."""
        if str(user).casefold() == talk["user_key"]:
            return False
        if role == "owner" or str(user).casefold() == str(talk["appointee"]).casefold():
            return True
        return not talk["owner_sent"] and self.hosts_talks(user, role)

    def appoint(self, target: str, appointee: str, by: str) -> None:
        talk = self.open_talk(target)
        if talk is None:
            raise PositionError(404, "They are not waiting for a talking-to.")
        if appointee.casefold() == talk["user_key"]:
            raise PositionError(400, "Nobody can hold their own talking-to.")
        self.audit("TALK_APPOINT", by, talk["user"], f"appointee={appointee}")
        with self._db() as db:
            db.execute("UPDATE waiting SET appointee = ? WHERE id = ?", (appointee, talk["id"]))

    def settle_talk(self, target: str, by: str, outcome: str) -> None:
        """How a talking-to ended: 'glitch', 'last_warning' or 'let_go'."""
        with self._db() as db:
            db.execute("UPDATE waiting SET ended = ?, ended_by = ?, outcome = ? WHERE user_key = ? AND kind = 'talk'"
                       " AND ended IS NULL", (self.clock(), by, outcome, str(target).casefold()))

    def warnings_today(self, target: str) -> Dict[str, Any]:
        """Today's warnings for one person, whether a cool-down was sat out, and whether a day ban is now allowed:
        a warning, a cool-down they sat out, and then another warning after it. A talking-to that ended in a last
        warning counts as a warning that was sat out. `last_warning` is when they last had one, on any day."""
        now = self.clock()
        today = time.localtime(now)[:3]
        with self._db() as db:
            rows = db.execute("SELECT * FROM waiting WHERE user_key = ? ORDER BY at", (str(target).casefold(),)).fetchall()
        warned = []                                       # (when it was given, when its cool-down was sat out or None, id)
        last = None
        for r in rows:
            if r["kind"] == "talk" and r["outcome"] == "last_warning":
                last = r["ended"]
                if time.localtime(r["ended"])[:3] == today:
                    warned.append((r["ended"], r["ended"], r["id"]))
            elif (r["kind"] in WARNING_KINDS and r["kind"] != "talk" and r["warning"] and r["seen"] is not None
                  and time.localtime(r["at"])[:3] == today):
                sat = (r["seconds"] >= COOL_DOWN_SECONDS and now >= r["until"]
                       and (r["ended"] is None or r["ended"] >= r["until"] - 2))
                warned.append((r["at"], r["until"] if sat else None, r["id"]))
        sat_out = [w for w in warned if w[1] is not None]
        ready = any(later[2] != first[2] and later[0] >= first[1] - 2 for first in sat_out for later in warned)
        return {"warnings": len(warned), "cooled": bool(sat_out), "ready": ready, "last_warning": last}


__all__ = ["Positions", "PositionError", "AUTHORITIES", "PRESETS", "POSITION_NAMES", "SESSION_KINDS", "LEAD",
           "DIRECTOR", "HOST", "SECURITY_MANAGER", "MODERATOR", "ALL_SESSIONS", "STANDING_ACCOUNT_ROLES", "HOUSE",
           "RECORDING_REFUSED", "DRESSING_ROOM_REFUSED"]
