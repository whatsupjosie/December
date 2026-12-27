"""Use real signed-in controls, then inspect the next private turn over HTTP."""
import os
from pathlib import Path
import pytest
import httpx
from tests.test_pubpartner_menus_browser import reach, sync_api


def test_save_correct_withdraw(reach):
    base, token = reach
    headers = {'Authorization': 'Bearer ' + token}
    with sync_api.sync_playwright() as pw:
        if not os.getenv('PUBCAST_TEST_CHROMIUM') and not Path(pw.chromium.executable_path).is_file():
            pytest.skip('Chromium unavailable')
        browser = pw.chromium.launch(executable_path=os.getenv('PUBCAST_TEST_CHROMIUM'),
                                     args=['--no-sandbox'])
        try:
            page = browser.new_page(viewport={'width': 1440, 'height': 1000})
            page.add_init_script("sessionStorage.setItem('pubcast_token', %r); sessionStorage.setItem('pubcast_user', JSON.stringify({username:'josie-check',user_id:'josie-check',role:'owner'}));" % token)
            page.goto(base + '/pubpartner')
            page.wait_for_function("document.getElementById('authGate').hidden")
            page.set_default_timeout(6000)
            page.click('[data-menu=settings]')
            page.get_by_text('Friend and provider setup', exact=True).click()
            for line, expected in [('Finch can mean a private boat', 'private boat'),
                                   ('Finch can mean a nickname', 'nickname'), ('forget Finch', '')]:
                page.fill('#guidance', line)
                with page.expect_response(lambda r: r.url.endswith('/api/pubpartner/guidance')
                                          and r.request.method == 'POST') as saved:
                    page.click('#savePersonalMeanings')
                assert saved.value.ok, saved.value.text()
                response = httpx.post(base + '/api/pubpartner/turns/live', headers=headers, timeout=15,
                    json=dict(message='Finch', session_id='test', room_id='phone', friend='alex',
                              project_id='pubpartner', allow_fallback=False, provider={'provider':'mock'}))
                assert response.is_success, response.text
                turn = response.json()
                assert turn['ok'] and turn['provider_result']['provider'] == 'mock'
                assert turn['fcp1']['msg']['text'] == 'Finch'
                assert turn['meaning_state']['ambiguity_remaining'] == bool(expected)
                for item in ('private boat', 'nickname'):
                    assert (item in turn['llm_prompt_json']) == (item == expected)
        finally:
            browser.close()
