"""modules/peq_observer.py

PEQ watches the chat. Nothing hands it chat.

Owner's design (2026-12-01): everything that runs off the chat should be able to
observe the chat that is happening, go back through it, read it live, keep its own
side notes and do its own tasks for its own role. This module is PEQ's side of that.

WHAT IT WATCHES (read-only; it never writes to these files)
  data/logs/<room>.jsonl                   every room's saved chat (hub.py)
  data/pub_partner_chat/<session>_<user>   the Alex/Jeremy chat route (pub_partner_chat.py)
  data/pubpartner/sessions/<user>/<session>_turns.jsonl
                                           the PubPartner page itself (pubpartner_core.py). Its turn log
                                           holds a pointer and SHA-256, not the words; the exact words are
                                           read from data/pubpartner/verbatim/<user>/<session>/<source>.utf8
                                           and used only when their SHA-256 matches. (Added 2026-12-02: a
                                           live run with Alex found PEQ had never seen the PubPartner page,
                                           because only the two sources above were watched.)
  A line that reaches two of these (the Alex/Jeremy route also goes through the PubPartner core,
  which writes the turn log) is read once.

WHAT IT DOES FOR ITS OWN ROLE
  * Reads each new line from a person as it is saved and gives PEQ the line, the
    person's recent earlier lines, and that person's own usual (baseline).
  * Goes back in the chat when it starts: the last lines of each file are read
    to build history and a usual, WITHOUT assessing them again. Nothing is replayed.
  * Keeps its own notes, one private folder per person under data/peq/people/:
    state.json (their usual) and notes.jsonl (what PEQ concluded, as the thin
    PEQSignal only; no PEQ internals and no chat text).

WHAT IT NEVER DOES
  * It never reads a character's lines as a person's state: assistant lines,
    system lines and the bots the host names in ``skip_user`` are ignored.
  * It never touches BlackBox (PEQ's data boundary forbids it) and never writes to chat.
  * It never invents telemetry. Typing speed, voice and face stay missing until a
    consented source supplies them; message gaps are NOT turned into typing speed.
  * It never raises into the host. A failure is logged and the loop carries on.

"A person's usual" is built from two measurements, defined exactly as PEQ's own
ObservationExtractor defines them (a test keeps the two from drifting apart):
capitalization_ratio and punctuation_intensity. A usual is only handed to PEQ once it
has ``min_samples`` lines behind it: everybody starts neutral.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import os
import re
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable, Deque, Dict, List, Optional

logger = logging.getLogger("pubcast.peq_observer")

ROOM_LOGS = "logs"
ALEX_CHAT = "pub_partner_chat"
PAGE_SESSIONS = ("pubpartner", "sessions")    # <user>/<session>_turns.jsonl
PAGE_VERBATIM = ("pubpartner", "verbatim")    # <user>/<session>/<source_id>.utf8
TURNS_SUFFIX = "_turns.jsonl"
SAME_LINE_SECONDS = 60.0  # the same person's same words from two sources within this window are one line
_SOURCE_ID = re.compile(r"^[A-Za-z0-9_.-]{1,120}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
NOTES_ROOT = ("peq", "people")

# Reading limits: a corrupt or hostile file can never make the watcher read without bound.
MAX_READ_BYTES = 1_048_576
BACKFILL_BYTES = 262_144
MAX_TEXT_CHARS = 4000
MAX_OPEN_QUESTIONS = 3   # questions PEQ keeps open per person at once
MAX_WAIT_LINES = 3        # a question that later lines have not answered by then is closed as unresolved
USUAL_CAP = 200          # after this many lines the usual follows the person (moving average)
NOTES_KEEP = 1000        # notes.jsonl is trimmed to this many lines when it passes twice this

_OFF = {"0", "off", "false", "no"}


def enabled() -> bool:
    """On unless PUBCAST_PEQ_OBSERVER is 0, off, false or no. Off puts back the older chat hook."""
    return os.environ.get("PUBCAST_PEQ_OBSERVER", "").strip().lower() not in _OFF


# ── measurements: identical definitions to cre_eq.engine.ObservationExtractor ─────────────────────

def caps_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(c.isupper() for c in letters) / len(letters)


def punctuation_intensity(text: str) -> float:
    if not text:
        return 0.0
    return min(1.0, sum(c in "!?" for c in text) / max(len(text.split()), 1))


def measure(text: str) -> Dict[str, float]:
    return {
        "capitalization_ratio": round(caps_ratio(text), 4),
        "punctuation_intensity": round(punctuation_intensity(text), 4),
        "avg_message_words": float(len(text.split())),
    }


@dataclass
class _Usual:
    """A running mean that follows the person once it has USUAL_CAP lines behind it."""
    n: int = 0
    mean: float = 0.0

    def update(self, value: float) -> None:
        if not math.isfinite(value):
            return
        self.n = min(self.n + 1, USUAL_CAP)
        self.mean += (value - self.mean) / self.n

    def to_dict(self) -> Dict[str, float]:
        return {"n": self.n, "mean": self.mean}

    @classmethod
    def from_dict(cls, data: Any) -> "_Usual":
        try:
            n, mean = int(data["n"]), float(data["mean"])
        except (KeyError, TypeError, ValueError):
            return cls()
        if n < 0 or not math.isfinite(mean):
            return cls()
        return cls(n=min(n, USUAL_CAP), mean=mean)


@dataclass
class _Person:
    history: Deque[str]
    usual: Dict[str, _Usual] = field(default_factory=dict)
    lines_seen: int = 0
    restored: bool = False     # True when the usual came from this person's saved notes
    times: Deque[float] = field(default_factory=lambda: deque(maxlen=12))   # when their recent lines were saved
    open_questions: List[Dict[str, Any]] = field(default_factory=list)       # what PEQ is still waiting to learn

    def baseline(self, min_samples: int) -> Dict[str, float]:
        """The person's usual, or nothing at all while it is still warming up."""
        if self.lines_seen < min_samples:
            return {}
        return {name: u.mean for name, u in self.usual.items() if u.n >= min_samples}

    def learn(self, text: str, t: Optional[float] = None) -> None:
        for name, value in measure(text).items():
            self.usual.setdefault(name, _Usual()).update(value)
        self.lines_seen += 1
        self.history.append(text)
        if t is not None and math.isfinite(t):
            self.times.append(float(t))


@dataclass(frozen=True)
class Turn:
    subject_id: str
    text: str
    t: float
    source: str       # "room_log" | "pub_partner" | "pubpartner_page"
    room: str


class _Tail:
    __slots__ = ("path", "offset", "partial")

    def __init__(self, path: Path, offset: int) -> None:
        self.path, self.offset, self.partial = path, offset, b""


def person_folder(subject_id: str) -> str:
    """A folder name that is safe on every system and does not spell out the person's id."""
    return hashlib.sha256(str(subject_id).encode("utf-8")).hexdigest()[:16]


class PEQObserver:
    def __init__(self, data_dir: Path | str, broker: Any, *,
                 skip_user: Optional[Callable[[str], bool]] = None,
                 poll_seconds: float = 1.0, history_lines: int = 12,
                 min_samples: int = 8, backfill_lines: int = 200) -> None:
        self.data_dir = Path(data_dir)
        self.broker = broker
        self.skip_user = skip_user
        self.poll_seconds = max(0.05, float(poll_seconds))
        self.history_lines = max(1, int(history_lines))
        self.min_samples = max(1, int(min_samples))
        self.backfill_lines = max(0, int(backfill_lines))
        self._tails: Dict[Path, _Tail] = {}
        self._people: Dict[str, _Person] = {}
        # (person, sha256 of the words) -> (time, source): so a line saved by two routes is read once.
        self._seen: Dict[tuple, tuple] = {}
        self._task: Optional[asyncio.Task] = None
        self._stop = asyncio.Event()
        self._started = False
        self.skipped_lines = 0     # unreadable lines, counted so a damaged file is visible

    # ── going back: history and notes other parts can read ───────────────────────────────────────
    def recent(self, subject_id: str, n: Optional[int] = None) -> List[str]:
        person = self._people.get(str(subject_id))
        lines = list(person.history) if person else []
        return lines if n is None else lines[-max(0, int(n)):]

    def notes(self, subject_id: str, n: int = 50) -> List[Dict[str, Any]]:
        path = self._folder(subject_id) / "notes.jsonl"
        try:
            rows = path.read_text(encoding="utf-8").splitlines()[-max(0, int(n)):]
        except OSError:
            return []
        out: List[Dict[str, Any]] = []
        for row in rows:
            try:
                value = json.loads(row)
            except ValueError:
                continue
            if isinstance(value, dict):
                out.append(value)
        return out

    # ── lifecycle ────────────────────────────────────────────────────────────────────────────────
    def start(self) -> None:
        """Go back through the saved chat once, then watch it. Call from a running event loop."""
        if self._task is not None:
            return
        self._stop = asyncio.Event()
        self._prime()
        self._task = asyncio.get_running_loop().create_task(self._run(), name="peq-observer")

    async def stop(self) -> None:
        self._stop.set()
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass

    async def _run(self) -> None:
        while not self._stop.is_set():
            try:
                await self.scan_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("PEQ observer scan failed; carrying on")
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.poll_seconds)
            except asyncio.TimeoutError:
                pass

    # ── one pass ─────────────────────────────────────────────────────────────────────────────────
    async def scan_once(self) -> int:
        """Read what has been saved since last time and let PEQ assess each new line. Returns how many."""
        turns = await asyncio.to_thread(self._read_new)
        for turn in turns:
            await self._assess(turn)
        return len(turns)

    @staticmethod
    def _signs_module() -> Any:
        try:
            from modules.peq import signs
            return signs
        except Exception:
            logger.exception("PEQ observer: the sign detector could not be loaded; reading without follow-ups")
            return None

    def _follow_up(self, person: _Person, turn: Turn, baseline: Dict[str, float]) -> Dict[str, Any]:
        """Read this line as the answer to anything PEQ left open, then note what this line shows and what to watch next."""
        import uuid
        from types import SimpleNamespace
        out: Dict[str, Any] = {"tests": [], "signs": [], "opened": [], "resolved": [], "expired": []}
        signs = self._signs_module()
        if signs is None:
            return out
        words_now = len(turn.text.split())
        usual_words = baseline.get("avg_message_words")
        still_open: List[Dict[str, Any]] = []
        for q in person.open_questions:
            result = signs.resolve_followup(q["check"], text=turn.text, words_now=words_now,
                                            words_at_open=int(q.get("words_at_open") or 0), usual_words=usual_words)
            if result:
                out["tests"].append({"test_id": str(q["qid"]), **result})
                out["resolved"].append({"check": q["check"], "result": result["result"],
                                        "observation": result["observation"]})
                continue
            q["waiting"] = int(q.get("waiting") or 0) + 1
            if q["waiting"] >= MAX_WAIT_LINES:
                out["expired"].append({"check": q["check"]})
            else:
                still_open.append(q)
        person.open_questions = still_open
        context = {"recent_times": list(person.times), "observed_at": turn.t}
        found = signs.detect_signs(turn.text, list(person.history), SimpleNamespace(**baseline) if baseline else None, context)
        for sign in found:
            out["signs"].append(sign.to_note())
            fu = sign.followup
            if fu and len(person.open_questions) < MAX_OPEN_QUESTIONS \
                    and all(q["check"] != fu.check for q in person.open_questions):
                person.open_questions.append({"qid": f"fu_{uuid.uuid4().hex[:8]}", "check": fu.check,
                                              "sign": sign.sign_id, "opened_t": turn.t,
                                              "words_at_open": words_now, "waiting": 0})
                out["opened"].append({"check": fu.check, "question": fu.question, "competing": list(fu.competing)})
        return out

    async def _assess(self, turn: Turn) -> None:
        person = self._person(turn.subject_id)
        baseline = person.baseline(self.min_samples)
        detail: Dict[str, Any] = {"tests": [], "signs": [], "opened": [], "resolved": [], "expired": []}
        try:
            detail = self._follow_up(person, turn, baseline)
        except Exception:
            logger.exception("PEQ observer could not follow up for %s", person_folder(turn.subject_id))
        try:
            from modules.peq_broker import PEQObservation
            obs = PEQObservation(
                subject_id=turn.subject_id,
                source=f"observer:{turn.source}",
                text=turn.text[:MAX_TEXT_CHARS],
                recent_text=[line[:MAX_TEXT_CHARS] for line in person.history],
                baseline=baseline,
                context={"room": turn.room, "observed_at": turn.t, "recent_times": list(person.times)},
                tests=detail["tests"],
            )
            signal = await self.broker.submit(obs)
        except Exception:
            logger.exception("PEQ observer could not assess a line for %s", person_folder(turn.subject_id))
            signal = None
        # Learn AFTER assessing: a line is compared with the person's usual, not with itself.
        person.learn(turn.text, turn.t)
        await asyncio.to_thread(self._save, turn, person, signal, bool(baseline), detail)

    # ── reading the saved chat ───────────────────────────────────────────────────────────────────
    def _sources(self) -> List[Path]:
        found: List[Path] = []
        for folder in (ROOM_LOGS, ALEX_CHAT):
            try:
                found.extend(sorted((self.data_dir / folder).glob("*.jsonl")))
            except OSError:
                continue
        try:
            found.extend(sorted(self.data_dir.joinpath(*PAGE_SESSIONS).glob("*/*" + TURNS_SUFFIX)))
        except OSError:
            pass
        return found

    def _is_page_log(self, path: Path) -> bool:
        return path.name.endswith(TURNS_SUFFIX) and path.parent.parent == self.data_dir.joinpath(*PAGE_SESSIONS)

    def _page_words(self, path: Path, source: Any) -> Optional[str]:
        """The person's exact words for one PubPartner page turn, from the verbatim vault, or None.

        Used only when the stored bytes match the SHA-256 the turn log recorded. The vault's "kind" label is
        NOT used to decide: on 2026-12-02 the core filed ordinary lines sent as messages ("let me think about
        it", "class was rough today") as code or lyrics. A pasted text longer than a chat line is passed over,
        as it is everywhere else this watcher reads."""
        if not isinstance(source, dict):
            return None
        source_id = str(source.get("id") or "")
        expected = str(source.get("raw_sha256") or source.get("sha256") or "").lower()
        if not _SOURCE_ID.fullmatch(source_id) or not _SHA256.fullmatch(expected):
            return None
        session_folder = path.name[: -len(TURNS_SUFFIX)]
        raw_path = self.data_dir.joinpath(*PAGE_VERBATIM, path.parent.name, session_folder, source_id + ".utf8")
        try:
            with raw_path.open("rb") as handle:
                data = handle.read(MAX_TEXT_CHARS * 4 + 1)
        except OSError:
            return None
        if len(data) > MAX_TEXT_CHARS * 4:
            return None                                   # a pasted document, not a chat line
        if hashlib.sha256(data).hexdigest() != expected:
            self.skipped_lines += 1
            return None
        text = data.decode("utf-8", errors="replace")
        return text if len(text) <= MAX_TEXT_CHARS else None

    def _already_read(self, turn: "Turn") -> bool:
        """True when the same person's same words arrived from a different source moments ago."""
        key = (turn.subject_id, hashlib.sha256(turn.text.encode("utf-8")).hexdigest())
        previous = self._seen.get(key)
        self._seen[key] = (turn.t, turn.source)
        if len(self._seen) > 4096:                        # keep it small: drop the oldest half
            for old in sorted(self._seen, key=lambda k: self._seen[k][0])[:2048]:
                self._seen.pop(old, None)
        return bool(previous and previous[1] != turn.source and abs(previous[0] - turn.t) <= SAME_LINE_SECONDS)

    def _prime(self) -> None:
        """Go back in the chat: build history and each person's usual. Assesses nothing."""
        for path in self._sources():
            try:
                size = path.stat().st_size
            except OSError:
                continue
            for turn in self._backfill(path, size):
                person = self._person(turn.subject_id)
                if person.restored:
                    person.history.append(turn.text)    # their usual already counts these lines; only remember them
                    person.times.append(turn.t)
                else:
                    person.learn(turn.text, turn.t)
            self._tails[path] = _Tail(path, size)

    def _backfill(self, path: Path, size: int) -> List[Turn]:
        if self.backfill_lines <= 0 or size <= 0:
            return []
        start = max(0, size - BACKFILL_BYTES)
        try:
            with path.open("rb") as handle:
                handle.seek(start)
                data = handle.read(size - start)
        except OSError:
            return []
        lines = data.split(b"\n")
        if start > 0:
            lines = lines[1:]           # the first piece may start mid-line
        turns = [t for t in (self._parse(path, raw) for raw in lines[-self.backfill_lines:]) if t is not None]
        return [t for t in turns if not self._already_read(t)]

    def _read_new(self) -> List[Turn]:
        turns: List[Turn] = []
        for path in self._sources():
            tail = self._tails.get(path)
            if tail is None:
                tail = self._tails[path] = _Tail(path, 0)     # a file that appeared after start is all new
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size < tail.offset:                           # truncated or replaced: start over, drop any half line
                tail.offset, tail.partial = 0, b""
            if size == tail.offset:
                continue
            try:
                with path.open("rb") as handle:
                    handle.seek(tail.offset)
                    chunk = handle.read(min(size - tail.offset, MAX_READ_BYTES))
            except OSError:
                continue
            tail.offset += len(chunk)
            data = tail.partial + chunk
            pieces = data.split(b"\n")
            tail.partial = pieces.pop()                      # last piece is a half-written line until its newline arrives
            for raw in pieces:
                turn = self._parse(path, raw)
                if turn is not None:
                    turns.append(turn)
        turns.sort(key=lambda t: t.t)
        return [t for t in turns if not self._already_read(t)]

    def _parse(self, path: Path, raw: bytes) -> Optional[Turn]:
        raw = raw.strip()
        if not raw:
            return None
        try:
            entry = json.loads(raw.decode("utf-8", errors="replace"))
        except ValueError:
            self.skipped_lines += 1
            return None
        if not isinstance(entry, dict):
            self.skipped_lines += 1
            return None
        kind = "page" if self._is_page_log(path) else path.parent.name
        try:
            if kind == "page":
                # The PubPartner page: one row per turn the person sent. Its words come from the vault.
                bridge = entry.get("alex_bridge") if isinstance(entry.get("alex_bridge"), dict) else {}
                fcp = entry.get("fcp1") if isinstance(entry.get("fcp1"), dict) else {}
                person = fcp.get("u") if isinstance(fcp.get("u"), dict) else {}
                uid = str(bridge.get("user_id") or person.get("id") or path.parent.name)
                receipt = entry.get("receipt") if isinstance(entry.get("receipt"), dict) else {}
                stamp = receipt.get("ts")
                if stamp is None:
                    match = re.match(r"^turn_(\d{10,16})_", str(entry.get("turn_id") or ""))
                    stamp = int(match.group(1)) / 1000.0 if match else time.time()
                t = float(stamp)
                text = self._page_words(path, entry.get("source"))
                room, source = "pubpartner", "pubpartner_page"
            elif kind == ROOM_LOGS:
                if entry.get("system"):
                    return None
                uid, text, t = str(entry.get("user_id") or ""), entry.get("text"), float(entry.get("t") or time.time())
                room, source = str(entry.get("room") or path.stem), "room_log"
            elif kind == ALEX_CHAT:
                if entry.get("direction") != "user":
                    return None                              # a character's own lines are never a person's state
                # user_id is written by pub_partner_chat; older lines have none, so the file name stands in.
                uid = str(entry.get("user_id") or path.stem)
                text, t = entry.get("message"), float(entry.get("ts") or time.time())
                room, source = "pub_partner", "pub_partner"
            else:
                return None
        except (TypeError, ValueError):
            self.skipped_lines += 1
            return None
        if not uid or not isinstance(text, str) or not text.strip() or not math.isfinite(t):
            return None
        if self.skip_user is not None:
            try:
                if self.skip_user(uid):
                    return None
            except Exception:
                logger.debug("skip_user raised for a line; reading it", exc_info=True)
        return Turn(subject_id=uid, text=text, t=t, source=source, room=room)

    # ── PEQ's own notes ──────────────────────────────────────────────────────────────────────────
    def _person(self, subject_id: str) -> _Person:
        subject_id = str(subject_id)
        person = self._people.get(subject_id)
        if person is None:
            person = _Person(history=deque(maxlen=self.history_lines))
            saved = self._load(subject_id)
            if saved is not None:
                person.usual = {k: _Usual.from_dict(v) for k, v in (saved.get("usual") or {}).items() if isinstance(v, dict)}
                seen = saved.get("lines_seen")
                person.lines_seen = max(0, int(seen)) if isinstance(seen, (int, float)) and math.isfinite(seen) else 0
                person.restored = True
                person.open_questions = [q for q in (saved.get("open_questions") or []) if isinstance(q, dict) and q.get("check")][:MAX_OPEN_QUESTIONS]
            self._people[subject_id] = person
        return person

    def _folder(self, subject_id: str) -> Path:
        return self.data_dir.joinpath(*NOTES_ROOT, person_folder(subject_id))

    def _load(self, subject_id: str) -> Optional[Dict[str, Any]]:
        try:
            value = json.loads((self._folder(subject_id) / "state.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return value if isinstance(value, dict) else None

    def _save(self, turn: Turn, person: _Person, signal: Any, used_usual: bool,
              detail: Optional[Dict[str, Any]] = None) -> None:
        folder = self._folder(turn.subject_id)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            state = {"schema": "pubcast.peq_observer.person.v1", "lines_seen": person.lines_seen,
                     "usual": {k: u.to_dict() for k, u in person.usual.items()},
                     "open_questions": person.open_questions, "updated_at": time.time()}
            tmp = folder / "state.json.tmp"
            tmp.write_text(json.dumps(state, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, folder / "state.json")
            note: Dict[str, Any] = {"t": turn.t, "source": turn.source, "room": turn.room,
                                    "usual_used": used_usual, "lines_seen": person.lines_seen}
            for key in ("signs", "opened", "resolved", "expired"):
                if detail and detail.get(key):
                    note[key] = detail[key]            # what was seen and what PEQ is watching; never the chat text
            if signal is not None:
                note.update({"care_level": signal.care_level, "posture": signal.response_posture,
                             "confidence": signal.confidence, "uncertain": signal.is_uncertain})
            path = folder / "notes.jsonl"
            with path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(note, separators=(",", ":")) + "\n")
            if person.lines_seen % 50 == 0:
                self._trim(path)
        except OSError:
            logger.exception("PEQ observer could not save its notes for %s", person_folder(turn.subject_id))

    @staticmethod
    def _trim(path: Path) -> None:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
            if len(lines) > 2 * NOTES_KEEP:
                tmp = path.with_suffix(".tmp")
                tmp.write_text("\n".join(lines[-NOTES_KEEP:]) + "\n", encoding="utf-8")
                os.replace(tmp, path)
        except OSError:
            pass
