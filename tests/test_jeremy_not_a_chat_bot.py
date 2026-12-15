"""Jeremy is not a chat bot (the user, 2026-12-15: "He's not a chatbot. He talks to the system.").

Nothing loads him as a room chat character, nothing gives him a model reply, and his systems work (the conductor,
Jeremy Cricket's reading, his intake, case memory and vessel) runs with no model at all.
Written by Claude Opus 5.5 (AI, Anthropic), 2026-12-15.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules.bots import NOT_CHAT_BOTS, BotManager
from modules.models import BotConfig, BotProvider
from modules.pub_partner_chat import ROLE_TO_SLOT, SYSTEM_PROMPTS, chat_with_pub_partner
from modules.switchblade_router import decide_switchblade_role

ROOT = Path(__file__).resolve().parents[1]
OLD_CHAT_FILE = {"bot_id": "jeremy", "name": "Jeremy Cricket", "owner_id": "", "provider": "ollama",
                 "model": "google_gemma-3-1b-it-Q4_K_L:latest", "api_key_env": "",
                 "rooms": ["studio", "controlroom", "greenroom", "dressing", "stage"],
                 "system_prompt": "You are Jeremy Cricket.", "auto_reply": True, "mention_only": False}


def _hub():
    return SimpleNamespace(is_user_in_room=lambda *a: asyncio.sleep(0, True), data_dir=None)


def test_the_chat_file_is_gone_from_the_program():
    assert not (ROOT / "data" / "bots" / "jeremy.json").exists()
    import run_reach
    assert "jeremy.json" not in run_reach._BUILTIN_BOT_CONFIGS


def test_an_old_chat_file_in_a_saved_work_folder_is_not_loaded(tmp_path):
    (tmp_path / "bots").mkdir()
    (tmp_path / "bots" / "jeremy.json").write_text(json.dumps(OLD_CHAT_FILE), encoding="utf-8")
    (tmp_path / "bots" / "nova.json").write_text(json.dumps(dict(OLD_CHAT_FILE, bot_id="nova", name="Nova")),
                                                  encoding="utf-8")
    bm = BotManager(data_dir=tmp_path, hub=_hub())
    ids = [c.bot_id for c in bm.list_configs()]
    assert "jeremy" in NOT_CHAT_BOTS and "jeremy" not in ids and "nova" in ids
    assert bm.get_config("jeremy") is None
    assert (tmp_path / "bots" / "jeremy.json").exists()          # left where it is, only not loaded


def test_nobody_can_register_him_as_a_chat_bot(tmp_path):
    bm = BotManager(data_dir=tmp_path, hub=_hub())
    with pytest.raises(ValueError, match="not a chat bot"):
        bm.upsert_config(BotConfig(**OLD_CHAT_FILE))
    assert not (tmp_path / "bots" / "jeremy.json").exists()


def test_bot_manager_has_no_identity_wearing_left():
    assert not hasattr(BotManager, "wear_identity") and not hasattr(BotManager, "_wearing")


def test_no_jeremy_chat_role_and_help_questions_go_to_alex():
    assert "jeremy" not in ROLE_TO_SLOT and "jeremy" not in SYSTEM_PROMPTS
    assert "Jeremy" not in SYSTEM_PROMPTS["gemma"]
    auto = decide_switchblade_role("auto", "help, I'm stuck, how do I fix this problem?")
    assert auto.role == "pub_partner_alex" and auto.slot == "alex"
    asked = decide_switchblade_role("jeremy", "hello")
    assert asked.role == "jeremy" and asked.slot == ""


def test_asking_the_partner_chat_for_jeremy_gets_no_model_reply(tmp_path):
    result = asyncio.run(chat_with_pub_partner(repo_root=ROOT, data_dir=tmp_path,
                                               body={"role": "jeremy", "message": "are you there?"}))
    assert result["ok"] is False and result["error"] == "jeremy_is_not_a_chat_bot"
    assert "Cricket" in result["reply"] and result.get("model") in (None, "")
    assert not (tmp_path / "pub_partner_chat").exists()


def test_model_slots_have_no_jeremy_slot():
    from modules.ai_runtime_slots import DEFAULT_MODEL_SLOTS
    assert "jeremy" not in DEFAULT_MODEL_SLOTS and "gemma" in DEFAULT_MODEL_SLOTS


def test_the_fallback_line_says_why_it_went_elsewhere():
    from modules.cricket_line import went_to
    line = went_to("jeremy", "host")
    assert "intake is not running" in line and "Until he can receive it" not in line


def test_the_conductor_does_not_count_him_as_a_character():
    from modules.room_conductor import FACILITATOR_ID, create_room_conductor
    from modules.universal_memory_system import UniversalMemorySystem
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        mem = UniversalMemorySystem(data_dir=Path(d))
        for cid in ("pete", "jeremy"):
            mem.get_or_create_bank(cid)
        rc = asyncio.run(create_room_conductor(memory_system=mem, bot_manager=SimpleNamespace(_sessions={}), hub=_hub()))
        assert FACILITATOR_ID == "jeremy" and "jeremy" not in rc._ai_states and "pete" in rc._ai_states
        assert rc.detect_directed_ai("hey jeremy, are you there?") is None
