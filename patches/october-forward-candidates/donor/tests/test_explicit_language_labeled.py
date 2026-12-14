"""Accuracy regression for the explicit-language reader on hand-labeled sentences.

tests/data/explicit_language_labeled.json: 115 sentences, labeled valence (neg/pos/none)
and risk tier (none/possible/explicit).  HONEST CAVEAT: rounds 1 and 2 were first scored
BEFORE fixes (round 1: 17/21 = 81%, round 2: 14/25 = 56%) and were then fixed and
folded in, so this set only guards against regressions; it is NOT an accuracy estimate.
Add a FRESH batch each round, score it once before changing code, record the number in
the handoff, then fold it in.  Fresh-sentence accuracy was ~56-81%, so treat the reader
as a helpful first pass, not a classifier."""
import json
import os

from modules.explicit_language import explicit_evidence, read_expressed

DATA = os.path.join(os.path.dirname(__file__), "data", "explicit_language_labeled.json")


def _label(text):
    r = read_expressed(text)
    e = explicit_evidence(r)
    val = "none"
    if e["present"]:
        val = "pos" if e["dimensions"].get("valence", 0.0) > 0 else "neg"
    elif r.risk_tier != "none":
        val = "neg"
    return val, r.risk_tier


def test_labeled_set_has_no_regressions():
    rows = json.load(open(DATA, encoding="utf-8"))
    wrong = [(x["text"], _label(x["text"]), (x["valence"], x["risk"]))
             for x in rows if _label(x["text"]) != (x["valence"], x["risk"])]
    assert not wrong, wrong


def test_no_explicit_risk_is_ever_missed_and_ordinary_text_never_raises_risk():
    rows = json.load(open(DATA, encoding="utf-8"))
    for x in rows:
        tier = read_expressed(x["text"]).risk_tier
        if x["risk"] == "explicit":
            assert tier == "explicit", x["text"]
        if x["risk"] == "none":
            assert tier == "none", x["text"]


def test_mixed_feelings_are_both_kept():
    got = {s["state"] for s in read_expressed("I'm exhausted but proud of this one").states}
    assert {"exhausted", "proud"} <= got
