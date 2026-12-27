"""Mounted Cricket router with real SQLite owners, controlled identity boundary."""
import asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from modules.cricket_line import CricketLine, LineHost, Viewer, create_cricket_router, current_identity, recover_intake_results
from modules.jeremy_cases import JeremyCases
from modules.jeremy_queue import JeremyIntake
import pytest

@pytest.fixture
def setup(tmp_path):
    cases = JeremyCases(tmp_path / 'cases.db')
    intake = JeremyIntake(tmp_path / 'intake.db')
    async def noop(*args):
        return None
    host = LineHost(viewer=lambda i: Viewer(i['user_id'], is_owner=i['role']=='owner'), may_send=lambda *a: None,
                    barred=lambda u: False, name_of=noop, people=noop, senior=noop, in_charge=lambda r: {},
                    on_change=noop, cases=cases)
    app = FastAPI()
    app.include_router(create_cricket_router(CricketLine(tmp_path/'line.db'), host, intake=intake))
    identity = {'authenticated': True, 'user_id': 'owner', 'role': 'owner'}
    app.dependency_overrides[current_identity] = lambda: identity
    item = intake.raise_item('e_pete', 'test fault', 'critical', 'test observation')
    return TestClient(app), intake, cases, '/api/cricket/jeremy/'+item['id'], identity

@pytest.mark.parametrize('result', ['green','red','partial'])
def test_pending_settlement(setup, result):
    client, intake, cases, path, identity = setup
    first = client.post(path+'/tried', json={'course':'Inspect state','result':'unknown'})
    assert first.status_code == 200, first.text
    assert first.json()['kept_open']
    assert client.post(path+'/tried', json={'course':'Another attempt','result':'green'}).status_code == 409
    identity['role'] = 'guest'
    assert client.post(path+'/settle', json={'try':1,'result':result}).status_code == 403
    identity['role'] = 'owner'
    assert client.post(path+'/settle', json={'try':2,'result':result}).status_code == 404
    assert client.post(path+'/settle', json={'try':True,'result':result}).status_code == 400
    resolved = client.post(path+'/settle', json={'try':1,'result':result})
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()['kept_open'] == (result != 'green')
    assert resolved.json()['tried']['was'] == ['unknown']
    assert client.post(path+'/settle', json={'try':1,'result':result}).status_code == 200
    other = 'red' if result == 'green' else 'green'
    assert client.post(path+'/settle', json={'try':1,'result':other}).status_code == 409
    case = cases.find('intake', path.rsplit('/',1)[1])
    assert len(case['tries']) == 1
    assert case['tries'][0]['result'] == result
    if result != 'green':
        assert client.post(path+'/tried', json={'course':'Next method','result':'green'}).status_code == 200

def test_pending_survives_reopening_store(setup):
    client, intake, cases, path, identity = setup
    assert client.post(path+'/tried', json={'course':'Inspect','result':'unknown'}).status_code == 200
    reopened = JeremyCases(cases.path)
    case = reopened.find('intake', path.rsplit('/',1)[1])
    assert case['tries'][0]['result'] == 'unknown'
    assert case['status'] == 'open'

@pytest.mark.parametrize('via', ['retry', 'list'])
def test_recover_green_after_intake_write_failure(setup, monkeypatch, via):
    client, intake, cases, path, identity = setup
    original = intake.done
    def fail(*args):
        raise OSError('injected intake write failure')
    monkeypatch.setattr(intake, 'done', fail)
    with pytest.raises(OSError):
        client.post(path+'/tried', json={'course':'Repair','result':'green'})
    item_id = path.rsplit('/',1)[1]
    assert intake.get(item_id)['status'] == 'waiting'
    assert cases.find('intake', item_id)['status'] == 'closed'
    monkeypatch.setattr(intake, 'done', original)
    if via == 'list':
        assert client.get('/api/cricket/jeremy').status_code == 200
        assert intake.get(item_id)['status'] == 'waiting'
        asyncio.run(recover_intake_results(cases, intake, None))
    else:
        assert client.post(path+'/tried', json={'course':'Repair','result':'green'}).status_code == 200
    assert intake.get(item_id)['status'] == 'done'
    assert len(cases.find('intake', item_id)['tries']) == 1
    assert client.post(path+'/tried', json={'course':'Different','result':'green'}).status_code == 409

def test_closed_case_rejects_new_attempt(setup):
    from modules.jeremy_cases import NotYet
    _, _, cases, path, _ = setup
    case = cases.open_case('intake', path.rsplit('/',1)[1], 'fault')
    cases.record_try(case['id'], 'Repair', 'green')
    with pytest.raises(NotYet):
        cases.record_try(case['id'], 'Another', 'green')

@pytest.mark.parametrize("action", ["unregistered-action", "  unregistered-action  "])
def test_green_retry_canonical_action(setup, action):
    client, intake, cases, path, identity = setup
    body = {"course":"Repair", "result":"green", "action":action}
    assert client.post(path+"/tried", json=body).status_code == 200
    assert client.post(path+"/tried", json=body).status_code == 200
    assert len(cases.find("intake", path.rsplit("/",1)[1])["tries"]) == 1
