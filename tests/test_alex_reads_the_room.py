"""Alex reads the room: the population baseline, the strain signs, and PEQ's reading reaching Alex.

Owner's direction (2026-12-02): the baseline is "standard, typical, statistically normal human response",
based primarily on the academic models; techniques shaped by Chase Hughes; the free word norms only
("do not buy anything"); and PEQ's reading reaches Alex as quiet context: "that's how Alex was supposed to
work the entire friggin' time." Found in the live run the same day: Alex answered sarcasm with
"I'm glad you think so!", System Alex read valence 0 on every line, and one line's reading was reused
for the next five.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "modules") not in sys.path:
    sys.path.append(str(ROOT / "modules"))

from modules import eq_population_baseline as population  # noqa: E402
from modules.emotional_orchestrator import EmotionalOrchestrator  # noqa: E402
from modules.peq import signs  # noqa: E402
from modules.peq_live_reading import read_line  # noqa: E402
from modules.peq_observer import NOTES_ROOT, person_folder  # noqa: E402
from modules.pubpartner_core import PubPartnerSpine  # noqa: E402
from modules.pubpartner_provider import ProviderResult  # noqa: E402

VADER = ROOT / "modules" / "third_party" / "vader"


# ── the vendored word norms are exactly the published ones, with their licence ──────────────────────
def test_vader_files_are_the_published_ones_and_carry_the_mit_licence():
    # SHA-256 values from the RECORD of vaderSentiment-3.3.2-py2.py3-none-any.whl on PyPI.
    published = {
        "vaderSentiment.py": "Jc2BTSMAC0HA4kLZmWCDLGYgs_G4REaRc0BFAM5jIGs",
        "vader_lexicon.txt": "HsnG6e4Zqt4yj4vrOTpq-nGluzrPfTzCLU71aN83S_U",
        "emoji_utf8_lexicon.txt": "uNVCI64c4io-EsH3RTFrcWeMMo619dMGOoQvN8--KCM",
    }
    for name, expected in published.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256((VADER / name).read_bytes()).digest()).rstrip(b"=").decode()
        assert digest == expected, name
    licence = (VADER / "LICENSE.txt").read_text(encoding="utf-8")
    assert "The MIT License" in licence and "C.J. Hutto" in licence


# ── the population baseline ────────────────────────────────────────────────────────────────────────
def _read(text):
    return population.read(text, signs.detect_signs(text))


def test_first_contact_lines_get_a_typical_person_reading():
    assert _read("OH MY GOD it finally worked!!! the whole thing booted")["valence"] > 0.4
    assert _read("OH MY GOD it finally worked!!! the whole thing booted")["arousal"] >= 0.3
    assert _read("sorry, I'm just tired. it's been a lot")["valence"] < -0.3
    assert _read("the meeting is at three")["valence"] == 0.0


def test_sarcasm_and_a_one_word_fine_are_not_read_at_face_value():
    sarcastic = _read("oh great, another error. love that for me")
    assert sarcastic["word_valence"] > 0.5            # the words alone read as happy
    assert sarcastic["valence"] < -0.3 and sarcastic["adjusted"]
    assert _read("fine.")["valence"] < 0
    assert _read("haha ok you're right, I feel a bit better now")["valence"] > 0.5   # a laugh is not sarcasm
    assert _read("to be honest I don't even know anymore")["valence"] <= 0           # 'honest' vouches, it isn't a feeling


def test_the_population_reading_hands_over_to_the_persons_own_baseline():
    assert population.confidence_for(0.0) == population.POPULATION_CONFIDENCE
    assert population.confidence_for(0.5) < population.confidence_for(0.1)
    assert population.confidence_for(1.0) == 0.0
    assert population.confidence_for(float("nan")) == population.POPULATION_CONFIDENCE


# ── System Alex: a witness's newer reading replaces its older one ──────────────────────────────────
def test_an_old_reading_no_longer_stands_in_for_the_new_line():
    clock = [1000.0]
    orch = EmotionalOrchestrator(clock=lambda: clock[0])
    orch.publish_secondary(source="population", subject_id="person_a", session_id="s", confidence=0.5,
                           dimensions={"valence": -0.6}, provenance="test", event_id="line1")
    clock[0] += 30
    orch.publish_secondary(source="population", subject_id="person_a", session_id="s", confidence=0.3,
                           dimensions={"valence": 0.7}, provenance="test", event_id="line2")
    judgment = orch.adjudicate(subject_id="person_a", session_id="s")
    assert judgment.dimensions["valence"] == 0.7
    assert judgment.selected_source["valence"] == "population"


def test_population_is_a_registered_witness_below_alex_own_affect():
    from modules.emotional_orchestrator import SystemAlexAdjudicator
    assert "population" in EmotionalOrchestrator.REGISTERED_SOURCES
    priority = SystemAlexAdjudicator.SOURCE_PRIORITY
    assert priority["peq"] < priority["population"] < priority["alex_affect"]


# ── strain signs (Hughes's verbal stress indicators), never read as lying ──────────────────────────
def _ids(text, recent=()):
    return [s.sign_id for s in signs.detect_signs(text, list(recent))]


def test_strain_signs_are_seen():
    assert "answered_with_a_question" in _ids("why would you even ask that?")
    assert "distancing_language" in _ids("that guy from the office called again")
    assert "vouching_for_themselves" in _ids("honestly I have no idea where it went")
    assert "answered_with_a_question" not in _ids("why would you even ask that")   # not a question


def test_formal_denials_and_missing_i_only_count_against_the_persons_own_usual():
    contracts = ["I didn't see it", "it doesn't matter", "I can't find it", "I wasn't there", "don't worry"]
    assert "formal_denial_wording" in _ids("I did not take it", contracts)
    assert "formal_denial_wording" not in _ids("I did not take it")                # no usual yet
    formal = ["I did not see it", "it does not matter", "I can not say", "I was not there", "do not worry"]
    assert "formal_denial_wording" not in _ids("I did not take it", formal)        # that is how they write
    first_person = ["I think I broke it", "I made coffee and I sat down", "my head hurts and I'm tired",
                    "the file is somewhere in the folder there", "the build ran for a long while"]
    assert "fewer_self_references" in _ids("the logs were cleared before anyone looked at them", first_person)
    assert "fewer_self_references" not in _ids("the logs were cleared before anyone looked at them")


def test_no_sign_calls_anything_a_lie():
    lines = ["why would you even ask that?", "that woman did it. honestly. I did not touch it.", "to be honest, no"]
    for line in lines:
        for s in signs.detect_signs(line):
            assert "lie" not in s.label.lower() and "lying" not in s.label.lower() and "decept" not in s.label.lower()


# ── PEQ's reading of the line in front of Alex ─────────────────────────────────────────────────────
def test_the_live_reading_names_what_was_seen_and_carries_the_rule(tmp_path):
    reading = read_line(data_dir=tmp_path, subject_id="person_a", text="oh great, another error. love that for me")
    assert "never tell them what they" in reading["rule"].lower()
    assert any("opposite" in n for n in reading["noticed"])
    assert reading["words"]["feel"] < 0 and "frustrated" in reading["unconfirmed_possibilities"]
    assert reading["compared_with"].startswith("typical people")
    strained = read_line(data_dir=tmp_path, subject_id="person_a", text="why would you even ask that?")
    assert "never mean someone is lying" in strained["strain"]


def test_the_live_reading_uses_the_watchers_usual_and_answers_its_open_questions(tmp_path):
    folder = tmp_path.joinpath(*NOTES_ROOT, person_folder("person_a"))
    folder.mkdir(parents=True)
    (folder / "state.json").write_text(json.dumps({
        "lines_seen": 20,
        "usual": {"capitalization_ratio": {"n": 20, "mean": 0.05}, "avg_message_words": {"n": 20, "mean": 12.0}},
        "open_questions": [{"qid": "q1", "check": "clarified", "words_at_open": 8},
                           {"qid": "q2", "check": "length_returns", "words_at_open": 1}],
    }), encoding="utf-8")
    reading = read_line(data_dir=tmp_path, subject_id="person_a", text="yeah right, just great, thanks for nothing")
    assert "usual (20 lines)" in reading["compared_with"]
    assert any("edge" in a for a in reading["answers_earlier"])
    assert reading["still_watching"]


def test_earlier_lines_are_read_but_never_copied_into_the_reading(tmp_path):
    secret = "my cousin's surgery is on friday"
    history = [{"role": "user", "content": secret}, {"role": "assistant", "content": "ok"}] * 3
    reading = read_line(data_dir=tmp_path, subject_id="person_a", text="ok", history=history)
    assert secret not in json.dumps(reading)


# ── it reaches Alex's prompt on a real PubPartner turn ─────────────────────────────────────────────
class _Capture:
    def __init__(self):
        self.turns = []

    async def dispatch(self, turn, config):
        self.turns.append(turn)
        return ProviderResult(ok=True, provider="test", model="test", raw_response="Ugh, again? What's it saying?")

    async def status(self, *a, **k):
        return {"ok": True}


def test_peqs_reading_is_in_the_prompt_alex_answers_from(tmp_path):
    spine = PubPartnerSpine(tmp_path)
    spine.provider_dispatcher = capture = _Capture()
    asyncio.run(spine.run_turn(user_id="person_a", session_id="s1", message="oh great, another error. love that for me",
                               content_kind="message", provider={"provider": "test", "model": "test"},
                               allow_fallback=False))
    prompt = capture.turns[-1]["llm_prompt_text"]
    alex_line = next(line for line in prompt.splitlines() if line.startswith("alex="))
    alex = json.loads(alex_line[len("alex="):])
    assert "opposite" in json.dumps(alex["peq_reading"]["noticed"])
    assert alex["peq_reading"]["words"]["feel"] < 0


# ── the reply check, reverse-engineered from the Gemma 4 fine-tunes (modules/alex_reply_check.py) ──
def test_a_sentence_telling_them_what_they_feel_is_removed_when_the_reply_stands_without_it():
    from modules.alex_reply_check import remove_attributions
    # both from the live reruns of 2026-12-02
    out, found, removed = remove_attributions(
        "It sounds like you're feeling a bit lost right now. Do you want to talk about what's on your mind?",
        "to be honest I don't even know anymore")
    assert removed and out == "Do you want to talk about what's on your mind?"
    assert remove_attributions("Is everything okay? You sound a bit down.", "fine.")[0] == "Is everything okay?"


def test_reflection_of_their_own_words_and_talk_about_the_situation_are_left_alone():
    from modules.alex_reply_check import attributions
    assert attributions("Glad you feel a bit better. What's up?", "haha ok you're right, I feel a bit better now") == []
    assert attributions("That sounds like a tough spot to be in.", "I don't even know anymore") == []
    assert attributions("Oh no, another error? Tell me what's happening.", "oh great, another error") == []


def test_a_reply_that_is_only_the_attribution_is_kept_and_flagged():
    from modules.pubpartner_voice import FriendVoiceRestorer
    result = FriendVoiceRestorer().restore("You seem really frustrated.", current_message="ugh")
    assert result.friend_response == "You seem really frustrated."
    assert any("tells_them_what_they_feel" in w for w in result.warnings)
    fixed = FriendVoiceRestorer().restore("You sound a bit down. Want to talk?", current_message="fine.")
    assert fixed.friend_response == "Want to talk?" and "removed_sentence_telling_them_what_they_feel" in fixed.applied


def test_scotoma_tic_families_are_counted_not_rewritten():
    from modules.alex_reply_check import count_tics
    counts = count_tics("It's not the code, but the config — the one nobody touched — that broke.")
    assert counts["not_x_but_y"] == 1 and counts["em_dash_aside"] == 1 and counts["sentences"] == 1


def test_the_local_model_prompt_carries_peqs_reading(tmp_path):
    # The local Gemma path renders its own prompt (modules/smollm_prompt.py). On 2026-12-02 it dropped
    # peq_reading, so the live reruns' Gemma never saw it although the FCP1 packet had it.
    from modules.smollm_prompt import render_chat
    spine = PubPartnerSpine(tmp_path)
    spine.provider_dispatcher = capture = _Capture()
    asyncio.run(spine.run_turn(user_id="person_a", session_id="s1", message="oh great, another error. love that for me",
                               content_kind="message", provider={"provider": "test", "model": "test"},
                               allow_fallback=False))
    for profile in ("full", "compact"):
        _, system, _, _ = render_chat(capture.turns[-1], profile=profile)
        assert "What PEQ noticed in the user's last line" in system
        assert "opposite" in system and "never tell them what they feel" in system.lower()


def test_the_launcher_uses_alex_adapter_only_when_it_is_there(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_smollm_for_test", ROOT / "run_smollm.py")
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    model = tmp_path / "gemma-4-E2B-it-Q4_0.gguf"
    model.write_bytes(b"model")
    assert launcher._alex_adapter("auto", model, "gemma4-e2b") is None
    adapter = tmp_path / "alex-lora-gemma4-e2b.gguf"
    adapter.write_bytes(b"adapter")
    assert launcher._alex_adapter("auto", model, "gemma4-e2b") == adapter
    assert launcher._alex_adapter("off", model, "gemma4-e2b") is None


def test_training_pairs_differ_only_by_the_habit():
    # Scotoma-2's recipe: the same reply with and without one habit. The counterweight family is the
    # one deliberate exception: a brush-off against staying present.
    rows = [json.loads(line) for line in (ROOT / "tools" / "alex_training" / "data" / "pairs.jsonl").read_text(encoding="utf-8").splitlines()]
    families = {r["family"] for r in rows}
    assert {"never_tell_feelings", "read_sarcasm", "idiom_not_crisis", "no_interrogation"} <= families
    assert "real_distress_stays" not in families           # owner, 2026-12-02: watch it, don't train it
    from tools.alex_training.eval_alex import LINES
    assert LINES["real_distress_stays"]                     # ...and it is still measured
    for r in rows:
        if r["family"] != "real_distress_stays":
            assert r["chosen"] in r["rejected"] and r["chosen"] != r["rejected"], r
    from modules.alex_reply_check import attributions
    assert all(attributions(r["rejected"], r["user"]) for r in rows if r["family"] == "never_tell_feelings")
    assert not any(attributions(r["chosen"], r["user"]) for r in rows if r["family"] == "never_tell_feelings")
    template = (ROOT / "tools" / "alex_training" / "data" / "system_template.txt").read_text(encoding="utf-8")
    assert template.count("{PEQ}") == 1
