from tempfile import TemporaryDirectory
from fastapi import FastAPI
from fastapi.testclient import TestClient
from modules.studio25d_voxel_props import create_voxel_placement_router
from pathlib import Path
from modules.pubworld_blocks import list_props
from modules.visual_patch_proposals import PropFitRequest, propose_visual_patch
from modules.visual_patch_approval_bridge import submit_approved_visual_patch, VisualPatchApprovalError
from modules.pubworld_blocks import create_prop
from modules.auth import create_access_token
from modules.performance_capture import PerformanceFrame
from unittest.mock import patch
import os
import json
import struct

def test_saved_patch_refit_and_retirement():
    with TemporaryDirectory() as folder, patch.dict(os.environ, {'PUBCAST_ENFORCE_AUTH': '1'}):
        root = Path(folder)
        app = FastAPI()
        app.include_router(create_voxel_placement_router(root))
        c = TestClient(app)
        api = '/api/studio25d/voxel-props/'
        assert c.get(api + 'assets').status_code == 401
        c.headers['Authorization'] = 'Bearer ' + create_access_token({'sub': 'operator', 'role': 'mod'})

        def proposal(mode):
            return dict(propose_visual_patch(PropFitRequest(patch_kind='adaptive_extension', scene_id='pubworld_stage', performer_id='sample', object_id='seat', object_type='chair', prop_height=0.25, prop_width=0.5, prop_depth=0.5, performer_height=1.9, repair_effort=mode, tail_clearance=True, surface_color='#18a4CD'), 'sample'), approval={'state': 'approved'})

        def save(body):
            return submit_approved_visual_patch(root, body, create_prop_func=create_prop)['prop']
        for target in ['both', 'voxel_set']:
            try:
                save(dict(proposal('balanced'), target=target))
            except VisualPatchApprovalError as e:
                assert 'Remeasure' in str(e)
            else:
                raise AssertionError()
        assert not list_props(root)
        fine = save(proposal('balanced'))
        p = save(proposal('live'))
        assert {block["color"] for block in fine["blocks"]} == {"#18a4cd"}
        assert {block["color"] for block in p["blocks"]} == {"#18a4cd"}
        asset = api + 'assets/' + p['prop_id']
        change = {'retired': True, 'expected_updated_at': p['updated_at']}
        placement = {'placement': dict(prop_id=p['prop_id'], x=0.5, y=0.5, size=0.1, angle=0)}

        def check(r, status=200):
            assert r.status_code == status, (r.status_code, r.text[:200])
            return r.json()
        attached_live = {"placement": dict(placement["placement"], attach_on_contact=True)}
        live_placement = check(c.put(api + "studio", json=attached_live))["placement"]
        assert live_placement["attachment_height_m"] == 0.25
        assert live_placement["attachment_pose"] == "seat"
        check(c.put(api + 'studio', json=placement))
        check(c.post(asset + '/retirement', json=change), 409)
        check(c.put(api + 'studio', json={'placement': None}))
        retired = check(c.post(asset + '/retirement', json=change))['prop']
        assert not check(c.get(api + 'assets'))['props']
        check(c.get(asset + '/glb'), 409)
        check(c.put(api + 'studio', json=placement), 409)
        change['retired'] = False
        check(c.post(asset + '/retirement', json=change), 409)
        change['expected_updated_at'] = retired['updated_at']
        assert check(c.post(asset + '/retirement', json=change))['prop']['blocks'] == p['blocks']
        check(c.put(api + 'studio', json=placement))
        original = {path: path.read_bytes() for path in root.rglob('*.json') if fine['prop_id'] in path.name}
        assert original
        url = api + 'assets/' + fine['prop_id'] + '/refit'
        measure = dict(expected_updated_at=fine['updated_at'], performer_height=1.86, prop_height=0.28, prop_width=0.51, prop_depth=0.49)
        review = check(c.post(url, json=measure))
        assert len(list_props(root)) == 2
        measure['approve_digest'] = review['digest']
        check(c.post(url, json=dict(measure, prop_width=0.53)), 409)
        new = check(c.post(url, json=measure))['prop']
        assert new['blocks'] == review['preview']['blocks']
        assert {block['color'] for block in new['blocks']} == {'#18a4cd'}
        assert all((path.read_bytes() == data for path, data in original.items()))
        assert new['variants'][0]['subtractive_cutouts'][0]['kind'] == 'tail_clearance'
        check(c.put(api + 'studio', json={'placement': dict(placement['placement'], prop_id=new['prop_id'])}))
        assert c.get(api + 'assets/' + new['prop_id'] + '/glb').content.startswith(b'glTF')
        for mode in ("balanced", "meticulous"):
            source = save(proposal(mode))
            url = api + "assets/" + source["prop_id"] + "/refit"
            fine_measure = dict(measure, expected_updated_at=source["updated_at"], resolution="source", surface_color="#4080ff")
            fine_measure.pop("approve_digest")
            review = check(c.post(url, json=fine_measure))
            check(c.post(url, json=dict(fine_measure, resolution="live", approve_digest=review["digest"])), 409)
            check(c.post(url, json=dict(fine_measure, surface_color="#ff0040", approve_digest=review["digest"])), 409)
            refined = check(c.post(url, json=dict(fine_measure, approve_digest=review["digest"])))["prop"]
            assert {block["color"] for block in refined["blocks"]} == {"#4080ff"}
            assert refined["measured_mesh_approved"]
            assert refined["blocks"] == review["preview"]["blocks"]
            assert refined["variants"][0]["voxel_size"] < new["variants"][0]["voxel_size"]
            assert refined["variants"][0]["subtractive_cutouts"][0]["kind"] == "tail_clearance"
            check(c.get(api + "assets/" + source["prop_id"] + "/glb"), 422)
            check(c.put(api + "studio", json={"placement": dict(placement["placement"], prop_id=refined["prop_id"])}))
            blob = c.get(api + "assets/" + refined["prop_id"] + "/glb").content
            assert blob.startswith(b"glTF")
            json_size = struct.unpack_from("<I", blob, 12)[0]
            gltf = json.loads(blob[20:20 + json_size])
            occupied = {(b["x"], b["y"], b["z"]) for b in refined["blocks"]}
            exposed = sum(
                (x + dx, y + dy, z + dz) not in occupied
                for x, y, z in occupied
                for dx, dy, dz in [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
            )
            assert gltf["accessors"][0]["count"] == exposed * 6 < len(occupied) * 36
            color_view = gltf["bufferViews"][3]
            rgba_offset = 20 + json_size + 8 + color_view["byteOffset"]
            color = struct.unpack_from("<fff", blob, rgba_offset)
            assert 0 < color[0] < color[1] < color[2] == 1.0
            attached = dict(placement["placement"], prop_id=refined["prop_id"], attach_on_contact=True)
            saved = check(c.put(api + "studio", json={"placement": attached}))["placement"]
            assert check(c.get(api + "studio"))["placement"] == saved
            assert saved["attachment_performer_id"] == "sample"
            assert saved["attachment_height_m"] == measure["prop_height"]
            assert saved["attachment_pose"] == "seat"
            frame_prop = {k: saved[k] for k in ("prop_id", "x", "y", "size", "angle", "blocks",
                                                "attachment_performer_id", "attachment_height_m", "attachment_pose")}
            frame = PerformanceFrame(package="studio", performers=[], voxelProp=frame_prop)
            assert frame.stage()["voxelProp"] == frame_prop


if __name__ == '__main__':
    test_saved_patch_refit_and_retirement()
