"""Real signed-in Studio, two generated microphone feeds and local saved media."""
from contextlib import ExitStack

from tests.test_production25d_browser import (production_browser, production_server,
    production_data, production_password, wait_for_actors)
from tests.test_participant_audio_browser import contributor, bytes_for, decode, amplitude
from tests.test_admitted_guest_recording_browser import admit_source
from tools.acceptance.test_recording_endurance import studio
from tools.acceptance.test_microphone_startup import instrument


def test_live_desk_minute_auto_manual_and_pre_fader(studio, production_browser, production_server, tmp_path):
    page, _ = studio
    base, auth, api = production_server
    wait_for_actors(page)
    page.click('#start')
    page.click('#audioOpen')
    page.wait_for_function("audioInvite.value.includes('room=')")
    room = page.evaluate('PubCastAudioDesk.reservation.room')
    instrument(page, 440)
    page.check('#mic')
    page.click('#checkMic')
    page.wait_for_function("document.querySelector('#checkMic').textContent==='RELEASE LOCAL MIC'")
    with ExitStack() as home:
        lease = admit_source(home, tmp_path, 0, api, {'Authorization':'Bearer '+auth['access_token']})
    ctx, guest = contributor(production_browser, base, lease, room, 880)
    try:
        snap = 'PubCastFeedClock.snapshot(PubcastProgramAudio)'
        rows = page.locator('#feedTiming .ft-row')
        auto = page.locator('#feedTiming [data-timing=auto]')
        page.wait_for_function('PubcastProgramAudio.inputs.size===2', timeout=15000)
        # Observe each whole board atomically. A genuinely late update (over
        # 600 ms) is required to show unknown even during successive DOM calls.
        initial = page.wait_for_function("""()=>{
          const rows=document.querySelectorAll('#feedTiming .ft-row');
          const now=PubCastFeedClock.snapshot(PubcastProgramAudio);
          if(rows.length!==2 || !now.every(f=>f.measurement?.seconds>=2) ||
             rows[0].dataset.offset!=='aligned' || rows[1].dataset.offset!=='behind')return false;
          return {values:now.map(f=>f.measurement.offsetMs),
             sign:rows[1].querySelector('.ft-value').textContent,
             gated:document.querySelector('#feedTiming [data-timing=auto]').disabled};
        }""",timeout=15000).json_value()
        print('INITIAL',initial,flush=True)
        assert initial['gated'] and initial['sign'].startswith('−')
        assert initial['values'][0]==0 and initial['values'][1]<0
        guest_mean = rows.nth(1).locator('.ft-mean')
        guest_mean.scroll_into_view_if_needed()
        guest_mean.evaluate("b=>b.addEventListener('click',()=>b.dataset.copied=b.textContent,{once:true,capture:true})")
        guest_mean.click()
        mean = guest_mean.get_attribute('data-copied')
        copied = float(rows.nth(1).locator('input').input_value())
        print('COPIED', mean, copied, flush=True)
        assert mean and copied == float(mean.replace('−', '-')) and copied < 0
        page.locator('#feedTiming').screenshot(path=str(tmp_path/'board.png'))
        await_measure = page.wait_for_function("""()=>{
          const data=PubCastFeedClock.snapshot(PubcastProgramAudio);
          if(data.length!==2 || !data.every(f=>f.measurement) ||
             document.querySelector('#feedTiming [data-timing=auto]').disabled)return false;
          return data.map(f=>({measurement:f.measurement}));
        }""",timeout=85000).json_value()
        print('MINUTE', await_measure, flush=True)
        assert all(row['measurement']['count']==300 and row['measurement']['seconds']==60 for row in await_measure)
        auto.click()
        page.wait_for_timeout(400)
        applied = page.evaluate(snap)
        assert applied[0]['delayMs'] > 0 and applied[1]['delayMs'] == 0
        assert abs(applied[0]['delayMs']+applied[1]['correctionMs']) < .1
        page.click('#feedTiming [data-timing=reset]')
        assert all(f['delayMs']==0 for f in page.evaluate(snap))
        rows.nth(0).locator('input').fill('360')
        page.click('#feedTiming [data-timing=apply]')
        page.wait_for_timeout(1000)
        assert page.evaluate("Math.round(PubcastProgramAudio.inputs.get('local-microphone').delay.delayTime.value*1000)") == 360
        page.click('#record')
        page.wait_for_function("rollCue.textContent.includes('call action')")
        page.evaluate('device.o.frequency.value=660')
        page.wait_for_timeout(1800)
        page.click('#recordStop')
        page.wait_for_function('!PubCast25DStudio.state().recording')
        session = page.evaluate('async()=>(await PubCast25DStore.list())[0]')
        local, = [s for s in session['sourceTracks'] if s['sourceId']=='local-microphone']
        take = session['recordings'][-1]
        assert local['feedTiming']['start']['delayMs']==360
        assert local['feedTiming']['start']['measurement']['ready']
        assert local['feedTiming']['end']['atFrame']>local['feedTiming']['start']['atFrame']
        record, = [e['payload'] for e in session['events'] if e['type']=='recording.start']
        assert record['journal']==take['id'] and len(record['feedTiming'])==2
        assert any(e['type']=='audio.input.timing' and e['payload']['feedTiming']['delayMs']==360
                   for e in session['events'])
        starts = []
        for track in (local, take):
            path = tmp_path/(track['id']+'.webm')
            path.write_bytes(bytes_for(page, session['id'], track['id']))
            samples = decode(path)
            assert amplitude(samples, 440)>.01 and amplitude(samples[-48000:], 660)>.01
            starts.append(next(i for i in range(0, len(samples)-960, 960)
                               if amplitude(samples[i:i+960],660)>.025)/48)
        print('TONE STARTS MS', starts, flush=True)
        assert abs(starts[1]-starts[0]-360) < 80
        assert not page.problems
    finally:
        ctx.close()
