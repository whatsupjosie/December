import sys, os
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "modules"))
from cre_eq.models import ObservationPacket, Baseline
from peq.system import PEQSystem
peq = PEQSystem()
calm = Baseline(capitalization_ratio=0.02, punctuation_intensity=0.0, avg_message_words=14.0)
lines = [
 "OH MY GOD it worked!!!", "keep grinning at my screen", "so happy, it worked",
 "ugh. fine. whatever", "everything is fine", "k", "fine.",
 "oh great, another error", "ok", "I guess maybe it's fine, I'm not sure",
 "i'm so tired of this, nothing works", "what if it breaks again and I lose it all",
 "lol that was hilarious", "WHY WON'T THIS WORK", "thanks, that helped a lot",
]
def top(text, base):
    r = peq.assess(ObservationPacket(subject_id="t", is_primary_user=True, text=text, recent_text=[], baseline=base), stakes=0.5)
    s = r.state
    return s.leading_state, round(s.operational_confidence, 2)
for t in lines:
    print(f"{t[:44]:46} none={top(t,None)}  calm={top(t,calm)}")
