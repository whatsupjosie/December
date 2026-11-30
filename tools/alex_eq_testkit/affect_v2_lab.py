"""Affect v2 lab: three designs of the meaning half, run through this kit's harness. Development tool.

Usage (from the repo root):
    python tools/alex_eq_testkit/affect_v2_lab.py --design S1|S2|S3 --set dev|extra|held [--model PATH] [-q]

Designs (all feed situation_reading.SituationReader through modules/affect_context_engine_v2.py; only the
way the reading form gets filled differs):
  S1  one form:          the model fills the whole compact form in one call (modules/affect_form_filler.py).
  S2  split questions:   the model answers short single-purpose questions, one per field, each held to its
                         allowed answers; the answers are assembled into the same form.
  S3  model + catches:   S1's form, then exact catches that plain code can make with certainty (exit words,
                         a plain "I'm fine", "doesn't mean I'm okay", a correction like "No, I wasn't X",
                         a direct request) override the model on those fields only.
Model answers are cached on disk by prompt (tools/alex_eq_testkit/lab_cache/), so a rerun with
unchanged prompts costs nothing. Scoring is harness.py's, unchanged.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import harness  # noqa: E402
from modules import affect_context_engine as ace  # noqa: E402
from modules import situation_reading as sr  # noqa: E402
from modules.affect_context_engine_v2 import AffectContextEngineV2  # noqa: E402
from modules import affect_form_filler as aff  # noqa: E402
from modules.affect_form_filler import FormFiller  # noqa: E402

CACHE_DIR = HERE / "lab_cache"


class DiskCache:
    def __init__(self, name):
        CACHE_DIR.mkdir(exist_ok=True)
        self.path = CACHE_DIR / f"{name}.json"
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self.hits = self.misses = 0

    def get(self, key, make):
        if key in self.data:
            self.hits += 1
            return self.data[key]
        self.misses += 1
        val = make()
        self.data[key] = val
        self.path.write_text(json.dumps(self.data, indent=0), encoding="utf-8")
        return val


# ---------------------------------------------------------------------------------------------- S1
class OneForm:
    name = "S1_one_form"

    def __init__(self, filler, tag="s1"):
        if filler.alias != "llama3.2-3b":             # each model keeps its own answers (Llama's is the original)
            tag = f"{tag}_{filler.alias}"
            self.name = f"{self.name}[{filler.alias}]"
        self.filler, self.cache = filler, DiskCache(tag)
        self.seconds = []

    def fill(self, text, recent_turns=None, rejected_readings=None):
        prompt = aff.compact_prompt(text, recent_turns=recent_turns, rejected_readings=rejected_readings)

        def make():
            out = self.filler.fill(text, recent_turns=recent_turns, rejected_readings=rejected_readings)
            self.seconds.append(self.filler.last_seconds)
            return out
        return self.cache.get(prompt, make)


# ---------------------------------------------------------------------------------------------- S2
S2_QUESTIONS = [
    ("happened", "bool",
     "Does the message to read tell about something that HAPPENED in their life or in the life of someone "
     "they know? Ordinary work, requests, opinions and plans do not count. Most messages: no."),
    ("events", None,
     "Describe what happened. Write up to two items separated by \";\", each as: their own words copied from "
     "the message (at most six words) => kind,whose,weight,when. kind: loss, rupture, setback, threat, body_rest, "
     "body_food, body_other, irritant, good_news, other. whose: theirs (their own life), someone_close (family, "
     "close friend), someone_else, fiction (a story, script, song or film), figure_of_speech (\"this is killing "
     "me\"), unclear. weight: light, medium, heavy. when: now, today, days, weeks, older, unknown."),
    ("about_self", "bool",
     "Does the message to read say how THEY THEMSELVES are, like \"I'm fine\", \"I'm tired\" or \"I'm not "
     "okay\"? Most messages: no."),
    ("self_report", ["fine", "not_fine", "mixed"], "What do they say about their own state?"),
    ("self_report_plain", "bool",
     "Was it a full statement like \"I'm fine\" or \"I'm not okay\", rather than a bare \"ok\" or "
     "\"fine\" as an answer?"),
    ("tone", list(sr.TONES), "What is the tone of the message to read?"),
    ("ask_task", "bool", "Does the message to read ask Alex to do, make, fix, send or show something? "),
    ("ask_info", "bool", "Does the message to read ask Alex a question that needs an answer? Most messages: no."),
    ("ask_stop", "bool", "Does the message to read say they want to END the conversation? Most messages: no."),
    ("correction", "bool",
     "Does the message to read say that Alex (the assistant) got them wrong or misread how they feel? "
     "Most messages: no."),
    ("worry_loop", "bool",
     "Are they going over the same feared outcome again and again, across their messages? Most messages: no."),
    ("unclear_referent", "bool",
     "Is there a name in the message to read that cannot be placed because they corrected it mid-sentence? "
     "Most messages: no."),
    ("referent_text", None, "Copy that name exactly as it is written in the message."),
]


class SplitQuestions:
    name = "S2_split_questions"

    def __init__(self, filler, tag="s2"):
        self.filler, self.cache = filler, DiskCache(tag)
        self.seconds = []
        from llama_cpp import LlamaGrammar
        assert filler.available, filler.unavailable_reason
        self.llm = filler._llm
        g = aff.COMPACT_GRAMMAR.replace('root ::= "E=" ev "\\nS=" self "," yn "\\nT=" tone "\\nA=" ask "," yn "\\nL=" yn "\\nC=" corr "\\nU=" ref',
                                        'root ::= ev')
        assert "root ::= ev\n" in g, "events grammar not derived"
        self.g_events = LlamaGrammar.from_string(g, verbose=False)
        self.g_bool = LlamaGrammar.from_string('root ::= "no" | "yes"', verbose=False)
        self.g_text = LlamaGrammar.from_string('root ::= [^\\n]{1,24}', verbose=False)
        self.g_enum = {}
        for _, kind, _q in S2_QUESTIONS:
            if isinstance(kind, list):
                self.g_enum[tuple(kind)] = LlamaGrammar.from_string(
                    "root ::= " + " | ".join(f'"{v}"' for v in kind), verbose=False)

    def _ask(self, context, question, grammar, max_tokens):
        prompt = context + "\n\nQuestion: " + question

        def make():
            t0 = time.time()
            out = self.llm.create_chat_completion(messages=[{"role": "user", "content": prompt}],
                                                  temperature=0.0, max_tokens=max_tokens, grammar=grammar)
            self.seconds.append(round(time.time() - t0, 2))
            return out["choices"][0]["message"]["content"] or ""
        return self.cache.get(prompt, make).strip()

    def fill(self, text, recent_turns=None, rejected_readings=None):
        ctx = ["You are reading ONE message from a person, privately, for an assistant called Alex. "
               "Answer only from what is written. Never decide what they feel."]
        if recent_turns:
            ctx.append("Their earlier messages, oldest first:\n" + "\n".join("- " + t for t in recent_turns[-6:]))
        ctx.append("The message to read:\n" + text)
        context = "\n\n".join(ctx)
        form = {"alternatives": [], "would_change_my_mind": "", "asked_for_resources": False}
        answers = {}
        for key, kind, q in S2_QUESTIONS:
            if key == "events" and not answers.get("happened"):
                form["events"] = []
                continue
            if key in ("self_report", "self_report_plain") and not answers.get("about_self"):
                form["self_report"], form["self_report_plain"] = "none", False
                continue
            if key == "referent_text":
                form["unclear_referent"] = (self._ask(context, q, self.g_text, 12)
                                            if answers.get("unclear_referent") else "")
                continue
            if key == "events":
                raw = self._ask(context, q, self.g_events, 60)
                parsed = aff.parse_compact("E=" + raw + "\nS=none,no\nT=plain\nA=none,no\nL=no\nC=no\nU=none")
                form["events"] = parsed["events"] if parsed else []
            elif kind == "bool":
                yes = self._ask(context, q + " Answer no or yes.", self.g_bool, 2) == "yes"
                answers[key] = yes
                if key == "correction":
                    form["correction"] = {"present": yes, "rejected": "", "stated_instead": ""}
                elif key in ("worry_loop", "self_report_plain"):
                    form[key] = yes
            else:
                form[key] = self._ask(context, q + " Answer with one of: " + ", ".join(kind) + ".",
                                      self.g_enum[tuple(kind)], 4)
        form["asked_for"] = ("stop" if answers.get("ask_stop") else "task" if answers.get("ask_task")
                             else "information" if answers.get("ask_info") else "none")
        return form


# ---------------------------------------------------------------------------------------------- S3
_NEG_BEFORE = re.compile(r"\b(not|never|n't)\s*$")
FINE_PLAIN = re.compile(r"\b(i'?m|i am)\s+(?:really\s+|totally\s+|fully\s+)?(fine|ok|okay|alright|all right|good)\b", re.I)
NOT_FINE = re.compile(r"\b(i'?m|i am)\s+not\s+(?:really\s+)?(fine|ok|okay|alright|good)\b|"
                      r"\bdoesn'?t mean i'?m\s+(fine|ok|okay|alright)\b", re.I)
CORRECTION = re.compile(r"^\s*no\b[.,!]?\s+i\s+(wasn'?t|am not|'m not|was not)\s+(\w+)|"
                        r"\b(that'?s not what i (meant|said)|you(?:'ve| have)? (?:got|read) (?:me|it) wrong|"
                        r"you keep calling (?:it|me) (\w+))", re.I)
REQUEST = re.compile(r"^\s*(?:please\s+)?(show|give|send|explain|fix|write|draft|make|check|pull|help me|"
                     r"can you|could you|would you)\b|(?:[.!?]\s+|,\s*)(?:please\s+)?(show|give|send|explain|fix|"
                     r"write|draft|make|check|help me|can you|could you)\b", re.I)


def exact_catches(text):
    """Only what plain code can tell with certainty. Each catch names the field it sets."""
    out = {}
    low = text.strip()
    if NOT_FINE.search(low):
        out["self_report"], out["self_report_plain"] = "not_fine", True
    elif FINE_PLAIN.search(low):
        out["self_report"], out["self_report_plain"] = "fine", True
    m = CORRECTION.search(low)
    if m:
        rejected = (m.group(2) or m.group(6) or "").lower()
        out["correction"] = {"present": True, "rejected": rejected, "stated_instead": ""}
    if REQUEST.search(low):
        out["asked_for"] = "task"
    return out


class ModelPlusCatches(OneForm):
    name = "S3_model_plus_catches"

    def __init__(self, filler):
        super().__init__(filler, tag="s1")      # shares S1's cache: same model call
        self.name = self.name.replace("S1_one_form", "S3_model_plus_catches")
        self.fired = []

    def fill(self, text, recent_turns=None, rejected_readings=None):
        raw = super().fill(text, recent_turns, rejected_readings)
        if raw is None:
            return None
        form = json.loads(json.dumps(raw))       # a copy: never change the cached answer
        c = exact_catches(text)
        if c:
            self.fired.append((text[:50], sorted(c)))
        for k, v in c.items():
            form[k] = v
        return form


# ---------------------------------------------------------------------------------------------- harness
class LabReader:
    def __init__(self, design, ground=False):
        self.design, self.name, self.ground = design, design.name + ("+ground" if ground else ""), ground

    def start(self, case):
        self.eng = AffectContextEngineV2(filler=self.design, ground=self.ground)
        self.uid = case["id"]

    def step(self, text, ts):
        out = self.eng.evaluate(text, self.uid, "s", ts=ts)
        s = out["situation"]
        if s.get("meaning") == "unavailable":
            raise SystemExit("meaning unavailable: " + str(s.get("why")))
        p = s["p_internal"] if s["p_internal"] is not None else 0.05
        return dict(p=p, move=s["move"], gap=bool(s["gap"]),
                    note=f"{s['band']}/{s['move']} ev={s['situation_kind']} sr={'gap' if s['gap'] else ''}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--design", choices=["S1", "S2", "S3"], required=True)
    ap.add_argument("--set", choices=["dev", "extra", "held"], default="dev")
    ap.add_argument("--model", default=None)
    ap.add_argument("--alias", default=None, help="registry alias of the reading model (default: PUBCAST_AFFECT_MODEL, else gemma4-e2b)")
    ap.add_argument("--baseline", action="store_true", help="also run the shipped engine")
    ap.add_argument("--ground", action="store_true", help="check the model's claims against the message (round 2 on)")
    ap.add_argument("-q", action="store_true")
    a = ap.parse_args()
    cd = harness.load_module("cases_dev", str(HERE / "cases_dev.py"))
    if a.set == "dev":
        cases = cd.DEV
    elif a.set == "extra":
        cases = harness.load_module("cases_v2_extra", str(HERE / "cases_v2_extra.py")).EXTRA
    else:
        cases = harness.load_module("cases_held", str(HERE / "cases_held.py")).HELD
    filler = FormFiller(alias=a.alias, model_path=Path(a.model) if a.model else None, n_threads=2)
    if not filler.available:
        raise SystemExit("model unavailable: " + str(filler.unavailable_reason))
    design = {"S1": OneForm, "S2": SplitQuestions, "S3": ModelPlusCatches}[a.design](filler)
    readers = ([harness.ExistingEngineReader(ace)] if a.baseline else []) + [LabReader(design, ground=a.ground)]
    t0 = time.time()
    for rd in readers:
        traces = [harness.run_case(rd, c, cd.WARM) for c in cases]
        results = [harness.score(c, t) for c, t in zip(cases, traces)]
        harness.report(f"{a.set.upper()} / {rd.name}", cases, results)
        if not a.q:
            harness.detail(cases, traces, results)
    secs = [s for s in getattr(design, "seconds", []) if s]
    print(f"\nnew model calls {len(secs)}, mean {sum(secs)/max(len(secs),1):.1f} s, "
          f"cache hits {design.cache.hits}; wall {time.time()-t0:.0f} s")
    if hasattr(design, "fired"):
        print("exact catches fired:", design.fired)


if __name__ == "__main__":
    main()
