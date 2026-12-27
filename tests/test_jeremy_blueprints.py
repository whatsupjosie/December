"""Jeremy's proposals are owner-only records with no path to dispatch."""
import sqlite3
import secrets
import httpx
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules import jeremy_blueprints as bp, jeremy_cases as jc, jeremy_curiosity as cur
from modules.program_audio import ProgramAudioState
from tests.test_jeremy_findings import desk
from tests.test_jeremy_focus import close_case
from tests.test_jeremy_supporting_browser import host, launch
from tests.test_two_player_world import api


def request(cases, title='Restore stage lighting'):
    cur.shelve(cases, title, 'passive')
    entry = next(r for r in cur.entries(cases) if r['situation'] == title)
    assert bp.request_review(cases, entry['id'], entry['version'])
    assert not bp.request_review(cases, entry['id'], entry['version'])


def choice(msg, decision='approve-prototype'):
    return dict(id=msg['id'], revision=msg['blueprint']['revision'], decision=decision)


@pytest.mark.parametrize('title,expected', [
    ('Space for recording', '1 GB'), ('Voice cuts out', 'dialogue'),
    ('Stage lighting calibration', 'luminance'), ('Act three outline', 'acceptance condition')])
def test_explicit_project_scope_and_restart(desk, title, expected):
    cases, tick, _ = desk
    request(cases, title)
    assert not cur.review(cases, {'systems': []}, 1, foreground=lambda: True)
    assert not cur.messages(cases)
    tick()
    msg, = cur.messages(cases)
    plan = msg['blueprint']
    assert plan['state'] == 'pending' and expected in plan['plan']
    for part in ['Acceptance tests', 'Risk', 'Rollback', 'Simpler alternative', 'Resources', title]:
        assert part in plan['plan']
    assert bp.decide(cases, 'owner', choice(msg)) == 'approved'
    again = jc.JeremyCases(cases.path, cases.clock)
    assert cur.messages(again)[0]['blueprint']['state'] == 'approved'
    assert not bp.decide(again, 'owner', choice(msg))
    assert bp.decide(again, 'owner', choice(msg, 'revoke')) == 'revoked'
    assert not bp.decide(again, 'owner', choice(msg))
    assert not again.recent()
    with again._db() as db:
        assert db.execute('SELECT count(*) FROM blueprint_decisions').fetchone()[0] == 2
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE jeremy_blueprints SET plan='different'")


def test_concurrent_conflicting_decisions(desk):
    cases, tick, _ = desk
    request(cases)
    tick()
    msg, = cur.messages(cases)
    with ThreadPoolExecutor(max_workers=2) as pool:
        wins = list(pool.map(lambda vote: bp.decide(cases, 'owner', choice(msg, vote)),
                             ('decline', 'approve-prototype')))
    assert sum(map(bool, wins)) == 1


def test_lead_and_permission_withdrawn_when_support_reversed(desk):
    cases, tick, _ = desk
    cur.shelve(cases, 'Speech cuts out', 'active')
    ref, attempt = close_case(desk, 'other', 'Dialogue intermittent silence')
    tick()
    msg, = cur.messages(cases)
    assert ref in msg['blueprint']['plan'] and 'private method' not in str(msg)
    assert bp.decide(cases, 'owner', choice(msg))
    cases.undone(attempt, 'owner')
    assert cur.messages(cases)[0]['blueprint'] == {'state': 'withdrawn'}
    assert not bp.decide(cases, 'owner', choice(msg))


def test_warning_can_pitch_but_repeat_cannot_spam(desk):
    cases, tick, _ = desk
    case = cases.open_case('intake', 'sound', 'Speech loss')
    audio = ProgramAudioState()
    audio.master_volume = 0
    tick(audio=audio)
    tick(audio=audio)
    msg, = cur.messages(cases)
    assert 'Program master 0' in msg['blueprint']['plan']
    cases.close(case['id'])
    assert not bp.decide(cases, 'owner', choice(msg))


def test_no_permission_transfer(desk, monkeypatch):
    cases, tick, _ = desk
    request(cases)
    tick()
    first, = cur.messages(cases)
    assert not bp.decide(cases, 'owner', {**choice(first), 'revision': 'x'*32})
    with pytest.raises(ValueError):
        bp.decide(cases, 'owner', {**choice(first), 'action': 'build'})
    assert bp.decide(cases, 'owner', choice(first))
    request(cases)
    tick()
    old, new = cur.messages(cases)
    assert old['blueprint']['state'] == 'withdrawn'
    assert new['blueprint']['state'] == 'pending'
    assert not bp.decide(cases, 'owner', choice(first))
    monkeypatch.setattr(jc, '_BUILD', 'another')
    assert not bp.decide(cases, 'owner', choice(new))


def test_unknown_build_cannot_be_approved(desk, monkeypatch):
    cases, tick, _ = desk
    monkeypatch.setattr(jc, '_BUILD', 'unknown')
    request(cases)
    tick()
    msg, = cur.messages(cases)
    assert not msg['blueprint']['can_approve']
    assert not bp.decide(cases, 'owner', choice(msg))


def test_private_pitch_real_idle_and_controls(host):
    sync = pytest.importorskip('playwright.sync_api')
    base, _, data = host
    password = secrets.token_urlsafe(18)
    setup = httpx.post(base+'/api/auth/setup', json={'username':'studio-owner','password':password,
                       'confirm_password':password}, timeout=15)
    assert setup.status_code == 201, setup.text
    path = '/api/cricket/jeremy/'
    title = 'Microphone dropouts <b>test</b>'
    def owner(method, route, **kw):
        return api(base, method, path+route, 'studio-owner', 'owner', **kw)
    assert owner('POST', 'curiosity', json={'project': title, 'lane':'passive'}).is_success
    with sync.sync_playwright() as p:
        browser = launch(p)
        try:
            context = browser.new_context(viewport={'width':390, 'height':780})
            context.add_init_script("sessionStorage.setItem('pubcast_token', %r);"
                                    "sessionStorage.setItem('pubcast_user', JSON.stringify({username:'studio-owner',"
                                    "role:'owner',user_id:'studio-owner'}));" % setup.json()['access_token'])
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base+'/host-line')
            page.locator('#jeremyBtn').click(timeout=15000)
            page.locator('#jeremyCuriosity > summary').click()
            page.get_by_role('button', name='Request blueprint').click()
            sync.expect(page.get_by_text('Queued for next idle review')).to_be_visible()
            page.keyboard.press('Escape')
            page.locator('[data-world-input]').fill('private test draft')
            entry = page.locator('[data-jeremy-private]').filter(has_text=title)
            sync.expect(entry).to_contain_text('I propose', timeout=73000)
            assert not entry.locator('b').count()
            assert page.locator('[data-world-input]').input_value() == 'private test draft'
            entry.locator('summary').click()
            sync.expect(entry).to_contain_text('Acceptance tests')
            sync.expect(entry).to_contain_text('Thought experiment only')
            msg = next(m for m in owner('GET', 'findings').json()['messages'] if title in m['text'])
            for role in ('mod','guest'):
                assert api(base,'POST',path+'blueprints','outsider',role,json=choice(msg)).status_code == 403
                assert api(base,'GET',path+'findings?before=9999','outsider',role).status_code == 403
            assert api(base,'GET',path+'findings?before=9999','former-owner','owner').status_code == 403
            assert api(base,'POST',path+'blueprints','former-owner','owner',json=choice(msg)).status_code == 403
            assert owner('POST','blueprints',json={**choice(msg),'decision':'build'}).status_code == 400
            assert owner('POST','blueprints',json={**choice(msg),'revision':'z'*32}).status_code == 409
            for suffix in ('','/export'):
                assert title not in api(base,'GET','/api/chat/rooms/hostline'+suffix,'other','mod').text
            if not msg['blueprint']['can_approve']:
                assert msg['blueprint']['build'] == 'unknown'
                assert owner('POST','blueprints',json=choice(msg)).status_code == 409
                entry.get_by_text('Decline', exact=True).click()
                sync.expect(entry).to_contain_text('Declined')
            else:
                page.once('dialog', lambda dialog: dialog.dismiss())
                entry.get_by_text('Approve prototype').click()
                assert owner('GET','findings').json()['messages'][-1]['blueprint']['state'] == 'pending'
                page.once('dialog', lambda dialog: dialog.accept())
                entry.get_by_text('Approve prototype').click()
                sync.expect(entry).to_contain_text('Prototype approved', timeout=8000)
                assert owner('POST','blueprints',json=choice(msg)).status_code == 409
                page.get_by_text('Private blueprint history', exact=True).click()
                sync.expect(entry).to_contain_text('Prototype approved')
                if not entry.locator('details').evaluate('(e) => e.open'):
                    entry.locator('summary').click()
                entry.get_by_text('Revoke permission').click()
                sync.expect(entry).to_contain_text('Permission revoked', timeout=8000)
            page.evaluate('ReachAuth.clearSession()')
            assert not page.locator('[data-jeremy-private]').count()
            assert not errors
        finally:
            browser.close()


def test_recovery_and_relapse_do_not_reactivate_old_permission(desk):
    cases, tick, _ = desk
    cases.open_case('intake', 'sound', 'Dialogue silent')
    audio = ProgramAudioState()
    audio.master_volume = 0
    tick(audio=audio)
    first, = cur.messages(cases)
    assert bp.decide(cases, 'owner', choice(first))
    audio.master_volume = 1
    tick(audio=audio)
    assert cur.messages(cases)[0]['blueprint']['state'] == 'withdrawn'
    audio.master_volume = 0
    tick(audio=audio)
    old, restored, new = cur.messages(cases)
    assert old['blueprint']['state'] == 'withdrawn' and 'blueprint' not in restored
    assert new['blueprint']['state'] == 'pending'
    assert not bp.decide(cases, 'owner', choice(first))


def test_history_survives_feed_rotation(desk):
    cases, tick, _ = desk
    request(cases)
    tick()
    first, = cur.messages(cases)
    with cases._db() as db:
        db.executemany("INSERT INTO curiosity_messages(item,observed,body) VALUES(?,?,?)",
                       [('test', cases.clock(), 'A later finding')] * 21)
    assert not any('blueprint' in msg for msg in cur.messages(cases))
    assert cur.messages(cases, before=2**63-1) == [first]
    assert not cur.messages(cases, before=first['id'])
    assert bp.decide(cases, 'owner', choice(first, 'decline')) == 'declined'
    assert not bp.decide(cases, 'owner', choice(first))


def test_interruption_rolls_back_pitch_and_preserves_request(desk, monkeypatch):
    from threading import Event
    cases, tick, _ = desk
    request(cases)
    stop = Event()
    draft = bp.draft

    def interrupt(*args, **kw):
        draft(*args, **kw)
        stop.set()

    with monkeypatch.context() as patch:
        patch.setattr(bp, 'draft', interrupt)
        assert not cur.review(cases, {'systems': []}, 1, stopping=stop)
    assert not cur.messages(cases)
    tick()
    assert cur.messages(cases)[0]['blueprint']['state'] == 'pending'


@pytest.mark.parametrize('master,bus,expected', [
    (0, 'muted', 'Neither substitution alone'),
    (0, 'open', 'Only the master substitution'),
    (1, 'zero', 'Only the dialogue bus substitution'),
    (1, 'open', 'neutral channel passes'),
])
def test_isolated_substitution_in_private_plan(desk, master, bus, expected):
    cases, tick, _ = desk
    request(cases, 'Speech cuts out')
    audio = ProgramAudioState(master_volume=master)
    if bus == 'muted':
        audio.muted_buses.add('dialogue')
    if bus == 'zero':
        audio.bus_volumes['dialogue'] = 0
    original = audio.status()
    tick(audio=audio)
    msg, = cur.messages(cases)
    plan = msg['blueprint']['plan']
    assert expected in plan.split('Thought experiment only')[1]
    assert expected not in plan.split('Thought experiment only')[0]
    assert expected not in msg['text']
    assert msg['blueprint']['state'] == 'pending'
    assert audio.status() == original


def test_missing_readings_cannot_support_a_comparison(desk):
    cases, tick, _ = desk
    request(cases, 'Music cuts out')
    tick()
    plan = cur.messages(cases)[0]['blueprint']['plan']
    assert 'Missing controls' in plan and 'neutral channel' not in plan


def test_two_buses_keep_separate_results(desk):
    cases, tick, _ = desk
    request(cases, 'Dialogue drops out while music plays')
    audio = ProgramAudioState()
    audio.muted_buses.add('dialogue')
    tick(audio=audio)
    msg, = cur.messages(cases)
    plan = msg['blueprint']['plan']
    assert 'Only the dialogue bus substitution' in plan
    assert 'same music settings' in plan and 'neutral channel passes' in plan
    assert 'dialogue and music' in msg['blueprint']['pitch']


def test_requested_comparison_withdrawn_after_new_observation(desk):
    cases, tick, _ = desk
    request(cases, 'Speaking cuts out')
    audio = ProgramAudioState()
    tick(audio=audio)
    first, = cur.messages(cases)
    assert bp.decide(cases, 'owner', choice(first))
    cases.open_case('intake', 'other', 'Dialogue missing')
    audio.muted_buses.add('dialogue')
    tick(audio=audio)
    old, new = cur.messages(cases)
    assert old['blueprint']['state'] == 'withdrawn'
    assert not bp.decide(cases, 'owner', choice(first))
    assert new['blueprint']['state'] == 'pending'
    assert 'same dialogue settings' in first['blueprint']['plan']
    assert 'Only the dialogue bus substitution' in new['blueprint']['plan']


def test_join_owner_paths_with_unseen_labels(desk):
    cases, tick, _ = desk
    start, via, last, end = ['Part' + secrets.token_hex(4) for _ in range(4)]
    for entry in (f'{start} feeds {via}', f'{via} sends to {last}', f'{last} → {end}',
                  f'{start} -> {last}', f'{end} -> {start}', f'{last} -> {start}'):
        cur.shelve(cases, entry, 'passive')
    request(cases, f'{start} -> {end}')
    assert not cur.review(cases, {'systems': []}, 1, foreground=lambda: True)
    assert not cur.messages(cases)
    tick()
    msg, = cur.messages(cases)
    plan = msg['blueprint']['plan']
    assert f'{start} → {last} → {end}' in plan
    assert f'{start} → {via} → {last} → {end}' in plan
    assert 'All listed paths depend on ' + last in plan
    assert f'Can {end} accept and use what {last} supplies?' in plan
    assert via not in plan.split('Thought experiment only')[0]
    assert msg['blueprint']['state'] == 'pending'
    assert not cases.recent()


@pytest.mark.parametrize('left,right', [
    ('Relay feeds Loom', 'Relay feeds Gallery'), ('Loom feeds Relay', 'Gallery feeds Relay'),
    ('Loom never feeds Relay', 'Relay feeds Gallery'), ('Loom feeds the', 'the feeds Gallery'),
    ('Loom feeds Mira', 'Mira feeds Gallery'), ('Loom feeds Relay', 'Relay feeds Loom')])
def test_no_invented_join(desk, left, right):
    cases, tick, _ = desk
    for title in (left, right):
        cur.shelve(cases, title, 'passive')
    request(cases, 'Loom feeds Gallery')
    tick(owner_names=lambda: ['Mira'])
    assert 'possible paths' not in cur.messages(cases)[0]['blueprint']['plan']


@pytest.mark.parametrize('title', ['Export subtitles', 'Drive to the rehearsal', 'Find space between sentences'])
def test_ambiguous_words_are_not_capacity_readings(desk, title, tmp_path, monkeypatch):
    from modules import doctor
    monkeypatch.setattr(doctor, '_check_disk_space', lambda _: pytest.fail('unrelated disk probe'))
    cases, tick, _ = desk
    request(cases, title)
    tick(recording_dir=tmp_path)
    assert 'recording-space forecast' not in cur.messages(cases)[0]['blueprint']['pitch']


@pytest.mark.parametrize('title', [
    'For example, a muted microphone', 'Imagine a camera that freezes',
    'Think of it like a drive running out of space', 'Metaphor: Music feeds Gallery'])
def test_illustration_has_no_actionable_pitch(desk, title, monkeypatch):
    cases, tick, _ = desk
    from modules import jeremy_investigation as inv
    for name in ('probe', 'leads', 'handoff_options'):
        monkeypatch.setattr(inv, name, lambda *a, **k: pytest.fail('literal use of illustration'))
    request(cases, title)
    tick()
    msg, = cur.messages(cases)
    assert title in msg['text'] and 'Which part carries over' not in msg['text']
    assert msg['interpretation']['recipient'] == 'pub_manager'
    assert msg['interpretation']['disposition'] == 'hold'
    assert msg['interpretation']['original'] == title
    assert 'Which part carries over' in msg['interpretation']['question']
    assert 'blueprint' not in msg
    with cases._db() as db:
        for table in ('blueprint_requests', 'jeremy_blueprints', 'blueprint_decisions', 'curiosity_signals'):
            assert db.execute('SELECT count(*) FROM ' + table).fetchone()[0] == 0


def test_owner_words_separate_from_proposed_goal(desk):
    cases, tick, _ = desk
    title = 'Map the rehearsal sequence'
    request(cases, title)
    tick()
    plan = cur.messages(cases)[0]['blueprint']['plan']
    assert plan.startswith('Original entry — ' + title + '\n\nJeremy’s proposed goal (unconfirmed)')
    assert 'delivered parcel' not in plan


def test_explicit_goal_separate_from_example(desk):
    cases, tick, _ = desk
    title = 'Goal: detect late frames; for example, a muted microphone'
    request(cases, title)
    tick(audio=ProgramAudioState(master_volume=0))
    msg, = cur.messages(cases)
    assert msg['interpretation']['disposition'] == 'use_stated_goal'
    assert msg['interpretation']['goal'] == 'detect late frames'
    assert msg['blueprint']['state'] == 'pending'
    assert 'frame comparison' in msg['blueprint']['pitch']
    assert 'Program master' not in msg['blueprint']['plan']
    assert 'microphone' not in msg['blueprint']['pitch']
    assert title in msg['blueprint']['plan']
    assert cur.messages(jc.JeremyCases(cases.path, cases.clock)) == [msg]


@pytest.mark.parametrize('left,right', [('Sofa', 'Couch'), ('Automobile', 'Car'), ('Film', 'Movie')])
def test_shared_noun_is_only_a_possible_bridge(desk, left, right):
    cases, tick, _ = desk
    for item in ('Origin -> ' + left, right + ' -> Destination'):
        cur.shelve(cases, item, 'passive')
    request(cases, 'Origin -> Destination')
    tick()
    msg, = cur.messages(cases)
    decision = msg['interpretation']
    assert decision['disposition'] == 'compare_only'
    assert decision['comparison']['left'] == left
    assert decision['comparison']['right'] == right.casefold()
    assert len(decision['comparison']['sources']) == 2
    assert '2i WordNet comparison only' in msg['blueprint']['plan']
    assert 'possible paths' not in msg['blueprint']['plan']
    assert not cases.recent()


def test_uncertain_meaning_is_held_and_survives_restart(desk):
    cases, tick, _ = desk
    request(cases, 'Imagine the bank')
    tick()
    again = jc.JeremyCases(cases.path, cases.clock)
    msg, = cur.messages(again, before=999)
    assert msg['interpretation']['dictionary'][0]['noun_senses'] > 1
    assert msg['interpretation']['disposition'] == 'hold'
    assert '?' not in msg['text'] and 'blueprint' not in msg
    assert not again.recent()


def test_missing_dictionary_never_grants_a_decision(desk, tmp_path, monkeypatch):
    from modules import twoi_wordnet
    monkeypatch.setattr(twoi_wordnet, 'ROOT', tmp_path)
    cases, tick, _ = desk
    request(cases, 'For example, the bank')
    tick()
    msg, = cur.messages(cases)
    assert msg['interpretation']['lookup_incomplete']
    assert 'blueprint' not in msg


def test_more_than_one_dictionary_candidate(desk):
    cases, tick, _ = desk
    for title in ('Origin -> Car', 'Automobile -> Target', 'Origin -> Sofa', 'Couch -> Target'):
        cur.shelve(cases, title, 'passive')
    request(cases, 'Origin -> Target')
    tick()
    msg, = cur.messages(cases)
    d = msg['interpretation']
    assert {c['left'] for c in [d['comparison'], *d['alternatives']]} == {'Sofa','Car'}
    assert msg['blueprint']['plan'].count('2i WordNet comparison only') == 2
