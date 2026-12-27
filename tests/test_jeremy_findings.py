"""Evidence through real SQLite, the actual idle task and the signed Host Line."""
import time

import pytest

from modules import jeremy_cases as jc, jeremy_curiosity as cur
from modules.program_audio import ProgramAudioState
from tests.test_jeremy_supporting_browser import launch, sign_in, host
from tests.test_two_player_world import api


@pytest.fixture
def desk(tmp_path, monkeypatch):
    clock = [1000.]
    monkeypatch.setattr(cur, 'spare', lambda _: True)
    monkeypatch.setattr(jc, '_BUILD', 'running')
    cases = jc.JeremyCases(tmp_path / 'memory.db', lambda: clock[0])
    def tick(**kwargs):
        clock[0] += cur.ACTIVE
        assert cur.review(cases, {'systems': []}, 1, **kwargs)
    return cases, tick, clock


def test_audio_transition_and_restart(desk):
    cases, tick, clock = desk
    cases.open_case('intake', 'sound', 'Sound cuts out')
    audio = ProgramAudioState()
    tick(audio=audio)
    assert not cur.messages(cases)
    audio.master_volume = 0
    tick(audio=audio)
    again = jc.JeremyCases(cases.path, cases.clock)
    clock[0] += cur.ACTIVE
    assert cur.review(again, {'systems': []}, 1, audio=audio)
    line, = cur.messages(again)
    assert 'master' in line['text'] and 'zero' in line['text']
    tick(audio=None)
    assert len(cur.messages(cases)) == 1
    audio.master_volume = 1
    tick(audio=audio)
    assert 'above zero' in cur.messages(cases)[-1]['text']
    tick(audio=audio)
    assert len(cur.messages(cases)) == 2
    assert cases.find('intake', 'sound')['status'] == 'open'


@pytest.mark.parametrize('mode', ['current', 'unknown', 'old', 'reversed', 'expired', 'unrelated', 'pending', 'legacy'])
def test_shelved_project_finds_only_relevant_new_evidence(desk, monkeypatch, mode):
    cases, tick, clock = desk
    cur.shelve(cases, 'Resume lighting calibration', 'active')
    clock[0] += 1
    case = cases.open_case('intake', 'recent', 'Lighting ' + ('console' if mode == 'unrelated' else 'calibration drift'),
                           incident_source='independent-test-incident', incident_ref='recent')
    if mode == 'old':
        monkeypatch.setattr(jc, '_BUILD', 'older')
    attempt = cases.record_try(case['id'], 'private procedure', 'green', by='owner',
                               intake_revision=None if mode == 'legacy' else 1)
    if mode != 'pending':
        cases.finish_intake_note('recent', attempt['id'])
    if mode == 'reversed':
        cases.undone(attempt['id'], 'owner')
        tick()
    if mode == 'expired':
        clock[0] += 181 * 86400
    monkeypatch.setattr(jc, '_BUILD', 'unknown' if mode == 'unknown' else 'running')
    tick()
    lines = [x['text'] for x in cur.messages(cases) if 'Resume lighting calibration' in x['text']]
    assert len(lines) == int(mode == 'current')
    if lines:
        assert case['id'] in lines[0] and 'private procedure' not in lines[0]


def test_actual_host_private_chat(host):
    sync = pytest.importorskip('playwright.sync_api')
    base, _, data = host
    def request(method, url, role='owner', **kw):
        return api(base, method, url, 'viewer-' + role, role, **kw)
    path = '/api/cricket/jeremy/findings'
    for role in ('mod', 'guest'):
        assert request('GET', path, role).status_code == 403
    assert request('POST', '/api/program-audio/event',
                   json={'action': 'set_volume', 'bus': 'master', 'volume': 0}).status_code == 200
    cases = jc.JeremyCases(data / 'system' / 'system_memory.db', lambda: time.time()-600)
    with sync.sync_playwright() as p:
        browser = launch(p)
        try:
            ctx = browser.new_context()
            sign_in(ctx, 'viewer-owner', 'owner')
            page = ctx.new_page()
            page.goto(base + '/host-line')
            page.locator('[data-world-input]').fill('unsent draft')
            case = cases.open_case('intake', 'real-audio', 'Missing audio <i>test</i>')
            line = page.locator('[data-world-messages] [data-jeremy-private]')
            sync.expect(line).to_contain_text('zero', timeout=75000)
            sync.expect(line).to_contain_text(case['id'])
            assert not line.locator('i').count()
            assert page.locator('[data-world-input]').input_value() == 'unsent draft'
            for suffix in ('', '/export'):
                r = request('GET', '/api/chat/rooms/hostline' + suffix, 'mod')
                assert r.status_code in (200, 404) and case['id'] not in r.text
            page.reload()
            sync.expect(line).to_have_count(1)
            page.evaluate("sessionStorage.clear()")
            sync.expect(line).to_have_count(0, timeout=8000)
        finally:
            browser.close()


def test_only_one_recurrence_message(desk):
    cases, tick, clock = desk
    old = cases.open_case('intake', 'old', 'Camera drops frames')
    cases.close(old['id'])
    clock[0] += 1
    fresh = cases.open_case('intake', 'fresh', 'Camera drops frames')
    tick()
    assert fresh['id'] in cur.messages(cases)[0]['text']
    clock[0] += cur.PASSIVE
    assert cur.review(cases, {'systems': []}, 10)
    assert len(cur.messages(cases)) == 1


def test_no_reading_is_not_recovery_and_no_private_input_is_sent(desk, monkeypatch, tmp_path):
    from types import SimpleNamespace
    from modules import doctor
    cases, tick, clock = desk
    cases.open_case('intake', 'storage', 'Recording drive space', detail='private detail')
    free = [1024**2]
    monkeypatch.setattr(doctor.shutil, 'disk_usage', lambda path: SimpleNamespace(free=free[0]))
    tick(recording_dir=tmp_path)
    assert 'reserve' in cur.messages(cases)[0]['text']
    free[0] *= 2
    tick(recording_dir=tmp_path)
    assert len(cur.messages(cases)) == 1
    free[0] *= 2048
    tick(recording_dir=tmp_path)
    assert len(cur.messages(cases)) == 2
    assert 'private detail' not in str(cur.messages(cases))


def test_engine_read_failure_isolated(desk):
    from types import SimpleNamespace
    cases, tick, _ = desk
    cases.open_case('intake', 'v', 'Twin engine health')
    def failed():
        raise RuntimeError('offline')
    tick(pete=SimpleNamespace(get_twin_engine_status=failed))
    assert not cur.messages(cases)
    state = {'twin_engine_health': 'critical'}
    pete = SimpleNamespace(get_twin_engine_status=lambda: state)
    tick(pete=pete)
    tick(pete=pete)
    assert len(cur.messages(cases)) == 1
    state['twin_engine_health'] = 'good'
    tick(pete=pete)
    assert 'good' in cur.messages(cases)[-1]['text']


def test_abort_does_not_lose_alert_or_advance_due_time(desk):
    import sqlite3
    cases, tick, _ = desk
    cases.open_case('intake', 's', 'Audio')
    before = cur.entries(cases)
    audio = ProgramAudioState(master_volume=0)
    with cases._db() as db:
        db.execute("""CREATE TRIGGER interrupt BEFORE UPDATE ON jeremy_followups
                      BEGIN SELECT RAISE(ABORT,'interruption'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        tick(audio=audio)
    assert before == cur.entries(cases) and not cur.messages(cases)
    with cases._db() as db:
        db.execute("DROP TRIGGER interrupt")
    tick(audio=audio)
    assert len(cur.messages(cases)) == 1


def test_speech_investigates_dialogue_bus_without_touching_mix(desk):
    cases, tick, _ = desk
    cases.open_case('intake', 'voice', 'Alex stopped speaking')
    audio = ProgramAudioState()
    audio.muted_buses.add('music')
    tick(audio=audio)
    assert not cur.messages(cases)
    audio.muted_buses.add('dialogue')
    before = audio.status()
    tick(audio=audio)
    assert before == audio.status()
    assert 'dialogue bus is muted' in cur.messages(cases)[0]['text']
    audio.muted_buses.remove('dialogue')
    audio.bus_volumes['dialogue'] = 0
    tick(audio=audio)
    assert 'at zero' in cur.messages(cases)[-1]['text']
    audio.bus_volumes['dialogue'] = 1
    tick(audio=audio)
    assert 'positive gain' in cur.messages(cases)[-1]['text']


def test_owner_reschedule_during_probe_cancels_old_observation(desk, monkeypatch):
    cases, _, clock = desk
    cases.open_case('intake', 'voice', 'No sound')
    first, = cur.entries(cases)
    clock[0] += cur.ACTIVE
    def moved(*args):
        assert cur.schedule(cases, first['id'], first['version'], 'passive')
        return {'audio': ('zero', 'unexpected')}, []
    monkeypatch.setattr(cur.investigation, 'probe', moved)
    assert not cur.review(cases, {'systems': []}, 1)
    assert cur.entries(cases)[0]['lane'] == 'passive'
    assert not cur.messages(cases)
