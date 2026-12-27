"""Real mounted private-line and Cadet delivery must not share receipts."""
import sqlite3

import pytest

from tests.host_lifespan_helpers import run_isolated_host
from modules.jeremy_queue import JeremyIntake


def test_mounted_collision_both_arrival_orders(tmp_path):
    run_isolated_host(r'''
import os
os.environ['PUBCAST_ENFORCE_AUTH']='1'
os.environ['PUBCAST_ENABLE_RUST_CAMERA_CONTROL']='0'
os.environ['PUBCAST_AUTO_START_RUST_RENDERER']='0'
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules.cricket_line import MIN_GAP
from modules.jeremy_queue import JeremyIntake
import main, time
owner={'Authorization':'Bearer '+create_access_token({'sub':'receipt-owner','role':'owner'})}
with TestClient(main.app) as client:
    def request():
        r=client.post('/api/cricket/reports',headers=owner,json={'kind':'jeremy','text':'The character forgot the cue.'})
        assert r.status_code==200,r.text
        assert r.json()['routed']=='jeremy',r.text
        return r.json()['report']['id']
    def rows(rid):
        return [i for i in main.jeremy_intake.items() if i['report_id']==rid and i['sender']=='jeremy_cricket']
    rid=request()
    private=rows(rid)[0]
    subject='Cadet camera could not finish an order'
    client.portal.call(main._cadet_to_jeremy,rid,subject,'Camera order failed')
    pair=rows(rid)
    assert len(pair)==2,pair
    cadet=next(i for i in pair if i['subject']==subject)
    assert cadet['id']!=private['id']
    assert main.jeremy_cases.find('intake',cadet['id']) is not None
    assert not main.jeremy_cases.find('intake',cadet['id'])['led_from']
    assert main.jeremy_intake.get(private['id'])['summary']==private['summary']
    main.jeremy_intake.done(cadet['id'],'owner','Reviewed camera order')
    client.portal.call(main._cadet_to_jeremy,rid,subject,'Camera order failed')
    assert len(rows(rid))==2
    reopened=JeremyIntake(main.jeremy_intake.path)
    assert reopened.get(cadet['id'])['status']=='done'
    assert reopened.get(private['id'])['status']=='waiting'
    assert [r['source'] for r in reopened.get(cadet['id'])['reports']]==['jeremy_cricket.cadet']
    assert [r['source'] for r in reopened.get(private['id'])['reports']]==['jeremy_cricket.request']
    # Reverse arrival: the real Cadet callback is first, followed by the
    # production intake producer's actual namespace (tested through the HTTP
    # route above). A closed Cadet must not suppress a private request.
    reverse='synthetic-reverse-order'
    client.portal.call(main._cadet_to_jeremy,reverse,subject,'Second camera order failed')
    # The first Cadet was closed, so the new order has its own item.
    first=rows(reverse)[0]
    main.jeremy_intake.done(first['id'],'owner','Reviewed second order')
    second=main.jeremy_intake.raise_item('jeremy_cricket','request '+reverse,'important','Private request',reverse,report_source='jeremy_cricket.request')
    assert second['new'] and second['id']!=first['id']
    assert main.jeremy_intake.get(first['id'])['status']=='done'
''', tmp_path, timeout=100)


def test_legacy_receipts_preserved_and_replayed_without_cross_source_merge(tmp_path):
    db=tmp_path/'queue.db'
    q=JeremyIntake(db)
    rid='old-id'
    old=q.raise_item('jeremy_cricket','request '+rid,'important','Old private receipt',rid)
    q.done(old['id'],'owner','Reviewed')
    # Restore the exact previous schema shape, with its original receipt and row.
    with sqlite3.connect(db) as conn:
        conn.execute('ALTER TABLE intake DROP COLUMN report_source')
    q=JeremyIntake(db)
    cadet=q.raise_item('jeremy_cricket','Cadet camera could not finish an order','important','New order',rid,report_source='jeremy_cricket.cadet')
    assert cadet['new'] and cadet['id']!=old['id']
    replay=q.raise_item('jeremy_cricket','request '+rid,'important','Old private receipt',rid,report_source='jeremy_cricket.request')
    assert replay['id']==old['id'] and replay['status']=='done' and not replay['new']
    q=JeremyIntake(db)
    assert q.get(old['id'])['reports']==old['reports']
    assert q.get(cadet['id'])['reports'][0]['source']=='jeremy_cricket.cadet'
    assert q.raise_item('jeremy_cricket','request '+rid,'important','Old private receipt',rid,report_source='jeremy_cricket.request')['id']==old['id']


def test_legacy_waiting_cadet_replays_without_absorbing_private_request(tmp_path):
    q=JeremyIntake(tmp_path/'queue.db')
    subject='Cadet camera could not finish an order'
    ref='shared'
    old=q.raise_item('jeremy_cricket',subject,'important','Order failed',ref)
    private=q.raise_item('jeremy_cricket','request '+ref,'critical','Private problem',ref,report_source='jeremy_cricket.request')
    replay=q.raise_item('jeremy_cricket',subject,'important','Order failed',ref,report_source='jeremy_cricket.cadet')
    assert private['new'] and private['id']!=old['id']
    assert replay['id']==old['id'] and replay['times']==2
    assert replay['reports']==old['reports']
    assert q.get(private['id'])['summary']=='Private problem'
    # No subject-based merger across known and unknown sources. New reports
    # share a waiting item only inside the same explicitly qualified namespace.
    first=q.raise_item('jeremy_cricket',subject,'important','New order','second',report_source='jeremy_cricket.cadet')
    later=q.raise_item('jeremy_cricket',subject,'important','Another order','third',report_source='jeremy_cricket.cadet')
    assert first['id']!=old['id'] and later['id']==first['id']
    assert {r['ref'] for r in later['reports']}=={'second','third'}
    q=JeremyIntake(q.path)
    assert q.get(old['id'])['reports']==old['reports']
    assert q.get(private['id'])['reports'][0]['source']=='jeremy_cricket.request'
    assert q.get(later['id'])['reports']==later['reports']
    with pytest.raises(ValueError):
        q.raise_item('alex','request '+ref,'critical','Invalid source',ref,report_source='jeremy_cricket.request')
    with pytest.raises(ValueError):
        q.raise_item('jeremy_cricket','request '+ref,'critical','Invalid source',ref,report_source='jeremy_cricket.cadet')
