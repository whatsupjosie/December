"""Authenticated owner dialogue handoff through Cricket, with a provider double."""
from tests.host_lifespan_helpers import run_isolated_host


def test_dialogue_consult_reaches_alex_and_discloses_cue_card_fallback(tmp_path):
    run_isolated_host(r'''
from starlette.testclient import TestClient
from modules.auth import create_access_token
import main

class FixtureSpine:
    seen = []
    async def run_turn(self, **kwargs):
        self.seen.append(kwargs)
        if "No backend" in kwargs["message"]:
            return {"provider_result": {"ok": False}, "friend_response": "not a model reply"}
        return {"provider_result": {"ok": True, "model": "fixture-model"},
                "friend_response": "You packed away his shoes? — Fixture output, not a live model."}

def auth(role):
    return {"Authorization": "Bearer " + create_access_token({"sub": "fixture-" + role, "role": role})}

def ask(client, key, text, role="owner"):
    return client.post("/api/cricket/reports", headers=auth(role),
        json={"kind":"jeremy","room":"studio","text":text,"request_id":key})

with TestClient(main.app) as client:
    spine = FixtureSpine()
    main.app.state.pubpartner_spine = spine
    brief = "Dialogue consult: A fictional mother whose child died hears a door open. What could prompt her to shout?"
    denied = ask(client, "guest-test", brief, "mod")
    assert denied.status_code == 403, denied.text
    assert not spine.seen
    res = ask(client, "creative-ok", brief)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["routed"] == "jeremy", body
    evidence = body["dialogue_consult"]
    assert evidence["status"] == "answered" and evidence["model"] == "fixture-model", body
    assert evidence["cards"] == ["dialogue_cause_and_target","dialogue_grief_boundary"]
    assert evidence["input_kind"] == "user_question_about_fiction" and evidence["peq"] is True
    assert "You packed away his shoes?" in str(body["report"])
    assert spine.seen[0]["user_id"] == "fixture-owner"
    assert spine.seen[0]["allow_fallback"] is False
    assert spine.seen[0]["max_memories"] == 0
    assert spine.seen[0]["message"] == brief.split(": ", 1)[1]
    assert "user's fictional scene" in spine.seen[0]["task"]["goal"]
    assert "independently" in spine.seen[1]["task"]["goal"]
    assert "choose or refine" in spine.seen[2]["task"]["goal"]
    assert spine.seen[0]["pin_provider"] is True
    duplicate = ask(client, "creative-ok", brief)
    assert duplicate.status_code == 200 and len(spine.seen) == 3, duplicate.text
    from modules.cricket_line import MIN_GAP
    import time
    time.sleep(MIN_GAP + 0.02)
    failure = ask(client, "creative-offline", "Dialogue consult: No backend. A fictional script question.")
    assert failure.status_code == 200, failure.text
    assert failure.json()["dialogue_consult"]["response_source"] == "cue_cards", failure.text
    calls = len(spine.seen)
    time.sleep(MIN_GAP + 0.02)
    direct = ask(client, "creative-cards-only", "Dialogue cards: A fictional actor enters a room. What does she say?")
    assert direct.status_code == 200 and direct.json()["dialogue_consult"]["response_source"] == "cue_cards", direct.text
    assert len(spine.seen) == calls
    assert "not a model reply" not in failure.text
    assert "No model generated" in failure.json()["went_to"]
''', tmp_path)


def test_judges_wrong_draft_label_does_not_become_provenance():
    from modules.pub_partner_chat import finalize_dialogue_readback
    answer, origin = finalize_dialogue_readback(
        'Alex candidate: "What are you doing?" Because it makes the moment confrontational.',
        '"What are you doing?" A direct challenge.',
        '"Look at me. Look at me right now." A demand for attention.',
    )
    assert answer.startswith('"What are you doing?"')
    assert origin == "jeremy"
    assert finalize_dialogue_readback('"Same line."', '"Same line."', '"Same line."')[1] == "not_uniquely_matched"



def test_running_host_returns_two_private_cues_without_a_model(tmp_path):
    run_isolated_host(r'''
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules.cricket_line import Viewer
import main

def auth(name, role="owner"):
    return {"Authorization": "Bearer " + create_access_token({"sub":name,"role":role})}

def ask(client, owner, text, kind="jeremy"):
    return client.post("/api/cricket/reports", headers=auth(owner),
        json={"kind":kind,"room":"studio","text":text,"request_id":owner})

with TestClient(main.app) as client:
    msg = "Dialogue cards: In a fictional screenplay a mother whose child died hears the door open. What line makes her turn and shout?"
    r=ask(client, "cue-owner", msg)
    assert r.status_code == 200, r.text
    data=r.json()
    assert data["routed"]=="jeremy"
    result=data["dialogue_consult"]
    assert result["response_source"]=="cue_cards" and result["model"]==""
    assert result["peq"] and result["input_kind"]=="user_question_about_fiction"
    assert result["cards"] == ["cue_loss_room_decision", "cue_loss_last_voice"]
    assert set(result["drafts"])=={"jeremy","alex"} and result["selected_from"]=="jeremy"
    assert data["report"]["messages"][-1]["text"].startswith("“We cleared out their room.")
    rid=data["report"]["id"]
    assert not main.cricket_line.may_see(rid, Viewer("unrelated-director"))
    assert main.cricket_line.about(rid)["urgency"] == "small"
    normal=ask(client, "ordinary-owner", "Can you open the studio door?").json()
    assert normal["routed"]=="host" and "dialogue_consult" not in normal, normal
    security=ask(client, "security-owner", "Someone logged in as me.").json()
    assert security["routed"]=="security" and "dialogue_consult" not in security, security
''', tmp_path)
