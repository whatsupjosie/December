"""Signs: what can be seen in one line of chat, named, and weighed against the person's own usual.

This is the step the PEQ design calls "observations -> baseline deviations -> competing
hypotheses". It does not diagnose and it does not decide a feeling. Each sign is one
observable thing (a shouting line, a dismissal, a line much shorter than usual), with
how strongly it points at each state and what later chat would tell the competing
readings apart. PEQ's state engine weighs the signs as evidence next to everything else.

Rules only, no model. Every sign says what was seen in plain words and carries no chat text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence

if __package__ == "modules.peq":
    from ..cre_eq.text_evidence import attribute_text
else:
    from cre_eq.text_evidence import attribute_text

STATES = ("excitement", "frustration", "anger", "anxiety", "sadness", "grief", "fatigue", "neutral")

_NEGATORS = re.compile(r"(?:\bnot\b|n't\b|\bnever\b|\bno\b|\bnothing\b)\s*(?:\w+\s+){0,1}$")


def _rx(*alternatives: str) -> re.Pattern:
    return re.compile("(?:" + "|".join(alternatives) + ")", re.IGNORECASE)


POSITIVE_OUTCOME = _rx(
    r"\bworked\b", r"\bit works\b", r"\bworking now\b", r"\bfinally\b", r"\bgot it\b", r"\bnailed\b",
    r"\bfigured (?:it|this) out\b", r"\bfixed\b", r"\bpassed\b", r"\bmade it\b", r"\b(?:i|we|you) did it\b", r"\byay+\b",
    r"\bwoo+\b", r"\bwoohoo\b", r"\blove (?:it|this|that)\b", r"\bso good\b", r"\bstoked\b",
    r"\bamazing\b", r"\bawesome\b", r"\bgrinn?ing\b", r"\bsmiling\b",
    r"\blaughing\b", r"\bgiggling\b", r"\bproud\b", r"\bso happy\b", r"\bso excited\b", r"\bhappy\b",
    r"\bexcited\b", r"\bthrilled\b", r"\bthank(?:s| you)\b", r"\bhelped\b", r"\bperfect\b", r"\bappreciate\b",
    r"\bbrilliant\b", r"\bwonderful\b", r"\bgreat news\b",
)
BLOCKED_NEGATIVE = _rx(
    r"\bug+h+\b", r"\barg+h+\b", r"\bagain\b", r"\bstill (?:broken|not|doesn'?t|won'?t|nothing|failing)\b",
    r"\bdoesn'?t work\b", r"\bnot working\b", r"\bwon'?t work\b", r"\bbroken\b", r"\buseless\b",
    r"\bstupid\b", r"\bhate\b", r"\bannoying\b", r"\bsick of\b", r"\bfed up\b", r"\bwtf\b",
    r"\bwhy (?:won'?t|doesn'?t|is it|does it)\b", r"\bkeeps? (?:breaking|failing|crashing)\b",
    r"\bnever works\b", r"\bwaste of\b", r"\bfrustrat\w+", r"\bpissed\b", r"\bbullshit\b",
    r"\banother (?:error|bug|problem|issue|crash|failure)\b", r"\berrors?\b", r"\bfailed\b", r"\bcrash(?:ed|es)?\b",
    r"\bbugs?\b", r"\bnothing works\b",
)
TIRED = _rx(
    r"\btired\b", r"\bexhausted\b", r"\bdrained\b", r"\bsleepy\b", r"\bcan'?t think\b", r"\bworn out\b",
    r"\brunning on fumes\b", r"\bneed (?:a )?(?:sleep|nap|rest)\b", r"\blong day\b", r"\bcan'?t keep my eyes open\b",
)
ANXIOUS = _rx(
    r"\bwhat if\b", r"\bworried\b", r"\bnervous\b", r"\bscared\b", r"\bafraid\b", r"\bpanic\w*\b",
    r"\bcan'?t stop thinking\b", r"\boverthinking\b", r"\bfreaking out\b", r"\bterrified\b", r"\banxious\b",
)
HOPELESS = _rx(
    r"\bgive up\b", r"\bwhat'?s the point\b", r"\bno point\b", r"\bnothing (?:works|helps|matters)\b",
    r"\bcan'?t do this anymore\b", r"\bno one (?:cares|listens|gets it)\b", r"\bso alone\b",
)
HEDGE = _rx(
    r"\bi guess\b", r"\bmaybe\b", r"\bsort of\b", r"\bkind of\b", r"\bi think\b", r"\bprobably\b",
    r"\bnot sure\b", r"\bidk\b", r"\bi don'?t know\b", r"\bif you want\b",
)
DISMISSIVE_WORDS = _rx(
    r"\bwhatever\b", r"\bif you say so\b", r"\bdoesn'?t matter\b", r"\bnever ?mind\b", r"\bnvm\b",
    r"\bforget it\b", r"\bdo what you want\b", r"\bi don'?t care\b",
)
DISMISSIVE_WHOLE = re.compile(r"^\s*(?:k|ok|okay|fine|sure|right|yep|yeah)\s*[.]*\s*$", re.IGNORECASE)
SARCASM = _rx(
    r"\boh great\b", r"\byeah,? right\b", r"\bsure,? because\b", r"\bthanks a lot\b", r"\bwow,? thanks\b",
    r"\blove that for me\b", r"\bjust great\b", r"\bgreat\.? just great\b", r"\bhow nice\b", r"\breal helpful\b",
    r"/s\b",
)
LAUGHTER = _rx(r"\blol\b", r"\blmao\b", r"\bha(?:ha)+\b", r"\bhehe+\b", r"\bhilarious\b", "😂", "🤣", "😆", "😄", "😊", "😁")
PLAYFUL_CLARIFIER = _rx(r"\bjk\b", r"\bjust kidding\b", r"\bkidding\b", r"/j\b")
DISBELIEF = _rx(r"\bcan'?t believe\b", r"\bno way\b", r"\bare you serious\b", r"\bseriously\b", r"\bunbelievable\b",
                r"\boh my god\b", r"\bomg\b")
ELONGATED = re.compile(r"\b\w*(\w)\1{2,}\w*\b")


@dataclass(frozen=True)
class Followup:
    """What later chat can show, to tell the competing readings apart."""
    check: str                      # "valence_next" | "length_returns" | "clarified"
    question: str                   # in plain words, for the notes
    competing: Sequence[str] = ()   # states the answer separates


@dataclass(frozen=True)
class Sign:
    sign_id: str
    label: str                      # what was seen, named plainly (never a diagnosis)
    observed: str                   # the measurement or cue type, no chat text
    strength: float
    directions: Mapping[str, float]
    followup: Optional[Followup] = None
    vs_usual: bool = False          # True only when it was measured against this person's own usual

    def to_note(self) -> Dict[str, Any]:
        row: Dict[str, Any] = {"sign": self.sign_id, "label": self.label, "observed": self.observed,
                               "strength": round(self.strength, 3)}
        if self.followup:
            row["followup"] = {"check": self.followup.check, "question": self.followup.question,
                               "competing": list(self.followup.competing)}
        return row


def _dir(**kw: float) -> Dict[str, float]:
    return {state: float(kw.get(state, 0.0)) for state in STATES}


def count_unnegated(pattern: re.Pattern, text: str) -> int:
    """Cues that are not negated just before them ("not working" is a cue; "not happy" is not a happy cue)."""
    n = 0
    for m in pattern.finditer(text):
        before = text[max(0, m.start() - 24): m.start()]
        if _NEGATORS.search(before):
            continue
        n += 1
    return n


def _personal_cues(pattern: re.Pattern, evidence) -> int:
    """Apply the shared attribution contract to this reader's own cue vocabulary."""
    return len(evidence.affirmed(m.group() for m in pattern.finditer(evidence.literal)))


# Events and self-state assertions are different witnesses. Keep event signs
# (a task worked/failed) while requiring attribution for feelings inside them.
_PERSONAL_SIGN = _rx(r"\b(?:happy|excited|thrilled|proud|grinning|grining|smiling|laughing|giggling|"
                     r"frustrat\w*|pissed|hate|sick of|fed up)\b")


def _event_and_personal_cues(pattern: re.Pattern, evidence) -> int:
    text = evidence.unquoted_text()
    matches = list(pattern.finditer(text))
    attributed = {(m.start, m.end): m for m in evidence.mentions(m.group() for m in matches)}
    count = 0
    for match in matches:
        if _NEGATORS.search(text[max(0, match.start() - 24):match.start()].casefold()):
            continue
        if _PERSONAL_SIGN.search(match.group()):
            if attributed[(match.start(), match.end())].eligible:
                count += 1
        else:
            count += 1
    return count


def _letters(text: str) -> List[str]:
    return [c for c in text if c.isalpha()]


def _usual(baseline: Any, name: str) -> Optional[float]:
    value = getattr(baseline, name, None) if baseline is not None else None
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def valence_of(text: str) -> str:
    """"positive" | "negative" | "none" | "mixed": which way the words in this line lean, nothing more."""
    folded = (text or "").casefold()
    pos = count_unnegated(POSITIVE_OUTCOME, folded) + (1 if LAUGHTER.search(folded) else 0)
    neg = count_unnegated(BLOCKED_NEGATIVE, folded) + len(DISMISSIVE_WORDS.findall(folded))
    if pos and neg:
        return "mixed"
    if pos:
        return "positive"
    if neg:
        return "negative"
    # No cue word of PEQ's own: fall back on how typical people feel about these words (VADER,
    # modules/eq_population_baseline.py). Only a clear lean counts, and never on sarcastic phrasing.
    if not SARCASM.search(folded):
        try:
            from modules.eq_population_baseline import word_valence
            score = word_valence(text or "")
        except Exception:
            score = 0.0
        if score >= POPULATION_LEAN:
            return "positive"
        if score <= -POPULATION_LEAN:
            return "negative"
    return "none"


POPULATION_LEAN = 0.35


def detect_signs(text: str, recent_text: Sequence[str] = (), baseline: Any = None,
                 context: Optional[Mapping[str, Any]] = None) -> List[Sign]:
    metadata = context or {}
    evidence = attribute_text(text or "", subject_id=str(metadata.get("subject_id") or ""),
                               source_id=str(metadata.get("source_id") or ""),
                               scope_id=str(metadata.get("scope_id") or metadata.get("recall_scope") or ""),
                               speaker_id=metadata.get("speaker_id"))
    raw = evidence.unquoted_text().strip()
    if not raw:
        return []
    folded = raw.casefold()
    words = raw.split()
    n_words = len(words)
    letters = _letters(raw)
    caps = (sum(c.isupper() for c in letters) / len(letters)) if letters else 0.0
    bursts = len(re.findall(r"[!?]{2,}", raw)) + raw.count("!!")
    usual_caps = _usual(baseline, "capitalization_ratio")
    usual_words = _usual(baseline, "avg_message_words")

    signs: List[Sign] = []
    pos = _event_and_personal_cues(POSITIVE_OUTCOME, evidence)
    neg = _event_and_personal_cues(BLOCKED_NEGATIVE, evidence)
    laugh = bool(LAUGHTER.search(raw))

    # --- activation: loud or burst-punctuated, with no direction of its own
    if usual_caps is not None:
        loud = len(letters) >= 5 and (caps - usual_caps) >= 0.25
        loud_note = f"capital letters {caps:.0%} of letters against their usual {usual_caps:.0%}"
    else:
        loud = len(letters) >= 5 and caps >= 0.6
        loud_note = f"capital letters {caps:.0%} of letters (their usual is not known yet)"
    if loud or bursts >= 1 or ELONGATED.search(raw):
        parts = []
        if loud:
            parts.append(loud_note)
        if bursts:
            parts.append(f"{bursts} burst(s) of !/?")
        if ELONGATED.search(raw):
            parts.append("stretched letters")
        directionless = not (pos or neg or laugh)
        signs.append(Sign(
            "high_activation", "more energy in the line than a plain statement", "; ".join(parts),
            0.50 if (loud and bursts) else 0.40,
            _dir(excitement=0.5, frustration=0.4, anger=0.4, anxiety=0.3, neutral=-0.6),
            Followup("valence_next", "Is the energy good news or a blocked goal? The next lines will lean one way.",
                     ("excitement", "frustration", "anger")) if directionless else None,
            vs_usual=bool(loud and usual_caps is not None),
        ))

    # --- surprise or disbelief: energy with no direction of its own ("can't believe it worked" / "...it broke")
    if DISBELIEF.search(folded) and not (pos or neg or laugh):
        signs.append(Sign("disbelief", "a reaction of surprise or disbelief, with nothing in the line saying which way",
                          "surprise phrasing", 0.30,
                          _dir(excitement=0.3, frustration=0.3, anger=0.2, anxiety=0.2, neutral=-0.4),
                          Followup("valence_next", "Is the surprise good news or bad? The next lines will lean one way.",
                                   ("excitement", "frustration", "anger"))))

    # --- which way the words lean
    if pos:
        signs.append(Sign("good_outcome_language", "wording about something working out or feeling good",
                          f"{pos} cue(s)", min(0.75, 0.50 + 0.10 * pos),
                          _dir(excitement=1.0, neutral=-0.5, frustration=-0.3, anger=-0.3, sadness=-0.2,
                               fatigue=-0.1, anxiety=-0.1)))
    if neg:
        signs.append(Sign("blocked_goal_language", "wording about something not working or being in the way",
                          f"{neg} cue(s)", min(0.75, 0.45 + 0.10 * neg),
                          _dir(frustration=0.9, anger=0.5, sadness=0.3, fatigue=0.3, anxiety=0.2,
                               excitement=-0.7, neutral=-0.5)))
    if laugh:
        signs.append(Sign("laughter_marker", "laughter or a smile written into the line", "laughter marker",
                          0.55, _dir(excitement=0.9, neutral=-0.4, frustration=-0.3, anger=-0.4, sadness=-0.4)))

    # --- pulling back
    dismissive = bool(DISMISSIVE_WHOLE.match(raw)) or bool(DISMISSIVE_WORDS.search(folded))
    short_vs_usual = (usual_words is not None and usual_words >= 6 and n_words <= 4
                      and n_words <= 0.35 * usual_words)
    if dismissive:
        signs.append(Sign("dismissal", "a closing-off line: brushing it off, or a one-word 'fine'",
                          "dismissal wording" if DISMISSIVE_WORDS.search(folded) else "one-word closing line",
                          0.60, _dir(frustration=0.6, sadness=0.5, fatigue=0.5, anger=0.3, neutral=-0.7,
                                     excitement=-0.5),
                          Followup("length_returns",
                                   "Is this a passing brush-off or a lasting pull-back? Watch whether the next lines "
                                   "return to their usual length.", ("frustration", "sadness", "fatigue"))))
    if short_vs_usual:
        signs.append(Sign("much_shorter_than_usual", "a line much shorter than this person usually writes",
                          f"{n_words} words against their usual {usual_words:.0f}", 0.45,
                          _dir(fatigue=0.6, sadness=0.5, frustration=0.4, neutral=-0.2, excitement=-0.4),
                          None if dismissive else Followup(
                              "length_returns", "Is the short line a one-off? Watch whether the next lines return to "
                              "their usual length.", ("fatigue", "sadness", "frustration")),
                          vs_usual=True))
    if usual_words is not None and usual_words >= 4 and n_words >= 25 and n_words >= 2.5 * usual_words:
        signs.append(Sign("much_longer_than_usual", "a line much longer than this person usually writes",
                          f"{n_words} words against their usual {usual_words:.0f}", 0.35,
                          _dir(anxiety=0.5, frustration=0.4, excitement=0.4, anger=0.3, sadness=0.2),
                          vs_usual=True))
    if re.search(r"(?:\.\.\.|…)\s*$", raw):
        signs.append(Sign("trailing_off", "the line trails off", "ends in an ellipsis", 0.35,
                          _dir(sadness=0.5, fatigue=0.4, anxiety=0.4, excitement=-0.3)))

    # --- unsure, tired, worried, low
    hedges = count_unnegated(HEDGE, folded)
    if hedges >= 2 or (n_words and hedges / n_words >= 0.15):
        signs.append(Sign("hedging", "a lot of qualifying: not committing to what was said", f"{hedges} hedge(s)",
                          0.35, _dir(anxiety=0.6, sadness=0.2, neutral=-0.2)))
    worry_question = bool(re.match(r"^\s*what\s+if\b", evidence.unquoted_text(), re.I))
    if _personal_cues(ANXIOUS, evidence) or worry_question:
        signs.append(Sign("worry_language", "wording about worry or fear",
                          "question about an uncertain outcome" if worry_question else "worry cue(s)", 0.55,
                          _dir(anxiety=1.0, neutral=-0.4, excitement=-0.2)))
    if _personal_cues(TIRED, evidence):
        signs.append(Sign("tiredness_language", "wording about being worn out", "tiredness cue(s)", 0.60,
                          _dir(fatigue=1.0, sadness=0.2, neutral=-0.4, excitement=-0.5)))
    if _personal_cues(HOPELESS, evidence):
        signs.append(Sign("low_hope_language", "wording about nothing helping or giving up", "low-hope cue(s)", 0.50,
                          _dir(sadness=1.0, anxiety=0.4, fatigue=0.3, neutral=-0.5, excitement=-0.7)))
    if raw.count("?") >= 3:
        signs.append(Sign("question_flood", "many questions at once", f"{raw.count('?')} question marks", 0.30,
                          _dir(anxiety=0.5, frustration=0.4)))

    # --- the words say one thing, the line says another
    if SARCASM.search(folded):
        signs.append(Sign("incongruity", "good-sounding words used in a way that usually means the opposite",
                          "stock sarcastic phrasing", 0.70,
                          _dir(frustration=0.8, anger=0.5, excitement=-1.0, neutral=-0.3),
                          Followup("clarified", "Is it sarcasm or meant straight? Later lines (a 'just kidding', or "
                                   "more of the same edge) will say.", ("frustration", "excitement"))))
    recent_lines = [r for r in recent_text if isinstance(r, str) and r.strip()]
    signs.extend(_strain_signs(raw, folded, n_words, recent_lines))
    signs.extend(_trend_signs(raw, n_words, recent_lines, context or {}))
    return signs


# ── strain signs, from Chase Hughes's verbal stress indicators ──────────────────────────────────────
# Owner's direction (2026-12-02): the baseline is academic; "our techniques and understanding were
# supposed to be shaped and enlightened by Mr. Hughes." Research note:
# docs/alex_eq_2026-11-10/HUGHES_METHOD_AND_ACADEMIC_BASELINE_2026-12-02.md, section 2D.
# Hughes himself says no behaviour directly signals lying; these show stress, discomfort or uncertainty,
# which have many causes. The research finds such cues faint (DePaulo et al. 2003; Hartwig and Bond 2011),
# so every one is weighed low and none is ever read as deception. Two are only read against the
# person's own recent lines, because they mean nothing without their usual.
STRAIN_FAMILY = "strain"
QUESTION_BACK = _rx(
    r"^\s*why would (?:you|i|anyone)\b", r"^\s*why (?:do|did|are) you (?:ask|asking|want to know)\b",
    r"^\s*what do you mean\b", r"^\s*who said\b", r"^\s*are you saying\b", r"^\s*what makes you think\b",
    r"^\s*why does it matter\b", r"^\s*what(?:'s| is) that supposed to mean\b",
)
DISTANCING = _rx(r"\bthat (?:woman|man|guy|girl|lady|dude|person|kid|thing)\b")
VOUCHING = _rx(
    r"\bto be honest\b", r"\bhonestly\b", r"\btruthfully\b", r"\bbelieve me\b", r"\bi swear\b",
    r"\bto the best of my (?:knowledge|recollection)\b", r"\bas far as i (?:know|remember|can tell|recall)\b",
    r"\bi would never\b", r"\bi'?m not the kind of (?:person|guy|girl)\b", r"\bi'?m not (?:a|that) kind of\b",
)
FULL_NEGATION = re.compile(r"\b(?:did|do|does|is|was|were|are|have|has|had|would|could|should|will|can) not\b|\bi am not\b",
                           re.IGNORECASE)
CONTRACTED_NEGATION = re.compile(
    r"\b\w+n['’]t\b|\bi['’]?m not\b|\b(?:dont|didnt|doesnt|isnt|wasnt|werent|arent|cant|wont|wouldnt|couldnt|"
    r"shouldnt|havent|hasnt|hadnt)\b", re.IGNORECASE)
SELF_WORDS = re.compile(r"\b(?:i|me|my|mine|myself|i'm|im|i've|ive|i'd|i'll)\b", re.IGNORECASE)


def _strain_signs(raw: str, folded: str, n_words: int, recent: List[str]) -> List[Sign]:
    out: List[Sign] = []
    if QUESTION_BACK.search(raw) and raw.rstrip().endswith("?"):
        out.append(Sign("answered_with_a_question", "a question turned back instead of an answer",
                        "question reversal phrasing", 0.25,
                        _dir(anxiety=0.3, frustration=0.3, anger=0.3, neutral=-0.2),
                        Followup("clarified", "Was the question back defensive or just checking? Later lines will "
                                 "keep the edge or settle.", ("frustration", "anxiety"))))
    if DISTANCING.search(folded):
        out.append(Sign("distancing_language", "someone or something referred to at arm's length (like 'that woman')",
                        "distancing phrasing", 0.20,
                        _dir(frustration=0.3, anger=0.3, sadness=0.2, neutral=-0.1)))
    if count_unnegated(VOUCHING, folded):
        out.append(Sign("vouching_for_themselves", "vouching for their own honesty or character",
                        "credibility qualifier", 0.20, _dir(anxiety=0.4, frustration=0.2, neutral=-0.1)))
    # against their usual only: spelled-out denials from someone who usually contracts them
    if FULL_NEGATION.search(raw) and len(recent) >= 4:
        contracted = sum(len(CONTRACTED_NEGATION.findall(r)) for r in recent)
        spelled = sum(len(FULL_NEGATION.findall(r)) for r in recent)
        if contracted >= 3 and contracted >= 3 * spelled and not CONTRACTED_NEGATION.search(raw):
            out.append(Sign("formal_denial_wording", "a spelled-out 'did not' from someone who usually writes 'didn't'",
                            f"{contracted} contracted against {spelled} spelled-out in their recent lines", 0.25,
                            _dir(anxiety=0.4, frustration=0.3, anger=0.2, neutral=-0.2), vs_usual=True))
    # against their usual only (Pennebaker): someone who usually talks in the first person has written three
    # lines running with no 'I' or 'me'. One line without 'I' is ordinary; a run of them against their habit is not.
    if n_words >= 6 and len(recent) >= 5 and not any(SELF_WORDS.search(r) for r in recent[-2:] + [raw]):
        earlier = recent[:-2]
        total = sum(len(r.split()) for r in earlier)
        self_rate = sum(len(SELF_WORDS.findall(r)) for r in earlier) / max(total, 1)
        if self_rate >= 0.08:
            out.append(Sign("fewer_self_references", "no 'I' or 'me' lately from someone who usually talks about themselves",
                            f"{self_rate:.0%} first-person words in their earlier lines; none in the last three", 0.20,
                            _dir(anxiety=0.3, sadness=0.2, frustration=0.2, neutral=-0.1), vs_usual=True))
    return out


STRAIN_SIGNS = frozenset({"answered_with_a_question", "distancing_language", "vouching_for_themselves",
                          "formal_denial_wording", "fewer_self_references", "hedging"})


_TERMINAL = re.compile(r"[.!?…)\]\"']\s*$")
_EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def _tokens(text: str) -> set:
    return set(re.findall(r"[a-z0-9']+", text.casefold()))


def _trend_signs(raw: str, n_words: int, recent: List[str], context: Mapping[str, Any]) -> List[Sign]:
    """Signs that are about the person's last several lines, not about any word in this one."""
    out: List[Sign] = []
    counts = [len(r.split()) for r in recent]

    # the last few lines shrinking, or swelling, against the lines before them
    if len(counts) >= 5:
        earlier, lately = counts[:-2], counts[-2:] + [n_words]
        before = sum(earlier) / len(earlier)
        now = sum(lately) / len(lately)
        if before >= 6 and now <= 0.5 * before:
            out.append(Sign("lines_shrinking", "the last few lines have been getting much shorter",
                            f"about {now:.0f} words a line now against {before:.0f} just before", 0.40,
                            _dir(fatigue=0.5, sadness=0.4, frustration=0.3, neutral=-0.2, excitement=-0.3),
                            Followup("length_returns", "Is the shortening passing or lasting? Watch whether the next "
                                     "lines come back up.", ("fatigue", "sadness", "frustration"))))
        elif before >= 3 and now >= 2.5 * before and now >= 15:
            out.append(Sign("lines_swelling", "the last few lines have been getting much longer",
                            f"about {now:.0f} words a line now against {before:.0f} just before", 0.30,
                            _dir(anxiety=0.4, excitement=0.4, frustration=0.3, anger=0.2)))

    # stopped finishing their sentences / dropped the emoji they usually use
    if len(recent) >= 5:
        earlier_lines, last_two = recent[:-2], recent[-2:]
        ends_before = sum(bool(_TERMINAL.search(r.strip())) for r in earlier_lines) / len(earlier_lines)
        ends_lately = sum(bool(_TERMINAL.search(r.strip())) for r in last_two + [raw]) / 3
        if ends_before >= 0.7 and ends_lately == 0.0:
            out.append(Sign("stopped_finishing_lines", "they usually end lines with punctuation and have stopped",
                            f"{ends_before:.0%} of earlier lines ended with punctuation, none of the last three",
                            0.25, _dir(fatigue=0.3, sadness=0.3, frustration=0.2, neutral=-0.1), vs_usual=True))
        emoji_before = sum(bool(_EMOJI.search(r)) for r in earlier_lines) / len(earlier_lines)
        emoji_lately = sum(bool(_EMOJI.search(r)) for r in last_two + [raw])
        if emoji_before >= 0.4 and emoji_lately == 0:
            out.append(Sign("emoji_dropped", "they usually use emoji and have stopped",
                            f"{emoji_before:.0%} of earlier lines had emoji, none of the last three", 0.25,
                            _dir(sadness=0.3, fatigue=0.3, frustration=0.3, excitement=-0.3), vs_usual=True))

    # saying the same thing again
    folded = _tokens(raw)
    if recent and len(folded) >= 3:
        for prior in recent[-3:]:
            other = _tokens(prior)
            if other and len(folded & other) / len(folded | other) >= 0.8:
                out.append(Sign("repeating_themselves", "this line says nearly the same thing as one just before it",
                                "near-identical to one of the last three lines", 0.40,
                                _dir(frustration=0.5, anxiety=0.4, anger=0.3, neutral=-0.2),
                                Followup("valence_next", "Is the repeat insistence, worry or excitement? The next lines "
                                         "will lean one way.", ("frustration", "anxiety", "excitement"))))
                break

    # a rush of short lines: only how many arrived close together, never turned into typing speed
    times = [t for t in (context.get("recent_times") or []) if isinstance(t, (int, float))]
    now_t = context.get("observed_at")
    if isinstance(now_t, (int, float)) and len(times) >= 3:
        window = [t for t in times + [now_t] if now_t - t <= 20.0]
        if len(window) >= 4 and n_words <= 8:
            out.append(Sign("rush_of_short_lines", "several short lines arrived within seconds of each other",
                            f"{len(window)} lines in 20 seconds", 0.30,
                            _dir(excitement=0.4, anger=0.3, anxiety=0.3, frustration=0.3, neutral=-0.3),
                            Followup("valence_next", "Is the rush excitement or agitation? The next lines will lean "
                                     "one way.", ("excitement", "anxiety", "anger"))))
    return out


def sign_contributions(signs: Sequence[Sign], contribution_cls: Any, domain_current: Any, domain_individual: Any) -> List[Any]:
    """Turn signs into PEQ evidence. Class arguments keep this module free of an import cycle with PEQ's models."""
    out = []
    for sign in signs:
        individual = sign.vs_usual
        out.append(contribution_cls(
            source_id=f"sign:{sign.sign_id}",
            domain=domain_individual if individual else domain_current,
            statement=f"Observed sign: {sign.label} ({sign.observed})",
            direction=0.0,
            strength=sign.strength,
            reliability=0.80,
            provenance="rule-based sign detector, whole line",
            state_directions=dict(sign.directions),
            correlation_group=f"sign:{sign.sign_id}",
        ))
    return out


def resolve_followup(check: str, *, text: str, words_now: int, words_at_open: int,
                     usual_words: Optional[float]) -> Optional[Dict[str, Any]]:
    """Read a later line of the same person as the answer to an open question. None means it showed nothing yet."""
    valence = valence_of(text)
    if check == "valence_next":
        if valence == "positive":
            return {"result": "good_news", "supports": ["excitement"], "weakens": ["frustration", "anger"],
                    "observation": "the next line leaned toward good news", "materiality": 0.7}
        if valence == "negative":
            return {"result": "blocked", "supports": ["frustration", "anger"], "weakens": ["excitement"],
                    "observation": "the next line leaned toward something in the way", "materiality": 0.7}
        return None
    if check == "length_returns":
        reference = usual_words if usual_words and usual_words >= 4 else float(max(words_at_open * 3, 6))
        if words_now >= 0.7 * reference:
            return {"result": "returned", "supports": [], "weakens": ["fatigue", "sadness", "frustration"],
                    "observation": "the next line was back to their usual length", "materiality": 0.5}
        if words_now <= 0.5 * reference:
            return {"result": "sustained", "supports": ["fatigue", "sadness", "frustration"], "weakens": [],
                    "observation": "the next line stayed short", "materiality": 0.5}
        return None
    if check == "clarified":
        folded = (text or "").casefold()
        if PLAYFUL_CLARIFIER.search(folded) or LAUGHTER.search(text or ""):
            return {"result": "playful", "supports": [], "weakens": ["frustration", "anger"],
                    "observation": "a later line played it off as a joke", "materiality": 0.6}
        if valence == "negative" or SARCASM.search(folded):
            return {"result": "meant", "supports": ["frustration", "anger"], "weakens": ["excitement"],
                    "observation": "a later line kept the same edge", "materiality": 0.6}
        return None
    return None
