"""Verify a real role change against the mounted desk and chat handshake."""
from tests.host_lifespan_helpers import run_isolated_host


def test_changed_account_cannot_reuse_old_owner_session(tmp_path):
    run_isolated_host(r'''
import os, secrets
from pathlib import Path
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from modules import userdb
import main

with TestClient(main.app) as client:
    assert Path(userdb._DB_PATH).resolve().is_relative_to(Path(os.environ['PUBCAST_DATA_DIR']).resolve())
    pw = secrets.token_urlsafe(20)
    result = client.post('/api/auth/setup', json=dict(username='role-check', password=pw, confirm_password=pw))
    assert result.status_code == 201
    headers = {'Authorization': 'Bearer ' + result.json()['access_token']}
    route = '/api/cricket/jeremy/'
    data = dict(project='fixture', lane='passive')
    assert client.post(route+'curiosity', headers=headers, json=data).status_code == 200
    assert 'fixture' in client.get(route+'curiosity', headers=headers).text
    assert userdb._sync_update_user_role('role-check', 'guest') == 'owner'
    for path in (route+'curiosity', route+'findings', '/api/jeremy/protocols', '/api/cricket'):
        assert client.get(path, headers=headers).status_code == 403, path
    assert client.post(route+'curiosity', headers=headers, json=data).status_code == 403
    assert client.post(route+'blueprints', headers=headers, json={}).status_code == 403
    try:
        with client.websocket_connect('/ws/chat/hostline', headers=headers):
            raise AssertionError('stale owner could reconnect')
    except WebSocketDisconnect as exc:
        assert exc.code == 1008
''', tmp_path)
