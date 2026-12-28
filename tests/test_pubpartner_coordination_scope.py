"""Private diary words never become shared Jeremy instructions."""
import json

from tests.test_pubpartner_menus_browser import reach, reach_data, sync_api
from tests.test_jeremy_supporting_browser import launch
from modules.alex_jeremy_bridge import AlexJeremyBridge
from modules.pubpartner_core import PubPartnerSpine


def test_old_bridge_and_partner_snapshot_cannot_replay_diary_threads(tmp_path):
    bridge = AlexJeremyBridge(tmp_path)
    spine = PubPartnerSpine(tmp_path, alex_bridge=bridge)
    ids = dict(user_id="ana", session_id="old")
    try:
        packet = bridge.build_entry_packet(**ids, project_id="other", room_id="lobby")
        packet.pop("thread_policy", None)
        packet["active_threads"] = ["violetcanary"]
        bridge._persist_packet("old", "ana", packet)
        spine._write_session_state("ana", "old", {**ids, "alex_bridge": packet,
                                   "jeremy_whisper": "Active threads: violetcanary."})
        assert "violetcanary" not in json.dumps(bridge.current_packet(**ids))
        assert "violetcanary" not in bridge.jeremy_whisper(**ids)
        assert "violetcanary" not in json.dumps(spine._read_session_state("ana", "old"))
    finally:
        bridge.shutdown()


def test_signed_pubpartner_phone_to_lobby(reach):
    base, token = reach
    with sync_api.sync_playwright() as pw:
        browser = launch(pw)
        try:
            page = browser.new_page()
            page.add_init_script("sessionStorage.setItem('pubcast_token', %r);" % token)
            page.goto(base + "/pubpartner")
            page.wait_for_function("document.getElementById('authGate').hidden")

            def post(route, **body):
                return page.evaluate("""async ([route, body]) => {
                    const response = await fetch('/api/' + route, {
                        method:'POST', headers:{'Content-Type':'application/json',
                        Authorization:'Bearer '+sessionStorage.getItem('pubcast_token')},
                        body:JSON.stringify(body)});
                    if (!response.ok) throw Error(await response.text());
                    return response.json();
                }""", [route, body])

            phone = dict(session_id="diary", project_id="personal", room_id="phone", friend="alex")
            lobby = dict(session_id="meeting", project_id="other", room_id="lobby", friend="alex")
            # Direct Alex and PubPartner use separate diary scopes on the same bridge.
            direct = post("alex/message", message="violetcanary is my private project name",
                          context={"session_id": "direct", "room_id": "phone", "project_id": "personal"})
            assert direct["response"]["ai_state"]
            private = post("pubpartner/turns", **phone, message="orchidcanary is my private project name")
            assert "orchidcanary" in private["fcp1"]["msg"]["text"]
            page.click('[data-menu=file]')
            with page.expect_response(lambda r: r.url.endswith("/api/pubpartner/sessions")
                                      and r.request.method == "POST") as opened:
                page.click('[data-command=new-session]')
            assert opened.value.ok, opened.value.text()
            session = opened.value.json()
            assert session["room_id"] == "phone" and session["jeremy_whisper"]
            assert "violetcanary" not in json.dumps(session).lower()
            entry = post("pubpartner/sessions", **lobby)
            assert entry["alex_bridge"]["resumed_from_memory"]
            assert "violetcanary" not in json.dumps(entry).lower()
            turn = post("pubpartner/turns", **lobby, message="What should we do next?")
            assert turn["jeremy_whisper"] and turn["fcp1"]["jeremy"]["whisper"]
            for marker in ("orchidcanary", "violetcanary"):
                assert marker not in json.dumps(turn).lower()
        finally:
            browser.close()


def test_failed_analysis_cannot_reuse_previous_room_or_error_text(tmp_path):
    import asyncio

    class UnavailableBridge:
        async def process_user_turn(self, **kwargs):
            raise RuntimeError("private diagnostic violetcanary")

        def current_packet(self, **kwargs):
            raise AssertionError("stale state requested")

        def jeremy_whisper(self, **kwargs):
            raise AssertionError("stale advice requested")

    spine = PubPartnerSpine(tmp_path, alex_bridge=UnavailableBridge())
    turn = asyncio.run(spine.build_turn_packet(user_id="ana", session_id="s", room_id="lobby",
                                               message="Hello everyone"))
    assert turn["alex_bridge"]["analysis_error"] == "RuntimeError"
    assert not turn["jeremy_whisper"] and not turn["fcp1"]["jeremy"]
    assert "violetcanary" not in json.dumps(turn)
