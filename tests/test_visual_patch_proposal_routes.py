"""Exercise the real PubWorld preview, approval and storage routes."""
import json
import secrets
import struct

import httpx
import pytest

from modules.pubworld_blocks import create_prop
from tests.test_data_checkpoint_host_recovery import Host
from tests.host_lifespan_helpers import run_isolated_host


def test_pubworld_proposal_requires_approval_and_persists_both_kinds(tmp_path):
    run_isolated_host(r"""
import os

from fastapi.testclient import TestClient

import main
from modules.auth import create_access_token

os.environ["PUBCAST_ENFORCE_AUTH"] = "1"
director = {"Authorization": "Bearer " + create_access_token({"sub": "director", "role": "mod"})}
viewer = {"Authorization": "Bearer " + create_access_token({"sub": "viewer", "role": "viewer"})}
scene_id = "pubworld_stage"
region = {"x": .1, "y": .2, "width": .3, "height": .4}
costume = {"patch_kind": "visual_patch", "scene_id": scene_id, "performer_id": "Pete",
           "description": "Left shoulder clips through jacket", "region": region}
fit = {"patch_kind": "adaptive_extension", "scene_id": scene_id, "performer_id": "Pete",
       "object_id": "news-desk", "object_type": "desk", "performer_height": 2.4,
       "prop_height": .65, "prop_width": .8, "prop_depth": .55}
propose = "/api/visual-patch/propose"
approve = "/api/visual-patch/approve"
props = "/api/pubworld/props?scene_id=" + scene_id

with TestClient(main.app) as client:
    assert client.get("/health").status_code == 200
    stage = client.get("/pubworld-stage", headers=director)
    assert stage.status_code == 200
    assert "pubworld_visual_patch.js" in stage.text
    assert "/pubworld-stage#visual-patch" in client.get("/static/mini_console.html").text
    assert client.get("/static/pubworld_visual_patch.js").status_code == 200
    assert client.post(propose, json=costume).status_code == 401
    assert client.post(propose, json=costume, headers=viewer).status_code == 403
    bad_body = dict(costume, avatar_file_ref="unused.obj")
    assert client.post(propose, json=bad_body, headers=director).status_code == 422

    out_of_frame = dict(costume, region=dict(region, x=.9))
    assert client.post(propose, json=out_of_frame, headers=director).status_code == 422

    costume_response = client.post(propose, json=costume, headers=director)
    assert costume_response.status_code == 200, costume_response.text
    patch = costume_response.json()
    assert patch["preview"]["blocks"]
    assert patch["proposal"]["anchor_joint"] == "upperarm_l"
    assert patch["proposal"]["screen_region"] == region
    assert patch["report"]["measurements"]["screen_bounds"] == region

    fit_response = client.post(propose, json=fit, headers=director)
    assert fit_response.status_code == 200, fit_response.text
    desk = fit_response.json()
    assert desk["preview"]["blocks"]
    assert desk["proposal"]["kind"] == "surface_lift"
    assert desk["proposal"]["object_id"] == "news-desk"
    compatible = client.post(propose, json=dict(fit, prop_height=1.02), headers=director)
    assert compatible.status_code == 200, compatible.text
    assert compatible.json()["proposal"] is None
    assert compatible.json()["preview"] is None
    assert client.get(props, headers=director).json()["props"] == []

    for result in (patch, desk):
        approval = {key: result[key] for key in ("scene_id", "patch_kind", "label", "proposal")}
        assert client.post(approve, json=approval, headers=director).status_code == 400
        approval["approval"] = {"state": "approved"}
        assert client.post(approve, json=approval, headers=viewer).status_code == 403
        saved = client.post(approve, json=approval, headers=director)
        assert saved.status_code == 200, saved.text
        assert len(saved.json()["voxels"]) > 0

    rows = {prop["label"]: prop for prop in client.get(props, headers=director).json()["props"]}
    assert len(rows) == 2
    assert rows[patch["label"]]["description"] == costume["description"]
    assert rows[patch["label"]]["variants"][0]["screen_region"] == region
    assert rows[desk["label"]]["variants"][0]["object_id"] == "news-desk"
""", tmp_path)


def test_studio_catalog_placement_and_mesh_agree_on_physical_block_size(tmp_path):
    data = tmp_path / "data"
    variants = [{"variant_id": "live_overlay", "voxel_size": size} for size in (9.0, None, 1e-50)]
    variants.append({"variant_id": [], "voxel_size": 0.05})
    legacy_rows = [create_prop(
        data, scene_id="scene_default", label=f"Legacy patch {index}", description="Saved before scale validation",
        blocks=[{"x": 0, "y": 0, "z": 0}], variants=[variant], visual_patch_approved=True,
    ) for index, variant in enumerate([*variants, {"variant_id": "live_overlay"}])]
    props_dir = data / "pubworld" / "props"
    originals = {path: path.read_bytes() for path in props_dir.glob("*.json")}
    host = Host(data, tmp_path / "host.log")
    host.start()
    try:
        password = secrets.token_urlsafe(24)
        with httpx.Client(base_url=host.base, timeout=10, trust_env=False) as client:
            owner = client.post("/api/auth/setup", json={
                "username": "mesh-owner", "password": password, "confirm_password": password,
            })
            assert owner.status_code == 201
            client.headers["Authorization"] = "Bearer " + owner.json()["access_token"]
            approval = {
                "patch_kind": "visual_patch", "approval": {"state": "approved"},
                "proposal": {"dimensions": [2, 1, 1], "voxel_size": 9.0},
            }
            route = "/api/visual-patch/approve"
            studio = "/api/studio25d/voxel-props"
            for size in (9.0, None, 1e-50):
                approval["proposal"]["voxel_size"] = size
                rejected = client.post(route, json={**approval, "target": "both"})
                assert rejected.status_code == 400
                assert "invalid block size" in rejected.json()["detail"]
            assert set(props_dir.glob("*.json")) == originals.keys()
            assert not list((data / "pubworld" / "voxel_sets").glob("*.json"))

            def placement(prop_id):
                return {"placement": {"prop_id": prop_id, "x": 0.5, "y": 0.5, "size": 0.2, "angle": 0}}

            eligible_legacy = legacy_rows[-1].prop_id
            assert [row["prop_id"] for row in client.get(studio + "/assets").json()["props"]] == [eligible_legacy]
            for legacy, reason in zip(legacy_rows[:-1], ["invalid block size"] * 3 + ["invalid overlay identity"]):
                for result in (
                    client.put(studio + "/news", json=placement(legacy.prop_id)),
                    client.get(studio + f"/assets/{legacy.prop_id}/glb"),
                ):
                    assert result.status_code == 422, result.text
                    assert reason in result.json()["detail"]
            assert client.get(studio + f"/assets/{eligible_legacy}/glb").content[:4] == b"glTF"
            assert all(path.read_bytes() == content for path, content in originals.items())

            approval["proposal"]["voxel_size"] = 0.05
            approved = client.post(route, json=approval)
            assert approved.status_code == 200, approved.text
            prop = approved.json()["prop"]
            catalog = client.get(studio + "/assets").json()["props"]
            assert {row["prop_id"] for row in catalog} == {prop["prop_id"], eligible_legacy}
            placed = client.put(studio + "/news", json=placement(prop["prop_id"]))
            assert placed.is_success
            assert client.get(studio + "/news").json() == placed.json()
            mesh = client.get(studio + f"/assets/{prop['prop_id']}/glb")
            assert mesh.is_success and mesh.content[:4] == b"glTF"
            json_size, = struct.unpack_from("<I", mesh.content, 12)
            gltf = json.loads(mesh.content[20:20 + json_size])
            accessor = gltf["accessors"][gltf["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
            assert accessor["count"] == 72
            assert [high - low for low, high in zip(accessor["min"], accessor["max"])] == pytest.approx([.1, .05, .05])
    finally:
        host.stop()
