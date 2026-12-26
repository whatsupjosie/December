"""Browser acceptance of the recovered adaptive detail selector."""
import json

from tests.test_production25d_browser import production_browser, production_server


def test_finer_preview_in_actual_stage(production_server, production_browser):
    base, owner, client = production_server
    context = production_browser.new_context(viewport={'width': 1440, 'height': 1000})
    context.add_init_script("sessionStorage.setItem('pubcast_token', " + json.dumps(owner['access_token']) + ");")
    errors = []
    try:
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(base + '/pubworld-stage#visual-patch')
        patch = page.locator('#visual-patch')
        patch.get_by_label('Patch type').select_option('adaptive_extension')
        for name, value in {'Performer ID': 'Manny', 'Prop ID': 'chair-preview',
                            'Performer height (m)': '2.4', 'Seat or work surface height (m)': '.38',
                            'Width (m)': '.46', 'Depth (m)': '.46'}.items():
            patch.get_by_label(name, exact=True).fill(value)
        patch.get_by_label('Rear tail clearance', exact=False).check()
        patch.get_by_role('button', name='Propose').click()
        page.wait_for_function('patchPreviewMesh && patchPreviewMesh.count > 0')
        coarse = page.evaluate('patchPreviewMesh.count')
        patch.get_by_label('Preview detail').select_option('meticulous')
        assert page.evaluate('patchPreviewMesh === null')
        assert patch.get_by_role('button', name='Approve and save').is_disabled()
        patch.get_by_role('button', name='Propose').click()
        page.wait_for_function('patchPreviewMesh && patchPreviewMesh.count > ' + str(coarse))
        assert page.evaluate('renderer.info.render.calls') > 0
        assert page.evaluate('patchPreviewMesh.geometry.parameters.width') < .5
        patch.get_by_role('button', name='Approve and save').click()
        saved = patch.get_by_role('button', name='Preview Chair fit · chair-preview')
        saved.wait_for()
        assert patch.get_by_text('Finer preview saved; remeasurement required', exact=False).is_visible()
        assert patch.get_by_role('button', name='Download GLB for Chair fit · chair-preview').count() == 0
        saved.click()
        page.wait_for_function('patchPreviewMesh && patchPreviewMesh.count > ' + str(coarse))
        assert not errors
    finally:
        context.close()
