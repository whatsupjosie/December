"""Five independent, consented Studio inputs. Only the microphone devices are virtual."""
from contextlib import ExitStack
import json
import os

import numpy as np

from tests.test_production25d_browser import (production_browser, production_server,
    production_data, production_password, wait_for_actors, GL_ARGS)
from tests.test_participant_audio_browser import decode
from tests.test_admitted_guest_recording_browser import admit_source
from tools.acceptance.test_recording_endurance import studio, download_selected, digest
from tools.acceptance.measure_recorded_clacker import measure, decoded_pulses
from tools.acceptance.studio_scene_clock import (install_scene_probe, schedule_scene_events,
    measure_scene, audio_packet_timing)


def instrument(page, hz, delay=0):
    page.evaluate("""([hz,delay])=>{
      window.calls=[];
      navigator.mediaDevices.getUserMedia=async()=>{
        const mark={hz,at:performance.timeOrigin+performance.now()};calls.push(mark);
        if(delay)await new Promise(r=>setTimeout(r,delay));
        const c=new AudioContext({latencyHint:.093}),o=c.createOscillator(),g=c.createGain();
        const d=c.createMediaStreamDestination();
        o.frequency.value=hz;g.gain.value=.11;o.connect(g);g.connect(d);o.start();
        await c.resume();window.device={c,o,d};
        mark.live=performance.timeOrigin+performance.now();return d.stream;
      };
    }""", [hz, delay])


def coverage(path, frequencies):
    samples = decode(path)
    # Report both complete edge windows separately from the interior.
    wins = samples[:len(samples)//2400*2400].reshape(-1, 2400)
    levels = {}
    for hz in frequencies:
        wave = np.exp(-2j*np.pi*hz*np.arange(2400)/48000)/2400
        power = np.hypot(wins @ wave.real.astype('f'), wins @ wave.imag.astype('f'))
        levels[hz] = dict(first=float(power[0]), last=float(power[-1]),
                          windows=len(power), minimum=float(power[1:-1].min()),
                          missing=np.flatnonzero(power[1:-1] <= .01).tolist())
    return levels


def test_four_guests_and_director_press_together(studio, production_browser, production_server, tmp_path):
    seconds = int(os.environ.get('PUBCAST_MIC_SECONDS', '20'))
    assert 18 <= seconds <= 1800
    page, _ = studio
    base, auth, host = production_server
    owner = {'Authorization': 'Bearer '+auth['access_token']}
    report = {'seconds': seconds, 'input': 'four admitted Chromium oscillators and one local oscillator'}
    path = tmp_path/'startup.json'

    def save():
        path.write_text(json.dumps(report, indent=2)+'\n')

    wait_for_actors(page)
    install_scene_probe(page, actor=True)
    page.click('#start')
    page.click('#audioOpen')
    page.wait_for_function("audioInvite.value.includes('room=')")
    url = page.input_value('#audioInvite')
    frequencies = [400, 600, 800, 1000, 1200]
    with ExitStack() as stack:
        guests = []
        for index, hz in enumerate(frequencies[:-1]):
            with ExitStack() as home:
                lease = admit_source(home, tmp_path, index, host, owner)
            browser = production_browser.browser_type.launch(args=GL_ARGS, chromium_sandbox=True,
                executable_path=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE') or None)
            stack.callback(browser.close)
            context = browser.new_context()
            context.add_init_script("sessionStorage.setItem('pubcast_token',"+json.dumps(lease['access_token'])+");")
            guest = context.new_page()
            guest.goto(url)
            identity = guest.evaluate("async()=>(await fetch('/api/profile/me')).json()")
            assert identity['visiting'] and identity['user_id'] == lease['user_id']
            instrument(guest, hz, 1250 if index == 0 else 0)
            guest.check('#consent')
            guests.append(guest)
        instrument(page, frequencies[-1])
        page.check('#mic')
        # No wait for a socket, a turn or a signal between these clicks.
        for guest in guests:
            guest.evaluate("document.querySelector('#connect').click()")
        page.evaluate("document.querySelector('#record').click()")
        try:
            page.wait_for_function('PubCast25DStudio.state().recording', timeout=30000)
        finally:
            report['status'] = page.locator('#captureStatus').inner_text()
            report['alert'] = page.locator('#alert').inner_text()
            report['guest_status'] = [g.locator('#status').inner_text() for g in guests]
            calls = [p.evaluate('calls') for p in guests+[page]]
            report['calls'] = calls
            save()
        assert all(len(c) == 1 for c in calls)
        ordered = sorted((c[0] for c in calls), key=lambda c: c['at'])
        report['gaps_ms'] = [b['at']-a['live'] for a,b in zip(ordered,ordered[1:])]
        report['playing'] = page.evaluate('Array.from(PubCastAudioDesk.peers.values(),p=>p.startFrame)')
        save()
        assert min(report['gaps_ms']) >= 1000, report
        assert len(report['playing']) == 4 and all(report['playing'])
        print('STARTED', report['gaps_ms'], flush=True)
        count = (seconds-5)//5+1
        schedule_scene_events(page, count, 5, initial=3)
        for elapsed in range(0, seconds, 30):
            page.wait_for_timeout(min(30, seconds-elapsed)*1000)
            checkpoint = page.evaluate("""()=>{
                const s=PubCast25DStudio.state();
                return {recording:s.recording, inputs:PubcastProgramAudio.inputs.size,
                        chunks:s.journal?.chunks, bytes:s.journal?.bytes,
                        gaps:Array.from(PubCastAudioDesk.peers.values(),p=>p.input.playoutGap??null)};
            }""")
            checkpoint['seconds'] = min(seconds,elapsed+30)
            report.setdefault('checkpoints', []).append(checkpoint)
            save()
            print('CHECKPOINT',checkpoint['seconds'],checkpoint['inputs'],checkpoint.get('chunks'),flush=True)
            if not checkpoint['recording']:
                report['alert'] = page.locator('#alert').inner_text()
                save()
                raise AssertionError('Recording stopped early, see startup.json')
        report['fault'] = page.evaluate('PubCastAudioDesk.lastFault')
        report['inputs_at_stop'] = page.evaluate('PubcastProgramAudio.inputs.size')
        probe = page.evaluate('sceneProbe')
        save()
        page.click('#recordStop')
        page.wait_for_function('!PubCast25DStudio.state().recording', timeout=45000)
        page.click('#stop')
        page.wait_for_function('!PubCast25DStudio.state().session')
        assert page.evaluate("device.d.stream.getTracks().every(t=>t.readyState==='ended')")
        for guest in guests:
            guest.wait_for_function("device.d.stream.getTracks().every(t=>t.readyState==='ended')")
    session = page.evaluate('async()=>(await PubCast25DStore.list())[0]')
    take = session['media']
    voices = [s for s in session['sourceTracks'] if s['kind']=='voice']
    report['preroll'] = [e['payload'] for e in session['events'] if e['type']=='recording.preroll']
    report['stems'] = len(voices)
    report['interruptions'] = [dict(reason=v.get('audioInterruption'),gaps=v.get('playoutGaps', []),
                                    duration_ms=v.get('durationMs')) for v in voices]
    report['voice_offsets_ms'] = [v['offsetMs']-take['offsetMs'] for v in voices]
    video, ref = tmp_path/'program.webm', tmp_path/'ref.webm'
    select = page.locator('#sessionList button')
    download_selected(page, select.filter(has_text='Take 1'), video)
    download_selected(page, select.filter(has_text='SYNC:'), ref)
    report['sha256'] = digest(video)
    page.reload()
    page.wait_for_function("document.documentElement.dataset.production25d==='ready'")
    restored = tmp_path/'reopened.webm'
    download_selected(page, select.filter(has_text='Take 1'), restored)
    report['reopened_sha256'] = digest(restored)
    report['coverage'] = coverage(restored, frequencies)
    report['audio'] = audio_packet_timing(restored)
    report['reference'] = audio_packet_timing(ref)
    report['raw_seconds'] = decoded_pulses(ref, packet_timing=False).tolist()
    report['timed_seconds'] = decoded_pulses(ref, packet_timing=True).tolist()
    report['clacker'] = measure(restored, ref, session, 30)
    save()
    report['actor'] = measure_scene(restored, take['syncWindow'], probe)
    save()
    assert not page.problems and not take['incomplete']
    assert report['sha256'] == report['reopened_sha256']
    assert len(voices) == 5 and all(v['bytes'] and not v.get('audioInterruption') and not v['incomplete'] for v in voices)
    assert not report['fault'] and report['inputs_at_stop'] == 5
    assert all(v['first'] > .01 and v['last'] > .01 and not v['missing'] for v in report['coverage'].values())
    assert max(map(abs, report['voice_offsets_ms'])) < 50
    ready, = report['preroll']
    assert ready['inputs']==5 and not ready['changed'] and ready['checkpointMs']>=2000
    assert ready['cueFrame']-ready['startFrame'] >= 2*ready['sampleRate']
    assert len(report['actor']) == count and all(abs(r['scene_minus_tone_ms']) < 250 for r in report['actor'])
    assert report['clacker']['matched'] == report['clacker']['expected_in_manifest'] > 0


def test_local_check_reuses_live_stream_and_saves_room_tone_before_cue(studio, tmp_path):
    page, _ = studio
    wait_for_actors(page)
    page.click('#start')
    instrument(page, 440)
    page.check('#mic')
    page.click('#checkMic')
    page.wait_for_function("document.querySelector('#checkMic').textContent==='RELEASE LOCAL MIC' && micMeter.value>.01")
    assert page.evaluate('PubCastAudioDesk.closed && calls.length===1')
    assert page.evaluate('async()=>!(await PubCast25DStore.listCaptures()).length')
    page.click('#micMute')
    page.wait_for_function("PubcastProgramAudio.inputs.get('local-microphone').muted")
    page.click('#micMute')
    page.click('#record')
    page.wait_for_function("rollCue.textContent.includes('ROOM TONE')")
    assert page.evaluate("PubcastProgramAudio.inputs.get('local-microphone').stream===device.d.stream && calls.length===1")
    page.wait_for_function("rollCue.textContent.includes('call action')")
    assert page.evaluate('PubCast25DStudio.state().journal.chunks') > 0
    page.click('#recordStop')
    page.wait_for_function('!PubCast25DStudio.state().recording')
    assert page.evaluate("!rollCue.textContent && device.d.stream.getTracks().every(t=>t.readyState==='ended')")
    session = page.evaluate('async()=>(await PubCast25DStore.list())[0]')
    mark, = [e['payload'] for e in session['events'] if e['type']=='recording.preroll']
    assert mark['cueFrame']-mark['startFrame'] >= 2*mark['sampleRate']
    assert mark['inputs']==1 and not mark['changed'] and mark['checkpointMs']>=2000
    path = tmp_path/'room.webm'
    download_selected(page, page.locator('#sessionList button').filter(has_text='Take 1'), path)
    level = coverage(path, [440])[440]
    assert level['windows'] >= 40 and level['first'] > .01 and not level['missing']
    assert not page.problems


def test_release_and_panic_end_checked_mic_before_record(studio, production_server):
    page, _ = studio
    wait_for_actors(page)
    page.click('#start')
    instrument(page, 440)
    page.check('#mic')
    for panic in (False, True):
        page.click('#checkMic')
        page.wait_for_function("document.querySelector('#checkMic').textContent==='RELEASE LOCAL MIC'")
        if panic:
            _, auth, api = production_server
            result = api.post('/api/production/panic',headers={'Authorization':'Bearer '+auth['access_token']})
            assert result.status_code == 200
        else:
            page.click('#checkMic')
        page.wait_for_function("device.d.stream.getTracks().every(t=>t.readyState==='ended')")
        assert page.evaluate('!PubcastProgramAudio.inputs.size && !PubCast25DStudio.state().recording')
    first, second = page.evaluate('calls')
    assert second['at'] - first['live'] >= 1000
    assert page.evaluate('async()=>!(await PubCast25DStore.listCaptures()).length')
    assert not page.problems


def test_studio_keeps_same_guest_after_transport_stall_and_marks_only_that_take(
        studio, production_server, production_browser, tmp_path):
    from tests.test_participant_audio_browser import contributor, bytes_for
    from tools.acceptance.test_recording_endurance import minimum_tone_amplitude
    page, _ = studio
    base, auth, _ = production_server
    wait_for_actors(page)
    page.click('#start')
    page.click('#audioOpen')
    page.wait_for_function("audioInvite.value.includes('room=')")
    room = page.evaluate('PubCastAudioDesk.reservation.room')
    ctx, guest = contributor(production_browser, base, auth, room, 440)
    try:
        page.wait_for_function('Array.from(PubCastAudioDesk.peers.values())[0]?.playing')
        peer_id = page.evaluate('Array.from(PubCastAudioDesk.peers.keys())[0]')
        worker, = [w for w in page.workers if w.url.endswith('/participant_audio_worker.js')]
        page.click('#record')
        page.wait_for_function("rollCue.textContent.includes('call action')")
        # Delay actual received messages once, including their original sequence
        # numbers. Leave the physical socket and the receiver process running.
        held = worker.evaluate("""() => new Promise(resolve=>{
          const dispatch=socket.onmessage, pending=[];
          socket.onmessage=e=>pending.push(e);
          setTimeout(()=>{
            socket.onmessage=dispatch;
            for(const event of pending)dispatch.call(socket,event);
            resolve(pending.filter(e=>e.data instanceof ArrayBuffer).length);
          },1250);
        })""")
        assert held >= 5
        page.wait_for_function("Array.from(PubCastAudioDesk.peers.values())[0]?.input.playoutGap?.endFrame")
        assert page.evaluate('id=>PubCastAudioDesk.peers.get(id)?.playing', peer_id)
        assert guest.evaluate('!PubCastAudioContribution.closed')
        guest.evaluate('tone.osc.frequency.value=880')
        page.wait_for_timeout(3000)
        page.click('#recordStop')
        page.wait_for_function('!PubCast25DStudio.state().recording')
        page.click('#record')
        page.wait_for_function("rollCue.textContent.includes('call action')")
        page.click('#recordStop')
        page.wait_for_function('!PubCast25DStudio.state().recording')
        assert page.evaluate('id=>PubCastAudioDesk.peers.get(id)?.playing', peer_id)
        page.reload()
        page.wait_for_function("document.documentElement.dataset.production25d==='ready'")
        session = page.evaluate('async () => (await PubCast25DStore.list())[0]')
        voices = [s for s in session['sourceTracks'] if s['kind']=='voice']
        assert len(voices)==2
        voice, = [s for s in voices if s.get('audioInterruption')]
        assert voice['audioInterruption']=='underflow'
        gap, = voice['playoutGaps']
        assert 0 < gap['endFrame']-gap['startFrame'] < 1.5*gap['sampleRate']
        print('RECOVERED', held, gap, flush=True)
        first, second = session['recordings']
        assert first['id']==voice['parentTakeId']
        assert not first['incomplete'] and not second['incomplete']
        assert page.locator('#sessionList button').filter(has_text='VOICE INTERRUPTED').count()==2
        for track in (first, voice):
            path = tmp_path/(track['id']+'.webm')
            path.write_bytes(bytes_for(page, session['id'], track['id']))
            pcm = decode(path)
            # A 100 ms projection cancels an 880 Hz source at the measured
            # 1.0125 catch-up rate. Check *every* 50 ms window and also
            # verify each independent one-second spectrum against that limit.
            for segment, hz in [(pcm[:48000], 440), (pcm[-48000:], 880)]:
                peak = np.abs(np.fft.rfft(segment)).argmax()
                assert abs(peak-hz) <= hz*.0125+.5, (peak,hz)
                assert minimum_tone_amplitude(segment, hz)>.01
        assert not page.problems
    finally:
        ctx.close()
