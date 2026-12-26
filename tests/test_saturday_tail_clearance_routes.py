"""Recover Saturday's tail-clearance feature through real stage routes."""
from tests.host_lifespan_helpers import run_isolated_host


def test_tail_clearance_preview_approval_storage_and_glb(tmp_path):
    run_isolated_host(r'''
import os
from fastapi.testclient import TestClient
from modules.auth import create_access_token
from modules.avatar_likeness.gltf_io import read_glb
import main
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
headers = {'Authorization': 'Bearer ' + create_access_token({'sub': 'director', 'role': 'mod'})}
viewer = {'Authorization': 'Bearer ' + create_access_token({'sub': 'viewer', 'role': 'viewer'})}
fit = {'patch_kind':'adaptive_extension','scene_id':'pubworld_stage','performer_id':'Manny',
       'object_id':'chair-a','object_type':'chair','performer_height':2.4,
       'prop_height':.38,'prop_width':.46,'prop_depth':.46}
propose = '/api/visual-patch/propose'
approve = '/api/visual-patch/approve'
listing = '/api/pubworld/props?scene_id=pubworld_stage'
def coords(blocks):
    return {(b['x'],b['y'],b['z']) for b in blocks}
with TestClient(main.app) as client:
    ordinary = client.post(propose,json=fit,headers=headers)
    assert ordinary.status_code == 200, ordinary.text
    requested = dict(fit, tail_clearance=True)
    response = client.post(propose,json=requested,headers=headers)
    assert response.status_code == 200, response.text
    base, tail = ordinary.json(), response.json()
    assert tail['proposal']['kind'] == 'seat_build_up'
    assert tail['proposal']['preserve_original_asset'] is True
    zones = tail['proposal']['clearance_zones']
    assert len(zones) == 1 and zones[0]['kind'] == 'tail_clearance'
    assert tail['proposal']['voxel_patch']['subtractive_cutouts'] == zones
    assert base['proposal']['clearance_zones'] == []
    normal, carved = coords(base['preview']['blocks']), coords(tail['preview']['blocks'])
    assert carved and carved < normal
    removed = normal - carved
    assert any(z == 0 for x,y,z in removed)
    assert client.get(listing,headers=headers).json()['props'] == []
    assert client.post(propose,json=requested,headers=viewer).status_code == 403
    assert client.post(propose,json=dict(requested,object_type='desk'),headers=headers).status_code == 422
    assert client.post(propose,json=dict(requested,tail_clearance='false'),headers=headers).status_code == 422
    no_slot = client.post(propose,json=dict(fit,tail_clearance=False),headers=headers)
    assert no_slot.status_code == 200 and coords(no_slot.json()['preview']['blocks']) == normal
    request = {k:tail[k] for k in ('scene_id','patch_kind','proposal','label')}
    assert client.post(approve,json=request,headers=headers).status_code == 400
    request['approval'] = {'state':'approved'}
    saved = client.post(approve,json=request,headers=headers)
    assert saved.status_code == 200, saved.text
    rows = client.get(listing,headers=headers).json()['props']
    assert len(rows) == 1 and coords(rows[0]['blocks']) == carved
    assert rows[0]['variants'][0]['subtractive_cutouts'] == zones
    glb = client.get('/api/studio25d/voxel-props/assets/'+rows[0]['prop_id']+'/glb',headers=headers)
    assert glb.status_code == 200, glb.text[:300]
    model, binary = read_glb(glb.content)
    accessor = model['meshes'][0]['primitives'][0]['attributes']['POSITION']
    assert model['accessors'][accessor]['count'] == len(carved)*36
    stage = client.get('/pubworld-stage',headers=headers)
    assert 'name="tail_clearance"' in stage.text
    script = client.get('/static/pubworld_visual_patch.js',headers=headers)
    assert 'body.tail_clearance' in script.text
''', tmp_path)
