"""Cross-session meaning drafts use originals only and never vote."""
import secrets

from playwright.sync_api import expect

from modules.pubpartner_vessel import VesselStore
from modules.wired.meaning_maker import MeaningExtractor
from tests.test_director_lifecycle import host, production_browser


def test_review_labels_keep_exact_words():
    reader = MeaningExtractor()
    for phrase, category in [
        ("I learned that HTML matters.", "learned"), ("I found a better approach.", "gained"),
        ("I lost the game.", "lost"),
        ("I lost my old notebook.", "lost"), ("I still care about this.", "endures"),
        ("I’m going to build it again.", "direction"),
    ]:
        assert reader.draft_from_turn(phrase, "s") == dict(category=category, excerpt=phrase, source_turn_ids=["s"])
    for text in ['"I learned a lesson today."', "I have a long commute.", "Alex said I lost my old notebook.",
                 "I learned nothing today?", "I learnedly recited a poem.", "I lost it."]:
        assert reader.draft_from_turn(text, "s") is None


def test_signed_in_review(tmp_path, production_browser):
    password = secrets.token_urlsafe(24)
    with host(tmp_path) as (api, url, _):
        path = "/api/pubpartner/memory/meaning-drafts?friend_id=alex"
        assert api.get(path).status_code in (401, 403)
        api.post("/api/auth/setup", json={"username":"director", "password":password,
                                         "confirm_password":password}).raise_for_status()
        page = production_browser.new_page()
        page.goto(url + "/pubpartner")
        page.fill("#authUsername", "director")
        page.fill("#authPassword", password)
        with page.expect_response("**/api/auth/login") as login:
            page.click("#authSubmit")
        api.headers["Authorization"] = "Bearer " + login.value.json()["access_token"]
        phrase = "I learned that context matters."
        def turn(sid, message, room="phone"):
            r = api.post("/api/pubpartner/turns", json=dict(message=message, friend="alex",
                         session_id=sid, room_id=room, project_id="pubpartner"))
            assert r.is_success, r.text[:300]
            return r.json()["source"]["id"]
        first = turn("one", phrase)
        second = turn("two", phrase)
        turn("three", "I lost my secret umbrella.", "stage")
        def review():
            page.click("[data-menu=memory]")
            page.click("[data-command=meaning-drafts]")
            expect(page.locator("#draftRows summary")).to_have_count(1)
            page.click("#draftRows summary")
            expect(page.locator("#draftRows")).to_contain_text(phrase)
            expect(page.locator("#draftRows")).not_to_contain_text("umbrella")
        review()
        expect(page.locator("#draftRows")).to_contain_text(first)
        expect(page.locator("#draftRows")).to_contain_text(second)
        page.click("#meaningDrafts button")
        r = api.post(f"/api/pubpartner/vessel/memory/events/{first}/withdraw", json={"identifier":"source_turn_id"})
        assert r.is_success, r.text
        review()
        expect(page.locator("#draftRows")).not_to_contain_text(first)
        expect(page.locator("#draftRows")).to_contain_text(second)
        original = api.get(path)
        assert original.headers["cache-control"] == "private, no-store"
        store = VesselStore.open(tmp_path / "pubpartner/vessels/alex.pubpartner", read_only=True)
        before = store.validate()["state_integrity"]["state_hash"]
        assert all(api.get(path).json() == original.json() for _ in range(20))
        assert store.validate()["state_integrity"]["state_hash"] == before
        assert api.get(path.replace("alex", "another")).json()["drafts"] == []
        page.close()
