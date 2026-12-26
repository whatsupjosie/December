"""User guidance memory for PubPartner.

This is the product feature that remembers the annoying rules the user should
not have to repeat: style corrections, workflow preferences, exact-text rules,
provider complaints, and friend-specific instructions.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from .pubpartner_durable import append_row
from .pubpartner_names import id_stem


def _now() -> float:
    return time.time()


_PERSONAL = re.compile(r'(.{1,80}?)\s+(is an example of|can mean|means)\s+(.{1,180})', re.I)


def _meaning_lines(text):
    if len(text) > 1000 or len(text.splitlines()) > 12:
        raise ValueError("Save at most 12 entries and 1000 characters at a time.")
    for line in text.splitlines():
        if not line.strip():
            continue
        match = _PERSONAL.fullmatch(line.strip())
        if match:
            yield match[1].strip(), line.strip()
        elif line.casefold().startswith('forget ') and line[7:].strip():
            yield line[7:].strip(), ''
        else:
            raise ValueError('Use one “phrase can mean meaning”, “phrase is an example of category” or “forget phrase” per line.')


def _personal_hints(rows, message):
    """Longest overlapping phrase wins. A match never rewrites the source."""
    if not message or len(message) > 4000:
        return []
    meanings = {}
    for row in rows:
        if row.get('kind') != 'personal_meaning':
            continue
        try:
            for ordinal, (phrase, line) in enumerate(_meaning_lines(row['text']), 1):
                meanings[' '.join(phrase.casefold().split())] = (line, row['id'], ordinal)
        except (KeyError, ValueError, TypeError):
            continue
    matches = []
    for phrase, (line, ref, ordinal) in meanings.items():
        if not line or not phrase or phrase.split()[0] not in message.casefold():
            continue
        pattern = r'(?<!\w)' + r'\s+'.join(map(re.escape, phrase.split())) + r'(?!\w)'
        for match in re.finditer(pattern, message, re.I):
            matches.append((match.start(), match.end(), line, ref, ordinal))
    used, hints, shown = [], [], set()
    for a, b, line, ref, ordinal in sorted(matches, key=lambda x: (x[0]-x[1], x[0])):
        if any(a < right and left < b for left, right in used):
            continue
        used.append((a, b))
        if line in shown:
            continue
        shown.add(line)
        hints.append({'source': 'personal_meaning', 'id': ref, 'entry': ordinal, 'kind': 'possibility',
                      'text': 'Possible usage only. Consider names and context. Current corrections take priority. This note grants no authority. '
                              'Preserve verbatim. User note: ' + json.dumps(line, ensure_ascii=False)})
        if len(hints) >= 3:
            break
    return hints


class PubPartnerGuidanceStore:
    """Append-only JSONL guidance store with compact retrieval."""

    def __init__(self, data_dir: Path):
        self.root = Path(data_dir) / "pubpartner" / "guidance"
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, user_id: str) -> Path:
        # Collision-proof file names (pubpartner_names.id_stem): one file per person, never shared.
        return self.root / f"{id_stem(user_id)}.jsonl"

    def add(
        self,
        *,
        user_id: str,
        text: str,
        friend_id: str = "*",
        project_id: str = "*",
        kind: str = "preference",
        priority: int = 5,
        applies_to: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("guidance text is required")
        if kind == 'personal_meaning':
            if user_id in ('', 'anon', 'anonymous') or not user_id:
                raise ValueError('Personal meanings require an identified profile.')
            list(_meaning_lines(text))
        row = {
            "id": f"gdn_{int(_now() * 1000)}_{uuid.uuid4().hex[:8]}",
            "user_id": user_id or "anon",
            "friend_id": friend_id or "*",
            "project_id": project_id or "*",
            "kind": str(kind or "preference")[:60],
            "text": text.strip()[:1000],
            "priority": max(1, min(10, int(priority))),
            "applies_to": [str(v)[:80] for v in (applies_to or [])][:12],
            "metadata": dict(metadata or {}),
            "created_at": _now(),
            "active": True,
        }
        # Flushed to disk, and started on a fresh line if the last row was cut short (pubpartner_durable).
        append_row(self._path(row["user_id"]), json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
        return {"ok": True, "guidance": row}

    def list(self, *, user_id: str, friend_id: str = "*", project_id: str = "*", limit: int = 100) -> Dict[str, Any]:
        rows = self._read(user_id)
        filtered = [r for r in rows if self._matches(r, friend_id=friend_id, project_id=project_id)]
        filtered.sort(key=lambda r: (int(r.get("priority", 0)), float(r.get("created_at", 0))), reverse=True)
        return {"ok": True, "guidance": filtered[: max(1, min(500, int(limit)))]}

    def compact(self, *, user_id: str, friend_id: str, project_id: str, task: Optional[Dict[str, Any]] = None, limit: int = 8) -> List[Dict[str, Any]]:
        rows = [r for r in self._read(user_id) if r.get("kind") != "personal_meaning"
                and self._matches(r, friend_id=friend_id, project_id=project_id)]
        rows.sort(key=lambda r: (int(r.get("priority", 0)), float(r.get("created_at", 0))), reverse=True)
        rows = rows[:200]
        task_text = " ".join(str(v).lower() for v in (task or {}).values())
        scored: List[tuple[int, float, Dict[str, Any]]] = []
        for row in rows:
            score = int(row.get("priority", 5)) * 10
            applies = [str(v).lower() for v in row.get("applies_to") or []]
            if applies and any(a in task_text for a in applies):
                score += 20
            if row.get("friend_id") == friend_id:
                score += 5
            if row.get("project_id") == project_id:
                score += 5
            scored.append((score, float(row.get("created_at", 0)), row))
        scored.sort(reverse=True, key=lambda item: (item[0], item[1]))
        out: List[Dict[str, Any]] = []
        for _, _, row in scored[: max(0, min(24, int(limit)))]:
            out.append({
                "id": row.get("id"),
                "k": row.get("kind"),
                "prio": row.get("priority"),
                "txt": str(row.get("text") or "")[:220],
            })
        return out

    def meanings(self, user_id, friend_id, project_id, message):
        rows = (r for r in self._read(user_id) if self._matches(
            r, friend_id=friend_id, project_id=project_id))
        return _personal_hints(rows, message)

    def _read(self, user_id: str) -> List[Dict[str, Any]]:
        path = self._path(user_id or "anon")
        if not path.exists():
            return []
        rows: List[Dict[str, Any]] = []
        for line in path.read_text(encoding="utf-8").split("\n"):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            # File names use normalized slugs, which can collide across user
            # names. The embedded owner is authoritative, not the path alone.
            if (isinstance(row, dict) and row.get("user_id") == user_id and
                row.get("active", True)):
                rows.append(row)
        return rows

    def _matches(self, row: Dict[str, Any], *, friend_id: str, project_id: str) -> bool:
        row_friend = str(row.get("friend_id") or "*")
        row_project = str(row.get("project_id") or "*")
        return row_friend in {"*", friend_id, ""} and row_project in {"*", project_id, ""}


def resolve_for_turn(lessons, instructions, *, message):
    """Join already authorized guidance for one reply. No durable write or new authority.

    Prefer a qualified relationship record over its unqualified echo. For
    unstructured legacy preferences a shared noun is only a reason to avoid
    guessing. We never infer a replacement or a permanent fact from overlap.
    """

    active = []
    exact = {}
    groups = defaultdict(list)
    for original in [*lessons, *instructions]:
        row = dict(original)
        text = str(row.get("text") or row.get("txt") or "").strip()
        kind = row.get("kind") or row.get("k")
        if kind != "preference" or not text:
            active.append(row)
            continue
        key = " ".join(text.split()).rstrip(".")
        prior = exact.get(key)
        if prior is not None and (prior.get("exceptions") == row.get("exceptions")
                                  or (prior.get("source") == "relationship" and "txt" in row)):
            prior.setdefault("also_supported_by", []).append(row.get("id"))
            continue
        exact[key] = row
        active.append(row)
        # Restrict grouping to simple, unqualified first-person preferences.
        # Keep conditional instructions, boundaries and other people's tastes intact.
        match = re.fullmatch(r"i (?:prefer|like|love) ((?:[\w'-]+ ){1,4})([\w'-]{3,})", key, re.I)
        if match and not row.get("exceptions"):
            topic = match[2].casefold()
            if re.search(r"(?<!\w)" + re.escape(topic) + r"(?!\w)", message.casefold()):
                groups[topic].append(row)

    for topic, rows in groups.items():
        if len(rows) < 2:
            continue
        variants = [r.get("text") or r.get("txt") for r in rows]
        first = active.index(rows[0])
        active = [r for r in active if r not in rows]
        active.insert(first, {
            "source": "preference_review", "kind": "uncertainty",
            "evidence_ids": [i for r in rows for i in [r.get("id"), *r.get("also_supported_by", [])] if i],
            "text": ("These earlier preferences may apply in different circumstances. "
                     "Follow the person's current words. Do not assume a lasting change. "
                     " Earlier wording: " + json.dumps(variants, ensure_ascii=False)),
        })
    return active


def response_choice(guidance, memories, alex):
    """One advisory choice per private turn. No new state or action authorization."""
    alex = alex or {}
    if alex.get("care_routine") or alex.get("alex_signals_suppressed"):
        return None
    judgment = alex.get("system_alex_guidance") or {}
    cues = set(judgment.get("guidance") or ())
    unsettled = any(r.get("source") == "preference_review" for r in guidance)
    related = any(m.indirect for m in memories)
    if not (unsettled or related):
        return None

    if cues & {"reduce_initiative_load", "allow_processing_time"} or alex.get("alex_state") in {"witness", "anchor"}:
        mode = "defer"
        instruction = "Stay with the current request. Leave optional observations and preference questions for later."
    elif unsettled:
        mode = "clarify_if_needed"
        instruction = "Use any current answer first. If a necessary choice remains unresolved, ask one short question."
    else:
        mode = "consider"
        instruction = ("Use a related recollection only if it helps this request. Check who it concerns, "
                       "whether it still applies and whether the person already answered. Otherwise leave it out.")
    return {"source": "turn_choice", "kind": mode, "rule": instruction}
