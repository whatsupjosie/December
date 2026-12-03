"""Verify the mounted PubWorld preview is local until explicit approval."""
import json

from tests.test_production25d_browser import production_browser, production_server


def test_pubworld_preview_and_approval_from_mini_console(production_server, production_browser):
    base, owner, client = production_server
    listing = "/api/pubworld/props?scene_id=pubworld_stage"
    errors = []
    external_requests = []
    context = production_browser.new_context(viewport={"width": 1440, "height": 1000})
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
        assert not errors
        assert not external_requests
    finally:
        context.close()
