"""Audio contribution authorization, capabilities, frame bounds and leases."""
import struct
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from modules.participant_audio import create_participant_audio_router
from modules.route_security import current_identity
from modules.auth import create_access_token


def fixture():
    actor = {'user_id':'director','role':'owner','authenticated':True}
    now = [100.0]
    app = FastAPI();app.dependency_overrides[current_identity] = lambda:dict(actor)
    app.include_router(create_participant_audio_router(clock=lambda:now[0]))
    return TestClient(app),actor,now


def endpoint(r):
    return f'/api/participant-audio/rooms/{r["room"]}/peers/{r["peer"]}'


def ws_headers(actor='director',origin='http://testserver'):
    return {'Authorization':'Bearer '+create_access_token({'sub':actor,'role':'owner'}),'Origin':origin}


def test_auth_consent_capabilities_capacity_and_lease():
    client,actor,now=fixture()
    actor['authenticated']=False
    assert client.post('/api/participant-audio/rooms').status_code==401
    actor.update(authenticated=True,role='guest')
    assert client.post('/api/participant-audio/rooms').status_code==403
    actor['role']='owner';host=client.post('/api/participant-audio/rooms').json()
    path=f'/api/participant-audio/rooms/{host["room"]}/peers'
    assert client.post(path,json={'consent':False}).status_code==400
    assert client.post(path,json={'consent':True}).status_code==409
    with client.websocket_connect(endpoint(host)+'/media',headers=ws_headers()) as h:
        h.send_json({'key':host['key'],'sample_rate':48000});assert h.receive_json()=={'ok':True}
        for _ in range(8):assert client.post(path,json={'consent':True}).status_code==201
        assert client.post(path,json={'consent':True}).status_code==429
        assert client.delete(endpoint(host),headers={'X-Audio-Key':'wrong'}).status_code==404
        actor['user_id']='intruder'
        assert client.delete(endpoint(host),headers={'X-Audio-Key':host['key']}).status_code==404
        now[0]+=21
        assert client.post(path,json={'consent':True}).status_code==404


def test_real_socket_relay_identity_order_and_disconnect():
    client,actor,_=fixture();host=client.post('/api/participant-audio/rooms').json()
    with client.websocket_connect(endpoint(host)+'/media',headers=ws_headers()) as h:
        h.send_json({'key':host['key'],'sample_rate':48000});assert h.receive_json()=={'ok':True}
        actor['user_id']='performer'
        guest=client.post(f'/api/participant-audio/rooms/{host["room"]}/peers',json={'consent':True}).json()
        with client.websocket_connect(endpoint(guest)+'/media',headers=ws_headers('performer')) as g:
            g.send_json({'key':guest['key'],'sample_rate':48000});assert g.receive_json()=={'ok':True}
            source=h.receive_json();assert source['actor']=='performer' and source['peer']==guest['peer']
            packet=struct.pack('<Ihhh',0,100,200,-100)
            g.send_bytes(packet);assert h.receive_bytes()==bytes.fromhex(guest['peer'])+packet
            g.send_bytes(struct.pack('<Ih',4,0))
            assert h.receive_json()=={'type':'left','peer':guest['peer']}
            with pytest.raises(WebSocketDisconnect):g.receive_json()


@pytest.mark.parametrize('case',['origin','key','identity','oversize','host_publish'])
def test_socket_rejects_boundary_violations(case):
    client,actor,_=fixture();host=client.post('/api/participant-audio/rooms').json()
    headers=ws_headers('intruder' if case=='identity' else 'director','https://evil.invalid' if case=='origin' else 'http://testserver')
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(endpoint(host)+'/media',headers=headers) as ws:
            ws.send_json({'key':'wrong' if case=='key' else host['key'],'sample_rate':48000})
            if case in ('host_publish','oversize'):
                assert ws.receive_json()=={'ok':True};ws.send_bytes(b'\0'* (20000 if case=='oversize' else 6))
            ws.receive_json()


def start_step(client, peer, step='wait', ticket=''):
    return client.post(endpoint(peer)+'/startup', headers={'X-Audio-Key': peer['key']},
                       json={'step': step, 'ticket': ticket})


def test_one_queue_survives_delayed_permission_blocks_socket_bypass_and_spaces_local():
    client, _, now = fixture()
    host = client.post('/api/participant-audio/rooms').json()
    join = endpoint(host).rsplit('/', 1)[0]
    with client.websocket_connect(endpoint(host)+'/media', headers=ws_headers()) as desk:
        desk.send_json({'key': host['key'], 'sample_rate': 48000})
        assert desk.receive_json()['ok']
        first = client.post(join, json={'consent': True}).json()
        ticket = start_step(client, host, 'local').json()['ticket']
        last = client.post(join, json={'consent': True}).json()
        assert start_step(client, last, 'status').status_code == 403
        assert start_step(client, {**first, 'key': 'wrong'}).status_code == 404
        assert start_step(client, host, 'status').json()['pending'] == 3
        assert start_step(client, last).json() == {'granted': False}
        assert start_step(client, first).json() == {'granted': True}
        now[0] += 9
        assert not start_step(client, host, ticket=ticket).json()['granted']
        with client.websocket_connect(endpoint(last)+'/media', headers=ws_headers()) as rejected:
            rejected.send_json({'key': last['key'], 'sample_rate': 48000})
            with pytest.raises(WebSocketDisconnect):
                rejected.receive_json()
        with client.websocket_connect(endpoint(first)+'/media', headers=ws_headers()) as mic:
            mic.send_json({'key': first['key'], 'sample_rate': 48000})
            assert mic.receive_json()['ok']
            assert desk.receive_json()['peer'] == first['peer']
            now[0] = 109.999
            assert not start_step(client, host, ticket=ticket).json()['granted']
            now[0] = 110
            assert start_step(client, host, ticket=ticket).json()['granted']
            assert start_step(client, host, 'release', 'wrong').status_code == 409
            assert not start_step(client, last).json()['granted']
            assert start_step(client, host, 'release', ticket).json()['ok']
            assert not start_step(client, last).json()['granted']
            now[0] += 1
            assert start_step(client, last).json()['granted']
            assert start_step(client, host, 'status').json()['pending'] == 1


def test_abandoned_or_cancelled_turn_expires_without_blocking_later_guests():
    client, _, now = fixture()
    host = client.post('/api/participant-audio/rooms').json()
    join = endpoint(host).rsplit('/', 1)[0]
    with client.websocket_connect(endpoint(host)+'/media', headers=ws_headers()) as desk:
        desk.send_json({'key': host['key'], 'sample_rate': 48000})
        assert desk.receive_json()['ok']
        first, second, third = [client.post(join, json={'consent': True}).json() for _ in range(3)]
        assert start_step(client, first).json()['granted']
        for _ in range(2):
            now[0] += 10
            start_step(client, host, 'status')
            assert not start_step(client, second).json()['granted']
            assert not start_step(client, third).json()['granted']
        assert start_step(client, first).status_code == 404
        now[0] += 1
        assert start_step(client, second).json()['granted']
        assert client.delete(endpoint(second), headers={'X-Audio-Key': second['key']}).json()['ok']
        assert not start_step(client, third).json()['granted']
        now[0] += 1
        assert start_step(client, third).json()['granted']
        assert start_step(client, host, 'status').json() == {
            'guests': [third['peer']], 'pending': 1, 'departures': 2}
