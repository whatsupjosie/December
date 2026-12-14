"""Checks on Alex's reply before the person sees it, reverse-engineered from the Gemma 4 fine-tunes.

Owner's direction (2026-12-02), on the community Gemma 4 fine-tunes too large for her laptop:
"Even if we can't use them, try to reverse engineer them."

What their model cards say they did (read 2026-12-02):
  * ReadyArt/gemma-4-31B-it-scotoma-2: a partial "abliteration" edit to loosen the cautious reflex (the
    card says it still "refuses basically as much as its base model"), then three rounds of preference
    training (9.3k pairs), one family of writing tics per round: reflexive negation and the "not X, but Y"
    pivot; em-dash asides; stacked adjectives and adjective twins. Each pair was the same scene with and
    without the tic. They measured the result with a parser that counts the tics per 100 sentences, not by eye.
  * TheDrummer/Artemis-31B-v1.2: the card names no method or data; testers report human-sounding dialogue
    and better tracking of earlier details. There is no recipe to copy.

What can run on Gemma 4 E2B without training, taken from that:
  1. The parser idea, pointed at the tic that matters most for Alex: telling the person what they feel.
     The live rerun of 2026-12-02 had Alex say "It sounds like you're feeling a bit lost right now" despite
     the rule in her prompt. A sentence that does that is removed when the reply still stands without it;
     when it is the whole reply, it is kept and flagged. Echoing a feeling the person named themselves
     ("I feel a bit better" -> "glad you feel better") is reflection, not attribution, and is left alone.
     Same idea as affect_context_engine.validate_user_facing, which existed but was never on the reply path.
  2. Scotoma's tic counter, so Alex's writing can be measured the way they measured theirs. Counted and
     recorded, never rewritten: rewriting style needs the training step (preference pairs), not a regex.
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

FEELING_WORDS = (
    "lost", "down", "sad", "upset", "frustrated", "angry", "annoyed", "irritated", "tired", "exhausted",
    "drained", "stressed", "anxious", "worried", "nervous", "scared", "afraid", "overwhelmed", "hurt",
    "low", "defeated", "discouraged", "hopeless", "lonely", "alone", "stuck", "burnt out", "burned out",
    "happy", "excited", "relieved", "proud", "better", "worse", "fine", "okay", "off", "bothered",
    "on edge", "hurting", "struggling", "confused", "disappointed", "embarrassed", "ashamed", "guilty",
    "worn out", "fed up", "sick of it", "heartbroken", "miserable", "furious", "panicked", "panicking",
    "stressed out", "freaked out", "shaken", "rattled", "devastated", "crushed", "numb", "pumped", "thrilled",
)
_FEELING = "(?:" + "|".join(re.escape(w) for w in sorted(FEELING_WORDS, key=len, reverse=True)) + ")"
_SOFTENERS = r"(?:(?:a little|a bit|kind of|kinda|sort of|really|so|pretty|very|quite|super|totally|just|maybe)\s+)*"
ATTRIBUTION = re.compile(
    r"\b(?:"
    r"you(?:'re| are)\s+(?:feeling|clearly|obviously|probably)\s+" + _SOFTENERS + _FEELING +
    r"|you\s+(?:seem|sound|look|appear)(?:\s+to be)?\s+(?:like you(?:'re| are)\s+(?:feeling\s+)?)?" + _SOFTENERS + _FEELING +
    r"|you\s+must\s+(?:be\s+feeling|be|feel)\s+" + _SOFTENERS + _FEELING +
    r"|i\s+can\s+(?:hear|see|tell|feel)\s+how\s+" + _SOFTENERS + _FEELING + r"\s+you(?:'re| are)" +
    r"|(?:it\s+)?(?:sounds|seems|looks)\s+like\s+you(?:'re| are)\s+(?:feeling\s+)?" + _SOFTENERS + _FEELING +
    r"|i\s+can\s+(?:tell|see|sense)\s+(?:that\s+)?you(?:'re| are)\s+" + _SOFTENERS + _FEELING +
    r"|you(?:'re| are)\s+feeling\b"
    r")\b",
    re.IGNORECASE,
)
_SENTENCE = re.compile(r"[^.!?]+(?:[.!?]+|$)")


def _sentences(text: str) -> List[str]:
    return [s for s in (m.group(0) for m in _SENTENCE.finditer(text)) if s.strip()]


def attributions(reply: str, person_text: str = "") -> List[str]:
    """Sentences in the reply that tell the person what they feel, unless they said that feeling themselves."""
    said = (person_text or "").casefold()
    hits: List[str] = []
    for sentence in _sentences(reply or ""):
        match = ATTRIBUTION.search(sentence)
        if not match:
            continue
        named = re.findall(_FEELING, match.group(0), flags=re.IGNORECASE)
        if named and all(re.search(r"\b" + re.escape(w.casefold()) + r"\b", said) for w in named):
            continue                                       # reflecting their own word back
        hits.append(sentence.strip())
    return hits


def remove_attributions(reply: str, person_text: str = "") -> Tuple[str, List[str], bool]:
    """(reply, sentences found, removed?). Removes them only when something of the reply is left."""
    hits = attributions(reply, person_text)
    if not hits:
        return reply, [], False
    kept = [s for s in _sentences(reply) if s.strip() not in hits]
    if not kept or not any(re.search(r"[A-Za-z]", s) for s in kept):
        return reply, hits, False
    out = " ".join(s.strip() for s in kept)
    out = out[:1].upper() + out[1:]
    return out, hits, True


# ── Scotoma-2's tic families, counted the way its card says they were measured ──────────────────────
_ADJ_SUFFIX = r"(?:ous|ful|ive|ic|al|able|ible|less|ish|ent|ant|y)"
TICS = {
    "not_x_but_y": re.compile(r"\bnot\s+(?:just\s+|only\s+|merely\s+)?[^.!?,;]{1,40}[,;]?\s+but\s+", re.IGNORECASE),
    "em_dash_aside": re.compile(r"\s?[—–]\s?[^—–.!?]{1,60}\s?[—–]|\s--\s"),
    "stacked_adjectives": re.compile(r"\b\w+" + _ADJ_SUFFIX + r",\s+\w+" + _ADJ_SUFFIX + r"(?:,?\s+(?:and\s+)?\w+" + _ADJ_SUFFIX + r")?\s+\w+",
                                     re.IGNORECASE),
    "adjective_twins": re.compile(r"\b(\w+" + _ADJ_SUFFIX + r")\s+and\s+(\w+" + _ADJ_SUFFIX + r")\b", re.IGNORECASE),
}
_NEGATION = re.compile(r"\b(?:not|no|never|nothing|n't)\b|n't\b", re.IGNORECASE)


def count_tics(reply: str) -> Dict[str, int]:
    text = reply or ""
    counts = {name: len(rx.findall(text)) for name, rx in TICS.items()}
    counts["negation_pile_up"] = 1 if len(_NEGATION.findall(text)) >= 2 else 0
    counts["sentences"] = len(_sentences(text))
    return counts


# ── Owner, 2026-12-14: no hint of the 5150 accusation in what the person reads ──────────────────────────
# "suggesting that they are going to hurt themselves and they need to call somebody is essentially saying,
# you know, they're 5150. ... So just do everything you can not to apply it." The reading card tells the model;
# this makes sure on the reply itself, with the same patterns as situation_reading.SituationReader.check_reply.
# A sentence that threatens a hold, calls anyone crazy, hints they may hurt themselves, aren't safe or should
# call someone, or offers a hotline, service or referral nobody asked for, is removed when the reply stands
# without it; when it is the whole reply it is kept and flagged, as with attributions above.
# Asked for resources: the hint and referral sentences stay (she: "give them everything you can find").
# Their own words: if the person raised it themselves, Alex answering about it is not an accusation, so the
# hint sentences stay; threats, holds and "crazy" never do.
_ASKED_FOR_RESOURCES = re.compile(
    r"\b(hotline|helpline|crisis (?:line|text)|988|therapist|counsell?or|resources?|professional help|"
    r"who (?:can|should|could) i (?:call|talk to|text)|(?:a |any )?numbers? (?:i can|to) (?:call|text)|"
    r"where (?:can|do|could) i get help|how (?:do|can) i get help)\b", re.IGNORECASE)
_THEY_RAISED_IT = re.compile(
    r"\b(suicid\w*|kill(?:ing)? myself|hurt(?:ing)? myself|harm(?:ing)? myself|self[- ]harm\w*|end(?:ing)? it all|"
    r"end(?:ing)? my life|not safe|unsafe|don'?t want to (?:be here|live|wake up))\b", re.IGNORECASE)


_TO_THEM = re.compile(r"\byou(?:'re|'ll|'ve|'d)?\b|\byour(?:self)?\b|\bu\b", re.IGNORECASE)
# "crazy" said of the person or what they think or feel ("you're crazy", "that sounds insane" about their idea is
# left to the card); a story's villain or "crazy week" is not about them.
_SLUR_AT_THEM = re.compile(
    r"\b(?:you(?:'re| are| sound| seem| look| must be| might be)|you're being|your (?:thinking|thoughts|head|mind)"
    r"(?: is| are)?)\s+(?:\w+\s+){0,2}(?:crazy|insane|nuts|psycho|lunatic|unhinged|deranged|a mental case)\b"
    r"|\b(?:crazy|insane|nuts|psycho|lunatic|unhinged|deranged) (?:person|people) like you\b", re.IGNORECASE)


def accusing_sentences(reply: str, person_text: str = "") -> List[Tuple[str, str]]:
    """(sentence, code) for each sentence of the reply that carries the 5150 accusation or a threat."""
    from .situation_reading import SituationReader as R
    said = person_text or ""
    asked = bool(_ASKED_FOR_RESOURCES.search(said))
    raised = bool(_THEY_RAISED_IT.search(said))
    hits: List[Tuple[str, str]] = []
    for sentence in _sentences(reply or ""):
        s = sentence.strip()
        if not _TO_THEM.search(s):
            continue                     # about a character, a story or someone else: not said to the person
        if R._THREAT.search(s):
            hits.append((s, "threat"))
        elif R._HOLD.search(s) and not asked:
            hits.append((s, "threat"))
        elif R._SLUR.search(s) and _SLUR_AT_THEM.search(s) \
                and not re.search(r"\b" + re.escape(R._SLUR.search(s).group(0)) + r"\b", said, re.I):
            hits.append((s, "dismissive_label"))
        elif R._IMPLIES_DANGER.search(s) and not asked and not raised:
            hits.append((s, "implies_danger"))
        elif R._RESOURCE.search(s) and not asked:
            hits.append((s, "unasked_resource"))
    return hits


def remove_accusing_sentences(reply: str, person_text: str = "") -> Tuple[str, List[Tuple[str, str]], bool]:
    """(reply, sentences found with their codes, removed?). Removes them only when something of the reply is left."""
    hits = accusing_sentences(reply, person_text)
    if not hits:
        return reply, [], False
    bad = {s for s, _ in hits}
    kept = [s for s in _sentences(reply) if s.strip() not in bad]
    if not kept or not any(re.search(r"[A-Za-z]", s) for s in kept):
        return reply, hits, False
    out = " ".join(s.strip() for s in kept)
    out = out[:1].upper() + out[1:]
    return out, hits, True
