"""Exercise the shipped PubPartner page and standalone authenticated host.

The test account and model response are synthetic; no owner data or actual
language model is involved. Browser sandbox stays enabled.
"""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_system_calibration_review_clicks_deliver_to_scorecard(tmp_path):
    playwright = pytest.importorskip('playwright.sync_api')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    env = {k:v for k,v in os.environ.items() if k not in ('PUBCAST_JWT_SECRET','PUBCAST_DATA_DIR','PUBPARTNER_DATA_DIR')}
    env.update(PUBCAST_ENFORCE_AUTH='1', PUBCAST_DATA_DIR=str(tmp_path), PUBPARTNER_DATA_DIR=str(tmp_path),
               PUBCAST_ALLOWED_ORIGINS=f'http://127.0.0.1:{port}', PUBPARTNER_ONLY='1')
    base = f'http://127.0.0.1:{port}'
    with (tmp_path/'host.log').open('w', encoding='utf-8') as log:
        host = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'pubpartner_app:app', '--host','127.0.0.1','--port',str(port)], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            with httpx.Client(base_url=base,timeout=15) as client:
                deadline=time.monotonic()+45
                while time.monotonic()<deadline:
                    assert host.poll() is None, (tmp_path/'host.log').read_text()[-3000:]
                    try:
                        if client.get('/api/auth/status',timeout=.5).status_code==200: break
                    except httpx.RequestError: pass
                    time.sleep(.25)
                else: pytest.fail('standalone host did not initialize')
                password=secrets.token_urlsafe(20)
                result=client.post('/api/auth/setup',json={'username':'calibration-fixture','password':password,'confirm_password':password})
                assert result.status_code==201, result.text
                token=result.json()['access_token']
                headers={'Authorization':'Bearer '+token}
                r=client.post('/api/pubpartner/turns/live',headers=headers,json={'friend':'alex','message':'Can you check the camera?','session_id':'fixture','room_id':'phone','provider':{'provider':'mock'}})
                assert r.status_code==200,r.text
                turn=r.json(); assert turn['eq_perception']['prediction_id']
                reference={'session_id':'fixture','source_id':turn['source']['id'],'turn_id':turn['turn_id']}
                r=client.post('/api/pubpartner/calibration/interviews',headers=headers,json={'partner_id':'alex','mode':'system'}); assert r.status_code==200,r.text
                interview=r.json()['id']; path='/api/pubpartner/calibration/interviews/'+interview
                q=client.post(path+'/events',headers=headers,json={'action':'main_question','text':'How did the reply come across?', 'evidence':reference}).json()['questions'][0]['id']
                assert client.post(path+'/events',headers=headers,json={'action':'answer','question_id':q,'text':'I have a specific observation about that reply.', 'evidence':reference}).status_code==200
                assert client.post(path+'/finish',headers=headers,json={}).status_code==200
                with playwright.sync_playwright() as p:
                    try:
                        browser=p.chromium.launch(executable_path=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE'), chromium_sandbox=True, timeout=10000)
                    except Exception as exc:
                        pytest.skip('Chromium launch unavailable: '+str(exc)[:500])
                    try:
                        page=browser.new_page(viewport={'width':1440,'height':1000})
                        page.add_init_script('sessionStorage.setItem("pubcast_token", '+json.dumps(token)+'); sessionStorage.setItem("pubcast_user", JSON.stringify({username:"calibration-fixture", user_id:"calibration-fixture",role:"owner"}));')
                        page.goto(base+'/pubpartner',wait_until='domcontentloaded',timeout=20000)
                        page.wait_for_function("document.getElementById('authGate').hidden",timeout=20000)
                        page.click('[data-menu=memory]')
                        page.click('#openCalibrationMenu')
                        page.wait_for_function("document.getElementById('calibrationResumeList').options.length > 1",timeout=12000)
                        page.select_option('#calibrationResumeList', interview)
                        page.click('#calibrationResume')
                        page.wait_for_selector('#calibrationSystemFeedback:visible')
                        page.click('#calibrationLoadSystemFeedback')
                        page.wait_for_selector('#calibrationSystemFeedbackReview:visible')
                        assert page.locator('#calibrationSystemFeedbackReply').text_content()==turn['friend_response'][:600]
                        assert page.locator('#calibrationSystemFeedbackAnswer').text_content()=='I have a specific observation about that reply.'
                        assert page.locator('#calibrationApproveSystemFeedback').is_disabled()
                        page.check('#calibrationSystemFeedbackChoices input[value="may_read_as_curt"]')
                        page.check('#calibrationSystemFeedbackConfirmed')
                        with page.expect_response(lambda x:x.url.endswith('/perception-feedback') and x.request.method=='POST') as response:
                            page.click('#calibrationApproveSystemFeedback')
                        assert response.value.status==200, response.value.text()
                        page.get_by_text('Your approved observations were recorded for this reply.',exact=True).wait_for()
                        card=client.get('/api/pubpartner/eq-observation/summary',headers=headers).json()['scorecards']['perception']
                        assert card and card==response.value.json()['perception_scorecard']
                        page.click('#calibrationLoadSystemFeedback')
                        page.get_by_text('This reply already has approved perception feedback.',exact=True).wait_for()
                    finally:
                        browser.close()
        finally:
            host.terminate()
            try: host.wait(15)
            except subprocess.TimeoutExpired:
                host.kill(); host.wait(5)
