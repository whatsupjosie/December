"""Static wiring checks; real browser acceptance is separate."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"


def test_character_art_lesson_wiring():
    foundry = (STATIC / "avatar_foundry.html").read_text(encoding="utf-8")
    picture = (STATIC / "avatar_from_picture.html").read_text(encoding="utf-8")
    lesson = (STATIC / "character_art" / "lesson.html").read_text(encoding="utf-8")
    assert foundry.index('id="characterArtLesson"') < foundry.index("Choose Your Form")
    assert picture.index('id="characterArtPreflight"') < picture.index('id="buildBtn"')
    assert "/static/character_art/lesson.html" in foundry
    assert "/static/character_art/lesson.html" in picture
    assert lesson.index('id="quality"') < lesson.index("Lesson 01")
    assert "CC BY 4.0" in lesson
    assert not re.search(r"<script\b", lesson, re.I)
    for name in re.findall(r'<img src="([^"]+)"', lesson):
        assert (STATIC / "character_art" / name).is_file()
    assert (ROOT / "skills" / "character-art" / "SKILL.md").is_file()
    assert (ROOT / "components" / "library" / "STORAGE_RECOVERY.md").is_file()
