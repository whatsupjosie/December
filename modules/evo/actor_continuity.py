"""Scoped acting continuity using the existing Affect Dynamics engine.

A fictional direction is evidence of intended performance, not a judgment
about a real person. Only an explicitly authorized, matching STANDARD
System Alex judgment may supplement that direction. No private memory is read.
"""
from collections import OrderedDict
from dataclasses import replace
import math
import threading
import time
from modules.affect_dynamics import AffectDynamics, AffectDynamicsProfile, AffectEvidence
from modules.emotional_orchestrator import SystemAlexJudgment

ALPHA_DYNAMICS = AffectDynamicsProfile(
    emotional_openness=.86, suppression_tendency=.22, leakage_sensitivity=.42,
    recovery_rate=.60, ambiguity_tolerance=.65, rupture_sensitivity=.65,
    internal_attack_sec=.75, internal_release_sec=12,
    expressive_attack_sec=.42, expressive_release_sec=5,
    orienting_attack_sec=.18, bracing_attack_sec=.65, bracing_release_sec=3,
)

def unit(x):
    return max(0.,min(1.,float(x)))

class ActorContinuity:
    def __init__(self, clock=time.monotonic, capacity=128, ttl=1800):
        self.clock=clock
        self.capacity=capacity
        self.ttl=ttl
        self.rows=OrderedDict()
        self.lock=threading.RLock()

    def observe(self, intent, *, scope, event_id, judgment=None):
        if not isinstance(scope,tuple) or len(scope)!=3 or not all(isinstance(x,str) and 0<len(x)<=160 for x in scope):
            raise ValueError("actor scope must be owner, session, asset")
        if not isinstance(event_id,str) or not 0<len(event_id)<=120:
            raise ValueError("actor event id required")
        if judgment is not None:
            if not isinstance(judgment,SystemAlexJudgment) or judgment.subject_id!=intent.performer_id or judgment.session_id!=scope[1] or judgment.data_class!="STANDARD":
                raise ValueError("unshareable or mismatched System Alex judgment")
        key=(*scope,intent.performer_id)
        with self.lock:
            now=self.clock()
            for k, row in list(self.rows.items()):
                if now-row[0]>self.ttl:self.rows.pop(k)
            row=self.rows.pop(key,None)
            engine,seen=(row[1],row[2]) if row else (AffectDynamics(ALPHA_DYNAMICS,clock=self.clock),OrderedDict())
            prior=engine.tick(now)
            fresh=event_id not in seen
            target=intent.emotional_state()
            if fresh:
                if judgment is not None:
                    engine.observe_judgment(judgment.to_dict())
                else:
                    # Explicit fictional direction; never fabricate Alex provenance.
                    engine.observe(AffectEvidence(event_id=event_id,timestamp=time.time(),
                        confidence=1.,baseline_quality=1.,state="director_intent",
                        arousal=target.arousal*2.5,valence=(target.valence*2-1)*2.5,
                        load=target.tension_score*2.5,tension=target.tension_score,
                        dramatic_intensity=intent.intensity,stakes=target.tension_score,
                        novelty=abs(target.valence-.5)*2))
                seen[event_id]=intent
                if len(seen)>128:seen.popitem(last=False)
            elif seen[event_id]!=intent:
                self.rows[key]=(now,engine,seen)
                raise ValueError("event id reused with different direction")
            result=engine.output()
            self.rows[key]=(now,engine,seen)
            while len(self.rows)>self.capacity:self.rows.popitem(last=False)
            # Retain a little of the immediately preceding physical state in
            # delivery, especially when the new direction is nominally calm.
            residual=unit(prior.internal["residual"])
            hold=min(.35,.1+.25*residual)
            delivery=replace(target,
                valence=unit(target.valence*(1-hold)+(.5+prior.internal["valence"]/5)*hold),
                arousal=unit(target.arousal*(1-hold)+unit(prior.internal["arousal"]/2.5)*hold),
                tension_score=unit(max(target.tension_score,prior.regulation["strain"]*.65)),
                expression_velocity=unit(max(target.expression_velocity,result.orienting)),
                micro_expression_active=result.orienting>.45)
            packet=result.to_dict()
            packet["source"]="system_alex" if judgment is not None else "director_intent"
            packet["event_id"]=event_id
            packet["new_event"]=fresh
            packet["previous_residual"]=residual
            return delivery,packet
