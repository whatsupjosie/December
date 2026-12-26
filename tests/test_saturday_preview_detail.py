"""Exercise the recovered adaptive fit detail policy on the mounted host."""
from pathlib import Path
import subprocess

from tests.host_lifespan_helpers import run_isolated_host


def test_adaptive_preview_detail_and_approved_save(tmp_path):
    run_isolated_host(r'''
import json
import os
from pathlib import Path
from fastapi.testclient import TestClient
from modules.auth import create_access_token
import main
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
headers = {'Authorization': 'Bearer ' + create_access_token({'sub': 'director', 'role': 'mod'})}
viewer = {'Authorization': 'Bearer ' + create_access_token({'sub': 'viewer', 'role': 'viewer'})}
base = dict(patch_kind='adaptive_extension',scene_id='pubworld_stage',performer_id='Manny',
            object_id='chair-a',object_type='chair',performer_height=2.4,
            prop_height=.38,prop_width=.46,prop_depth=.46,tail_clearance=True)
propose = '/api/visual-patch/propose'
approve = '/api/visual-patch/approve'
listing = '/api/pubworld/props?scene_id=pubworld_stage'
with TestClient(main.app) as client:
    receipts = []
    for effort in ('live', 'balanced', 'meticulous'):
        response = client.post(propose,json=dict(base,repair_effort=effort),headers=headers)
        assert response.status_code == 200, response.text
        receipt = response.json()
        proposal = receipt['proposal']
        variant = receipt['preview']['variants'][0]
        assert proposal['repair_effort']['effort'] == effort
        assert variant['repair_effort'] == proposal['repair_effort']
        assert variant['quality_assurance'] == proposal['quality_assurance']
        assert variant['approval']['state'] == 'pending'
        assert proposal['preserve_original_asset'] is True
        assert proposal['clearance_zones'][0]['kind'] == 'tail_clearance'
        assert variant['dimensions_meters'] == proposal['dimensions_meters']
        assert variant['voxel_budget'] == proposal['voxel_budget']
        receipts.append(receipt)
    sizes = [r['proposal']['voxel_patch']['voxel_size'] for r in receipts]
    assert sizes[0] > sizes[1] > sizes[2] > 0
    counts = [len(r['preview']['blocks']) for r in receipts]
    assert counts[0] < counts[1] < counts[2]
    assert receipts[0]['proposal']['quality_assurance']['requires_remeasure_before_bake'] is False
    assert all(r['proposal']['quality_assurance']['requires_remeasure_before_bake'] is True for r in receipts[1:])
    assert client.get(listing,headers=headers).json()['props'] == []
    assert client.post(propose,json=dict(base,repair_effort='invented'),headers=headers).status_code == 422
    assert client.post(propose,json=dict(base,repair_effort='balanced'),headers=viewer).status_code == 403
    default = client.post(propose,json=base,headers=headers).json()
    assert default['proposal']['voxel_patch']['voxel_size'] == sizes[0]
    desk = client.post(propose,json=dict(base,object_type='desk',tail_clearance=False,prop_height=.65,repair_effort='meticulous'),headers=headers)
    assert desk.status_code == 200 and desk.json()['proposal']['kind'] == 'surface_lift'
    assert desk.json()['proposal']['repair_effort']['effort'] == 'meticulous'
    compatible = client.post(propose,json=dict(base,prop_height=.599,prop_width=1.,prop_depth=1.,tail_clearance=False,repair_effort='balanced'),headers=headers)
    assert compatible.status_code == 200 and compatible.json()['proposal'] is None, compatible.text
    large = client.post(propose,json=dict(base,object_type='desk',tail_clearance=False,prop_width=8.,prop_depth=8.,prop_height=.1,repair_effort='meticulous'),headers=headers)
    assert large.status_code == 200, large.text
    budget = large.json()['proposal']['voxel_budget']
    assert budget['max_count'] == 240000 and budget['max_axis'] == 144
    assert budget['estimated_voxel_count'] <= budget['max_count']
    assert large.json()['proposal']['voxel_budget']['dimensions_capped'] is True
    assert 'budget capped' in large.json()['message']
    x,y,z = large.json()['proposal']['voxel_patch']['dimensions']
    assert len(large.json()['preview']['blocks']) == x*y*z - max(x-2,0)*max(y-2,0)*max(z-2,0)
    assert len(large.json()['preview']['blocks']) < 50000
    for receipt in receipts:
        request = {key:receipt[key] for key in ('scene_id','patch_kind','label','proposal')}
        assert client.post(approve,json=request,headers=headers).status_code == 400
        request['approval'] = {'state':'approved'}
        saved = client.post(approve,json=request,headers=headers)
        assert saved.status_code == 200, saved.text
        prop = saved.json()['prop']
        variant = prop['variants'][0]
        assert variant['approval']['state'] == 'approved'
        assert variant['approval']['approved_at'] > 0
        assert [(b['x'],b['y'],b['z']) for b in prop['blocks']] == [(b['x'],b['y'],b['z']) for b in receipt['preview']['blocks']]
        available = client.get('/api/studio25d/voxel-props/assets',headers=headers).json()['props']
        if variant['quality_assurance']['requires_remeasure_before_bake']:
            assert prop['prop_id'] not in {row['prop_id'] for row in available}
            place = client.put('/api/studio25d/voxel-props/news',json={'placement':{'prop_id':prop['prop_id'],'x':.5,'y':.5,'size':.1,'angle':0}},headers=headers)
            assert place.status_code == 422 and 'remeasure' in place.text.lower(), place.text
            response = client.get('/api/studio25d/voxel-props/assets/'+prop['prop_id']+'/glb',headers=headers)
            assert response.status_code == 422 and 'remeasure' in response.text.lower(), response.text[:300]
        else:
            assert prop['prop_id'] in {row['prop_id'] for row in available}
            assert client.get('/api/studio25d/voxel-props/assets/'+prop['prop_id']+'/glb',headers=headers).status_code == 200
    rows = client.get(listing,headers=headers).json()['props']
    assert len(rows) == 3 and all(p['variants'][0]['approval']['state'] == 'approved' for p in rows)
    stage = client.get('/pubworld-stage',headers=headers)
    assert 'name="repair_effort"' in stage.text
    # Pass actual HTTP receipts to the existing page's real Three.js preview consumer.
    Path(os.environ['PUBCAST_DATA_DIR'],'preview-receipts.json').write_text(json.dumps([r['preview'] for r in receipts]))
with TestClient(main.app) as client:
    again = client.get(listing,headers=headers).json()['props']
    assert again == rows
''', tmp_path)
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(['node', str(root / 'tests/test_saturday_preview_detail.cjs'),
                             str(tmp_path / 'preview-receipts.json')], cwd=root,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr + result.stdout
    print(result.stdout)
