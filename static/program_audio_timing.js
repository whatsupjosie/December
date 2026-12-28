/* Per-input sample counters. The common clock is the Program AudioContext,
 * not the time a UI timer happened to run. No microphone samples leave here. */
(function(root){
'use strict';
const HZ=5, COUNT=60*HZ, LIMIT=5000;
const ms=n=>Math.round(n*10)/10 || 0;
class Window {
 constructor(){this.clear();}
 clear(){
  this.rows=[];this.first=null;this.previous=null;this.last=null;this.sum=0;
 }
 observe(frame,source,rate){
  if(!Number.isSafeInteger(frame)||frame<0||!Number.isFinite(source)||!Number.isFinite(rate)||rate<=0){
   this.clear();return;
  }
  const tick=Math.floor(frame*HZ/rate);
  if(this.last&&this.last.rate===rate){
   if(tick<=this.last.tick)return;
   if(tick!==this.last.tick+1)this.clear();
  }else this.clear();
  this.first??=frame;
  const offset=(source-frame)*1000/rate;
  this.previous=this.last;
  this.rows.push(offset);this.sum+=offset;
  if(this.rows.length>COUNT)this.sum-=this.rows.shift();
  const seconds=Math.min(60,Math.floor((frame-this.first)/rate));
  this.last={tick,frame,rate,reading:{offsetMs:ms(offset),meanMs:ms(this.sum/this.rows.length),
    frame,seconds,count:this.rows.length,ready:seconds>=60&&this.rows.length===COUNT}};
 }
 read(frame){
  // The worklet can post a future quantum before currentTime advances on
  // the UI thread. Retain the previous complete measurement, including its
  // own mean, until the matching render boundary becomes visible.
  const x=this.last?.frame>frame?this.previous:this.last;
  if(!x||!Number.isFinite(frame)||frame<x.frame||frame-x.frame>x.rate*.6)return null;
  return {...x.reading};
 }
}
// Negative corrections are advances. A live graph cannot read the future.
// Add one common hold so that every requested relative shift is realizable.
function plan(requests){
 if(!requests.length||requests.some(x=>!Number.isFinite(x)||Math.abs(x)>LIMIT))
   throw Error('Enter a signed correction between −5000 and +5000 ms for each feed.');
 const holdMs=Math.max(0,...requests.map(x=>-x));
 return {holdMs,delays:requests.map(x=>ms(x+holdMs))};
}
function measure(input,ctx){
 if(!input.timing)return null;
 if(ctx.state!=='running'||!input.stream.getAudioTracks().some(t=>t.enabled&&t.readyState==='live'&&!t.muted)){
  input.timing.clear();return null;
 }
 return input.timing.read(Math.round(ctx.currentTime*ctx.sampleRate));
}
function describe(mixer,input){
 const ctx=mixer.context;
 return {
   id:input.id,label:input.label,reference:input.clockReference,measurement:measure(input,ctx),
   correctionMs:input.correctionMs??0,delayMs:input.delayMs??0,holdMs:mixer.holdMs??0,
   sampleRate:ctx.sampleRate,atFrame:Math.round(ctx.currentTime*ctx.sampleRate)
 };
}
function snapshot(mixer){
 return Array.from(mixer.inputs.values(),input=>describe(mixer,input));
}
function apply(mixer,requests,mode='apply'){
 const inputs=Array.from(mixer.inputs.values());
 if(inputs.length!==requests.length||inputs.some((x,i)=>x.id!==requests[i].id||!x.delay))
   throw Error('Feed list changed or delay is unavailable. Review the board.');
 const values=requests.map((r,i)=>{
  if(mode==='reset')return 0;
  if(mode!=='auto')return r.ms;
  const m=measure(inputs[i],mixer.context);
  if(!m?.ready)throw Error('Wait for a complete minute on every feed.');
  return m.meanMs;
 });
 const {holdMs,delays}=plan(values);
 const at=mixer.context.currentTime;
 // One graph boundary for the whole desk. The pre-fader sources branch
 // upstream. No negative DelayNode time or accumulating repeated correction.
 for(const [i,input] of inputs.entries()){
  input.delay.delayTime.setValueAtTime(delays[i]/1000,at);
  input.delayMs=delays[i];input.correctionMs=values[i];
 }
 mixer.holdMs=holdMs;
 for(const input of inputs)mixer.notifyInputs('timing',input);
 return {holdMs,delays,corrections:values};
}
const loaded=new WeakMap();
function watchLocal(ctx,input){
 if(!ctx.audioWorklet)return;
 if(!loaded.has(ctx))loaded.set(ctx,ctx.audioWorklet.addModule('/static/program_audio_probe.js'));
 loaded.get(ctx).then(()=>{
  if(input.closed)return;
  const probe=input.clockProbe=new AudioWorkletNode(ctx,'pubcast-input-clock',{numberOfOutputs:0});
  probe.port.onmessage=({data})=>{
   if(!input.closed)input.timing.observe(data.frame,data.source,ctx.sampleRate);
  };
  input.source.connect(probe);
 }).catch(()=>input.timing.clear());
}
const api=Object.freeze({Window,plan,measure,describe,snapshot,apply,watchLocal,LIMIT});
root.PubCastFeedClock=api;
if(typeof module!=='undefined')module.exports=api;
})(typeof window==='undefined'?globalThis:window);
