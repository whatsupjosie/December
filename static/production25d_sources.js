/* Independent pre-fader voice recordings, using the same durable chunk journal
 * and backpressure behavior as the program take. Late arrivals become separate
 * clocked segments; a disconnected/rejoined source never overwrites a segment.
 */
(function(global){
'use strict';
const Store=global.PubCast25DStore,Capture=global.PubCast25DCapture,Core=global.PubCast25D;
class SourceRecordings {
 constructor({mixer,session,parentTakeId,owner,slate,references=[],onFailure=()=>{}}){
  Object.assign(this,{mixer,session,parentTakeId,owner,slate,references,onFailure});this.jobs=[];this.closed=false;
 }
 // Reserve all initial journals before starting any encoder. A source that
 // finishes admission later starts its own segment at its actual join time.
 async prepare(){
  this.unsubscribe=this.mixer.onInput((type,input)=>{
   if(type==='added'&&!this.closed)this.add(input).catch(this.onFailure);
   if(type==='playout'&&this.rolling&&!this.closed){
    const job=this.jobs.find(item=>item.input===input);
    if(!job)return;
    const gap=input.playoutGap;
    if(job.gaps.at(-1)?.startFrame===gap.startFrame)job.gaps[job.gaps.length-1]=gap;
    else job.gaps.push(gap);
    job.timing.playoutGaps=job.gaps;
   }
   if(type==='removed')for(const job of this.jobs)if(job.input===input)job.stop();
  });
  await Promise.all([...this.mixer.inputs.values(),...this.references].map(input=>this.add(input)));
 }
 start(){
  if(this.closed)throw Error('Source recording was cancelled');
  this.rolling=true;
  for(const job of this.jobs)job.start?.();
 }
 async add(input){
  if(this.closed)return;
  const mime=['audio/webm;codecs=opus','audio/webm','audio/mp4'].find(m=>MediaRecorder.isTypeSupported(m));
  if(!mime)throw Error('This browser cannot record independent audio sources');
  const recorder=new MediaRecorder(input.rawStream,{mimeType:mime,audioBitsPerSecond:128000});
  const id=this.parentTakeId+'-voice-'+Capture.id().slice(0,16);
  const timing={id,owner:this.owner,kind:'audio-source',parentTakeId:this.parentTakeId,
   session:structuredClone(this.session),sourceId:input.id,label:input.label,sourceKind:input.kind||'voice',
   syncReferenceId:input.syncReferenceId||null,mime:recorder.mimeType,
   startedAt:new Date().toISOString(),offsetMs:Date.now()-Date.parse(this.session.startedAt)};
  if(this.slate){
   timing.slate=this.slate;
   timing.title=[Core.slateTitle(this.slate),input.label].filter(Boolean).join(" · ");
  }
  let resolve,reject,stopped=false,settling=false,failure=null,renewing=false;
  const readTiming=()=>global.PubCastFeedClock.describe(this.mixer,input);
  const completion=new Promise((a,b)=>{resolve=a;reject=b;});completion.catch(()=>{});
  const job={input,timing,completion,gaps:[],ready:null,stop:()=>{
   if(stopped)return;
   stopped=true;
   if(job.cancel){job.cancel();return;}
   if(recorder.state!=='inactive'){
    if(timing.feedTiming)timing.feedTiming.end=readTiming();
    job.audioInterruption=input.audioInterruption||(job.gaps.length?'underflow':undefined);
    job.durationMs=Math.round(performance.now()-job.origin);
    recorder.stop();
   }
  }};this.jobs.push(job);
  const fail=e=>{failure=failure||e;this.onFailure(e);job.stop();};
  job.ready=(async()=>{
   await Store.beginCapture(timing);
   const writer=Capture.create({store:Store,id,owner:this.owner,session:this.session,timing,onFailure:fail});
   const timer=setInterval(async()=>{
    if(renewing)return;renewing=true;
    try{await Store.renewCapture(id,this.owner);}catch(e){if(!settling)fail(e);}finally{renewing=false;}
   },2000);
   recorder.ondataavailable=e=>{
    if(!e.data?.size)return;
    if(timing.feedTiming&&!stopped)timing.feedTiming.end=readTiming();
    writer.push(e.data,job.durationMs??Math.round(performance.now()-job.origin));
   };
   recorder.onerror=e=>fail(e.error||Error('Source audio encoder failed'));
   recorder.onstop=async()=>{
    if(settling)return;settling=true;
    job.durationMs??=Math.round(performance.now()-job.origin);
    try{
     const pending=await writer.settle();failure=failure||pending.error||input.failure;
     const record=await Store.readCapture(id),blob=await Capture.assemble(record,pending.pending);
     const source={id,parentTakeId:this.parentTakeId,sourceId:input.id,label:input.label,kind:timing.sourceKind,syncReferenceId:timing.syncReferenceId,
      mime:blob.type,bytes:blob.size,startedAt:timing.startedAt,offsetMs:timing.offsetMs,
       ...(job.audioInterruption?{audioInterruption:job.audioInterruption}:{}),
       ...(job.gaps.length?{playoutGaps:job.gaps}:{}),
       ...(timing.feedTiming?{feedTiming:timing.feedTiming}:{}),
      ...(timing.slate?{slate:timing.slate,title:timing.title,timecode:Core.stageTimecode(timing.offsetMs)}:{}),
      durationMs:job.durationMs,preFader:true,incomplete:!!failure};
     await Store.saveSource(this.session,source,blob,{id,owner:this.owner});
     this.session.sourceTracks=[...(this.session.sourceTracks||[]).filter(s=>s.id!==id),source];
     resolve(source);
    }catch(e){await Store.releaseCapture(id,this.owner).catch(()=>{});this.onFailure(e);reject(e);}
    finally{clearInterval(timer);}
   };
   job.cancel=()=>{
    clearInterval(timer);job.cancel=null;job.start=null;
    Store.releaseCapture(id,this.owner).then(()=>resolve(null),reject);
   };
   if(stopped||this.closed||(!input.reference&&!this.mixer.inputs.has(input.id))){
    job.cancel();return;
   }
   job.start=()=>{
    if(input.timing)timing.feedTiming={start:readTiming()};
    const now=Date.now();
    timing.startedAt=new Date(now).toISOString();timing.offsetMs=now-Date.parse(this.session.startedAt);
    job.origin=performance.now();
    try{recorder.start(1000);}
    catch(e){job.cancel();throw e;}
    job.start=null;job.cancel=null;
   };
   if(this.rolling)job.start();
  })();
  try{await job.ready;}catch(e){reject(e);throw e;}
 }
 end(){
  if(this.closed)return;
  this.closed=true;this.unsubscribe?.();
  for(const job of this.jobs)job.stop();
 }
 async stop(){
  this.end();
  await Promise.allSettled(this.jobs.map(j=>j.ready));
  const results=await Promise.allSettled(this.jobs.map(j=>j.completion));
  const failure=results.find(r=>r.status==='rejected');if(failure)throw failure.reason;
  return results.map(r=>r.value).filter(Boolean);
 }
}
global.PubCast25DSourceRecordings=SourceRecordings;
})(window);
