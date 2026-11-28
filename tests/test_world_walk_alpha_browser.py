"""Alpha orb is an opt-in rendering skin over the existing world navigation."""
from tests.test_world_walk_browser import page, browser, server

def test_alpha_in_dressing_room_moves_and_preserves_identity(page):
    page.open("dressing_room/wide")
    original = page.evaluate("PubCastWalk.S.char")
    page.locator("#alphaWear").check()
    page.wait_for_function("PubCastWalk.alphaState.renderer && PubCastWalk.alphaState.time > .15")
    assert page.evaluate("PubCastWalk.S.key") == "dressing_room/wide"
    assert page.evaluate("PubCastWalk.S.char") == original
    before = page.evaluate("PubCastWalk.S.pos.slice()")
    page.keyboard.down("d")
    page.wait_for_timeout(600)
    page.keyboard.up("d")
    after = page.evaluate("PubCastWalk.S.pos.slice()")
    assert before != after
    assert page.evaluate("PubCastWalk.floorContains(PubCastWalk.S.view,PubCastWalk.S.pos)")
    page.locator("#alphaMood").select_option("sad")
    page.wait_for_function("PubCastWalk.alphaState.renderer.look.mood === 'sad'")
    page.locator("#alphaPattern").select_option("storm")
    page.wait_for_function("PubCastWalk.alphaState.renderer.look.pattern === 'storm'")
    page.evaluate("PubCastWalk.setView('green_room','main',{instant:true})")
    assert page.evaluate("PubCastWalk.alphaState.enabled")
    assert page.evaluate("PubCastWalk.S.key") == "green_room/main"
    page.locator("#alphaWear").uncheck()
    assert not page.evaluate("PubCastWalk.alphaState.enabled")
    assert page.evaluate("PubCastWalk.S.char") == original
