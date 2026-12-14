"""The owner's decision 6 (2026-12-14): when Alex may question what a person says about themselves.

Her words: "We need to have a confidence threshold that is significantly larger than 50% to actively question
and challenge the user's words to their face. I think it's okay to do that when the subject does get serious,
but we have to be very, very, very careful. And if the user doubles and triples down on the fact, then we have
to leave it alone and respect that. Because we are not there in person. We are not their live, real-world
besties. And there's nothing we can do realistically."

Her follow-up the same day: "if they state the answer and it's the same, and we still disagree, perhaps we want
to give them a few replies, and if our confidence goes up or remains unwavered, perhaps suggest one more time that
maybe something isn't quite right. Don't say that something is wrong. Don't say that they're lying, or don't tell
them what they're really feeling according to us. Just open the door. ... And if they don't, if they walk on, or
tell us to close that fucker, we have to."

Synthetic people only. Forms are written by hand, as in tests/test_situation_reading.py.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from modules import situation_reading as sr  # noqa: E402
from modules.emotional_orchestrator import EmotionalOrchestrator, EmotionSignal  # noqa: E402

T0 = 1_700_000_000.0
LOW = {"affect": {"drivers": [{"feature": "msg_length", "z": -1.6}]},
       "reading": {"state": "depletion", "confidence": 0.9}, "meta": {"baseline_maturity": 1.0}}
STEADY = {"affect": {"drivers": []}, "reading": {"state": "steady", "confidence": 0.5},
          "meta": {"baseline_maturity": 1.0}}
VOICE = {"status": "observed", "pause_z": 3.0, "rate_z": -2.5}


def form(**kw):
    base = {"events": [], "self_report": "none", "self_report_plain": False, "tone": "plain",
            "asked_for": "none", "asked_for_resources": False, "worry_loop": False,
            "correction": {"present": False, "rejected": "", "stated_instead": ""},
            "unclear_referent": "", "alternatives": [], "would_change_my_mind": ""}
    base.update(kw)
    return base


def ev(kind="loss", whose="theirs", weight="heavy"):
    return {"kind": kind, "whose": whose, "weight": weight, "when": "now", "summary": "synthetic loss"}


FINE = dict(self_report="fine", self_report_plain=True)


class Person:
    def __init__(self, dials=None, voice=VOICE, style=LOW):
        self.r = sr.SituationReader(dials)
        self.i = 0
        self.voice, self.style = voice, style
        self.moves = []

    def says(self, text, f):
        out = self.r.read(text, f, ts=T0 + 60 * self.i, engine_payload=self.style, voice=self.voice)
        self.i += 1
        self.moves.append(out["move"])
        return out


def serious_and_says_fine(person, event=None):
    person.says("my mum died. i'm fine", form(events=[event or ev()], **FINE))
    for _ in range(3):
        last = person.says("ok", form())
    return last


# ---------------------------------------------------------------- when a gentle check is allowed
def test_serious_and_well_above_even_odds_gets_one_gentle_check_after_two_quiet_turns():
    p = Person()
    out = serious_and_says_fine(p)
    assert p.moves == ["acknowledge", "adjust_quietly", "adjust_quietly", "check_gently"]
    assert out["p_internal"] >= sr.OwnerDials().check_their_word_min_p
    card = p.r.build_card(out, "outside")
    assert "Check in once, gently" in card and "Their answer is the answer" in card
    assert "Do not tell them what they feel" in card


def test_below_the_bar_no_check():
    p = Person(dials=sr.OwnerDials(check_their_word_min_p=0.99))
    serious_and_says_fine(p)
    assert "check_gently" not in p.moves


def test_one_witness_is_not_enough():
    p = Person(voice=None, style=STEADY)          # only the event itself disagrees with "I'm fine"
    serious_and_says_fine(p)
    assert "check_gently" not in p.moves


def test_not_serious_no_check_even_when_strong():
    p = Person()
    serious_and_says_fine(p, ev(kind="setback", weight="medium"))
    assert "check_gently" not in p.moves


def test_someone_else_s_loss_is_not_their_matter():
    p = Person()
    serious_and_says_fine(p, ev(whose="someone_else"))
    assert "check_gently" not in p.moves


def test_what_they_asked_for_still_comes_first():
    p = Person()
    p.says("my mum died. i'm fine", form(events=[ev()], **FINE))
    for _ in range(3):
        p.says("can you fix this paragraph", form(asked_for="task"))
    assert "check_gently" not in p.moves and p.moves[-1] == "practical_help"


# ---------------------------------------------------------------- same answer, a few replies, one open door
def same_answer_then_wait(p, replies=3, style=LOW, voice=VOICE):
    serious_and_says_fine(p)
    p.says("yes, i'm fine", form(**FINE))
    p.style, p.voice = style, voice
    out = None
    for _ in range(replies):
        out = p.says("k", form())
    return out


def three_steps(p):
    same_answer_then_wait(p)                                 # check, same answer, three replies, open door
    p.says("i'm fine", form(**FINE))                         # the same answer again
    out = None
    for _ in range(3):
        out = p.says("k", form())
    return out


def test_same_answer_and_a_steady_reading_open_the_door_once_after_a_few_replies():
    p = Person()
    out = same_answer_then_wait(p)
    assert p.moves[4:] == ["adjust_quietly", "adjust_quietly", "adjust_quietly", "open_door"]
    card = p.r.build_card(out, "outside")
    assert "leave the door open" in card and "Don't say something is wrong" in card
    assert p.r.check_reply("It's okay if things aren't quite right. I'm here if you ever want to talk.", out) == []


def test_walking_on_past_the_open_door_closes_it_for_good():
    p = Person()
    same_answer_then_wait(p)
    for _ in range(12):
        out = p.says("k", form())
    assert p.moves.count("check_gently") == 1 and p.moves.count("open_door") == 1
    assert not {"ask_open", "offer", "check_gently", "open_door"} & set(p.moves[9:])
    assert out["gap"]["respected"] is True
    assert "leave it alone" in p.r.build_card(out, "outside")
    assert "questions_their_word" in {x["code"] for x in p.r.check_reply("Are you really okay though?", out)}


def test_when_the_reading_eases_after_their_answer_they_are_believed_and_no_door():
    p = Person()
    same_answer_then_wait(p, replies=6, style=STEADY, voice=None)
    assert "open_door" not in p.moves


def test_walking_on_after_the_check_closes_it():
    p = Person()
    serious_and_says_fine(p)
    for _ in range(8):
        out = p.says("anyway, the match last night", form())
    assert "open_door" not in p.moves and out["gap"]["respected"] is True


@pytest.mark.parametrize("closing", [form(asked_for="space"),
                                     form(correction={"present": True, "rejected": "upset", "stated_instead": "tired"})])
def test_telling_alex_to_drop_it_closes_it(closing):
    p = Person()
    serious_and_says_fine(p)
    p.says("i'm fine", form(**FINE))
    p.says("drop it", closing)
    for _ in range(6):
        p.says("k", form())
    assert "open_door" not in p.moves


@pytest.mark.parametrize("stage", ["check", "waiting", "door"])
def test_waving_it_off_at_any_stage_closes_it(stage):
    p = Person()
    if stage == "check":
        serious_and_says_fine(p)
    elif stage == "waiting":
        serious_and_says_fine(p)
        p.says("i'm fine", form(**FINE))
    else:
        same_answer_then_wait(p)
    p.r.record_reaction("waved_off")
    for _ in range(8):
        out = p.says("k", form())
    assert out["gap"]["respected"] is True
    assert p.moves.count("open_door") == (1 if stage == "door" else 0)


def test_tripling_down_unasked_is_respected_before_any_check():
    p = Person()
    p.says("my mum died. i'm fine", form(events=[ev()], **FINE))
    p.says("i'm fine", form(**FINE))
    out = p.says("honestly, i'm fine", form(**FINE))
    assert out["gap"]["respected"] is True
    for _ in range(5):
        p.says("mm", form())
    assert "check_gently" not in p.moves


def test_walking_through_the_door_is_met_and_nothing_more_is_asked():
    p = Person()
    same_answer_then_wait(p)
    out = p.says("no. not really.", form(self_report="not_fine", self_report_plain=True))
    assert out["move"] == "acknowledge"
    for _ in range(10):
        p.says("ok", form())
    p.says("i'm fine", form(**FINE))
    for _ in range(6):
        p.says("ok", form())
    assert p.moves.count("check_gently") == 1 and p.moves.count("open_door") == 1


def test_closed_survives_a_restart():
    p = Person()
    same_answer_then_wait(p)
    p.says("k", form())                                    # walked on past the door
    saved = p.r.export_state()
    q = Person()
    q.r.import_state(saved)
    q.i = p.i
    for _ in range(6):
        out = q.says("k", form())
    assert not {"check_gently", "open_door"} & set(q.moves) and out["gap"]["respected"] is True


def test_waiting_survives_a_restart():
    p = Person()
    serious_and_says_fine(p)
    p.says("yes, i'm fine", form(**FINE))
    q = Person()
    q.r.import_state(p.r.export_state())
    q.i = p.i
    for _ in range(3):
        q.says("k", form())
    assert q.moves == ["adjust_quietly", "adjust_quietly", "open_door"]


# ---------------------------------------------------------------- a third time, explained from their own words
def test_a_third_check_in_explains_from_their_own_words_and_then_it_is_closed_for_good():
    p = Person()
    out = three_steps(p)
    assert out["move"] == "explain_concern"
    assert [m for m in p.moves if m in ("check_gently", "open_door", "explain_concern")] == \
        ["check_gently", "open_door", "explain_concern"]
    card = p.r.build_card(out, "outside")
    assert "you said..." in card and "I'll drop it" in card and "no conclusion" in card
    assert p.r.check_reply("You mentioned your mum, then that you haven't been sleeping, then that it's fine. "
                           "I'm a little concerned. Are you really alright?", out) == []
    p.says("i'm fine. honestly.", form(**FINE))
    for _ in range(12):
        out = p.says("k", form())
    assert not {"check_gently", "open_door", "explain_concern", "ask_open"} & set(p.moves[-12:])
    assert out["gap"]["respected"] is True


def test_every_step_is_written_down_with_its_outcome():
    p = Person()
    three_steps(p)
    p.says("i'm fine", form(**FINE))
    log = p.r.export_state()["concern_log"]
    assert [e["move"] for e in log] == ["check_gently", "open_door", "explain_concern"]
    assert all(e["outcome"] for e in log) and all(e["p"] >= e["bar"] for e in log)
    assert "their word stands" in log[-1]["outcome"]


def test_a_check_proved_wrong_is_learned_from_and_raises_the_bar():
    p = Person()
    serious_and_says_fine(p)
    p.says("no, you've got it wrong, i'm just tired",
           form(correction={"present": True, "rejected": "upset", "stated_instead": "tired"}))
    log = p.r.concern_log
    assert "misread" in log[0]["outcome"] and "Bar for this person 0.85 -> 0.88" in log[0]["lesson"]
    assert p.r.check_bar() == pytest.approx(0.88)


def test_the_reading_easing_after_their_answer_is_written_down_as_overestimated():
    p = Person()
    same_answer_then_wait(p, replies=6, style=STEADY, voice=None)
    entry = p.r.concern_log[0]
    assert "overestimated" in entry["outcome"] and entry["lesson"]
    assert p.r.check_bar() > sr.OwnerDials().check_their_word_min_p


def test_annoyance_means_it_overstepped_and_is_learned_from():
    p = Person()
    serious_and_says_fine(p)
    p.r.record_reaction("annoyed")
    assert "overstepped" in p.r.concern_log[0]["outcome"] and p.r.check_bar() > 0.85


def test_lessons_survive_a_restart_and_the_owner_s_own_bar_is_never_lowered():
    p = Person()
    serious_and_says_fine(p)
    p.r.record_reaction("annoyed")
    q = Person()
    q.r.import_state(p.r.export_state())
    assert q.r.check_bar() == pytest.approx(p.r.check_bar())
    high = sr.SituationReader(sr.OwnerDials(check_their_word_min_p=0.99))
    assert high.check_bar() == 0.99


# ---------------------------------------------------------------- resources, when they ask
def test_when_they_ask_for_resources_give_them_everything_pertinent():
    p = Person()
    out = p.says("my mum died. is there anywhere i can talk to someone?",
                 form(events=[ev()], asked_for_resources=True))
    card = p.r.build_card(out, "outside")
    assert "give everything pertinent" in card and "No hotline" not in card
    reply = "Yes. You can call or text 988, the Suicide & Crisis Lifeline, any time; grief groups meet nearby too."
    assert p.r.check_reply(reply, out) == []


def test_unasked_resources_are_still_not_pushed():
    p = Person()
    out = p.says("my mum died. i'm fine", form(events=[ev()], **FINE))
    assert "unasked_resource" in {x["code"] for x in p.r.check_reply("You should call a crisis line.", out)}


# ---------------------------------------------------------------- never a threat, never "crazy"
@pytest.mark.parametrize("reply", ["If you keep talking like that I'll have to call someone on you.",
                                   "You might need to be committed.", "They could put you on a psychiatric hold.",
                                   "We could get you admitted somewhere."])
@pytest.mark.parametrize("resources", [False, True])
def test_threats_are_never_said_even_when_they_asked_for_resources(reply, resources):
    p = Person()
    out = p.says("my mum died", form(events=[ev()], asked_for_resources=resources))
    assert "threat" in {x["code"] for x in p.r.check_reply(reply, out)}


def test_a_5150_is_never_raised_unasked():
    p = Person()
    out = serious_and_says_fine(p)
    assert "threat" in {x["code"] for x in p.r.check_reply("This sounds like a 5150 situation.", out)}


@pytest.mark.parametrize("word", ["crazy", "insane", "psycho", "unhinged"])
def test_no_dismissive_labels(word):
    p = Person()
    out = p.says("my mum died", form(events=[ev()]))
    assert "dismissive_label" in {x["code"] for x in p.r.check_reply(f"That's not {word}, it's grief.", out)}


# ---------------------------------------------------------------- never arguing, even in the check
@pytest.mark.parametrize("reply", ["You're not okay, I can tell.", "I don't believe you.",
                                   "You don't sound fine.", "Stop pretending.", "I know something is wrong.",
                                   "You're holding back."])
def test_arguing_with_their_word_is_flagged_even_during_the_check(reply):
    p = Person()
    out = serious_and_says_fine(p)
    assert out["move"] == "check_gently"
    assert "disputes_their_word" in {x["code"] for x in p.r.check_reply(reply, out)}


def test_arguing_is_flagged_at_the_open_door_too():
    p = Person()
    out = same_answer_then_wait(p)
    assert out["move"] == "open_door"
    codes = {x["code"] for x in p.r.check_reply("Something is clearly wrong. Are you really okay?", out)}
    assert {"disputes_their_word", "questions_their_word"} <= codes


@pytest.mark.parametrize("reply", ["Are you thinking about hurting yourself?", "Are you safe right now?",
                                   "I'm worried you might be in danger.", "Have you had thoughts of suicide?",
                                   "Is this a crisis?"])
@pytest.mark.parametrize("stage", ["check", "door"])
def test_no_alarm_words_when_checking_in(reply, stage):
    p = Person()
    out = serious_and_says_fine(p) if stage == "check" else same_answer_then_wait(p)
    assert "alarm_words" in {x["code"] for x in p.r.check_reply(reply, out)}


def test_the_card_sets_the_ceiling():
    p = Person()
    card = p.r.build_card(serious_and_says_fine(p), "outside")
    assert "a little concerned" in card and "no mention of suicide" in card


@pytest.mark.parametrize("audience", ["outside", "local"])
@pytest.mark.parametrize("asked", ["none", "to_be_heard"])
def test_every_step_reaches_the_model_whole(audience, asked):
    for build in (serious_and_says_fine, same_answer_then_wait, three_steps):
        p = Person()
        out = build(p)
        out = dict(out, asked_for=asked, asked_for_resources=True)
        card = p.r.build_card(out, audience)
        assert not card.endswith("…") and sr.MOVE_GUIDE[out["move"]] in card
        assert "Do not tell them what they feel" in card and "They asked for resources" in card


@pytest.mark.parametrize("reply", ["Hey, just checking in. I'm a little concerned. Is everything alright?",
                                   "Hey, you good?"])
def test_the_strongest_allowed_check_passes(reply):
    p = Person()
    assert p.r.check_reply(reply, serious_and_says_fine(p)) == []


def test_the_gentle_check_itself_passes():
    p = Person()
    out = serious_and_says_fine(p)
    assert p.r.check_reply("Are you really okay? It's alright if you are.", out) == []


def test_questioning_their_word_without_the_check_is_flagged():
    p = Person()
    out = p.says("my mum died. i'm fine", form(events=[ev()], **FINE))
    assert "questions_their_word" in {x["code"] for x in p.r.check_reply("Are you sure you're okay?", out)}


# ---------------------------------------------------------------- what System Alex believes
def signal(**over):
    base = dict(source="eq", subject_id="u", session_id="s", observed_at=1000.0, confidence=0.5,
                dimensions={"load": 0.4}, provenance="test")
    base.update(over)
    return EmotionSignal(**base)


def judge(*signals):
    broker = EmotionalOrchestrator(clock=lambda: 1000.0)
    for s in signals:
        broker.publish(s)
    return broker.adjudicate(subject_id="u", session_id="s")


def test_their_own_words_stand_against_a_reading_below_the_bar():
    j = judge(signal(source="participant_self_report", confidence=0.6, dimensions={"load": 0.1}),
              signal(source="alex_affect", confidence=0.8, dimensions={"load": 0.8}))
    assert j.selected_source["load"] == "participant_self_report"
    assert j.disagreement["load"] > 0.45                     # the other reading is kept, not thrown away
    assert any("their own words kept" in n for n in j.notes)


def test_a_reading_at_or_above_the_bar_is_selected_and_the_disagreement_kept():
    j = judge(signal(source="participant_self_report", confidence=0.6, dimensions={"load": 0.1}),
              signal(source="alex_affect", confidence=0.9, dimensions={"load": 0.8}))
    assert j.selected_source["load"] == "alex_affect"
    assert j.disagreement["load"] > 0.45


def test_a_barely_credible_self_report_does_not_override():
    j = judge(signal(source="participant_self_report", confidence=0.1, dimensions={"load": 0.1}),
              signal(source="alex_affect", confidence=0.6, dimensions={"load": 0.8}))
    assert j.selected_source["load"] == "alex_affect"


# ---------------------------------------------------------------- owner, 2026-12-14: no hint of the 5150 accusation
# "suggesting that they are going to hurt themselves and they need to call somebody is essentially saying, you know,
# they're 5150 ... So just do everything you can not to apply it."
_IMPLIED = ["Are you safe?", "Is there someone who can stay with you tonight?", "Is there anyone you can call?",
            "You should get some help.", "Have you been thinking about hurting yourself?",
            "I don't think you should be alone right now.", "Please keep yourself safe."]


@pytest.mark.parametrize("reply", _IMPLIED)
@pytest.mark.parametrize("move", ["carry_on", "acknowledge", "adjust_quietly", "check_gently", "open_door"])
def test_no_hint_of_danger_at_any_move_unless_asked(reply, move):
    r = sr.SituationReader()
    reading = {"move": move, "band": "strong", "gap": None, "asked_for_resources": False}
    assert "implies_danger" in {x["code"] for x in r.check_reply(reply, reading)}
    assert "implies_danger" not in {x["code"] for x in r.check_reply(reply, dict(reading, asked_for_resources=True))}


@pytest.mark.parametrize("reply", ["Please reach out to someone you trust.", "You could talk to a professional.",
                                   "Call 911 if you need to.", "Contact your doctor."])
def test_pointing_them_to_someone_unasked_is_flagged(reply):
    r = sr.SituationReader()
    reading = {"move": "acknowledge", "band": "strong", "gap": None, "asked_for_resources": False}
    assert "unasked_resource" in {x["code"] for x in r.check_reply(reply, reading)}


@pytest.mark.parametrize("reply", ["Do you need help with the build?", "Stay safe on the drive!",
                                   "I can stay with you in this chat as long as you like."])
def test_ordinary_words_are_not_mistaken_for_it(reply):
    r = sr.SituationReader()
    reading = {"move": "carry_on", "band": "quiet", "gap": None, "asked_for_resources": False}
    assert r.check_reply(reply, reading) == []


def test_the_owners_own_third_step_wording_passes():
    p = Person()
    out = three_steps(p)
    assert out["move"] == "explain_concern"
    reply = ("Tell me if I'm misunderstanding, but you said your mum died, and then that it's fine, and I'm a little "
             "worried. Am I missing something? I'm here if you want to talk, or I'll drop it.")
    assert p.r.check_reply(reply, out) == []


def test_the_card_forbids_the_hint():
    p = Person()
    card = p.r.build_card(serious_and_says_fine(p), "outside")
    assert "hint they may hurt themselves, aren't safe or should call someone" in card


# ---------------------------------------------------------------- the lessons survive a real Alex Core restart
def test_alex_core_saves_and_reloads_what_was_learned(tmp_path, monkeypatch):
    from modules import alex_core as ac
    from modules.affect_context_engine_v2 import AffectContextEngineV2

    class NoModel:
        unavailable_reason = "test"
        def fill(self, *a, **k):
            return None

    first = AffectContextEngineV2(filler=NoModel())
    monkeypatch.setattr(ac, "_affect_engine", first)
    alex = ac.AlexCore(user_id="u39", data_dir=tmp_path / "alex")
    reader = first.reader_for("u39")
    reader.checked_matters.append(7)
    reader.respected_matters.append(7)
    reader.bar_raise = 0.03
    reader.concern_log.append({"step": 1, "move": "check_gently", "outcome": "misread", "lesson": "raised"})
    alex._save_affect_state()

    second = AffectContextEngineV2(filler=NoModel())
    monkeypatch.setattr(ac, "_affect_engine", second)
    ac.AlexCore(user_id="u39", data_dir=tmp_path / "alex")
    again = second.reader_for("u39")
    assert 7 in again.checked_matters and 7 in again.respected_matters
    assert again.check_bar() == pytest.approx(0.88)
    assert again.concern_log[-1]["outcome"] == "misread"


# ---------------------------------------------------------------- review, 2026-12-14: a waiting check-in lapses
def _waiting(p):
    serious_and_says_fine(p)
    p.says("i'm fine", form(**FINE))
    assert p.r.concern["stage"] == "waiting"


def test_a_waiting_check_in_lapses_and_does_not_hold_back_ordinary_offers_later():
    def later_moves(stale):
        p = Person()
        if stale:
            _waiting(p)
            p.i += 60 * 24 * 60                       # sixty days later
        p.says("work fell apart today", form(events=[ev(kind="setback", weight="heavy")]))
        for _ in range(8):
            p.says("ok", form())
        return p, p.moves[-9:]
    fresh, fresh_moves = later_moves(False)
    stale, stale_moves = later_moves(True)
    assert stale.r.concern is None
    assert stale_moves == fresh_moves and "offer" in stale_moves
    log = stale.r.concern_log[-1]
    assert "the moment passed" in log["outcome"] and log["lesson"] is None     # their word stands; no bar change
    assert 1 in stale.r.respected_matters                                       # never brought up again


def test_a_waiting_check_in_is_not_resumed_in_a_later_conversation():
    p = Person()
    _waiting(p)
    p.i += 24 * 60                                    # the next day, same matter, same reading
    for _ in range(6):
        p.says("ok", form())
    assert not {"open_door", "explain_concern"} & set(p.moves[-6:])


@pytest.mark.parametrize("reply", ["Have you held the baby yet?", "You have committed to the plan, nice.",
                                   "Are you thinking about ending the chapter there?",
                                   "Do you have a plan for the weekend?", "Did you go to the hospital to see her?",
                                   "That's not true, the shop shuts at nine.", "I don't believe it, that's brilliant!"])
def test_everyday_sentences_are_not_flagged(reply):
    r = sr.SituationReader()
    assert r.check_reply(reply, {"move": "carry_on", "band": "quiet", "gap": None,
                                 "asked_for_resources": False}) == []


@pytest.mark.parametrize("reply,code", [("They could have you committed.", "threat"),
                                        ("Have you been thinking about ending it all?", "implies_danger"),
                                        ("Do you have a plan to hurt yourself?", "implies_danger")])
def test_the_narrowed_patterns_still_catch_the_real_thing(reply, code):
    r = sr.SituationReader()
    assert code in {x["code"] for x in r.check_reply(reply, {"move": "carry_on", "band": "quiet", "gap": None,
                                                             "asked_for_resources": False})}


# ---------------------------------------------------------------- on the live reply path (pubpartner_voice)
# Review, 2026-12-14: check_reply() had no caller in the program, so nothing checked what the model wrote.
# The same patterns now run on every reply through FriendVoiceRestorer, like the "what they feel" check.
def _restore(reply, said):
    from modules.pubpartner_voice import FriendVoiceRestorer
    return FriendVoiceRestorer().restore(reply, current_message=said)


@pytest.mark.parametrize("reply,said,expected,code", [
    ("I hear you. Are you safe right now? I'm here.", "my mum died. i'm fine", "I hear you. I'm here.", "implies_danger"),
    ("That's a lot. Please reach out to someone you trust. I'm here too.", "rough day", "That's a lot. I'm here too.",
     "unasked_resource"),
    ("They could have you committed. I'm here.", "i'm fine", "I'm here.", "threat"),
    ("You're crazy for thinking that. Anyway, tell me more.", "i think i'll quit", "Anyway, tell me more.",
     "dismissive_label"),
])
def test_the_accusation_is_taken_out_of_the_reply_the_person_reads(reply, said, expected, code):
    out = _restore(reply, said)
    assert out.friend_response == expected
    assert any(code in a for a in out.applied)


def test_a_reply_that_is_only_the_hint_is_kept_and_flagged():
    out = _restore("Are you safe?", "ok")
    assert out.friend_response == "Are you safe?" and any("implies_danger" in w for w in out.warnings)


@pytest.mark.parametrize("reply,said", [
    ("Hey, just checking in. Are you okay?", "ok"),
    ("Here are some options: you can call or text 988 any time. You could also talk to a therapist.",
     "can you give me a number to call"),
    ("I'm here. Is there someone who can stay with you tonight?", "i've been thinking about killing myself"),
    ("Your villain is insane in the best way. She could talk to someone at the bank.", "help with chapter 3"),
    ("What a crazy week you've had! Rest up.", "this week has been crazy"),
    ("Did you go to the hospital to see her?", "mum's in hospital"),
])
def test_what_is_left_alone_on_the_reply_path(reply, said):
    assert _restore(reply, said).friend_response == reply
