"""Explicit signed-in Studio checks. Run -k native for the MediaRecorder comparison."""
import json
import pytest

from tests.test_production25d_browser import (production_browser, production_server,
    production_data, production_password, wait_for_actors)
from tests.test_participant_audio_browser import bytes_for
from tools.acceptance.test_recording_endurance import studio
from tools.acceptance.studio_scene_clock import (install_scene_probe, schedule_scene_events,
    measure_scene, audio_packet_timing)


@pytest.mark.parametrize('actor', [False, True], ids=['native-set','native-actor'])
def test_native_scene_timing(studio, tmp_path, actor):
    check_recorded_scene(studio, tmp_path, use_native=True, actor=actor)


def check_recorded_scene(studio, tmp_path, use_native, actor):
    page, _ = studio
    wait_for_actors(page)
    if use_native:
        page.evaluate("Object.defineProperty(window,'VideoEncoder',{value:undefined})")
    install_scene_probe(page, delay_ms=0 if use_native else 140, actor=actor)
    page.click('#start')
    page.click('#record')
    page.wait_for_function('PubCast25DStudio.state().journal?.chunks >= 1')
    schedule_scene_events(page, 4, 2)
    page.wait_for_function('sceneProbe.samples.length === 4',timeout=18000)
    page.wait_for_timeout(1400)
    page.click('#recordStop')
    page.wait_for_function('!PubCast25DStudio.state().recording')
    session = page.evaluate('async () => (await PubCast25DStore.list())[0]')
    video = tmp_path / 'set-test.webm'
    video.write_bytes(bytes_for(page, session['id'], session['media']['id']))
    probe=page.evaluate('sceneProbe')
    window=session['media']['syncWindow']
    try:
        rows=measure_scene(video,window,probe)
    finally:
        (tmp_path/'timing.json').write_text(json.dumps(dict(probe=probe,window=window)))
    (tmp_path/'measurements.json').write_text(json.dumps(rows,indent=2))
    assert not session['media']['incomplete'] and not page.problems
    if use_native:
        assert window['encoder']=='media-recorder'
    else:
        assert window['encoder']=='webcodecs'
        timing=audio_packet_timing(video)
        assert timing['discontinuities']==0,timing
        assert all(abs(r['scene_minus_sampled_ms'])<=1 for r in rows),rows
        assert all(abs(r['tone_minus_target_ms'])<=12 for r in rows),rows
        assert max(r['render_elapsed_ms'] for r in rows)>=100
    assert len(rows)==4
    assert all(abs(r['scene_minus_tone_ms'])<250 for r in rows),rows
