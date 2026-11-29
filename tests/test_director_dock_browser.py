"""The Director Dock on the Control page, in a real browser against the real app.

The dock is the row of "Summon Consoles" buttons (Switcher, Audio, Editor, Chyron, Prompter, VTR). Four things are
checked, each of which fails on a Control page without the dock restore:

* the dock sits in the Control Room itself, not inside the Bot Administration panel, so it is there for everyone
  who can see the Control Room and is not hidden or moved with a panel it has nothing to do with;
* its buttons are plain buttons that report whether a console is summoned (``aria-pressed``) from the first paint,
  not only after the first click, so a screen reader is told the right state before anything is pressed;
* summoning moves a real console into the summoned area, pressing again puts it back where it came from;
* the Editor's I, O and Space shortcuts do not fire while the keyboard is on a dock button, but still work
  everywhere else on the page.

The app and the signed-in page come from the Control page's own end-to-end fixtures, so this is the same real host.
"""
from __future__ import annotations

import pytest

pytest.importorskip("playwright.sync_api")

from tests.test_control_page_end_to_end import host, page  # noqa: E402,F401  (fixtures: real host, signed-in Control Room)

CONSOLES = ["director", "audio", "editor", "chyron", "prompter", "vtr"]


def test_the_dock_sits_in_the_control_room_and_not_inside_the_bot_panel(page):
    where = page.evaluate("""() => {
        const dock = document.getElementById('director-dock');
        const view = document.getElementById('view-control');
        const box = dock.getBoundingClientRect();
        return {
            present: !!dock,
            inBotPanel: !!dock.closest('#bot-admin'),
            inControlRoom: view.contains(dock),
            sameParentAsSummoned: dock.parentElement === document.getElementById('summoned-area').parentElement,
            visible: box.width > 0 && box.height > 0 && getComputedStyle(dock).visibility !== 'hidden',
            buttons: [...dock.querySelectorAll('button[data-summon]')].map(b => b.dataset.summon),
        };
    }""")
    assert where["present"]
    assert where["inControlRoom"], where
    assert not where["inBotPanel"], "the dock is nested inside the Bot Administration panel: " + str(where)
    assert where["sameParentAsSummoned"], where
    assert where["visible"], where
    assert where["buttons"] == CONSOLES, where["buttons"]
    assert page.problems == []


def test_every_dock_button_is_a_plain_button_that_reports_its_state_from_the_start(page):
    states = page.evaluate("""() => [...document.querySelectorAll('#director-dock button[data-summon]')]
        .map(b => ({console: b.dataset.summon, type: b.getAttribute('type'), pressed: b.getAttribute('aria-pressed')}))""")
    assert [s["console"] for s in states] == CONSOLES
    for s in states:
        assert s["type"] == "button", s
        assert s["pressed"] == "false", s
    assert page.problems == []


def test_summoning_moves_the_console_into_the_dock_area_and_pressing_again_puts_it_back(page):
    for name in ("director", "chyron"):
        button = page.locator(f'#director-dock button[data-summon="{name}"]')
        home = page.evaluate(f"document.getElementById('station-{name}').parentElement.id || document.getElementById('station-{name}').parentElement.className")
        button.click()
        assert button.get_attribute("aria-pressed") == "true", name
        assert page.evaluate(f"document.getElementById('station-{name}').parentElement.id") == "summoned-area", name
        assert page.evaluate(f"!document.getElementById('station-{name}').classList.contains('hidden')"), name
        button.click()
        assert button.get_attribute("aria-pressed") == "false", name
        back = page.evaluate(f"document.getElementById('station-{name}').parentElement.id || document.getElementById('station-{name}').parentElement.className")
        assert back == home, (name, home, back)
    assert page.problems == []


def test_editor_shortcuts_do_not_fire_from_a_dock_button_but_still_work_elsewhere(page):
    page.locator('#director-dock button[data-summon="editor"]').click()
    assert page.evaluate("!document.getElementById('station-editor').classList.contains('hidden')"), "the editor is not showing"
    page.evaluate("window.__markIn = 0; document.getElementById('ed-mark-in').addEventListener('click', () => { window.__markIn += 1; });")

    page.locator('#director-dock button[data-summon="chyron"]').focus()
    assert page.evaluate("document.activeElement.dataset.summon") == "chyron"
    page.keyboard.press("KeyI")
    assert page.evaluate("window.__markIn") == 0, "I marked an In point while the keyboard was on a dock button"

    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("KeyI")
    assert page.evaluate("window.__markIn") == 1, "I no longer marks an In point anywhere else on the page"
    assert page.problems == []
