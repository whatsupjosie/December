"""The Alpha (Jouel) avatar through the real pages: forged and saved in the Avatar Foundry, then worn in Pub World.

Written 2026-12-15 by Claude when row 11 (gpt/fix-avatar-foundry-alpha-glb) was combined with main-assembly's
Foundry (Energy Sphere, Character Art, library) and Pub World renderer (live pose, voice, framing). Before this,
no browser test loaded an Alpha on either page.
"""
from __future__ import annotations

import pytest

from test_dressing_switch import offline_fonts  # noqa: F401  (fixture: the test host has no internet for fonts)


@pytest.fixture
def signed_in(page, context, live_host):
    import json
    context.add_init_script('sessionStorage.setItem("pubcast_token",'+json.dumps(live_host['account']['access_token'])+');')
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    yield page, errors
    assert not errors, errors


def test_alpha_is_forged_in_the_foundry_and_worn_in_pub_world(offline_fonts, signed_in, live_host):
    page, errors = signed_in
    page.goto(live_host['url']+'/static/avatar_foundry.html')
    # both builds of the gold-sphere design are on the page together
    page.wait_for_selector('#alphaFoundry')
    assert page.locator('#saveAvatarButton').count() == 1
    assert page.locator('#alphaForge').count() == 1

    page.locator('#alphaForge').click()
    page.wait_for_function('document.querySelector("#alphaSaveStatus").textContent.startsWith("Saved to your avatar library")',
                           timeout=60000)
    wear = page.locator('#alphaWear').get_attribute('href')
    assert wear.startswith('/walk?') and 'avatar_id=' in wear
    avatar_id = wear.split('avatar_id=')[1].split('&')[0]

    page.goto(live_host['url']+wear)
    page.wait_for_function('document.documentElement.dataset.ready === "1"', timeout=60000)
    # the character you walk as (the checked radio button) puts on the saved Alpha
    page.wait_for_function('''() => { const c = document.querySelector("input[name=char]:checked")?.value;
        return !!(c && window.PubCastGLB?.info(c)?.alpha) }''', timeout=60000)
    result = page.evaluate('''() => {
        const G = window.PubCastGLB;
        const id = document.querySelector("input[name=char]:checked").value;
        const a = G.info(id).alpha;
        const ok = G.applyActorPerformance(id, {version: 1, performer_id: id,
            weights: {happy: .6, laugh: 0, surprised: 0, neutral: .4, sad: 0}, requested_gesture: "wave",
            affect_trajectory: {event_id: "e1"}});
        const bad = G.applyActorPerformance(id, {version: 1, performer_id: id, weights: {happy: .9, laugh: .9, surprised: 0, neutral: 0, sad: 0}});
        return {id, diameter: a.diameter, ok, bad, cleared: G.clearActorPerformance(id),
                live: typeof G.liveCapabilities, frame: typeof G.setLiveFrame, error: G.state.lastError || ""};
    }''')
    assert result['ok'] is True and result['bad'] is False and result['cleared'] is True, result
    assert 12 <= result['diameter'] <= 36, result
    # main-assembly's live webcam pose is still offered beside Alpha's performance cues
    assert result['live'] == 'function' and result['frame'] == 'function', result
    assert not result['error'], result
    assert avatar_id
