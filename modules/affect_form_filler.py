"""affect_form_filler.py - a small local model fills Alex's reading form.

The form is situation_reading.FORM_INSTRUCTIONS: what happened, to whom, what the person says about
their own state, what they asked for, whether they corrected Alex. It asks for facts, not feelings;
the judging is done afterwards by plain code in situation_reading.SituationReader.

How the model is held to the form: llama.cpp grammar decoding (COMPACT_GRAMMAR), so every answer is the
compact form below, whose fixed fields can only take the allowed values. The model cannot write an
unknown kind, an unknown tone or a sentence where a yes or no belongs. Free text is at most 40 characters.

Optional by design (CLAUDE.md: no optional model dependency is installed at startup):
  - llama-cpp-python missing, the model file missing, or a checksum that does not match the registry
    means the filler reports itself unavailable, with the reason, and fill() returns None. The caller
    then has no meaning this turn, which situation_reading records as "meaning: unavailable".
  - Nothing here downloads anything.

Which model: the registry alias in PUBCAST_AFFECT_MODEL (default "gemma4-e2b", the owner's choice on 2026-11-30;
set PUBCAST_AFFECT_MODEL=llama3.2-3b, or any registered .gguf alias, to swap it), file in models/ or in
PUBCAST_MODELS_DIR. The file's SHA-256 must equal the registry's, checked once when the model loads.

Measured 2026-11-30 on a 2-core Linux cloud machine; see tools/alex_eq_testkit/AFFECT_V2_RESULTS_2026-11-30.txt.
Rearview Foresight - Feic Mo Chroi
"""
from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from companion_support.eq_foundation import EQ_READER_GUIDANCE
from modules import situation_reading as sr
from modules.model_registry import ROOT, ModelRegistryError, get_model

logger = logging.getLogger(__name__)

DEFAULT_ALIAS = "gemma4-e2b"
FORM_MAX_TOKENS = 90           # the compact form with two events fits inside this
_CACHE_LIMIT = 512

# The compact form. Same fields and the same allowed values as situation_reading's JSON form, written as
# short labelled lines, because on laptop-class cores every output token costs about a fifth of a second
# and JSON spends most of its tokens on punctuation and key names (measured 2026-11-30: 116 tokens and
# 27 s for one JSON form, against about 25 tokens for this). The grammar below holds the model to it.
#   E=nothing                      or  E=my dad died => loss,theirs,heavy,days; it worked => good_news,theirs,light,now
#                                  (their own words first, then what kind of thing it was: quoting first keeps a
#                                   small model on what was actually said, and gives the check something to test)
#   S=none,no                      what they say about their own state, and whether it was a full statement
#   T=plain                        tone
#   A=task,no                      what they ask for, and whether they asked for a service or number
#   L=no                           going over the same feared outcome again
#   C=no  or  C=yes:<what they say Alex got wrong>
#   U=none  or  U=<a name or thing that cannot be placed>
COMPACT_INSTRUCTIONS = """Read ONE message from a person, privately, for an assistant called Alex. You are not replying.
Answer only from what is written. Never decide what they feel. Fill in exactly these lines:
E= what HAPPENED that they tell about in this message: nothing, or up to two items, separated by ";".
   Each item: their own words (copied from the message, at most six words) => kind,whose,weight,when
   kind: loss, rupture, setback, threat, body_rest, body_food, body_other, irritant, good_news, other
   whose: theirs (their own life), someone_close (family, close friend), someone_else, fiction (a story,
   script, song or film), figure_of_speech ("this is killing me"), unclear
   weight: light, medium, heavy.  when: now, today, days, weeks, older, unknown
   Ordinary work, requests, opinions and plans are not things that happened: write E=nothing.
S= what they say about their OWN state: none, fine, not_fine or mixed; then yes if it was a full statement
   ("I'm fine", "I'm not okay") or no (a bare "ok" or "fine" as an answer, or nothing said).
T= tone: plain, joking, sarcastic, flat, heated, warm or unclear
A= what they ask for: none, task, information, to_be_heard, space or stop; then yes only if they asked for a
   service, a number, a professional or a referral, else no
L= yes if they are going over the same feared outcome again, else no
C= yes:<the reading of them they say is wrong> if they say Alex got them wrong, else no
U= a name or thing you cannot place, else none
Most messages are ordinary: E=nothing, S=none,no, C=no and U=none are the usual answers. Only write an item
for E when the message itself tells about something that happened. The examples below are made up; never
copy their words, only their form.

Examples:
Message: my grandmother passed away on sunday. i'm not really okay
E=grandmother passed away on sunday => loss,someone_close,heavy,days
S=not_fine,yes
T=plain
A=none,no
L=no
C=no
U=none
Message: ugh this printer is murdering me lol, ok what's on the list
E=printer is murdering me => irritant,figure_of_speech,light,now
S=none,no
T=joking
A=information,no
L=no
C=no
U=none
Message: can you move the standup to friday and send the notes
E=nothing
S=none,no
T=plain
A=task,no
L=no
C=no
U=none"""

_KINDS = " | ".join(f'"{k}"' for k in sr.EVENT_KINDS)
_WHOSE = " | ".join(f'"{k}"' for k in sr.WHOSE)
_WEIGHT = " | ".join(f'"{k}"' for k in sr.WEIGHT_WORDS)
_WHEN = " | ".join(f'"{k}"' for k in sr.WHEN_AGE_S)
_SELF = " | ".join(f'"{k}"' for k in sr.SELF_REPORTS)
_TONE = " | ".join(f'"{k}"' for k in sr.TONES)
_ASK = " | ".join(f'"{k}"' for k in sr.ASKED_FOR)
COMPACT_GRAMMAR = rf"""
root ::= "E=" ev "\nS=" self "," yn "\nT=" tone "\nA=" ask "," yn "\nL=" yn "\nC=" corr "\nU=" ref
ev ::= "nothing" | item ("; " item)?
item ::= quote " => " kind "," whose "," weight "," when
kind ::= {_KINDS}
whose ::= {_WHOSE}
weight ::= {_WEIGHT}
when ::= {_WHEN}
self ::= {_SELF}
tone ::= {_TONE}
ask ::= {_ASK}
yn ::= "yes" | "no"
corr ::= "no" | "yes:" text
ref ::= "none" | text
quote ::= [^;\n=>]{{1,48}}
text ::= [^;\n]{{1,40}}
"""


def compact_prompt(text: str, recent_turns: Optional[List[str]] = None,
                   rejected_readings: Optional[List[str]] = None) -> str:
    parts = [EQ_READER_GUIDANCE, COMPACT_INSTRUCTIONS]
    if rejected_readings:
        parts.append("This person has said these readings of them are wrong; do not use them: "
                     + "; ".join(rejected_readings[:8]))
    if recent_turns:
        parts.append("Their earlier messages, oldest first:\n" + "\n".join("- " + t for t in recent_turns[-6:]))
    parts.append("The message to read:\n" + (text or ""))
    return "\n\n".join(parts)


def parse_compact(answer: str) -> Optional[Dict[str, Any]]:
    """The compact answer as situation_reading's form dict, or None if it is not a compact answer."""
    lines = {}
    for line in (answer or "").splitlines():
        if len(line) > 2 and line[1] == "=":
            lines[line[0]] = line[2:].strip()
    if not all(k in lines for k in "ESTALCU"):
        return None
    events = []
    if lines["E"] != "nothing":
        for item in lines["E"].split(";"):
            summary, _, head = item.strip().partition(" => ")
            bits = head.split(",")
            if len(bits) == 4:
                events.append({"kind": bits[0], "whose": bits[1], "weight": bits[2], "when": bits[3],
                               "summary": summary.strip()})
    self_report, _, plain = lines["S"].partition(",")
    asked, _, resources = lines["A"].partition(",")
    corr = lines["C"]
    return {
        "events": events,
        "self_report": self_report, "self_report_plain": plain == "yes",
        "tone": lines["T"], "asked_for": asked, "asked_for_resources": resources == "yes",
        "worry_loop": lines["L"] == "yes",
        "correction": {"present": corr.startswith("yes"), "rejected": corr[4:].strip() if corr.startswith("yes") else "",
                       "stated_instead": ""},
        "unclear_referent": "" if lines["U"] == "none" else lines["U"],
        "alternatives": [], "would_change_my_mind": "",
    }


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def models_dir() -> Path:
    override = os.getenv("PUBCAST_MODELS_DIR", "").strip()
    return Path(override).expanduser() if override else ROOT / "models"


class FormFiller:
    """Loads one local model lazily and fills the reading form with it. Thread-safe; one load per process."""

    def __init__(self, alias: Optional[str] = None, model_path: Optional[Path] = None, n_threads: int = 0) -> None:
        self.alias = (alias or os.getenv("PUBCAST_AFFECT_MODEL", "") or DEFAULT_ALIAS).strip().lower()
        self._explicit_path = Path(model_path) if model_path else None
        self.n_threads = n_threads
        self._llm = None
        self._grammar = None
        self._lock = threading.Lock()
        self._cache: Dict[str, Optional[Dict[str, Any]]] = {}
        self.unavailable_reason: Optional[str] = None
        self.last_seconds: Optional[float] = None
        self.calls = 0

    # -- loading -------------------------------------------------------------------------------------
    def _load(self) -> bool:
        if self._llm is not None:
            return True
        if self.unavailable_reason is not None:
            return False
        try:
            spec = get_model(self.alias)
        except ModelRegistryError as exc:
            self.unavailable_reason = str(exc)
            return False
        if spec.runtime != "launcher" or not spec.sha256:
            self.unavailable_reason = f"{spec.alias}: needs a local .gguf file with a checksum in the registry"
            return False
        path = self._explicit_path or models_dir() / spec.file
        if not path.is_file():
            self.unavailable_reason = f"{spec.alias}: model file not found at {path}"
            return False
        try:
            from llama_cpp import Llama, LlamaGrammar  # optional dependency
        except ImportError:
            self.unavailable_reason = "llama-cpp-python is not installed (pip install llama-cpp-python)"
            return False
        digest = _sha256(path)
        if digest != spec.sha256:
            self.unavailable_reason = f"{spec.alias}: checksum of {path.name} does not match the registry"
            return False
        self._grammar = LlamaGrammar.from_string(COMPACT_GRAMMAR, verbose=False)
        self._llm = Llama(model_path=str(path), n_ctx=min(spec.context_tokens, 4096),
                          n_threads=self.n_threads or None, verbose=False, seed=0)
        self.spec = spec
        logger.info("affect form filler loaded %s", spec.alias)
        return True

    def _launcher_url(self) -> str:
        if self._explicit_path is not None:
            return ""
        from .local_model_config import configured_url
        from .model_registry import launcher_model
        try:
            return configured_url() if launcher_model().alias == self.alias else ""
        except (ValueError, ModelRegistryError):
            return ""

    def _fill_on_launcher(self, url: str, prompt: str) -> Optional[Dict[str, Any]]:
        """Share the verified loopback model rather than loading another 2.8 GB copy."""
        import httpx
        from .local_model_config import local_api_key
        try:
            with httpx.Client(timeout=35, trust_env=False, follow_redirects=False) as client:
                response = client.post(f"{url}/chat/completions",
                    headers={"Authorization": "Bearer " + local_api_key(url)},
                    json={"model": self.alias, "messages": [{"role": "user", "content": prompt}],
                          "temperature": 0, "max_tokens": FORM_MAX_TOKENS, "grammar": COMPACT_GRAMMAR})
                response.raise_for_status()
                answer = response.json()["choices"][0]["message"]["content"]
            form = parse_compact(answer) if isinstance(answer, str) else None
            self.unavailable_reason = None if form is not None else "local launcher returned no valid reading form"
            self.last_raw = answer
            return form
        except (httpx.HTTPError, ValueError, IndexError, TypeError, KeyError):
            self.unavailable_reason = "local launcher did not answer the reading form"
            return None

    @property
    def available(self) -> bool:
        with self._lock:
            return self._load()

    # -- filling -------------------------------------------------------------------------------------
    def fill(self, text: str, recent_turns: Optional[List[str]] = None,
             rejected_readings: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
        """The filled form for one message (situation_reading's dict), or None when no model can run or
        the answer could not be read. Same prompt, same answer: answers are cached; decoding is greedy."""
        prompt = compact_prompt(text, recent_turns=recent_turns, rejected_readings=rejected_readings)
        with self._lock:
            if prompt in self._cache:
                return self._cache[prompt]
            launcher = self._launcher_url()
            if launcher:
                t0 = time.time()
                form = self._fill_on_launcher(launcher, prompt)
                self.last_seconds = round(time.time() - t0, 2)
                self.calls += 1
                if form is not None:
                    if len(self._cache) >= _CACHE_LIMIT:
                        self._cache.pop(next(iter(self._cache)))
                    self._cache[prompt] = form
                return form
            if not self._load():
                return None
            t0 = time.time()
            try:
                out = self._llm.create_chat_completion(
                    messages=[{"role": "user", "content": prompt}], temperature=0.0,
                    max_tokens=FORM_MAX_TOKENS, grammar=self._grammar)
                answer = out["choices"][0]["message"]["content"] or ""
            except Exception:  # the model must never take a turn down with it
                logger.exception("affect form filler failed; meaning unavailable this turn")
                answer = None
            self.last_seconds = round(time.time() - t0, 2)
            self.calls += 1
            if len(self._cache) >= _CACHE_LIMIT:
                self._cache.pop(next(iter(self._cache)))
            self.last_raw = answer
            form = parse_compact(answer) if answer is not None else None
            self._cache[prompt] = form
            return form
