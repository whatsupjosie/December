/* Authenticated one-way PCM contribution; one canonical program mixer.
 * Ordered frames, bounded playout lead and strict latency/backpressure bounds.
 * Receiver-clock compensation is bounded; gaps still disconnect explicitly.
 */
(function(global){
'use strict';
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
// Browser prompts cannot be revoked once shown. Retire a late stream before
// it reaches any mixer. Stop waiting well inside the relay's 20 s lease.
async function microphone(check){
 if(!navigator.mediaDevices?.getUserMedia)throw Error('Microphone capture unavailable');
 const deadline=Date.now()+14000;
 let retired=false,timer;
 const request=navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true},video:false});
 const validate=()=>{
  check();
  if(retired||Date.now()>=deadline)throw Error('Microphone permission timed out. Try connecting again.');
 };
 try{
  return await Promise.race([request.then(stream=>{
   try{validate();return stream;}catch(e){stream.getTracks().forEach(t=>t.stop());throw e;}
  }),new Promise((_,reject)=>{
   timer=setInterval(()=>{try{validate();}catch(e){reject(e);}},100);
  })]);
 }finally{retired=true;clearInterval(timer);}
}
class ParticipantAudio {
 constructor({mixer=global.PubcastProgramAudio,onState=()=>{}}={}){
  this.mixer=mixer;this.onState=onState;this.peers=new Map();this.closed=true;this.generation=0;this.lastFault=null;
  this.localBusy=false;this.localAfter=0;
 }
 report(message){this.onState(message,{closed:this.closed});}
 async request(path,method='GET',body,key){
  const response=await fetch('/api/participant-audio/'+path.replace(/^\//,''),{method,cache:'no-store',
   headers:{...(body?{'Content-Type':'application/json'}:{}),...(key?{'X-Audio-Key':key}:{})},
   body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(5000)});
  if(!response.ok){let detail;try{detail=(await response.json()).detail;}catch(_){}
   throw Error(typeof detail==='string'?detail:'Audio connection HTTP '+response.status);}
  return response.json();
 }
 check(generation){if(this.closed||generation!==this.generation)throw new DOMException('Audio connection canceled','AbortError');}
 startup(r,step,ticket){
  return this.request('/rooms/'+r.room+'/peers/'+r.peer+'/startup','POST',{step,ticket},r.key);
 }
 async waitTurn(r,check,ticket){
  const until=Date.now()+60000;
  while(Date.now()<until){
   check();
   const sent=Date.now();
   const turn=await this.startup(r,'wait',ticket);check();
   if(Date.now()-sent>=5000)throw Error('Microphone startup response expired. Please retry.');
   if(turn.granted===true)return;
   if(turn.granted!==false)throw Error('Audio desk cannot sequence microphones');
   await pause(180);
  }
  throw Error('Microphone queue timed out. Please reconnect.');
 }
 async localMicrophone(check){
  if(this.localBusy)throw Error('Local microphone already starting');
  const generation=this.generation,r=this.reservation;
  const valid=()=>{
   check();
   if(generation!==this.generation||(!this.closed&&(!r||!this.host)))throw Error('Audio desk changed. Check microphones again.');
  };
  let ticket,stream;
  this.localBusy=true;
  try{
   while(performance.now()<this.localAfter){valid();await pause(100);}
   valid();
   if(r){
    ({ticket}=await this.startup(r,'local'));
    if(!ticket)throw Error('Local microphone could not join the queue');
    await this.waitTurn(r,valid,ticket);
   }
   try{
    valid();stream=await microphone(valid);
    if(!stream.getAudioTracks().some(t=>t.readyState==='live'))throw Error('No live local microphone');
   }finally{this.localAfter=performance.now()+1000;}
   if(ticket){await this.startup(r,'release',ticket);ticket=null;}
   valid();return stream;
  }catch(e){
   stream?.getTracks().forEach(t=>t.stop());
   if(ticket)await this.startup(r,'release',ticket).catch(()=>{});
   throw e;
  }finally{this.localBusy=false;}
 }
 // Capture the membership before opening the local mic. Losing a queued
 // participant must not turn Record into a successful, smaller take.
 async preflight(check){
  const generation=this.generation,r=this.reservation;
  const valid=()=>{
   check();
   if(this.generation!==generation||(!this.closed&&(!r||!this.host)))throw Error('Audio desk changed. Check microphones again.');
  };
  valid();
  if(!r)return async()=>valid();
  const snapshot=async()=>{valid();const s=await this.startup(r,'status');valid();return s;};
  const initial=await snapshot(),until=Date.now()+60000;
  let readyAfter=performance.now()+1000;
  return async(final=false)=>{
   do{
    const s=await snapshot();
    if(s.departures!==initial.departures)throw Error('A microphone left during setup. Check the desk and press Record again.');
    const live=!s.pending&&s.guests.length===this.peers.size&&s.guests.every(id=>this.peers.get(id)?.playing);
    if(live&&performance.now()>=readyAfter)return;
    if(final)throw Error('Microphone lineup changed. Check the desk and press Record again.');
    if(!live)readyAfter=performance.now()+250;
    await pause(160);
   }while(Date.now()<until);
   throw Error('Waiting for live audio timed out. Check the microphone connections.');
  };
 }
 async socket(generation,rate=0){
  // The verified session cookie authenticates the socket; bearer tokens never
  // enter URLs. The capability is sent only after the same-origin handshake.
  const verified=await fetch('/api/auth/verify');if(!verified.ok)throw Error('Sign in before connecting audio');this.check(generation);
  const r=this.reservation,url=new URL('/api/participant-audio/rooms/'+r.room+'/peers/'+r.peer+'/media',location.href);
  url.protocol=location.protocol==='https:'?'wss:':'ws:';
  const worker=this.worker=new Worker('/static/participant_audio_worker.js');
  await new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>{reject(Error('Audio connection timed out'));},5000);
   worker.onerror=()=>{clearTimeout(timer);reject(Error('Audio worker failed'));};
   worker.onmessage=e=>{if(e.data.type==='ready'){clearTimeout(timer);resolve();}
    else if(e.data.type==='error'){clearTimeout(timer);reject(Error(e.data.message));}};
   worker.postMessage({type:'open',url:url.href,key:r.key,host:this.host,rate});
  });this.check(generation);
  worker.onerror=()=>{if(generation===this.generation)this.fail(Error('Audio worker failed'));};
  worker.onmessage=e=>{if(this.closed||generation!==this.generation)return;
   if(e.data.type==='sender-timing'){this.senderTiming=e.data;return;}
   try{this.receive(e.data);}catch(error){this.fail(error);}};
 }
 async open(){
  if(!this.closed)throw Error('Close the current audio connection first');
  if(this.localBusy)throw Error('Wait for the local microphone to finish starting');
  if(!this.mixer?.allowed())throw Error('Audio contributions are blocked in this room');
  const generation=++this.generation;this.closed=false;this.host=true;this.lastFault=null;
  try{
   await this.mixer.ensureContext().resume();this.check(generation);
   while(performance.now()<this.localAfter){await pause(100);this.check(generation);}
   const r=await this.request('/rooms','POST');await this.adopt(r,generation);
   await this.mixer.context.audioWorklet.addModule('/static/participant_pcm_worklet.js');this.check(generation);
   await this.socket(generation,this.mixer.context.sampleRate);
   this.stopWithMixer=()=>this.close().catch(()=>{});this.mixer.inputSessionStops.add(this.stopWithMixer);
   this.report('Audio desk open. Participants choose when to connect their microphones.');return r.room;
  }catch(e){if(generation===this.generation)await this.close();throw e;}
 }
 async adopt(reservation,generation){
  if(this.closed||generation!==this.generation){await this.request('/rooms/'+reservation.room+'/peers/'+reservation.peer,'DELETE',null,reservation.key);this.check(generation);}
  this.reservation=reservation;
 }
 async join(room,{consent=false,stream=null}={}){
  if(!this.closed)throw Error('Leave the current audio connection first');
  if(!consent)throw Error('Consent to send and record your microphone is required');
  if(/dressing/.test(location.pathname)||this.mixer?.room==='dressing')throw Error('Leave the dressing room before contributing audio');
  const generation=++this.generation;this.closed=false;this.host=false;this.senderTiming=null;
  try{
   this.report('Waiting for the audio desk to start your microphone…');
   const r=await this.request('/rooms/'+encodeURIComponent(room)+'/peers','POST',{consent:true});await this.adopt(r,generation);
   await this.waitTurn(r,()=>this.check(generation));this.check(generation);
   this.report('Starting your microphone. Allow access within 14 seconds.');
   const media=stream||await microphone(()=>this.check(generation));
   if(this.closed||generation!==this.generation){media.getTracks().forEach(t=>t.stop());this.check(generation);}
   this.stream=media;if(!media.getAudioTracks().some(t=>t.readyState==='live'))throw Error('No live microphone audio track');
   // Use the Studio's render budget at ingress too, before relay buffering.
   this.context=new AudioContext({sampleRate:r.sample_rate,latencyHint:0.093});await this.context.resume();this.check(generation);
   if(this.context.sampleRate!==r.sample_rate)throw Error('This device cannot match the production audio sample rate');
   await this.context.audioWorklet.addModule('/static/blackbox_pcm_worklet.js');this.check(generation);
   await this.socket(generation,this.context.sampleRate);this.check(generation);
   const track=media.getAudioTracks().find(t=>t.readyState==='live');
   let direct;
   // Native-rate input can go straight to the existing PCM socket worker.
   // Keep browser resampling for devices with a differing or unknown rate.
   if(global.MediaStreamTrackProcessor&&global.AudioData&&track?.getSettings?.().sampleRate===r.sample_rate){
    try{
     this.processor=new global.MediaStreamTrackProcessor({track,maxBufferSize:64});
     direct=this.processor.readable;
     this.worker.postMessage({type:'track',stream:direct},[direct]);
    }catch(e){
     if(direct?.locked)throw e;
     await direct?.cancel();
     this.processor=null;direct=null;
     this.check(generation);
    }
   }
   if(direct){
    const ctx=this.context;
    // Never silently join two parts of a microphone stream after suspension.
    ctx.onstatechange=()=>{
     if(ctx.state!=='running'&&generation===this.generation&&!this.closed)
       this.worker?.postMessage({type:'cease'});
    };
    ctx.onstatechange();
   }else{
    this.source=this.context.createMediaStreamSource(media);
    this.node=new AudioWorkletNode(this.context,'blackbox-pcm',{processorOptions:{measure:true}});
    this.worker.postMessage({type:'send',port:this.node.port},[this.node.port]);
    this.source.connect(this.node);this.node.connect(this.context.destination);
   }
   media.getAudioTracks().forEach(t=>t.addEventListener('ended',()=>{
    // A queued event from a retired microphone must not close its replacement.
    if(!this.closed&&generation===this.generation&&this.stream===media)this.close().catch(()=>{});
   },{once:true}));
   this.report('Microphone connected. The director can record your voice.');
  }catch(e){if(generation===this.generation)await this.close();throw e;}
 }
 receive(event){
  if(event.type==='error'){this.fail(Error(event.message));return;}
  if(!this.host)throw Error('Unexpected return audio');
  if(event.type==='clock'){
   this.peers.get(event.peer)?.input.timing?.observe(event.frame,event.source,this.mixer.context.sampleRate);
   return;
  }
  if(event.type==='playout'){
   const peer=this.peers.get(event.peer);if(!peer)return;
   peer.playing=event.gap.endFrame!==null;
   peer.input.timing?.clear();
   peer.input.playoutGap=event.gap;
   this.mixer.notifyInputs('playout',peer.input);
   this.report(peer.playing?'Guest audio resumed. Review the interruption on the voice track.':
    'Guest audio interrupted. Waiting for ordered audio to resume…');
   return;
  }
  if(event.type==='playing'){
   const peer=this.peers.get(event.peer);
   if(peer){peer.playing=true;peer.startFrame=event.startFrame;this.report('Participant microphone live on the mixer.');}
   return;
  }
  if(event.type==='left'||event.type==='fault'){
   if(event.type==='fault'){
    const input=this.peers.get(event.peer)?.input;
    const reason=event.diagnostic?.reason;
    if(input)input.audioInterruption=['underflow','overflow'].includes(reason)?reason:'delivery';
    this.lastFault={peer:event.peer,message:event.message,diagnostic:event.diagnostic||null,observedAt:new Date().toISOString()};
    console.warn('Participant audio fault',JSON.stringify({message:event.message,diagnostic:event.diagnostic||null}));
   }
   this.drop(event.peer);this.report(event.message||'Participant disconnected; rejoin the invitation to reconnect.');return;
  }
  if(event.type!=='source'||this.peers.has(event.peer))throw Error('Invalid audio source');
  const ctx=this.mixer.context;
  const node=new AudioWorkletNode(ctx,'participant-pcm',{numberOfInputs:0,numberOfOutputs:1,outputChannelCount:[1],
   processorOptions:{rate:event.sample_rate,reportReady:true,reportClock:true,recoverStalls:true,studioCapture:this.mixer.options?.studioCapture===true}});
  const input=this.mixer.attachInput('participant-'+event.peer,node,{label:event.actor,
   onStop:()=>{if(this.peers.has(event.peer))this.worker?.postMessage({type:'drop',peer:event.peer});}});
  this.peers.set(event.peer,{input,node});
  this.worker.postMessage({type:'receive',peer:event.peer,port:node.port},[node.port]);
  this.report('Participant connected. Checking audio at the mixer…');
 }
 // A Mute or Solo pressed on a participant's microphone is written in the security log (modules/participant_audio.py).
 async logPress(inputId,change){
  const r=this.reservation,id=String(inputId);
  if(!this.host||!r||!id.startsWith('participant-'))return null;
  return this.request('/rooms/'+r.room+'/mixer','POST',{peer:id.slice('participant-'.length),...change},r.key);
 }
 drop(id){const peer=this.peers.get(id);if(!peer)return;this.peers.delete(id);peer.node.disconnect();peer.input.stop();}
 fail(error){if(this.closed)return;this.close().catch(()=>{});this.report(error.message);}
 async close(){
  if(this.closed)return;this.closed=true;this.generation++;
  this.mixer?.inputSessionStops.delete(this.stopWithMixer);
  for(const id of Array.from(this.peers.keys()))this.drop(id);
  if(this.node){this.node.disconnect();this.node=null;}this.source?.disconnect();this.source=null;
  this.stream?.getTracks().forEach(t=>t.stop());this.stream=null;
  this.processor=null;
  const context=this.context;this.context=null;if(context)context.onstatechange=null;
  if(context&&context.state!=='closed')context.close().catch(()=>{});
  const worker=this.worker;this.worker=null;if(worker){worker.onmessage=worker.onerror=null;worker.postMessage({type:'close'});setTimeout(()=>worker.terminate(),1000);}
  const r=this.reservation;this.reservation=null;this.report('Disconnected. Microphone contribution is off.');
  if(r){try{await this.request('/rooms/'+r.room+'/peers/'+r.peer,'DELETE',null,r.key);}catch(_){}}
 }
}
global.PubCastParticipantAudio=ParticipantAudio;
global.addEventListener('pubcast:room',event=>{if(event.detail.room==='dressing')global.PubCastAudioContribution?.close().catch(()=>{});});
})(window);
