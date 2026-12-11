"""Show mode (modules/mode_resolver.py) reaches the co-host characters' replies.

Added 2026-12-11 when mode_resolver was wired into modules/bots.py.
"""
import asyncio
import time

from modules.bots import BotManager
from modules.mode_resolver import ModeResolver, ShowMode
from modules.models import BotConfig, BotProvider, ProductionState


class FakeHub:
    def __init__(self, state):
        self.state = dict(state)
        self.posted = []

    def get_production_state(self):
        return dict(self.state)

    async def get_recent_history(self, room, limit=10):
        return [{"user": "Josie", "text": "How are we doing?", "user_id": "josie"}]

    async def post_chat_message(self, room, user_id, text):
        self.posted.append((room, user_id, text))
        return {"message_id": "m1"}

    async def is_user_in_room(self, room, user_id):
        return True


def manager(tmp_path, state):
    mgr = BotManager(tmp_path, FakeHub(state))
    prompts = []

    async def fake_provider(cfg, prompt):
        prompts.append(prompt)
        return "Fine, thanks."
    mgr._call_provider = fake_provider
    return mgr, prompts


def cfg(**extra):
    return BotConfig(bot_id="tester", name="Tester", provider=BotProvider.OLLAMA, model="test", api_key_env="", rooms=["main"], **extra)


def test_post_show_lasts_past_one_message():
    r = ModeResolver()
    assert r.resolve({"on_air": True}).mode is ShowMode.LIVE
    assert r.resolve({"on_air": False}).mode is ShowMode.POST_SHOW
    assert r.resolve({"on_air": False}).mode is ShowMode.POST_SHOW
    r._mode_entered_at = time.time() - ModeResolver.POST_SHOW_WINDOW_S - 1
    assert r.resolve({"on_air": False}).mode is ShowMode.IDLE


def test_operator_show_mode_pins_the_mode():
    r = ModeResolver()
    assert r.resolve({"show_mode": "rehearsal", "on_air": True}).mode is ShowMode.REHEARSAL
    assert r.resolve({"show_mode": "auto", "on_air": True}).mode is ShowMode.LIVE
    assert ProductionState().show_mode == "auto"
    assert ProductionState(show_mode="pre_show").show_mode == "pre_show"


def test_live_note_reaches_the_reply_prompt(tmp_path):
    mgr, prompts = manager(tmp_path, {"on_air": True})
    from modules.bots import BotSession
    session = BotSession(config=cfg())
    out = asyncio.run(mgr._generate_and_send(session, {"room": "main", "text": "hi", "user_id": "josie"}))
    assert out["ok"] is True
    assert "Show mode live: YOU ARE LIVE ON AIR" in prompts[0]
    # One line: the stage direction never becomes a speaker line for offline responders.
    assert all(not line.startswith("Show mode") for line in prompts[0].splitlines())


def test_idle_note_when_off_air(tmp_path):
    mgr, prompts = manager(tmp_path, {"on_air": False})
    from modules.bots import BotSession
    asyncio.run(mgr._generate_and_send(BotSession(config=cfg()), {"room": "main", "text": "hi", "user_id": "josie"}))
    assert "Show mode idle:" in prompts[0]


def test_characters_do_not_answer_each_other_live(tmp_path):
    mgr, _ = manager(tmp_path, {"on_air": True})
    scheduled = []

    async def fake_schedule(session, payload):
        scheduled.append(payload)
    mgr._schedule_reply = fake_schedule
    from modules.bots import BotSession
    mgr._configs = {"tester": cfg(auto_reply=True)}
    mgr._sessions = {"tester": BotSession(config=cfg(auto_reply=True))}
    other_bot = mgr.bot_user_id("other")
    asyncio.run(mgr.on_chat_message({"room": "main", "user_id": other_bot, "text": "@Tester hello"}))
    assert scheduled == []
    mgr.hub.state = {"on_air": False, "show_mode": "rehearsal"}
    asyncio.run(mgr.on_chat_message({"room": "main", "user_id": other_bot, "text": "@Tester hello"}))
    assert len(scheduled) == 1


def test_live_caps_ollama_tokens():
    from modules.bots import SHOW_PARAMS, _show_capped_tokens
    from modules.mode_resolver import MODE_PARAMS
    SHOW_PARAMS.set(MODE_PARAMS[ShowMode.LIVE])
    assert _show_capped_tokens(400) == 150
    SHOW_PARAMS.set(None)
    assert _show_capped_tokens(400) == 400
