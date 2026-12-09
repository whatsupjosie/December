"""Personal mutes, the chat ban, and a muted person's microphone: the rules by themselves, the hub's delivery, and the
real audio relay. The real host and real pages are in tests/test_speech_limits_live.py."""
from __future__ import annotations

import asyncio
import json
import struct
import time
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules import participant_audio
from modules.hub import Hub
from modules.participant_audio import create_participant_audio_router
from modules.route_security import current_identity
from modules.auth import create_access_token
from modules.speech_limits import SpeechError, SpeechLimits
from starlette.websockets import WebSocketState


@pytest.fixture
def limits(tmp_path):
    log = []
    return SpeechLimits(tmp_path / "speech.db", audit=lambda *a: log.append(a)), log


def test_a_personal_mute_is_one_persons_own_list(limits):
    sl, _ = limits
    sl.personal_mute("Amy", "Ben", "Ben B")
    assert sl.hides("amy", "BEN") and sl.hides("AMY", "ben")        # capital letters make no difference
    assert not sl.hides("ben", "amy") and not sl.hides("cy", "ben")  # only Amy, and only Ben
    assert sl.personal_list("amy") == [{"user": "ben", "name": "Ben B", "at": sl.personal_list("amy")[0]["at"]}]
    sl.personal_mute("amy", "ben")                                  # again: nothing changes, no error
    assert len(sl.personal_list("amy")) == 1
    with pytest.raises(SpeechError) as e:
        sl.personal_mute("amy", "AMY")
    assert e.value.status == 400
    for bad in ("", "   ", None, 7, "x" * 129):
        with pytest.raises(SpeechError):
            sl.personal_mute("amy", bad)
    assert sl.hides(None, "ben") is False and sl.hides("amy", "") is False     # a line that can't be judged is shown
    assert sl.personal_unmute("amy", "ben") is True and sl.personal_unmute("amy", "ben") is False
    assert not sl.hides("amy", "ben")


def test_one_list_has_a_limit(limits):
    sl, _ = limits
    for i in range(200):
        sl.personal_mute("amy", f"p{i}")
    with pytest.raises(SpeechError) as e:
        sl.personal_mute("amy", "one-more")
    assert e.value.status == 409
    sl.personal_mute("other", "one-more")                          # someone else's list is their own


def test_mutes_and_chat_bans_survive_a_restart(tmp_path):
    log = []
    first = SpeechLimits(tmp_path / "s.db", audit=lambda *a: log.append(a))
    first.personal_mute("amy", "ben")
    first.chat_ban("cy", "josie", "spam")
    second = SpeechLimits(tmp_path / "s.db", audit=lambda *a: log.append(a))
    assert second.hides("amy", "ben") and second.chat_banned("CY")
    assert second.chat_bans()[0]["reason"] == "spam" and second.ban_decided_by("cy") == "josie"


def test_the_chat_ban_is_written_in_the_log_and_cannot_be_doubled_or_aimed_at_oneself(limits):
    sl, log = limits
    sl.chat_ban("cy", "dee", "  spamming   the room ")
    assert log == [("CHAT_BAN", "dee", "cy", "reason=spamming the room")]
    with pytest.raises(SpeechError) as e:
        sl.chat_ban("CY", "dee")
    assert e.value.status == 409
    with pytest.raises(SpeechError) as e:
        sl.chat_ban("dee", "Dee")
    assert e.value.status == 400
    assert sl.chat_unban("cy", "dee") is True and sl.chat_unban("cy", "dee") is False
    assert [a[0] for a in log] == ["CHAT_BAN", "CHAT_UNBAN"] and not sl.chat_banned("cy")


class FakeSocket:
    """Stands in for one browser's socket; keeps what it was sent."""
    application_state = WebSocketState.CONNECTED

    def __init__(self):
        self.sent = []

    async def send_text(self, text):
        self.sent.append(json.loads(text))

    async def close(self):
        pass


def test_the_hub_does_not_send_a_muted_persons_lines_to_the_one_who_muted_them(tmp_path):
    sl = SpeechLimits(tmp_path / "s.db", audit=lambda *a: None)
    hub = Hub(tmp_path)
    hub.hides_chat = sl.hides
    hub.chat_ban_check = sl.chat_banned
    sl.personal_mute("amy", "ben")
    sockets = {name: FakeSocket() for name in ("amy", "ben", "cy")}
    for name, ws in sockets.items():
        hub.rooms.setdefault("world", set()).add(ws)
        hub._ws_meta[id(ws)] = {"uid": name, "username": name, "role": "guest", "authenticated": True}

    async def run():
        await hub.post_chat_message("world", "ben", "hello everyone")
        await hub.post_chat_message("world", "cy", "hi ben")
        await hub.post_system_message("world", "Jeremy here")          # a line from the system is never hidden
        with pytest.raises(ValueError, match="banned from chat"):
            sl.chat_ban("ben", "josie")
            await hub.post_chat_message("world", "ben", "still here")

    async def over_the_older_socket():                                   # hub.handle_message: the road the studio page uses
        sl.chat_ban("cy", "josie")
        await hub.handle_message(sockets["cy"], "world", json.dumps({"type": "chat", "text": "from the other road"}))
        await hub.handle_message(sockets["ben"], "world", json.dumps({"type": "chat", "text": "ben from the other road"}))
        await hub.handle_message(sockets["amy"], "world", json.dumps({"type": "chat", "text": "amy from the other road"}))

    asyncio.run(run())
    asyncio.run(over_the_older_socket())
    errors = [m["payload"]["msg"] for m in sockets["cy"].sent if m["type"] == "error"]
    assert errors == ["You are banned from chat, so this was not sent."]
    text = lambda name: [m["payload"]["text"] for m in sockets[name].sent if m["type"] == "chat"]
    assert text("amy") == ["hi ben", "Jeremy here", "amy from the other road"]    # no Ben, but Cy and the system, and herself
    assert text("ben") == ["hello everyone", "hi ben", "Jeremy here", "amy from the other road"]  # Ben was not told
    assert text("cy") == ["hello everyone", "hi ben", "Jeremy here", "amy from the other road"]    # the banned and the muted sent nothing


# ── the microphone ────────────────────────────────────────────────────────────────────────────────────────────

def _fixture():
    actor = {"user_id": "director", "role": "owner", "authenticated": True}
    app = FastAPI()
    app.dependency_overrides[current_identity] = lambda: dict(actor)
    app.include_router(create_participant_audio_router())
    return TestClient(app), actor


def _headers(user, role="owner"):
    return {"Authorization": "Bearer " + create_access_token({"sub": user, "role": role}), "Origin": "http://testserver"}


def _path(r):
    return f'/api/participant-audio/rooms/{r["room"]}/peers/{r["peer"]}'


def test_a_muted_persons_microphone_is_read_but_not_passed_to_the_mixer():
    client, actor = _fixture()
    muted, asked = {"performer"}, []
    participant_audio.SILENCED = lambda who: asked.append(who) or who in muted

    def after_it_was_judged(count):                              # the server reads a frame a moment after it was sent
        end = time.time() + 5
        while len(asked) < count and time.time() < end:
            time.sleep(0.01)
        assert len(asked) >= count
    try:
        host = client.post("/api/participant-audio/rooms").json()
        with client.websocket_connect(_path(host) + "/media", headers=_headers("director")) as h:
            h.send_json({"key": host["key"], "sample_rate": 48000})
            assert h.receive_json() == {"ok": True}
            actor["user_id"] = "performer"
            guest = client.post(f'/api/participant-audio/rooms/{host["room"]}/peers', json={"consent": True}).json()
            with client.websocket_connect(_path(guest) + "/media", headers=_headers("performer")) as g:
                g.send_json({"key": guest["key"], "sample_rate": 48000})
                assert g.receive_json() == {"ok": True}
                assert h.receive_json()["actor"] == "performer"
                g.send_bytes(struct.pack("<Ihh", 0, 100, 200))          # muted: read and counted, not passed on
                after_it_was_judged(1)
                muted.clear()                                           # unmuted: the very next frame (1) goes through
                loud = struct.pack("<Ihh", 1, 300, 400)
                g.send_bytes(loud)
                assert h.receive_bytes() == bytes.fromhex(guest["peer"]) + loud
                muted.add("performer")
                g.send_bytes(struct.pack("<Ihh", 2, 1, 2))               # and silenced again
                after_it_was_judged(3)
                muted.clear()
                again = struct.pack("<Ihh", 3, 5, 6)
                g.send_bytes(again)
                assert h.receive_bytes() == bytes.fromhex(guest["peer"]) + again
    finally:
        participant_audio.SILENCED = None
