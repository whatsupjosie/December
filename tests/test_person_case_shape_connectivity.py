"""Stage-one connection of the canonical case shape to Jeremy's private case book."""
from __future__ import annotations

import json

from modules.case_shape import READER_VERSION, shape_of
from modules.jeremy_cases import RED, GREEN, manual_situation
from modules.person_cases import PersonCases, PREDICATE
from modules.pubpartner_vessel.memory import EvidenceMemory
from modules.pubpartner_vessel.store import VesselStore
from modules.pubpartner_vessel.models import Visibility


def assert_shape(payload, situation):
    expected = shape_of(situation)
    assert payload['case_shape'] == json.loads(expected.to_json())
    assert payload['case_shape_key'] == expected.key()
    assert payload['case_shape_reader'] == READER_VERSION
    assert 'when' not in payload['case_shape']


def test_private_case_writer_and_reader_share_canonical_shape(tmp_path):
    path = tmp_path / 'jeremy.pubpartner'
    store = VesselStore.create(path, display_name='Jeremy', vessel_id='jeremy')
    book = PersonCases(EvidenceMemory(store))
    situation = manual_situation('Opening the security log')
    course = 'the manual entry for opening the security log'
    tried = book.tried('private-person', situation, course, 'R-1')
    assert_shape(tried['metadata'], situation)
    assert tried['visibility'] == Visibility.PRIVATE_RELATIONSHIP.value
    result = book.result('private-person', situation, course, RED, 'R-1', 'wrote back')
    assert_shape(result, situation)
    book.result('other-person', situation, course, GREEN, 'R-2', 'closed it')
    reopened = EvidenceMemory(VesselStore.open(path, read_only=True))
    claims = [c for c in reopened.list_claims(subject_id='private-person') if c.predicate == PREDICATE]
    assert len(claims) == 1
    assert_shape(claims[0].metadata, situation)
    assert claims[0].visibility == Visibility.PRIVATE_RELATIONSHIP.value
    rows = PersonCases(reopened).for_person('private-person', situation)
    assert len(rows) == 1 and rows[0]['did_not'] == 1 and rows[0]['helped'] == 0
    assert_shape(rows[0], situation)
    assert PersonCases(reopened).for_person('unrelated-person') == []
    assert 'private-person' not in json.dumps(rows[0]['case_shape'])
    with store.transaction() as db:
        events = db.execute('SELECT event_type, metadata_json, visibility FROM memory_events WHERE subject_id=?', ('private-person',)).fetchall()
        assert {e['event_type'] for e in events} == {'case_try', 'case_result'}
        for e in events:
            assert_shape(json.loads(e['metadata_json']), situation)
            assert e['visibility'] == Visibility.PRIVATE_RELATIONSHIP.value


def test_legacy_claim_read_projects_shape_without_mutating_history(tmp_path):
    path = tmp_path / 'jeremy.pubpartner'
    store = VesselStore.create(path, display_name='Jeremy', vessel_id='jeremy')
    mem = EvidenceMemory(store)
    situation = manual_situation('Recording a take')
    course = 'recording instructions'
    event = mem.record_event(actor_id='jeremy_cricket', subject_id='p', event_type='case_result', content='worked', source_kind='case', source_ref='legacy:result:green')
    claim = mem.propose_claim(event_id=event.event_id, subject_id='p', predicate=PREDICATE,
        value={'situation':situation,'course':course}, claim_type='case', metadata={'kept_by':'jeremy_cricket'})
    assert_shape(PersonCases(mem).for_person('p')[0], situation)
    assert mem.list_claims(subject_id='p')[0].metadata == claim.metadata == {'kept_by':'jeremy_cricket'}
    assert store.verify_audit()['ok']


def test_live_cricket_manual_outcome_reaches_private_case_shape(tmp_path):
    """The existing authenticated Cricket path writes both records; no injected case store."""
    from tests.host_lifespan_helpers import run_isolated_host

    run_isolated_host(r'''
import json, os
os.environ['PUBCAST_ENFORCE_AUTH']='1'
os.environ['PUBCAST_ENABLE_RUST_CAMERA_CONTROL']='0'
os.environ['PUBCAST_AUTO_START_RUST_RENDERER']='0'
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules.case_shape import shape_of, READER_VERSION
from modules.jeremy_cases import manual_situation
from modules.person_cases import PREDICATE, PersonCases
from modules.pubpartner_vessel.memory import EvidenceMemory
from modules.pubpartner_vessel.store import VesselStore
import main
owner={'Authorization':'Bearer '+create_access_token({'sub':'shape-owner','role':'owner'})}
user={'Authorization':'Bearer '+create_access_token({'sub':'shape-guest','role':'guest'})}
other={'Authorization':'Bearer '+create_access_token({'sub':'shape-other','role':'guest'})}
with TestClient(main.app) as client:
    for name in ('shape-guest','shape-other'):
        r=client.post('/api/pubworld/doors/invite', headers=owner,
                      json={'door':'_place','user_id':name,'invited':True})
        assert r.status_code==200,r.text
    r=client.post('/api/cricket/reports',headers=user,json={'kind':'help','text':'How do I freeze someone?'})
    assert r.status_code==200,r.text
    assert r.json()['manual']=='Freezing someone',r.text
    rid=r.json()['report']['id']
    r=client.post(f'/api/cricket/reports/{rid}/messages',headers=other,json={'text':'unrelated'})
    assert r.status_code==404,r.text
    r=client.post(f'/api/cricket/reports/{rid}/messages',headers=user,
                  json={'text':'That button is not there for me. private-sentinel-7d5e'})
    assert r.status_code==200,r.text
    situation=manual_situation('Freezing someone')
    expected=shape_of(situation)
    path=main.DATA_DIR/'pubpartner'/'vessels'/'jeremy.pubpartner'
    book=PersonCases(EvidenceMemory(VesselStore.open(path, read_only=True)))
    rows=book.for_person('shape-guest', situation)
    assert len(rows)==1,rows
    row=rows[0]
    assert row['did_not']==1 and row['helped']==0,row
    assert row['case_shape']==json.loads(expected.to_json()),row
    assert row['case_shape_key']==expected.key() and row['case_shape_reader']==READER_VERSION,row
    assert 'private-sentinel' not in json.dumps(row['case_shape'])
    assert book.for_person('shape-other')==[]
    claims=[c for c in book.memory.list_claims(subject_id='shape-guest') if c.predicate==PREDICATE]
    assert claims[0].visibility=='private_relationship'
    assert claims[0].metadata['case_shape_key']==expected.key()
    assert main.person_cases.for_person('shape-guest',situation)==rows
''', tmp_path, timeout=90)
