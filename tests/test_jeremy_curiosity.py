import time

import pytest

from modules.jeremy_cases import JeremyCases
from modules import jeremy_curiosity as cur
from tests.test_jeremy_supporting_browser import launch, sign_in, host


def test_due_restart_priority_and_no_false_verification(tmp_path, monkeypatch):
    now = [1000]
    path = tmp_path / 'cases.db'
    cases = JeremyCases(path, lambda: now[0])
    first = cases.open_case('intake', 'first', 'Sound missing')['id']
    cases.close(first)
    monkeypatch.setattr(cur, 'spare', lambda _: True)
    context = {'systems': []}
    now[0] += 299
    assert not cur.review(cases, context, 1)
    now[0] += 1
    cases = JeremyCases(path, lambda: now[0])
    second = cases.open_case('intake', 'second', 'Sound missing')['id']
    assert cur.review(cases, context, 1)
    active, passive = cur.entries(cases)
    assert passive['id'] == first and passive['due'] == now[0] + 259200
    assert second in passive['note'] and 'unverified' in passive['note']
    assert not cur.schedule(cases, first, passive['version'] - 1, 'active')
    assert not cur.review(cases, context, 2)
    now[0] += 259200
    assert cur.review(cases, context, 1)
    assert cur.entries(cases)[0]['checked'] == now[0]
    assert cur.review(cases, context, 10)
    assert cur.entries(cases)[1]['checked'] == now[0]
    assert not cur.review(cases, context, 10)
    assert cases.find('intake', 'first')['status'] == 'closed'
    assert not cases.find('intake', 'second')['tries']


def test_busy_and_unknown(monkeypatch):
    import psutil
    from types import SimpleNamespace
    context = {'systems': [{'system': 'recording', 'facts': {'active_session_count': 1}}]}
    assert not cur.spare(context)
    assert not cur.spare({'systems': []})
    context['systems'][0]['facts']['active_session_count'] = 0
    monkeypatch.setattr(psutil, 'cpu_percent', lambda interval: 80)
    monkeypatch.setattr(psutil, 'virtual_memory', lambda: SimpleNamespace(percent=30))
    assert not cur.spare(context)
    monkeypatch.setattr(psutil, 'cpu_percent', lambda interval: 10)
    assert cur.spare(context)
    monkeypatch.setattr(psutil, 'virtual_memory', lambda: SimpleNamespace(percent=88))
    assert not cur.spare(context)


def test_real_idle_tick_and_owner_moves(host):
    sync_api = pytest.importorskip('playwright.sync_api')
    base, _, data = host
    cases = JeremyCases(data / 'system' / 'system_memory.db', lambda: time.time()-600)
    case = cases.open_case('intake', 'idle-test', 'Idle studio follow-up')
    with sync_api.sync_playwright() as p:
        browser = launch(p)
        try:
            context = browser.new_context()
            sign_in(context, 'curiosity-owner', 'owner')
            page = context.new_page()
            page.goto(base + '/host-line')
            page.locator('#jeremyBtn').click(timeout=20000)
            page.locator('#jeremyCuriosity > summary').click()
            card = page.locator('#jeremyCuriosity .cr-card').filter(has_text=case['situation'])
            sync_api.expect(card).to_contain_text('Active')
            deadline = time.monotonic() + 68
            while time.monotonic() < deadline:
                if any(e['id'] == case['id'] and e['checked'] for e in cur.entries(cases)):
                    break
                time.sleep(1)
            page.locator('#jeremyCuriosity').get_by_text('Refresh', exact=True).click()
            sync_api.expect(card).to_contain_text('Output unverified')
            card.get_by_role('button', name='Move to passive').click()
            sync_api.expect(card).to_contain_text('Passive')
            card.get_by_role('button', name='Move to active').click()
            sync_api.expect(card).to_contain_text('Active')
            page.get_by_label('Shelved project', exact=True).fill('Animation follow-up')
            page.get_by_role('button', name='Add to passive').click()
            project = page.locator('#jeremyCuriosity .cr-card').filter(has_text='Animation follow-up')
            sync_api.expect(project).to_contain_text('Passive')
        finally:
            browser.close()


def test_private_project_reminder_and_permissions(host):
    from tests.test_two_player_world import api
    base, _, data = host
    path = '/api/cricket/jeremy/curiosity'
    payload = {'project': 'Resume lighting study', 'lane': 'passive'}
    assert api(base, 'GET', path, 'guest1', 'guest').status_code == 403
    assert api(base, 'POST', path, 'guest1', 'guest', json=payload).status_code == 403
    for _ in range(2):
        assert api(base, 'POST', path, 'owner1', 'owner', json=payload).status_code == 200
    page = api(base, 'GET', path, 'owner1', 'owner').json()
    entry, = [x for x in page['entries'] if x['situation'] == payload['project']]
    assert entry['lane'] == 'passive' and entry['status'] == 'shelved'
    assert api(base, 'POST', path, 'owner1', 'owner', json=dict(entry, lane='active')).status_code == 200
    assert api(base, 'POST', path, 'owner1', 'owner', json=dict(entry, lane='active')).status_code == 409


@pytest.mark.parametrize('source', ['cricket', 'intake'])
def test_project_never_becomes_a_repair_and_reversal_returns_to_active(tmp_path, monkeypatch, source):
    now = [1000]
    cases = JeremyCases(tmp_path / 'cases.db', lambda: now[0])
    monkeypatch.setattr(cur, 'spare', lambda _: True)
    cur.shelve(cases, 'Lighting', 'passive')
    assert not cases.recent()
    now[0] += cur.PASSIVE
    assert cur.review(cases, {'systems': []}, 1)
    entry, = cur.entries(cases)
    assert entry['status'] == 'shelved' and entry['lane'] == 'passive'
    case = cases.open_case(source, 'a', 'Reversal')
    attempt = cases.record_try(case['id'], 'Try', 'green', by='owner')
    now[0] += cur.ACTIVE
    assert cur.review(cases, {'systems': []}, 1)
    assert all(x['lane'] == 'passive' for x in cur.entries(cases))
    cases.undone(attempt['id'], 'owner')
    assert cur.entries(cases)[0]['lane'] == 'active'
    assert cur.review(cases, {'systems': []}, 1)
    assert any('reversed' in x['note'] for x in cur.entries(cases))
    assert cases.find(source, 'a')['status'] == ('open' if source == 'intake' else 'closed')


def test_upgrade_is_idempotent_and_preserves_owner_choice(tmp_path, monkeypatch):
    import sqlite3
    from modules.jeremy_cases import _SCHEMA
    path = tmp_path / 'legacy.db'
    with sqlite3.connect(path) as db:
        db.executescript(_SCHEMA)
        for key, source, status in [('a', 'intake', 'open'), ('b', 'cricket', 'closed'), ('c', 'library', 'closed')]:
            db.execute('INSERT INTO cases(id,source,ref,situation,status,created) VALUES(?,?,?,?,?,?)',
                       (key, source, key, 'Old record', status, 1))
    cases = JeremyCases(path, lambda: 900)
    first, second = cur.entries(cases)
    assert first['id'] == 'a' and second['id'] == 'b'
    assert first['lane'] == 'active' and second['lane'] == 'passive'
    assert cur.schedule(cases, 'a', first['version'], 'passive')
    later = JeremyCases(path, lambda: 1000000)
    assert [x['lane'] for x in cur.entries(later)] == ['passive', 'passive']
    before = cur.entries(later)
    monkeypatch.setattr(cur, 'spare', lambda _: False)
    assert not cur.review(later, {}, 1)
    assert cur.entries(later) == before
