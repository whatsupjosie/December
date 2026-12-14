"""Read-only capability comparison; invoke with an explicit source root."""
from __future__ import annotations
import importlib, inspect, json, sys
from pathlib import Path
from types import SimpleNamespace
root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
affect = importlib.import_module("modules.affect_context_engine")
broker = importlib.import_module("modules.emotional_orchestrator")
bridge = importlib.import_module("modules.alex_jeremy_bridge")
result = {}
params = inspect.signature(affect.PersonalBaseline.update).parameters
b = affect.PersonalBaseline()
def update(b, values, at, session):
    kw = {}
    if "observed_at" in params: kw["observed_at"] = at
    if "session_id" in params: kw["session_id"] = session
    b.update(values, **kw)
for i in range(14): update(b, {"msg_length": 50.0}, 1000+i*5, "one-session")
result["baseline_after_14_turns_in_one_burst"] = b.maturity
result["baseline_time_and_session_metadata"] = {k: k in b.to_dict() for k in ("first_seen_at", "last_seen_at", "session_ids", "recent_mean")}
b = affect.PersonalBaseline()
for day,sid in ((0,"a"),(3,"b"),(7,"c")):
    for i in range(8): update(b, {"load_proxy":0.0},1000+day*86400+i,sid)
for i in range(20): update(b,{"load_proxy":1.0},1000+8*86400+i,"d")
result["slow_baseline_after_20_changed_turns"] = round(b.mean["load_proxy"],6)
result["recent_mean_after_20_changed_turns"] = round(b.recent_mean["load_proxy"],6) if hasattr(b,"recent_mean") else None
result["cross_turn_cause_confidence_helper"] = hasattr(affect,"apply_cause_stability")
if result["cross_turn_cause_confidence_helper"]:
    result["cause_confidence_first_vs_fourth_turn"] = [affect.apply_cause_stability(raw_confidence=.98,supporting_turns=n)["confidence"] for n in (1,4)]
reader = getattr(affect,"extract_explicit_self_report",None)
result["explicit_first_person_channel"] = reader is not None
if reader:
    result["explicit_examples"] = {s:reader(s)["present"] for s in ("I am overwhelmed", "I can't find the file", "I'm not scared", "I'm fine")}
sig=broker.EmotionSignal
signals=(sig(source="participant_self_report",subject_id="u",session_id="s",observed_at=1000.0,confidence=.70,dimensions={"load":.9},provenance="stated experience"),sig(source="eq",subject_id="u",session_id="s",observed_at=1000.0,confidence=.95,dimensions={"load":.1},provenance="pattern observer"))
bundle=broker.EmotionalEvidenceBundle(schema="probe",subject_id="u",session_id="s",generated_at=1000.0,signals=signals,sources=tuple(s.source for s in signals),provenance=tuple(s.provenance for s in signals))
j=broker.SystemAlexAdjudicator().adjudicate(bundle)
result["self_report_vs_higher_confidence_observer"]={"selected":j.selected_source["load"],"value":j.dimensions["load"],"disagreement":j.disagreement["load"]}
j=SimpleNamespace(schema="probe",conversation_signals={},dimensions={"valence":.8},disagreement={},selected_source={"valence":"participant_self_report"})
g=bridge.AlexJeremyBridge._conversation_guidance(j)
result["response_guidance_keys"]=sorted(g)
result["celebration_need"] = any(x.get("need")=="celebrate_with" for x in g.get("needs",[]))
packet = {"tone_guidance":"neutral", "fragility_level":0.0, "do_not_touch":[], "active_threads":[],
          "emotional_coordination":{"conversation_signals":{"processing_time_pressure":1.0,"inquiry_pressure":1.0}},
          "meet_them_at":"LEGACY_POLICY_SENTINEL", "system_alex_guidance":g}
bare = bridge.AlexJeremyBridge.__new__(bridge.AlexJeremyBridge)
bare.current_packet = lambda **kw: packet
whisper = bare.jeremy_whisper(user_id="u",session_id="s")
result["canonical_response_guidance_overrides_conflicting_legacy"] = "LEGACY_POLICY_SENTINEL" not in whisper
result["whisper_probe"] = whisper
result["clinical_source_flag_enforced"]=False
b=broker.EmotionalOrchestrator(clock=lambda:1000.0)
b.publish_secondary(source="peq",subject_id="u",session_id="s",confidence=.95,dimensions={"load":.9},provenance="observer")
result["clinical_source_flag_enforced"]="load" not in b.adjudicate(subject_id="u",session_id="s").dimensions
try:
    sig(source="eq",subject_id="u",session_id="s",observed_at=1000.0,confidence=1.0,dimensions={"load":float("nan")},provenance="invalid")
    result["nonfinite_evidence_rejected"]=False
except ValueError: result["nonfinite_evidence_rejected"]=True
result["initiative_module"]=(root/"modules/pubpartner_initiative.py").is_file()
print(json.dumps(result,indent=2))
