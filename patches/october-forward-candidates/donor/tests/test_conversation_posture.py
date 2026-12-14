"""Conversation approach: how to meet the person, not just what they feel.

All advisory.  Needs stay tentative (the owner's rule: their words are significant,
not definitive).  What is certain is only that they SAID something, so the posture
restates it plainly; inferred feelings are never named as fact."""
import asyncio
import json

from modules.alex_jeremy_bridge import AlexJeremyBridge


def turn(tmp_path, text, meta=None):
    # A unique user per test: the affect engine keeps per-user baselines in-process, so a
    # shared id lets one test's messages colour the next test's reading.
    b = AlexJeremyBridge(data_dir=tmp_path)
    b.uid = "u-" + tmp_path.name
    b.build_entry_packet(user_id=b.uid, session_id="s", project_id="p", room_id="r")
    packet = asyncio.run(b.process_user_turn(
        user_id=b.uid, session_id="s", text=text, project_id="p", room_id="r",
        metadata=dict({"message_id": "m1"}, **(meta or {}))))
    return b, packet


def test_stated_distress_gets_acknowledge_first_and_no_mirroring_of_the_hard_parts(tmp_path):
    b, p = turn(tmp_path, "I'm so overwhelmed right now, I can't take this anymore")
    post = p["system_alex_guidance"]["posture"]
    assert post["reflect"] == "restate_what_they_said_in_plain_words"
    assert post["order"][0] == "acknowledge_first" and post["length"] == "keep_shorter_than_theirs"
    assert {"agitation", "self-criticism", "urgency"} <= set(post["mirror"]["do_not_match"])
    line = b.jeremy_whisper(user_id=b.uid, session_id="s")
    assert "Empathy:" in line and "not diagnosis or treatment" in line and "only support" in line
    assert "never their only support" in line
    b.shutdown()


def test_good_news_is_celebrated_not_turned_into_a_task(tmp_path):
    b, p = turn(tmp_path, "I'm so happy, I finished the album and I'm really proud of it!")
    g = p["system_alex_guidance"]
    assert any(n["need"] == "celebrate_with" for n in g["needs"])
    assert g["posture"]["mirror"]["match"] == ["energy", "warmth"] and g["posture"]["order"] == []
    assert "share the good news" in b.jeremy_whisper(user_id=b.uid, session_id="s")
    b.shutdown()


def test_nothing_stated_means_feelings_are_not_named(tmp_path):
    b, p = turn(tmp_path, "Can you tighten verse two and move the chorus up?")
    g = p["system_alex_guidance"]
    assert g["posture"]["reflect"] == "do_not_name_feelings_adapt_pace_and_content"
    assert g["posture"]["if_naming_an_inferred_feeling"] == "only_as_a_gentle_question_they_can_correct"
    assert "Empathy:" not in b.jeremy_whisper(user_id=b.uid, session_id="s")   # no needs, no noise
    b.shutdown()


def test_every_need_stays_tentative(tmp_path):
    b, p = turn(tmp_path, "I'm so overwhelmed and ashamed, I feel like such a failure")
    assert all(n["tentative"] for n in p["system_alex_guidance"]["needs"] if n["need"] != "human_support")
    b.shutdown()


def test_limited_content_withholds_the_posture_line(tmp_path):
    handling = {"classification": "LIMITED", "categories": ["emotional"],
                "allowed_consumers": ["system_alex"], "subject_id": "u-" + tmp_path.name}
    b, p = turn(tmp_path, "I'm so overwhelmed and ashamed", {"data_handling": handling})
    assert p["system_alex_guidance"].get("details_withheld") is True
    assert "Empathy:" not in b.jeremy_whisper(user_id=b.uid, session_id="s")
    b.shutdown()


def test_friend_principles_ride_along(tmp_path):
    b, p = turn(tmp_path, "I feel so alone")
    hf = p["system_alex_guidance"]["healthy_friend"]
    assert hf["support_real_world_relationships"] and hf["do_not_claim_exclusive_understanding"]
    b.shutdown()
