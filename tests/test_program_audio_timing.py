from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from modules.auth import create_access_token
from modules.program_audio_routes import create_program_audio_router
from modules.program_audio_timing import wire_feed_timing


def headers(name='director', role='mod'):
    return {'Authorization':'Bearer '+create_access_token({'sub':name, 'role':role})}


path = '/api/program-audio/feed-timing'
snap = dict(revision=2, holdMs=0, feeds=[dict(id=1, label='Mic', delayMs=0, correctionMs=0,
    measurement=None, reference='local-mixer-input')])
change = dict(revision=2, mode='apply', ids=[1], values=[35.5])


def test_feed_timing_operator_boundary_and_receipt():
    app = FastAPI()
    app.include_router(create_program_audio_router())
    client = TestClient(app)
    a, b = headers(), headers('other')
    desk = path+'/'+str(uuid4())
    events = '/api/program-audio/events'
    assert client.get(path, headers={'X-Dev-Role':'owner'}).status_code == 401
    assert client.get(path, headers=headers('peer','guest')).status_code == 403
    assert client.post(desk, json=snap, headers=a).json() is None
    assert client.get(path, headers=a).json()==[]
    assert client.get(events, headers=a).json()['watchFeedTiming']
    assert not client.get(events, headers=b).json().get('watchFeedTiming')
    assert client.post(desk, json=snap, headers=a).status_code==200
    assert client.get(path, headers=b).json()==[]
    assert client.post(desk+'/apply', json=change, headers=b).status_code==404
    assert client.post(desk, json={**snap,'roomKey':'ignored'}, headers=a).status_code==422
    assert client.post(desk+'/apply', json={**change,'mode':'auto'}, headers=a).status_code==409
    assert client.post(desk+'/apply', json={**change,'values':[7000]}, headers=a).status_code==422
    assert client.post(desk+'/apply', json={**change,'ids':[5]}, headers=a).status_code==409
    key=client.post(desk+'/apply', json=change, headers=a).json()['key']
    assert client.post(desk+'/apply', json=change, headers=a).status_code==409
    assert client.post(desk, json=snap, headers=a).json()=={**change,'key':key}
    ack=dict(key=key,applied=True)
    assert client.post(desk,json={**snap,'receipt':ack,'revision':3},headers=a).json() is None
    listing=client.get(path, headers=a)
    assert listing.json()[0]['receipt']==ack and listing.headers['cache-control']=='no-store'
    assert client.post(desk+'/apply', json=change, headers=a).status_code==409
    client.post(desk,json={**snap,'feeds':[]},headers=a)
    assert client.get(path, headers=a).json()==[]


def test_expired_changes_and_stale_desks_do_not_reappear():
    app = FastAPI()
    t = [1.]
    wire_feed_timing(app, now=lambda:t[0])
    client=TestClient(app, headers=headers())
    desk='/feed-timing/'+str(uuid4())
    client.get('/feed-timing')
    client.post(desk,json=snap)
    assert client.post(desk+'/apply',json=change).status_code==200
    t[0]+=3.1
    assert client.get('/feed-timing').json()==[]
    assert client.post(desk,json=snap).json() is None
    assert client.post(desk+'/apply',json=change).status_code==200
    assert client.post(desk,json={**snap,'revision':4}).json() is None
    t[0]+=6.
    assert client.post(desk,json=snap).json() is None
    assert client.get('/feed-timing').json()==[]
