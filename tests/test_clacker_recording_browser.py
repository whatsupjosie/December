"""Measure the recorded reference waveform against actual encoded red video marks."""
import json
import subprocess

import numpy as np
import pytest
from playwright.sync_api import TimeoutError as BrowserTimeout

from tests.test_production25d_browser import production_browser, production_server, production_data, production_password, studio, wait_for_actors
from tests.test_participant_audio_browser import bytes_for, decode


def groups(mask):
    indices = np.flatnonzero(mask)
    return [group for group in np.split(indices, np.flatnonzero(np.diff(indices) > 1) + 1) if len(group)]


def test_recorded_clacker_is_separate_silent_in_program_and_aligned_to_video(studio, tmp_path):
    page, _ = studio
    wait_for_actors(page)
    page.click('#start')
    page.click('#record')
    try:
        page.wait_for_function('PubCast25DStudio.state().journal?.chunks>=31', timeout=45000)
    except BrowserTimeout as exc:
        evidence = page.evaluate("""() => {
            const {recording, recordingStarting, journal} = PubCast25DStudio.state();
            return {recording, recordingStarting, journal,
                    status: document.getElementById('captureStatus').textContent,
                    alert: document.getElementById('alert').textContent};
        }""")
        raise AssertionError(f'31 checkpoints not reached within 45 seconds: {evidence}') from exc
    page.click('#recordStop')
    page.wait_for_function('!PubCast25DStudio.state().recording', timeout=15000)
    session = page.evaluate('async()=>(await PubCast25DStore.list())[0]')
    (tmp_path / 'session.json').write_text(json.dumps(session, indent=2))
    references = [s for s in session['sourceTracks'] if s['kind'] == 'sync-reference']
    assert len(references) == 1
    reference = references[0]
    assert not reference['incomplete'] and reference['parentTakeId'] == session['media']['id']
    assert session['syncReferences'][0]['intervalUs'] == 15000000
    assert session['syncReferences'][0]['crossDeviceAlignment'] == 'unmeasured'
    marks = session['syncReferences'][0]['audioMarks']
    assert len(marks) >= 2
    for before, after in zip(marks, marks[1:]):
        assert after['frame'] - before['frame'] == 15 * session['syncReferences'][0]['sampleRate']
    assert len(session['syncReferences'][0]['videoMarks']) >= 2

    video = tmp_path / 'program.webm'
    audio = tmp_path / 'reference.webm'
    video.write_bytes(bytes_for(page, session['id'], session['media']['id']))
    audio.write_bytes(bytes_for(page, session['id'], reference['id']))
    program_pcm = decode(video)
    assert np.sqrt(np.mean(program_pcm ** 2)) < .001  # no reference leakage into Program
    samples = decode(audio)
    windows = samples[:len(samples)//480*480].reshape(-1, 480)
    pulses = groups(np.sqrt(np.mean(windows ** 2, axis=1)) > .03)
    audio_times = [float(g[0]) / 100 for g in pulses]
    # 31 nonempty journal chunks are not 31 seconds. Under load this test
    # crossed three production pulses. Require every in-take mark, including
    # a third one, and check the spacing of every pair before comparing video.
    clock = session['syncReferences'][0]
    first = session['media']['syncWindow']['startFrame']
    stop = session['media']['syncWindow']['stopFrame']
    period = 15 * clock['sampleRate']
    expected = [frame for frame in range(clock['originFrame'] + period, stop, period)
                if frame >= first]
    assert session['media']['journal']['chunks'] >= 31
    assert len(expected) >= 2
    assert [m['frame'] for m in marks if first <= m['frame'] < stop] == expected
    assert len(audio_times) == len(expected)
    for earlier, later in zip(audio_times, audio_times[1:]):
        assert abs(later - earlier - 15) <= .02

    frames = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', 'frame=best_effort_timestamp_time', '-of', 'csv=p=0', str(video)],
        capture_output=True, text=True, check=True, timeout=30).stdout
    timestamps = [float(line.strip().strip(',')) for line in frames.splitlines() if line.strip().strip(',')]
    pixels = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-an',
        '-vf', 'crop=42:8:34:28,scale=1:1', '-fps_mode', 'passthrough',
        '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1'],
        capture_output=True, check=True, timeout=30).stdout
    rgb = np.frombuffer(pixels, dtype=np.uint8).reshape(-1, 3).astype(int)
    assert len(rgb) == len(timestamps)
    flashes = groups((rgb[:, 0] > 180) & (rgb[:, 0] > rgb[:, 1] * 2) & (rgb[:, 0] > rgb[:, 2] * 2))
    video_times = [timestamps[g[0]] for g in flashes]
    assert len(video_times) == len(expected)
    audio_on_production = [t + reference['offsetMs']/1000 for t in audio_times]
    video_on_production = [t + session['media']['offsetMs']/1000 for t in video_times]
    offsets = [v-a for v, a in zip(video_on_production, audio_on_production)]
    (tmp_path / 'measured-clacker.json').write_text(json.dumps({
        'audio_seconds':audio_on_production, 'video_seconds':video_on_production,
        'video_minus_reference_seconds':offsets,
        'scope':'one Linux Chromium shared audio clock; other devices unmeasured'
    }, indent=2))
    assert max(abs(offset) for offset in offsets) < .25, offsets
    assert page.locator('#sessionList button').filter(has_text='SYNC:').count() == 1
    assert page.problems == []


@pytest.fixture
def restore_blackout(production_server):
    # The shared switcher outlives individual tabs on this module's test host.
    _, owner, api = production_server
    headers = {'Authorization': 'Bearer ' + owner['access_token']}
    before = api.get('/api/state/production', headers=headers)
    before.raise_for_status()
    yield
    api.post('/api/production/video-cue', headers=headers, json={
        'cue': 'blackout', 'enabled': bool(before.json().get('blackout')),
    }).raise_for_status()


def test_preview_clacker_does_not_add_a_program_marker_during_blackout(studio, tmp_path, restore_blackout):
    page, _ = studio
    wait_for_actors(page)
    page.evaluate("""() => {
      const create = PubCast25DClacker.create;
      PubCast25DClacker.create = (...args) => {
        window.referenceSession = args[1];
        return create(...args);
      };
    }""")
    page.click('#start')
    page.click('#record')
    page.wait_for_function('PubCast25DStudio.state().recording')
    page.click('#black')
    page.wait_for_function("""() => {
      const pixel = id => document.getElementById(id).getContext('2d').getImageData(40, 30, 1, 1).data;
      const [red, green, blue] = pixel('preview');
      return pixel('program').slice(0, 3).every(channel => channel === 0)
        && red === 255 && green === 32 && blue === 32;
    }""", timeout=25000)
    page.wait_for_function('referenceSession.syncReferences[0].audioMarks.length > 0')
    reference = page.evaluate('referenceSession.syncReferences[0]')
    assert reference['videoMarks'] == []

    # A clean screen alone cannot prove the independently clocked file is black.
    from tools.acceptance.measure_recorded_clacker import decoded_marks
    page.wait_for_timeout(1000)
    page.click('#recordStop')
    page.wait_for_function('!PubCast25DStudio.state().recording')
    session = page.evaluate('async () => (await PubCast25DStore.list())[0]')
    video, audio = tmp_path / 'blackout.webm', tmp_path / 'reference.webm'
    video.write_bytes(bytes_for(page, session['id'], session['media']['id']))
    audio.write_bytes(bytes_for(page, session['id'], session['sourceTracks'][0]['id']))
    flashes, pulses = decoded_marks(video, audio)
    assert len(pulses) >= 1 and len(flashes) == 0
    pixels = subprocess.check_output([
        'ffmpeg', '-v', 'error', '-i', str(video), '-an', '-vf', 'scale=16:9',
        '-fps_mode', 'passthrough', '-pix_fmt', 'gray', '-f', 'rawvideo', 'pipe:1'
    ], timeout=30)
    assert np.frombuffer(pixels, dtype=np.uint8).reshape(-1, 9, 16)[-1].max() < 5


def test_stopped_audio_clock_preserves_incomplete_takes_and_can_restart(studio):
    page, _ = studio
    wait_for_actors(page)
    page.click('#start'); page.click('#record')
    page.wait_for_function('PubCast25DStudio.state().journal?.chunks>=2')
    page.evaluate('PubcastProgramAudio.context.suspend()')
    page.wait_for_function('!PubCast25DStudio.state().recording')
    session = page.evaluate('async()=>(await PubCast25DStore.list())[0]')
    assert session['media']['incomplete']
    assert session['sourceTracks'][0]['incomplete']
    assert 'audio clock stopped' in page.locator('#alert').inner_text()
    page.evaluate('PubcastProgramAudio.context.resume()')
    page.click('#record')
    page.wait_for_function('PubCast25DStudio.state().journal?.chunks>=2')
    page.click('#recordStop')
    page.wait_for_function('!PubCast25DStudio.state().recording')
    session = page.evaluate('async()=>(await PubCast25DStore.list())[0]')
    assert len(session['recordings']) == 2
    assert session['recordings'][0]['incomplete'] and not session['recordings'][1]['incomplete']
    assert len(session['sourceTracks']) == 2
    assert len(session['syncReferences']) == 2
    assert len({t['syncReferenceId'] for t in session['recordings']}) == 2
    assert {t['syncReferenceId'] for t in session['recordings']} == {r['id'] for r in session['syncReferences']}
    assert sum(bool(s['incomplete']) for s in session['sourceTracks']) == 1


def test_recorded_mark_survives_a_blocked_studio_render_thread(studio, tmp_path):
    """Interrupt the renderer across the whole dash, without suspending Web Audio."""
    from tools.acceptance.measure_recorded_clacker import measure

    page, _ = studio
    wait_for_actors(page)
    page.evaluate("""() => {
      const create = PubCast25DClacker.create;
      PubCast25DClacker.create = (...args) => {
        window.referenceSession = args[1];
        return create(...args);
      };
    }""")
    page.click('#start')
    page.click('#record')
    page.wait_for_function('PubCast25DStudio.state().journal?.chunks >= 1')
    blocked = page.evaluate("""async () => {
      const clock = referenceSession.syncReferences[0], ctx = PubcastProgramAudio.context;
      const time = () => ctx.currentTime - clock.originFrame / ctx.sampleRate;
      const target = 15 * Math.ceil((time() + 2) / 15);
      await new Promise(resolve => setTimeout(resolve, (target - time() - 1.2) * 1000));
      const start = time();
      const deadline = performance.now() + 3000;
      while (time() < target + .7 && performance.now() < deadline) {}
      return [start - target, time() - target, target / 15];
    }""")
    assert blocked[0] < 0 and blocked[1] > .5, blocked
    page.wait_for_timeout(1500)
    page.click('#recordStop')
    page.wait_for_function('!PubCast25DStudio.state().recording')
    session = page.evaluate('async () => (await PubCast25DStore.list())[0]')
    stem, = session['sourceTracks']
    assert not session['media']['incomplete'] and not stem['incomplete']
    video, audio = tmp_path / 'program.webm', tmp_path / 'reference.webm'
    video.write_bytes(bytes_for(page, session['id'], session['media']['id']))
    audio.write_bytes(bytes_for(page, session['id'], stem['id']))
    (tmp_path / 'session.json').write_text(json.dumps(session, indent=2))
    result = measure(video, audio, session, 30)
    row, = [r for r in result['measurements'] if r['sequence'] == blocked[2]]
    assert len(row['video']) == len(row['audio']) == 1, result
    assert abs(row['video_minus_audio_ms']) < 250
    assert not page.problems


def test_browser_without_generated_tracks_keeps_native_recording(studio, tmp_path):
    page, _ = studio
    wait_for_actors(page)
    page.evaluate("Object.defineProperty(window, 'MediaStreamTrackGenerator', {value:undefined})")
    page.click('#start')
    page.click('#record')
    page.wait_for_function('PubCast25DStudio.state().journal?.chunks >= 2')
    page.click('#recordStop')
    page.wait_for_function('!PubCast25DStudio.state().recording')
    session = page.evaluate('async () => (await PubCast25DStore.list())[0]')
    assert session['media']['syncWindow']['markerPath'] == 'canvas'
    assert not session['media']['incomplete']
    video = tmp_path / 'native.webm'
    video.write_bytes(bytes_for(page, session['id'], session['media']['id']))
    info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(video)
    ], timeout=30))
    assert {s['codec_type'] for s in info['streams']} == {'audio', 'video'}
    assert not page.problems
