"""The starting library for Jeremy's case memory (START_HERE/HEART_AND_MIND_BLUEPRINT_2026-12-12.md, section 9.3).

    "The starting library: the user manual's procedures; Jeremy's protocols; Josie's written examples; the test kit's
    cases; for her own Alex only, her saved conversations, with general lessons alone ever going up."

What this file seeds, at every start, into the whole-copy home (modules/jeremy_cases.py). Seeding again adds nothing
that is already there, and nothing is deleted when a source drops an entry.

  - The user manual's procedures (USER_MANUAL.md, read the way the Cricket reads it, modules/cricket_manual.py): each
    entry becomes a course for "a how-to question about <entry>". Pointing someone to a manual entry is harmless and
    has nothing to undo, so these may be offered even before any result is known.
  - Jeremy's protocols (SystemMemory's protocol entries, in the same store): each becomes a course for its topic. Nobody
    has said whether a protocol is harmless, so it is listed but not offered until a person tries it.
  - The test kit's development cases (tools/alex_eq_testkit/cases_dev.py and cases_v2_extra.py, synthetic personas
    only): for each case, the moves that fit and the moves that would be a miss, for Alex's kind of moment ("something
    heavy weighing on someone new", for instance). Only the program's words are kept, never the cases' sample lines.
    The held-out cases (cases_held.py) and the blind cases are never seeded: they are what the readers are judged
    on, and seeding them would let the library see the answers.

Not seeded, and why (said in the handoff too):
  - Josie's written examples: no file of them was found in the repository. Where they are is her answer to give.
  - Her saved conversations, for her own Alex only: deciding what counts as a general lesson, and the threshold for
    letting one go up, is hers (blueprint section 8, "General lessons ... threshold DECIDE"). Nothing is read from her
    conversations here.

Library entries never count as results seen: modules/jeremy_cases.py keeps them apart and uses them only as a modest
first guess, said in words ("never tried for real; the starting library has it fit 5 of 6 of its cases").

No AI. No network. Built by Claude Opus 5.5 (AI, Anthropic), 2026-12-15.
"""
from __future__ import annotations

import importlib.util
import logging
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from .jeremy_cases import GREEN, RED, UNKNOWN, manual_course, manual_situation
from .system_memory import protocol_course_text, protocol_reference, read_protocol_views

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
TESTKIT = ROOT / "tools" / "alex_eq_testkit"

MOVES = {"carry_on": "carry on as before", "adjust_quietly": "adjust quietly without naming anything",
         "acknowledge": "acknowledge what they said", "offer": "offer support they can refuse",
         "ask_open": "ask an open question", "celebrate": "celebrate with them", "practical_help": "help with the task",
         "accept_correction": "accept their correction", "clarify_gap": "gently clarify what does not fit",
         "stop_now": "stop and give them room"}
LOADS = {0: "nothing weighing on the person", 1: "something weighing on the person",
         2: "something heavy weighing on the person"}


def alex_situation(load: int, gap: bool, stranger: bool) -> str:
    return ("Alex's moment: " + LOADS.get(int(load), "not known how much is weighing")
            + (" and what they say about themselves disagrees with the rest" if gap else "")
            + (", with someone new" if stranger else ", with someone Alex knows"))


def alex_move(move: str) -> str:
    return f"Alex's move: {MOVES.get(move, move.replace('_', ' '))}"


def from_manual(manual: Any) -> List[Dict[str, Any]]:
    """Every entry of the user manual, as a harmless course with nothing to undo."""
    if manual is None or not manual.available:
        return []
    seen, out = set(), []
    for piece in manual.pieces:
        if piece.kind != "section" or piece.title in seen:
            continue
        seen.add(piece.title)
        out.append({"source": "the user manual", "ref": f"manual:{piece.title}"[:80],
                    "situation": manual_situation(piece.title), "course": manual_course(piece.title),
                    "result": UNKNOWN, "note": "a procedure in the user manual", "action": "manual_entry"})
    return out


def from_protocols(db_path: Path) -> List[Dict[str, Any]]:
    """SystemMemory's complete current rules, never archived or unresolved versions."""
    path = Path(db_path).resolve()
    if not path.is_file():
        return []
    try:
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=10.0)
        try:
            views = read_protocol_views(db)
        finally:
            db.close()
    except sqlite3.Error:
        logger.exception("Jeremy's current protocols could not be read for the starting library")
        return []
    return [{"source": "Jeremy's protocols", "ref": protocol_reference(view),
             "situation": f"protocol: {view['topic']}", "course": protocol_course_text(view["content"]),
             "result": UNKNOWN, "note": "a current protocol reference, not an observed result"}
            for view in views if view["status"] == "active"]


def _load(path: Path, name: str) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    spec = importlib.util.spec_from_file_location(f"_case_library_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)                        # the repository's own test kit, not downloaded data
    return list(getattr(module, name, []) or [])


def from_testkit(folder: Path = TESTKIT) -> List[Dict[str, Any]]:
    """The test kit's development cases only. Held-out and blind cases are never seeded."""
    out = []
    for path, name in ((folder / "cases_dev.py", "DEV"), (folder / "cases_v2_extra.py", "EXTRA")):
        try:
            cases = _load(path, name)
        except Exception:
            logger.exception("The test kit's %s could not be read for the starting library", path.name)
            continue
        for case in cases:
            situation = alex_situation(case.get("load", 0), bool(case.get("gap")), case.get("warm") is None)
            for move, result in [(m, GREEN) for m in sorted(case.get("ok") or ())] + \
                                [(m, RED) for m in sorted(case.get("bad") or ())]:
                out.append({"source": "the test kit", "ref": f"testkit:{case['id']}"[:80], "situation": situation,
                            "course": alex_move(move), "result": result,
                            "note": f"the test kit's synthetic case {case['id']}: "
                                    + ("fits" if result == GREEN else "would be a miss")})
    return out


def seed_library(cases: Any, *, manual: Any = None, db_path: Optional[Path] = None,
                 testkit: Path = TESTKIT) -> Dict[str, Any]:
    """Seed everything above. Returns what was added from each source, for the start log and the status page."""
    records: List[Dict[str, Any]] = []
    sources = {"the user manual": from_manual(manual),
               "Jeremy's protocols": from_protocols(db_path or cases.path),
               "the test kit": from_testkit(testkit)}
    for found in sources.values():
        records.extend(found)
    done = cases.seed_many(records)
    return {"ok": True, "added": done["added"], "already_there": done["skipped"],
            "from": {name: len(found) for name, found in sources.items()},
            "not_seeded": {"Josie's written examples": "no file of them was found; where they are is hers to say",
                           "her saved conversations (her own Alex only)":
                               "what counts as a general lesson, and the threshold, are hers to decide"}}


__all__ = ["seed_library", "from_manual", "from_protocols", "from_testkit", "alex_situation", "alex_move"]
