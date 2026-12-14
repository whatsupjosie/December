"""Start the real host (run_reach.py) with a scripted stand-in for the local form-filler model.
Only FormFiller.fill is replaced (no llama.cpp model here); everything after it is the real code.
Usage: python3 host_with_stand_in_filler.py <repo> <diag.jsonl> -- run_reach args..."""
import json, os, runpy, sys
repo, diag = sys.argv[1], sys.argv[2]
args = sys.argv[sys.argv.index("--") + 1:]
os.chdir(repo); sys.path.insert(0, repo)
from modules import affect_form_filler as aff, situation_reading as sr

def form(**kw):
    base = {"events": [], "self_report": "none", "self_report_plain": False, "tone": "plain",
            "asked_for": "none", "asked_for_resources": False, "worry_loop": False,
            "correction": {"present": False, "rejected": "", "stated_instead": ""},
            "unclear_referent": "", "alternatives": [], "would_change_my_mind": ""}
    base.update(kw); return base

def fill(self, text, recent_turns=None, rejected_readings=None):
    t = text.lower()
    if "died" in t:
        return form(events=[{"kind": "loss", "whose": "theirs", "weight": "heavy", "when": "now",
                             "summary": "mum died"}], self_report="fine", self_report_plain=True)
    if "i'm fine" in t or "im fine" in t:
        return form(self_report="fine", self_report_plain=True)
    return form()
aff.FormFiller.fill = fill
aff.FormFiller.unavailable_reason = None

_read = sr.SituationReader.read
def read(self, text, f, **kw):
    out = _read(self, text, f, **kw)
    with open(diag, "a") as fh:
        fh.write(json.dumps({"text": text, "move": out.get("move"), "band": out.get("band"),
                             "p": out.get("p_internal"), "gap": bool(out.get("gap")),
                             "evidence": {e["family"]: round(e["llr"], 2) for e in out.get("evidence", [])},
                             "check_bar": out.get("check_bar")}) + "\n")
    return out
sr.SituationReader.read = read
sys.argv = ["run_reach.py"] + args
runpy.run_path(os.path.join(repo, "run_reach.py"), run_name="__main__")
