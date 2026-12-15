"""Who is not heard, and by whom.

Josie, 2026-12-04, 18:24: "any user, any guest can mute any individual that they want, only to them though, not to the
whole room. Only the host, moderator, or security can mute someone. And obviously, it goes without saying, the owner
can mute somebody for the whole room, making them unable to speak at all. And then also ban them from chat."

Three separate things, kept apart on purpose:

* A personal mute is one person's own choice. It hides what someone says from that person alone, nobody else is told,
  and it needs no position. It is kept in the database, so it survives a restart.
* A mute by staff (and by the owner) is the governance engine's: the person's chat is refused and their microphone is
  not passed on. It is not kept across a restart, as before. Only the owner undoes the owner's.
* A chat ban takes someone out of text chat for good, until someone with the right lifts it. Their microphone is
  not touched. It is kept across a restart. Nothing but the owner has it unless the owner gives it by name.

Names are compared without regard to capital letters, the way the rest of the host compares them.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

MAX_PERSONAL_MUTES = 200          # one person's list; more is a mistake or an attack, not a preference
REASON_LIMIT = 300


class SpeechError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def _key(user: Any) -> str:
    if not isinstance(user, str) or not user.strip() or len(user) > 128:
        raise SpeechError(400, "Who? A person's name is needed.")
    return user.strip().casefold()


class SpeechLimits:
    def __init__(self, db_path: Path, audit: Callable[[str, str, Optional[str], str], None],
                 clock: Callable[[], float] = time.time) -> None:
        """`audit(action, actor, target, details)` writes to the security log."""
        self.path, self.audit, self.clock = Path(db_path), audit, clock
        # The user, 2026-12-13: "You can't mute the host." main.py sets this to say who the host is right now.
        self.is_host: Callable[[str], bool] = lambda user: False
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS personal_mutes (
                    listener TEXT NOT NULL, author TEXT NOT NULL, author_shown TEXT NOT NULL, at REAL NOT NULL,
                    PRIMARY KEY (listener, author));
                CREATE TABLE IF NOT EXISTS chat_bans (
                    user_key TEXT PRIMARY KEY, user TEXT NOT NULL, by TEXT NOT NULL, reason TEXT NOT NULL, at REAL NOT NULL);
            """)

    def _db(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10.0)
        db.row_factory = sqlite3.Row
        return db

    # ── one person's own mutes ────────────────────────────────────────────────────────────────────────────────────
    def personal_mute(self, listener: str, author: str, shown: str = "") -> None:
        l, a = _key(listener), _key(author)
        if l == a:
            raise SpeechError(400, "You can't mute yourself.")
        if self._host(author):
            raise SpeechError(403, "You can't mute the host.")
        with self._lock, self._db() as db:
            if db.execute("SELECT 1 FROM personal_mutes WHERE listener=? AND author=?", (l, a)).fetchone():
                return
            if db.execute("SELECT COUNT(*) FROM personal_mutes WHERE listener=?", (l,)).fetchone()[0] >= MAX_PERSONAL_MUTES:
                raise SpeechError(409, "That's as many people as one list holds. Unmute someone first.")
            db.execute("INSERT INTO personal_mutes VALUES (?,?,?,?)", (l, a, (shown or author).strip()[:80], self.clock()))

    def _host(self, user: Any) -> bool:
        try:
            return isinstance(user, str) and bool(user.strip()) and bool(self.is_host(user.strip()))
        except Exception:                            # if it can't be told, nobody is spared a mute they chose
            return False

    def personal_unmute(self, listener: str, author: str) -> bool:
        with self._lock, self._db() as db:
            return db.execute("DELETE FROM personal_mutes WHERE listener=? AND author=?",
                              (_key(listener), _key(author))).rowcount > 0

    def personal_list(self, listener: str) -> List[Dict[str, Any]]:
        with self._lock, self._db() as db:
            rows = db.execute("SELECT author, author_shown, at FROM personal_mutes WHERE listener=? ORDER BY at",
                              (_key(listener),)).fetchall()
        return [{"user": r["author"], "name": r["author_shown"], "at": r["at"]} for r in rows]

    def hides(self, listener: Any, author: Any) -> bool:
        """True when `listener` has muted `author`. Never raises: a line that can't be judged is shown."""
        if not isinstance(listener, str) or not isinstance(author, str) or not listener or not author:
            return False
        if self._host(author):                       # a mute made before they became host does not silence them
            return False
        with self._lock, self._db() as db:
            return db.execute("SELECT 1 FROM personal_mutes WHERE listener=? AND author=?",
                              (listener.strip().casefold(), author.strip().casefold())).fetchone() is not None

    # ── the chat ban ──────────────────────────────────────────────────────────────────────────────────────────────
    def chat_ban(self, target: str, by: str, reason: str = "") -> None:
        k = _key(target)
        if k == _key(by):
            raise SpeechError(400, "You can't ban yourself from chat.")
        reason = " ".join((reason or "").split())[:REASON_LIMIT]
        with self._lock, self._db() as db:
            if db.execute("SELECT 1 FROM chat_bans WHERE user_key=?", (k,)).fetchone():
                raise SpeechError(409, "They're already banned from chat.")
            db.execute("INSERT INTO chat_bans VALUES (?,?,?,?,?)", (k, target.strip(), by, reason, self.clock()))
        self.audit("CHAT_BAN", by, target, f"reason={reason}" if reason else "")

    def chat_unban(self, target: str, by: str) -> bool:
        with self._lock, self._db() as db:
            gone = db.execute("DELETE FROM chat_bans WHERE user_key=?", (_key(target),)).rowcount > 0
        if gone:
            self.audit("CHAT_UNBAN", by, target, "")
        return gone

    def chat_banned(self, user: Any) -> bool:
        if not isinstance(user, str) or not user:
            return False
        with self._lock, self._db() as db:
            return db.execute("SELECT 1 FROM chat_bans WHERE user_key=?", (user.strip().casefold(),)).fetchone() is not None

    def chat_bans(self) -> List[Dict[str, Any]]:
        with self._lock, self._db() as db:
            rows = db.execute("SELECT user, by, reason, at FROM chat_bans ORDER BY at").fetchall()
        return [dict(r) for r in rows]

    def ban_decided_by(self, user: str) -> Optional[str]:
        with self._lock, self._db() as db:
            row = db.execute("SELECT by FROM chat_bans WHERE user_key=?", (_key(user),)).fetchone()
        return row["by"] if row else None
