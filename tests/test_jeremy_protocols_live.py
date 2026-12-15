"""Jeremy answers rule questions from his protocols, on the real host (uvicorn main:app, sign-in enforced, temporary
data folder, real HTTP), 2026-12-15. No model is running: the answers come from his store, not from an AI."""
from __future__ import annotations

import asyncio
import sqlite3
import time

from tests.test_positions_live import seed
from tests.test_two_player_world import Walker, api, host, host_line, tok  # noqa: F401  (host is the running-server fixture)


def send(base, who, text, kind="jeremy"):
    r = api(base, "POST", "/api/cricket/reports", who, "guest", json={"kind": kind, "text": text})
    assert r.status_code == 200, r.text
    time.sleep(3.1)                                     # one new report per person every three seconds
    return r.json()


def tries(data, rid):
    db = sqlite3.connect(str(data / "system" / "system_memory.db"))
    try:
        return db.execute("SELECT t.course, t.result, c.situation FROM case_tries t JOIN cases c ON c.id = t.case_id "
                          "WHERE c.source = 'cricket' AND c.ref = ? ORDER BY t.n", (rid,)).fetchall()
    finally:
        db.close()


def test_jeremy_answers_rule_questions_from_his_protocols_and_learns_from_how_it_went(host):
    base, port, data = host
    seed(data, "ana")

    async def run():
        josie = await Walker.open(port, "jp-josie", "josie", "owner")
        assert api(base, "POST", "/api/pubworld/doors/invite", "josie", "owner",
                   json={"door": "_place", "user_id": "ana", "invited": True}).status_code == 200
        ana = await Walker.open(port, "jp-ana", "ana", "guest")

        # a rule question for Jeremy: answered from the protocol he holds, with no model, as a try in his case memory
        ban = send(base, "ana", "How long does a day ban last?")
        assert ban["rule"] == "day_ban" and ban["routed"] == "" and ban["went_to"].startswith("Jeremy answered")
        said = ban["report"]["messages"][-1]
        assert said["from"] == "Jeremy" and "It ends by itself after 24 hours." in said["text"]
        assert ban["report"]["status"] == "answered"
        kept = tries(data, ban["report"]["id"])
        assert len(kept) == 1 and kept[0][1:] == ("unknown", "protocol: day_ban") and "24 hours" in kept[0][0]
        # nothing went into his intake: Jeremy himself answered it
        items = api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]
        assert not [i for i in items if i["report_id"] == ban["report"]["id"]]

        # writing back: the rule didn't settle it, so it goes where Jeremy Cricket would have sent it (Jeremy's intake)
        r = api(base, "POST", f"/api/cricket/reports/{ban['report']['id']}/messages", "ana", "guest",
                json={"text": "That doesn't help, I need someone."})
        assert r.status_code == 200, r.text
        assert tries(data, ban["report"]["id"])[0][1] == "red"
        items = api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]
        assert [i for i in items if i["report_id"] == ban["report"]["id"]]

        # closing it herself after the rule: it worked
        chat = send(base, "ana", "Can they still talk in the waiting room?")
        assert chat["rule"] == "waiting_room_chat"
        assert "does not silence chat or microphones yet" in chat["report"]["messages"][-1]["text"]
        r = api(base, "POST", f"/api/cricket/reports/{chat['report']['id']}/close", "ana", "guest")
        assert r.status_code == 200, r.text
        assert tries(data, chat["report"]["id"])[0][1] == "green"

        # an appeal is still the owner's, and something that is not a rule question still goes to Jeremy's intake
        appeal = send(base, "ana", "I want to appeal my ban from last week", kind="help")
        assert appeal["rule"] == "" and appeal["routed"] == "owner"
        other = send(base, "ana", "the lights in the bar flicker")
        assert other["rule"] == "" and other["routed"] == "jeremy"

        for w in (josie, ana):
            await w.ws.close()

    asyncio.run(run())
    log = (data / "host.log").read_text(encoding="utf-8")
    assert "Traceback" not in log, log[-3000:]
