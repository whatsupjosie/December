"""The Nudge Connector Bridge's rules (modules/nudge_bridge.py, nudge_bridge/geometry.py, nudge_bridge/worldmap.py and
the bridge's part of modules/bots.py), without a server. The end-to-end run is tests/test_nudge_bridge_live.py."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from modules.nudge_bridge import MACHINE_STREAK_MAX, NudgeBridge, clean_text, setup_text, username_for
from nudge_bridge import geometry as geo
from nudge_bridge import worldmap

ROOT = Path(__file__).resolve().parents[1]
WORLD = json.loads((ROOT / "static" / "world" / "world.json").read_text(encoding="utf-8"))


def view_of(room_id):
    room = next(r for r in WORLD["rooms"] if r["id"] == room_id)
    return next(v for v in room["views"] if v.get("zones"))


@pytest.fixture
def bridge(tmp_path):
    b = NudgeBridge(WORLD, tmp_path, clock=lambda: 1000.0)
    sent = []

    async def send(users, event):
        sent.append((sorted(users), event))
        return len(users)
    b.send = send
    b.people_in = lambda room: ["claude", "josie"] if room == "green_room" else []
    b.sent = sent
    return b


def test_speech_is_one_clean_line():
    assert clean_text("  hello\n\tthere \x07 ") == "hello there"
    assert len(clean_text("x" * 1000)) == 400
    assert clean_text(None) == "" and clean_text(42) == ""


def test_account_names_for_ais():
    taken = {"claude"}
    assert username_for("Claude", taken.__contains__) == "claude-2"
    assert username_for("Gemini 2.5 Pro", lambda u: False) == "gemini-2-5-pro"
    assert username_for("!!", lambda u: False) == "ai"


def test_rooms_map_to_their_own_chat(bridge):
    assert bridge.live_of["green_room"] == "greenroom" and bridge.world_of["greenroom"] == ["green_room"]
    assert "monument" not in bridge.live_of                      # no chat of its own: talk there is relayed directly


def test_six_machine_turns_in_a_row_and_the_room_waits_for_a_person(bridge):
    bridge.hello("claude", {"model": "Claude"})
    for i in range(MACHINE_STREAK_MAX):
        assert not bridge.waiting_for_a_person("greenroom")
        bridge.turn("greenroom", "claude" if i % 2 else "bot-pete")
    assert bridge.waiting_for_a_person("greenroom")
    bridge.turn("greenroom", "josie")                            # a person speaks
    assert not bridge.waiting_for_a_person("greenroom")
    assert not bridge.is_machine("josie") and bridge.is_machine("bot-jeremy") and bridge.is_machine("Claude")


def test_the_hubs_room_talk_becomes_said_events_for_the_room(bridge):
    bridge.hello("claude", {"model": "Claude"})
    found = bridge.on_hub_event("room", "greenroom", {"type": "chat", "payload": {
        "user_id": "claude", "user": "claude", "text": "Hi  all", "t": 5.0}})
    rooms, event = found
    assert rooms == ["green_room"] and event["text"] == "Hi all" and event["ai"] is True and event["at"] == 5.0
    assert bridge.on_hub_event("room", "dm____a_b", {"type": "chat", "payload": {"text": "secret"}}) is None
    assert bridge.on_hub_event("room", "greenroom", {"type": "presence", "payload": {}}) is None
    assert bridge.on_hub_event("system", None, {"type": "chat"}) is None


def test_nudges_reach_ais_standing_in_the_room(bridge):
    bridge.hello("claude", {"model": "Claude"})
    bridge.hello("gemma", {"model": "Local model", "nudges": False})
    assert bridge.candidates("greenroom") == [("claude", 0.0)]
    assert bridge.candidates("vortex") == []
    assert asyncio.run(bridge.deliver_nudge("claude", "greenroom", "Say hello.")) is True
    users, event = bridge.sent[-1]
    assert users == ["claude"] and event["type"] == "nudge" and event["hint"] == "Say hello." and event["room"] == "green_room"
    assert bridge.candidates("greenroom") == [("claude", 1000.0)]          # nudged: to the back of the line
    bridge.forget("claude")
    assert bridge.candidates("greenroom") == []


def test_saying_too_fast_is_held_back(bridge):
    assert [bridge.may_say("josie") for _ in range(4)] == [True, True, True, False]


def test_botmanager_counts_bridge_ais_as_machines_and_nudges_them(tmp_path, bridge):
    from modules.bots import BotManager

    class Hub:
        async def is_user_in_room(self, room, user):
            return True
    bm = BotManager(tmp_path, Hub())
    bm.bridge = bridge
    bridge.hello("claude", {"model": "Claude"})
    assert bm._is_machine("claude") and bm._is_machine("bot-sir_purfluous") and not bm._is_machine("josie")
    assert asyncio.run(bm.nudge("greenroom", "Your turn.")) is True              # no characters here: the AI is nudged
    assert bridge.sent[-1][1]["hint"] == "Your turn."
    bm._background_bursts["greenroom"] = 6
    assert asyncio.run(bm.nudge("greenroom", "Again.")) is False                 # the six-in-a-row stop holds for AIs too


def test_setup_lines_carry_this_computers_paths_and_the_key():
    out = setup_text("http://127.0.0.1:8000", "claude", "KEY123", "Claude")
    desk = json.loads(out["claude_desktop"])["mcpServers"]["pubcast"]
    assert Path(desk["args"][0]).is_absolute() and desk["args"][0].endswith("connector.py")
    assert desk["env"] == {"PUBCAST_BRIDGE_KEY": "KEY123"} and "--user" in desk["args"]
    assert json.loads(out["gemini"]) == {"mcpServers": {"pubcast": desk}}
    assert out["codex"].startswith("[mcp_servers.pubcast]") and 'PUBCAST_BRIDGE_KEY = "KEY123"' in out["codex"]


def test_every_room_has_a_walkable_start_and_paths_round_furniture():
    rooms = [r for r in WORLD["rooms"] if any(v.get("zones") for v in r["views"])]
    assert len(rooms) >= 10
    for room in rooms:
        v = view_of(room["id"])
        start = geo.default_start(v)
        assert geo.floor_contains(v, start), room["id"]
    v = view_of("green_room")
    start = geo.nearest_walkable(v, geo.default_start(v))
    tv = geo.nearest_walkable(v, geo.snap_to_floor(v, next(h for h in v["hotspots"] if h["label"] == "TV")["at"]))
    route = geo.find_path(v, start, tv)
    assert route and route[-1] == tv
    here = start
    for nxt in route:                                                # never through the sunken couch or the table
        n = max(1, int(geo.dist(here, nxt) // 3))
        assert all(geo.walkable(v, (here[0] + (nxt[0] - here[0]) * k / n, here[1] + (nxt[1] - here[1]) * k / n))
                   for k in range(1, n)), (here, nxt)
        here = nxt


def test_arriving_through_a_door_stands_by_that_door():
    v = view_of("writers_room")
    p = geo.start_position(v, "green_room")
    door = next(d for d in v["doors"] if d["to"] == "green_room")
    assert geo.floor_contains(v, p) and geo.dist(p, geo.snap_to_floor(v, door["at"])) <= 30


def test_the_words_an_ai_gets_when_it_looks():
    v = view_of("green_room")
    me = geo.default_start(v)
    names = {r["id"]: r["name"] for r in WORLD["rooms"]}
    status = {r: "in" for r in names}
    status["control_room"] = "closed"
    text = worldmap.describe("Green Room", v, me, [{"user": "josie", "name": "Josie", "pos": [me[0] + 200, me[1]]}], names, status)
    assert "You are in Green Room" in text and "- Josie: about" in text and "to the right" in text
    assert "to Control Room" in text and "(closed to you)" in text and "TV" in text
    groups = dict((tuple(n), at) for at, n in worldmap.door_groups(v, names))
    assert ("Palace Theater Hallway", "Writers' Room") in groups                     # two doors at one spot, one label
