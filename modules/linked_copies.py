"""Linked copies: several owners' PubCast copies, one security person with authority in each, one press to boot.

The user, 2026-12-04: "multiple owners are hosting multiple sessions, and one person is given authority in all of them
and hopping between them, managing the situation because it's all collectively for the same cause." And: "if one owner
is hosting 3 different sessions, then they need to give that same person security authority in each session".
CRICKET_PLAN item 8: "Across linked copies: several owners, one security person, everyone warned, one press to boot."

How a link is made. The owner of one copy makes a link code and gives it to the other owner privately. The other owner
pastes it into their own copy, which calls the first copy back. A code works once. Either owner can end the link at any
time, and the other copy is told. After that, each copy only listens to calls signed with the link's own secret, sent
within five minutes, and never the same call twice.

What a link lets through: one thing only, a boot. Each copy decides for itself whether to carry it out. The person who
pressed must hold the power to boot on that copy too, given by that copy's owner, under the same account name; the owner
of a copy can't be booted from another copy; a position holder can't boot a moderator or another position holder. Each
copy says on its own host line who was booted and by whom, and its own host lets them back in.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional
from urllib.parse import urlparse

PREFIX = "PUBCAST-LINK:"
OFFERED, LINKED, ENDED = "offered", "linked", "ended"
MAX_SKEW = 300                       # seconds a signed call may be old or early
NONCE_KEEP = 2 * MAX_SKEW
MAX_LINKS = 20
HEADERS = ("x-pubcast-link", "x-pubcast-time", "x-pubcast-nonce", "x-pubcast-sign")


class LinkError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def clean_address(address: str) -> str:
    """http(s)://host[:port], nothing after it. A copy's address is where the other copy reaches it."""
    text = str(address or "").strip().rstrip("/")
    parsed = urlparse(text)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password \
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise LinkError(400, "The address must look like https://studio.example.com or http://192.168.1.20:8000.")
    return f"{parsed.scheme}://{parsed.netloc}"


def clean_name(name: str, what: str = "the other copy") -> str:
    text = " ".join(str(name or "").split())[:60]
    if not text:
        raise LinkError(400, f"Give {what} a name, so you know which copy it is.")
    return text


def make_code(address: str, link_id: str, secret: str) -> str:
    raw = json.dumps({"a": address, "i": link_id, "s": secret}, separators=(",", ":")).encode()
    return PREFIX + base64.urlsafe_b64encode(raw).decode().rstrip("=")


def read_code(code: str) -> Dict[str, str]:
    text = "".join(str(code or "").split())
    if not text.startswith(PREFIX):
        raise LinkError(400, "That isn't a link code. It starts with PUBCAST-LINK:")
    body = text[len(PREFIX):]
    try:
        raw = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        out = {"address": clean_address(raw["a"]), "id": str(raw["i"]), "secret": str(raw["s"])}
    except LinkError:
        raise
    except Exception:
        raise LinkError(400, "That link code is damaged. Ask the other owner to copy it again.") from None
    if not out["id"].startswith("L-") or len(out["secret"]) < 32:
        raise LinkError(400, "That link code is damaged. Ask the other owner to copy it again.")
    return out


def sign(secret: str, method: str, path: str, when: str, nonce: str, body: bytes) -> str:
    message = "\n".join((method.upper(), path, when, nonce)).encode() + b"\n" + body
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


Send = Callable[[str, str, Dict[str, str], bytes], Awaitable[Any]]   # (method, url, headers, body) -> (status, json)


class LinkedCopies:
    def __init__(self, db_path: Path, send: Send, log: Callable[[str, str, Optional[str], str], Any],
                 clock: Callable[[], float] = time.time):
        self.db_path, self.send, self.log, self.clock = Path(db_path), send, log, clock
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS links (id TEXT PRIMARY KEY, name TEXT, address TEXT, secret TEXT,"
                       " state TEXT, side TEXT, made_at REAL, made_by TEXT, linked_at REAL, ended_at REAL,"
                       " ended_by TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS nonces (nonce TEXT PRIMARY KEY, at REAL)")

    def _db(self):
        db = sqlite3.connect(str(self.db_path), timeout=10)
        db.row_factory = sqlite3.Row
        return _Tx(db)

    @staticmethod
    def _public(row: sqlite3.Row) -> Dict[str, Any]:
        return {"id": row["id"], "name": row["name"], "address": row["address"], "state": row["state"],
                "side": row["side"], "made_at": row["made_at"], "linked_at": row["linked_at"],
                "ended_at": row["ended_at"]}

    def all(self) -> List[Dict[str, Any]]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM links WHERE state != ? ORDER BY made_at", (ENDED,)).fetchall()
        return [self._public(r) for r in rows]

    def linked(self) -> List[sqlite3.Row]:
        with self._db() as db:
            return db.execute("SELECT * FROM links WHERE state = ? ORDER BY made_at", (LINKED,)).fetchall()

    def _row(self, link_id: str) -> Optional[sqlite3.Row]:
        with self._db() as db:
            return db.execute("SELECT * FROM links WHERE id = ?", (str(link_id),)).fetchone()

    def _count(self) -> int:
        with self._db() as db:
            return db.execute("SELECT COUNT(*) FROM links WHERE state != ?", (ENDED,)).fetchone()[0]

    # ---- making and ending a link ------------------------------------------------------------------------------
    def offer(self, name: str, my_address: str, by: str) -> Dict[str, Any]:
        """A link code for the other owner. The other copy's address is learned when they use it."""
        name, my_address = clean_name(name), clean_address(my_address)
        if self._count() >= MAX_LINKS:
            raise LinkError(409, f"This copy already has {MAX_LINKS} links. End one first.")
        link_id, secret = "L-" + secrets.token_hex(8), secrets.token_urlsafe(32)
        with self._db() as db:
            db.execute("INSERT INTO links (id, name, address, secret, state, side, made_at, made_by) VALUES"
                       " (?,?,?,?,?,?,?,?)", (link_id, name, "", secret, OFFERED, "made", self.clock(), by))
        self.log("LINK_OFFERED", by, link_id, f"name={name}")
        return {"code": make_code(my_address, link_id, secret), "link": self._public(self._row(link_id))}

    async def join(self, code: str, name: str, my_address: str, by: str) -> Dict[str, Any]:
        """Use the other owner's code: call their copy back, and keep the link only if it says yes."""
        got, name, my_address = read_code(code), clean_name(name), clean_address(my_address)
        if self._row(got["id"]) is not None:
            raise LinkError(409, "This copy already used that code, or made it.")
        if got["address"] == my_address:
            raise LinkError(400, "That code was made on this copy. Paste it into the other copy.")
        if self._count() >= MAX_LINKS:
            raise LinkError(409, f"This copy already has {MAX_LINKS} links. End one first.")
        status, answer = await self._call(got["address"], got["id"], got["secret"], "/api/linked-copies/remote/hello",
                                          {"address": my_address})
        if status != 200:
            raise LinkError(502, "The other copy said no: " + _detail(answer, status))
        now = self.clock()
        with self._db() as db:
            db.execute("INSERT INTO links (id, name, address, secret, state, side, made_at, made_by, linked_at) VALUES"
                       " (?,?,?,?,?,?,?,?,?)", (got["id"], name, got["address"], got["secret"], LINKED, "joined", now,
                                                by, now))
        self.log("LINK_MADE", by, got["id"], f"name={name} address={got['address']}")
        return {"link": self._public(self._row(got["id"]))}

    def hello(self, link_id: str, address: str) -> sqlite3.Row:
        """The other copy used our code (the call is already checked against the code's secret)."""
        address = clean_address(address)
        with self._lock, self._db() as db:
            row = db.execute("SELECT * FROM links WHERE id = ?", (link_id,)).fetchone()
            if row is None or row["state"] != OFFERED:
                raise LinkError(409, "That link code was already used.")
            db.execute("UPDATE links SET address = ?, state = ?, linked_at = ? WHERE id = ?",
                       (address, LINKED, self.clock(), link_id))
        self.log("LINK_MADE", "linked_copy", link_id, f"name={row['name']} address={address}")
        return self._row(link_id)

    async def end(self, link_id: str, by: str) -> Dict[str, Any]:
        row = self._row(link_id)
        if row is None or row["state"] == ENDED:
            raise LinkError(404, "There is no such link.")
        self._mark_ended(link_id, by)
        told = True
        if row["state"] == LINKED:
            try:
                status, _ = await self._call(row["address"], row["id"], row["secret"], "/api/linked-copies/remote/end", {})
                told = status == 200
            except Exception:
                told = False
        return {"ok": True, "told": told}

    def ended_by_other(self, link_id: str) -> sqlite3.Row:
        row = self._row(link_id)
        self._mark_ended(link_id, "linked_copy")
        return row

    def _mark_ended(self, link_id: str, by: str) -> None:
        with self._db() as db:
            db.execute("UPDATE links SET state = ?, ended_at = ?, ended_by = ?, secret = '' WHERE id = ?",
                       (ENDED, self.clock(), by, link_id))
        self.log("LINK_ENDED", by, link_id, "")

    # ---- signed calls between copies ---------------------------------------------------------------------------
    async def _call(self, address: str, link_id: str, secret: str, path: str, payload: Dict[str, Any]):
        body = json.dumps(payload, separators=(",", ":")).encode()
        when, nonce = str(int(self.clock())), secrets.token_hex(12)
        headers = {"Content-Type": "application/json", "X-Pubcast-Link": link_id, "X-Pubcast-Time": when,
                   "X-Pubcast-Nonce": nonce, "X-Pubcast-Sign": sign(secret, "POST", path, when, nonce, body)}
        return await self.send("POST", address + path, headers, body)

    def check(self, headers: Dict[str, str], method: str, path: str, body: bytes, states=(LINKED,)) -> sqlite3.Row:
        """The link a signed call came on, or LinkError. A wrong signature, an old call or a repeat is refused."""
        link_id, when, nonce, given = (str(headers.get(h) or "") for h in HEADERS)
        row = self._row(link_id) if link_id else None
        if row is None or row["state"] not in states or not row["secret"]:
            raise LinkError(403, "This copy isn't linked to that one.")
        try:
            skew = abs(self.clock() - int(when))
        except ValueError:
            raise LinkError(403, "The call wasn't signed properly.") from None
        if skew > MAX_SKEW or not (8 <= len(nonce) <= 64):
            raise LinkError(403, "The call is too old, or the two copies' clocks are far apart.")
        if not hmac.compare_digest(sign(row["secret"], method, path, when, nonce, body), given):
            self.log("LINK_CALL_REFUSED", "linked_copy", link_id, "reason=signature")
            raise LinkError(403, "The call wasn't signed properly.")
        with self._lock, self._db() as db:
            db.execute("DELETE FROM nonces WHERE at < ?", (self.clock() - NONCE_KEEP,))
            try:
                db.execute("INSERT INTO nonces VALUES (?, ?)", (link_id + ":" + nonce, self.clock()))
            except sqlite3.IntegrityError:
                raise LinkError(403, "That call was already received.") from None
        return row

    # ---- one press to boot ---------------------------------------------------------------------------------------
    async def boot_everywhere(self, by: str, target: str, reason: str) -> List[Dict[str, str]]:
        """Ask every linked copy to boot `target` for `by`. Each answers for itself. They are asked together, so one
        copy that is slow or gone does not hold up the others; the answers keep the copies' order."""
        async def ask(row: sqlite3.Row) -> Dict[str, str]:
            try:
                status, answer = await self._call(row["address"], row["id"], row["secret"],
                                                  "/api/linked-copies/remote/boot",
                                                  {"by": by, "target": target, "reason": reason})
                result = "booted" if status == 200 else "refused: " + _detail(answer, status)
            except Exception:
                result = "did not answer"
            return {"id": row["id"], "name": row["name"], "result": result}

        return list(await asyncio.gather(*(ask(row) for row in self.linked())))


def _detail(answer: Any, status: int) -> str:
    if isinstance(answer, dict) and isinstance(answer.get("detail"), str):
        return answer["detail"][:200]
    return f"it answered {status}"


class _Tx:
    """A connection that commits on success and always closes."""

    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def __enter__(self) -> sqlite3.Connection:
        return self.db

    def __exit__(self, kind, value, tb) -> None:
        with closing(self.db):
            if kind is None:
                self.db.commit()
