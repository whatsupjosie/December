"""The (i) help beside the AI menu, in a real browser, in the 2i editor served by its offline launcher.

Runs the real launcher handler on a loopback port and opens /standalone in Chromium.
"""
from __future__ import annotations

import importlib.util
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

playwright_sync = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]


def _load_launcher():
    spec = importlib.util.spec_from_file_location("open_2i_help_under_test", ROOT / "2i" / "open_2i.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def standalone_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _load_launcher().TwoiHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/standalone"
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture(scope="module")
def page(standalone_url):
    with playwright_sync.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # no browser installed on this machine
            pytest.skip(f"Chromium unavailable: {exc}")
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(standalone_url)
        page.wait_for_function("() => window.AIChoiceHelp && document.querySelector('[data-ai-choice-for=llmProvider]')")
        page.evaluate("() => openModal('llmModalBackdrop')")
        yield page, errors
        browser.close()


def test_both_ai_menus_get_an_info_button(page):
    p, errors = page
    for menu in ("llmProvider", "reachProvider"):
        button = p.locator(f"[data-ai-choice-for={menu}]")
        assert button.count() == 1
        assert button.get_attribute("aria-expanded") == "false"
    assert not errors


def test_info_explains_the_selected_choice_and_follows_changes(page):
    p, _ = page
    p.select_option("#llmProvider", "claude")
    p.click("[data-ai-choice-for=llmProvider]")
    card = p.locator("#llmProvider-help")
    assert card.is_visible()
    assert p.get_attribute("[data-ai-choice-for=llmProvider]", "aria-expanded") == "true"
    text = card.inner_text()
    assert "Claude API (pay per use)" in text
    assert "What it means for you" in text
    assert "does not cover it" in text
    p.select_option("#llmProvider", "local")
    assert "Local AI on this computer" in card.inner_text()
    assert "Works offline" in card.inner_text()


def test_steps_and_plan_explainer_open(page):
    p, _ = page
    p.select_option("#llmProvider", "openai")
    card = p.locator("#llmProvider-help")
    card.locator("summary", has_text="How to set it up").click()
    assert card.locator("ol li").first.is_visible()
    card.locator("summary", has_text="Subscription or pay-per-use").click()
    assert "Two different things, two different bills." in card.inner_text()


def test_compare_lists_every_choice_with_its_own_info(page):
    p, _ = page
    card = p.locator("#llmProvider-help")
    card.locator("summary", has_text="Compare all choices").click()
    rows = card.locator(".aich-row")
    assert rows.count() == p.locator("#llmProvider option").count()
    rows.nth(3).locator("button").click()
    assert "PubPartner (your companion's host)" in card.inner_text()


def test_escape_closes_and_returns_focus(page):
    p, _ = page
    p.locator("#llmProvider-help .aich-close").focus()
    p.keyboard.press("Escape")
    assert not p.locator("#llmProvider-help").is_visible()
    assert p.evaluate("() => document.activeElement.dataset.aiChoiceFor") == "llmProvider"
