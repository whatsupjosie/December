const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function receiver(studioCapture=false,recoverStalls=false,reportClock=false) {
 const messages=[];
 const context=vm.createContext({sampleRate:48000,currentFrame:0,Int16Array,
  AudioWorkletProcessor:class {constructor(){this.port={postMessage:value=>messages.push(value)};}},
  registerProcessor:(_,value)=>context.Processor=value});
 vm.runInContext(fs.readFileSync('static/participant_pcm_worklet.js','utf8'),context);
 const node=new context.Processor({processorOptions:{rate:48000,studioCapture,recoverStalls,reportClock}});
 return {node,messages,send(samples){node.port.onmessage({data:samples.buffer});},
  render(){const output=new Float32Array(128);node.process([],[[output]]);context.currentFrame+=128;return output;}};
}

test('Studio delivers real PCM across a 600 ms pause in packet delivery, then flags an actual stop',()=>{
 const r=receiver(true), packet=new Int16Array(4096).fill(4096);
 // Bound rounding at fractional filter phases to one float32 step at 1/8.
 const block=()=>assert.ok(r.render().every(s=>Math.abs(s-.125)<=2**-26));
 // Deliver 4096 samples every 32 real render quanta before the delay.
 for(let i=0;i<20;i++){
  r.send(packet);
  for(let k=0;k<32;k++){
   const output=r.render();
   if(r.node.started)assert.ok(output.every(s=>s===.125));
  }
 }
 assert.ok(r.node.started);
 for(let i=0;i<225;i++)block();
 for(let i=0;i<7;i++)r.send(packet);
 for(let i=0;i<32;i++)block();
 assert.equal(r.messages.length,0);
 for(let i=0;i<600;i++)r.render();
 assert.equal(r.messages.length,1);
 assert.equal(r.messages[0].fault,'underflow');
 assert.equal(r.messages[0].diagnostic.consumedFrames,27*4096);
});

test('diagnostics preserve exact FIFO samples and identify drained audio clock',()=>{
 const r=receiver(),samples=Int16Array.from({length:24576},(_,i)=>(i%65535)-32768);
 r.send(samples);
 const actual=[];
 for(let i=0;i<192;i++)actual.push(...r.render());
 assert.deepEqual(actual,Array.from(samples,s=>s/32768));
 assert.equal(r.messages.length,0);
 assert.ok(r.render().every(s=>s===0));
 assert.equal(r.messages.length,1);
 const {fault,diagnostic:d}=r.messages[0];
 assert.equal(fault,'underflow');assert.equal(d.queuedFrames,0);
 assert.equal(d.receivedFrames,24576);assert.equal(d.renderedFrames,24576);
 assert.equal(d.currentFrame,24576);assert.equal(d.lastReceiveFrame,0);
 assert.equal(d.startFrame,0);assert.equal(d.capacityFrames,72000);
 r.render();r.send(new Int16Array(4096));assert.equal(r.messages.length,1);
});

test('overflow reports rejected packet without consuming or replacing queued samples',()=>{
 const r=receiver();r.send(new Int16Array(70000));r.send(new Int16Array(4096));
 const {fault,diagnostic:d}=r.messages[0];
 assert.equal(fault,'overflow');assert.equal(d.queuedFrames,70000);
 assert.equal(d.incomingFrames,4096);assert.equal(d.receivedFrames,74096);
 assert.equal(d.renderedFrames,0);assert.ok(r.render().every(s=>s===0));
});

test('queue history is bounded over a long continuously fed receiver',()=>{
 const r=receiver();r.send(new Int16Array(24576));
 for(let i=0;i<48000*70/128;i++){
  r.render();r.send(new Int16Array(128));
 }
 r.send(new Int16Array(72000));
 const d=r.messages[0].diagnostic;
 assert.equal(d.queueHistory.length,12);
 assert.ok(d.queueHistory[0].frame>=48000*10);
 assert.equal(d.maxReceiveGapFrames,128);
 assert.ok(d.queueHistory.every(s=>s.queuedFrames===24576));
});

test('host keeps the fault through cleanup but clears it before opening a new desk',async()=>{
 const context=vm.createContext({window:{addEventListener(){}},console:{warn(){}},Date,DOMException});
 vm.runInContext(fs.readFileSync('static/participant_audio.js','utf8'),context);
 const desk=new context.window.PubCastParticipantAudio({mixer:{allowed:()=>true,inputSessionStops:new Set(),ensureContext(){throw Error('deliberate open failure');}}});
 desk.host=true;desk.closed=false;
 desk.receive({type:'fault',peer:'test',message:'underflow',diagnostic:{reason:'underflow'}});
 desk.receive({type:'left',peer:'test'});
 await desk.close();assert.equal(desk.lastFault.diagnostic.reason,'underflow');
 await assert.rejects(desk.open(),/deliberate open failure/);
 assert.equal(desk.lastFault,null);
});

for (const sourceRate of [0.998, 1.002]) {
 test('bounded clock correction sustains live PCM at source rate '+sourceRate,()=>{
  const r=receiver(), packet=new Int16Array(4096).fill(4096);
  for(let i=0;i<6;i++)r.send(packet);
  let inputClock=0, supplied=0;
  for(let block=0;block<48000*180/128;block++){
   inputClock+=128*sourceRate;
   if(inputClock-supplied>=packet.length){r.send(packet);supplied+=packet.length;}
   const output=r.render();
   if(block%375===0)assert.ok(output.every(sample=>Math.abs(sample-.125)<1e-6));
   if(r.messages.length)assert.fail(JSON.stringify(r.messages[0]));
  }
  assert.ok(Math.abs(r.node.rate-sourceRate)<.0003);
  assert.ok(r.node.count>4800&&r.node.count<48000);
  assert.ok(Math.abs(r.node.rate-1)<=.005);
 });
}


test('fractional playout preserves high-band tone amplitude',()=>{
 const r=receiver(), amplitude=16000, frequency=18000, angular=2*Math.PI*frequency/48000;
 const samples=Int16Array.from({length:24576},(_,i)=>Math.round(amplitude*Math.sin(angular*i)));
 r.send(samples);
 r.node.phase=.5;
 const actual=[];
 for(let block=0;block<32;block++)actual.push(...r.render());
 let error=0, reference=0;
 for(let i=128;i<actual.length;i++){
  const expected=amplitude/32768*Math.sin(angular*(i+.5));
  error+=(actual[i]-expected)**2;
  reference+=expected**2;
 }
 assert.ok(Math.sqrt(error/reference)<.01, '18 kHz fractional delay exceeded 1% RMS error');
});

test('missing filter lookahead cannot discard a complete voice block or a partial tail',()=>{
 for(const tail of [0,17]){
  const r=receiver(), samples=Int16Array.from({length:24576+tail},(_,i)=>i+1);
  r.send(samples);
  // A fractional position survives once the rate controller returns to unity.
  r.node.phase=.5;
  for(let i=0;i<191;i++)r.render();
  assert.equal(r.node.count,128+tail);
  assert.deepEqual([...r.render()],Array.from(samples.slice(191*128,192*128),s=>s/32768));
  assert.equal(r.messages.length,0);
  const end=r.render();
  assert.deepEqual([...end.slice(0,tail)],Array.from(samples.slice(192*128),s=>s/32768));
  assert.ok(end.slice(tail).every(x=>x===0));
  assert.equal(r.messages.length,1);
  const {fault,diagnostic:d}=r.messages[0];
  assert.equal(fault,'underflow');
  assert.equal(d.queuedFrames,0);
  assert.equal(d.tailFrames,tail);
  assert.equal(d.nativeBoundaryBlocks,1);
  assert.equal(d.renderedFrames,samples.length);
  assert.equal(d.consumedFrames,d.receivedFrames);
 }
});

test('Studio separates the monitoring lead from recovery capacity during a delayed receiver callback',()=>{
 const r=receiver(true),packet=new Int16Array(4096).fill(4096);
 for(let i=0;i<20;i++){
  r.send(packet);
  for(let j=0;j<32;j++)r.render();
 }
 assert.equal(r.node.leadFrames,36000);
 const before=r.node.consumedFrames;
 // Guest time advances 1.28 s without a corresponding host render.
 for(let i=0;i<15;i++)r.send(packet);
 assert.equal(r.messages.length,0);
 assert.equal(r.node.consumedFrames,before);
 assert.equal(r.node.count+before,35*4096);
 for(let i=0;i<480;i++)assert.ok(r.render().every(s=>Math.abs(s-.125)<=2**-26));
 assert.equal(r.node.count+r.node.consumedFrames,35*4096);
 assert.equal(r.messages.length,0);
 // A sustained failure is still bounded and explicit.
 for(let i=0;i<40;i++)r.send(packet);
 assert.equal(r.messages.length,1);
 assert.equal(r.messages[0].fault,'overflow');
 assert.equal(r.messages[0].diagnostic.capacityFrames,120000);
});

for(const [sourceRate,delay] of [[.99,330],[1.01,330],[.99,575]]){
 test('Studio keeps both clocks running at '+sourceRate+' with a '+delay+' ms transport stall',()=>{
  const r=receiver(true),packet=new Int16Array(4096).fill(4096);
  let accrued=0, sent=0, tested=false;
  for(let i=0;i<48000*130/128;i++){
   accrued+=128*sourceRate;
   if(i<375*110||i>=375*110+Math.ceil(delay*375/1000)){
    while(accrued-sent>=packet.length){r.send(packet);sent+=packet.length;}
   }
   const block=r.render();
   if(r.messages.length)assert.fail(r.messages[0].fault+' after '+i/375+' s');
   if(!r.node.started)continue;
   if(i%375===0)assert.ok(block.every(s=>Math.abs(s-.125)<1e-6));
   assert.ok(Math.abs(r.node.rate-1)<=.012501);
   assert.equal(r.node.consumedFrames+r.node.count,sent);
   if(i===375*105){assert.ok(Math.abs(r.node.rate-sourceRate)<.0005);tested=true;}
  }
  assert.ok(tested);
  assert.ok(r.node.count>0&&r.node.count<48000*1.1);
 });
}

test('ordered Studio audio resumes after starvation with the exact original tail and gap bounds',()=>{
 const r=receiver(true,true);
 const original=new Int16Array(36013).fill(4096);
 r.send(original);
 const result=[];
 for(let i=0;i<400;i++)result.push(...r.render());
 assert.equal(r.messages.length,1);
 const gap=r.messages[0].gap;
 // The receiver slows playout as the FIFO empties. Measure the first
 // unwritten output sample independently of the consumed input count.
 const firstSilent=result.findIndex(v=>v===0);
 assert.ok(firstSilent>=36013&&firstSilent<=36013/0.9875+1);
 assert.equal(gap.startFrame,firstSilent);
 assert.equal(gap.endFrame,null);
 assert.equal(gap.consumedFrames,36013);
 assert.equal(result[firstSilent-1],.125);
 assert.ok(result.slice(firstSilent).every(value=>value===0));
 r.send(new Int16Array(4096).fill(8192));
 const after=r.render();
 assert.equal(r.messages.length,2);
 assert.equal(r.messages[1].gap.startFrame,firstSilent);
 assert.equal(r.messages[1].gap.endFrame,400*128);
 assert.ok(Math.abs(after[64]-.25)<=2**-25);
 assert.equal(r.node.receivedFrames,r.node.consumedFrames+r.node.count);
 assert.equal(r.node.failed,false);
});

test('sustained absence remains an explicit terminal fault, privacy stop never resumes',()=>{
 for(const stop of [true,false]){
  const r=receiver(true,true);
  r.send(new Int16Array(36000).fill(4096));
  for(let i=0;i<300;i++)r.render();
  assert.equal(r.messages.length,1);
  if(stop)r.node.port.onmessage({data:'stop'});
  for(let i=0;i<620;i++)assert.ok(r.render().every(v=>v===0));
  assert.equal(r.messages.length,stop?1:2);
  if(!stop)assert.equal(r.messages[1].fault,'underflow');
  r.send(new Int16Array(4096).fill(8192));
  assert.ok(r.render().every(v=>v===0));
 }
});

test('the first packet anchors guest time and later clock readings follow fractional playout',()=>{
 const r=receiver(true,true,true),packet=new Int16Array(4096).fill(4096);
 for(let i=0;i<10;i++){
  r.send(packet);
  for(let j=0;j<32;j++)r.render();
 }
 const first=r.messages[0];
 assert.equal(first.type,'clock');
 assert.equal(first.source,-4096);
 assert.equal(first.frame,8*4096);
 for(let i=0;i<8;i++)r.send(packet);
 for(let i=0;i<240;i++){
  const source=-4096+r.node.consumedFrames+r.node.phase;
  const count=r.messages.length;
  r.render();
  if(r.messages.length>count)assert.equal(r.messages.at(-1).source,source);
 }
 assert.ok(r.messages.length>=4);
 assert.ok(r.node.phase>0);
});
