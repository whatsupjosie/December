"""Name tag data and AI voices on their own (2026-12-09). The real pages are in test_pubworld_speaking_nametags_live.py."""
from __future__ import annotations

import asyncio
import io
import wave

from modules.ai_voices import AiVoices
from modules.name_tags import NameTags, clean_real_name


def test_a_real_name_is_shown_only_when_its_owner_chooses(tmp_path):
    tags = NameTags(tmp_path)
    assert tags.shown_real_name("Vee") == ""
    assert tags.set_mine("Vee", "  Veronica \n  Test\x07 ", True) == {"real_name": "Veronica Test", "show_real_name": True}
    assert tags.shown_real_name("vee") == "Veronica Test"                     # the same person, whatever the case
    assert tags.set_mine("vee", "Veronica Test", False)["show_real_name"] is False
    assert tags.shown_real_name("vee") == ""
    assert tags.set_mine("vee", "", True) == {"real_name": "", "show_real_name": False}   # nothing to show
    assert NameTags(tmp_path).mine("vee") == {"real_name": "", "show_real_name": False}   # kept on disk
    assert len(clean_real_name("x" * 500)) == 60 and clean_real_name(None) == ""


def wav(seconds=0.5, rate=16000):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(b"\0\0" * int(seconds * rate))
    return out.getvalue()


class Engine:
    def __init__(self, busy=0, available=True):
        self.busy, self.calls, self.available = busy, [], available

    def status(self):
        return {"available": self.available}

    async def synthesize(self, text, character_id="default", **_):
        self.calls.append((text, character_id))
        if self.busy:
            self.busy -= 1
            return {"ok": False, "code": "busy", "error": "Local speech engine is busy"}
        return {"ok": True, "audio": wav()}


def test_each_ai_line_is_made_once_and_waits_out_a_busy_engine():
    async def run():
        engine = Engine(busy=2)
        voices = AiVoices(lambda: engine)
        vid = voices.start("Sage", "Hello everyone")
        assert vid and len(vid) == 32
        first, second = await asyncio.gather(voices.get(vid), voices.get(vid))   # two pages, one synthesis
        assert first == second and first[1] == 0.5
        assert engine.calls == [("Hello everyone", "sage")] * 3                  # two busy answers, then made
        assert await voices.get("not-an-id") is None and await voices.get("0" * 32) is None
    asyncio.run(run())


def test_no_voice_here_means_no_voice_id():
    async def run():
        assert AiVoices(lambda: None).start("sage", "hi") is None
        assert AiVoices(lambda: Engine(available=False)).start("sage", "hi") is None
    asyncio.run(run())
