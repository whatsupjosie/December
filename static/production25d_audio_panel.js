(function(){'use strict';
const $=id=>document.getElementById(id),mixer=window.PubcastProgramAudio,rows=new Map();
const desk=window.PubCastAudioDesk=new PubCastParticipantAudio({mixer,onState:message=>{$('participantAudioStatus').textContent=message;}});
const clock=window.PubCastFeedClock;
window.PubCastFeedRelay.host(mixer);
const timing=window.PubCastTimingBoard.mount($('feedTiming'),(requests,mode)=>{
 const result=clock.apply(mixer,requests,mode);
 refreshTiming();
 return result;
});
function refreshTiming(){timing.render(clock.snapshot(mixer),mixer.holdMs);}
function controls() {
  $('audioOpen').disabled = !desk.closed;
  $('audioClose').disabled = desk.closed;
  const invitation = $('audioInvite');
  if (desk.closed) invitation.value = '';
  $('audioMaintenanceCode').value = invitation.value ? (desk.reservation?.maintenance_ref || '') : '';
}
$('audioOpen').onclick=async()=>{
 $('audioOpen').disabled=true;
 try{
  if(!window.PubCast25DStudio?.state().session)throw Error('Start a production before opening its audio desk');
  const room=await desk.open();$('audioInvite').value=new URL('./participant_audio.html?room='+room,location.href).href;
 }catch(e){$('participantAudioStatus').textContent=e.message;}finally{controls();}
};
$('audioClose').onclick=async()=>{await desk.close();controls();$('participantAudioStatus').textContent='Audio desk closed. Participant microphones disconnected.';};
function row(input){
 const node=document.createElement('fieldset'),legend=document.createElement('legend');legend.textContent=input.label;node.appendChild(legend);
 const meter=document.createElement('meter');meter.min=0;meter.max=1;meter.setAttribute('aria-label',input.label+' audio level');node.appendChild(meter);
 const mute=document.createElement('button'),solo=document.createElement('button');mute.type=solo.type='button';
 // Each press also goes into the security log; the mixer never waits for it.
 const press=change=>{mixer.configureInput(input.id,change);desk.logPress(input.id,change).catch(e=>{$('participantAudioStatus').textContent='Done on the mixer, but not written in the security log: '+e.message;});};
 mute.onclick=()=>press({muted:!input.muted});solo.onclick=()=>press({solo:!input.solo});node.append(mute,solo);
 const sliders={};
 const slider=(label,min,max,value,change)=>{
  const wrap=document.createElement('label');wrap.style.display='block';wrap.textContent=label;
  const range=document.createElement('input');range.type='range';Object.assign(range,{min,max,value});range.setAttribute('aria-label',input.label+' '+label);range.oninput=()=>change(Number(range.value));wrap.appendChild(range);node.appendChild(wrap);return range;
 };
 sliders.volume=slider('Level',0,200,input.volume*100,value=>mixer.configureInput(input.id,{volume:value/100}));
 const eq=['Low EQ (dB)','Mid EQ (dB)','High EQ (dB)'].map((label,i)=>slider(label,-12,12,0,value=>{const eq=input.eq.slice();eq[i]=value;mixer.configureInput(input.id,{eq});}));
 $('audioInputs').appendChild(node);return {node,meter,mute,solo,sliders,eq,data:new Float32Array(input.analyser.fftSize),input};
}
const unsubscribe=mixer.onInput((type,input)=>{
 if(type==='removed'){rows.get(input.id)?.node.remove();rows.delete(input.id);return;}
 const item=rows.get(input.id)||row(input);rows.set(input.id,item);
 item.mute.textContent=input.muted?'UNMUTE':'MUTE';item.mute.setAttribute('aria-pressed',String(input.muted));
 item.solo.textContent=input.solo?'CLEAR SOLO':'SOLO';item.solo.setAttribute('aria-pressed',String(input.solo));
 item.sliders.volume.value=input.volume*100;item.eq.forEach((e,i)=>e.value=input.eq[i]);
});
const timer=setInterval(()=>{controls();refreshTiming();for(const item of rows.values()){
 item.input.analyser.getFloatTimeDomainData(item.data);item.meter.value=Math.sqrt(item.data.reduce((n,x)=>n+x*x,0)/item.data.length);
}},200);
// Observe the existing mixer output and local microphone. Send only levels, never samples.
let programMeter = null;
let publishingMeters = false;
let meterRetryAfter = 0;

function dbfs(value) {
  return value > 0 ? Math.min(0, Math.max(-120, 20 * Math.log10(value))) : -120;
}

function readMeter(analyser, samples) {
  analyser.getFloatTimeDomainData(samples);
  let squares = 0;
  let peak = 0;
  for (const sample of samples) {
    squares += sample * sample;
    peak = Math.max(peak, Math.abs(sample));
  }
  return { rms_dbfs: dbfs(Math.sqrt(squares / samples.length)), peak_dbfs: dbfs(peak), clipped: peak >= 1 };
}

async function publishMeters() {
  const reservation = desk.reservation;
  const context = mixer.context;
  if (desk.closed || !desk.host || !$('audioInvite').value || !reservation?.maintenance_ref || context?.state !== 'running' ||
      publishingMeters || Date.now() < meterRetryAfter || !window.PubCast25DStudio?.state().session) return;
  if (!programMeter) {
    const analyser = context.createAnalyser();
    mixer.master.connect(analyser);
    programMeter = { analyser, samples: new Float32Array(analyser.fftSize) };
  }
  const host = rows.get('local-microphone');
  const channels = {};
  if (host?.input.stream.getAudioTracks().some(track => track.readyState === 'live' && !track.muted)) {
    channels.host = readMeter(host.input.analyser, host.data);
  }

  publishingMeters = true;
  try {
    await desk.request('/rooms/' + reservation.room + '/meters', 'POST',
      { program: readMeter(programMeter.analyser, programMeter.samples), channels }, reservation.key);
  } catch (_) {
    meterRetryAfter = Date.now() + 5000;
  } finally {
    publishingMeters = false;
  }
}

const meterTimer = setInterval(publishMeters, 600);
window.addEventListener('pagehide', () => {
  clearInterval(timer);
  clearInterval(meterTimer);
  if (programMeter) mixer.master.disconnect(programMeter.analyser);
  unsubscribe();
  desk.close().catch(() => {});
});
})();
