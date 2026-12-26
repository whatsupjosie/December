"""Source-bound attribution for lexical evidence, not an emotional reader.

An emotional word in a turn is not necessarily a statement about its author.
This module records the literal span and the grounds for admitting (or excluding)
it. Readers keep their own vocabularies and scoring; they share this boundary.
It has no storage, model, cross-turn state or access to another person's history.

The offline parser recognizes explicit predicates and ordinary first-person
ellipsis. Unresolved syntax, reported/quoted speech, questions, conditional or
past or general descriptions are retained as evidence with a reason, not promoted to a
current self-report. It does not claim general language understanding. The
situation/meaning readers can still consider the complete unmodified turn.
"""
from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass
from typing import Iterable, Mapping


_TOKEN = re.compile(r"\w+(?:['’]\w+)*", re.UNICODE)
_BREAK = re.compile(r"[.!?;\n]+|,|\b(?:and|but|yet|however|although|though|because|while)\b", re.I)
_SELF = frozenset({"i", "we", "i'm", "im", "we're", "i've", "we've", "i'd", "we'd", "i'll", "we'll"})
_BE = frozenset({"am", "is", "are", "was", "were", "be", "been", "being"})
_LINK = frozenset({"feel", "feels", "felt", "feeling", "seem", "seems", "seemed", "look", "looks", "looked",
                   "sound", "sounds", "sounded", "become", "becomes", "became", "get", "gets", "got", "getting"})
_AUX = frozenset({"have", "has", "had", "do", "does", "did"})
_ASPECT = frozenset({"keep", "keeps", "keeping", "continue", "continues", "continuing"})
_NEGATIVE = frozenset({"not", "no", "never", "without", "hardly", "barely", "neither", "nor", "zero",
                       "don't", "dont", "doesn't", "doesnt", "didn't", "didnt", "isn't", "isnt", "aren't", "arent",
                       "wasn't", "wasnt", "weren't", "werent", "can't", "cant", "cannot", "won't", "wont"})
_MODAL = frozenset({"may", "might", "could", "would", "should", "will", "shall", "i'd", "we'd", "i'll", "we'll"})
_TENTATIVE = frozenset({"maybe", "perhaps", "possibly", "probably", "apparently"})
_PAST = frozenset({"was", "were", "felt", "seemed", "looked", "sounded", "became", "had"})
_MODIFIERS = frozenset({"very", "really", "quite", "so", "too", "just", "still", "already", "utterly", "totally",
                        "completely", "extremely", "rather", "pretty", "somewhat", "slightly", "deeply", "terribly",
                        "incredibly", "especially", "a", "bit", "little", "more", "less", "much", "even", "only",
                        "at", "all", "longer", "simply", "honestly", "actually", "currently", "now"})
_DISCOURSE = frozenset({"well", "honestly", "actually", "so", "yes", "no", "oh", "okay", "ok", "anyway", "today", "now"})
_COMPLEMENT = frozenset({"about", "for", "because", "when", "if", "with", "of", "over", "from", "at", "in", "to",
                         "that", "than", "after", "before", "since", "as", "this", "it", "them", "him", "her", "you"})
_TIME = frozenset({"today", "tonight", "now", "lately", "recently", "again", "anymore", "still", "already",
                   "enough", "myself", "ourselves", "right", "all"})
_REPORT = frozenset({"say", "says", "said", "tell", "tells", "told", "wrote", "writes", "read", "reads",
                     "quote", "quotes", "quoted", "claims", "claimed", "asked", "pretend", "pretending", "imagine"})
_GENERIC = frozenset({"generally", "usually", "typically", "normally", "habitually"})
_CONTRAST = frozenset({"but", "however", "yet", "although", "though"})
# These are predicates with an experiencer and an object, unlike adjectival
# modifiers in "I wrote a sad song". They do not determine any emotional score.
_EXPERIENCER_VERBS = frozenset({"love", "hate", "miss", "fear", "regret", "enjoy", "worry", "like", "dislike",
                               "appreciate", "resent", "dread"})


@dataclass(frozen=True)
class TextMention:
    start: int
    end: int
    literal: str
    term: str
    subject: str                 # speaker, other, unresolved
    polarity: str                # affirmed, denied, unresolved
    status: str                  # current, past, conditional, tentative, generic, question, quoted, reported, unresolved
    reasons: tuple[str, ...]
    subject_id: str = ""
    source_id: str = ""
    scope_id: str = ""

    @property
    def eligible(self) -> bool:
        return self.subject == "speaker" and self.polarity == "affirmed" and self.status == "current"

    @property
    def denied(self) -> bool:
        return self.subject == "speaker" and self.polarity == "denied" and self.status == "current"


@dataclass(frozen=True)
class _Token:
    word: str
    start: int
    end: int


@dataclass(frozen=True)
class _Clause:
    start: int
    end: int
    tokens: tuple[_Token, ...]
    subject: str
    predicate: int
    mode: str
    status: str
    inherited_denial: bool = False
    scope_frame: str = ""


def _quoted_ranges(text: str) -> tuple[tuple[int, int], ...]:
    """Linear scan; apostrophes inside words and possessives are not quotes."""
    ranges = []
    opened = None
    closing = ""
    pairs = {'"': '"', '“': '”', "'": "'", '‘': '’', '`': '`'}
    for i, char in enumerate(text):
        if i and text[i - 1] == "\\":
            continue
        if opened is not None:
            if char == closing and not (char in "'’" and i and i + 1 < len(text)
                                       and text[i - 1].isalnum() and text[i + 1].isalnum()):
                ranges.append((opened, i + 1))
                opened = None
            continue
        if char not in pairs:
            continue
        if char in "'‘" and i and text[i - 1].isalnum():
            continue
        opened, closing = i, pairs[char]
    if opened is not None:
        ranges.append((opened, len(text)))
    return tuple(ranges)


def _inside(position: int, ranges: tuple[tuple[int, int], ...]) -> bool:
    i = bisect_right(ranges, (position, float("inf"))) - 1
    return i >= 0 and ranges[i][0] <= position < ranges[i][1]


def _postposed_no_longer(text: str, predicate_end: int, following: list[_Token],
                       quotes: tuple[tuple[int, int], ...]) -> bool:
    """Recognize an attached trailing operator, without borrowing a complement.

    "exhausted no longer" denies that predicate. A comparison ("no longer
    than ..."), another verb, or quoted wording does not establish this denial.
    The existing temporal qualifiers may follow it; other syntax stays with
    the existing attribution rules instead of becoming a new interpretation.
    """
    if len(following) < 2 or [t.word for t in following[:2]] != ["no", "longer"]:
        return False
    no, longer = following[:2]
    return (text[predicate_end:no.start].isspace()
            and text[no.end:longer.start].isspace()
            and not _inside(no.start, quotes) and not _inside(longer.start, quotes)
            and all(t.word in _TIME for t in following[2:]))


def _introductory_frame(tokens: tuple[_Token, ...], quotes: tuple[tuple[int, int], ...], end: int) -> str:
    """Recognize a clause's governing frame, separately from its subject.

    A reporting verb before the clause's other predicates can introduce speech
    after a comma. A completed quotation consumes that complement, so it must
    not turn a later independent personal clause into more reported speech.
    General/tentative introductions similarly qualify a following clause.
    """
    visible = [t for t in tokens if not _inside(t.start, quotes)]
    words = [t.word for t in visible]
    if words[:2] == ["according", "to"]:
        return "reported"
    if (any(w in _GENERIC for w in words[:5]) or words[:2] == ["in", "general"]
            or words[:4] == ["as", "a", "general", "rule"] or words[:3] == ["as", "a", "rule"]):
        return "generic"
    if words and words[0] in _TENTATIVE:
        return "tentative"
    report = next((i for i, word in enumerate(words) if word in _REPORT), None)
    if report is not None and not any(w in _BE | _LINK | _EXPERIENCER_VERBS for w in words[:report]):
        completed_quote = any(visible[report].end <= left and right <= end
                              for left, right in quotes)
        if not completed_quote:
            return "reported"
    return ""


def _clause(text: str, start: int, end: int, previous: _Clause | None, separator: str,
            quotes: tuple[tuple[int, int], ...]) -> _Clause:
    tokens = tuple(_Token(m.group().casefold().replace("’", "'"), m.start(), m.end())
                   for m in _TOKEN.finditer(text, start, end))
    words = [t.word for t in tokens]
    if not words:
        return _Clause(start, end, tokens, "unresolved", 0, "unknown", "unresolved")
    status = "current"
    if text[start:end].rstrip().endswith("?"):
        status = "question"
    if any(w in {"if", "unless", "suppose", "supposing", "imagine", "imagining"} for w in words):
        status = "conditional"
    elif any(w in _TENTATIVE for w in words[:5]):
        status = "tentative"
    leading = 0
    while leading < len(words) and words[leading] in (_DISCOURSE - {"no"}) | _TENTATIVE:
        leading += 1
    # A conditional opening applies to its consequent too, until the sentence
    # ends or an explicit contrast starts. A comma does not turn it into fact.
    if previous and previous.status == "conditional" and separator not in {"but", "however", "yet"}:
        status = "conditional"
    scope_frame = _introductory_frame(tokens, quotes, end)
    if previous and previous.scope_frame and separator not in _CONTRAST:
        scope_frame = previous.scope_frame
    if scope_frame:
        status = scope_frame
    if scope_frame == "reported" and any(start <= left and right <= end for left, right in quotes):
        # A quoted complement may be in the clause after the reporting comma.
        # It remains quoted/reported evidence itself, but its closing delimiter
        # ends that report before a later independent personal clause.
        scope_frame = ""

    self_index = next((i for i, w in enumerate(words) if w in _SELF), None)
    subject, predicate, mode = "unresolved", leading, "ellipsis"
    if self_index is not None:
        prefix = words[:self_index]
        if any(w in _REPORT for w in prefix):
            status = "reported"
        if self_index == leading or all(w in _DISCOURSE | _TENTATIVE for w in prefix):
            subject, predicate = "speaker", self_index + 1
            mode = "copular" if words[self_index] in {"i'm", "im", "we're"} else "verb"
        elif prefix and prefix[-1] == "and":
            subject, predicate, mode = "speaker", self_index + 1, "verb"
        else:
            subject, predicate, mode = "other", self_index + 1, "verb"
    elif previous and separator in {",", "and", "but", "yet", "however"}:
        subject, mode = previous.subject, previous.mode

    # An explicit grammatical subject in this clause supersedes inheritance.
    links = [i for i, w in enumerate(words) if w in _BE | _LINK]
    if self_index is None and links:
        link = links[0]
        if link > leading and any(w not in _MODIFIERS | _NEGATIVE | _AUX for w in words[leading:link]):
            subject, predicate, mode = "other", link + 1, "copular"
        elif link == leading:
            predicate, mode = link + 1, "copular"
    if subject == "unresolved" and self_index is None:
        # A fragment can be a self-report only if its actual matched predicate
        # and remaining grammar support that reading (checked per mention).
        subject = "speaker"
    # An omitted first person is ordinary in "keep grinning at my screen".
    # Without a personal referent, "keep smiling" may be an instruction instead.
    if self_index is None and leading < len(words) and words[leading] in _ASPECT:
        if not any(w in {"my", "our", "myself", "ourselves"} for w in words):
            status = "unresolved"

    # Advance over auxiliaries, linking verbs and their negation/modifiers.
    cursor = predicate
    while cursor < len(words):
        word = words[cursor]
        if word in _BE | _LINK | _AUX | _ASPECT:
            if word in _BE | _LINK:
                mode = "copular"
            cursor += 1
        elif word in _NEGATIVE | _MODIFIERS | _MODAL:
            cursor += 1
        else:
            break
    # Keep negation before the predicate available to each mention.
    prefix = words[:cursor]
    if status == "current" and any(w in _MODAL for w in prefix):
        status = "conditional"
    if status == "current" and (any(w in _PAST for w in prefix) or
                                (words and words[0] in {"yesterday", "formerly", "previously"})):
        status = "past"
    if any(w in _REPORT for w in words[:predicate]):
        status = "reported"
    inherited_denial = bool(previous and separator in {",", "and"} and self_index is None
                            and not (links and links[0] == leading)
                            and (previous.inherited_denial or any(t.word in _NEGATIVE for t in previous.tokens)))
    return _Clause(start, end, tokens, subject, predicate, mode, status, inherited_denial, scope_frame)


@dataclass(frozen=True)
class TextEvidence:
    literal: str
    subject_id: str
    source_id: str
    scope_id: str
    clauses: tuple[_Clause, ...]
    quotes: tuple[tuple[int, int], ...]
    speaker_matches: bool = True

    def mentions(self, terms: Iterable[str]) -> tuple[TextMention, ...]:
        """Keep all matching literal spans, including excluded/denied evidence."""
        starts = tuple(c.start for c in self.clauses)
        found = []
        for term in dict.fromkeys(terms):
            if not term:
                continue
            pattern = re.escape(term).replace(r"\ ", r"\s+").replace("'", "['’]")
            for match in re.finditer(r"(?<![\w'’])" + pattern + r"(?![\w'’])", self.literal, re.I):
                ci = bisect_right(starts, match.start()) - 1
                if ci < 0:
                    continue
                clause = self.clauses[ci]
                before = [t.word for t in clause.tokens if t.end <= match.start()]
                following = [t for t in clause.tokens if t.start >= match.end()]
                after = [t.word for t in following]
                subject, status = clause.subject, clause.status
                reasons = []
                if not self.speaker_matches:
                    subject = "other"
                    reasons.append("source speaker differs from the assessed subject")
                if _inside(match.start(), self.quotes):
                    status = "quoted"
                    reasons.append("quoted wording is not an independent current self-report")
                if match.end() > clause.end:
                    status = "unresolved"
                    reasons.append("phrase crosses a clause boundary")
                predicate_prefix = before[clause.predicate:]
                allowed = _MODIFIERS | _NEGATIVE | _BE | _LINK | _AUX | _ASPECT
                if any(w not in allowed for w in predicate_prefix):
                    subject = "unresolved" if subject == "speaker" else subject
                    reasons.append("word is not the speaker's predicate")
                # A determiner directly introducing the word describes a noun,
                # not a state ("a sad song"). "a little/bit" modifies degree.
                if predicate_prefix and predicate_prefix[-1] in {"a", "an", "the", "my", "our"}:
                    subject = "unresolved" if subject == "speaker" else subject
                    reasons.append("attributive wording has no established experiencer")
                first = term.casefold().split()[0]
                if after and after[0] not in _COMPLEMENT | _TIME | _MODIFIERS | _NEGATIVE:
                    subject = "unresolved" if subject == "speaker" else subject
                    reasons.append("predicate has an unresolved following noun or clause")
                if clause.mode == "verb" and first not in _EXPERIENCER_VERBS and after and after[0] in {
                    "my", "our", "a", "an", "the", "this", "that", "it", "them", "him", "her", "you"
                }:
                    subject = "unresolved" if subject == "speaker" else subject
                    reasons.append("action on an object is not a personal state")
                # Denial stays attached to its own clause; a denial in one
                # sentence cannot erase a later affirmative self-report.
                negators = [w for i, w in enumerate(predicate_prefix) if w in _NEGATIVE
                            and not (w == "not" and i + 1 < len(predicate_prefix) and predicate_prefix[i + 1] == "only")]
                if _postposed_no_longer(self.literal, match.end(), following, self.quotes):
                    negators.append("no longer")
                    reasons.append("attached postposed no longer negates this predicate")
                polarity = "denied" if negators or clause.inherited_denial else "affirmed"
                if len(negators) > 1:
                    polarity, status = "unresolved", "unresolved"
                    reasons.append("multiple negations require interpretation; neither affirmation nor denial is established")
                if polarity == "denied":
                    reasons.append("speaker denies this predicate")
                if status != "current":
                    reasons.append(status + " wording does not establish a current state")
                if subject != "speaker":
                    reasons.append("current speaker attribution is not established")
                found.append(TextMention(match.start(), match.end(), match.group(), term, subject, polarity, status,
                                         tuple(dict.fromkeys(reasons)), self.subject_id, self.source_id, self.scope_id))
        return tuple(sorted(found, key=lambda m: (m.start, m.end, m.term)))

    def affirmed(self, terms: Iterable[str]) -> tuple[TextMention, ...]:
        return tuple(m for m in self.mentions(terms) if m.eligible)

    def unquoted_text(self) -> str:
        """A view for measuring the author's typography, not quoted typography."""
        text = self.literal
        for start, end in reversed(self.quotes):
            text = text[:start] + " " * (end - start) + text[end:]
        return text

    def personal_text(self) -> str:
        """Compatibility projection. Use mentions() when interpreting a cue.

        It is derived text, never a replacement for the literal source record.
        In particular it is not suitable for event, request or crisis analysis.
        """
        pieces = []
        for clause in self.clauses:
            if clause.subject != "speaker" or clause.status != "current" or not self.speaker_matches:
                continue
            segment = self.literal[clause.start:clause.end]
            for start, end in reversed(self.quotes):
                left, right = max(start, clause.start), min(end, clause.end)
                if left < right:
                    segment = segment[:left - clause.start] + " " * (right - left) + segment[right - clause.start:]
            pieces.append(segment)
        return " ".join(pieces)


def attribute_text(text: str, *, subject_id: str = "", source_id: str = "", scope_id: str = "",
                   speaker_id: str | None = None) -> TextEvidence:
    """Derive evidence within one supplied source; never infer scope or identity."""
    if not isinstance(text, str):
        raise TypeError("text evidence requires a literal string")
    quotes = _quoted_ranges(text)
    clauses = []
    start, previous, separator = 0, None, ""
    for boundary in _BREAK.finditer(text):
        if _inside(boundary.start(), quotes):
            continue
        sep = boundary.group().casefold()
        end = boundary.end() if sep[0] in ".!?;\n" else boundary.start()
        clause = _clause(text, start, end, previous, separator, quotes)
        if clause.tokens:
            clauses.append(clause)
            previous = clause
        if sep[0] in ".!?;\n":
            previous = None
        separator, start = sep, boundary.end()
    clause = _clause(text, start, len(text), previous, separator, quotes)
    if clause.tokens:
        clauses.append(clause)
    return TextEvidence(text, subject_id, source_id, scope_id, tuple(clauses), quotes,
                        speaker_id is None or speaker_id == subject_id)


def packet_text_evidence(packet) -> TextEvidence:
    """The CRE/PEQ packet already owns identity and authorized context."""
    context = packet.context if isinstance(packet.context, Mapping) else {}
    return attribute_text(packet.text or "", subject_id=packet.subject_id,
                          source_id=str(context.get("source_id") or ""),
                          scope_id=str(context.get("scope_id") or context.get("recall_scope") or ""),
                          speaker_id=context.get("speaker_id"))
