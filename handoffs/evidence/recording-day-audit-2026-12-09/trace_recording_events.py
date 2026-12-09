"""Observe actual recorder events and app finalization in unchanged browser tests."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest


TRACE = r"""() => {
  const Native = window.MediaRecorder;
  window.__recordingTrace = [];
  let next = 0;
  const trace = (kind, recorder, extra={}) => window.__recordingTrace.push({
    ms: performance.now(), kind, id: recorder?.__traceId,
    state: recorder?.state, ...extra
  });
  window.MediaRecorder = class extends Native {
    constructor(...args) {
      super(...args); this.__traceId = ++next;
      trace('construct', this, {tracks:this.stream.getTracks().map(t=>t.kind)});
      for (const name of ['start','dataavailable','stop','error']) {
        this.addEventListener(name, event => trace('native-'+name, this, {
          bytes: event.data?.size, trusted: event.isTrusted, error:event.error?.message
        }));
      }
    }
    set onstop(handler) {
      super.onstop = handler && (event => {
        trace('app-onstop', this, {event:event?.type || null, trusted:event?.isTrusted || false});
        return handler.call(this,event);
      });
    }
    get onstop() { return super.onstop; }
    start(...args) { trace('start-call',this); return super.start(...args); }
    stop(...args) {
      trace('stop-call',this);
      const result=super.stop(...args);
      trace('stop-return',this);
      return result;
    }
  };
  const store = window.PubCast25DStore;
  for (const name of ['readCapture','appendCapture','releaseCapture','save']) {
    const original = store[name];
    store[name] = function(...args) {
      trace('store-'+name+'-call',null,{capture: typeof args[0] === 'string' ? args[0] : args[0]?.id});
      const result = original.apply(this,args);
      Promise.resolve(result).then(value => trace('store-'+name+'-done',null,{
        chunks:value?.chunks?.length, bytes:value?.capture?.bytes,
      }),error=>trace('store-'+name+'-error',null,{error:error.message}));
      return result;
    };
  }
}"""


@pytest.fixture(autouse=True)
def observe_recording_events(request):
    if request.node.path.name != 'test_recording_integration_browser.py':
        yield
        return
    page, _ = request.getfixturevalue('studio')
    page.evaluate(TRACE)
    yield
    # Observe late native events after a failed assertion; this does not delay or
    # alter Stop/PANIC in the test itself.
    page.wait_for_timeout(500)
    record = page.evaluate("""async () => ({
      trace:window.__recordingTrace,
      recorders:(window.integrationRecorders||[]).map(r=>({id:r.__traceId,state:r.state,tracks:r.stream.getTracks().map(t=>({kind:t.kind,readyState:t.readyState}))})),
      chunks:window.__recorderChunks, state:PubCast25DStudio.state(),
      captures:(await PubCast25DStore.listCaptures()).map(c=>({id:c.id,bytes:c.bytes,nextIndex:c.nextIndex})),
      sessions:(await PubCast25DStore.list()).map(s=>({id:s.id,media:s.media})),
      status:document.querySelector('#captureStatus')?.textContent
    })""")
    record['page_errors'] = page.problems
    destination = Path(os.environ['PUBCAST_TRACE_DIR'])
    destination.mkdir(parents=True, exist_ok=True)
    (destination / (request.node.name + '.json')).write_text(json.dumps(record, indent=2))
