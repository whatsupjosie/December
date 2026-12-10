import sys
sys.path[:0] = ["/tmp/peqwork/ma", "/tmp/peqwork/ma/modules"]
from cre_eq.models import ObservationPacket, Baseline
from peq.system import PEQSystem
sysm = PEQSystem()
calm = Baseline(capitalization_ratio=0.02, punctuation_intensity=0.0)
loud = Baseline(capitalization_ratio=0.45, punctuation_intensity=0.5)
lines = ["OH MY GOD it worked!!!", "keep grinning at my screen", "so happy, it worked", "ugh. fine. whatever", "everything is fine"]
def run(text, base):
    r = sysm.assess(ObservationPacket(subject_id="x", is_primary_user=True, text=text, baseline=base))
    s = r.state
    top = sorted(s.posterior_distribution.items(), key=lambda kv: -kv[1])[:3]
    return s.leading_state, round(s.operational_confidence, 2), [(k, round(v, 2)) for k, v in top]
for t in lines:
    print(t)
    for name, b in (("no usual     ", None), ("calm person  ", calm), ("loud person  ", loud)):
        print("   ", name, run(t, b))
