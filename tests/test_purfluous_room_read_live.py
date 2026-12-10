import shutil
from pathlib import Path

from tests.host_lifespan_helpers import run_isolated_host


def test_main_host_delivers_room_read_through_bot_manager(tmp_path):
    data_dir = tmp_path / "data"
    bot_dir = data_dir / "bots"
    bot_dir.mkdir(parents=True)
    source = Path(__file__).resolve().parents[1] / "data" / "bots" / "sir_purfluous.json"
    shutil.copy2(source, bot_dir / source.name)

    run_isolated_host(r'''
import asyncio
import json
from pathlib import Path
from starlette.testclient import TestClient

import main


async def exercise():
    manager = main.bot_manager
    hub = main.hub
    assert manager is not None and hub is not None
    config = manager.get_config("sir_purfluous")
    assert config is not None
    settings = dict(config.settings)
    settings["offline_character"] = True
    config = config.model_copy(update={"settings": settings})
    manager._configs[config.bot_id] = config
    session = manager._sessions[config.bot_id]
    session.config = config

    hub.on_chat_callback = None
    payload = {
        "room": "studio",
        "user": "Bob",
        "user_id": "bob",
        "text": "I just need to vent for a sec",
    }
    await hub.post_chat_message(payload["room"], payload["user_id"], payload["text"])
    result = await manager._generate_and_send(session, payload)
    assert result == {"ok": True, "offline": True}

    history = await hub.get_recent_history("studio", limit=4)
    reply = next(entry for entry in history
                 if entry["user_id"] == "bot-sir_purfluous"
                 and not entry["text"].startswith("My full powers wait"))
    assert reply["user_id"] == "bot-sir_purfluous"
    deck = json.loads(Path("data/characters/sir_purfluous.json").read_text(encoding="utf-8"))["cue_cards"]["cards"]
    vent_lines = {card["text"] for card in deck if card.get("kind") == "steady" and card.get("need") == "vent"}
    assert reply["text"] in vent_lines

    captured = {}

    async def speaking_provider(provider_config, prompt):
        captured["prompt"] = prompt
        return "I hear you."

    settings["offline_character"] = False
    config = config.model_copy(update={"settings": settings})
    manager._configs[config.bot_id] = config
    session.config = config
    manager._call_provider = speaking_provider
    online_payload = {
        "room": "studio",
        "user": "Carol",
        "user_id": "carol",
        "text": "I just need to vent for a sec",
    }
    await hub.post_chat_message(online_payload["room"], online_payload["user_id"], online_payload["text"])
    online_result = await manager._generate_and_send(session, online_payload)
    assert online_result == {"ok": True, "offline": False}
    assert "Stage direction (private): Room read (private):" in captured["prompt"]
    assert "They want to be heard, not fixed" in captured["prompt"]


with TestClient(main.app):
    asyncio.run(exercise())
''', data_dir)
