"""The production conduct desk (modules/response_execution_layer.py) in the live chat.

Added 2026-12-11 when the module was wired into modules/bots.py (it had no caller).
"""
import asyncio

from modules.bots import BotManager, BotSession
from modules.models import BotConfig, BotProvider, ProductionState
from modules.response_execution_layer import CrewDesk, rating_violation


def test_rating_check_reads_whole_words_and_adds_up_from_looser_ratings():
    assert rating_violation("hello there, classy", "children") is None
    assert rating_violation("what the hell", "children") == "hell"
    assert rating_violation("what the hell", "teen") is None
    assert rating_violation("fuck this", "children") == "fuck"   # stricter ratings forbid the looser lists too
    assert rating_violation("fuck this", "teen") == "fuck"
    assert rating_violation("fuck this", "adult") is None
    assert rating_violation("kiss my ass", "family") == "ass"
    assert rating_violation("fuck", "unknown-rating") is None     # read as the platform default, adult
    assert ProductionState().content_rating == "adult"


def test_desk_opens_on_live_three_strikes_and_closes_off_air(tmp_path):
    desk = CrewDesk(db_path=tmp_path / "p.db")
    idle = desk.on_message("main", "guest1", "fuck", "idle", "teen")
    assert idle.session_id is None and idle.directive is None
    first = desk.on_message("main", "guest1", "nice to be here", "live", "teen")
    assert first.disclaimer and "TV-14" in first.disclaimer and first.directive is None
    calls = [desk.on_message("main", "guest1", "fuck that", "live", "teen") for _ in range(3)]
    assert all(c.disclaimer is None for c in calls)                # served once per room
    postures = [c.directive.posture.value for c in calls]
    assert postures == ["escalate", "escalate", "bridge_to_break"]
    status = desk.status()
    assert status["strikes"]["guest1"] == 3
    assert [d["command"] for d in status["director"]] == ["cut_to_break"]
    assert desk.on_message("stage", "guest2", "hi", "live", "teen").disclaimer   # a new room gets it too
    desk.on_message("main", "guest1", "bye", "post_show", "teen")
    assert desk.status()["active"] is False
    assert "Rating: teen" in desk.status()["last_report"]


def test_what_the_character_said_is_logged_for_the_session_report(tmp_path):
    desk = CrewDesk(db_path=tmp_path / "p.db")
    call = desk.on_message("main", "guest1", "fuck", "live", "teen")
    assert desk.record_execution(call.directive.directive_id, "pete", "Easy on the language, friend.")
    assert not desk.record_execution(call.directive.directive_id, "pete", "again")   # logged once
    desk.on_message("main", "guest1", "bye", "idle", "teen")
    assert "Responses: 1" in desk.status()["last_report"]


def test_conduct_request_goes_to_one_character_in_its_stage_note(tmp_path):
    class FakeHub:
        def __init__(self):
            self.state = {"on_air": True, "content_rating": "teen"}
            self.system = []

        def get_production_state(self):
            return dict(self.state)

        async def post_system_message(self, room, text, **kw):
            self.system.append((room, text, kw.get("author_id")))

        async def get_recent_history(self, room, limit=10):
            return []

        async def is_user_in_room(self, room, user_id):
            return True

    mgr = BotManager(tmp_path, FakeHub())
    scheduled = []

    async def fake_schedule(session, payload):
        scheduled.append((session.config.bot_id, payload))
    mgr._schedule_reply = fake_schedule

    def cfg(bot_id):
        return BotConfig(bot_id=bot_id, name=bot_id, provider=BotProvider.OLLAMA, model="t",
                         api_key_env="", rooms=["main"], mention_only=True)
    mgr._configs = {"a": cfg("a"), "b": cfg("b")}
    mgr._sessions = {"a": BotSession(config=cfg("a")), "b": BotSession(config=cfg("b"))}
    asyncio.run(mgr.on_chat_message({"room": "main", "user_id": "guest1", "user": "Guest", "text": "fuck this"}))
    assert mgr.hub.system and "TV-14" in mgr.hub.system[0][1] and mgr.hub.system[0][2] == "production"
    assert len(scheduled) == 1                                      # one character, though none was mentioned
    note = scheduled[0][1]["crew_note"]
    assert scheduled[0][1]["crew_directive_id"]
    assert note.startswith("Crew directive (escalate)") and "\n" not in note
    scheduled.clear()
    asyncio.run(mgr.on_chat_message({"room": "main", "user_id": "guest1", "text": "lovely weather"}))
    assert scheduled == []                                          # clean line, mention-only characters hold


def test_crew_note_reaches_the_reply_prompt(tmp_path):
    class Hub:
        def get_production_state(self):
            return {"on_air": True}

        async def get_recent_history(self, room, limit=10):
            return [{"user": "Guest", "text": "fuck this", "user_id": "guest1"}]

        async def post_chat_message(self, room, user_id, text):
            return {"message_id": "m"}

    mgr = BotManager(tmp_path, Hub())
    prompts = []

    async def provider(cfg, prompt):
        prompts.append(prompt)
        return "Easy now."
    mgr._call_provider = provider
    session = BotSession(config=BotConfig(bot_id="a", name="A", provider=BotProvider.OLLAMA, model="t",
                                          api_key_env="", rooms=["main"]))
    note = 'Crew directive (escalate): Issue first conduct request. Say it in your own voice, something like: "Watch the language please."'
    out = asyncio.run(mgr._generate_and_send(session, {"room": "main", "text": "fuck this", "user_id": "guest1", "crew_note": note}))
    assert out["ok"] is True
    assert note in prompts[0]
