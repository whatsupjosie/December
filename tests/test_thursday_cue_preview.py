"""Recovered Thursday poses must travel through the actual live camera view."""
import math
import shutil
import time

import httpx
import pytest

from tests.test_camera_avatar_live import view_client, host, CAM, _fetch_frame, _avatar_mask


def test_formal_bow_preview_uses_host_clock_and_canonical_bones(view_client):
    client, cameras, clock = view_client
    path = '/api/camera-view/state/cam_a?avatar=manny&cue=bow_formal'
    clock['t'] = 0.0
    start = client.get(path)
    assert start.status_code == 200
    first = start.json()
    assert first['motion']['source'] == 'thursday_cue_preview'
    assert first['motion']['cue'] == 'bow_formal'
    assert first['motion']['avatar_id'] == 'manny'
    assert first['motion']['bones']['spine']['rotation'] == [0, 0, 0]
    clock['t'] = 0.9
    peak = client.get(path).json()
    assert peak['pose'] == first['pose']
    assert peak['motion']['bones']['spine']['rotation'][0] == pytest.approx(35)
    assert peak['motion']['bones']['head']['rotation'][0] == pytest.approx(math.degrees(2*math.atan2(.20,.98)))
    assert 'left_arm' in peak['motion']['bones'] and 'upperarm_l' not in peak['motion']['bones']
    assert 'root' not in peak['motion']['bones']
    clock['t'] = 1.8
    assert client.get(path).json()['motion']['bones'] == first['motion']['bones']


def test_preview_rejects_unrecovered_cues_and_does_not_replace_demo(view_client):
    client, _, clock = view_client
    path = '/api/camera-view/state/cam_a?avatar=manny'
    assert client.get(path + '&cue=carry_heavy_strain').status_code == 400
    assert client.get(path + '&cue=unknown').status_code == 400
    assert client.get(path).json()['motion']['source'] == 'demo_performer'
    clock['t'] = 1.0
    left = client.get(path + '&cue=dance_neon_sway').json()['motion']
    clock['t'] = 3.0
    right = client.get(path + '&cue=dance_neon_sway').json()['motion']
    assert left['source'] == right['source'] == 'thursday_cue_preview'
    assert left['bones']['spine']['rotation'][2] > 5
    assert right['bones']['spine']['rotation'][2] < -5
    for motion in (left, right):
        assert all(math.isfinite(v) and abs(v) <= 35 for b in motion['bones'].values() for v in b['rotation'])


def test_recovered_cue_moves_actual_glb_and_camera_pixels(host):
    from playwright.sync_api import sync_playwright
    import numpy as np
    base, auth = host['base'], host['auth']
    camera = 'thursday_cue_camera'
    reg = httpx.post(base + '/api/cameras/register', headers=auth, timeout=10, json={
        'source_id': camera, 'name': 'Cue preview', 'location': 'studio25d', 'tags': ['studio25d'],
        'position': [0, 1.3, 4.0], 'rotation': [0, 0, 0], 'fov': 45})
    assert reg.status_code == 200, reg.text
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which('chromium') or None, args=['--no-sandbox'])
        try:
            page = browser.new_page(viewport={'width':900,'height':560})
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/login?next=%2Fstatic%2Fcamera_avatar_live.html%3Fcamera%3D' + camera + '%26cue%3Dbow_formal')
            page.fill('#loginUser', host['user'])
            page.fill('#loginPass', host['password'])
            page.click('#loginBtn')
            page.wait_for_function('window.__camView?.loaded && window.__camView?.ticks > 2', timeout=20000)
            page.wait_for_function("window.__camView.lastMotion?.cue === 'bow_formal' && window.__camView.applied > 0", timeout=10000)
            def angle():
                return page.evaluate("window.PubcastGLBMotionConsumer.bindings.get('avatar').mappedBones.get('spine').rotation.x")
            page.wait_for_function("window.PubcastGLBMotionConsumer.bindings.get('avatar')?.mappedBones.get('spine')?.rotation.x < .08", timeout=10000)
            a = angle()
            import io
            from PIL import Image
            before = Image.open(io.BytesIO(page.locator('#view').screenshot())).convert('RGB')
            page.wait_for_function("window.PubcastGLBMotionConsumer.bindings.get('avatar')?.mappedBones.get('spine')?.rotation.x > .45", timeout=10000)
            b = angle()
            after = Image.open(io.BytesIO(page.locator('#view').screenshot())).convert('RGB')
            assert b-a > .35
            assert _avatar_mask(before).sum() > 50 and _avatar_mask(after).sum() > 50
            assert np.count_nonzero(_avatar_mask(before) != _avatar_mask(after)) > 50
            assert not errors, errors
        finally:
            browser.close()


def test_host_packets_move_both_original_glb_skeletons(view_client):
    import json
    import subprocess
    from pathlib import Path
    client, _, clock = view_client
    packets = []
    for t in (0, .9, 1.8):
        clock['t'] = t
        response = client.get('/api/camera-view/state/cam_a?avatar=manny&cue=bow_formal')
        assert response.status_code == 200
        packets.append(response.json()['motion'])
    script = Path(__file__).with_name('thursday_cue_real_glb.mjs')
    result = subprocess.run(['node', str(script)], input=json.dumps(packets), text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr + result.stdout
    print(result.stdout)


def test_real_host_camera_view_registers_recovered_preview(tmp_path):
    from tests.host_lifespan_helpers import run_isolated_host
    run_isolated_host(r'''
import os
from fastapi.testclient import TestClient
import main
from modules.auth import create_access_token
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
crew = {'Authorization': 'Bearer ' + create_access_token({'sub':'crew','role':'mod'})}
with TestClient(main.app) as client:
    assert client.get('/health').status_code == 200
    path = '/api/camera-view/state/wide_shot?avatar=manny&cue=bow_formal'
    assert client.get(path).status_code == 401
    response = client.get(path, headers=crew)
    assert response.status_code == 200, response.text
    assert response.json()['motion']['cue'] == 'bow_formal'
    assert response.json()['motion']['source'] == 'thursday_cue_preview'
    assert client.get('/api/camera-view/state/wide_shot', headers=crew).json()['motion']['source'] == 'demo_performer'
    page = client.get('/static/camera_avatar_live.html', headers=crew)
    assert page.status_code == 200 and '/static/camera_avatar_live.js' in page.text
    js = client.get('/static/camera_avatar_live.js', headers=crew)
    assert js.status_code == 200 and 'query.set("cue", cue)' in js.text
''', tmp_path)
