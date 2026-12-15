"""File and folder names for PubPartner's per-person memory files, and the one-time move from the old names.

The problem (debugging pass 2026-11-27, item C)
-----------------------------------------------
Every store turned an id into a name by replacing anything unusual with ``_``, cutting it at 120 characters,
and (for sessions and receipts) gluing the user and the session together with ``_``. Different people could
therefore land in the same file:

* user ``a_b`` + session ``c`` and user ``a`` + session ``b_c`` both became ``a_b_c`` (reproduced: they shared
  receipts and a turn log);
* ``a/b``, ``a b`` and ``a_b`` all became ``a_b``;
* two ids that differ only after character 120 became one;
* on Windows, ``Josie`` and ``josie`` are the same file name.

Josie's decision on 2026-11-30: fix it, with a migration.

The fix
-------
:func:`id_stem` gives every id its own name, and no two ids ever share one:

* An id that is already a safe, lowercase name (``u_3f9c...``, ``pubpartner_live``, ``alex``) is used exactly as
  it is. That covers the ids PubCast actually makes (``userdb.new_user_id`` gives ``u_`` and 20 hex digits), so
  most existing folders keep their names and are never touched.
* Any other id becomes a short readable part, a ``~`` and 20 hex digits of the SHA-256 of the exact id
  (``Josie Test`` -> ``josie-test~1b4e...``). A plain name never contains ``~``, so the two kinds can never meet,
  and two different ids would need a SHA-256 collision on 80 bits to share a name.
* Windows device names (``con``, ``nul``, ``com1``...) and anything with capitals take the second form, so the
  names are also distinct on a disk that ignores case.

Sessions and receipts no longer glue two ids into one name: they live in a folder per user
(``sessions/<user>/<session>.json``, ``sessions/<user>/<session>_turns.jsonl``, ``receipts/<user>/<session>.jsonl``),
the same way the verbatim vault and the relationship ledger already did.

The move (:func:`migrate_legacy_names`)
---------------------------------------
Runs when PubPartner starts, before the first turn, while the data-folder lock is held. A file or folder under an
old name is moved to its new name only when its own contents prove whose it is:

* every readable row or record in it names the same user and session (or user and friend), and
* the old name is exactly what the old code made from those ids, and
* nothing already exists at the new name.

A turn log has no user or session field of its own, so it is proven through the verbatim vault: every turn must
point at a saved message whose record names this user and session. A session's state file and its turn log move
together or not at all.

Anything that fails a check is left exactly where it is, nothing is deleted or rewritten, and the reason is
written to ``pubpartner/name_migrations.jsonl`` and returned (the memory map shows it). In practice that means a
file two people really did share: splitting it would break its hash chain, so it waits for a person to decide.
A move is a rename on the same disk, so it is all-or-nothing and costs no extra space.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from .pubpartner_durable import append_row, chain_rows

logger = logging.getLogger(__name__)

_PLAIN = re.compile(r"[a-z0-9](?:[a-z0-9._-]{0,62}[a-z0-9])?")
_WINDOWS_DEVICES = {"con", "prn", "aux", "nul",
                    *(f"com{n}" for n in range(10)), *(f"lpt{n}" for n in range(10))}
HASH_HEX = 20
MIGRATION_LOG = "name_migrations.jsonl"


def id_stem(value: Any, fallback: str = "anon") -> str:
    """The file or folder name for one id. Distinct ids always get distinct names, on any disk."""
    text = str(value or fallback)
    if _PLAIN.fullmatch(text) and text.split(".", 1)[0] not in _WINDOWS_DEVICES:
        return text
    readable = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:24].strip("-") or "id"
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:HASH_HEX]
    return f"{readable}~{digest}"


# ---------------------------------------------------------------- the old names, kept only to find old files

def legacy_slug(value: Any, fallback: str = "anon") -> str:
    """The name the old code gave an id in sessions, the verbatim vault, the relationship ledger and guidance."""
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value or fallback)).strip("._-")
    return (cleaned or fallback)[:120]


def legacy_receipt_slug(value: Any) -> str:
    """The name the old receipt store gave an id (it kept non-ASCII letters and did not trim)."""
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in str(value or "anon"))[:120]


# ---------------------------------------------------------------- migration

class _Report:
    def __init__(self, log_path: Path):
        self.log_path = log_path
        self.moved: List[Dict[str, str]] = []
        self.left: List[Dict[str, str]] = []
        # Something left in place is reported on every start, but written to the log only once per reason,
        # so the log does not grow by a row per start for a file that is waiting on a person.
        self._already_logged: Set[Tuple[str, str]] = set()
        if log_path.is_file():
            for _n, row in chain_rows(log_path):
                if row and row.get("outcome") == "left_in_place":
                    # Logs written on Windows before 2026-12-14 hold backslashes; read them as the same path.
                    self._already_logged.add((str(row.get("path")).replace("\\", "/"), str(row.get("reason"))))

    def _log(self, row: Dict[str, Any]) -> None:
        row = {"ts": time.time(), **row}
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            append_row(self.log_path, json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
        except OSError:
            logger.warning("Could not write the name-migration log %s", self.log_path, exc_info=True)

    def move(self, store: str, source: Path, target: Path, root: Path) -> bool:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():  # checked again right before the move
                self.leave(store, source, root, f"something already exists at the new name {target.relative_to(root).as_posix()}")
                return False
            os.rename(source, target)
        except OSError as exc:
            self.leave(store, source, root, f"could not move: {type(exc).__name__}: {exc}")
            return False
        entry = {"store": store, "from": source.relative_to(root).as_posix(), "to": target.relative_to(root).as_posix()}
        self.moved.append(entry)
        self._log({"outcome": "moved", **entry})
        return True

    def leave(self, store: str, source: Path, root: Path, reason: str) -> None:
        entry = {"store": store, "path": source.relative_to(root).as_posix(), "reason": reason}
        self.left.append(entry)
        if (entry["path"], reason) not in self._already_logged:
            self._already_logged.add((entry["path"], reason))
            self._log({"outcome": "left_in_place", **entry})

    def summary(self) -> Dict[str, Any]:
        return {"moved": len(self.moved), "left_in_place": self.left, "moves": self.moved}


def _identities(rows: Iterable[Optional[Dict[str, Any]]], first: str, second: str) -> Tuple[Set[Tuple[str, str]], int]:
    """The distinct (first, second) id pairs named by readable rows, and how many rows named neither."""
    found: Set[Tuple[str, str]] = set()
    unnamed = 0
    for row in rows:
        if row is None:
            continue  # a torn row from a cut write; it holds nothing that was acknowledged
        a, b = row.get(first), row.get(second)
        if isinstance(a, str) and isinstance(b, str):
            found.add((a, b))
        else:
            unnamed += 1
    return found, unnamed


def _single_owner(found: Set[Tuple[str, str]], unnamed: int) -> Tuple[Optional[Tuple[str, str]], str]:
    if unnamed:
        return None, f"{unnamed} row(s) do not say whose they are"
    if not found:
        return None, "no readable rows"
    if len(found) > 1:
        return None, f"shared by {len(found)} different owners; splitting it would break its hash chain"
    return next(iter(found)), ""


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


class _VaultIndex:
    """Finds which user and session a saved message belongs to, wherever its folder is (old name or new)."""

    def __init__(self, root: Path):
        self.root = root
        self._cache: Dict[str, Optional[Tuple[str, str]]] = {}

    def owner(self, source_id: str, user_folders: Iterable[str]) -> Optional[Tuple[str, str]]:
        if source_id in self._cache:
            return self._cache[source_id]
        found: Optional[Tuple[str, str]] = None
        name = legacy_slug(source_id) + ".json"
        for folder in dict.fromkeys(user_folders):
            user_dir = self.root / folder
            if not user_dir.is_dir():
                continue
            for candidate in user_dir.glob(f"*/{name}"):
                record = _read_json(candidate)
                if record and isinstance(record.get("user_id"), str) and isinstance(record.get("session_id"), str):
                    found = (record["user_id"], record["session_id"])
                    break
            if found:
                break
        self._cache[source_id] = found
        return found


def _turn_log_owner(path: Path, vault: _VaultIndex) -> Tuple[Optional[Tuple[str, str]], str]:
    owners: Set[Tuple[str, str]] = set()
    readable = 0
    for _lineno, row in chain_rows(path):
        if row is None:
            continue
        readable += 1
        source_id = (row.get("source") or {}).get("id") if isinstance(row.get("source"), dict) else None
        user = ((row.get("fcp1") or {}).get("u") or {}).get("id") if isinstance(row.get("fcp1"), dict) else None
        if not isinstance(source_id, str) or not isinstance(user, str):
            return None, f"turn on line {_lineno} does not name its user and saved message"
        owner = vault.owner(source_id, (legacy_slug(user), id_stem(user)))
        if owner is None:
            return None, f"turn on line {_lineno} points at a message the vault does not have"
        if owner[0] != user:
            return None, f"turn on line {_lineno} names a different user than its saved message"
        owners.add(owner)
    if not readable:
        return None, "no readable turns"
    if len(owners) > 1:
        return None, f"shared by {len(owners)} different sessions; left for a person to decide"
    return next(iter(owners)), ""


def _migrate_sessions(base: Path, report: _Report, vault: _VaultIndex) -> None:
    root = base / "sessions"
    if not root.is_dir():
        return
    states = {p.name[: -len(".json")]: p for p in root.glob("*.json") if p.is_file()}
    logs = {p.name[: -len("_turns.jsonl")]: p for p in root.glob("*_turns.jsonl") if p.is_file()}
    for stem in sorted(set(states) | set(logs)):
        state_path, log_path = states.get(stem), logs.get(stem)
        owner: Optional[Tuple[str, str]] = None
        if state_path is not None:
            state = _read_json(state_path)
            if not state or not isinstance(state.get("user_id"), str) or not isinstance(state.get("session_id"), str):
                report.leave("sessions", state_path, base, "session state does not say whose it is")
                if log_path is not None:
                    report.leave("sessions", log_path, base, "kept beside its session state")
                continue
            owner = (state["user_id"], state["session_id"])
        if log_path is not None:
            log_owner, why = _turn_log_owner(log_path, vault)
            if log_owner is None or (owner is not None and log_owner != owner):
                reason = why or "turn log and session state belong to different sessions"
                report.leave("sessions", log_path, base, reason)
                if state_path is not None:
                    report.leave("sessions", state_path, base, "kept beside its turn log")
                continue
            owner = log_owner
        if owner is None:  # cannot happen: every stem comes from a state file or a turn log
            continue
        user, session = owner
        if f"{legacy_slug(user)}_{legacy_slug(session, 'default')}" != stem and \
                f"{legacy_slug(user)}_{legacy_slug(session)}" != stem:
            for path in (state_path, log_path):
                if path is not None:
                    report.leave("sessions", path, base, "its name is not what the old code made from its owner")
            continue
        folder = root / id_stem(user)
        targets = [(p, folder / (id_stem(session, "default") + suffix))
                   for p, suffix in ((state_path, ".json"), (log_path, "_turns.jsonl")) if p is not None]
        clash = [t for _p, t in targets if t.exists()]
        if clash:
            for path, _t in targets:
                report.leave("sessions", path, base, f"something already exists at the new name {clash[0].relative_to(base).as_posix()}")
            continue
        for path, target in targets:
            report.move("sessions", path, target, base)


def _migrate_receipts(base: Path, report: _Report) -> None:
    root = base / "receipts"
    if not root.is_dir():
        return
    for path in sorted(p for p in root.glob("*.jsonl") if p.is_file()):
        owner, why = _single_owner(*_identities((row for _n, row in chain_rows(path)), "user_id", "session_id"))
        if owner is None:
            report.leave("receipts", path, base, why)
            continue
        user, session = owner
        if path.name != f"{legacy_receipt_slug(user)}_{legacy_receipt_slug(session)}.jsonl":
            report.leave("receipts", path, base, "its name is not what the old code made from its owner")
            continue
        report.move("receipts", path, root / id_stem(user) / f"{id_stem(session, 'default')}.jsonl", base)


def _migrate_vault(base: Path, report: _Report) -> None:
    root = base / "verbatim"
    if not root.is_dir():
        return
    for session_dir in sorted(p for p in root.glob("*/*") if p.is_dir()):
        files = sorted(session_dir.glob("src_*.json"))
        if not files:
            continue  # an empty folder; nothing to move
        # Fast path, taken on every start for every folder already under its new name: one record is enough to
        # see that the folder is where it belongs. (New names never collide, so they hold one owner's messages.)
        first = _read_json(files[0])
        if first and isinstance(first.get("user_id"), str) and isinstance(first.get("session_id"), str) and \
                session_dir == root / id_stem(first["user_id"]) / id_stem(first["session_id"]):
            continue
        records = [_read_json(p) for p in files]
        owner, why = _single_owner(*_identities(records, "user_id", "session_id"))
        if owner is None:
            report.leave("verbatim", session_dir, base, why)
            continue
        user, session = owner
        target = root / id_stem(user) / id_stem(session)
        if target == session_dir:
            continue
        if (session_dir.parent.name, session_dir.name) != (legacy_slug(user), legacy_slug(session)):
            report.leave("verbatim", session_dir, base, "its name is not what the old code made from its owner")
            continue
        report.move("verbatim", session_dir, target, base)


def _migrate_relationship(base: Path, report: _Report) -> None:
    root = base / "relationship"
    if not root.is_dir():
        return
    for pair_dir in sorted(p for p in root.glob("*/*") if p.is_dir()):
        rows: List[Optional[Dict[str, Any]]] = []
        lessons = pair_dir / "lessons.json"
        if lessons.is_file():
            rows.append(_read_json(lessons))
        encounters = pair_dir / "encounters.jsonl"
        if encounters.is_file():
            rows.extend(row for _n, row in chain_rows(encounters))
        if not any(row is not None for row in rows):
            continue
        owner, why = _single_owner(*_identities(rows, "user_id", "friend_id"))
        if owner is None:
            report.leave("relationship", pair_dir, base, why)
            continue
        user, friend = owner
        target = root / id_stem(user) / id_stem(friend, "friend")
        if target == pair_dir:
            continue
        if (pair_dir.parent.name, pair_dir.name) != (legacy_slug(user), legacy_slug(friend, "friend")):
            report.leave("relationship", pair_dir, base, "its name is not what the old code made from its owner")
            continue
        report.move("relationship", pair_dir, target, base)


def _migrate_guidance(base: Path, report: _Report) -> None:
    root = base / "guidance"
    if not root.is_dir():
        return
    for path in sorted(p for p in root.glob("*.jsonl") if p.is_file()):
        rows = [row for _n, row in chain_rows(path) if row is not None]
        if rows and isinstance(rows[0].get("user_id"), str) and path.stem == id_stem(rows[0]["user_id"]):
            continue  # already under its new name (new names never collide, so the file holds one owner)
        users = {row.get("user_id") for row in rows}
        if not users:
            continue
        if len(users) != 1 or not isinstance(next(iter(users)), str):
            report.leave("guidance", path, base, f"shared by {len(users)} different owners")
            continue
        user = next(iter(users))
        target = root / f"{id_stem(user)}.jsonl"
        if target == path:
            continue
        if path.name != f"{legacy_slug(user)}.jsonl":
            report.leave("guidance", path, base, "its name is not what the old code made from its owner")
            continue
        report.move("guidance", path, target, base)


def migrate_legacy_names(data_dir: Path | str) -> Dict[str, Any]:
    """Move every per-person memory file still under an old name to its new name, when its contents prove whose it is.

    Safe to run on every start: anything already moved is gone from the old place, and anything left in place is
    checked again (and logged again) so it is never forgotten. Never deletes or rewrites a file.
    """
    base = Path(data_dir) / "pubpartner"
    report = _Report(base / MIGRATION_LOG)
    if not base.is_dir():
        return report.summary()
    # The vault moves first so the turn-log proof finds messages at either name; it searches both anyway.
    _migrate_vault(base, report)
    _migrate_sessions(base, report, _VaultIndex(base / "verbatim"))
    _migrate_receipts(base, report)
    _migrate_relationship(base, report)
    _migrate_guidance(base, report)
    if report.moved or report.left:
        logger.info("PubPartner file names: %d moved to collision-proof names, %d left in place (see %s)",
                    len(report.moved), len(report.left), report.log_path)
    return report.summary()


__all__ = ["id_stem", "legacy_slug", "legacy_receipt_slug", "migrate_legacy_names", "MIGRATION_LOG"]
