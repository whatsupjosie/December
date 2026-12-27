from tests.host_lifespan_helpers import run_isolated_host


_HOST_SETUP = r'''
import json
import os
from pathlib import Path

# A local construction fixture gives the isolated host a room to watch. It is
# not an authored/deployed character and has no automatic model replies.
from modules.models import BotConfig, BotProvider
bot_dir = Path(os.environ["PUBCAST_DATA_DIR"]) / "bots"
bot_dir.mkdir(parents=True, exist_ok=True)
config = BotConfig(bot_id="conductor-fixture", name="Conductor fixture",
                   rooms=["studio"], provider=BotProvider.OLLAMA,
                   model="construction-test", api_key_env="", auto_reply=False,
                   system_prompt="A local construction test fixture.")
(bot_dir / "conductor-fixture.json").write_text(config.model_dump_json())
'''


def test_legacy_thinking_context_status_reports_availability(tmp_path):
    run_isolated_host(_HOST_SETUP + r"""
import asyncio
import os

from starlette.testclient import TestClient

import main
from modules.auth import create_access_token

os.environ["PUBCAST_ENFORCE_AUTH"] = "1"
token = create_access_token({"sub": "thinking-context-test", "role": "mod"})
headers = {"Authorization": f"Bearer {token}"}

with TestClient(main.app) as client:
    active_status = "/api/internal/room-conductor/status"
    assert client.get(active_status).status_code == 401
    response = client.get(active_status, headers=headers)
    assert response.status_code == 200
    assert response.json()["internal_only"]

    legacy_status = "/thinking-context/status"
    response = client.get(legacy_status, headers=headers)
    assert response.status_code == 200
    assert response.json()["lifecycle_owner"] == "host"
    assert "recent_decisions" not in response.json()["jeremy"]
    conductor = main.app.state.room_conductor
    context = main.app.state.thinking_context
    assert context.conductor is conductor
    assert context.memory is main.universal_memory_system is conductor.memory
    async def active_watchers():
        return [t for t in asyncio.all_tasks() if t.get_name() == "jeremy:studio" and not t.done()]
    watchers = client.portal.call(active_watchers)
    assert watchers == [conductor._rooms["studio"].watcher_task]

    # A nested client borrows the existing host; it cannot stop its owner.
    with TestClient(main.app) as nested:
        assert nested.get(legacy_status).status_code == 200
        assert main.app.state.thinking_context is context
        assert not watchers[0].done()
    assert not watchers[0].done()

assert watchers[0].done()
assert not conductor._tasks

with TestClient(main.app) as client:
    response = client.get(legacy_status, headers=headers)
    assert response.status_code == 200
    assert "jeremy" in response.json()
    assert main.app.state.thinking_context is context
    assert context.conductor is main.app.state.room_conductor is conductor
    rearmed = client.portal.call(active_watchers)
    assert len(rearmed) == 1 and rearmed[0] is not watchers[0]
    assert sum(getattr(route, "path", "") == legacy_status for route in main.app.routes) == 1

assert rearmed[0].done()
assert not conductor._tasks
""", tmp_path)


def test_system_memory_is_wired_into_room_conductor_and_rearms_across_lifespans(tmp_path):
    run_isolated_host(_HOST_SETUP + 'from starlette.testclient import TestClient\nimport main\nwith TestClient(main.app):\n    conductor = main.app.state.room_conductor\n    system_memory = main.app.state.system_memory\n    assert conductor._system_memory is system_memory\n    assert system_memory._conn is not None\n\nassert system_memory._conn is None\n\n# The app singleton deliberately does not run the full boot twice. The\n# connection-owning SystemMemory must therefore re-arm independently.\nwith TestClient(main.app):\n    assert main.app.state.room_conductor is conductor\n    assert main.app.state.system_memory is system_memory\n    assert system_memory._conn is not None\n\nassert system_memory._conn is None', tmp_path)


def test_main_conductor_only_ingests_committed_authenticated_websocket_messages(tmp_path):
    run_isolated_host(_HOST_SETUP + r'''
import asyncio
import uuid
from starlette.testclient import TestClient
import main
from modules.auth import create_access_token

os.environ["PUBCAST_ENFORCE_AUTH"] = "1"
token = create_access_token({"sub": "ingress-person", "role": "owner"})
headers = {"Authorization": f"Bearer {token}"}

def receive_type(socket, wanted):
    for _ in range(20):
        message = socket.receive_json()
        if message.get("type") == wanted:
            return message
    raise AssertionError(f"No {wanted} frame received")

with TestClient(main.app) as client:
    conductor = main.app.state.room_conductor
    def counts():
        return conductor.get_scene_state("studio")["speaker_counts"]
    with client.websocket_connect("/ws/room/studio", headers=headers) as socket:
        keyed = {"type": "chat", "user_id": "spoofed-character", "user": "Spoofed",
                 "text": "The same exact words.", "client_message_id": str(uuid.uuid4())}
        socket.send_json(keyed)
        first = receive_type(socket, "chat_receipt")["payload"]
        assert not first["duplicate"]
        assert client.portal.call(counts) == {"ingress-person": 1}

        socket.send_json(keyed)
        repeat = receive_type(socket, "chat_receipt")["payload"]
        assert repeat["duplicate"] and repeat["message_id"] == first["message_id"]
        assert client.portal.call(counts) == {"ingress-person": 1}

        socket.send_json({"type": "chat", "text": ""})
        receive_type(socket, "error")
        assert client.portal.call(counts) == {"ingress-person": 1}

        socket.send_json({**keyed, "client_message_id": str(uuid.uuid4())})
        second = receive_type(socket, "chat_receipt")["payload"]
        assert not second["duplicate"] and second["message_id"] != first["message_id"]
        assert client.portal.call(counts) == {"ingress-person": 2}

    # An accidental second adapter delivery of the canonical committed event
    # also cannot schedule another character turn or count a second observation.
    payload = {"room": "studio", "user_id": "ingress-person", "text": keyed["text"],
               "message_id": second["message_id"]}
    client.portal.call(main.hub.on_chat_callback, payload)
    assert client.portal.call(counts) == {"ingress-person": 2}
    assert conductor.get_stats()["ingress"]["duplicate_deliveries"] == 1
    assert "spoofed-character" not in conductor.memory.character_ids()

assert not conductor._tasks and not conductor._rooms
''', tmp_path)
