"""Real timer and authenticated private plan without a browser dependency."""
import secrets
import time

import httpx
import pytest

from tests.test_two_player_world import api, host


@pytest.fixture(scope="module")
def owner_host(host):
    base, _, _ = host
    password = secrets.token_urlsafe(18)
    setup = httpx.post(base + '/api/auth/setup', json={
        'username': 'studio-owner', 'password': password, 'confirm_password': password}, timeout=15)
    assert setup.status_code == 201

    def owner(method, route, **kw):
        return api(base, method, '/api/cricket/jeremy/' + route, 'studio-owner', 'owner', **kw)

    return base, owner


def test_substitution_reaches_private_owner_without_dispatch(owner_host):
    base, owner = owner_host
    title = 'Dialogue drops out while music plays'
    assert owner('POST', 'curiosity', json={'project': title, 'lane': 'passive'}).is_success
    row = next(r for r in owner('GET', 'curiosity?offset=0').json()['entries'] if r['situation'] == title)
    assert owner('POST', 'blueprints', json={'project_id': row['id'], 'version': row['version']}).is_success
    deadline = time.monotonic() + 73
    while time.monotonic() < deadline:
        messages = owner('GET', 'findings').json()['messages']
        msg = next((m for m in messages if title in m['text']), None)
        if msg:
            break
        time.sleep(1)
    assert msg
    plan = msg['blueprint']
    assert plan['state'] == 'pending'
    assert 'Thought experiment only' in plan['plan']
    assert plan['plan'].count('neutral channel passes') == 2
    assert 'same dialogue settings' in plan['plan'] and 'same music settings' in plan['plan']
    assert api(base, 'GET', '/api/cricket/jeremy/findings', 'guest-one', 'guest').status_code == 403
    assert owner('POST', 'blueprints', json={'id': msg['id'], 'revision': plan['revision'],
                                          'decision': 'build'}).status_code == 400


def test_new_route_is_a_private_question(owner_host):
    base, owner = owner_host
    title = 'Kiln feeds Exhibit'
    for label in ('Kiln -> Glaze', 'Glaze hands off to Exhibit', title):
        assert owner('POST', 'curiosity', json={'project': label, 'lane': 'passive'}).is_success
    entry = next(r for r in owner('GET', 'curiosity?offset=0').json()['entries'] if r['situation'] == title)
    assert owner('POST', 'blueprints', json={'project_id': entry['id'], 'version': entry['version']}).is_success
    deadline = time.monotonic() + 73
    while time.monotonic() < deadline:
        messages = owner('GET', 'findings').json()['messages']
        msg = next((m for m in messages if title in m['text']), None)
        if msg:
            break
        time.sleep(1)
    assert msg
    plan = msg['blueprint']
    assert plan['state'] == 'pending'
    assert 'Kiln → Glaze → Exhibit' in plan['pitch']
    assert 'Can Exhibit accept and use what Glaze supplies?' in plan['plan']
    assert 'Glaze' not in plan['plan'].split('Thought experiment only')[0]
    assert api(base, 'GET', '/api/cricket/jeremy/findings', 'guest-one', 'guest').status_code == 403


def test_example_referred_to_pub_manager(owner_host):
    base, owner = owner_host
    title = 'For example, a muted microphone'
    assert owner('POST', 'curiosity', json={'project': title, 'lane': 'passive'}).is_success
    entry = next(r for r in owner('GET', 'curiosity?offset=0').json()['entries'] if r['situation'] == title)
    assert owner('POST', 'blueprints', json={'project_id': entry['id'], 'version': entry['version']}).is_success
    deadline = time.monotonic() + 73
    while time.monotonic() < deadline:
        messages = owner('GET', 'findings').json()['messages']
        msg = next((m for m in messages if title in m['text']), None)
        if msg:
            break
        time.sleep(1)
    assert msg and 'Which part carries over' not in msg['text']
    assert msg['interpretation']['recipient'] == 'pub_manager'
    assert msg['interpretation']['disposition'] == 'hold'
    assert msg['interpretation']['original'] == title
    assert 'Which part carries over' in msg['interpretation']['question']
    assert msg['interpretation']['dictionary'][0]['word'] == 'microphone'
    assert 'blueprint' not in msg
    assert api(base, 'GET', '/api/cricket/jeremy/findings', 'former-owner', 'owner').status_code == 403
    assert title not in api(base, 'GET', '/api/cricket/jeremy/findings', 'former-owner', 'owner').text
    assert api(base, 'GET', '/api/cricket/jeremy/findings', 'guest-one', 'guest').status_code == 403


def test_possible_word_bridge(owner_host):
    base, owner = owner_host
    title = 'Origin -> Destination'
    for label in ('Origin -> Sofa', 'Couch -> Destination', title):
        assert owner('POST', 'curiosity', json={'project': label, 'lane': 'passive'}).is_success
    entry = next(r for r in owner('GET', 'curiosity?offset=0').json()['entries'] if r['situation'] == title)
    assert owner('POST', 'blueprints', json={'project_id': entry['id'], 'version': entry['version']}).is_success
    deadline = time.monotonic() + 73
    while time.monotonic() < deadline:
        messages = owner('GET', 'findings').json()['messages']
        msg = next((m for m in messages if title in m['text']), None)
        if msg:
            break
        time.sleep(1)
    assert msg
    assert msg['interpretation']['disposition'] == 'compare_only'
    assert '2i WordNet comparison only' in msg['blueprint']['plan']
    assert msg['blueprint']['state'] == 'pending'
