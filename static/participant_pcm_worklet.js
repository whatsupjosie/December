/* Receiver clocked by Web Audio, independent of studio drawing/main-thread work.
 * Sender contexts use this desk's exact sample rate; device conversion stays in
 * the browser's native MediaStreamSource. Equal nominal rates still leave
 * independent clocks. Reconcile small rate differences at host playout.
 */
const LEAD_SECONDS = .5;
// A delayed delivery consumes lead. A delayed host callback instead needs
// room for incoming real samples. Reserve these independently so recovery
// headroom does not increase nominal monitoring latency.
const STUDIO_LEAD_SECONDS = .75;
const STUDIO_RECOVERY_SECONDS = 1.75;
// A short missed playout deadline does not mean the ordered socket ended.
// Keep room for the catch-up burst without adding delay to a healthy line.
const STUDIO_STALL_SECONDS = 1.5;
const QUEUE_AVERAGE_SECONDS = 2;
// With two active guests the source's measured sample supply can differ
// from Program by 1% for over a minute. A larger queue alone only postpones
// the failure. Keep the ordinary room profile and bound Studio adjustment
// to 1.25% (about 22 cents), still using the measured FIFO and the same FIR.
const ROOM_CONTROL = {gain:.04, integral:0, tolerance:.1, limit:.005};
const STUDIO_CONTROL = {gain:.12, integral:.0036, tolerance:.055, limit:.0125};
const FILTER_RADIUS = 24;
const FILTER_PHASES = 256;
const FILTER_TAPS = FILTER_RADIUS * 2;
const FILTER_CUTOFF = .97;
const kernels = new Float32Array((FILTER_PHASES + 1) * FILTER_TAPS);

for (let phase = 0; phase <= FILTER_PHASES; phase++) {
 const offset = phase / FILTER_PHASES;
 let sum = 0;
 for (let tap = 0; tap < FILTER_TAPS; tap++) {
  const distance = tap - FILTER_RADIUS + 1 - offset;
  const angle = Math.PI * distance / FILTER_RADIUS;
  const window = .42 + .5 * Math.cos(angle) + .08 * Math.cos(2 * angle);
  const x = Math.PI * FILTER_CUTOFF * distance;
  const coefficient = FILTER_CUTOFF * (x ? Math.sin(x) / x : 1) * window;
  kernels[phase * FILTER_TAPS + tap] = coefficient;
  sum += coefficient;
 }
 for (let tap = 0; tap < FILTER_TAPS; tap++) kernels[phase * FILTER_TAPS + tap] /= sum;
}

class ParticipantPCM extends AudioWorkletProcessor {
 constructor(options){
  super();
  const studio=options.processorOptions.studioCapture===true;
  this.reportReady=options.processorOptions.reportReady===true;
  this.reportClock=options.processorOptions.reportClock===true;
  this.recoverStalls=studio&&options.processorOptions.recoverStalls===true;
  this.gap=null;
  this.control=studio?STUDIO_CONTROL:ROOM_CONTROL;
  this.clockBias=0;
  this.leadFrames=Math.ceil(sampleRate*(studio?STUDIO_LEAD_SECONDS:LEAD_SECONDS));
  this.capacity=this.leadFrames+Math.ceil(sampleRate*(studio?STUDIO_RECOVERY_SECONDS:1));
  this.ring=new Int16Array(this.capacity+FILTER_RADIUS);
  this.read=0;this.write=0;this.count=0;this.started=false;this.failed=false;
  this.receivedFrames=0;this.renderedFrames=0;this.firstReceiveFrame=null;this.lastReceiveFrame=null;this.startFrame=null;this.maxReceiveGapFrames=0;this.queueHistory=[];this.nextSnapshotFrame=currentFrame;
  this.nativeBoundaryBlocks=0;this.tailFrames=0;
  this.phase=0;this.consumedFrames=0;this.rate=1;this.averageQueue=0;this.targetQueue=0;
  if(options.processorOptions.rate!==sampleRate)throw Error('Audio sample rate mismatch');
  this.port.onmessage=e=>{
   if(e.data==='stop'){this.done=true;return;}
   if(this.failed||this.done)return;
   const data=new Int16Array(e.data);
   if(this.firstReceiveFrame===null){
    this.firstReceiveFrame=currentFrame;
    // The packet ends at first desk ingress. Anchor once, then follow
    // actual consumption including the fractional resampler phase.
    this.sourceOrigin=currentFrame-data.length;
   }
   if(this.lastReceiveFrame!==null)this.maxReceiveGapFrames=Math.max(this.maxReceiveGapFrames,currentFrame-this.lastReceiveFrame);
   this.lastReceiveFrame=currentFrame;this.receivedFrames+=data.length;
   if(this.count+data.length>this.capacity){this.fail('overflow',data.length);return;}
   const first=Math.min(data.length,this.ring.length-this.write);
   this.ring.set(data.subarray(0,first),this.write);
   if(first<data.length)this.ring.set(data.subarray(first));
   this.write=(this.write+data.length)%this.ring.length;
   this.count+=data.length;
  };
 }
 fail(reason,incomingFrames=0){
  if(this.failed)return;this.failed=true;
  // Numbers only, never microphone samples. Keep the last minute bounded.
  this.port.postMessage({fault:reason,diagnostic:{sampleRate,currentFrame,
   queuedFrames:this.count,capacityFrames:this.capacity,incomingFrames,
   receivedFrames:this.receivedFrames,renderedFrames:this.renderedFrames,
   consumedFrames:this.consumedFrames,playoutRate:this.rate,clockBias:this.clockBias,averageQueue:this.averageQueue,
   nativeBoundaryBlocks:this.nativeBoundaryBlocks,tailFrames:this.tailFrames,
   firstReceiveFrame:this.firstReceiveFrame,lastReceiveFrame:this.lastReceiveFrame,
   startFrame:this.startFrame,maxReceiveGapFrames:this.maxReceiveGapFrames,
   queueHistory:this.queueHistory}});
 }
 process(inputs,outputs){
  if(this.done)return false;
  const output=outputs[0]?.[0];if(!output||this.failed)return true;
  if(currentFrame>=this.nextSnapshotFrame){
   this.queueHistory.push({frame:currentFrame,queuedFrames:this.count,receivedFrames:this.receivedFrames,renderedFrames:this.renderedFrames});
   if(this.queueHistory.length>12)this.queueHistory.shift();
   this.nextSnapshotFrame=currentFrame+sampleRate*5;
  }
  if(!this.started){
   if(this.count<this.leadFrames)return true;
   this.started=true;this.startFrame=currentFrame;
   if(this.reportReady)this.port.postMessage({type:'playing',startFrame:currentFrame});
   // Use the nominal lead as the target. Packet boundaries can overshoot it.
   this.averageQueue=this.targetQueue=this.leadFrames;
  }
  if(this.gap){
   // The missing output remains silent. Resume with the next real input.
   // Late data still has to pass the worker's exact sequence check.
   if(!this.count){
    if(currentFrame-this.gap.startFrame>=sampleRate*STUDIO_STALL_SECONDS)this.fail('underflow');
    return true;
   }
   this.port.postMessage({type:'playout',gap:{...this.gap,endFrame:currentFrame}});
   this.gap=null;
  }
  if(this.reportClock){
   const tick=Math.floor(currentFrame*5/sampleRate);
   if(tick!==this.clockTick){
    this.clockTick=tick;
    this.port.postMessage({type:'clock',frame:currentFrame,source:this.sourceOrigin+this.consumedFrames+this.phase});
   }
  }
  // Smooth the packet-sized sawtooth before making small playout adjustments.
  this.averageQueue+=(this.count-this.averageQueue)*Math.min(1,output.length/(sampleRate*QUEUE_AVERAGE_SECONDS));
  const error=(this.averageQueue-this.targetQueue)/sampleRate;
  const {gain,integral,tolerance,limit}=this.control;
  const offset=Math.sign(error)*Math.max(0,Math.abs(error)-tolerance);
  // Proportional control alone spends the jitter reserve to correct steady
  // drift. Integrate persistent queue error in seconds to learn the bias.
  // Ignore packet ripple and never wind up against the playout limit.
  const adjustment=offset*gain;
  if(integral && offset && (this.clockBias+adjustment)*Math.sign(offset)<limit){
   const change=offset*integral*output.length/sampleRate;
   this.clockBias=Math.max(-limit,Math.min(limit,this.clockBias+change));
  }
  this.rate=1+Math.max(-limit,Math.min(limit,this.clockBias+adjustment));
  const end=this.phase+output.length*this.rate;
  const consumed=Math.floor(end);
  const passthrough=this.rate===1&&this.phase===0;
  const needed=passthrough?output.length:
   Math.max(consumed,Math.floor(this.phase+(output.length-1)*this.rate)+FILTER_RADIUS+1);
  const ring=this.ring;
  if(this.count<needed){
   // A symmetric filter needs future input beyond this render quantum.
   // Without that lookahead, deliver the actual remaining PCM at native
   // rate. Never read stale ring entries, extrapolate or discard a block.
   const available=Math.min(this.count,output.length);
   for(let i=0;i<available;i++)output[i]=ring[(this.read+i)%ring.length]/32768;
   this.read=(this.read+available)%ring.length;
   this.count-=available;this.consumedFrames+=available;this.renderedFrames+=available;
   if(available===output.length){
    this.nativeBoundaryBlocks++;
    this.phase=0;
   }else{
    // Web Audio initializes the unwritten part of the quantum to silence.
    this.tailFrames=available;
    if(this.recoverStalls){
     this.phase=0;
     this.gap={startFrame:currentFrame+available,endFrame:null,sampleRate,consumedFrames:this.consumedFrames};
     this.port.postMessage({type:'playout',gap:this.gap});
    }else this.fail('underflow');
   }
   return true;
  }
  for(let i=0;i<output.length;i++){
   if(passthrough){
    output[i]=ring[(this.read+i)%ring.length]/32768;
    continue;
   }
   const position=this.phase+i*this.rate;
   const index=Math.floor(position);
   const kernel=Math.round((position-index)*FILTER_PHASES)*FILTER_TAPS;
   let cursor=(this.read+index+ring.length-FILTER_RADIUS+1)%ring.length;
   let sample=0;
   for(let tap=0;tap<FILTER_TAPS;tap++){
    sample+=ring[cursor]*kernels[kernel+tap];
    if(++cursor===ring.length)cursor=0;
   }
   output[i]=sample/32768;
  }
  this.phase=end-consumed;this.read=(this.read+consumed)%ring.length;
  this.count-=consumed;this.consumedFrames+=consumed;this.renderedFrames+=output.length;return true;
 }
}
registerProcessor('participant-pcm',ParticipantPCM);
