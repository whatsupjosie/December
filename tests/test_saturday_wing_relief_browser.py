"""Physical preview and approval through the actual stage controls."""
import json

from tests.test_production25d_browser import production_browser, production_server


def test_wing_relief_stage_controls(production_server, production_browser):
    base, owner, _ = production_server
    context = production_browser.new_context(viewport={'width': 1440, 'height': 1000})
    context.add_init_script("sessionStorage.setItem('pubcast_token', " + json.dumps(owner['access_token']) + ");")
    errors = []
    try:
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(base + '/pubworld-stage#visual-patch')
        patch = page.locator('#visual-patch')
        patch.get_by_label('Patch type').select_option('adaptive_extension')
        for name, value in {'Performer ID': 'Manny', 'Prop ID': 'chair-wings',
                            'Performer height (m)': '2.4', 'Seat or work surface height (m)': '.38',
                            'Width (m)': '1.10', 'Depth (m)': '.46'}.items():
            patch.get_by_label(name, exact=True).fill(value)
        patch.get_by_role('button', name='Propose').click()
        page.wait_for_function('patchPreviewMesh && patchPreviewMesh.count > 0')
        full = page.evaluate('patchPreviewMesh.count')
        wings = patch.get_by_label('Folded-wing relief', exact=False)
        wings.check()
        assert page.evaluate('patchPreviewMesh === null')
        assert patch.get_by_role('button', name='Approve and save').is_disabled()
        patch.get_by_role('button', name='Propose').click()
        page.wait_for_function('patchPreviewMesh && patchPreviewMesh.count > 0 && patchPreviewMesh.count < ' + str(full))
        assert page.evaluate('renderer.info.render.calls') > 0
        carved = page.evaluate('patchPreviewMesh.count')
        patch.get_by_role('button', name='Approve and save').click()
        saved = patch.get_by_role('button', name='Preview Chair fit · chair-wings')
        saved.wait_for()
        saved.click()
        page.wait_for_function('patchPreviewMesh && patchPreviewMesh.count === ' + str(carved))
        patch.get_by_label('Prop type').select_option('desk')
        assert not wings.is_visible() and not wings.is_checked()
        assert not errors
    finally:
        context.close()
