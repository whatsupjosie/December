/* The board operates only on real Studio mixer inputs. A status bus is not a
 * source clock. Reuse the same rows and validation on the operator console. */
(function(global){
'use strict';
const clock=global.PubCastFeedClock;
const sign=n=>n>0?'+'+n.toFixed(1):n<0?'−'+(-n).toFixed(1):'0.0';
function mount(container,submit){
 const rows=new Map();
 container.innerHTML=`
 <div class="ft-title"><strong>FEED TIMING</strong><small>PROGRAM CLOCK · ms</small></div>
 <div class="ft-guide"><span class="ft-plus">+ ahead</span> · <span class="ft-minus">− behind</span> · Before correction</div>
 <div class="ft-list"></div>
 <div class="ft-actions"><button type="button" data-timing="auto">Auto Load 60 s</button>
 <button type="button" data-timing="apply">Apply delays</button><button type="button" data-timing="reset">Reset</button></div>
 <output class="ft-status" role="status"></output>
 <details><summary>How timing works</summary>
 <p>Readings compare source samples with the Program sample clock, five times a second. Guest timing begins with the first packet at this desk. Local timing starts at the mixer input. Hardware and earlier network latency are outside this measurement.</p>
 <p>Click a mean to copy it into Self delay. Positive values delay this feed. A negative value holds the other feeds back. Auto Load matches all feeds to the latest one, using a fresh 60 seconds from each. Check picture sync after changing the mix.</p>
 <p>Changing delay during a take can skip or repeat sound on Program. Separate voices keep their original samples.</p></details>`;
 const list=container.querySelector('.ft-list'),status=container.querySelector('.ft-status');
 const button=name=>container.querySelector('[data-timing="'+name+'"]');
 let current=[],hold=0,pending=false;
 function create(feed){
  const el=document.createElement('div');el.className='ft-row';
  el.innerHTML=`<div class="ft-name"><b></b><small></small></div>
  <div class="ft-fields"><div><small>Now · ms</small>
  <div class="ft-read"><span aria-hidden="true" class="ft-lamps"><i>+</i><i>−</i></span><output class="ft-value">—</output></div></div>
  <div><small class="ft-time">Mean · 0 s</small><button type="button" class="ft-mean" title="Copy mean to Self delay">—</button></div>
  <label><small>Self delay · ms</small><input type="number" min="-5000" max="5000" step="0.1" inputmode="decimal"></label></div>
  <small class="ft-result"></small>`;
  const q=s=>el.querySelector(s),edit=q('input'),mean=q('.ft-mean');
  edit.setAttribute('aria-label',feed.label+' self delay in milliseconds');
  edit.value=feed.correctionMs;
  const row={el,edit,mean,name:q('b'),reference:q('.ft-name small'),value:q('.ft-value'),time:q('.ft-time'),result:q('.ft-result'),dirty:false};
  edit.oninput=()=>{row.dirty=true;status.textContent='Unapplied changes';};
  // A refresh between pointer-down and click must not replace the number
  // the operator picked. Copying a number only edits the manual field.
  const reading=()=>current.find(f=>f.id===feed.id)?.measurement;
  const release=()=>{clearTimeout(row.releaseTimer);row.picked=null;};
  mean.onpointerdown=e=>{
   release();
   if(!e.isPrimary||e.button!==0)return;
   row.picked=reading();
   row.releaseTimer=setTimeout(release,3000);
  };
  mean.onpointercancel=release;
  mean.onpointerleave=e=>{if(e.buttons)release();};
  mean.onclick=e=>{
   const measure=(e.detail&&row.picked)||reading();
   release();
   if(!measure||pending)return;
   edit.value=measure.meanMs;edit.oninput();
  };
  list.appendChild(el);
  return row;
 }
 function render(feeds,holdMs=0){
  current=feeds;hold=holdMs;
  for(const [key,row] of rows)if(!feeds.some(f=>f.id===key)){row.el.remove();rows.delete(key);}
  const enabled=feeds.length>0&&!pending;
  button('auto').disabled=!enabled||!feeds.every(f=>f.measurement?.ready);
  button('apply').disabled=button('reset').disabled=!enabled;
  for(const [index,f] of feeds.entries()){
   if(!rows.has(f.id))rows.set(f.id,create(f));
   const r=rows.get(f.id),m=f.measurement;
   r.name.textContent=(index+1)+' · '+f.label;
   r.reference.textContent=f.reference==='desk-first-packet'?'Guest ingress':'Local input';
   const direction=!m?'unknown':m.offsetMs>0?'ahead':m.offsetMs<0?'behind':'aligned';
   r.el.dataset.offset=direction;
   r.value.textContent=m?sign(m.offsetMs):'—';
   r.value.setAttribute('aria-label',m?f.label+' '+Math.abs(m.offsetMs)+' ms '+direction:f.label+' timing unavailable');
   r.time.textContent='Mean · '+(m?.seconds||0)+' s';
   const displayed=r.picked||m;
   const meanText=displayed?sign(displayed.meanMs):'—';
   if(r.mean.textContent!==meanText)r.mean.textContent=meanText;
   r.mean.disabled=!displayed||pending;
   r.edit.readOnly=pending;
   r.mean.title=displayed?'Copy mean of '+displayed.count+' readings to Self delay':'Waiting for samples';
   if(!r.dirty&&document.activeElement!==r.edit)r.edit.value=f.correctionMs;
   r.result.textContent=m?'Delay '+f.delayMs.toFixed(1)+' ms · After correction '+sign(Math.round((m.offsetMs+hold-f.delayMs)*10)/10)+' ms':
    'No fresh timing · delay '+f.delayMs.toFixed(1)+' ms';
  }
  if(!feeds.length)status.textContent='Waiting for live inputs.';
  else if(status.textContent==='Waiting for live inputs.')status.textContent='Auto Load needs 60 continuous seconds on every feed.';
 }
 async function commit(mode){
  if(pending)return;
  const values=current.map(f=>{
   const edit=rows.get(f.id).edit;
   return {id:f.id,ms:mode==='auto'?f.measurement?.meanMs:mode==='reset'?0:edit.valueAsNumber};
  });
  try{
   if(mode==='auto'&&!current.every(f=>f.measurement?.ready))throw Error('Wait for a complete minute on every feed.');
   clock.plan(values.map(v=>v.ms));pending=true;
   render(current,hold);
   const result=await submit(values,mode);
   for(const [i,r] of values.entries()){
    const row=rows.get(r.id);if(!row)continue;
    row.dirty=false;row.edit.value=result.corrections?.[i]??r.ms;
   }
   status.textContent='Applied · Common hold '+result.holdMs.toFixed(1)+' ms';
  }catch(e){status.textContent=e.message;}
  finally{pending=false;render(current,hold);}
 }
 for(const mode of ['apply','auto','reset'])button(mode).onclick=()=>commit(mode);
 render([]);
 return {render};
}
global.PubCastTimingBoard={mount};
})(window);
