"""Exercise the host, real device replicas, sign-in and automatic return path."""
import json
import secrets
from contextlib import closing

from playwright.sync_api import expect
from modules.data_folder_lock import acquire
from pubpartner.pubpartner_federation.docking import DockingNode
from tests.test_director_lifecycle import host, production_browser


def portable(folder):
    return closing(DockingNode(folder, owner_id="director", role="portable"))


def test_owner_handover_restart_disconnect_replacement_and_shared_room(tmp_path, monkeypatch, production_browser):
    phone = tmp_path / "phone"
    monkeypatch.setenv("PUBPARTNER_HORIZON_DIR", str(phone))
    with portable(phone) as h:
        peer = h.identity.node_id
    password = secrets.token_urlsafe(24)
    page = production_browser.new_page(viewport={"width": 1440, "height": 1000})
    page.set_default_timeout(15000)

    def panel(url):
        page.goto(url + "/pubpartner")
        page.fill("#authUsername", "director")
        page.fill("#authPassword", password)
        page.click("#authSubmit")
        page.click("[data-menu=memory]")
        page.click("[data-command=memory-devices]")

    def post(route, **args):
        return page.evaluate("""async ([route,body]) => {
            const r=await fetch('/api/pubpartner/'+route,{method:'POST',
              headers:{Authorization:'Bearer '+sessionStorage.getItem('pubcast_token'),
              'Content-Type':'application/json'},body:JSON.stringify(body)});
            if (!r.ok) throw Error(await r.text());
            return r.json();
        }""", [route, dict(provider={"provider":"mock"}, friend="alex", allow_fallback=False, **args)])

    with host(tmp_path) as (api, url, _):
        api.post("/api/auth/setup", json=dict(username="director", password=password,
                                              confirm_password=password)).raise_for_status()
        panel(url)
        page.click("#enableDevices")
        page.once("dialog", lambda d: d.accept())
        page.click("#autoHorizon")
        expect(page.locator("#handoverInfo")).to_contain_text(peer)
    with portable(phone) as h:
        h.record_knowledge("plan", text="lantern copperwork", friend_id="alex",
                           source_ref="field", confirmed=True)
    with host(tmp_path) as (_, url, _):
        panel(url)
        expect(page.locator("#handoverInfo")).to_contain_text(peer)
        turn = post("turns/live", session_id="desk", message="lantern", room_id="phone")
        assert turn["horizon_handover"]["before"]["received"] == 1
        assert "copperwork" in json.dumps(turn["fcp1"])
        assert turn["horizon_handover"]["after"]["sent"] == 1
        with portable(phone) as h:
            assert h.store.get("experience", turn["docking_capture"]["id"])
        post("sessions", session_id="public", room_id="lobby")
        public = post("turns/live", session_id="public", message="lantern")
        assert public["fcp1"]["proj"]["room"] == "lobby"
        assert all(k not in public for k in ("docking_capture", "docking_recall", "horizon_handover"))
        phone.rename(tmp_path / "away")
        offline = post("turns/live", session_id="desk", message="orion repair")
        assert offline["horizon_handover"]["after"]["status"] == "offline"
        with portable(phone) as other:
            receipt = post("turns/live", session_id="desk", message="orion secret marker")
            assert receipt["horizon_handover"]["before"]["status"] == "blocked"
            assert not other.inventory()["records"]
            delegated = receipt["system_delegations"][0]
            assert delegated["task"] == "handover" and delegated["status"] == "submitted"
            items = page.evaluate("""async () => (await (await fetch('/api/cricket/jeremy',
                {headers:{Authorization:'Bearer '+sessionStorage.getItem('pubcast_token')}})).json()).items""")
            routed = next(row for row in items if row["id"] == delegated["item_id"])
            assert routed["sender"] == "alex" and "orion" not in json.dumps(routed).lower()
        phone.rename(tmp_path / "other")
        (tmp_path / "away").rename(phone)
        with acquire(phone, program="portable writer"):
            receipt = post("turns", session_id="desk", message="orion")
            assert receipt["horizon_handover"]["before"]["status"] == "blocked"
        retry = post("turns", session_id="desk", message="orion")
        assert retry["horizon_handover"]["before"]["sent"] == 2
        with portable(phone) as h:
            assert h.store.get("experience", offline["docking_capture"]["id"])
        page.click("#autoHorizon")
        expect(page.locator("#handoverInfo")).to_have_text("Manual sync only")
        assert "horizon_handover" not in post("turns", session_id="desk", message="orion")
        page.keyboard.press("Escape")
        page.click("[data-menu=settings]")
        page.get_by_text("Friend and provider setup", exact=True).click()
        page.select_option("#provider", "mock")
        page.fill("#message", "How long does a day ban last?")
        with page.expect_response(lambda r: r.url.endswith("/turns/live")) as sent:
            page.click("#send")
        answer = sent.value.json()
        assert answer["protocol_consultation"]["status"] == "active"
        expect(page.locator("#messages")).to_contain_text("24 hours")
    page.close()
