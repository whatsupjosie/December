"""PEQ watches the PubPartner page's own chat (modules/peq_observer.py).

Found 2026-12-02 in a live run with Alex on Gemma 4 E2B: nine lines were said on the PubPartner page and
PEQ wrote no notes, because it only watched the room logs and the Alex/Jeremy route. These tests use the
real PubPartner core to save the turns, then let the observer find them the way it would on a running host.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "modules") not in sys.path:
    sys.path.append(str(ROOT / "modules"))

from modules.peq_observer import PEQObserver, person_folder  # noqa: E402
from modules.pubpartner_core import PubPartnerSpine  # noqa: E402
from modules.pubpartner_provider import ProviderResult  # noqa: E402


class FakeBroker:
    def __init__(self) -> None:
        self.seen: List[Any] = []

    async def submit(self, obs):
        self.seen.append(obs)

        class _Signal:
            care_level, care_label, response_posture, confidence, is_uncertain = 0, "low", "respond_normally", 0.5, False
            modulation, intensity, assessed_at = {}, 0.0, 0.0

        return _Signal()


class EchoDispatcher:
    async def dispatch(self, turn, config):
        return ProviderResult(ok=True, provider="test", model="test", raw_response="I'm here.")

    async def status(self, *a, **k):
        return {"ok": True}


def _say(spine: PubPartnerSpine, text: str, user: str = "josie", session: str = "pubpartner_live") -> None:
    # content_kind="message" is what the PubPartner page sends with every line the person types.
    result = asyncio.run(spine.run_turn(user_id=user, session_id=session, message=text, content_kind="message",
                                        provider={"provider": "test", "model": "test"}, allow_fallback=False))
    assert result["provider_result"]["ok"], result


def _spine(data: Path) -> PubPartnerSpine:
    spine = PubPartnerSpine(data)
    spine.provider_dispatcher = EchoDispatcher()
    return spine


def _scan(observer: PEQObserver) -> int:
    return asyncio.run(observer.scan_once())


def test_lines_said_on_the_pubpartner_page_reach_peq(tmp_path):
    spine = _spine(tmp_path)
    broker = FakeBroker()
    observer = PEQObserver(tmp_path, broker, min_samples=3)
    observer._prime()
    lines = ["hey Alex, it's me. long day.", "OH MY GOD it finally worked!!!", "ugh. fine. whatever"]
    for text in lines:
        _say(spine, text)
    assert _scan(observer) == 3
    assert [o.text for o in broker.seen] == lines
    assert {o.subject_id for o in broker.seen} == {"josie"}
    assert {o.source for o in broker.seen} == {"observer:pubpartner_page"}
    assert broker.seen[-1].recent_text[-2:] == lines[:2]          # PEQ gets what came before
    notes = (tmp_path / "peq" / "people" / person_folder("josie") / "notes.jsonl").read_text(encoding="utf-8")
    assert len(notes.strip().splitlines()) == 3
    for text in lines:                                            # PEQ's notes never hold the chat itself
        assert text not in notes


def test_going_back_reads_earlier_page_chat_without_assessing_it_again(tmp_path):
    spine = _spine(tmp_path)
    for i in range(4):
        _say(spine, f"earlier line {i}")
    broker = FakeBroker()
    observer = PEQObserver(tmp_path, broker, min_samples=3)
    observer._prime()
    assert broker.seen == []
    _say(spine, "a new line")
    assert _scan(observer) == 1
    assert broker.seen[0].recent_text[-1] == "earlier line 3"


def test_words_that_do_not_match_their_fingerprint_are_not_read(tmp_path):
    spine = _spine(tmp_path)
    broker = FakeBroker()
    observer = PEQObserver(tmp_path, broker, min_samples=3)
    observer._prime()
    _say(spine, "the real words")
    for raw in (tmp_path / "pubpartner" / "verbatim").rglob("*.utf8"):
        raw.write_text("words someone changed", encoding="utf-8")
    assert _scan(observer) == 0
    assert broker.seen == [] and observer.skipped_lines == 1


def test_a_line_from_the_alex_jeremy_route_and_the_turn_log_is_read_once(tmp_path):
    # The Alex/Jeremy route writes its own file AND goes through the PubPartner core's turn log.
    spine = _spine(tmp_path)
    broker = FakeBroker()
    observer = PEQObserver(tmp_path, broker, min_samples=3)
    observer._prime()
    _say(spine, "said once")
    route_file = tmp_path / "pub_partner_chat" / "pubpartner_live_josie.jsonl"
    route_file.parent.mkdir(parents=True, exist_ok=True)
    import time
    route_file.write_text(json.dumps({"direction": "user", "user_id": "josie", "message": "said once",
                                      "ts": time.time()}) + "\n", encoding="utf-8")
    assert _scan(observer) == 1
    assert [o.text for o in broker.seen] == ["said once"]


def test_two_people_on_the_page_stay_separate(tmp_path):
    spine = _spine(tmp_path)
    broker = FakeBroker()
    observer = PEQObserver(tmp_path, broker, min_samples=3)
    observer._prime()
    _say(spine, "from the first person", user="josie")
    _say(spine, "from someone else", user="sam@example.com")
    assert _scan(observer) == 2
    assert {(o.subject_id, o.text) for o in broker.seen} == {("josie", "from the first person"),
                                                             ("sam@example.com", "from someone else")}


def test_ordinary_lines_the_core_files_as_code_or_lyrics_are_still_read(tmp_path):
    # The core labels these as code or lyrics even when sent as messages; they are still the person talking.
    spine = _spine(tmp_path)
    broker = FakeBroker()
    observer = PEQObserver(tmp_path, broker, min_samples=3)
    observer._prime()
    lines = ["let me think about it", "class was rough today", "that chorus is stuck in my head"]
    for text in lines:
        _say(spine, text)
    assert _scan(observer) == 3
    assert [o.text for o in broker.seen] == lines


def test_a_pasted_document_is_not_read_as_a_chat_line(tmp_path):
    spine = _spine(tmp_path)
    broker = FakeBroker()
    observer = PEQObserver(tmp_path, broker, min_samples=3)
    observer._prime()
    _say(spine, "chapter one. " * 400)
    _say(spine, "what do you think of it?")
    assert _scan(observer) == 1
    assert [o.text for o in broker.seen] == ["what do you think of it?"]
