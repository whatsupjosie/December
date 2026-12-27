"""Signed-in UI with a real portable CLI store, a real host and a missing SQLite row."""
import json
import secrets
import sqlite3

from playwright.sync_api import expect

from pubpartner.cli import main
from tests.test_director_lifecycle import host, production_browser


def test_repair_through_memory_menu(tmp_path, monkeypatch, production_browser, capsys):
    phone = tmp_path / "phone"
    cart = str(tmp_path / "alex")
    args = ["device", "--owner", "director", "--device-dir", str(phone)]
    assert main(["init", cart, "--name", "Alex", "--summary", "Kind", "--cadence", "short",
                 "--vocabulary", "plain"]) == 0
    assert main(["add-memory", cart, "--text", "Lantern in the window", "--type", "semantic"]) == 0
    capsys.readouterr()
    assert main([*args, "--name", "Travel phone", "--cartridge", cart]) == 0
    source = json.loads(capsys.readouterr().out)
    monkeypatch.setenv("PUBPARTNER_HORIZON_DIR", str(phone))
    password = secrets.token_urlsafe(24)
    page = production_browser.new_page(viewport={"width": 1440, "height": 1000})
    page.set_default_timeout(12000)

    def open_panel(url):
        page.goto(url + "/pubpartner")
        page.fill("#authUsername", "director")
        page.fill("#authPassword", password)
        page.click("#authSubmit")
        page.click("[data-menu=memory]")
        page.click("[data-command=memory-devices]")

    with host(tmp_path) as (api, url, _):
        assert api.get("/api/pubpartner/memory/devices").status_code in (401, 403)
        api.post("/api/auth/setup", json={"username":"director", "password":password,
                                         "confirm_password":password}).raise_for_status()
        open_panel(url)
        page.click("#enableDevices")
        page.fill("#deviceLabel", "Studio")
        page.click("#saveDevice")
        expect(page.locator("#deviceStatus")).to_have_text("Name saved.")
        page.click("#syncDevice")
        expect(page.locator("#deviceRecords summary")).to_contain_text("present · confirmed")
        page.click("#deviceRecords summary")
        expect(page.locator("#deviceRecords")).to_contain_text("Travel phone")
    with sqlite3.connect(tmp_path / "pubpartner/docking/sync.db") as db:
        assert db.execute("DELETE FROM entities WHERE entity_id=?",
                          (source["records"][0]["id"],)).rowcount == 1
    with host(tmp_path) as (_, url, _):
        open_panel(url)
        expect(page.locator("#deviceLabel")).to_have_value("Studio")
        expect(page.locator("#deviceRecords summary")).to_contain_text("missing")
        page.click("#syncDevice")
        expect(page.locator("#deviceStatus")).to_contain_text("1 restored")
        expect(page.locator("#deviceRecords summary")).to_contain_text("present · confirmed")
        page.click("#deviceRecords summary")
        page.once("dialog", lambda d: d.accept())
        page.get_by_text("Delete synced record", exact=True).click()
        expect(page.locator("#deviceRecords summary")).to_contain_text("deleted · pending")
        page.click("#syncDevice")
        expect(page.locator("#deviceRecords summary")).to_contain_text("deleted · confirmed")
        page.click("#disableDevices")
        expect(page.locator("#deviceStatus")).to_contain_text("Tracking and docking recall")
    page.close()
    capsys.readouterr()
    assert main([*args, "--cartridge", cart]) == 0
    assert json.loads(capsys.readouterr().out)["records"][0]["local"] == "deleted"
