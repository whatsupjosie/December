"""Administrative participant operations do not grant private-context reads."""
import pytest

from tests.host_lifespan_helpers import run_isolated_host


def test_privileged_registration_does_not_return_target_diary(tmp_path):
    run_isolated_host(r'''
import json
import os
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
from starlette.testclient import TestClient
from modules.auth import create_access_token
import main

def headers(user, role):
    return {'Authorization': 'Bearer ' + create_access_token({'sub': user, 'role': role}),
            'X-Client-Id': user}

literal = 'Private diary witness: the silver heron belongs only to Alice.'
with TestClient(main.app) as client:
    alex = main.alex_bridge.alex_for('alice')
    alex.memory.store(literal, {'valence': 0.1, 'intensity': 0.9})
    assert any(m.content == literal for m in alex.memory.recall(days_back=30, limit=8))
    body = {'user_id': 'alice', 'session_id': 'private-register', 'project_id': 'alpha'}
    own = client.post('/api/session/register', headers=headers('alice', 'viewer'), json=body)
    assert own.status_code == 200 and own.json()['ok'] is True, own.text
    assert literal in own.json()['session_resurrection']['whisper'], own.text
    assert own.json()['alex_bridge']['user_id'] == 'alice'
    assert own.json()['alex_bridge']['remembered_memory_count'] >= 1
    other = client.post('/api/session/register', headers=headers('moderator', 'mod'), json=body)
    assert other.status_code == 200 and other.json()['ok'] is True, other.text
    assert other.json()['participant']['user_id'] == 'alice'
    print(json.dumps({'self_has_literal': literal in own.text,
                      'other_has_literal': literal in other.text,
                      'other_alex_bridge': other.json().get('alex_bridge'),
                      'other_status': other.status_code}))
    assert literal not in other.text, other.text
    assert other.json().get('alex_bridge') is None, other.text
    assert not other.json().get('jeremy_whisper'), other.text
    assert other.json().get('session_resurrection') is None, other.text
''', tmp_path)


_OPERATION_MATRIX = r'''
import asyncio
import json
import os
from unittest.mock import patch
os.environ['PUBCAST_ENFORCE_AUTH'] = '0' if MODE == 'anonymous' else '1'
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules import session_runtime, userdb
import main

def headers(user, role):
    return {'Authorization': 'Bearer ' + create_access_token({'sub': user, 'role': role}),
            'X-Client-Id': user}

def assert_hidden(response):
    assert response.status_code == 200 and response.json()['ok'] is True, response.text
    assert target_literal not in response.text, response.text
    assert response.json().get('alex_bridge') is None, response.text
    assert not response.json().get('jeremy_whisper'), response.text
    assert response.json().get('session_resurrection') is None, response.text

session = 'private-operations'
target = 'private-alice'
target_literal = 'Private Alice diary: keep the violet observatory plan in this account.'
actor_literal = 'Private actor diary: my copper kite is my own continuity.'
target_headers = headers(target, 'viewer')
with TestClient(main.app) as client:
    alex = main.alex_bridge.alex_for(target)
    alex.memory.store(target_literal, {'valence': 0.1, 'intensity': 0.9})
    target_body = {'user_id': target, 'session_id': session, 'project_id': 'alpha'}
    target_self = client.post('/api/session/register', headers=target_headers, json=target_body)
    assert target_self.status_code == 200 and target_literal in target_self.text, target_self.text
    assert target_self.json()['alex_bridge']['resumed_from_memory'] is True
    assert target_self.json()['alex_bridge']['remembered_memory_count'] >= 1

    if MODE == 'privileged':
        actor = 'account-' + ACTOR_ROLE
        assert asyncio.run(userdb.create_user(actor, 'synthetic-test-passphrase', role=ACTOR_ROLE))
        actor_headers = headers(actor, ACTOR_ROLE)
        own_alex = main.alex_bridge.alex_for(actor)
        own_alex.memory.store(actor_literal, {'valence': 0.2, 'intensity': 0.9})
        own_body = {'user_id': actor, 'session_id': session, 'project_id': 'alpha'}
        for route in ('/api/session/register', '/api/dressing-room/resolve'):
            own = client.post(route, headers=actor_headers, json=own_body)
            assert own.status_code == 200 and own.json()['ok'] is True, own.text
            assert actor_literal in own.json()['session_resurrection']['whisper'], own.text
            assert own.json()['alex_bridge']['user_id'] == actor
            assert target_literal not in own.text
        own_role = client.post('/api/session/' + session + '/role', headers=actor_headers,
            json={'acting_user_id': actor, 'target_user_id': actor, 'session_role': ['producer']})
        assert own_role.status_code == 200 and own_role.json()['ok'] is True, own_role.text
        assert own_role.json()['alex_bridge']['user_id'] == actor
        assert own_role.json()['alex_bridge']['remembered_memory_count'] >= 1
        assert own_role.json()['jeremy_whisper']
        own_signal = client.post('/api/alex-jeremy/signal', headers=actor_headers, json={
            'user_id': actor, 'session_id': session, 'room_state': 'stable',
            'urgency': 'high', 'reason': 'Synthetic own operation witness'})
        assert own_signal.status_code == 200 and own_signal.json()['ok'] is True, own_signal.text
        assert own_signal.json()['alex_bridge']['user_id'] == actor
        assert own_signal.json()['jeremy_whisper']
    else:
        actor = target if SPOOF_HEADER else 'anon'
        actor_headers = {'X-Client-Id': target} if SPOOF_HEADER else {}

    # Wrappers observe the real readers; they neither replace their return
    # values nor bypass authentication, storage, or the application lifespan.
    with patch.object(main.alex_bridge, 'alex_for', wraps=main.alex_bridge.alex_for) as alex_reader, \
         patch.object(main.alex_bridge, 'current_packet', wraps=main.alex_bridge.current_packet) as packet_reader, \
         patch.object(main.alex_bridge, 'jeremy_whisper', wraps=main.alex_bridge.jeremy_whisper) as whisper_reader:
        for route in ('/api/session/register', '/api/dressing-room/resolve'):
            response = client.post(route, headers=actor_headers, json=target_body)
            assert_hidden(response)
        role = client.post('/api/session/' + session + '/role', headers=actor_headers, json={
            'acting_user_id': actor, 'target_user_id': target, 'session_role': ['director']})
        assert_hidden(role)
        assert role.json()['participant']['session_role'] == ['director']
        alex_reader.assert_not_called()
        signal = client.post('/api/alex-jeremy/signal', headers=actor_headers, json={
            'user_id': target, 'session_id': session, 'room_state': 'stable',
            'urgency': 'high', 'reason': 'Synthetic authorized operation witness'})
        assert_hidden(signal)
        # The authorized signal still reaches its real owner once, but the
        # response must not invoke additional private packet/whisper getters.
        assert alex_reader.call_count == 1
        packet_reader.assert_not_called()
        whisper_reader.assert_not_called()

    stored = session_runtime.load_session(main.DATA_DIR, session)
    assert stored['participants'][target]['session_role'] == ['director']
    saved_packet = main.alex_bridge.current_packet(user_id=target, session_id=session)
    assert saved_packet['room_context']['reason'] == 'Synthetic authorized operation witness'
    # Neither the response boundary nor administrative success deletes the
    # target's diary or removes the target's own ability to retrieve context.
    assert any(m.content == target_literal for m in alex.memory.recall(days_back=30, limit=20))
    own_after = client.post('/api/session/register', headers=target_headers, json=target_body)
    assert own_after.status_code == 200 and target_literal in own_after.text, own_after.text
'''


@pytest.mark.parametrize("role", ["mod", "owner"])
def test_privileged_operations_preserve_self_context_and_withhold_other_context(tmp_path, role):
    run_isolated_host("MODE = 'privileged'\nACTOR_ROLE = " + repr(role) + "\n" + _OPERATION_MATRIX, tmp_path)


@pytest.mark.parametrize("spoof_header", [False, True])
def test_auth_off_anonymous_operations_do_not_grant_private_reads(tmp_path, spoof_header):
    run_isolated_host("MODE = 'anonymous'\nSPOOF_HEADER = " + repr(spoof_header) + "\n" + _OPERATION_MATRIX, tmp_path)


def test_ordinary_other_user_and_missing_identity_denials_remain(tmp_path):
    run_isolated_host(r'''
import os
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules import session_runtime
import main

def headers(user):
    return {'Authorization': 'Bearer ' + create_access_token({'sub': user, 'role': 'viewer'}),
            'X-Client-Id': user}

session = 'ordinary-denials'
with TestClient(main.app) as client:
    alice = headers('alice')
    register = client.post('/api/session/register', headers=alice,
        json={'user_id': 'alice', 'session_id': session, 'project_id': 'alpha'})
    assert register.status_code == 200
    cases = [
        ('/api/session/register', {'user_id': 'alice', 'session_id': session}),
        ('/api/dressing-room/resolve', {'user_id': 'alice', 'session_id': session}),
        ('/api/session/' + session + '/role', {'target_user_id': 'alice', 'session_role': ['director']}),
        ('/api/alex-jeremy/signal', {'user_id': 'alice', 'session_id': session, 'reason': 'Forbidden viewer operation'}),
    ]
    for route, body in cases:
        denied = client.post(route, headers=headers('bob'), json=body)
        assert denied.status_code == 403, (route, denied.status_code, denied.text)
        missing = client.post(route, json=body)
        assert missing.status_code == 401, (route, missing.status_code, missing.text)
    assert session_runtime.load_session(main.DATA_DIR, session)['participants']['alice']['session_role'] == []
''', tmp_path)
