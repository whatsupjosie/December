"""What automatic security has done by itself, and what it has drafted for a person to decide.

The user, 2026-12-13, on how much automatic security may do alone: "let it act alone on trouble with the system, not on
trouble with people, and never let it do anything that can't be undone." What it may do by itself, at once:

    "Block a hack, a flood of sign-in attempts, or an unknown source sending commands to mics, cameras or controls.
     Lock a control someone is tampering with until a person unlocks it. Quarantine a suspicious file. Slow down a
     spam flood. After any of these it logs itself as the one who acted, tells security or Jeremy, and a person can
     reverse it with one press."

So each of those is a *hold* kept here: what is held (a connection's sign-ins, a connection's commands, a control, a
file, an account's chat speed), which rule did it, when, and, once a person presses Undo, who lifted it and when. A
hold has no timer: it stays until a person lifts it.

"Trouble with people stays with a person ... Automatic security notices it, logs it, pulls up the related events and
suggests the next step on your discipline ladder. The host decides." Those drafts are *suggestions* kept here too.

"Never, whatever the settings: permanent bans, booting someone from the event, acting against the owner or host,
reading memories, or deciding whether someone meant it." Nothing in this file can do any of those: there is no code
here that bans, boots, reads a memory or sets an outcome.

And for when nobody is on duty, "The owner chooses for each room what it may do when nobody is on duty ... Option one
would be the default": the per-room choice is kept here as ``notice`` (the default) or ``warnings``. A third choice, a
holding step with a time limit, waits on the user for the length of that limit and is not offered.
"""
from __future__ import annotations

import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

ACTOR = "system_security"
ACTED = "AUTO_SECURITY_ACTED"
UNDONE = "AUTO_SECURITY_UNDONE"
DRAFTED = "AUTO_SECURITY_DRAFTED"
WARNING_SENT = "AUTO_SECURITY_WARNING_SENT"
SUGGESTION_SET_ASIDE = "AUTO_SECURITY_SET_ASIDE"
ROOM_RULE_SET = "AUTO_SECURITY_ROOM_RULE"

SIGN_IN, COMMANDS, CONTROL, QUARANTINE, SLOW = "sign_in", "commands", "control", "quarantine", "slow"
KINDS = (SIGN_IN, COMMANDS, CONTROL, QUARANTINE, SLOW)
KIND_WORDS = {
    SIGN_IN: "Sign-ins held from one connection",
    COMMANDS: "Commands held from one connection",
    CONTROL: "Control locked",
    QUARANTINE: "File quarantined",
    SLOW: "Chat slowed",
}

# [C] Claude's numbers, for the user to change.
SLOW_SECONDS = 20                     # a slowed account may send one message every 20 seconds
NOTICE, WARNINGS = "notice", "warnings"
ROOM_CHOICES = (NOTICE, WARNINGS)     # the holding step waits on the user's time limit
ROOM_CHOICE_WORDS = {
    NOTICE: "Notice only: it writes it down and tells Jeremy (the default)",
    WARNINGS: "It may send the first and second warnings itself",
}
MAX_LIST = 200

# Connections that are this computer itself. Holding them would hold the owner at their own desk.
OWN_COMPUTER = frozenset({"127.0.0.1", "::1", "localhost", ""})

# Files that run when opened (Windows programs and scripts), and the first bytes of programs for any system.
RUNNABLE_EXTENSIONS = frozenset({
    ".exe", ".dll", ".scr", ".com", ".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh",
    ".hta", ".msi", ".msp", ".lnk", ".reg", ".jar", ".cpl", ".pif", ".scf", ".app",
})
PROGRAM_MAGIC = (b"MZ", b"\x7fELF", b"\xca\xfe\xba\xbe", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe",
                 b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce")


def suspicious_file(name: str, first_bytes: bytes) -> str:
    """Why a file looks like something that runs when opened ('' when it does not)."""
    lowered = str(name or "").lower()
    parts = lowered.split(".")
    if len(parts) > 1 and "." + parts[-1] in RUNNABLE_EXTENSIONS:
        hidden = len(parts) > 2
        return ("its name ends in a document name and then ." + parts[-1] + ", a kind of file that runs when opened"
                if hidden else "it is a ." + parts[-1] + " file, a kind that runs when opened")
    if any(first_bytes.startswith(m) for m in PROGRAM_MAGIC):
        return "it is a program, whatever its name says"
    return ""


def _now_dict(row: sqlite3.Row) -> Dict[str, Any]:
    out = dict(row)
    out["active"] = out.get("lifted_at") is None
    out["what"] = KIND_WORDS.get(out.get("kind"), out.get("kind"))
    return out


class SecurityHolds:
    """Thread-safe store. Every change is written before it is reported."""

    def __init__(self, path: Path, log: Callable[[str, str, Optional[str], str], Any],
                 clock: Callable[[], float] = time.time):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.log, self.clock = log, clock
        self._lock = threading.RLock()
        self._last_message: Dict[str, float] = {}
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS holds (id TEXT PRIMARY KEY, at REAL NOT NULL, kind TEXT NOT NULL,
                    key TEXT NOT NULL, rule TEXT NOT NULL, words TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
                    lifted_at REAL, lifted_by TEXT);
                CREATE INDEX IF NOT EXISTS holds_key ON holds (kind, key);
                CREATE TABLE IF NOT EXISTS trusted (address TEXT PRIMARY KEY, at REAL NOT NULL, why TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS room_rules (room TEXT PRIMARY KEY, choice TEXT NOT NULL, by TEXT NOT NULL,
                    at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS suggestions (id TEXT PRIMARY KEY, at REAL NOT NULL, anchor INTEGER UNIQUE,
                    target TEXT NOT NULL, why TEXT NOT NULL, level INTEGER, text TEXT NOT NULL DEFAULT '',
                    step TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open', decided_by TEXT, decided_at REAL);
            """)

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            db = sqlite3.connect(self.path, timeout=10)
            db.row_factory = sqlite3.Row
            try:
                with db:
                    yield db
            finally:
                db.close()

    # ---- holds ------------------------------------------------------------------------------------------------
    def active(self, kind: str, key: str) -> Optional[Dict[str, Any]]:
        with self._db() as db:
            row = db.execute("SELECT * FROM holds WHERE kind = ? AND key = ? AND lifted_at IS NULL"
                             " ORDER BY at DESC LIMIT 1", (kind, str(key).casefold())).fetchone()
        return _now_dict(row) if row else None

    def last_lifted(self, kind: str, key: str) -> float:
        with self._db() as db:
            row = db.execute("SELECT MAX(lifted_at) FROM holds WHERE kind = ? AND key = ?",
                             (kind, str(key).casefold())).fetchone()
        return float(row[0] or 0)

    def hold(self, kind: str, key: str, rule: str, words: str, detail: str = "") -> Dict[str, Any]:
        """Hold something. Holding what is already held changes nothing (``new`` is False)."""
        if kind not in KINDS:
            raise ValueError(kind)
        with self._lock:
            found = self.active(kind, key)
            if found:
                return dict(found, new=False)
            hold_id = "H-" + secrets.token_hex(5)
            with self._db() as db:
                db.execute("INSERT INTO holds (id, at, kind, key, rule, words, detail) VALUES (?,?,?,?,?,?,?)",
                           (hold_id, self.clock(), kind, str(key).casefold(), rule, words[:400], detail[:400]))
            self.log(ACTED, ACTOR, str(key)[:128], f"hold={hold_id} kind={kind} rule={rule}")
            return dict(self.get(hold_id), new=True)

    def get(self, hold_id: str) -> Dict[str, Any]:
        with self._db() as db:
            row = db.execute("SELECT * FROM holds WHERE id = ?", (hold_id,)).fetchone()
        if row is None:
            raise KeyError(hold_id)
        return _now_dict(row)

    def lift(self, hold_id: str, by: str) -> Dict[str, Any]:
        """A person's one press. Lifting what was already lifted is not an error and changes nothing."""
        with self._lock:
            found = self.get(hold_id)
            if not found["active"]:
                return dict(found, new=False)
            with self._db() as db:
                db.execute("UPDATE holds SET lifted_at = ?, lifted_by = ? WHERE id = ?", (self.clock(), by, hold_id))
            self._last_message.pop(found["key"], None)
            self.log(UNDONE, by, found["key"][:128], f"hold={hold_id} kind={found['kind']} rule={found['rule']}")
            return dict(self.get(hold_id), new=True)

    def all(self, limit: int = MAX_LIST) -> List[Dict[str, Any]]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM holds ORDER BY (lifted_at IS NULL) DESC, at DESC LIMIT ?",
                              (limit,)).fetchall()
        return [_now_dict(r) for r in rows]

    # ---- connections the owner or a host signed in from ---------------------------------------------------------
    def trust(self, address: str, why: str) -> None:
        if address and address not in OWN_COMPUTER:
            with self._db() as db:
                db.execute("INSERT OR REPLACE INTO trusted VALUES (?,?,?)", (address, self.clock(), why[:80]))

    def trusted(self, address: str) -> bool:
        if str(address or "") in OWN_COMPUTER:
            return True
        with self._db() as db:
            return db.execute("SELECT 1 FROM trusted WHERE address = ?", (address,)).fetchone() is not None

    # ---- what the held things refuse ----------------------------------------------------------------------------
    def sign_in_refusal(self, address: str) -> str:
        if self.active(SIGN_IN, address):
            return ("Automatic security is holding sign-ins from this connection after many failed attempts. "
                    "Ask the host or the owner to lift it.")
        return ""

    def command_refusal(self, address: str, control: str, role: str) -> str:
        """Why a control command is refused. The owner is never held; staff accounts are not held by a lock."""
        if role == "owner":
            return ""
        if self.active(COMMANDS, address):
            return ("Automatic security is holding commands from this connection. Ask the host or the owner to "
                    "lift it.")
        if role not in ("admin", "mod") and self.active(CONTROL, control):
            return f"Automatic security has locked {control_words(control)}. Ask the host or the owner to unlock it."
        return ""

    def chat_refusal(self, user: str) -> str:
        """One message every SLOW_SECONDS for a slowed account ('' when this one may go)."""
        key = str(user).casefold()
        if not self.active(SLOW, key):
            return ""
        now = self.clock()
        last = self._last_message.get(key, 0.0)
        if now - last < SLOW_SECONDS:
            wait = int(SLOW_SECONDS - (now - last)) + 1
            return (f"Automatic security has slowed your messages to one every {SLOW_SECONDS} seconds. "
                    f"Try again in {wait} seconds.")
        self._last_message[key] = now
        return ""

    # ---- per room: what it may do when nobody is on duty --------------------------------------------------------
    def room_choice(self, room: str, place: str = "_place") -> str:
        with self._db() as db:
            row = db.execute("SELECT choice FROM room_rules WHERE room = ?", (room,)).fetchone()
            if row is None and room != place:
                row = db.execute("SELECT choice FROM room_rules WHERE room = ?", (place,)).fetchone()
        return row["choice"] if row else NOTICE

    def set_room_choice(self, room: str, choice: str, by: str) -> None:
        if choice not in ROOM_CHOICES:
            raise ValueError(choice)
        with self._db() as db:
            db.execute("INSERT OR REPLACE INTO room_rules VALUES (?,?,?,?)", (room, choice, by, self.clock()))
        self.log(ROOM_RULE_SET, by, room, f"room={room} choice={choice}")

    def room_choices(self) -> Dict[str, str]:
        with self._db() as db:
            return {r["room"]: r["choice"] for r in db.execute("SELECT room, choice FROM room_rules")}

    # ---- suggestions: the host decides --------------------------------------------------------------------------
    def suggest(self, anchor: int, target: str, why: str, level: Optional[int], text: str, step: str) -> Optional[Dict[str, Any]]:
        """Write one draft for an event in the log. The same event never gets a second draft (None)."""
        sid = "S-" + secrets.token_hex(5)
        try:
            with self._db() as db:
                db.execute("INSERT INTO suggestions (id, at, anchor, target, why, level, text, step) VALUES"
                           " (?,?,?,?,?,?,?,?)", (sid, self.clock(), int(anchor), target, why[:400], level, text, step))
        except sqlite3.IntegrityError:
            return None
        self.log(DRAFTED, ACTOR, target, f"suggestion={sid} level={level or 0} anchor={anchor}")
        return self.suggestion(sid)

    def suggestion(self, sid: str) -> Dict[str, Any]:
        with self._db() as db:
            row = db.execute("SELECT * FROM suggestions WHERE id = ?", (sid,)).fetchone()
        if row is None:
            raise KeyError(sid)
        return dict(row)

    def suggestions(self, open_only: bool = False, limit: int = MAX_LIST) -> List[Dict[str, Any]]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM suggestions" + (" WHERE status = 'open'" if open_only else "") +
                              " ORDER BY (status = 'open') DESC, at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def decide(self, sid: str, status: str, by: str) -> Dict[str, Any]:
        """Close a draft as sent or set aside. Only an open draft can be closed (False when it already was)."""
        with self._db() as db:
            changed = db.execute("UPDATE suggestions SET status = ?, decided_by = ?, decided_at = ? WHERE id = ?"
                                 " AND status = 'open'", (status, by, self.clock(), sid)).rowcount
        return dict(self.suggestion(sid), changed=bool(changed))


def control_words(control: str) -> str:
    return {"switcher": "the switcher", "stage": "the stage", "audio": "the audio devices",
            "mic": "the microphone settings", "boxer": "the camera framing", "vision": "the cameras and broadcast",
            "choreo": "the choreography", "performance": "the performance settings"}.get(control, "a control")


__all__ = ["SecurityHolds", "suspicious_file", "control_words", "ACTOR", "ACTED", "UNDONE", "DRAFTED",
           "WARNING_SENT", "SUGGESTION_SET_ASIDE", "KINDS", "SIGN_IN", "COMMANDS", "CONTROL", "QUARANTINE", "SLOW",
           "NOTICE", "WARNINGS", "ROOM_CHOICES", "ROOM_CHOICE_WORDS", "SLOW_SECONDS", "OWN_COMPUTER"]
