"""One Cricket per person per session (modules/cricket_roster.py) and the manual's machine copy (modules/manual_map.py)."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from modules.cricket_network import CricketNetwork
from modules.cricket_roster import STANDING, CricketRoster, cricket_id_for, small_talk
from modules.manual_map import ManualMap, machine_copy, page_files, read_rooms
from pubpartner.cartridge import load_cartridge

ROOT = Path(__file__).resolve().parent.parent


def test_each_person_gets_their_own_cricket_and_one_per_session(tmp_path):
    roster = CricketRoster(tmp_path)
    sam = roster.issue("sam", "sam Cricket")
    assert sam["session_id"] == STANDING and sam["new"] and sam["name"] == "sam Cricket"
    again = roster.issue("sam", "sam Cricket")
    assert again["binding_id"] == sam["binding_id"] and not again["new"]          # the same Cricket, not a second
    vic = roster.issue("vic", "vic Cricket")
    assert vic["binding_id"] != sam["binding_id"] and vic["cricket_id"] != sam["cricket_id"]
    # a new session: a Cricket issued for it, and the everyday one retired
    shoot = roster.issue("sam", "sam Cricket", "S-1", "Friday shoot")
    assert shoot["new"] and shoot["session_name"] == "Friday shoot"
    assert roster.binding("sam", sam["binding_id"]) is None
    assert roster.binding("sam", shoot["binding_id"]).session_id == "S-1"
    assert {(c["person"], c["session_id"]) for c in roster.issued()} == {("sam", "S-1"), ("vic", STANDING)}
    # the same identity across sessions: one cartridge per person
    assert shoot["cricket_id"] == sam["cricket_id"] == cricket_id_for("sam")


def test_a_cricket_answers_only_its_own_person_and_not_after_its_session_closes(tmp_path):
    roster = CricketRoster(tmp_path)
    open_sessions = {"S-1"}
    roster.is_open = lambda sid: sid in open_sessions
    mine = roster.issue("sam", "sam Cricket", "S-1", "Shoot")
    assert roster.binding("vic", mine["binding_id"]) is None                       # not someone else's
    assert roster.binding("SAM", mine["binding_id"]) is not None                   # names are not case-sensitive
    first = roster.binding("sam", mine["binding_id"])
    assert roster.binding("sam", mine["binding_id"]) == first                      # stable, so the network trusts it
    open_sessions.clear()
    assert roster.binding("sam", mine["binding_id"]) is None
    assert roster.issued() == []


def test_the_cricket_is_a_real_cartridge_that_loads_and_keeps_no_memories(tmp_path):
    roster = CricketRoster(tmp_path)
    mine = roster.issue("Sam Smith", "Sam Cricket")
    folder = tmp_path / "cartridges" / mine["cricket_id"]
    assert "sam" not in folder.name.lower()                                         # the folder says nothing of who
    cart = load_cartridge(folder)
    try:
        assert cart.name == "Sam Cricket"
        assert any("never changes a setting" in b for b in cart.definition.identity.boundaries)
        assert any("E-Pete" in b for b in cart.definition.identity.boundaries)
        assert cart.memory.count() == 0
    finally:
        cart.close()
    assert "show me" in mine["skills"] and "take me there" in mine["skills"]
    assert mine["greeting"].startswith("Hey, I'm Sam Cricket")
    # it survives a restart: a new roster on the same folder finds the same Cricket
    again = CricketRoster(tmp_path).issue("Sam Smith", "Sam Cricket")
    assert again["binding_id"] == mine["binding_id"]


def test_a_half_written_cricket_is_set_aside_not_deleted(tmp_path):
    folder = tmp_path / "cartridges" / cricket_id_for("sam")
    folder.mkdir(parents=True)
    (folder / "character.yaml").write_text("broken: [", encoding="utf-8")
    CricketRoster(tmp_path).issue("sam", "sam Cricket")
    kept = [p for p in (tmp_path / "cartridges").iterdir() if ".unfinished-" in p.name]
    assert len(kept) == 1 and (kept[0] / "character.yaml").read_text(encoding="utf-8") == "broken: ["


def test_small_talk_is_only_greetings_thanks_and_who_are_you():
    assert small_talk("hi", "sam Cricket")
    assert small_talk("Thanks!", "sam Cricket")
    assert "sam Cricket" in small_talk("who are you?", "sam Cricket")
    assert small_talk("what can you do?", "x")
    for not_talk in ("hi, how do I mute someone", "my mic is broken", "thanks but it still won't load",
                     "how do I save", "Jack keeps swearing"):
        assert small_talk(not_talk, "sam Cricket") is None, not_talk


def test_the_network_checks_the_binding_before_the_cricket_answers(tmp_path):
    roster = CricketRoster(tmp_path)
    mine = roster.issue("sam", "sam Cricket")

    async def knows(binding, question):
        return {"local_answer": f"for {binding.principal_id}", "source_ids": ["talk"]}

    net = CricketNetwork(resolve=roster.binding, context=knows)
    said = asyncio.run(net.consult("sam", mine["binding_id"], "hi"))
    assert said.status == "local_guidance" and said.text == "for sam"
    with pytest.raises(PermissionError):
        asyncio.run(net.consult("vic", mine["binding_id"], "hi"))                  # someone else's Cricket: nothing


def test_page_files_are_read_from_the_route_lines():
    source = '''
@app.get("/walk",            include_in_schema=False)
@app.get("/world-walk",      include_in_schema=False)
async def page_world_walk(request: Request):     return _page("world_walk.html", request)

@app.get("/api/byok")
async def byok():
    return {"x": 1}

@app.get("/positions",       include_in_schema=False)
async def page_positions(request: Request):
    return _page("positions.html", request)
'''
    assert page_files(source) == {"/walk": "world_walk.html", "/world-walk": "world_walk.html",
                                  "/positions": "positions.html"}


def test_the_machine_copy_names_the_page_the_controls_and_the_room():
    manual = """# Manual

## Name tags

**How to reach it**

On the walking page (address ending /walk), press **Name tags** at the top.

**How to use it**

- Press it.

## Pausing a take

**How to reach it**

Walk to the Control Room and press **PAUSE** on the **Director Switcher**.

## Something with no place

**How to reach it**

Ask the owner.
"""
    rooms = read_rooms('{"rooms": [{"id": "control_room", "name": "Control Room"}]}')
    copy = machine_copy(manual, {"/walk": "world_walk.html", "/control": "control.html"}, rooms,
                        {"/walk": "<button>Name tags</button>", "/control": "<button>PAUSE</button>"})
    tags, pause, nothing = copy
    assert tags["page"] == "/walk" and tags["page_from"] == "manual"
    assert tags["controls"] == [{"label": "Name tags", "found": True}]
    assert pause["room"] == "control_room" and [c["label"] for c in pause["controls"]] == ["PAUSE", "Director Switcher"]
    assert pause["page"] == ""                    # not every control is on one page: no guess
    assert nothing["page"] == "" and nothing["room"] == "" and nothing["controls"] == []


def test_the_real_manual_points_the_cricket_at_real_pages():
    places = ManualMap(ROOT)
    walk = places.place("Name tags")
    assert walk["page"] == "/walk" and walk["file"] == "world_walk.html"
    assert all(c["found"] for c in walk["controls"])
    assert places.place("Your Cricket (your private line)")["page"] == "/walk"
    assert places.place("The Positions and security log page")["page"] == "/positions"
    assert places.place("no such entry") is None
    pages = {p["path"] for p in places.systems()["pages"]}
    assert {"/walk", "/positions", "/host-line"} <= pages
    assert "control_room" in {r["id"] for r in places.systems()["rooms"]}
