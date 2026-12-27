"""Foreground work and language overlap through Jeremy's real stores."""
import sqlite3
import pytest

from tests.test_two_player_world import host

from modules import jeremy_curiosity as cur
from modules.jeremy_queue import JeremyIntake
from tests.test_jeremy_findings import desk


def setup_due(desk, tmp_path):
    cases, _, clock = desk
    cur.shelve(cases, 'Speech cuts out', 'active')
    clock[0] += cur.ACTIVE
    return cases, JeremyIntake(tmp_path / 'intake.db')


@pytest.mark.parametrize('level', ['critical', 'important', 'small'])
def test_yield_and_resume(desk, tmp_path, monkeypatch, level):
    cases, intake = setup_due(desk, tmp_path)
    job = intake.raise_item('e_pete', 'Recording needed', level, 'private')
    before = cur.entries(cases)
    with monkeypatch.context() as patch:
        patch.setattr(cur.investigation, 'probe', lambda *a: pytest.fail('ran during assignment'))
        assert not cur.review(cases, {'systems': []}, 1, foreground=intake.has_foreground_work)
    assert before == cur.entries(cases)
    intake.done(job['id'], 'owner', 'complete')
    assert cur.review(cases, {'systems': []}, 1, foreground=intake.has_foreground_work)


def test_arrival_during_probe(desk, tmp_path, monkeypatch):
    cases, intake = setup_due(desk, tmp_path)
    def probe(*args):
        intake.raise_item('e_pete', 'urgent', 'critical', 'private')
        return {'audio': ('zero', 'Should wait')}, []
    monkeypatch.setattr(cur.investigation, 'probe', probe)
    assert not cur.review(cases, {'systems': []}, 1, foreground=intake.has_foreground_work)
    assert not cur.messages(cases) and cur.entries(cases)[0]['checked'] is None


def test_inbox_locked_defers(desk, tmp_path):
    cases, intake = setup_due(desk, tmp_path)
    db = sqlite3.connect(intake.path)
    try:
        db.execute('BEGIN EXCLUSIVE')
        assert not cur.review(cases, {'systems': []}, 1, foreground=intake.has_foreground_work)
    finally:
        db.close()


def close_case(desk, ref, title):
    cases, _, clock = desk
    clock[0] += 1
    case = cases.open_case('intake', ref, title, incident_source='independent-test-incident', incident_ref=ref)
    attempt = cases.record_try(case['id'], 'private method', 'green', by='owner', intake_revision=1)
    cases.finish_intake_note(ref, attempt['id'])
    return case['id'], attempt['id']


@pytest.mark.parametrize('left,right,match', [
    ('Speech cuts out', 'Recorded dialogue contains intermittent silence', True),
    ('Mic dropouts', 'Microphone cuts out', True),
    ('Speech cuts out', 'Recorded dialogue distorted', False),
    ('Speech cuts out', 'Music cuts out', False),
    ('Speech dropouts', 'Speech dropouts no longer occur', False),
    ('Voice muted', 'Voice not muted', False),
    ('Music level too low', 'Music level too high', False),
    ('Speech cuts out', 'Speech editing cuts', False),
    ('Camera feed frozen', 'Camera feed black', False),
    ('Recording drive full', 'Disk space exhausted', True),
    ('Recording drive full', 'Screen full', False),
    ('Stage light flickering', 'Stage light crooked', False),
    ('Stage output delay', 'Stage output color', False),
    ('Studio light broken', 'Studio light repaired', False),
    ('Stream audio stutters', 'Broadcast sound stutters', True),
    ('Music audio stutters', 'Dialogue audio stutters', False),
])
def test_overlap(desk, left, right, match):
    cases, tick, _ = desk
    cur.shelve(cases, left, 'active')
    case, attempt = close_case(desk, 'other', right)
    tick()
    lines = cur.messages(cases)
    assert bool(lines) == match
    if match:
        assert case in lines[0]['text'] and 'private method' not in lines[0]['text']
        assert 'hypothesis' in lines[0]['text'].lower()
        cases.undone(attempt, 'owner')
        assert 'withdrawn' in cur.messages(cases)[0]['text'].lower()


def test_more_specific_beats_newest(desk):
    cases, tick, _ = desk
    cur.shelve(cases, 'Studio lighting calibration drift', 'active')
    best, _ = close_case(desk, 'best', 'Studio lighting calibration drift')
    close_case(desk, 'new', 'Studio lighting request')
    tick()
    assert best in cur.messages(cases)[0]['text']


def test_exclude_profile_and_filler_without_altering_title(desk, tmp_path, monkeypatch):
    from modules import userdb
    monkeypatch.setattr(userdb, '_DB_PATH', tmp_path / 'accounts.db')
    userdb._sync_init_db()
    with userdb._get_connection() as db:
        db.execute("INSERT INTO users(username,hashed_password,role) VALUES('indigo_fern','','owner')")
        userdb._insert_profile(db, 'indigo_fern', 'Juliet Stone')
    cases, tick, _ = desk
    title = "The can and be a to he she they are dot ... they're Juliet’s Stone indigo_fern"
    cur.shelve(cases, title, 'active')
    close_case(desk, 'one', title)
    excluded = cur.investigation.name_terms(userdb.owner_search_names())
    assert not cur.investigation.topic_features(cur.investigation.without_names(title, excluded))[0]
    tick(owner_names=userdb.owner_search_names)
    assert not cur.messages(cases)
    assert cur.entries(cases)[0]['situation'] == title


def test_name_is_not_an_explanation(desk):
    cases, tick, _ = desk
    cur.shelve(cases, 'Juliet’s speech cuts out', 'active')
    close_case(desk, 'two', 'Juliet dialogue dropouts')
    tick(owner_names=lambda: ('Juliet',))
    line, = cur.messages(cases)
    assert 'Juliet' not in line['text'].split('Hypothesis:')[1]


def test_telemetry_cannot_starve_reviews_or_mask_emergency(desk, tmp_path):
    cases, intake = setup_due(desk, tmp_path)
    intake.raise_item('e_pete', 'twin engine health', 'important', 'standing diagnostic')
    assert not intake.has_foreground_work()
    intake.raise_item('e_pete', 'twin engine health', 'critical', 'emergency')
    assert intake.has_foreground_work()


def shortlist(cases):
    with cases._db() as db:
        row = next(x for x in cur.entries(cases) if x['source'] == 'project')
        return cur.investigation.leads(db, row, cases.clock(), lambda: True)


@pytest.mark.parametrize('position', [5, 6, 20, 21])
def test_search_window(desk, position):
    cases, _, _ = desk
    cur.shelve(cases, 'Speech cuts out', 'active')
    best, _ = close_case(desk, 'best', 'Dialogue intermittent silence')
    for i in range(position-1):
        close_case(desk, str(i), 'Speech never cuts out preset' + chr(97+i))
    choices = shortlist(cases)
    assert [c[0] for c in choices] == ([best] if position <= 20 else [])


def test_distinct_shortlist(desk):
    cases, _, _ = desk
    cur.shelve(cases, 'Studio lighting calibration', 'active')
    for i in range(7):
        close_case(desk, str(i), 'Studio lighting calibration test' + chr(97+i))
    for i in range(6):
        close_case(desk, 'duplicate'+str(i), 'Studio lighting calibration')
    choices = shortlist(cases)
    assert len(choices) == 5
    situations = {entry['id']: entry['situation'] for entry in cur.entries(cases)}
    assert len({situations[choice[0]] for choice in choices}) == 5


def test_preemption_in_ranking_keeps_bookmark(desk, tmp_path, monkeypatch):
    cases, intake = setup_due(desk, tmp_path)
    close_case(desk, 'recent', 'Dialogue dropouts')
    before = cur.entries(cases)
    original = cur.investigation.topic_features

    def arrive(title):
        intake.raise_item('e_pete', 'Immediate job', 'critical', 'private')
        return original(title)

    monkeypatch.setattr(cur.investigation, 'topic_features', arrive)
    assert not cur.review(cases, {'systems': []}, 1, foreground=intake.has_foreground_work)
    assert before == cur.entries(cases) and not cur.messages(cases)


def test_time_budget_defers_after_slow_probe(desk, tmp_path, monkeypatch):
    cases, intake = setup_due(desk, tmp_path)
    now = [1.]
    monkeypatch.setattr(cur.time, 'monotonic', lambda: now[0])

    def stall(*args):
        now[0] += .26
        return {'audio': ('zero', 'Should wait')}, []

    monkeypatch.setattr(cur.investigation, 'probe', stall)
    assert not cur.review(cases, {'systems': []}, 1, foreground=intake.has_foreground_work)
    assert cur.entries(cases)[0]['checked'] is None and not cur.messages(cases)


def test_five_good_matches_stop_expansion(desk, monkeypatch):
    cases, _, _ = desk
    cur.shelve(cases, 'Studio lighting calibration', 'active')
    for i in range(12):
        close_case(desk, str(i), 'Studio lighting calibration preset' + chr(97+i))
    seen = []
    original = cur.investigation.shape_of

    def read(text):
        seen.append(text)
        return original(text)

    monkeypatch.setattr(cur.investigation, 'shape_of', read)
    assert len(shortlist(cases)) == 5
    assert len(seen) == 6  # the project and the first five


def test_real_timer_waits_for_assignment_then_resumes(host):
    import time
    from modules.jeremy_cases import JeremyCases
    _, _, data = host
    inbox = JeremyIntake(data / 'crickets' / 'jeremy_intake.db')
    job = inbox.raise_item('jeremy_cricket', 'Urgent production task', 'critical', 'private')
    cases = JeremyCases(data / 'system' / 'system_memory.db', lambda: time.time()-600)
    cur.shelve(cases, 'Review stage lighting', 'active')

    def bookmark():
        return next(x for x in cur.entries(cases) if x['situation'] == 'Review stage lighting')

    before = bookmark()
    time.sleep(34)
    assert before == bookmark() and inbox.get(job['id'])['status'] == 'waiting'
    inbox.done(job['id'], 'owner', 'complete')
    deadline = time.monotonic() + 68
    while time.monotonic() < deadline and not bookmark()['checked']:
        time.sleep(1)
    assert bookmark()['checked'] and bookmark()['lane'] == 'passive'
