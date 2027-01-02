"""Verify the mounted PubWorld preview is local until explicit approval."""
import json

import numpy as np

from modules.avatar_likeness.gltf_io import read_glb

from tests.test_production25d_browser import (
    production_browser, production_data, production_password, production_server,
)


def test_pubworld_preview_and_approval_from_mini_console(production_server, production_browser):
    base, owner, client = production_server
    listing = "/api/pubworld/props?scene_id=pubworld_stage"
    errors = []
    external_requests = []
    context = production_browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
    context.add_init_script("sessionStorage.setItem('pubcast_token', " + json.dumps(owner["access_token"]) + ");")

    def local_only(route):
        if route.request.url.startswith(base + "/"):
            route.continue_()
        else:
            external_requests.append(route.request.url)
            route.abort()

    context.route("**/*", local_only)
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base + "/static/mini_console.html")
        page.get_by_role("link", name="Visual Patch Kit").click()
        page.wait_for_url("**/pubworld-stage#visual-patch")
        patch = page.locator("#visual-patch")
        patch.get_by_label("Performer ID").fill("Pete")
        patch.get_by_label("Describe the issue").fill("Left shoulder clips through jacket")
        patch.get_by_role("button", name="Use full view").click()
        patch.get_by_role("button", name="Propose").click()
        page.wait_for_function("patchPreviewMesh && patchPreviewMesh.count > 0")
        assert page.evaluate("renderer.info.render.calls") > 0
        assert page.evaluate("!_voxGroups.includes(patchPreviewMesh)")
        assert client.get(listing).json()["props"] == []

        patch.get_by_label("Describe the issue").fill("Left shoulder clips through coat")
        assert page.evaluate("patchPreviewMesh === null")
        assert patch.get_by_role("button", name="Approve and save").is_disabled()
        patch.get_by_role("button", name="Propose").click()
        page.wait_for_function("patchPreviewMesh && patchPreviewMesh.count > 0")
        patch.get_by_role("button", name="Approve and save").click()
        saved = patch.get_by_role("button", name="Preview Costume patch · Pete")
        saved.wait_for()
        assert page.evaluate("patchPreviewMesh === null")
        rows = client.get(listing).json()["props"]
        assert len(rows) == 1 and rows[0]["visual_patch_approved"]
        assert rows[0]["description"] == "Left shoulder clips through coat"

        page.reload()
        saved.click()
        page.wait_for_function("patchPreviewMesh && patchPreviewMesh.count > 0")
        assert client.get(listing).json()["props"] == rows
        prop = rows[0]
        with page.expect_download() as download:
            patch.get_by_role("button", name="Download GLB for Costume patch · Pete").click()
        gltf, binary = read_glb(download.value.path().read_bytes())
        primitive = gltf["meshes"][0]["primitives"][0]
        positions = gltf["accessors"][primitive["attributes"]["POSITION"]]
        rgb = [int(prop["blocks"][0]["color"][n:n + 2], 16) / 255 for n in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        colors = gltf["accessors"][primitive["attributes"]["COLOR_0"]]
        view = gltf["bufferViews"][colors["bufferView"]]
        assert colors["count"] == positions["count"] == len(prop["blocks"]) * 36
        np.testing.assert_allclose(np.frombuffer(binary, "<f4", count=3, offset=view["byteOffset"]), linear, rtol=1e-6)
        assert client.get(f"/api/studio25d/voxel-props/assets/{prop['prop_id']}/glb").status_code == 401

        page.goto(base + "/static/production25d.html")
        page.wait_for_function("document.documentElement.dataset.production25d === 'ready'")
        count_prop_pixels = """rgb => {
          const data = document.querySelector('#program').getContext('2d').getImageData(260, 20, 350, 160).data;
          let count = 0;
          for (let i = 0; i < data.length; i += 4) {
            if (data[i] === rgb[0] && data[i+1] === rgb[1] && data[i+2] === rgb[2]) count++;
          }
          return count;
        }"""
        rgb_bytes = [round(channel * 255) for channel in rgb]
        baseline = page.evaluate(count_prop_pixels, rgb_bytes)
        page.locator("#voxelProp").select_option(prop["prop_id"])
        page.locator("#voxelY").fill("25")
        with page.expect_response(lambda response: response.request.method == "PUT" and "/api/studio25d/voxel-props/" in response.url) as placed:
            page.get_by_role("button", name="Save placement").click()
        receipt = placed.value.json()["placement"]
        assert receipt["blocks"] == [{key: block[key] for key in ("x", "y", "z", "color")} for block in prop["blocks"]]
        page.locator("#voxelStatus").get_by_text("Placed: Costume patch · Pete").wait_for()
        page.wait_for_function("({rgb, baseline}) => (" + count_prop_pixels + ")(rgb) > baseline + 20",
                               arg={"rgb": rgb_bytes, "baseline": baseline})
        page.reload()
        page.locator("#voxelStatus").get_by_text("Placed: Costume patch · Pete").wait_for()
        assert page.locator("#voxelProp").input_value() == prop["prop_id"]
        assert not errors
        assert not external_requests
    finally:
        context.close()
