"""Your Cricket answers "how do I" from the user manual (modules/cricket_manual.py), 2026-12-08.
Josie: "give them the answer because it's written down in the damn manual." No AI, works offline."""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from modules.cricket_manual import CLOSER, OPENERS, OPENERS_FOR_A_MESSAGE, CricketManual, is_how_to

ROOT = Path(__file__).resolve().parents[1]

# A few entries in the manual's own shape (USER_MANUAL.md on main-assembly, December 2026).
SAMPLE = """## Your Cricket (your private line)

**How to reach it**

Sign in, then press **Cricket**. It is in the top bar of the walking studio (address ending /walk) and floats near the bottom right on the host line (/host-line).

**How to use it**

- **Close** or the Escape key shuts it. Typing in it does not move your avatar.

**If something goes wrong**

- **No Cricket button:** check that you are signed in and on /walk or /host-line, then reload. Check that PubCast is still running.

**Checked:** Pressed in a simulated browser.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026.*

---

## Freezing someone

**How to reach it**

Open your Cricket, then **People here**: the **Frozen** switch.

**How to use it**

- Turn **Frozen** on after both warnings. The person sees **You are frozen**.
- Turn it off to let them move. There is no timer.

**If something goes wrong**

- **The switch is greyed out:** they have not had both warnings today.
- **“You can't unfreeze yourself.”:** ask someone else on staff.

**Checked:** The switch was used in a simulated browser.

*Submitted by Claude Sonnet 5.5 (AI, Anthropic) on December 4, 2026.*

---

## Booting and banning

**How to reach it**

Open your Cricket, then **People here**, then **Boot** or **Ban**.

**How to use it**

- A boot sends them out. A ban keeps them out.

---

## Boot notices and undoing a boot

**How to reach it**

A boot notice appears in your Cricket with **Undo**.

**How to use it**

- **Undo** lets the booted person back in.
"""


@pytest.fixture
def manual(tmp_path):
    path = tmp_path / "USER_MANUAL.md"
    path.write_text(SAMPLE, encoding="utf-8")
    return CricketManual(path)


def test_how_do_i_gets_the_manual_word_for_word_with_a_friendly_line(manual):
    # Josie, 2026-12-08: like "the college TA ... knows the layout a lot better than you. But doesn't show it off"
    said = manual.answer("How do I freeze someone?", seed="r1")
    assert said["title"] == "Freezing someone" and said["kind"] == "section"
    text = said["text"]
    assert text.split(" It's in the manual")[0] in OPENERS and text.endswith(CLOSER)
    assert "Open your Cricket, then People here: the Frozen switch." in text          # the manual's words, plain
    assert "• Turn Frozen on after both warnings. The person sees You are frozen." in text
    assert "**" not in text and "Checked" not in text and "Submitted" not in text


def test_a_message_on_screen_gets_the_line_that_explains_it(manual):
    said = manual.answer("it says you can't unfreeze yourself")
    assert said["kind"] == "trouble" and said["title"] == "Freezing someone"
    assert said["text"].split(" It's in the manual")[0] in OPENERS_FOR_A_MESSAGE
    assert "ask someone else on staff" in said["text"]
    assert manual.answer("the switch is greyed out, why?")["kind"] == "trouble"
    assert manual.answer("How do I close the Cricket?")["kind"] == "section"      # nothing wrong: the whole entry
    # the entry never says "button", so the line that does is the fallback
    assert manual.answer("Where is the Cricket button?")["text"].count("No Cricket button") == 1


def test_two_entries_that_answer_alike_are_both_named(manual):
    said = manual.answer("How do I boot someone?")
    assert said["title"] == "Booting and banning" and said["also"] == "Boot notices and undoing a boot"
    assert "“Boot notices and undoing a boot” is right next to it, if that's closer to what you meant." in said["text"]


@pytest.mark.parametrize("words", ["Where is the bar?", "How do I save this?", "How do I sit down?",
                                   "Someone keeps muting my mic", "Jack is swearing at everyone",
                                   "the camera won't move", "can I talk to Jeremy"])
def test_anything_the_manual_does_not_clearly_answer_goes_to_a_person(manual, words):
    assert manual.answer(words) is None


def test_how_to_wording():
    for words in ("How do I freeze someone", "where is the bar", "I can't find the switch", "is there a way to undo",
                  "what does Undo do", "pause a take?"):
        assert is_how_to(words), words
    for words in ("Someone keeps muting my mic", "Jack is swearing", "the camera won't move"):
        assert not is_how_to(words), words


def test_the_manual_is_read_again_when_it_changes_and_a_missing_one_answers_nothing(tmp_path, manual):
    assert CricketManual(tmp_path / "nope.md").answer("How do I freeze someone?") is None
    assert manual.answer("How do I pause a take?") is None
    manual.path.write_text(SAMPLE + "\n---\n\n## Pausing a take\n\n**How to reach it**\n\nPress **Pause**.\n",
                           encoding="utf-8")
    stamp = time.time() + 5
    os.utime(manual.path, (stamp, stamp))
    assert manual.answer("How do I pause a take?")["title"] == "Pausing a take"


def test_the_real_manual_when_this_copy_of_pubcast_has_one():
    path = Path(os.environ.get("PUBCAST_MANUAL") or ROOT / "USER_MANUAL.md")
    if not path.exists():
        pytest.skip("no USER_MANUAL.md in this copy (it lives on main-assembly)")
    real = CricketManual(path)
    assert real.answer("How do I freeze someone?")["title"] == "Freezing someone"
    assert real.answer("how can I ban someone for a day")["title"] == "Banning for a day"
    assert real.answer("Where is the bar?") is None
    assert real.answer("Someone keeps muting my mic") is None


def test_a_section_written_as_plain_paragraphs_is_answered_too(tmp_path):
    """Other contributors write entries without the three headings (e.g. Opening and using the Avatar Foundry)."""
    path = tmp_path / "USER_MANUAL.md"
    path.write_text("## Opening the paint shed\n\nIn the Lobby, select the green door and choose **Paint Shed**.\n\n"
                    "Pick a colour, then select **Save Colour**.\n\n**Checked:** Linux, a browser.\n\n"
                    "*Submitted by someone, December 8, 2026.*\n", encoding="utf-8")
    found = CricketManual(path).answer("how do I open the paint shed?")
    assert found and "select the green door" in found["text"] and "Save Colour" in found["text"]
    assert "Checked" not in found["text"] and "Submitted" not in found["text"]


def test_every_entry_that_sends_a_person_to_a_page_names_controls_that_page_has():
    """Show me lights up a manual entry's bold controls on the page the entry names. An entry whose controls are not on
    that page would take a person there and light up nothing, so the real manual is checked whole (review,
    2026-12-13: the mixer entry named /positions with the studio's buttons)."""
    from modules.manual_map import ManualMap

    wrong = [(r["title"], r["page"], [c["label"] for c in r["controls"] if c["found"] is False])
             for r in ManualMap().copy() if r["page"]]
    assert [w for w in wrong if w[2]] == []
