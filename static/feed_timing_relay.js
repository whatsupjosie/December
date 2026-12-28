/* Short-lived control messages only. The Studio owns the clock and graph. */
(function(global){
'use strict';
const api='/api/program-audio/feed-timing';
async function request(path,body){
 const options={cache:'no-store',signal:AbortSignal.timeout(2400)};
 if(body)Object.assign(options,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const r=await fetch(api+path,options);
 if(!r.ok)throw Error(r.status===403?'Operator account required.':r.status===409?
  'Mixer changed or busy. Review the live readings.':'Timing unavailable. Check the signed-in Studio.');
 return r.json();
}

function host(mixer){
 const token=global.ReachAuth?.getToken();
 if(!token||!global.crypto?.randomUUID)return;
 const desk=crypto.randomUUID(),ids=new WeakMap();
 let counter=0,revision=0,watchUntil=0,busy=false,sent=false,receipt=null,closed=false;
 const sameSession=()=>!closed&&token===global.ReachAuth.getToken();
 const unsubscribe=mixer.onInput(type=>{
  if(['added','removed','timing'].includes(type))revision++;
 });
 const watch=()=>{if(sameSession())watchUntil=performance.now()+3500;};
 async function send(){
  if(!sameSession()||busy||performance.now()>watchUntil||(!mixer.inputs.size&&!sent))return;
  busy=true;
  const clock=global.PubCastFeedClock;
  const original=clock.snapshot(mixer);
  const feeds=original.map(f=>{
   const input=mixer.inputs.get(f.id);
   if(!ids.has(input))ids.set(input,++counter);
   const {offsetMs,meanMs,seconds,count,ready}=f.measurement||{};
   return {id:ids.get(input),label:f.label.slice(0,160),reference:f.reference,
    correctionMs:f.correctionMs,delayMs:f.delayMs,
    measurement:f.measurement?{offsetMs,meanMs,seconds,count,ready}:null};
  });
  try{
   const start=performance.now();
   const change=await request('/'+desk,{revision,feeds,holdMs:mixer.holdMs||0,receipt});
   sent=!!feeds.length;
   if(!sameSession()||!change||receipt?.key===change.key)return;
   receipt={key:change.key,applied:false};
   if(performance.now()-start>2400||change.revision!==revision||
     feeds.length!==change.ids.length||feeds.some((f,i)=>change.ids[i]!==f.id))return;
   clock.apply(mixer,original.map((f,i)=>({id:f.id,ms:change.values[i]})),change.mode);
   receipt.applied=true;
  }catch(e){
   // A missing response cannot authorize an adjustment. A local rejection
   // (for example a gap during Auto Load) is acknowledged on the next update.
  }finally{busy=false;}
 }
 const timer=setInterval(send,400);
 global.addEventListener('pubcast:feed-timing-watch',watch);
 global.addEventListener('pagehide',()=>{
  closed=true;unsubscribe();clearInterval(timer);global.removeEventListener('pubcast:feed-timing-watch',watch);
 },{once:true});
}

function consolePanel(mount){
 const boards=new Map(),status=document.getElementById('liveTimingStatus');
 let closed=false,timer;
 function add(desk){
  const panel=document.createElement('div');panel.className='feed-timing';
  const item={panel};
  item.board=global.PubCastTimingBoard.mount(panel,async(values,mode)=>{
   const snap=item.snapshot;
   if(!snap||performance.now()-item.seen>2500)throw Error('Waiting for fresh readings.');
   const action={mode,revision:snap.revision,ids:values.map(v=>v.id),values:values.map(v=>v.ms)};
   const {key}=await request('/'+desk+'/apply',action);
   const end=performance.now()+5000;
   while(!closed&&performance.now()<end){
    const latest=item.snapshot;
    if(latest?.receipt?.key===key){
     if(!latest.receipt.applied)throw Error('Studio declined the change. Review the readings.');
     return {holdMs:latest.holdMs,corrections:latest.feeds.map(f=>f.correctionMs)};
    }
    await new Promise(done=>setTimeout(done,100));
   }
   throw Error('No confirmation. Check the Studio before trying again.');
  });
  panel.querySelector('.ft-title strong').textContent='FEED TIMING · '+desk.slice(0,6);
  mount.append(panel);boards.set(desk,item);
  return item;
 }
 async function refresh(){
  let list=[];
  try{
   if(!global.ReachAuth?.getToken())throw Error('Sign in to use feed timing.');
   list=await request('');
   if(closed)return;
   status.textContent=list.length?'Live Studio inputs · changes affect Program':
    'Waiting for live Studio inputs on this operator account.';
  }catch(e){status.textContent=e.message;}
  for(const [id,item] of boards)if(!list.some(data=>data.desk===id)){
   item.snapshot=null;item.panel.remove();boards.delete(id);
  }
  for(const data of list){
   const item=boards.get(data.desk)||add(data.desk);
   item.snapshot=data;item.seen=performance.now();
   item.board.render(data.feeds,data.holdMs);
  }
  if(!closed)timer=setTimeout(refresh,list.length?400:1200);
 }
 global.addEventListener('pagehide',()=>{closed=true;clearTimeout(timer);},{once:true});
 refresh();
}
global.PubCastFeedRelay={host,consolePanel};
})(window);
