"""Every person in a session is issued their own Cricket.

The user, 2026-12-13: "Individual. That multiple cookies can be issued to all guests and users in session, and the
conversation between them and the person you're helping are private." (Speech-to-text; "cookies" is Crickets.)
The user, 2026-12-04: "Jeremy is the brain, but the Crickets, they're going to be, you know, they're going to be the nerve
endings and the muscle."

What this file keeps:

* **The Cricket itself, as a cartridge** (blueprint 9.7, "Every mind is a cartridge in the vessel (identity, voice,
  appearance, skills)"). One per person, in the portable PubPartner format (``pubpartner/cartridge.py``), under
  ``data/crickets/<id>/``: ``character.yaml`` (who it is and its limits), ``voice_profile.yaml``, ``appearance.yaml``,
  ``cricket.yaml`` (the lines it says and its skills) and an empty ``memories.jsonl``. It is loaded back with
  ``load_cartridge`` before it is used, so a broken one is refused, never half-used. It remembers nothing: how long a
  Cricket keeps anything is the user's decision (Cricket plan item 11), so nothing is written to its memory.
* **The issue, per session.** A person gets a :class:`~modules.cricket_network.Binding` for the session they are in:
  the newest open session that covers their room, or, when none does, the standing everyday one ("Most of the time,
  there will be no host... it's all to the owner", the user, 2026-12-04). Closing a session retires its Crickets at once;
  the next time the person opens their Cricket it is issued for wherever they are now.

The binding is what ``cricket_network.CricketNetwork`` checks on every consultation, so a Cricket from a closed
session, or one that belongs to someone else, answers nothing.

A personal Cricket may open menus and show controls; it does not change settings or run equipment (Sept 22, kept in
the Cricket plan, section 5). It has no path to E-Pete. Those limits are written into its cartridge and kept by the
program, not by the cartridge: rules come from the building, never from the characters (blueprint, law 17).

Built by Claude Opus 5.5, 2026-12-13.
"""
from __future__ import annotations

import contextlib
import hashlib
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

import yaml

from pubpartner.cartridge import CartridgeValidationError, init_cartridge, load_cartridge

from .cricket_manual import CLOSER, OPENERS, OPENERS_FOR_A_MESSAGE
from .cricket_network import Application, Binding

STANDING = "everyday"                 # the session everyone is in when no session covers their room
STANDING_NAME = "Everyday"
LIFETIME = 24 * 3600.0                # a binding is re-checked against the session long before this; it is a backstop

SKILLS = ("answer from the manual", "show me", "take me there", "talk", "raise to Jeremy Cricket")
LIMITS = ("opens menus and shows controls; never changes a setting or runs equipment",
          "never reaches E-Pete",
          "keeps the conversation between itself and its person")

# [C] Claude's lines in the TA voice, 2026-12-13, for the basic conversation. The user may rewrite any of them.
# The user, 2026-12-08: "I want the crickets to feel like the college TA, you know, who's a couple years ahead of you in
# school, but you're still peers, but, you know, knows the layout a lot better than you. But doesn't show it off, just
# is happy to point out the right direction."
GREETING = "Hey, I'm {name}. Ask me how to do anything in here and I'll point you the right way."
SMALL_TALK = {
    "hello": ("Hey! What are you trying to do? I'll point you to it.",
              "Hi there. Need a hand finding something?"),
    "thanks": ("Anytime.", "Glad that helped.", "No problem at all."),
    "who": ("I'm {name}, your own Cricket. I know the layout and the manual, and what you tell me stays between us "
            "and the people who answer requests. Ask me how to do something, or press Help me and I'll find a person.",),
    "can": ("I can look things up in the manual, light up the button you need, and take you to the right page or "
            "room. If it's something I can't sort out, I pass it to Jeremy Cricket and someone gets back to you.",),
    "there": ("Right here.", "Still here. What do you need?"),
    "bye": ("See you around.", "Catch you later."),
}
_SMALL = (
    ("hello", re.compile(r"^\s*(?:hi|hey|hello|hiya|yo|good (?:morning|afternoon|evening)|howdy)\b[\s!.,]*(?:there|cricket)?[\s!.]*$", re.I)),
    ("thanks", re.compile(r"^\s*(?:thanks?|thank you|thx|ty|cheers|got it|perfect|great|awesome|ok(?:ay)?,? thanks?)\b[\s!.]*(?:so much|a lot|cricket)?[\s!.]*$", re.I)),
    ("who", re.compile(r"^\s*(?:who|what) are you\??\s*$|^\s*what(?:'s| is) your name\??\s*$", re.I)),
    ("can", re.compile(r"^\s*what can you do\??\s*$|^\s*(?:how can|can) you help(?: me)?\??\s*$", re.I)),
    ("there", re.compile(r"^\s*(?:are you there|you there|anyone there|hello\?)\??\s*$", re.I)),
    ("bye", re.compile(r"^\s*(?:bye|goodbye|see you|see ya|later|good night|night)\b[\s!.]*$", re.I)),
)


def small_talk(words: str, name: str, seed: str = "") -> Optional[str]:
    """The Cricket's own reply to a greeting, a thanks or "who are you", or None for anything else (which goes to
    the manual, then to a person, as before). Short words only: a question with any substance is never small talk."""
    text = str(words or "").replace("’", "'")
    if len(text) > 60:
        return None
    for kind, pattern in _SMALL:
        if pattern.match(text):
            lines = SMALL_TALK[kind]
            return lines[sum(map(ord, seed or text)) % len(lines)].format(name=name)
    return None


def cricket_id_for(person: str) -> str:
    """A folder name for a person's Cricket that says nothing about who they are."""
    return "c" + hashlib.sha256(str(person).casefold().encode("utf-8")).hexdigest()[:20]


class CricketRoster:
    def __init__(self, data_dir: Path, clock: Callable[[], float] = time.time,
                 monotonic: Callable[[], float] = time.monotonic):
        self.root = Path(data_dir)
        self.cartridges = self.root / "cartridges"
        self.db_path = self.root / "roster.db"
        self.clock, self.monotonic = clock, monotonic
        self._lock = threading.Lock()
        self._bindings: Dict[str, Binding] = {}
        # cricket id -> (the cartridge's .yaml files as (name, mtime, size), what was read from them). The panel asks
        # every few seconds; the cartridge is proven again only when one of its files changes.
        self._proven: Dict[str, Tuple[Tuple[Tuple[str, int, int], ...], Dict[str, Any]]] = {}
        # session id -> still open? The host sets it; a Cricket from a closed session is retired when next looked at.
        self.is_open: Callable[[str], bool] = lambda session_id: True   # made once per issue, so the network sees the same one each time
        self.root.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS issued (
                binding_id TEXT PRIMARY KEY, person TEXT NOT NULL, cricket_id TEXT NOT NULL, name TEXT NOT NULL,
                session_id TEXT NOT NULL, session_name TEXT NOT NULL, issued REAL NOT NULL, retired REAL)""")
            db.execute("CREATE INDEX IF NOT EXISTS issued_person ON issued(person, retired)")
            db.execute("CREATE INDEX IF NOT EXISTS issued_live_session ON issued(session_id) WHERE retired IS NULL")

    @contextlib.contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.db_path, timeout=10.0)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    # ---- the cartridge ----------------------------------------------------------------------------------------
    def _cartridge(self, person: str, name: str) -> Dict[str, Any]:
        cid = cricket_id_for(person)
        folder = self.cartridges / cid
        with self._lock:
            if not (folder / "cricket.yaml").exists():
                if folder.exists() and any(folder.iterdir()):
                    # a half-written Cricket from a crash: set aside, never deleted (the user: don't delete anything)
                    folder.rename(folder.with_name(f"{cid}.unfinished-{int(self.clock())}"))
                init_cartridge(folder, name, f"{name}: the personal Cricket of one person in PubCast.",
                               "friendly, plain, a peer who knows the layout", "everyday words, no jargon")
                character = yaml.safe_load((folder / "character.yaml").read_text(encoding="utf-8"))
                character.update({"kind": "cricket", "values": ["point the right way", "keep it private"],
                                  "boundaries": list(LIMITS), "tendencies": ["answers from the manual first"]})
                (folder / "character.yaml").write_text(yaml.safe_dump(character, sort_keys=False), encoding="utf-8")
                (folder / "appearance.yaml").write_text(yaml.safe_dump(
                    {"description": "a small cricket", "details": []}, sort_keys=False), encoding="utf-8")
                (folder / "cricket.yaml").write_text(yaml.safe_dump({
                    "application": Application.CONSCIENCE.value, "skills": list(SKILLS),
                    "greeting": GREETING, "openers": list(OPENERS), "openers_for_a_message": list(OPENERS_FOR_A_MESSAGE),
                    "closer": CLOSER, "memory": "none kept: retention is the owner's decision"},
                    sort_keys=False, allow_unicode=True), encoding="utf-8")
        stamp = self._stamp(folder)
        kept = self._proven.get(cid)
        if kept is not None and kept[0] == stamp:
            return dict(kept[1], skills=list(kept[1]["skills"]), voice=dict(kept[1]["voice"]))
        self._proven.pop(cid, None)
        loaded = load_cartridge(folder)            # proves it before it is used; raises on a broken cartridge
        try:
            extra = yaml.safe_load((folder / "cricket.yaml").read_text(encoding="utf-8")) or {}
            if not isinstance(extra, dict):
                raise CartridgeValidationError("cricket.yaml must be a mapping")
            made = {"cricket_id": cid, "name": loaded.name, "skills": list(extra.get("skills") or SKILLS),
                    "greeting": str(extra.get("greeting") or GREETING).format(name=loaded.name),
                    "voice": {"openers": tuple(extra.get("openers") or OPENERS),
                              "openers_for_a_message": tuple(extra.get("openers_for_a_message") or OPENERS_FOR_A_MESSAGE),
                              "closer": str(extra.get("closer") or CLOSER)}}
        finally:
            loaded.close()
        with self._lock:
            self._proven[cid] = (stamp, made)
        return dict(made, skills=list(made["skills"]), voice=dict(made["voice"]))

    @staticmethod
    def _stamp(folder: Path) -> Tuple[Tuple[str, int, int], ...]:
        out = []
        for path in sorted(folder.glob("*.yaml")):
            try:
                st = path.stat()
            except OSError:
                continue
            out.append((path.name, st.st_mtime_ns, st.st_size))
        return tuple(out)

    # ---- issuing --------------------------------------------------------------------------------------------
    def issue(self, person: str, name: str, session_id: str = STANDING, session_name: str = STANDING_NAME) -> Dict[str, Any]:
        """The person's Cricket for this session: the one already issued, or a new one. Issuing for a new session
        retires the Cricket they had for another one (one Cricket per person per session)."""
        person = str(person)
        session_id, session_name = str(session_id or STANDING), str(session_name or STANDING_NAME)
        cart = self._cartridge(person, name)
        with self._lock, self._db() as db:
            # Session selection can predate a slow cartridge load. Recheck while
            # holding the roster write reservation, before retiring anything.
            db.execute("BEGIN IMMEDIATE")
            if session_id != STANDING and not self.is_open(session_id):
                raise ValueError("Cricket session has ended")
            row = db.execute("SELECT * FROM issued WHERE person = ? COLLATE NOCASE AND session_id = ? AND retired IS NULL",
                             (person, session_id)).fetchone()
            if row is None:
                now = self.clock()
                db.execute("UPDATE issued SET retired = ? WHERE person = ? COLLATE NOCASE AND retired IS NULL", (now, person))
                binding_id = "K-" + secrets.token_hex(8)
                db.execute("INSERT INTO issued VALUES (?,?,?,?,?,?,?,NULL)",
                           (binding_id, person, cart["cricket_id"], cart["name"], session_id, session_name, now))
                row = db.execute("SELECT * FROM issued WHERE binding_id = ?", (binding_id,)).fetchone()
                new = True
            else:
                new = False
        return {**cart, "binding_id": row["binding_id"], "session_id": row["session_id"],
                "session_name": row["session_name"], "issued": row["issued"], "new": new}

    def retire_session(self, session_id: str) -> int:
        with self._lock:
            with self._db() as db:
                db.execute("PRAGMA busy_timeout = 100")
                count = db.execute("UPDATE issued SET retired = ? WHERE session_id = ? AND retired IS NULL",
                                   (self.clock(), str(session_id))).rowcount
            for key, binding in list(self._bindings.items()):
                if binding.session_id == session_id:
                    self._bindings.pop(key, None)
            return count

    def has_live_issues(self, session_id: str) -> bool:
        with self._db() as db:
            db.execute("PRAGMA busy_timeout = 100")
            return db.execute("SELECT 1 FROM issued WHERE session_id=? AND retired IS NULL LIMIT 1",
                              (session_id,)).fetchone() is not None

    def issued_sessions(self):
        with self._db() as db:
            db.execute("PRAGMA busy_timeout = 100")
            return [r[0] for r in db.execute(
                "SELECT DISTINCT session_id FROM issued WHERE retired IS NULL AND session_id<>?", (STANDING,))]

    def binding(self, person: str, binding_id: str) -> Optional[Binding]:
        """The live binding, only for the person it was issued to. The resolver for CricketNetwork."""
        with self._db() as db:
            row = db.execute("SELECT * FROM issued WHERE binding_id = ? AND retired IS NULL", (str(binding_id),)).fetchone()
        if row is not None and row["session_id"] != STANDING and not self.is_open(row["session_id"]):
            self.retire_session(row["session_id"])
            row = None
        if row is None or row["person"].casefold() != str(person).casefold():
            with self._lock:
                self._bindings.pop(str(binding_id), None)
            return None
        with self._lock:
            if row["session_id"] != STANDING and not self.is_open(row["session_id"]):
                return None
            made = self._bindings.get(row["binding_id"])
            if made is None or made.expires_at <= self.monotonic():
                made = self._bindings[row["binding_id"]] = Binding(
                    binding_id=row["binding_id"], principal_id=row["person"], cricket_id=row["cricket_id"],
                    session_id=row["session_id"], application=Application.CONSCIENCE, assignment_id="personal",
                    revision=f"{row['session_id']}:{row['issued']}", expires_at=self.monotonic() + LIFETIME)
        return made

    def current(self, person: str) -> Optional[Dict[str, Any]]:
        with self._db() as db:
            row = db.execute("SELECT * FROM issued WHERE person = ? COLLATE NOCASE AND retired IS NULL "
                             "ORDER BY issued DESC LIMIT 1",
                             (str(person),)).fetchone()
        return dict(row) if row else None

    def issued(self, session_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Crickets issued now (staff view): person, Cricket name and session. Never the conversations."""
        query, args = "SELECT person, name, session_id, session_name, issued FROM issued WHERE retired IS NULL", ()
        if session_id:
            query, args = query + " AND session_id = ?", (str(session_id),)
        with self._db() as db:
            return [dict(r) for r in db.execute(query + " ORDER BY issued", args)]
