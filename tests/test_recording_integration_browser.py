"""Integrated journal keeps ordinary short-stop and immediate PANIC contracts."""
import json

from tests.test_production25d_browser import production_browser, production_server, studio, wait_for_actors


def delay_first_delivery(page, timeslice):
    # Use the real encoder; suppress explicit flushing and choose its delivery
    # timeslice to exercise Stop before the first dataavailable notification.
    page.evaluate("""timeslice => {
      const Native = MediaRecorder;
      window.MediaRecorder = class extends Native {
        constructor(...args) { super(...args); window.integrationRecorder = this;
          this.__nativeStartSeen = false;
          this.addEventListener('start', () => { this.__nativeStartSeen = true; });
          (window.integrationRecorders = window.integrationRecorders || []).push(this); }
        start() { return super.start(timeslice); }
        requestData() {}
      };
    }""", timeslice)
    wait_for_actors(page)
    page.click('#start')
    page.click('#record')
    page.wait_for_function('PubCast25DStudio.state().recording')
    if timeslice == 60000:
        # The synchronous recording state can precede actual encoder startup.
        # Exercise PANIC on a started encoder with no delivered chunks.
        page.wait_for_function("integrationRecorders.find(r => r.stream.getVideoTracks().length).__nativeStartSeen")
        assert page.evaluate("window.__recorderChunks") == 0


def test_short_stop_waits_for_native_media_and_commits_journal(studio):
    page, _ = studio
    delay_first_delivery(page, 1400)
    result = page.evaluate("""async () => {
      const started = performance.now();
      await PubCast25DStudio.stopRecording();
      const session = (await PubCast25DStore.list())[0];
      const saved = await PubCast25DStore.read(session.id);
      return {elapsed:performance.now()-started, bytes:saved.blob.size,
        incomplete:session.media.incomplete, journals:(await PubCast25DStore.listCaptures()).length};
    }""")
    assert result['elapsed'] >= 500
    assert result['bytes'] > 1000
    assert not result['incomplete'] and result['journals'] == 0
    assert page.problems == []


def test_panic_interrupts_an_already_waiting_ordinary_stop(studio):
    page, _ = studio
    delay_first_delivery(page, 60000)
    page.wait_for_timeout(500)  # encoder has frames, but has delivered no chunks
    result = page.evaluate("""async () => {
      const ordinary = PubCast25DStudio.stopRecording();
      await new Promise(resolve => setTimeout(resolve, 50));
      const started = performance.now();
      const immediate = PubCast25DStudio.stopRecording({immediate:true});
      while (integrationRecorder.state !== 'inactive') {
        if (performance.now()-started > 1000) throw Error('PANIC waited for encoder delivery');
        await new Promise(resolve => setTimeout(resolve, 10));
      }
      const elapsed = performance.now()-started;
      await Promise.all([ordinary, immediate]);
      return {elapsed, bytes:(await PubCast25DStore.read((await PubCast25DStore.list())[0].id)).blob.size};
    }""")
    assert result['elapsed'] < 1000
    assert result['bytes'] > 1000
    assert page.problems == []


def test_panic_stops_the_encoder_without_waiting_for_any_timer(studio):
    """2026-11-13: PANIC used to rely on the ordinary Stop's 100 ms poll noticing a
    flag. Browsers slow timers in background tabs, so that poll can take a second or
    longer. Here every short timer is held for five seconds; PANIC must still stop
    every encoder (program and independent sources) inside the PANIC call itself."""
    page, _ = studio
    delay_first_delivery(page, 60000)
    page.wait_for_timeout(500)
    result = page.evaluate("""async () => {
      const nativeTimeout = window.setTimeout;
      window.setTimeout = (fn, ms, ...rest) => nativeTimeout(fn, ms <= 200 ? 5000 : ms, ...rest);
      try {
        const ordinary = PubCast25DStudio.stopRecording();
        await Promise.resolve();
        const before = integrationRecorders.map(r => r.state);
        const immediate = PubCast25DStudio.stopRecording({immediate:true});
        const after = integrationRecorders.map(r => r.state);
        window.setTimeout = nativeTimeout;
        await Promise.all([ordinary, immediate]);
        const sessions = await PubCast25DStore.list();
        return {before, after, sessions: sessions.length,
          bytes:(await PubCast25DStore.read(sessions[0].id)).blob.size};
      } finally { window.setTimeout = nativeTimeout; }
    }""")
    # The program encoder and every independent voice/reference encoder.
    assert len(result['before']) >= 2 and set(result['before']) == {'recording'}
    assert set(result['after']) == {'inactive'}
    assert result['sessions'] == 1 and result['bytes'] > 1000
    assert page.problems == []


def test_panic_waits_for_native_final_data_before_finishing_the_journal(studio, tmp_path):
    """Run the waiting Stop poll before the real encoder's queued final events.

    This controls task order, not encoder output: the real MediaRecorder supplies
    the final bytes, and Chromium independently decodes the saved take afterward.
    PANIC must inactivate every encoder synchronously while journal finalization
    remains owned by the browser's real stop event.
    """
    page, _ = studio
    delay_first_delivery(page, 60000)
    # Establish real video input, rather than guessing that a fixed sleep gave
    # the canvas capture stream time to produce a frame.
    page.evaluate("""async () => {
      const recorder = integrationRecorders.find(r => r.stream.getVideoTracks().length);
      const video = document.createElement('video');
      video.muted = true; video.srcObject = new MediaStream(recorder.stream.getVideoTracks());
      document.body.append(video);
      try {
        const frames = new Promise(resolve => {
          let count = 0;
          const next = () => video.requestVideoFrameCallback(() => ++count >= 3 ? resolve() : next());
          next();
        });
        await video.play(); await frames;
      } finally { video.pause(); video.srcObject = null; video.remove(); }
    }""")
    result = page.evaluate("""async () => {
      const recorder = integrationRecorders.find(r => r.stream.getVideoTracks().length);
      const events = [];
      recorder.addEventListener('dataavailable', e => events.push({event:'dataavailable',bytes:e.data.size,trusted:e.isTrusted}));
      recorder.addEventListener('stop', e => events.push({event:'stop',trusted:e.isTrusted}));
      const finish = recorder.onstop;
      recorder.onstop = event => {
        events.push({event:'finish',native:event?.type === 'stop',trusted:!!event?.isTrusted});
        return finish.call(recorder,event);
      };
      const nativeTimeout = window.setTimeout, polls = [];
      let ordinary;
      window.setTimeout = (fn, ms, ...args) => {
        if (ms === 100) { polls.push(() => fn(...args)); return 0; }
        return nativeTimeout(fn, ms, ...args);
      };
      try { ordinary = PubCast25DStudio.stopRecording(); }
      finally { window.setTimeout = nativeTimeout; }
      if (polls.length !== 1) throw Error('ordinary Stop did not enter its initial media wait');
      const immediate = PubCast25DStudio.stopRecording({immediate:true});
      const states = integrationRecorders.map(r => r.state);
      // The platform has synchronously inactivated the real encoder. Run the
      // already-scheduled ordinary Stop poll before native final-event delivery.
      polls[0]();
      await Promise.resolve(); await Promise.resolve();
      const beforeDelivery = events.slice();
      const outcomes = await Promise.allSettled([ordinary, immediate]);
      const sessions = await PubCast25DStore.list();
      const result = {states,beforeDelivery,events,outcomes:outcomes.map(o=>({status:o.status,error:o.reason?.message})),
        sessions:sessions.length,bytes:0,decoded:null};
      const saved = sessions[0] && await PubCast25DStore.read(sessions[0].id);
      if (!saved?.blob?.size) return result;
      const video = document.createElement('video'), url = URL.createObjectURL(saved.blob);
      video.muted = true; video.src = url; document.body.append(video);
      let decoded;
      try {
        const frame = new Promise(resolve => video.requestVideoFrameCallback((_,metadata) => resolve(metadata)));
        await video.play(); await frame;
        decoded = {width:video.videoWidth,height:video.videoHeight};
      } finally { video.pause(); video.removeAttribute('src'); video.load(); video.remove(); URL.revokeObjectURL(url); }
      return {...result,bytes:saved.blob.size,decoded};
    }""")
    (tmp_path / 'panic-native-event-order.json').write_text(json.dumps(result, indent=2))
    assert len(result['states']) >= 2 and set(result['states']) == {'inactive'}
    assert result['beforeDelivery'] == [], 'journal finalization preceded the real native final events'
    assert len(result['events']) == 3 and result['events'][0]['event'] == 'dataavailable'
    assert result['events'][0]['bytes'] > 1000 and result['events'][0]['trusted'] is True
    assert [event for event in result['events'] if event['event'] == 'finish'] == [
        {'event': 'finish', 'native': True, 'trusted': True}]
    assert [event for event in result['events'] if event['event'] == 'stop'] == [
        {'event': 'stop', 'trusted': True}]
    assert all(outcome['status'] == 'fulfilled' for outcome in result['outcomes'])
    assert result['sessions'] == 1 and result['bytes'] > 1000
    assert result['decoded'] == {'width': 1280, 'height': 720}
    assert page.problems == []


def test_an_empty_durable_capture_journal_remains_an_explicit_failure(studio):
    """A stop with no encoded media must never become a successful empty take."""
    page, _ = studio
    result = page.evaluate("""async () => {
      const id = 'zero-media-' + crypto.randomUUID(), owner = 'empty-journal-test';
      await PubCast25DStore.beginCapture({id,owner,session:{id:'empty-session'},mime:'video/webm'});
      const record = await PubCast25DStore.readCapture(id);
      let error = null;
      try { await PubCast25DCapture.assemble(record); }
      catch (caught) { error = caught.message; }
      await PubCast25DStore.releaseCapture(id,owner);
      return {error,bytes:record.capture.bytes,chunks:record.chunks.length,
        sessions:(await PubCast25DStore.list()).length,
        retained:(await PubCast25DStore.listCaptures()).some(c=>c.id===id)};
    }""")
    assert result['error'] == "No encoded media reached this take's journal"
    assert result['bytes'] == 0 and result['chunks'] == 0
    assert result['sessions'] == 0 and result['retained'] is True
    assert page.problems == []
