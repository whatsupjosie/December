"""Observe native recorder delivery and input frames without changing Stop timing."""
from __future__ import annotations
import json
import os
from pathlib import Path
import pytest
from trace_recording_events import TRACE

INPUTS = r"""() => {
  window.__recordingInputs = [];
  const Native = MediaRecorder;
  window.MediaRecorder = class extends Native {
    constructor(...args) {
      super(...args);
      const input = {id:this.__traceId,constructed:performance.now(),frames:0,firstFrame:null,lastFrame:null,
        processor:typeof MediaStreamTrackProcessor,tracks:this.stream.getTracks().map(t=>({kind:t.kind,readyState:t.readyState,muted:t.muted,settings:t.getSettings()}))};
      this.__inputObservation=input; window.__recordingInputs.push(input);
      const track=this.stream.getVideoTracks()[0];
      if(track && typeof MediaStreamTrackProcessor==='function') {
        const clone=track.clone();
        try {
          const reader=new MediaStreamTrackProcessor({track:clone}).readable.getReader();
          this.addEventListener('stop',()=>{reader.cancel().catch(()=>{});clone.stop();});
          (async()=>{
            try {
              for(;;) {
                const {value,done}=await reader.read(); if(done)break;
                const now=performance.now(); input.frames++; input.firstFrame ??= now; input.lastFrame=now;
                input.lastTimestamp=value.timestamp; value.close();
              }
            } catch(error) {input.error=error.message;}
          })();
        } catch(error) {input.error=error.message;clone.stop();}
      }
    }
    start(...args) {this.__inputObservation.started=performance.now();return super.start(...args);}
    stop(...args) {
      const input=this.__inputObservation;
      input.stopCalled=performance.now();input.framesAtStop=input.frames;
      return super.stop(...args);
    }
  };
}"""

@pytest.fixture(autouse=True)
def observe_recording_inputs(request):
    if request.node.path.name != 'test_recording_integration_browser.py':
        yield
        return
    page, _ = request.getfixturevalue('studio')
    page.evaluate(TRACE)
    page.evaluate(INPUTS)
    yield
    page.wait_for_timeout(500)
    record=page.evaluate("""async()=>({trace:window.__recordingTrace,inputs:window.__recordingInputs,
      captures:(await PubCast25DStore.listCaptures()).map(c=>({id:c.id,bytes:c.bytes,nextIndex:c.nextIndex})),
      sessions:(await PubCast25DStore.list()).map(s=>({id:s.id,bytes:s.media?.bytes})),
      status:document.querySelector('#captureStatus')?.textContent})""")
    record['page_errors']=page.problems
    destination=Path(os.environ['PUBCAST_TRACE_DIR']);destination.mkdir(parents=True,exist_ok=True)
    (destination/(request.node.name+'.json')).write_text(json.dumps(record,indent=2))
