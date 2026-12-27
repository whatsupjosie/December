"""A restarted host owns its data folder until Jeremy has finished shutting down."""
from tests.host_lifespan_helpers import run_isolated_host


def test_reentered_host_holds_data_lock_while_jeremy_shuts_down(tmp_path):
    run_isolated_host(r'''
from starlette.testclient import TestClient
from modules import data_folder_lock
import main

with TestClient(main.app):
    pass

observed = []
with TestClient(main.app):
    conductor = main.app.state.room_conductor
    original_shutdown = conductor.shutdown

    async def observe_shutdown():
        observed.append(data_folder_lock.held_here(main.DATA_DIR))
        await original_shutdown()

    conductor.shutdown = observe_shutdown

assert observed == [True], observed
assert not data_folder_lock.held_here(main.DATA_DIR)
''', tmp_path)
