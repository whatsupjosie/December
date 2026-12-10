"""The walking page's live-voice relay on its own (modules/walker_voice.py), through real WebSockets.

The real pages, microphones and mutes are in test_walker_voice_live.py.
"""
from __future__ import annotations

import json
import struct

import pytest
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from modules.walker_voice import WalkerVoice

ROOM = {"ann": "green_room", "bo": "green_room", "cy": "green_room", "di": "monument"}


def make(hides=(), refused=None, banned=()):  # noqa: C901
    refused = refused if refused is not None else {}
    voice = WalkerVoice(
        authenticate=lambda token: (token, "guest") if token in ROOM else None,
        banned=lambda user: (user in banned, "test ban"),
        room_of=lambda user: ROOM.get(user),
        hearers=lambda room, speaker: [u for u, r in ROOM.items() if r == room and (u, speaker) not in hides],
        refusal=lambda user: refused.get(user, ""),
    )
    app = FastAPI()

    @app.websocket("/voice")
    async def ws(socket: WebSocket):
        await voice.serve(socket)

    return voice, TestClient(app)   # used as `with client:` so every socket shares one event loop, as on the host


def hello(ws, user):
    ws.send_text(json.dumps({"type": "auth", "token": user, "codec": "mulaw16k"}))
    ok = ws.receive_json()
    assert ok["type"] == "voice_ok" and ok["user"] == user and ok["rate"] == 16000


def frame(seq, fill=0x55, n=320):
    return struct.pack("<I", seq) + bytes([1]) + bytes([fill]) * n


def expect_closed(ws, most=50):
    """Read until the host closes this socket; returns the close code."""
    for _ in range(most):
        message = ws.receive()
        if message["type"] == "websocket.close":
            return message.get("code")
    raise AssertionError("the host kept the voice link open")


def next_audio(ws):
    """The next relayed frame: (speaker, sequence, payload), skipping the host's notes."""
    while True:
        message = ws.receive()
        assert message["type"] != "websocket.close", message
        if message.get("bytes"):
            data = message["bytes"]
            n = data[0]
            return data[1:1 + n].decode(), struct.unpack_from("<I", data, 1 + n)[0], data[1 + n + 5:]


def notes_until(ws, kind):
    while True:
        message = ws.receive()
        assert message["type"] != "websocket.close", message
        if message.get("text"):
            note = json.loads(message["text"])
            if note["type"] == kind:
                return note


def test_people_in_the_same_room_hear_each_other_and_nobody_else_does():
    voice, client = make()
    with client:
        with client.websocket_connect("/voice") as ann, client.websocket_connect("/voice") as bo, \
                client.websocket_connect("/voice") as di:
            hello(ann, "ann"); hello(bo, "bo"); hello(di, "di")
            ann.send_bytes(frame(1, 0x11))
            assert next_audio(bo) == ("ann", 1, bytes([0x11]) * 320)
            assert notes_until(ann, "voice_listeners")["count"] == 1        # Bo; Di is in another room
            bo.send_bytes(frame(1, 0x22))
            assert next_audio(ann) == ("bo", 1, bytes([0x22]) * 320)        # and back the other way
            di.send_bytes(frame(1))
            assert notes_until(di, "voice_listeners")["count"] == 0          # alone at the Monument: nobody hears
            assert voice.relayed == 2


def test_a_personal_mute_stops_only_that_listeners_copy():
    voice, client = make(hides={("bo", "ann")})                        # Bo muted Ann for himself
    with client:
        with client.websocket_connect("/voice") as ann, client.websocket_connect("/voice") as bo, \
                client.websocket_connect("/voice") as cy:
            hello(ann, "ann"); hello(bo, "bo"); hello(cy, "cy")
            ann.send_bytes(frame(1, 0x33))
            assert next_audio(cy)[0] == "ann"                                # Cy still hears Ann
            cy.send_bytes(frame(1, 0x44))
            assert next_audio(bo)[0] == "cy"                                 # the first thing Bo hears is Cy, never Ann


def test_a_mute_from_the_owner_silences_the_speaker_for_everyone_and_says_so():
    refused = {"ann": "You are muted in chat, so this was not sent."}
    voice, client = make(refused=refused)
    with client:
        with client.websocket_connect("/voice") as ann, client.websocket_connect("/voice") as bo:
            hello(ann, "ann"); hello(bo, "bo")
            ann.send_bytes(frame(1))
            assert notes_until(ann, "voice_refused")["reason"].startswith("You are muted")
            refused.clear()                                                   # unmuted
            ann.send_bytes(frame(2, 0x66))
            assert notes_until(ann, "voice_allowed")["type"] == "voice_allowed"
            assert next_audio(bo) == ("ann", 2, bytes([0x66]) * 320)         # frame 1 never reached anyone
            assert voice.relayed == 1


def test_bad_voice_is_refused():
    voice, client = make(banned={"cy"})
    with client:
        with client.websocket_connect("/voice") as ws:                    # no sign-in
            ws.send_text(json.dumps({"type": "auth", "token": "nobody", "codec": "mulaw16k"}))
            assert expect_closed(ws) == 4401
        with client.websocket_connect("/voice") as ws:                    # banned
            ws.send_text(json.dumps({"type": "auth", "token": "cy", "codec": "mulaw16k"}))
            assert expect_closed(ws) == 4403
        with client.websocket_connect("/voice") as ws:                    # a format the host does not take
            ws.send_text(json.dumps({"type": "auth", "token": "ann", "codec": "opus48k"}))
            assert expect_closed(ws) == 1003
        with client.websocket_connect("/voice") as ann:                   # frames out of order end the link
            hello(ann, "ann")
            ann.send_bytes(frame(5)); ann.send_bytes(frame(5))
            expect_closed(ann)
        assert not voice.on("ann")


def test_faster_than_real_time_is_cut_off_and_a_second_window_takes_over():
    voice, client = make()
    with client:
        with client.websocket_connect("/voice") as ann:
            hello(ann, "ann")
            for seq in range(1, 60):                                      # ~6 s of audio at once
                ann.send_bytes(frame(seq, n=1600))
            expect_closed(ann, most=200)
        with client.websocket_connect("/voice") as first, client.websocket_connect("/voice") as second:
            hello(first, "bo")
            hello(second, "bo")
            assert expect_closed(first) == 4409
            assert voice.on("bo")
