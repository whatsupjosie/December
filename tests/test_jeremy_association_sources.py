"""Regression: a shared textual identifier is not a shared source or case.

Use the production lifespan, authenticated Cricket routes, actual SQLite stores,
and the real first-look callbacks used by the Cadet and E-Pete producers.
Synthetic identifier collisions are deliberate regression inputs, not normal IDs.
"""
from tests.host_lifespan_helpers import run_isolated_host


def test_first_look_links_only_a_verified_cricket_request(tmp_path):
    run_isolated_host(r'''
import os
import time
import logging
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
os.environ['PUBCAST_ENABLE_RUST_CAMERA_CONTROL'] = '0'
os.environ['PUBCAST_AUTO_START_RUST_RENDERER'] = '0'
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules.cricket_line import MIN_GAP
import main

owner = {'Authorization':'Bearer '+create_access_token({'sub':'trail-owner','role':'owner'})}
assertions = []
class Capture(logging.Handler):
    def emit(self, record):
        if record.getMessage().startswith('What led to Jeremy'):
            assertions.append('unexpected lookup failure: ' + record.getMessage())
observer = Capture()
main.logger.addHandler(observer)

def check(condition, description):
    if not condition:
        assertions.append(description)

with TestClient(main.app) as client:
    # A genuine user's manual request, with an actual failed outcome.
    r = client.post('/api/cricket/reports',headers=owner,json={'kind':'help','text':'How do I freeze someone?'})
    assert r.status_code == 200, r.text
    assert r.json()['manual'] == 'Freezing someone', r.text
    rid = r.json()['report']['id']
    r = client.post('/api/cricket/reports/'+rid+'/messages', headers=owner, json={'text':'still stuck'})
    assert r.status_code == 200, r.text
    first = main.jeremy_cases.find('cricket',rid)
    assert first and first['tries'][-1]['result'] == 'red', first

    def case_for(sender, ref):
        matching = [i for i in main.jeremy_intake.waiting() if i['sender']==sender and i['report_id']==ref]
        assert len(matching)==1, matching
        row=main.jeremy_cases.find('intake',matching[0]['id'])
        assert row and row['reports'], row
        return row

    # Same spelling, different producer. The real callback must retain the
    # E-Pete observation but must never attach the person's unrelated request.
    async def e_pete_collision():
        return await main._e_pete_to_jeremy('renderer diagnostics','important','controlled collision',report_id=rid)
    assert client.portal.call(e_pete_collision)
    check(not case_for('e_pete',rid)['led_from'], 'E-Pete report inherited a private Cricket case')
    client.portal.call(main._cadet_to_jeremy,rid,'Cadet camera could not finish an order','controlled collision')
    check(not case_for('jeremy_cricket',rid)['led_from'], 'Cadet order inherited a private Cricket case')
    async def e_pete_missing():
        return await main._e_pete_to_jeremy('other diagnostics','important','another observation',report_id='not-a-cricket-report')
    assert client.portal.call(e_pete_missing)
    check(not case_for('e_pete','not-a-cricket-report')['led_from'],'missing non-Cricket reference was linked')
    # A source-shaped receipt without the referenced private report is not a
    # valid association, even if an orphan case with that ID exists.
    orphan='C-0123456789ab'
    main.jeremy_cases.open_case('cricket',orphan,'orphaned synthetic case')
    row=main.jeremy_intake.raise_item('jeremy_cricket','request '+orphan,'important','controlled missing report',orphan)
    client.portal.call(main._jeremy_first_look,row)
    check(not case_for('jeremy_cricket',orphan)['led_from'],'orphan Cricket case accepted without the original report')

    time.sleep(MIN_GAP+.05)
    crash=client.post('/api/cricket/reports',headers=owner,json={'kind':'help','text':'the studio crashed again, everything froze'})
    assert crash.status_code==200, crash.text
    assert crash.json()['routed']=='jeremy', crash.text
    later=case_for('jeremy_cricket',crash.json()['report']['id'])
    check(later['led_from']==first['id'],'genuine same-user failed manual trail was lost')
    # A genuine Cricket case and the source receipts remain on disk unchanged.
    assert main.jeremy_cases.find('cricket',rid)['tries']==first['tries']
    owner_view=client.get('/api/cricket/jeremy',headers=owner)
    assert owner_view.status_code==200,owner_view.text
    assert any(i['id']==later['ref'] for i in owner_view.json()['items'])
    other={'Authorization':'Bearer '+create_access_token({'sub':'other','role':'guest'})}
    assert client.get('/api/cricket/jeremy',headers=other).status_code==403
    assert not assertions, assertions
main.logger.removeHandler(observer)
''', tmp_path, timeout=100)
