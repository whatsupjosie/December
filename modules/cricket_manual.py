"""Your Cricket answers "how do I" questions from the user manual. No AI, no internet.

Josie, 2026-12-04: procedural questions ("how do I save this? How do I activate this? Where do I find this?") are
"questions for the user manual, not for an AI. You don't need executive thinking for that."
Josie, 2026-12-08: "give them the answer because it's written down in the damn manual. You know, not to say that the
cricket can't have a little bit of personality or something, so they don't have to read, you know, technical type."

The manual (USER_MANUAL.md) is the one authority; this file only finds the right piece of it and hands it over
word for word, with a friendly line before and after. Nothing here rewrites the manual.

Built by Claude Opus 5.5, 2026-12-08. What it does not do yet: "Show me" (point at the control) and "Take me there"
(walk or teleport you), which need the systems map. It answers the first question of a request only.
"""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent

# The Cricket's own words around the manual's words. Josie, 2026-12-08: the Crickets should "feel like the college TA,
# you know, who's a couple years ahead of you in school, but you're still peers, but, you know, knows the layout a lot
# better than you. But doesn't show it off, just is happy to point out the right direction."
# [C] Claude's lines in that voice, 2026-12-08; Josie may rewrite any of them.
OPENERS = ("Sure, here's where that is.", "Yep, that one's a little tucked away.", "Oh, that's over here.",
           "No problem, here's the way.")
OPENERS_FOR_A_MESSAGE = ("Oh, that message. Here's what it means.", "Yeah, that one trips people up.",
                         "Ah, I've run into that one.")
CLOSER = "Did that get you there? If not, just write back and I'll find someone who can sort it out."
MORE = "There's a bit more under “{title}” if you need it."
ALSO = "“{title}” is right next to it, if that's closer to what you meant."

# Words that say something is wrong, so a line from "If something goes wrong" is the better answer than a section.
_TROUBLE = re.compile(r"\b(?:no|not|isn't|isnt|won't|wont|doesn't|doesnt|can't|cant|cannot|says|said|grey|gray|greyed|"
                      r"grayed|missing|gone|stuck|wrong|error|broken|nothing)\b", re.I)

MAX_LENGTH = 1400          # the answer shown in the Cricket panel; whole bullets are kept or left for "There's more"

# Words that say "this is a how-to question". A request that is not one goes to a person as before.
_HOW_TO = re.compile(
    r"^\s*(?:how|where|what|which|why|when|can i|could i|do i|does|is there|are there|is it possible|"
    r"help me find|show me how|tell me how)\b|"
    r"\b(?:how (?:do|can|could|would|should) (?:i|we|you|someone)|how to|how come|where (?:is|are|do|can|did)|"
    r"what (?:does|do|is|are)|what's|is there a way|(?:can't|cannot|can not|couldn't) (?:find|figure out|see where)|"
    r"(?:don't|do not) (?:know|understand) how|what happens (?:if|when))\b|\?\s*$", re.I)

_WORD = re.compile(r"[a-z0-9']+")
_SKIP = frozenset("""a an and are as at be been but by can could did do does doing don't for from get got had has have
how i i'm if in into is it it's its just me my of on or our so some than that the their them then there this to
too up us was we were what what's when where which who why will with would you your yours please want wants need
needs know find thing things something somehow way ways there's anyone someone someone's somebody also again""".split())
# Different words for the same thing (same idea as Jeremy Cricket's matching in cricket_line.py).
_SAME = {}
for _canon, _words in {
    "mute": "mute muted mutes muting silence silenced silencing",
    "mic": "mic mics mike microphone microphones",
    "freeze": "freeze freezes freezing froze frozen unfreeze unfreezing",
    "ban": "ban bans banned banning",
    "boot": "boot boots booted booting kick kicked kicking",
    "staff": "staff moderator moderators mod mods",
    "position": "position positions role roles",
    "waiting": "waiting wait waits",
    "cricket": "cricket crickets",
    "pause": "pause paused pausing",
    "render": "render rendered rendering",
    "owner": "owner owners",
    "host": "host hosts hosting",
    "warn": "warn warned warning warnings",
    "talk": "talk talking talked talking-to",
    "request": "request requests ask asking asked",
    "answer": "answer answers answered answering reply replies replied",
    "log": "log logs",
    "session": "session sessions",
    "door": "door doors knock knocks knocking",
}.items():
    for _w in _words.split():
        _SAME[_w] = _canon


def _stem(word: str) -> str:
    word = _SAME.get(word, word)
    if word in _SAME.values():
        return word
    for end in ("ing", "ed", "es", "s"):
        if len(word) > len(end) + 3 and word.endswith(end):
            word = word[: -len(end)]
            break
    word = _SAME.get(word, word)
    if word not in _SAME.values() and len(word) > 4 and word.endswith("e"):
        word = word[:-1]                                      # give / giving, save / saving
    return word


def words_of(text: str) -> List[str]:
    lowered = str(text).lower().replace("’", "'").replace("‘", "'")
    lowered = re.sub(r"\b(?:just )?for me\b|\bmyself\b", " yourself ", lowered)   # the manual says "for yourself"
    return [_stem(w) for w in _WORD.findall(lowered) if w not in _SKIP and len(w) > 1]


def is_how_to(text: str) -> bool:
    return bool(_HOW_TO.search(str(text).replace("’", "'")))


def _plain(text: str) -> str:
    """The manual's markdown, as the Cricket panel shows plain text."""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
    return text.replace("`", "")


@dataclass
class Found:
    piece: "Piece"
    also: str = ""                 # another section that answers about as well


@dataclass
class Tie:
    """Two sections answer about as well and in different words: the Cricket asks which one is meant
    (modules/question_chooser.py) instead of guessing. ``scores`` are their match scores."""
    titles: Tuple[str, str]
    scores: Tuple[float, float]


@dataclass
class Piece:
    """One thing the Cricket can hand over: a whole section, or one line of its "If something goes wrong"."""
    title: str
    kind: str                      # "section" or "trouble"
    text: str                      # the manual's own words, plain
    weighted: Dict[str, float] = field(default_factory=dict)
    message: str = ""              # for "trouble": the quoted message on screen, if the line names one
    more: bool = False             # "section": parts left out for length


def read_manual(markdown: str) -> List[Piece]:
    pieces: List[Piece] = []
    for chunk in re.split(r"(?m)^## ", markdown)[1:]:
        title, _, body = chunk.partition("\n")
        title = title.strip()
        parts: Dict[str, str] = {}
        prose: List[str] = []          # a section written without the three headings: its plain paragraphs
        current = ""
        checked = False
        for line in body.split("\n"):
            head = re.match(r"^\*\*(How to reach it|How to use it|If something goes wrong)\*\*\s*$", line.strip())
            if head:
                current = head.group(1)
                continue
            if line.startswith("**Checked:**") or line.startswith("*Submitted") or line.startswith("*Changed") \
                    or line.strip() == "---":
                current = ""
                checked = line.startswith("**Checked:**") or checked
                continue
            if current:
                parts[current] = parts.get(current, "") + line + "\n"
            elif line.strip() and not line.startswith("#") and not checked:
                prose.append(line.strip())
        reach = parts.get("How to reach it", "").strip()
        use = [b.strip() for b in re.split(r"(?m)^- ", parts.get("How to use it", "")) if b.strip()]
        if not reach and not use and prose:
            # written as plain paragraphs (other contributors' entries): the first says how to get there
            reach, use = prose[0], [line[2:] if line.startswith("- ") else line for line in prose[1:]]
        if not reach and not use:
            continue
        text, more = _section_text(title, reach, use)
        weighted: Dict[str, float] = {}
        for source, weight in ((title, 3.0), (reach, 1.0), (" ".join(use), 1.0)):
            for w in words_of(source):
                weighted[w] = max(weighted.get(w, 0.0), weight)
        pieces.append(Piece(title, "section", text, weighted, more=more))
        for bullet in re.split(r"(?m)^- ", parts.get("If something goes wrong", "")):
            bullet = bullet.strip()
            if not bullet:
                continue
            symptom = re.match(r"^\*\*(.+?)\*\*", bullet)
            said = symptom.group(1) if symptom else ""
            quoted = re.search(r"[“\"](.+?)[”\"]", said)
            weighted = {}
            for source, weight in ((said, 3.0), (bullet[len(symptom.group(0)) if symptom else 0:], 1.0), (title, 1.0)):
                for w in words_of(source):
                    weighted[w] = max(weighted.get(w, 0.0), weight)
            pieces.append(Piece(title, "trouble", _plain(bullet), weighted, message=quoted.group(1) if quoted else ""))
    return pieces


def _section_text(title: str, reach: str, use: Sequence[str]) -> Tuple[str, bool]:
    lines = [_plain(" ".join(reach.split()))] if reach else []
    more = False
    for bullet in use:
        line = "• " + _plain(" ".join(bullet.split()))
        if len("\n".join(lines + [line])) > MAX_LENGTH - 200:
            more = True
            break
        lines.append(line)
    return "\n".join(lines), more


class CricketManual:
    """Finds the piece of the manual that answers a question. Re-reads the manual when the file changes."""

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path or os.environ.get("PUBCAST_MANUAL") or ROOT / "USER_MANUAL.md")
        self._stamp: Optional[float] = None
        self.pieces: List[Piece] = []
        self._idf: Dict[str, float] = {}
        self._tie: Optional[Tie] = None

    def _load(self) -> None:
        try:
            stamp = self.path.stat().st_mtime
        except OSError:
            self.pieces, self._idf, self._stamp = [], {}, None
            return
        if stamp == self._stamp:
            return
        self.pieces = read_manual(self.path.read_text(encoding="utf-8"))
        sections = [p for p in self.pieces if p.kind == "section"]
        count = max(len(sections), 1)
        seen: Dict[str, int] = {}
        for piece in sections:
            for w in piece.weighted:
                seen[w] = seen.get(w, 0) + 1
        self._idf = {w: math.log(1 + count / n) for w, n in seen.items()}
        self._stamp = stamp

    @property
    def available(self) -> bool:
        self._load()
        return bool(self.pieces)

    def find(self, question: str, skip: Optional[Callable[[str], bool]] = None) -> Optional[Found]:
        """The best piece, or None when the manual has no clear answer (then a person answers, as before).
        ``skip(title)`` leaves out entries that must not be offered, such as one that did not get this person there
        before (modules/person_cases.py)."""
        found, _ = self.find_or_tie(question, skip)
        return found

    def find_or_tie(self, question: str, skip: Optional[Callable[[str], bool]] = None) -> Tuple[Optional[Found], Optional[Tie]]:
        """As find, and when there is no answer because two sections answer about as well, the two of them."""
        self._tie: Optional[Tie] = None
        found = self._find(question, skip)
        return found, (None if found is not None else self._tie)

    def _find(self, question: str, skip: Optional[Callable[[str], bool]] = None) -> Optional[Found]:
        self._load()
        pieces = [p for p in self.pieces if not (skip and skip(p.title))]
        if not pieces:
            return None
        asked = list(dict.fromkeys(words_of(question)))
        if not asked:
            return None
        # A message the person is looking at, quoted back nearly whole, is the surest match there is.
        for piece in pieces:
            if piece.message:
                said = set(words_of(piece.message))
                if len(said) >= 2 and len(said & set(asked)) >= max(2, math.ceil(len(said) * 0.75)):
                    return Found(piece)
        if not is_how_to(question):
            return None
        troubled = bool(_TROUBLE.search(str(question).replace("\u2019", "'")))
        rare = 1.0 + math.log(1 + len(self.pieces))       # a word no section uses
        scored: List[Tuple[float, int, Piece]] = []
        for index, piece in enumerate(pieces):
            hits = [w for w in asked if w in piece.weighted]
            # it must share a word with the title, or with what is on screen for a "goes wrong" line
            if not hits or max(piece.weighted[w] for w in hits) < 3.0:
                continue
            if len(asked) == 1 and piece.weighted[hits[0]] < 3.0:
                continue
            score = sum(self._idf.get(w, rare) * piece.weighted[w] for w in hits)
            if piece.kind == "trouble":
                score *= 0.9 if troubled else 0.5             # "how do I" wants the section, "it won't" the fix
            scored.append((score, -index, piece))
        if not troubled:                                      # nothing is wrong: the whole entry first
            whole = self._choose([x for x in scored if x[2].kind == "section"], asked, rare)
            if whole:
                return whole
        return self._choose(scored, asked, rare)

    def _choose(self, scored: List[Tuple[float, int, "Piece"]], asked: List[str], rare: float) -> Optional[Found]:
        if not scored:
            return None
        scored = sorted(scored, key=lambda x: (x[0], x[1]), reverse=True)
        best_score, _, best = scored[0]
        found = [w for w in asked if w in best.weighted]
        covered = sum(self._idf.get(w, rare) for w in found)
        wanted = sum(self._idf.get(w, rare) for w in asked)
        if covered < 0.6 * wanted or len(found) < min(2, len(asked)):
            return None
        rival = next(((sc, p) for sc, _, p in scored[1:] if p.title != best.title), None)
        if rival and best_score < 1.2 * rival[0]:
            # Two sections answer about as well. Hand over the first and name the other, if it uses the same words.
            if rival[1].kind == "section" and best.kind == "section" and set(found) <= set(rival[1].weighted):
                return Found(best, also=rival[1].title)
            self._tie = Tie((best.title, rival[1].title), (best_score, rival[0]))
            return None
        return Found(best)

    def entry(self, title: str) -> Optional["Piece"]:
        """The entry with this title (a section before a "goes wrong" line), or None."""
        self._load()
        named = [p for p in self.pieces if p.title == title]
        return next((p for p in named if p.kind == "section"), named[0] if named else None)

    def answer_with(self, title: str, seed: str = "", voice: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, str]]:
        """The Cricket's answer from one named entry: used once a person has said which of two entries they meant."""
        piece = self.entry(title)
        return None if piece is None else self._say(Found(piece), seed or title, voice)

    def answer(self, question: str, seed: str = "", voice: Optional[Dict[str, Any]] = None,
               skip: Optional[Callable[[str], bool]] = None) -> Optional[Dict[str, str]]:
        """What the Cricket says, or None. `seed` picks the opening line so it isn't the same every time. `voice` is
        the person's own Cricket's lines (``openers``, ``openers_for_a_message``, ``closer``, from its cartridge);
        without it, the lines above."""
        found = self.find(question, skip)
        if found is None:
            return None
        return self._say(found, seed or question, voice)

    def _say(self, found: Found, seed: str, voice: Optional[Dict[str, Any]]) -> Dict[str, str]:
        piece = found.piece
        voice = voice or {}
        openers = tuple(voice.get("openers") or OPENERS)
        for_message = tuple(voice.get("openers_for_a_message") or OPENERS_FOR_A_MESSAGE)
        closer = str(voice.get("closer") or CLOSER)
        pick = sum(map(ord, seed))
        if piece.kind == "trouble":
            words = (f"{for_message[pick % len(for_message)]} "
                     f"It's in the manual under “{piece.title}”:\n\n{piece.text}\n\n{closer}")
        else:
            words = f"{openers[pick % len(openers)]} It's in the manual under “{piece.title}”:\n\n{piece.text}"
            if piece.more:
                words += "\n\n" + MORE.format(title=piece.title)
            if found.also:
                words += "\n" + ALSO.format(title=found.also)
            words += "\n\n" + closer
        return {"text": words, "title": piece.title, "kind": piece.kind, "also": found.also}
