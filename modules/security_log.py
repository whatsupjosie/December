"""Reading the security log: who may see which entry, and which entries belong together.

The log itself is the governance ``audit_log`` (modules/governance.py): one log, not two. Each entry already says who
did or reported something (``actor_id``) and who it concerns (``target_id``), kept apart, which is Josie's
2026-12-04 rule.

* The owner sees everything.
* Someone allowed to read it sees everything except reports and notes *about themselves*.
* Anyone else sees only what they themselves did or reported. The public sees nothing.
* The connection address an entry came from (added 2026-12-13) is shown only to the owner and to people allowed to
  read the log. Everyone else gets their entries without it.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

SAME_TIME_SECONDS = 15 * 60
READ_ACTION = "LOG_READ"
_ABOUT_PEOPLE = ("REQUEST", "ACTOR_DIFFERS")          # entry kinds the person they concern must not read
_MARK = re.compile(r"\b(request|incident)=([A-Za-z0-9-]+)")


def _same(a: Optional[str], b: Optional[str]) -> bool:
    return bool(a) and bool(b) and str(a).casefold() == str(b).casefold()


def hidden_from(entry: Dict[str, Any], viewer: str) -> bool:
    return str(entry.get("action", "")).startswith(_ABOUT_PEOPLE) and _same(entry.get("target_id"), viewer) \
        and not _same(entry.get("actor_id"), viewer)


def visible(entries: List[Dict[str, Any]], viewer: str, is_owner: bool, may_read: bool) -> List[Dict[str, Any]]:
    if is_owner:
        return list(entries)
    if may_read:
        return [e for e in entries if not hidden_from(e, viewer)]
    return [{k: v for k, v in e.items() if k != "address"} for e in entries
            if _same(e.get("actor_id"), viewer) and e.get("action") != READ_ACTION]


def _marks(entry: Dict[str, Any]) -> set:
    return set(_MARK.findall(str(entry.get("details") or "")))


def related(entries: List[Dict[str, Any]], anchor_id: int) -> List[Dict[str, Any]]:
    """Everything that belongs with one entry, each labelled with why: ``linked`` (same request or incident),
    ``same person`` (concerns the same person or system), ``same connection`` (sent from the same address),
    ``same time``, or ``same type``. The entry itself is
    ``this one``. Entries that match nothing are left out."""
    anchor = next((e for e in entries if e.get("log_id") == anchor_id), None)
    if anchor is None:
        return []
    marks = _marks(anchor)
    # an incident or request shared with any directly linked entry links that entry's own marks too
    for entry in entries:
        if marks & _marks(entry):
            marks |= _marks(entry)
    out = []
    for entry in entries:
        if entry.get("action") == READ_ACTION:
            continue
        if entry["log_id"] == anchor_id:
            why = "this one"
        elif marks & _marks(entry):
            why = "linked"
        elif _same(anchor.get("target_id"), entry.get("target_id")):
            why = "same person"
        elif _same(anchor.get("address"), entry.get("address")):
            why = "same connection"
        elif abs(entry["timestamp"] - anchor["timestamp"]) <= SAME_TIME_SECONDS:
            why = "same time"
        elif entry.get("action") == anchor.get("action"):
            why = "same type"
        else:
            continue
        out.append(dict(entry, why=why))
    return out


__all__ = ["visible", "related", "hidden_from", "READ_ACTION", "SAME_TIME_SECONDS"]
