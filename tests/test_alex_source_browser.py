"""Real sign-in and authenticated API calls from the PubPartner page."""
import json
import secrets

from tests.test_director_lifecycle import host, production_browser


def test_alex_source_identity_in_signed_in_host(tmp_path, production_browser):
    password = secrets.token_urlsafe(24)
    from modules.pubpartner_vessel import PubPartnerVesselRuntime
    vessel = tmp_path / "pubpartner/vessels/alex.pubpartner"
    vessel.parent.mkdir(parents=True)
    runtime = PubPartnerVesselRuntime.create(vessel)
    event = runtime.memory.record_event(actor_id="director", subject_id="director", source_ref="turn-a",
                                        event_type="conversation.user_turn", content="Today I finished the marathon")
    claim = runtime.memory.propose_claim(event_id=event.event_id, subject_id="director", predicate="mood",
                                         value="worn down", proactive_use=True)
    with host(tmp_path) as (api, url, _):
        api.post("/api/auth/setup", json={"username": "director", "password": password,
                                          "confirm_password": password}).raise_for_status()
        page = production_browser.new_page()
        page.goto(url + "/pubpartner")
        page.fill("#authUsername", "director")
        page.fill("#authPassword", password)
        with page.expect_response("**/api/auth/login") as login:
            page.click("#authSubmit")
        token = login.value.json()["access_token"]
        def call(path, data=None):
            return page.evaluate("""async ([path, token, data]) => {
              const r = await fetch('/api/' + path, {method: data ? 'POST' : 'GET',
                headers: {Authorization:'Bearer ' + token, 'Content-Type':'application/json'},
                body: data ? JSON.stringify(data) : undefined})
              return [r.status, await r.json()]
            }""", [path, token, data])
        for tail in ("a", "b"):
            code, result = call("alex/message", {"message":"Today I finished the marathon",
                "context":{"session_id":"s"*120+tail, "source_id": "turn-"+tail}})
            assert code == 200, result
        assert call("alex/message", {"message":"hello","context":{"session_id":"s"*161}})[0] == 422
        sessions = {json.loads(p.read_text())["session_id"] for p in (tmp_path/"alex_bridge").glob("session_*.json")}
        assert {"s"*120+"a", "s"*120+"b"} <= sessions
        code, result = call("alex/memory/recent")
        assert code == 200 and {m["source_turn_ids"][0] for m in result["memories"]} >= {"turn-a", "turn-b"}
        assert call("pubpartner/vessel/memory/events/missing/withdraw", {})[0] == 404
        code, result = call(f"pubpartner/vessel/memory/events/{event.event_id}/withdraw",
                            {"replacement": "I feel energetic"})
        assert code == 200 and result["withdrawn"] == 1, result
        assert runtime.memory.claim(claim.claim_id).confidence == 0
        assert [m["source_turn_ids"] for m in call("alex/memory/recent")[1]["memories"]] == [["turn-b"]]
        assert call("pubpartner/vessel/memory/events/turn-b/withdraw", {"identifier": "source_turn_id"})[0] == 200
        assert not call("alex/memory/recent")[1]["memories"]
        assert runtime.memory.withdrawn_sources("director") == {"turn-a", "turn-b"}
        page.close()
