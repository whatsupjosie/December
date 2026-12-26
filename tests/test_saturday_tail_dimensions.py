"""The actual donor's tail dimensions must determine approved voxel geometry."""
from tests.host_lifespan_helpers import run_isolated_host


def test_tail_dimensions_real_geometry_and_approval(tmp_path):
    run_isolated_host(r'''
import copy
import math
import os
from fastapi.testclient import TestClient
from modules.auth import create_access_token
from modules.avatar_likeness.gltf_io import read_glb
import main
os.environ['PUBCAST_ENFORCE_AUTH'] = '1'
headers = {'Authorization': 'Bearer ' + create_access_token({'sub': 'director', 'role': 'mod'})}
viewer = {'Authorization': 'Bearer ' + create_access_token({'sub': 'viewer', 'role': 'viewer'})}
base = dict(patch_kind='adaptive_extension',scene_id='pubworld_stage',performer_id='Manny',
            object_id='chair-tail',object_type='chair',performer_height=2.4,
            prop_height=.38,prop_width=1.10,prop_depth=.46)
propose = '/api/visual-patch/propose'
approve = '/api/visual-patch/approve'
listing = '/api/pubworld/props?scene_id=pubworld_stage'
def coords(blocks):
    return {(b['x'], b['y'], b['z']) for b in blocks}
def expected_cutout(receipt, full):
    p = receipt['proposal']
    zone = next(z for z in p['clearance_zones'] if z['kind']=='tail_clearance')
    x,y,z = p['voxel_patch']['dimensions']
    v = p['voxel_patch']['voxel_size']
    size = zone['dimensions_meters']
    w = size['width']/v
    start = math.floor((x-w)/2)
    stop = math.ceil((x+w)/2)
    h = math.ceil(min(size['height'],y*v)/v)
    d = math.ceil(min(size['depth'],z*v)/v)
    return {(a,b,c) for a,b,c in full if start<=a<stop and b<h and c<d}
with TestClient(main.app) as client:
    for width in (.46, 1.10):
        request = dict(base,prop_width=width)
        ordinary = client.post(propose,json=request,headers=headers)
        assert ordinary.status_code == 200, ordinary.text
        response = client.post(propose,json=dict(request,tail_clearance=True),headers=headers)
        assert response.status_code == 200, response.text
        tail = response.json()
        full = coords(ordinary.json()['preview']['blocks'])
        carved = coords(tail['preview']['blocks'])
        removed = full-carved
        assert carved and removed and carved<full
        assert removed == expected_cutout(tail,full), 'tail cutout differs from donor dimensions'
        x,y,z = tail['proposal']['voxel_patch']['dimensions']
        assert all((x-1-a,b,c) in removed for a,b,c in removed)
        assert (0,0,0) in carved and (x-1,0,z-1) in carved
    assert client.post(propose,json=dict(base,tail_clearance=True),headers=viewer).status_code == 403
    approval = {k:tail[k] for k in ('scene_id','patch_kind','proposal','label')}
    assert client.post(approve,json=approval,headers=headers).status_code == 400
    approval['approval'] = {'state':'approved'}
    # Alter both representations together to exercise actual dimension checks.
    for key,value in [('width',8),('height',0),('depth','invalid')]:
        bad = copy.deepcopy(approval)
        for zone in (bad['proposal']['clearance_zones'][0],bad['proposal']['voxel_patch']['subtractive_cutouts'][0]):
            zone['dimensions_meters'][key] = value
        rejected=client.post(approve,json=bad,headers=headers)
        assert rejected.status_code == 400, rejected.text
    bad = copy.deepcopy(approval)
    bad['proposal']['voxel_patch']['subtractive_cutouts'][0]['anchor']='front'
    assert client.post(approve,json=bad,headers=headers).status_code == 400
    bad = copy.deepcopy(approval)
    bad['proposal']['voxel_patch']['subtractive_cutouts'].append(copy.deepcopy(bad['proposal']['voxel_patch']['subtractive_cutouts'][0]))
    assert client.post(approve,json=bad,headers=headers).status_code == 400
    assert client.get(listing,headers=headers).json()['props'] == []
    saved = client.post(approve,json=approval,headers=headers)
    assert saved.status_code == 200,saved.text
    prop=saved.json()['prop']
    assert coords(prop['blocks']) == carved
    response=client.get('/api/studio25d/voxel-props/assets/'+prop['prop_id']+'/glb',headers=headers)
    assert response.status_code==200,response.text[:300]
    model,_=read_glb(response.content)
    accessor=model['meshes'][0]['primitives'][0]['attributes']['POSITION']
    assert model['accessors'][accessor]['count']==len(carved)*36
with TestClient(main.app) as client:
    rows=client.get(listing,headers=headers).json()['props']
    assert len(rows)==1 and coords(rows[0]['blocks'])==carved
''', tmp_path)
