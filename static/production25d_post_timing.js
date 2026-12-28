/* Local voice alignment. Always render new files. Never write to the take,
 * source recordings, consent state, or original capture journal. */
(function(root){
'use strict';
const rate=48000;
function layout(take,voices,values){
 if(voices.length!==values.length||!voices.length||!Number.isFinite(take.offsetMs))
  throw Error('Select a saved Program take and its separate voices.');
 root.PubCastFeedClock.plan(values);
 const starts=voices.map((v,i)=>{
  if(v.parentTakeId!==take.id||v.kind!=='voice'||!v.preFader||!Number.isFinite(v.offsetMs))
   throw Error('Voice timing is missing or belongs to a different take.');
  return Math.round((v.offsetMs-take.offsetMs+values[i])*rate/1000);
 });
 // Preserve the beginning of an advanced voice by placing picture later.
 const pictureStart=Math.max(0,...starts.map(n=>-n));
 return {rate,pictureStart,starts:starts.map(n=>n+pictureStart)};
}
function wav(audio,start){
 const n=audio.numberOfChannels,frames=start+audio.length;
 if(![1,2].includes(n)||audio.sampleRate!==rate||!Number.isSafeInteger(start)||start<0||frames>rate*660)
  throw Error('This copy exceeds the local render limit. Use the original with the displayed start time.');
 const bytes=frames*n*2,header=new DataView(new ArrayBuffer(44));
 const text=(off,value)=>[...value].forEach((c,i)=>header.setUint8(off+i,c.charCodeAt(0)));
 const u16=(off,v)=>header.setUint16(off,v,true),u32=(off,v)=>header.setUint32(off,v,true);
 text(0,'RIFF');u32(4,36+bytes);text(8,'WAVEfmt ');u32(16,16);u16(20,1);u16(22,n);
 u32(24,rate);u32(28,rate*n*2);u16(32,n*2);u16(34,16);text(36,'data');u32(40,bytes);
 const out=new DataView(new ArrayBuffer(bytes));
 for(let c=0;c<n;c++){
  const src=audio.getChannelData(c);
  for(let i=0;i<src.length;i++){
   const f=Math.max(-1,Math.min(1,src[i]));
   out.setInt16(2*((start+i)*n+c),Math.round(f*(f<0?32768:32767)),true);
  }
 }
 return new Blob([header,out],{type:'audio/wav'});
}
function show(panel,item,{save,busy}){
 panel.replaceChildren();panel.hidden=true;
 const take=item?.take;
 if(!take||!Number.isFinite(take.offsetMs))return;
 const voices=(item.session.sourceTracks||[]).filter(v=>v.parentTakeId===take.id&&v.kind==='voice'&&v.preFader);
 if(!voices.length)return;
 panel.hidden=false;
 panel.innerHTML='<summary>Align separate voices in post</summary>'+
  '<p>These private copies include muted speech. Each WAV starts at the same timeline zero. Set all delays before saving any copy. Re-export all copies after changing a delay. Check the picture against the slate.</p>'+
  '<div class="voiceOffsets"></div><p class="postStart"></p>'+
  '<button type="button" class="postAuto">Load saved 60 s means</button> '+
  '<button type="button" class="postReset">Reset</button><p role="status"></p>';
 const status=panel.querySelector('[role=status]'),buttons=panel.querySelector('.voiceOffsets');
 const means=voices.map(v=>[v.feedTiming?.end,v.feedTiming?.start].find(f=>f?.measurement?.ready)?.measurement.meanMs);
 const fields=[],times=[];
 let rendering=false;
 const update=()=>{
  const plan=layout(take,voices,fields.map(f=>f.valueAsNumber));
  times.forEach((node,i)=>{node.textContent='Voice starts at '+(plan.starts[i]/48).toFixed(2)+' ms';});
  panel.querySelector('.postStart').textContent='Place picture at '+(plan.pictureStart/48).toFixed(2)+' ms. Originals stay unchanged.';
  return plan;
 };
 const refresh=()=>{
  status.textContent='';
  try{update();}catch(e){
   for(const x of times)x.textContent='—';
   panel.querySelector('.postStart').textContent='';
   status.textContent=e.message;
  }
 };
 voices.forEach((voice,i)=>{
  const row=document.createElement('div');
  row.className='row';
  const label=document.createElement('label'),input=document.createElement('input'),time=document.createElement('small');
  label.textContent=(voice.label||'Voice')+' · '+(i+1)+(voice.audioInterruption||voice.incomplete?' · Check gap or incomplete audio':'')+' · Delay (ms) ';
  Object.assign(input,{type:'number',min:-5000,max:5000,step:0.1,value:0});
  input.style.width='100px';input.oninput=refresh;fields.push(input);times.push(time);label.append(input);
  const exportButton=document.createElement('button');
  exportButton.type='button';exportButton.textContent='Save voice '+(i+1)+' WAV';
  row.append(label,time,exportButton);buttons.append(row);
  exportButton.onclick=async()=>{
   if(rendering)return;
   const available=()=>{if(busy()||!row.isConnected)throw Error('Stop recording and keep this take selected.');};
   try{
    available();
    const plan=update(),start=plan.starts[i];
    if(voice.durationMs>600000||voice.bytes>32000000||start>660*rate)
     throw Error('For long takes use the original at the displayed start time. WAV copies are limited to ten minutes per voice.');
    rendering=true;
    for(const el of panel.querySelectorAll('input,button'))el.disabled=true;
    status.textContent='Preparing a local voice copy…';
    const {blob}=await root.PubCast25DStore.read(item.session.id,voice.id);
    available();
    if(!blob||blob.size!==voice.bytes)throw Error('The stored voice does not match the selected take.');
    const decoder=new OfflineAudioContext(2,1,rate);
    const audio=await decoder.decodeAudioData(await blob.arrayBuffer());
    available();
    const copy=wav(audio,start);
    save(copy,voice.id+'-aligned-'+start+'-frames.wav');
    status.textContent='Prepared voice '+(i+1)+' at '+start+' samples. Keep all copies at timeline zero.';
   }catch(e){status.textContent=e.message;}
   finally{rendering=false;for(const el of panel.querySelectorAll('input,button'))el.disabled=false;gate();}
  };
 });
 const auto=panel.querySelector('.postAuto');
 function gate(){auto.disabled=means.some(n=>!Number.isFinite(n)||Math.abs(n)>5000);}
 gate();
 auto.onclick=()=>{fields.forEach((f,i)=>f.value=means[i]);refresh();};
 panel.querySelector('.postReset').onclick=()=>{fields.forEach(f=>f.value=0);refresh();};
 refresh();
}
root.PubCastPostTiming={layout,wav,show};
if(typeof module!=='undefined')module.exports=root.PubCastPostTiming;
})(typeof window==='undefined'?globalThis:window);
