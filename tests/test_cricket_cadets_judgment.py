"""The Cricket Cadet plan (START_HERE/CRICKET_CADETS_PLAN_2026-12-13.md), steps 2 to 9, on the real camera manager and the
real studio actions: who is where, who is talking, following, deciding the shot in a style, orders with conditions,
asking for help in the middle of an order, a Cadet on one camera, the hand on the controls and the safety rules.

The user, 2026-12-13: "So they can follow somebody with the camera, but they can't decide that another subject is more
important at the moment and change to that shot."
"""
from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace

import pytest

from modules.cadet_awareness import Awareness, is_dressing_room, rms_dbfs
from modules.cricket_cadets import (DONE, FAILED, LET_GO, RUNNING, STOPPED, WAITING_FOR_CUE, WAITING_FOR_HELP,
                                    HAND_ON_CAMERA, CadetError, read_lines)
from tests.test_cricket_cadets import Rig, settle


class Walkers:
    """The pub world's walkers, as modules/pubworld_private.py gives them."""

    def __init__(self):
        self.here = {}

    def put(self, user, room="bar", moving=False, name=None):
        self.here[user] = {"user_id": user, "room": room, "view": "main", "pos": [10, 20], "moving": moving,
                           "seen": time.time(), "name": name or user.title()}

    def roster(self, max_age=15, now=None):
        return [dict(r, seen=time.time()) for r in self.here.values()]

    def name_of(self, user):
        return self.here[user]["name"]


class FakeFollower:
    """The Camera Cadet runtime's follow, for the Cadet's side of it."""

    def __init__(self):
        self.follows, self.released, self.lost = {}, [], {}

    def follow(self, source_id, subject, name, locate, framing="medium_shot", pan="smooth", notify=None):
        state, p, why = locate()
        if state != "ok":
            raise ValueError(why)
        self.follows[source_id] = (subject, notify)

    def release(self, source_id, why=""):
        follow = self.follows.pop(source_id, None)
        self.released.append((source_id, why))
        if follow is not None and follow[1] is not None:
            follow[1](source_id, "ended", why or "Let go.")

    def lost_for(self, source_id):
        return self.lost.get(source_id, 0.0)

    def following(self, source_id):
        follow = self.follows.get(source_id)
        return None if follow is None else follow[0]


class Stage:
    def __init__(self):
        self.scene = SimpleNamespace(scale_calibration=SimpleNamespace(meters_per_unit=1.0))
        self.actors = {}

    def put(self, actor, p):
        self.actors[actor] = SimpleNamespace(position=list(p), visible=True)


def world(tmp_path, *, crew=None, manual=None, help_wait=0.3, help_after=0.2):
    walkers, stage, follower = Walkers(), Stage(), FakeFollower()
    asked = []
    awareness = Awareness(walkers=walkers, stage=stage, crew=lambda: dict(crew or {}))

    async def ask(order_id, question_id, cadet, words, choices):
        asked.append({"id": question_id, "cadet": cadet, "words": words, "choices": choices})

    rig = Rig(tmp_path, awareness=awareness, follower=follower, manual=manual, ask=ask, help_wait=help_wait,
              help_after=help_after)
    rig.walkers, rig.stage, rig.follower, rig.aware, rig.asked = walkers, stage, follower, awareness, asked
    rig.cameras.set_program_source("cam_a")
    rig.switches.clear()
    awareness.start(every=0.05)                  # the program looks again ten times a second; here twenty
    return rig


async def talk(rig, who, seconds, db=-12.0):
    """Someone's microphone line, as the sound passes: a loudness number every tenth of a second."""
    end = time.time() + seconds
    while time.time() < end:
        rig.aware.hear(who, db)
        rig.aware.poll()
        await asyncio.sleep(0.05)


async def quiet(rig, seconds):
    end = time.time() + seconds
    while time.time() < end:
        rig.aware.poll()
        await asyncio.sleep(0.05)


def test_loudness_is_one_number_and_never_the_words():
    import struct
    silence = struct.pack("<4h", 0, 0, 0, 0)
    loud = struct.pack("<4h", 16000, -16000, 16000, -16000)
    assert rms_dbfs(silence) == -120.0
    assert -7 < rms_dbfs(loud) < -6


def test_who_is_where_leaves_out_only_the_dressing_room_and_crew_unless_named(tmp_path):
    """The owner, 2026-12-13: "The only place that cannot be filmed is the dressing room. Everywhere else, I'm sorry,
    is fair game." A room with its door on do not disturb is still filmed; there is no "don't film me"."""
    async def run():
        rig = world(tmp_path, crew={"dee": "director"})
        for who, room in (("dana", "bar"), ("eli", "dressing_room"), ("dee", "bar"), ("fay", "snug"),
                          ("gus", "avatar_foundry"), ("hal", "dressing_9f2c1a7b3d4e5f60")):
            rig.walkers.put(who, room)
        rig.aware.poll()
        seen = rig.aware.seeable()
        assert set(seen) == {"dana", "fay"}
        assert "dee" in rig.aware.seeable(named=["dee"])
        assert "eli" not in rig.aware.seeable(named=["eli"])     # naming someone doesn't open the dressing room
        snapshot = {p["key"]: p["left_out"] for p in rig.aware.snapshot()["people"]}
        assert snapshot["dana"] is None and snapshot["fay"] is None and "the director" in snapshot["dee"]
        for key in ("eli", "gus", "hal"):
            assert snapshot[key] == f"{key.title()} is in the dressing room, and the dressing room is never filmed."
        assert [e["what"] for e in rig.aware.feed()].count("came in") == 6
        assert is_dressing_room("dressing") and not is_dressing_room("studio") and not is_dressing_room("")
        # a stage actor with a walker's account name is that person, with their place in metres
        rig.stage.put("dana", (1.0, 0.0, 2.0))
        rig.aware.poll()
        assert rig.aware.where("dana") == ("ok", (1.0, 0.0, 2.0), "")
        del rig.walkers.here["dana"]
        rig.stage.actors.clear()
        rig.aware.poll()
        assert rig.aware.feed()[-1]["what"] == "left"

    asyncio.run(run())


def test_an_order_naming_someone_not_here_or_not_allowed_is_refused_before_anything_moves(tmp_path):
    async def run():
        rig = world(tmp_path, crew={"dee": "director"})
        rig.walkers.put("dana")
        rig.walkers.put("eli", "dressing_room")
        rig.aware.poll()
        rig.corps.put_on("Pip", "switcher", "dee")
        for text, words in (("take cam_b\nwhen gus talks: take cam_c", "Line 2: gus isn't here"),
                            ("take cam_b\ncover cam_c eli", "Line 2: Eli is in the dressing room"),
                            ("take cam_b\ndecide", "Line 2: before decide, say which camera is the wide shot"),
                            ("wide cam_a\ndecide", "Line 2: before decide, say which camera shows whom")):
            with pytest.raises(CadetError, match=words):
                rig.corps.give("Pip", "dee", read_lines(text), {}, 1, False)
        assert not rig.switches and rig.cameras.get_program_source().source_id == "cam_a"
        with pytest.raises(CadetError, match="never starts or stops recording"):
            read_lines("take cam_b\nrecord")
        with pytest.raises(CadetError, match="can't tell yet whether someone stands"):
            read_lines("if dana stands: take cam_b")
        with pytest.raises(CadetError) as follow:
            rig.corps.give("Pip", "dee", read_lines("follow cam_b dana"), {}, 1, False)
        assert follow.value.status == 403                    # following is still the owner's rehearsal
        # someone who isn't here yet may be named for "comes in"
        rig.corps.give("Pip", "dee", read_lines("when gus comes in: take cam_c"), {}, 1, False)
        await settle(rig.corps, "Pip", {RUNNING})
        rig.walkers.put("gus")
        done = await settle(rig.corps, "Pip", {DONE})
        assert rig.cameras.get_program_source().source_id == "cam_c"
        assert any("Gus comes in, so: program cam_c" in c for c in done["choices"])

    asyncio.run(run())


def test_when_someone_talks_the_cadet_takes_their_camera_and_if_checks_right_now(tmp_path):
    async def run():
        rig = world(tmp_path)
        rig.walkers.put("dana")
        rig.aware.poll()
        rig.corps.put_on("Pip", "switcher", "dee")
        rig.corps.give("Pip", "dee", read_lines("if dana talks: take cam_c\nwhen dana talks: take cam_b"), {}, 1,
                       False)
        await asyncio.sleep(0.2)
        assert rig.cameras.get_program_source().source_id == "cam_a"   # the if was not so, so it was skipped
        await talk(rig, "dana", 0.7)
        done = await settle(rig.corps, "Pip", {DONE})
        assert rig.cameras.get_program_source().source_id == "cam_b"
        assert any("skipped" in c for c in done["choices"]) and any("Dana talks" in c for c in done["choices"])
        log = [row[0] for row in rig.log]
        assert "CADET_CHOICE" in log and "CADET_SWITCH" in log

    asyncio.run(run())


def test_decide_cuts_to_whoever_talks_goes_wide_on_overlap_and_quiet_and_logs_each_choice(tmp_path):
    """talk_show: hold 2.5 s, wide after 4 s of quiet, wide when two talk at once."""
    async def run():
        rig = world(tmp_path)
        rig.walkers.put("dana")
        rig.walkers.put("eli")
        rig.aware.poll()
        rig.corps.put_on("Pip", "switcher", "dee")
        rig.corps.give("Pip", "dee", read_lines("wide cam_a\ncover cam_b dana\ncover cam_c eli\ndecide until cue"),
                       {}, 1, False)
        await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        await talk(rig, "dana", 1.0)
        assert rig.cameras.get_program_source().source_id == "cam_b"
        await talk(rig, "eli", 3.0)
        assert rig.cameras.get_program_source().source_id == "cam_c"
        both = time.time() + 3.2
        while time.time() < both:
            rig.aware.hear("dana", -12.0)
            rig.aware.hear("eli", -12.0)
            rig.aware.poll()
            await asyncio.sleep(0.05)
        assert rig.cameras.get_program_source().source_id == "cam_a"
        rig.corps.cue("Pip", "dee")
        done = await settle(rig.corps, "Pip", {DONE})
        assert done["choices"][:3] == ["cut to cam_b: Dana is talking", "cut to cam_c: Eli is talking",
                                       "cut to cam_a: more than one person is talking, so the wide shot"]
        decisions = [row for row in rig.log if row[0] == "CADET_CHOICE"]
        assert decisions and all(row[1] == "cadet:Pip" and "given_by=dee" in row[3] for row in decisions)

    asyncio.run(run())


def test_decide_in_quiet_goes_back_to_the_main_subject_and_a_hand_on_the_switcher_takes_it_back(tmp_path):
    async def run():
        rig = world(tmp_path)
        rig.walkers.put("dana")
        rig.walkers.put("eli")
        rig.aware.poll()
        rig.corps.put_on("Pip", "switcher", "dee")
        rig.corps.give("Pip", "dee", read_lines("wide cam_a\ncover cam_b dana\ncover cam_c eli\n"
                                                "decide calm main dana for 60 seconds"), {}, 1, False)
        await talk(rig, "eli", 1.0)
        assert rig.cameras.get_program_source().source_id == "cam_c"
        rig.cameras.set_program_source("cam_a")                # someone switches by hand
        gone = await settle(rig.corps, "Pip", {LET_GO})
        assert "switched by hand" in gone["note"]
        await talk(rig, "dana", 1.0)
        assert rig.cameras.get_program_source().source_id == "cam_a"   # nothing moves after a hand took it back

    asyncio.run(run())


def test_decide_on_preview_leaves_program_alone(tmp_path):
    async def run():
        rig = world(tmp_path)
        rig.walkers.put("dana")
        rig.aware.poll()
        rig.corps.put_on("Pip", "switcher", "dee")
        rig.corps.give("Pip", "dee", read_lines("wide cam_a\ncover cam_b dana\ndecide interview on preview until cue"),
                       {}, 1, False)
        await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        await talk(rig, "dana", 1.0)
        assert rig.cameras.get_preview_source().source_id == "cam_b"
        assert rig.cameras.get_program_source().source_id == "cam_a"
        rig.corps.cue("Pip", "dee")
        done = await settle(rig.corps, "Pip", {DONE})
        assert done["choices"][0] == "put cam_b on preview: Dana is talking"

    asyncio.run(run())


def test_following_someone_lost_asks_for_help_holds_and_carries_on_with_the_answer(tmp_path):
    async def run():
        rig = world(tmp_path, help_wait=5)
        rig.walkers.put("dana")
        rig.stage.put("dana", (1.0, 0.0, 2.0))
        rig.aware.poll()
        rig.corps.put_on("Pip", "switcher", "josie")
        rig.corps.give("Pip", "josie", read_lines("follow cam_b dana until cue"), {}, 1, True)
        await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        assert rig.follower.following("cam_b") == "dana"
        rig.follower.lost["cam_b"] = 6.0                     # the camera lost Dana a while ago and went wide
        waiting = await settle(rig.corps, "Pip", {WAITING_FOR_HELP})
        assert waiting["state_words"] == "Waiting for help"
        assert waiting["question"]["choices"] == ["Keep the wide shot and keep looking", "Let go of the camera",
                                                  "Stop the order"]
        assert rig.asked and "Jeremy Cricket: Cadet Pip asks:" in rig.asked[0]["words"]
        with pytest.raises(CadetError):
            rig.corps.answer("Pip", "dee", "Q-wrong", 1)
        rig.corps.answer("Pip", "dee", waiting["question"]["id"], 1)
        back = await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        assert ("cam_b", "The director said to let go.") in rig.follower.released
        assert "dee answered: Let go of the camera" in back["choices"][-1]
        rig.corps.cue("Pip", "josie")
        await settle(rig.corps, "Pip", {DONE})

    asyncio.run(run())


def test_nobody_answering_in_time_is_said_to_the_director_and_the_safe_choice_is_taken(tmp_path):
    async def run():
        rig = world(tmp_path, help_wait=0.3)
        rig.walkers.put("dana")
        rig.stage.put("dana", (1.0, 0.0, 2.0))
        rig.aware.poll()
        rig.corps.put_on("Pip", "switcher", "josie")
        rig.corps.give("Pip", "josie", read_lines("follow cam_b dana\nhold 0.1"), {}, 1, True)
        rig.follower.lost["cam_b"] = 6.0
        await settle(rig.corps, "Pip", {WAITING_FOR_HELP})
        for _ in range(100):
            if rig.director:
                break
            await asyncio.sleep(0.02)
        assert "nobody answered in 0.3 seconds, so it chose: Keep the wide shot and keep looking" in rig.director[0]
        assert rig.follower.following("cam_b") == "dana"     # still following; still on the order
        stopped = rig.corps.halt("Pip", "josie")
        assert stopped["state"] == STOPPED and rig.follower.following("cam_b") is None

    asyncio.run(run())


def test_the_manual_comes_first(tmp_path):
    async def run():
        piece = SimpleNamespace(title="Cricket Cadets", kind="trouble", text="If the camera loses the person: Let go of the camera.")
        manual = SimpleNamespace(find=lambda question: SimpleNamespace(piece=piece))
        rig = world(tmp_path, manual=manual)
        rig.walkers.put("dana")
        rig.stage.put("dana", (1.0, 0.0, 2.0))
        rig.aware.poll()
        rig.corps.put_on("Pip", "switcher", "josie")
        rig.corps.give("Pip", "josie", read_lines("follow cam_b dana until cue"), {}, 1, True)
        await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        rig.follower.lost["cam_b"] = 6.0
        for _ in range(100):
            if rig.follower.following("cam_b") is None:
                break
            await asyncio.sleep(0.02)
        assert rig.follower.following("cam_b") is None and not rig.asked
        assert "the manual (Cricket Cadets) says: Let go of the camera" in rig.corps.cadet("Pip")["current"]["choices"][-1]
        rig.corps.halt("Pip", "josie")

    asyncio.run(run())


def test_a_cadet_on_one_camera_works_that_camera_only_and_a_hand_on_it_takes_it_back(tmp_path):
    async def run():
        rig = world(tmp_path)
        rig.walkers.put("dana")
        rig.stage.put("dana", (1.0, 0.0, 2.0))
        rig.aware.poll()
        rig.corps.put_on("Pip", "switcher", "josie")
        cam = rig.corps.put_on("Wren", "camera:cam_b", "josie")
        assert cam["equipment_words"] == "Camera cam_b"
        with pytest.raises(CadetError, match="on camera cam_b"):
            rig.corps.put_on("Moss", "camera:cam_b", "josie")
        with pytest.raises(CadetError, match="works that camera only"):
            rig.corps.give("Wren", "josie", read_lines("take cam_c"), {}, 1, True)
        with pytest.raises(CadetError, match="Cadet Wren is on camera cam_b"):
            rig.corps.give("Pip", "josie", read_lines("follow cam_b dana"), {}, 1, True)
        rig.corps.give("Wren", "josie", read_lines("follow dana"), {}, 1, True)
        await asyncio.sleep(0.1)
        assert rig.follower.following("cam_b") == "dana"
        # someone moves the camera by hand
        rig.follower.release("cam_b", HAND_ON_CAMERA)
        gone = await settle(rig.corps, "Wren", {LET_GO})
        assert "by hand" in gone["note"]
        # the switcher Cadet still switches to it: the two work one show
        rig.corps.give("Pip", "josie", read_lines("take cam_b"), {}, 1, True)
        await settle(rig.corps, "Pip", {DONE})
        assert rig.cameras.get_program_source().source_id == "cam_b"

    asyncio.run(run())


def test_going_into_the_dressing_room_mid_follow_ends_it_and_the_director_is_told(tmp_path):
    async def run():
        rig = world(tmp_path)
        rig.walkers.put("dana")
        rig.stage.put("dana", (1.0, 0.0, 2.0))
        rig.aware.poll()
        rig.corps.put_on("Pip", "switcher", "josie")
        rig.corps.give("Pip", "josie", read_lines("follow cam_b dana until cue"), {}, 1, True)
        await settle(rig.corps, "Pip", {WAITING_FOR_CUE})
        rig.walkers.put("dana", "dressing_room")
        rig.aware.poll()
        assert rig.aware.where("dana")[0] == "end"
        # the runtime ends the follow on its next look; here the fake does what the runtime does
        rig.follower.release("cam_b", rig.aware.where("dana")[2])
        for _ in range(50):
            if rig.director:
                break
            await asyncio.sleep(0.02)
        assert "stopped following Dana on cam_b: Dana is in the dressing room, and the dressing room is never filmed." in rig.director[0]
        rig.corps.cue("Pip", "josie")
        await settle(rig.corps, "Pip", {DONE})

    asyncio.run(run())
