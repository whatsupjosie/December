"""Mutes and solos pressed on the production mixer go into the security log, on the real host (uvicorn main:app,
sign-in required, real accounts, real HTTP and real audio sockets).

The Cricket plan (handoffs/CRICKET_PLAN_2026-12-04.md), item 6, "Mute record and trace (the production mixer)". Before
this: "Dead end today: the mixer mute is not recorded, so there is no command to trace." The user, 2026-12-04: "this
originated from a command that came from this IP address who is hosting this individual, well, now it's linked to an
account number."
"""
from __future__ import annotations

import asyncio
import sqlite3
import time

import httpx

from tests.test_positions_live import seed
from tests.test_speech_limits_live import mic, open_desk
from tests.test_two_player_world import ROOT, api, host, tok  # noqa: F401  (host is the running-server fixture)


def pressed(base, path, who, role, body, key):
    return httpx.post(base + path, json=body, timeout=15,
                      headers={"Authorization": "Bearer " + tok(who, role), "X-Audio-Key": key})


def test_mixer_presses_are_logged_with_who_pressed_and_whose_microphone_and_the_trace_reaches_them(host):
    base, port, data = host
    seed(data, "dot", "eli", "fay", "gil")

    async def run():
        desk, origin = open_desk(base, port)
        host_ws, dot_ws, dot = await mic(port, base, desk, origin, "dot")
        press = f'/api/participant-audio/rooms/{desk["room"]}/mixer'

        r = pressed(base, press, "josie", "owner", {"peer": dot["peer"], "muted": True}, desk["key"])
        assert r.status_code == 200 and r.json()["logged"] == "MIXER_MUTE", r.text
        assert pressed(base, press, "josie", "owner", {"peer": dot["peer"], "solo": True}, desk["key"]).json()["logged"] == "MIXER_SOLO"
        assert pressed(base, press, "josie", "owner", {"peer": dot["peer"], "solo": False}, desk["key"]).json()["logged"] == "MIXER_SOLO_CLEAR"
        assert pressed(base, press, "josie", "owner", {"peer": dot["peer"], "muted": False}, desk["key"]).json()["logged"] == "MIXER_UNMUTE"
        # only the desk's own operator, with the desk's own key; only a connected microphone; one change at a time
        assert pressed(base, press, "josie", "owner", {"peer": dot["peer"], "muted": True}, "wrong").status_code == 404
        assert pressed(base, press, "dot", "guest", {"peer": dot["peer"], "muted": True}, dot["key"]).status_code == 404
        assert pressed(base, press, "josie", "owner", {"peer": "0" * 32, "muted": True}, desk["key"]).status_code == 404
        assert pressed(base, press, "josie", "owner", {"peer": desk["peer"], "muted": True}, desk["key"]).status_code == 404
        assert pressed(base, press, "josie", "owner", {"peer": dot["peer"], "muted": True, "solo": True}, desk["key"]).status_code == 400
        assert pressed(base, press, "josie", "owner", {"peer": dot["peer"]}, desk["key"]).status_code == 400

        log = sqlite3.connect(data / "governance" / "governance.db")
        rows = log.execute("SELECT action, actor_id, target_id, details, address FROM audit_log"
                           " WHERE action LIKE 'MIXER%' ORDER BY timestamp").fetchall()
        assert [r[:3] for r in rows] == [("MIXER_MUTE", "josie", "dot"), ("MIXER_SOLO", "josie", "dot"),
                                         ("MIXER_SOLO_CLEAR", "josie", "dot"), ("MIXER_UNMUTE", "josie", "dot")]
        assert all(r[3] == "production mixer" and r[4] == "127.0.0.1" for r in rows)
        assert not any(desk["room"] in r[3] or desk["key"] in r[3] for r in rows)   # the desk's secrets stay out

        # the security log page shows them in words, to the owner
        entries = api(base, "GET", "/api/positions/log", "josie", "owner").json()["entries"]
        assert {"MIXER_MUTE", "MIXER_SOLO"} <= {e["action"] for e in entries}

        # three people whose microphones were muted on the mixer report it: the trace reaches the mixer mutes
        more = {}
        for who in ("eli", "fay", "gil"):
            guest = api(base, "POST", f'/api/participant-audio/rooms/{desk["room"]}/peers', who, "guest", json={"consent": True})
            assert guest.status_code == 201, guest.text
            more[who] = guest.json()
        # a reservation that has not connected its socket is still a person on this desk the operator can press
        for who in ("eli", "fay", "gil"):
            assert pressed(base, press, "josie", "owner", {"peer": more[who]["peer"], "muted": True}, desk["key"]).status_code == 200
        for guest in ("eli", "fay", "gil"):
            assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                       json={"door": "_place", "user_id": guest, "invited": True}).status_code == 200
        for who, text in (("eli", "someone keeps muting my mic"), ("fay", "who is turning off my microphone?"),
                          ("gil", "somebody is muting my mic again")):
            r = api(base, "POST", "/api/cricket/reports", who, "guest", json={"kind": "help", "text": text})
            assert r.status_code == 200, r.text
            time.sleep(0.2)
        items = api(base, "GET", "/api/cricket/investigations", "josie", "owner").json()["items"]
        assert len(items) == 1
        t = api(base, "GET", f"/api/cricket/investigations/{items[0]['id']}/trace", "josie", "owner").json()
        top = t["commands"][0]
        assert top["account"] == "josie" and top["people"] == ["eli", "fay", "gil"] and top["actions"] == ["MIXER_MUTE"]

        for ws in (host_ws, dot_ws):
            await ws.close()

    asyncio.run(run())


def test_the_mixer_buttons_send_each_press_to_the_security_log():
    panel = (ROOT / "static" / "production25d_audio_panel.js").read_text(encoding="utf-8")
    audio = (ROOT / "static" / "participant_audio.js").read_text(encoding="utf-8")
    assert "desk.logPress(input.id,change)" in panel and "mute.onclick=()=>press({muted:!input.muted})" in panel
    assert "solo.onclick=()=>press({solo:!input.solo})" in panel
    assert "'/rooms/'+r.room+'/mixer'" in audio and "startsWith('participant-')" in audio
