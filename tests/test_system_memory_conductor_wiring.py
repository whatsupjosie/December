from tests.host_lifespan_helpers import run_isolated_host


def test_legacy_thinking_context_status_reports_availability(tmp_path):
    run_isolated_host(r"""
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
    assert response.status_code == 503
    assert response.json()["detail"] == "ThinkingContext is not active on this host."

with TestClient(main.app) as client:
    response = client.get(legacy_status, headers=headers)
    assert response.status_code == 200
    assert "jeremy" in response.json()
""", tmp_path)


def test_system_memory_is_wired_into_room_conductor_and_rearms_across_lifespans(tmp_path):
    run_isolated_host('from starlette.testclient import TestClient\nimport main\nwith TestClient(main.app):\n    conductor = main.app.state.room_conductor\n    system_memory = main.app.state.system_memory\n    assert conductor._system_memory is system_memory\n    assert system_memory._conn is not None\n\nassert system_memory._conn is None\n\n# The app singleton deliberately does not run the full boot twice. The\n# connection-owning SystemMemory must therefore re-arm independently.\nwith TestClient(main.app):\n    assert main.app.state.room_conductor is conductor\n    assert main.app.state.system_memory is system_memory\n    assert system_memory._conn is not None\n\nassert system_memory._conn is None', tmp_path)
