"""Real saved-turn writer, authenticated interview routes, and the existing scorecard."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from modules import pubpartner_routes
from modules.auth import create_access_token


@pytest.fixture
def context(tmp_path, monkeypatch):
    monkeypatch.setenv('PUBCAST_ENFORCE_AUTH', '1')
    spine = pubpartner_routes.configure_pubpartner_spine(data_dir=tmp_path)
    app = FastAPI()
    app.state.pubpartner_spine = spine
    app.include_router(pubpartner_routes.router)
    auth = lambda person: {'Authorization': 'Bearer ' + create_access_token({'sub': person, 'role': 'guest'})}
    with TestClient(app) as client:
        yield client, spine, auth('alice'), auth('bob')


def saved_reply(client, headers, *, room='phone', session='s1'):
    response = client.post('/api/pubpartner/turns/live', headers=headers, json={
        'message': 'Could you help with the camera?', 'session_id': session, 'room_id': room,
        'friend': 'alex', 'provider': {'provider': 'mock'},
    })
    assert response.status_code == 200, response.text
    return response.json()


def interview(client, headers, evidence, *, mode='system', partner='alex', finish=True):
    response = client.post('/api/pubpartner/calibration/interviews', headers=headers, json={'mode': mode, 'partner_id': partner})
    assert response.status_code == 200, response.text
    base = '/api/pubpartner/calibration/interviews/' + response.json()['id']
    q = client.post(base + '/events', headers=headers, json={'action':'main_question','text':'How did it come across?', 'evidence':evidence}).json()['questions'][0]['id']
    response = client.post(base + '/events', headers=headers, json={'action':'answer','question_id':q,'text':'Here is my later account.', 'evidence':evidence})
    assert response.status_code == 200, response.text
    if finish:
        assert client.post(base + '/finish', headers=headers, json={}).status_code == 200
    return base + '/perception-feedback', q


def evidence(turn, session='s1'):
    return {'session_id':session, 'turn_id':turn['turn_id'], 'source_id':turn['source']['id']}


def test_approved_system_interview_reaches_existing_scorecard_and_keeps_provenance(context):
    client, spine, owner, other = context
    turn = saved_reply(client, owner)
    pred = turn['eq_perception']['prediction_id']
    endpoint, q = interview(client, owner, evidence(turn))
    before = spine.eq_observation.summary(user_id='alice')['scorecards']['perception']
    assert before == {}
    preview = client.get(endpoint, headers=owner, params={'question_id':q})
    assert preview.status_code == 200, preview.text
    assert preview.json()['reply'] == turn['friend_response'][:600]
    assert preview.json()['answer'] == 'Here is my later account.'
    assert preview.json()['already_recorded'] is False
    assert 'expected_reads' not in preview.json()
    assert client.get(endpoint, headers=other, params={'question_id':q}).status_code == 404
    body = {'question_id':q, 'approved':True, 'observed_reads':['may_read_as_curt']}
    assert client.post(endpoint, headers=owner, json={**body,'approved':False}).status_code == 400
    assert client.post(endpoint, headers=other, json=body).status_code == 404
    assert client.post(endpoint, headers=owner, json={**body,'observed_reads':['invented']}).status_code == 400
    assert client.post(endpoint, headers=owner, json={**body,'prediction_id':'arbitrary'}).status_code == 400
    response = client.post(endpoint, headers=owner, json=body)
    assert response.status_code == 200, response.text
    assert response.json()['perception_scorecard'] != before
    rows = spine.eq_observation.store.read_stream('alice','perception')
    feedback = [row for row in rows if row.get('kind')=='feedback']
    assert len(feedback)==1 and feedback[0]['prediction_id']==pred
    assert feedback[0]['calibration']['question_id']==q
    assert feedback[0]['calibration']['turn_id']==turn['turn_id']
    assert feedback[0]['calibration']['source_id']==turn['source']['id']
    from modules.eq_observation import ObservationLayer
    assert ObservationLayer(spine.data_dir).summary(user_id='alice')['scorecards']['perception']==response.json()['perception_scorecard']
    assert client.post(endpoint, headers=owner, json=body).status_code==409
    assert client.get(endpoint, headers=owner, params={'question_id':q}).json()['already_recorded'] is True
    assert spine.eq_observation.summary(user_id='alice')['scorecards']['perception']==response.json()['perception_scorecard']


def test_system_interview_refuses_missing_wrong_partner_shared_and_formal_moments(context):
    client, spine, owner, other = context
    turn=saved_reply(client,owner)
    for ref, options, status in [
        ({}, {}, 400),
        ({**evidence(turn),'source_id':'not-this-source'}, {}, 404),
        (evidence(turn), {'partner':'not-alex'}, 404),
        (evidence(turn), {'mode':'user'}, 400),
        (evidence(turn), {'finish':False}, 400),
    ]:
        endpoint,q=interview(client,owner,ref,**options)
        response=client.post(endpoint,headers=owner,json={'question_id':q,'approved':True,'observed_reads':[]})
        assert response.status_code==status,response.text
    shared=saved_reply(client,owner,room='main_stage',session='s2')
    endpoint,q=interview(client,owner,evidence(shared,'s2'))
    assert client.post(endpoint,headers=owner,json={'question_id':q,'approved':True,'observed_reads':[]}).status_code==404
    assert spine.eq_observation.summary(user_id='alice')['scorecards']['perception']=={}


def test_standalone_host_mounts_actual_feedback_path(tmp_path, monkeypatch):
    import pubpartner_app
    monkeypatch.setattr(pubpartner_app, 'DATA_DIR', tmp_path)
    monkeypatch.setattr(pubpartner_app, 'TWOI_DIR', tmp_path / 'no-2i')
    monkeypatch.setenv('PUBCAST_ENFORCE_AUTH', '1')
    with TestClient(pubpartner_app.app) as client:
        password = 'standalone-synthetic-account-test-only'
        setup = client.post('/api/auth/setup', json={'username':'calibration-fixture', 'password':password,'confirm_password':password})
        assert setup.status_code == 201, setup.text
        owner = {'Authorization':'Bearer '+setup.json()['access_token']}
        turn = saved_reply(client, owner)
        assert client.get('/pubpartner').status_code == 200
        assert 'calibrationSystemFeedback' in client.get('/pubpartner').text
        assert 'approveSystemFeedback' in client.get('/static/pubpartner_calibration_ui.js').text
        endpoint, question = interview(client, owner, evidence(turn))
        assert client.get(endpoint, params={'question_id':question}).status_code == 401
        assert client.get(endpoint, params={'question_id':question}, headers=owner).status_code == 200
        response = client.post(endpoint, headers=owner, json={'question_id':question,'approved':True,'observed_reads':['may_read_as_curt']})
        assert response.status_code == 200, response.text
        card = client.get('/api/pubpartner/eq-observation/summary',headers=owner).json()['scorecards']['perception']
        assert card and card == response.json()['perception_scorecard']
