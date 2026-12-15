"""The manual's machine copy and the systems map: what lets a Cricket say "Show me" and "Take me there".

The user's rule, kept in the Cricket plan (section 5): "The English manual is the one authority; the machine copy is
derived from it. Works offline." Nothing here is written by hand about the program. It is all read, each time a file
changes, from three things that already exist:

* ``USER_MANUAL.md``: each entry's "How to reach it" names the page ("the address ending /walk", "Open /positions")
  and the controls to press, in **bold**, in the order you press them.
* ``main.py``: which address serves which page file (``@app.get("/walk")`` ... ``_page("world_walk.html")``).
* ``static/world/world.json``: the rooms of the walking studio, by name.

From those, :func:`machine_copy` gives one record per manual entry: its page, its controls (and whether each one was
found in that page's own files), and any room it names. :meth:`ManualMap.systems` gives every page with its file and the
rooms. The Cricket panel uses a record to offer **Show me** (light up the control on the page you are on) and
**Take me there** (go to the page, or walk to the room, then light it up).

A control that is not found in its page's files is still listed, marked ``found: false``, so a wrong manual entry
shows up instead of quietly pointing nowhere.

Built by Claude Opus 5.5, 2026-12-13, for the Cricket plan item 4 and the blueprint's Phase 4.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent

_BOLD = re.compile(r"\*\*(.+?)\*\*")
# "address ending /walk", "Open /positions", "(/host-line)", "http://127.0.0.1:8000/bridge"
_PATH = re.compile(r"(?:(?<=\s)|(?<=\()|(?<=^)|(?<=:\d{4})|(?<=:\d{5}))(/[a-z0-9][a-z0-9\-]*)(?=[\s).,;:]|$)", re.I)
_ROUTE = re.compile(r'@app\.get\(\s*"(/[a-z0-9\-]*)"', re.I)
_PAGE = re.compile(r'_page\(\s*"([^"]+\.html)"')
_SCRIPT = re.compile(r'<script[^>]+src="/static/([^"?#]+)"', re.I)
# Bold words in "How to reach it" that are not controls: the manual's own headings and plain emphasis.
_NOT_CONTROLS = frozenset({"how to reach it", "how to use it", "if something goes wrong", "checked:", "not", "only",
                           "owner only"})


def _plain(text: str) -> str:
    return " ".join(str(text).replace("`", "").split())


def _holds(text: str, label: str) -> bool:
    """Whether a page's text holds a control. A path such as "Jeremy → Cases" (a button, then a section inside the
    panel it opens) is held when every step of it is (2026-12-15: the manual names the owner's case desk this way,
    and no page spells the arrow out)."""
    folded = text.casefold()
    return all(step.strip().casefold() in folded for step in label.split("→") if step.strip())


def page_files(main_source: str) -> Dict[str, str]:
    """Each page address and the file in static/ that serves it, read from main.py's own route lines."""
    pages: Dict[str, str] = {}
    waiting: List[str] = []
    in_body = False                 # past the "def" line of the handler the waiting addresses belong to
    for line in main_source.splitlines():
        route = _ROUTE.search(line)
        if route:
            if in_body:
                waiting, in_body = [], False
            waiting.append(route.group(1))
        if re.match(r"\s*(async\s+)?def\s", line):
            in_body = True
        page = _PAGE.search(line)
        if page and waiting and in_body:
            for path in waiting:
                pages.setdefault(path, page.group(1))
            waiting, in_body = [], False
        elif in_body and line and not line[0].isspace() and not re.match(r"(async\s+)?def\s|@", line):
            waiting, in_body = [], False                 # the handler ended without serving a page
    return pages


def read_rooms(world_json: str) -> List[Dict[str, Any]]:
    try:
        world = json.loads(world_json)
    except (ValueError, TypeError):
        return []
    rooms = world.get("rooms", []) if isinstance(world, dict) else []
    return [{"id": r["id"], "name": r.get("name") or r["id"], "locked": bool(r.get("locked"))}
            for r in rooms if isinstance(r, dict) and r.get("id")]


def _reach_of(body: str) -> str:
    """The "How to reach it" words of one entry, or its first paragraph for entries written as plain prose."""
    lines = body.split("\n")
    out: List[str] = []
    inside = False
    for line in lines:
        head = re.match(r"^\*\*(How to reach it|How to use it|If something goes wrong)\*\*\s*$", line.strip())
        if head:
            if inside:
                break
            inside = head.group(1) == "How to reach it"
            continue
        if inside:
            if line.startswith("**Checked:**") or line.strip() == "---":
                break
            out.append(line)
    if out:
        return "\n".join(out).strip()
    for para in re.split(r"\n\s*\n", body):
        para = para.strip()
        if para and not para.startswith(("#", "*Submitted", "*Changed", "**Checked")):
            return para
    return ""


def machine_copy(markdown: str, pages: Dict[str, str], rooms: List[Dict[str, Any]],
                 page_text: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """One record per manual entry. ``page_text`` maps a page address to the text of its files (HTML and scripts),
    used to mark each control found or not; without it every control is ``found: None`` (not checked)."""
    records: List[Dict[str, Any]] = []
    names = sorted(rooms, key=lambda r: -len(r["name"]))
    for chunk in re.split(r"(?m)^## ", markdown)[1:]:
        title, _, body = chunk.partition("\n")
        title = title.strip()
        reach = _reach_of(body)
        if not reach:
            continue
        found_paths = [p for p in _PATH.findall(reach) if p in pages]
        page, page_from = (found_paths[0], "manual") if found_paths else ("", "")
        labels: List[str] = []
        for raw in _BOLD.findall(reach):
            label = _plain(raw).strip(" .:")
            key = label.casefold()
            if not label or key in _NOT_CONTROLS or key in {l.casefold() for l in labels} or len(label) > 60 \
                    or re.search(r"\.[A-Za-z]{2,4}$", label) or label.islower():
                continue                 # a file name or a plain lowercase word is emphasis, not a button
            labels.append(label)
        if not page and labels and page_text:
            # The entry names controls but no page ("Open your Cricket, then People here"): a page whose own files
            # hold every one of them. More than one such page: the walking studio if it is one, where most people
            # are, otherwise the first by address. None: no page, and the Cricket offers no "Take me there".
            holding = sorted(path for path, text in page_text.items()
                             if all(_holds(text, label) for label in labels))
            if holding:
                page, page_from = ("/walk" if "/walk" in holding else holding[0]), "found"
        text = (page_text or {}).get(page) if page else None
        controls = [{"label": label, "found": _holds(text, label) if text is not None else None}
                    for label in labels]
        flat = _plain(reach)
        room = next((r for r in names if re.search(r"\b" + re.escape(r["name"]) + r"\b", flat, re.I)), None)
        records.append({"title": title, "reach": flat, "page": page, "page_from": page_from, "file": pages.get(page, ""),
                        "controls": controls, "room": room["id"] if room else "",
                        "room_name": room["name"] if room else ""})
    return records


class ManualMap:
    """Reads the manual, main.py and world.json, and reads them again whenever one of them changes."""

    def __init__(self, root: Optional[Path] = None, manual: Optional[Path] = None):
        self.root = Path(root or ROOT)
        self.manual = Path(manual or os.environ.get("PUBCAST_MANUAL") or self.root / "USER_MANUAL.md")
        self._stamp: Optional[Tuple[float, ...]] = None
        self.records: List[Dict[str, Any]] = []
        self.pages: Dict[str, str] = {}
        self.rooms: List[Dict[str, Any]] = []

    def _files(self) -> Tuple[Path, Path, Path]:
        return self.manual, self.root / "main.py", self.root / "static" / "world" / "world.json"

    def _read(self, path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            return ""

    def _page_text(self, file: str) -> str:
        html = self._read(self.root / "static" / file)
        parts = [html]
        for script in _SCRIPT.findall(html):
            if "/" in script or not script.endswith(".js"):
                continue                   # only the page's own scripts in static/, never a path elsewhere
            parts.append(self._read(self.root / "static" / script))
        return "\n".join(parts)

    def _load(self) -> None:
        stamp = []
        for path in self._files():
            try:
                stamp.append(path.stat().st_mtime)
            except OSError:
                stamp.append(0.0)
        if tuple(stamp) == self._stamp:
            return
        manual, main, world = (self._read(p) for p in self._files())
        self.pages = page_files(main)
        self.rooms = read_rooms(world)
        page_text = {path: self._page_text(file) for path, file in self.pages.items()}
        self.records = machine_copy(manual, self.pages, self.rooms, page_text)
        self._stamp = tuple(stamp)

    def copy(self) -> List[Dict[str, Any]]:
        self._load()
        return [dict(r) for r in self.records]

    def systems(self) -> Dict[str, Any]:
        self._load()
        return {"pages": [{"path": p, "file": f} for p, f in sorted(self.pages.items())], "rooms": list(self.rooms)}

    def place(self, title: str) -> Optional[Dict[str, Any]]:
        """Where a manual entry sends you, by its title (exact, then ignoring case). None if the manual has no such
        entry, or the entry names no page and no room (then there is nothing to show or go to)."""
        self._load()
        wanted = _plain(title)
        match = next((r for r in self.records if r["title"] == wanted), None) or \
            next((r for r in self.records if r["title"].casefold() == wanted.casefold()), None)
        if match is None or not (match["page"] or match["room"]):
            return None
        return dict(match)
