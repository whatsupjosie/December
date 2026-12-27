"""Session entry must not turn a private handoff into a shared opening whisper."""
import asyncio
from types import SimpleNamespace

import pytest

from modules import memory_engine
from modules.session_resurrector import SessionResurrector


def test_real_event_recall_filters_private_and_other_project_rows_before_its_limit(tmp_path):
    memory_engine.record_event(tmp_path, user_id="alice", project_id="alpha", session_id="old", room_id="studio",
        event_type="cue", summary="ALPHA_PUBLIC_CUE", payload={})
    for n in range(8):
        memory_engine.record_event(tmp_path, user_id="alice", project_id="beta", session_id="old", room_id="studio",
            event_type="cue", summary=f"BETA_UNRELATED_CUE_{n}", payload={})
        memory_engine.record_event(tmp_path, user_id="alice", project_id="alpha", session_id="old", room_id="studio",
            event_type="context.emotional", summary=f"PRIVATE_RESTORE_SENTINEL_{n}", payload={"source": "personal_ai"})
    resurrector = SessionResurrector(alex=None, bridge=SimpleNamespace(), memory_engine=memory_engine, data_dir=tmp_path)
    result = asyncio.run(resurrector.resurrect("alice", "new", project_id="alpha", room_id="studio"))
    assert "ALPHA_PUBLIC_CUE" in result.whisper
    assert "PRIVATE_RESTORE_SENTINEL" not in result.whisper and "BETA_UNRELATED_CUE" not in result.whisper
    assert len(memory_engine.recent_for_user(tmp_path, user_id="alice", limit=30)) == 17


@pytest.mark.parametrize("shape", ["user_argument", "data_directory_argument"])
def test_legacy_event_adapters_cannot_bypass_private_or_explicit_project_filters(tmp_path, shape):
    rows = [
        {"summary": "PRIVATE_FEATURE", "feature_id": "personal_ai", "project_id": "alpha"},
        {"summary": "PRIVATE_PAYLOAD", "payload": {"source": "personal_ai"}, "project_id": "alpha"},
        {"summary": "PRIVATE_JSON_PAYLOAD", "payload_json": '{"source":"personal_ai"}', "project_id": "alpha"},
        {"summary": "BETA_UNRELATED_CUE", "project_id": "beta"},
        {"summary": "ALPHA_PUBLIC_CUE", "project_id": "alpha"},
    ]
    if shape == "user_argument":
        def reader(user_id, *, limit):
            assert user_id == "alice"
            return rows
    else:
        def reader(data_dir, *, user_id, limit):
            assert data_dir == tmp_path and user_id == "alice"
            return rows
    resurrector = SessionResurrector(alex=None, bridge=SimpleNamespace(),
                                    memory_engine=SimpleNamespace(recent_for_user=reader), data_dir=tmp_path)
    result = asyncio.run(resurrector.resurrect("alice", "new", project_id="alpha", room_id="studio"))
    assert "ALPHA_PUBLIC_CUE" in result.whisper
    assert "PRIVATE_" not in result.whisper and "BETA_UNRELATED_CUE" not in result.whisper
    assert len(rows) == 5


def test_mounted_self_session_restores_project_context_without_importing_private_handoffs(tmp_path):
    from tests.host_lifespan_helpers import run_isolated_host

    run_isolated_host(r'''
import os
from pathlib import Path
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules import memory_engine
import main

root = Path(os.environ['PUBCAST_DATA_DIR'])
def headers(user, role='viewer'):
    return {'Authorization': 'Bearer ' + create_access_token({'sub': user, 'role': role})}
literal = 'PRIVATE_RESTORE_SENTINEL belongs only to Alice personal handoff.'
with TestClient(main.app) as client:
    saved = client.post('/api/personal-memory/write', headers=headers('alice'), json={
        'content': literal, 'memory_type': 'emotion', 'importance': .9, 'project_id': 'alpha',
        'room_id': 'studio', 'session_id': 'old'})
    assert saved.status_code == 200 and saved.json()['accepted'], saved.text
    memory_engine.record_event(root, user_id='alice', project_id='alpha', session_id='old', room_id='studio',
        event_type='cue', summary='ALPHA_PUBLIC_CUE', payload={})
    memory_engine.record_event(root, user_id='alice', project_id='beta', session_id='old', room_id='studio',
        event_type='cue', summary='BETA_UNRELATED_CUE', payload={})
    for endpoint in ('/api/session/register', '/api/dressing-room/resolve'):
        response = client.post(endpoint, headers=headers('alice'), json={
            'user_id': 'alice', 'display_name': 'Alice', 'session_id': 'new-session', 'project_id': 'alpha'})
        assert response.status_code == 200, response.text
        assert response.json()['session_resurrection'] is not None, response.text
        assert 'ALPHA_PUBLIC_CUE' in response.text, response.text
        assert 'PRIVATE_RESTORE_SENTINEL' not in response.text, response.text
        assert 'BETA_UNRELATED_CUE' not in response.text, response.text
    own = client.get('/api/personal-memory/query', headers=headers('alice'),
        params={'query': 'PRIVATE_RESTORE_SENTINEL', 'project_id': 'alpha'})
    assert own.status_code == 200 and [m['content'] for m in own.json()['memories']] == [literal], own.text
''', tmp_path)
