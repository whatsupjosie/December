"""Regression cases found reviewing Curiosity 06. Use real stores and a disposable host."""
from types import SimpleNamespace

import pytest

from modules import jeremy_curiosity as cur, jeremy_cases as jc
from modules.program_audio import ProgramAudioState
from tests.test_jeremy_findings import desk
from tests.test_jeremy_supporting_browser import host, launch, sign_in
from tests.test_two_player_world import api


@pytest.mark.parametrize('bad', [None, -1, float('nan'), False, '1'])
def test_unknown_mixer_reading_cannot_announce_recovery(desk, bad):
    cases, tick, _ = desk
    cases.open_case('intake', 'speech', 'Alex speech')
    audio = ProgramAudioState()
    audio.muted_buses.add('dialogue')
    tick(audio=audio)
    broken = SimpleNamespace(status=lambda: {'buses': {'dialogue': {'muted': False, 'volume': bad}}})
    tick(audio=broken)
    assert len(cur.messages(cases)) == 1
    audio.muted_buses.clear()
    tick(audio=audio)
    assert len(cur.messages(cases)) == 2


def test_help_topic_does_not_report_a_control_as_an_incident(desk):
    cases, tick, _ = desk
    cases.open_case('cricket', 'help', jc.manual_situation('Sound setup'))
    tick(audio=ProgramAudioState(master_volume=0))
    assert not cur.messages(cases)


def test_newer_closed_case_cannot_hide_an_open_recurrence(desk):
    cases, tick, clock = desk
    old = cases.open_case('intake', '1', 'Audio lost')
    cases.close(old['id'])
    clock[0] += 1
    still_open = cases.open_case('intake', '2', 'Audio lost')
    clock[0] += 1
    cases.close(cases.open_case('intake', '3', 'Audio lost')['id'])
    tick()
    assert any(still_open['id'] in message['text'] for message in cur.messages(cases))


@pytest.mark.parametrize('change', ['reversal', 'changed-build', 'expired', 'unknown'])
def test_chat_withdraws_old_leads_even_before_next_idle_tick(desk, monkeypatch, change):
    cases, tick, clock = desk
    cur.shelve(cases, 'Lighting calibration', 'active')
    clock[0] += 1
    case = cases.open_case('intake', 'lamp', 'Lighting calibration drift',
                           incident_source='independent-test-incident', incident_ref='lamp')
    attempt = cases.record_try(case['id'], 'test', 'green', by='owner', intake_revision=1)
    cases.finish_intake_note('lamp', attempt['id'])
    tick()
    original, = cur.messages(cases)
    assert 'working on this build' in original['text']
    if change == 'reversal':
        cases.undone(attempt['id'], 'owner')
    elif change == 'expired':
        clock[0] += 181 * 86400
    else:
        monkeypatch.setattr(jc, '_BUILD', change)
    history, = cur.messages(jc.JeremyCases(cases.path, cases.clock))
    assert all('working on this build' not in entry['note'] for entry in cur.entries(cases))
    assert history['id'] == original['id']
    assert 'working on this build' not in history['text']
    assert 'withdrawn' in history['text'].lower()


def test_session_clear_immediately_hides_private_text(host):
    sync = pytest.importorskip('playwright.sync_api')
    base, _, data = host
    cases = jc.JeremyCases(data / 'system' / 'system_memory.db')
    with cases._db() as db:
        db.execute("INSERT INTO curiosity_messages(item,observed,body) VALUES('test',?,'Private fixture')",
                   (cases.clock(),))
    with sync.sync_playwright() as p:
        browser = launch(p)
        try:
            context = browser.new_context()
            sign_in(context, 'first', 'owner')
            page = context.new_page()
            page.goto(base + '/host-line')
            line = page.locator('[data-jeremy-private]')
            sync.expect(line).to_contain_text('Private fixture')
            assert page.evaluate("""() => {
                ReachAuth.clearSession();
                return !document.body.textContent.includes('Private fixture');
            }""")
            assert api(base, 'GET', '/api/cricket/jeremy/findings', 'auditor', 'mod').status_code == 403
        finally:
            browser.close()


def test_recording_begins_during_probe(desk, monkeypatch):
    cases, _, clock = desk
    cases.open_case('intake', 'voice', 'Speech volume')
    clock[0] += cur.ACTIVE
    before = cur.entries(cases)
    sessions = []
    def start(*args):
        sessions.append(SimpleNamespace(state='countdown'))
        return {'audio': ('zero', 'Too late')}, []
    monkeypatch.setattr(cur.investigation, 'probe', start)
    assert not cur.review(cases, {'systems': []}, 1, recording=SimpleNamespace(list_sessions=lambda: sessions))
    assert before == cur.entries(cases) and not cur.messages(cases)


@pytest.mark.parametrize('state', ['requested', 'active', 'countdown', 'paused', None, 'unknown'])
def test_active_or_unknown_recording_defers_without_probing(desk, state, monkeypatch):
    cases, _, clock = desk
    cases.open_case('intake', 'voice', 'Voice lost')
    clock[0] += cur.ACTIVE
    monkeypatch.setattr(cur.investigation, 'probe', lambda *args: pytest.fail("probed while recording"))
    assert not cur.review(cases, {'systems': []}, 1,
                          recording=SimpleNamespace(list_sessions=lambda: [{'state': state}]))


def test_private_timeout_does_not_block_shared_chat(host):
    sync = pytest.importorskip('playwright.sync_api')
    base, _, _ = host
    import uuid
    message = 'Shared chat survives delay'
    result = api(base, 'POST', '/api/chat/rooms/hostline/send', 'second', 'owner',
                 json={'text':message,'client_message_id':str(uuid.uuid4())})
    assert result.status_code == 200
    with sync.sync_playwright() as p:
        browser = launch(p)
        try:
            context = browser.new_context()
            sign_in(context, 'second', 'owner')
            page = context.new_page()
            held = []
            page.route('**/api/cricket/jeremy/findings', lambda route: held.append(route))
            page.goto(base + '/host-line')
            sync.expect(page.locator('[data-world-messages]')).to_contain_text(message, timeout=4000)
            assert held
        finally:
            browser.close()


def test_shutdown_during_write_rolls_back_signal_and_schedule(desk, monkeypatch):
    from threading import Event
    cases, tick, clock = desk
    cases.open_case('intake', 'sound', 'Sound cuts out')
    audio = ProgramAudioState()
    audio.master_volume = 0
    clock[0] += cur.ACTIVE
    before = cur.entries(cases)
    stopping = Event()
    original = cur.investigation.investigate

    def stop(*args):
        result = original(*args)
        stopping.set()
        return result

    with monkeypatch.context() as patch:
        patch.setattr(cur.investigation, 'investigate', stop)
        assert not cur.review(cases, {'systems': []}, 1, audio=audio, stopping=stopping)
    assert before == cur.entries(cases) and not cur.messages(cases)
    tick(audio=audio)
    assert len(cur.messages(cases)) == 1


def test_legacy_lead_is_unverified_and_not_copied_to_archive(desk):
    cases, _, clock = desk
    cur.shelve(cases, 'Lighting calibration', 'active')
    old = 'Project still shelved. Case A shares these terms with it: lighting, calibration. A fix was recorded as working on this build.'
    with cases._db() as db:
        db.execute('UPDATE jeremy_followups SET note=?', (old,))
        db.execute("INSERT INTO curiosity_messages(item,observed,body,evidence) VALUES('B',?,?,'lead:B:A')",
                   (clock[0], old))
    assert 'unverified' in cur.messages(cases)[0]['text']
    assert 'working on this build' not in cur.entries(cases)[0]['note']
