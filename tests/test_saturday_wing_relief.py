"""Exercise the Saturday donor's seated wing relief on the mounted host."""
from tests.host_lifespan_helpers import run_isolated_host


def test_wing_relief_real_proposal_and_persistence(tmp_path):
    run_isolated_host(r'''
import os
import math
import copy
from fastapi.testclient import TestClient
from modules.auth import create_access_token
from modules.avatar_likeness.gltf_io import read_glb
import main
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
headers = {'Authorization': 'Bearer ' + create_access_token({'sub': 'director', 'role': 'mod'})}
viewer = {'Authorization': 'Bearer ' + create_access_token({'sub': 'viewer', 'role': 'viewer'})}
base = dict(patch_kind='adaptive_extension',scene_id='pubworld_stage',performer_id='Manny',
            object_id='chair-a',object_type='chair',performer_height=2.4,
            prop_height=.38,prop_width=1.10,prop_depth=.46)
propose = '/api/visual-patch/propose'
approve = '/api/visual-patch/approve'
listing = '/api/pubworld/props?scene_id=pubworld_stage'
def coords(blocks):
    return {(b['x'], b['y'], b['z']) for b in blocks}
with TestClient(main.app) as client:
    ordinary = client.post(propose,json=base,headers=headers).json()
    request = dict(base,wing_clearance=True)
    response = client.post(propose,json=request,headers=headers)
    assert response.status_code == 200, response.text
    wing = response.json()
    proposal = wing['proposal']
    zones = proposal['clearance_zones']
    assert [zone['kind'] for zone in zones] == ['wing_clearance_l','wing_clearance_r']
    assert proposal['preserve_original_asset'] is True
    assert proposal['voxel_patch']['subtractive_cutouts'] == zones
    full, carved = coords(ordinary['preview']['blocks']), coords(wing['preview']['blocks'])
    assert carved and carved < full
    x,y,z = proposal['voxel_patch']['dimensions']
    removed = full - carved
    voxel_size = proposal['voxel_patch']['voxel_size']
    measures = zones[0]['dimensions_meters']
    w,h,d = (math.ceil(measures[key]/voxel_size) for key in ('width','height','depth'))
    assert removed == {(a,b,c) for a,b,c in full if (a < w or a >= x-w) and b < h and c < d}
    assert (0,0,0) in removed and (x-1,0,0) in removed
    assert (x//2,0,0) in carved and (0,0,z-1) in carved and (x-1,0,z-1) in carved
    assert all((x-1-a,b,c) in removed for a,b,c in removed)
    too_narrow = client.post(propose,json=dict(request,prop_width=.46),headers=headers).json()
    assert too_narrow['proposal'] is None and 'overlap' in too_narrow['message'].lower()
    both = client.post(propose,json=dict(request,tail_clearance=True),headers=headers).json()
    assert {zone['kind'] for zone in both['proposal']['clearance_zones']} == {'tail_clearance','wing_clearance_l','wing_clearance_r'}
    assert coords(both['preview']['blocks']) < carved
    assert client.post(propose,json=request,headers=viewer).status_code == 403
    assert client.post(propose,json=dict(request,object_type='desk'),headers=headers).status_code == 422
    assert client.post(propose,json=dict(request,wing_clearance='false'),headers=headers).status_code == 422
    assert client.get(listing,headers=headers).json()['props'] == []
    approval = {k:wing[k] for k in ('scene_id','patch_kind','proposal','label')}
    assert client.post(approve,json=approval,headers=headers).status_code == 400
    approval['approval'] = {'state':'approved'}
    bad = copy.deepcopy(approval)
    bad['proposal']['voxel_patch']['subtractive_cutouts'][0]['dimensions_meters']['width'] = 8
    denied = client.post(approve,json=bad,headers=headers)
    assert denied.status_code == 400 and 'overlap' in denied.text.lower()
    assert client.get(listing,headers=headers).json()['props'] == []
    saved = client.post(approve,json=approval,headers=headers)
    assert saved.status_code == 200, saved.text
    prop = saved.json()['prop']
    assert coords(prop['blocks']) == carved
    assert prop['variants'][0]['subtractive_cutouts'] == zones
    glb = client.get('/api/studio25d/voxel-props/assets/'+prop['prop_id']+'/glb',headers=headers)
    assert glb.status_code == 200, glb.text[:300]
    model, binary = read_glb(glb.content)
    accessor = model['meshes'][0]['primitives'][0]['attributes']['POSITION']
    assert model['accessors'][accessor]['count'] == len(carved)*36
    assert 'name="wing_clearance"' in client.get('/pubworld-stage',headers=headers).text
    assert 'body.wing_clearance' in client.get('/static/pubworld_visual_patch.js',headers=headers).text
with TestClient(main.app) as client:
    rows = client.get(listing,headers=headers).json()['props']
    assert len(rows) == 1 and coords(rows[0]['blocks']) == carved
''', tmp_path)
