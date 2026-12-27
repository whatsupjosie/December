"""Owner incident linking and corrections through the actual signed Host Line."""
from modules.jeremy_queue import JeremyIntake
from modules.jeremy_cases import JeremyCases, situation_for_intake
from tests.test_jeremy_supporting_browser import host, launch, sign_in
from tests.test_two_player_world import api


def test_owner_links_incident_and_corrects_evidence_without_rewriting_original(host, tmp_path):
    from playwright.sync_api import sync_playwright, expect
    base, _, data = host
    item = JeremyIntake(data / "crickets" / "jeremy_intake.db").raise_item(
        "e_pete", "Evidence browser fixture", "important", "", "browser-report-one")
    JeremyCases(data / "system" / "system_memory.db").seed_many([
        {"source": "browser fixture", "ref": "renderer-guide", "situation": situation_for_intake(item),
         "course": "Read renderer manual", "result": "unknown", "action": "manual_entry"}])
    with sync_playwright() as p:
        browser = launch(p)
        try:
            context = browser.new_context(viewport={"width": 1280, "height": 1000})
            sign_in(context, "evidence-owner", "owner")
            page = context.new_page()
            page.goto(base + "/host-line")
            page.locator("#jeremyBtn").click(timeout=20000)
            card = page.locator(f"#cricketJeremy .cr-card[data-item='{item['id']}']")
            card.get_by_text("Incident and report references", exact=True).click()
            card.get_by_label(f"Incident reference for {item['id']}", exact=True).fill("outage-alpha")
            card.get_by_label(f"Reason for incident link {item['id']}", exact=True).fill("Observed one renderer outage")
            with page.expect_response(lambda r: r.url.endswith("/incident")) as response:
                card.get_by_role("button", name="Save incident link", exact=True).click()
            assert response.value.status == 200, response.value.text()
            expect(card).to_contain_text("Current incident: owner / outage-alpha")
            card.get_by_role("button", name="Use: Read renderer manual", exact=True).click()
            expect(card.get_by_label("What was tried about Evidence browser fixture")).to_have_value("Read renderer manual")
            with page.expect_response(lambda r: r.url.endswith("/tried")) as response:
                card.get_by_role("button", name="Worked", exact=True).click()
            assert response.value.status == 200, response.value.text()
            expect(card).to_contain_text("Tried 1")
            card.get_by_text("Evidence for try 1", exact=True).click()
            card.get_by_label(f"Corrected incident reference for try 1 in {item['id']}").fill("outage-beta")
            card.get_by_label(f"Evidence correction reason for try 1 in {item['id']}").fill("The source log identifies outage-beta")
            with page.expect_response(lambda r: r.url.endswith("/evidence-correction")) as response:
                card.get_by_role("button", name="Record evidence correction", exact=True).click()
            assert response.value.status == 200, response.value.text()
            card.get_by_text("Evidence for try 1", exact=True).click()
            expect(card).to_contain_text("Original incident: owner / outage-alpha")
            expect(card).to_contain_text("Current evidence link: owner / outage-beta")
            expect(card).to_contain_text("Correction by evidence-owner: The source log identifies outage-beta")
            page.screenshot(path=str(tmp_path / "incident-correction.png"), full_page=True)
        finally:
            browser.close()
    stored = JeremyCases(data / "system" / "system_memory.db").find("intake", item["id"])["tries"][0]
    assert stored["original_evidence"]["incident_ref"] == "outage-alpha"
    assert stored["original_evidence"]["procedure"]["action"] == "manual_entry"
    assert stored["evidence"]["incident_ref"] == "outage-beta"
    assert len(stored["evidence"]["corrections"]) == 1
    assert api(base, "GET", "/api/cricket/jeremy", "evidence-guest", "guest").status_code == 403
