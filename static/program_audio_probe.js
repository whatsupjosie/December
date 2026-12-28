/* Passive local input counter. A stream already resampled by the browser
 * joins the mixer on this frame. This cannot measure hardware latency. */
'use strict';
class InputClock extends AudioWorkletProcessor {
 process(inputs){
  const n=inputs[0]?.[0]?.length;
  const tick=Math.floor(currentFrame*5/sampleRate);
  if(!n){
   if(this.source!=null)this.port.postMessage({frame:currentFrame,source:null});
   this.source=null;this.tick=null;
   return true;
  }
  this.source??=currentFrame;
  if(this.tick!==tick){
   this.port.postMessage({frame:currentFrame,source:this.source});
   this.tick=tick;
  }
  this.source+=n;
  return true;
 }
}
registerProcessor('pubcast-input-clock',InputClock);
