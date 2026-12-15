"""The doors of a PubCast place (modules/pubworld_doors.py) and what other players may learn about a walker
(modules/pubworld_private.py). Rules only; the real host is driven in tests/test_two_player_world.py."""
from __future__ import annotations

import json

import pytest

from modules.pubworld_doors import KNOCK_TTL, PLACE, PubWorldDoors
from modules.pubworld_private import PubWorldPrivate

ROOMS = {"monument": "Monument", "vortex_bar": "Vortex Bar", "dressing_room": "Dressing room"}


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def doors(tmp_path, clock=None):
    return PubWorldDoors(tmp_path, ROOMS, arrival="monument", clock=clock or Clock())


def test_every_door_is_locked_by_default_and_hosts_are_always_in(tmp_path):
    d = doors(tmp_path)
    assert d.place_status("visitor", "guest") == "knock"
    assert all(d.room_status("visitor", "viewer", r) == "knock" for r in ROOMS)
    assert d.place_status("host", "mod") == "in" and d.room_status("josie", "owner", "dressing_room") == "in"
    view = d.view_for("visitor", "guest")
    assert view == {"type": "doors", "host": False, "place": "knock", "arrival": "monument", "rooms": {r: "knock" for r in ROOMS}}


def test_an_invite_lets_someone_in_and_is_kept_on_disk(tmp_path):
    d = doors(tmp_path)
    d.set_invited(PLACE, "Sam", True)
    assert d.place_status("sam", "guest") == "in"                     # names match whatever the capitals
    assert d.room_status("sam", "guest", "vortex_bar") == "in"        # rooms that follow the way in let invited people walk in
    again = doors(tmp_path)
    assert again.place_status("SAM", "guest") == "in"
    assert json.loads((tmp_path / "pubworld" / "doors.json").read_text())["place"]["invited"] == ["Sam"]


def test_a_room_with_its_own_door_still_needs_the_way_in_first(tmp_path):
    d = doors(tmp_path)
    d.set_mode("vortex_bar", "open")
    assert d.room_status("visitor", "guest", "vortex_bar") == "knock"   # still outside the place
    d.set_mode(PLACE, "open")
    assert d.room_status("visitor", "guest", "vortex_bar") == "in"
    d.set_mode("dressing_room", "dnd")
    assert d.room_status("visitor", "guest", "dressing_room") == "closed"
    assert d.view_for("visitor", "guest")["rooms"]["dressing_room"] == "knock"     # from outside it looks like any closed door
    d.set_invited("dressing_room", "visitor", True)
    assert d.room_status("visitor", "guest", "dressing_room") == "in"


def test_a_knock_waits_for_the_host_and_yes_lets_them_in(tmp_path):
    d = doors(tmp_path)
    out = d.knock("visitor", "Vee", "guest", PLACE, hosts_listening=True)
    assert out["result"] == "waiting" and out["knock"]["name"] == "Vee" and out["knock"]["label"] == "the way in"
    assert d.knock("visitor", "Vee", "guest", PLACE, True)["repeat"] is True        # knocking again is the same knock
    kn = d.answer(out["knock"]["id"], "josie", True)
    assert kn["let_in"] is True and d.place_status("visitor", "guest") == "in"
    with pytest.raises(KeyError):
        d.answer(out["knock"]["id"], "josie", True)                                 # answered once only


def test_no_makes_the_visitor_wait_longer_each_time(tmp_path):
    c = Clock(); d = doors(tmp_path, c)
    kid = d.knock("v", "v", "guest", PLACE, True)["knock"]["id"]
    d.answer(kid, "josie", False)
    assert d.knock("v", "v", "guest", PLACE, True) == {"result": "wait", "door": PLACE, "retry_in": 60}
    c.t += 61
    d.answer(d.knock("v", "v", "guest", PLACE, True)["knock"]["id"], "josie", False)
    assert d.knock("v", "v", "guest", PLACE, True)["retry_in"] == 120
    c.t += 10_000
    for _ in range(6):
        d.answer(d.knock("v", "v", "guest", PLACE, True)["knock"]["id"], "josie", False); c.t += 10_000
    d.answer(d.knock("v", "v", "guest", PLACE, True)["knock"]["id"], "josie", False)
    assert d.knock("v", "v", "guest", PLACE, True)["retry_in"] == 900                # never more than fifteen minutes


def test_do_not_disturb_and_an_empty_house_give_the_same_answer(tmp_path):
    d = doors(tmp_path)
    assert d.knock("v", "v", "guest", PLACE, hosts_listening=False)["result"] == "no_answer"
    d.set_mode(PLACE, "dnd")
    assert d.knock("v", "v", "guest", PLACE, hosts_listening=True)["result"] == "no_answer"
    assert d.pending() == []                                                         # nothing reached a host


def test_a_knock_on_an_inside_room_from_outside_is_a_knock_on_the_way_in(tmp_path):
    d = doors(tmp_path)
    d.set_mode("vortex_bar", "knock")
    assert d.knock("v", "v", "guest", "vortex_bar", True)["door"] == PLACE


def test_unanswered_knocks_are_given_up_and_a_visitor_who_leaves_takes_theirs(tmp_path):
    c = Clock(); d = doors(tmp_path, c)
    d.knock("a", "a", "guest", PLACE, True); d.knock("b", "b", "guest", PLACE, True)
    assert [k["user"] for k in d.withdraw("A")] == ["a"]
    c.t += KNOCK_TTL
    assert [k["user"] for k in d.expire()] == ["b"] and d.pending() == []


def test_uninviting_takes_back_a_knocks_admission(tmp_path):
    d = doors(tmp_path)
    d.answer(d.knock("v", "v", "guest", PLACE, True)["knock"]["id"], "josie", True)
    d.set_invited(PLACE, "v", False)
    assert d.place_status("v", "guest") == "knock"


def test_bad_settings_are_refused_and_a_damaged_file_keeps_the_doors_locked(tmp_path):
    d = doors(tmp_path)
    with pytest.raises(ValueError):
        d.set_mode(PLACE, "place")
    with pytest.raises(KeyError):
        d.set_mode("nowhere", "open")
    with pytest.raises(ValueError):
        d.set_invited(PLACE, "not a name!", True)
    (tmp_path / "pubworld").mkdir(exist_ok=True)
    (tmp_path / "pubworld" / "doors.json").write_text("{not json", encoding="utf-8")
    assert doors(tmp_path).place_status("v", "guest") == "knock"


class FakeSocket:
    def __init__(self):
        self.sent = []

    async def send_text(self, text):
        self.sent.append(json.loads(text))


def test_other_players_learn_only_the_public_part_of_a_walker():
    p = PubWorldPrivate()
    p.register("Josie", FakeSocket(), "owner"); p.set_name("josie", "Josie Curtsey")
    p.update_presence("Josie", {"room": "vortex_bar", "view": "main", "pos": [10, 20], "char": "pete", "fps": 59, "tris": 9000,
                                "avatar": "walking-girl", "vx": 1, "vy": 0, "moving": True,
                                "pet": {"avatar": "husky", "name": "Rex", "pos": [12, 22], "act": "sit", "mood": "happy", "secret": 1}})
    pub = p.public(p.record("josie"))
    assert pub == {"user": "Josie", "name": "Josie Curtsey", "room": "vortex_bar", "view": "main", "pos": [10.0, 20.0], "char": "pete",
                   "avatar": "walking-girl", "vx": 1.0, "vy": 0.0, "moving": True,
                   "pet": {"avatar": "husky", "name": "Rex", "pos": [12.0, 22.0], "vx": 0.0, "vy": 0.0, "moving": False, "run": False,
                           "act": "sit", "mood": "happy", "words": "", "ball": None, "bh": 0.0, "cue": "", "seq": 0},
                   # name tags (Josie, 2026-12-09): the AI mark and a real name, both decided by the host, never the page
                   "ai": False, "real_name": ""}
    assert "fps" not in pub and "rtt_ms" not in pub and "tris" not in pub


def test_a_real_name_reaches_other_players_only_when_its_owner_shows_it(tmp_path):
    """Wired the way main.py wires it: the tag comes from the host's NameTags, never from what the page sends."""
    from modules.name_tags import NameTags
    tags = NameTags(tmp_path)
    p = PubWorldPrivate()
    p.tag_of = lambda user: {"ai": False, "real_name": tags.shown_real_name(user)}
    p.register("Vee", FakeSocket(), "guest")
    p.update_presence("Vee", {"room": "bar", "view": "main", "pos": [1, 1], "real_name": "typed by the page", "ai": True})
    assert p.public(p.record("vee"))["real_name"] == "" and p.public(p.record("vee"))["ai"] is False
    tags.set_mine("Vee", "Veronica Test", False)                      # filled in but hidden
    assert "Veronica" not in json.dumps(p.public(p.record("vee")))
    tags.set_mine("Vee", "Veronica Test", True)                       # she ticks "show"
    assert p.public(p.record("vee"))["real_name"] == "Veronica Test"
    tags.set_mine("Vee", "Veronica Test", False)                      # and takes it back
    assert "Veronica" not in json.dumps(p.public(p.record("vee")))


def test_neighbours_are_the_people_in_the_same_picture_and_a_bad_avatar_id_is_dropped():
    p = PubWorldPrivate()
    for u in ("a", "b", "c", "d"):
        p.register(u, FakeSocket(), "guest")
    p.update_presence("a", {"room": "bar", "view": "main", "pos": [1, 1], "avatar": "../../etc"}, now=100)
    p.update_presence("b", {"room": "bar", "view": "main", "pos": [2, 2]}, now=100)
    p.update_presence("c", {"room": "bar", "view": "stage", "pos": [3, 3]}, now=100)
    p.update_presence("d", {"room": "bar", "view": "main", "pos": None}, now=100)       # in a timeout: nowhere to be seen
    assert p.neighbours("a", "bar", "main", now=101) == ["b"]
    assert p.record("a")["avatar"] == ""
    assert p.neighbours("a", "bar", "main", now=200) == []                              # silent for longer than 15 s


def test_a_quick_move_keeps_the_hosts_measurements_and_reports_where_it_was():
    p = PubWorldPrivate()
    p.register("a", FakeSocket())
    assert p.update_move("a", {"room": "bar", "view": "main", "pos": [1, 1]}) == {}
    p.update_presence("a", {"room": "bar", "view": "main", "pos": [1, 1], "fps": 30})
    old = p.update_move("a", {"room": "bar", "view": "main", "pos": [5, 6], "moving": True, "vx": 3, "vy": 4})
    assert old["pos"] == [1.0, 1.0] and p.record("a")["fps"] == 30 and p.record("a")["pos"] == [5.0, 6.0]
    assert p.update_move("nobody", {"pos": [1, 1]}) is None and p.update_move("a", {"pos": "x"}) is None


def test_a_dog_s_bubble_carries_only_its_own_barks_never_a_message():
    p = PubWorldPrivate()
    p.register("a", FakeSocket())
    pet = {"avatar": "husky", "pos": [1, 1], "act": "speak", "mood": "happy", "words": "Woof! Woof!", "cue": "throw", "ball": [2, 2], "bh": 30, "run": True}
    p.update_presence("a", {"room": "bar", "view": "main", "pos": [1, 1], "pet": pet})
    kept = p.record("a")["pet"]
    assert kept["words"] == "Woof! Woof!" and kept["cue"] == "throw" and kept["bh"] == 30.0 and kept["run"] is True
    p.update_presence("a", {"room": "bar", "view": "main", "pos": [1, 1],
                            "pet": dict(pet, words="meet me at 5th and Main", act="hack", mood="angry", cue="<script>", bh=9999)})
    kept = p.record("a")["pet"]
    assert kept["words"] == "" and kept["act"] == "idle" and kept["mood"] == "" and kept["cue"] == "" and kept["bh"] == 0.0
    p.update_presence("a", {"room": "bar", "view": "main", "pos": [1, 1], "pet": dict(pet, ball=None, bh=40)})
    assert p.record("a")["pet"]["bh"] == 0.0                                    # no ball, no ball height
