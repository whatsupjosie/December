"""Closed-session messages through the actual roster and Jeremy case store."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from modules import jeeves
from modules.cricket_roster import CricketRoster, STANDING
from modules.positions import Positions
from modules.jeremy_cases import JeremyCases


@pytest.fixture
def team(tmp_path):
    pos = Positions(tmp_path/'positions.db', audit=lambda *args: None)
    roster = CricketRoster(tmp_path/'crickets')
    roster.is_open = lambda sid: any(s['id']==sid for s in pos.sessions())
    cases = JeremyCases(tmp_path/'cases.db')
    sid = pos.open_session('Private room', 'shoot', [], 'owner')['id']
    other = pos.open_session('Other', 'shoot', [], 'owner')['id']
    key = roster.issue('first', 'A', sid)['binding_id']
    roster.binding('first', key)
    roster.issue('second', 'B', sid)
    roster.issue('third', 'C', other)
    roster.issue('fourth', 'D')
    return cases, pos, roster, sid, key


def test_only_confirmed_closed_target(team):
    cases, pos, roster, sid, key = team
    for target in (sid, STANDING, 'S-absent'):
        assert not cases.retire_crickets(target, pos, roster)
        with pytest.raises(ValueError):
            jeeves.retire_crickets(dict(id='x', source='cricket_cleanup', status='open', ref=target), pos, roster)
    assert len(roster.issued()) == 4
    pos.close_session(sid, 'owner')
    with pytest.raises(ValueError):
        roster.issue('third', 'C', sid)
    with ThreadPoolExecutor(4) as pool:
        assert all(pool.map(lambda _: cases.retire_crickets(sid,pos,roster), range(4)))
    assert key not in roster._bindings
    assert {r['person'] for r in roster.issued()} == {'third','fourth'}
    summary = cases.find('cricket_cleanup',sid)['summary']
    assert 'retired 2' in summary and 'Private room' not in summary
    with roster._db() as db:
        assert db.execute('SELECT count(*) FROM issued WHERE retired IS NOT NULL').fetchone()[0] == 2


@pytest.mark.parametrize('failure', ['premature','wrong_case','wrong_session','after_effect','before_send'])
def test_receipt_is_not_proof_and_restart_recovers(team, failure, monkeypatch):
    cases, pos, roster, sid, key = team
    pos.close_session(sid, 'owner')
    real = jeeves.retire_crickets
    calls = []
    def send(case, positions, target):
        calls.append(case)
        assert set(case) == {'id','ref','status','source'}
        if failure == 'premature':
            return jeeves.Retirement(case['id'], sid, 2)
        result = real(case, positions, target)
        if failure == 'after_effect':
            raise OSError('receipt lost')
        return jeeves.Retirement('wrong' if failure == 'wrong_case' else case['id'],
                                 'wrong' if failure == 'wrong_session' else sid, 2)
    with monkeypatch.context() as m:
        m.setattr(jeeves, 'retire_crickets', send)
        if failure == 'after_effect':
            with pytest.raises(OSError):
                cases.retire_crickets(sid,pos,roster)
        elif failure != 'before_send':
            assert not cases.retire_crickets(sid,pos,roster)
        if failure != 'before_send':
            assert cases.find('cricket_cleanup',sid)['status'] == 'open'
    reopened = JeremyCases(cases.path)
    fresh = CricketRoster(roster.root)
    def count(*args):
        calls.append(args[0])
        return real(*args)
    monkeypatch.setattr(jeeves, 'retire_crickets', count)
    reopened.recover_crickets(pos, fresh)
    reopened.recover_crickets(pos, fresh)
    assert len(calls) == (2 if failure == 'premature' else 1)
    assert reopened.find('cricket_cleanup', sid)['status'] == 'closed'
    assert not fresh.has_live_issues(sid)
    assert len(fresh.issued()) == 2


def test_mounted_close_defers_failed_worker_and_recovers_without_a_reader(tmp_path):
    from tests.host_lifespan_helpers import run_isolated_host
    run_isolated_host(r'''
import os, time
from pathlib import Path
from starlette.testclient import TestClient
from modules import jeeves
from modules.auth import create_access_token
from modules.positions import Positions
from modules.cricket_roster import CricketRoster
import main

root = Path(os.environ['PUBCAST_DATA_DIR'])
pos = Positions(root/'positions.db', audit=lambda *args: None)
old = pos.open_session('Old', 'shoot', [], 'owner')['id']
CricketRoster(root/'crickets').issue('earlier', 'Earlier', old)
pos.close_session(old, 'owner')
with TestClient(main.app) as client:
    assert not main.cricket_roster.has_live_issues(old)
    assert main.jeremy_cases.find('cricket_cleanup',old)['status']=='closed'
    sid = main.positions.open_session('New', 'shoot', [], 'owner')['id']
    main.cricket_roster.issue('fixture', 'Fixture', sid)
    headers = {'Authorization':'Bearer '+create_access_token({'sub':'owner','role':'owner'})}
    path = '/api/positions/sessions/'+sid+'/close'
    guest = {'Authorization':'Bearer '+create_access_token({'sub':'visitor','role':'guest'})}
    assert client.post(path, headers=guest).status_code==403
    assert main.cricket_roster.has_live_issues(sid)
    original = jeeves.retire_crickets
    def unavailable(*args):
        raise OSError('worker unavailable')
    jeeves.retire_crickets = unavailable
    try:
        response = client.post(path, headers=headers)
        assert response.status_code==200, response.text
        assert response.json()['cricket_cleanup']=='pending'
        case = main.jeremy_cases.find('cricket_cleanup',sid)
        assert case['status']=='open' and main.cricket_roster.has_live_issues(sid)
    finally:
        jeeves.retire_crickets = original
    deadline = time.monotonic()+13
    while time.monotonic()<deadline:
        done = main.jeremy_cases.find('cricket_cleanup',sid)
        if done['status']=='closed':
            break
        time.sleep(.1)
    assert done['id']==case['id'] and done['status']=='closed'
    assert not main.cricket_roster.has_live_issues(sid)
''',tmp_path)
