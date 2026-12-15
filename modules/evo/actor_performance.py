"""Actor intent -> EVO delivery and portable Alpha performance instructions.

This is a read-only consumer of EVO's committed semantic revision. Character
intent is supplied by the director/character agent, never guessed from audience
sentiment. No speech is synthesized and no physical hand or prop is fabricated
by this adapter.
"""
from dataclasses import dataclass, asdict
import math
from .prosody_engine import EmotionalState

EMOTIONS = {
    "neutral": (.5,.3,.5,.2,"neutral"),
    "joy": (.95,.65,.7,.2,"happy"),
    "amusement": (.95,.8,.6,.2,"laugh"),
    "grief": (.06,.28,.18,.65,"sad"),
    "fear": (.08,.95,.12,.9,"surprised"),
    "anger": (.08,.9,.85,.9,"neutral"),
    "surprise": (.5,.85,.35,.6,"surprised"),
    "embarrassment": (.22,.68,.22,.6,"sad"),
}
VOCALS = ("silent","speak","whisper","shout","scream","cry","laugh","gasp")
GESTURES = ("none","wave","point","phone","handshake","clap","protect","shrug")
@dataclass(frozen=True)
class ActorIntent:
    performer_id: str
    emotion: str = "neutral"
    intensity: float = 1.0
    vocal: str = "silent"
    gesture: str = "none"
    def __post_init__(self):
        if not isinstance(self.performer_id,str) or not self.performer_id.strip() or len(self.performer_id)>80:
            raise ValueError("invalid performer id")
        if self.emotion not in EMOTIONS or self.vocal not in VOCALS or self.gesture not in GESTURES:
            raise ValueError("unsupported actor intent")
        if isinstance(self.intensity,bool) or not isinstance(self.intensity,(int,float)) or not math.isfinite(self.intensity) or not 0<=self.intensity<=1:
            raise ValueError("intensity must be between zero and one")
    def emotional_state(self):
        v,a,d,t,_=EMOTIONS[self.emotion]
        i=self.intensity
        return EmotionalState(valence=.5+(v-.5)*i,arousal=.3+(a-.3)*i,
            dominance=.5+(d-.5)*i,tension_score=.2+(t-.2)*i,
            expression_velocity=a*i,breathing_rate_bpm=15+12*a*i,
            breathing_depth=.3+.3*a*i)

def apply_vocal_direction(params, intent):
    """Provider-neutral direction; not a promise the selected TTS can sing or scream."""
    i=intent.intensity
    def blend(a,b):return a+(b-a)*i
    shapes={
        "whisper":(.84,.48,.42,.6),
        "shout":(1.08,.92,.75,.12),
        "scream":(1.15,1.,.95,.10),
        "cry":(.78,.85,.82,.85),
        "laugh":(1.10,.95,.90,.28),
        "gasp":(1.05,.9,.7,.35),
    }
    if intent.vocal in shapes:
        rate,pitch_range,style,pause=shapes[intent.vocal]
        params.speech_rate=max(.7,min(1.4,blend(params.speech_rate,rate)))
        params.pitch_range=blend(params.pitch_range,pitch_range)
        params.style_exaggeration=blend(params.style_exaggeration,style)
        params.pause_after_sentence=blend(params.pause_after_sentence,pause)
        if intent.vocal in ("cry","laugh","gasp","whisper"):
            params.breath_audibility=blend(params.breath_audibility,.55)
            params.breath_mode="emotional"
    return params

def actor_packet(intent, delivery, synthesis, semantic, trajectory=None):
    i=intent.intensity
    mood=EMOTIONS[intent.emotion][4]
    # Limited to the morphs currently in the Foundry GLB. Additional poses,
    # tears and glove/prop animation are requested capabilities, not present.
    available=("happy","laugh","surprised","neutral","sad")
    weights={key: (i if key==mood else 0.) for key in available}
    packet = {"version":1,"performer_id":intent.performer_id,
            "semantic_revision":semantic.revision if semantic is not None else None,
            "voice_semantic_revision":synthesis.semantic_revision,
            "intent":asdict(intent),"expression":mood,"weights":weights,
            "energy":{"turbulence":round(delivery.arousal*i,3),
                      "brightness":round(.35+.65*delivery.valence,3),
                      "tension":round(delivery.tension_score,3)},
            "motion":{"tremble":round(delivery.tension_score*i,3)},
            "voice":{"rate":synthesis.speech_rate,"pitch_shift_st":synthesis.pitch_shift_st,
                     "style":synthesis.style_exaggeration,"mode":intent.vocal,
                     "pitch_range":synthesis.pitch_range,"breath":synthesis.breath_audibility,
                     "pause_after_sentence":synthesis.pause_after_sentence,
                     "profile":"alpha","audio_rendered":False},
            "requested_gesture":intent.gesture,
            "hands_required":intent.gesture!="none",
            "tears_requested":intent.emotion=="grief" and intent.vocal=="cry",
            "unimplemented":["glove_gesture","tears","nonverbal_audio","energy_motion_binding"]}
    ring_profiles={"neutral":(.55,.8,1,0),"joy":(.95,1.1,1,.025),"amusement":(1.4,1.2,1,.04),"grief":(.18,.4,.48,-.035),"fear":(2.1,1.15,.85,-.085),"anger":(2.4,1.25,1,.09),"surprise":(1.55,1.15,1,-.03),"embarrassment":(.75,.78,.85,.055)}
    p=ring_profiles[intent.emotion]
    baseline=ring_profiles["neutral"]
    packet["rear_ring"]={k:round(a+(b-a)*i,3) for k,a,b in zip(("swirl_speed","brightness","saturation","hue_shift"),baseline,p)}
    if trajectory is not None:
        packet["affect_trajectory"] = trajectory
        packet["motion"]["orienting"] = trajectory["orienting"]
        packet["motion"]["bracing"] = trajectory["bracing"]
        packet["motion"]["residual"] = trajectory["previous_residual"]
        packet["energy"]["leakage"] = trajectory["regulation"]["leakage"]
        packet["energy"]["strain"] = trajectory["regulation"]["strain"]
    return packet
