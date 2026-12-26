/* The studio's native form controls; the shared stage authority owns saved
 * baselines and reset scope, and performance_influence owns the response math. */
(function(){
"use strict";
window.PubCastInfluencePanel={mount(options){
  const $=id=>document.getElementById(id),stage=options.stage,client=options.client;
  const form=$("influenceForm"),actors=$("influenceActors");
  const profile=window.PubCastInfluence.profile;
  let actorKey="",readoutAt=0;
  const selected=()=>[...actors.querySelectorAll("input:checked")].map(input=>input.value);
  const message=(text,bad=false)=>{$("influenceStatus").textContent=text;$("influenceStatus").style.color=bad?"var(--red)":"";returnControls();};
  function returnControls(){
    const current=client.state();
    $("backSelected").disabled=$("backAll").disabled=current.busy||current.blocked||!current.host?.baseline?.available;
  }
  async function act(fn){try{await fn();}catch(error){message(error.message,true);}}
  function refreshActors(){
    const key=stage().performers.map(p=>p.id+":"+p.slot).join("|");if(key===actorKey)return;
    const previous=new Set(selected());actorKey=key;actors.replaceChildren();
    for(const p of stage().performers){
      const label=document.createElement("label");label.className="check";
      const input=document.createElement("input");input.type="checkbox";input.name="performers";input.value=p.id;
      input.checked=previous.has(p.id)||(!previous.size&&p.id===options.currentActor());
      input.addEventListener("change",()=>{readProfile();refreshCapabilities();});
      label.append(input,document.createTextNode(p.slot));actors.appendChild(label);
    }
    readProfile();
  }
  function readProfile(){
    const p=stage().performers.find(p=>selected().includes(p.id));if(!p)return;
    const q=profile(p.influence);
    $("influenceActorEnabled").checked=q.enabled;$("hairGain").value=q.hair_gain;$("faceGain").value=q.face_gain;
    $("hairLimit").value=q.hair_limit_m*100;$("faceLimit").value=q.face_limit_m*1000;
    $("bodyMass").value=q.mass_kg;$("bodyFriction").value=q.ground_friction;$("bodyWind").checked=q.body_enabled;
  }
  function refreshCapabilities(){
    const lines=stage().performers.filter(p=>selected().includes(p.id)).map(p=>{
      const info=stage().avatarBridge?.info?.(p.id),caps=info?.influence;
      const limited=info?.influenceApplied?.limited?.length?" · wind deformation limited by mesh shape":"";
      return p.slot+": "+(!info?"avatar loading":caps?.hair&&caps?.face?"hair and face wind available":
        (caps?.hair?"hair available; ":"")+(caps?.face?"face available; ":"")+"unbound regions stay unchanged")+limited;
    });
    $("influenceCapabilities").textContent=lines.join(" · ")||"Select performers to edit their response.";
  }
  function refreshSettings(){
    refreshActors();readProfile();
    const wind=stage().influence||window.PubCastInfluence.defaults();
    $("windEnabled").checked=wind.enabled;$("windX").value=wind.wind_mps[0];$("windZ").value=wind.wind_mps[2];
    $("pauseInfluence").setAttribute("aria-pressed",String(!!wind.paused));
    $("pauseInfluence").textContent=wind.paused?"Resume response":"Pause response";
    refreshCapabilities();
  }
  function hostState(result){
    const baseline=result.baseline;
    $("influenceBaseline").textContent=baseline?.available?
      "Saved starting state: "+baseline.package+" · "+baseline.performer_ids.length+" performers.":"No saved starting state on this host.";
    returnControls();
    if(result.recording_warning)message(result.recording_warning,true);
  }
  function busy(value){
    $("influencePanel").setAttribute("aria-busy",String(value));
    for(const element of $("influencePanel").querySelectorAll("button,input"))element.disabled=value;
    if(!value)hostState(client.state().host||{});
  }
  form.addEventListener("submit",event=>{
    event.preventDefault();
    act(async()=>{
      if(!form.reportValidity())return;
      const ids=selected();if(!ids.length)throw Error("Select at least one performer for these settings.");
      const s=stage();
      s.influence={...(s.influence||window.PubCastInfluence.defaults()),enabled:$("windEnabled").checked,
        wind_mps:[Number($("windX").value),0,Number($("windZ").value)]};
      for(const p of s.performers.filter(p=>ids.includes(p.id))){
        p.influence=profile({...p.influence,enabled:$("influenceActorEnabled").checked,
          hair_gain:Number($("hairGain").value),face_gain:Number($("faceGain").value),
          hair_limit_m:Number($("hairLimit").value)/100,face_limit_m:Number($("faceLimit").value)/1000,
          mass_kg:Number($("bodyMass").value),ground_friction:Number($("bodyFriction").value),body_enabled:$("bodyWind").checked});
      }
      s.sceneDataRequested=true;
      // A zero-time update applies edited limits while preserving body velocity
      // and the scene clock, including while response playback is paused.
      window.PubCastInfluence.advance({performers:s.performers,influence:{...s.influence,paused:false}},0);
      options.cue("influence.settings",{performers:ids,influence:s.influence});
      refreshCapabilities();
      message(client.state().blocked||!client.state().connected?
        "Wind settings applied locally. Reconnect stage data to record them.":
        "Wind settings applied. Body mass and floor response use the values shown.");
      await client.publish(performance.now(),true);
    });
  });
  $("influenceSelectAll").onclick=()=>{for(const input of actors.querySelectorAll("input"))input.checked=true;readProfile();refreshCapabilities();};
  $("influenceSelectCurrent").onclick=()=>{for(const input of actors.querySelectorAll("input"))input.checked=input.value===options.currentActor();readProfile();refreshCapabilities();};
  $("pauseInfluence").onclick=()=>act(async()=>{
    const s=stage();s.influence.paused=!s.influence.paused;s.sceneDataRequested=true;
    refreshSettings();options.cue("influence.pause",{paused:s.influence.paused});
    message(s.influence.paused?"Physical response paused. Speech and expressions remain live.":"Physical response resumed.");
    await client.publish(performance.now(),true);
  });
  $("saveInfluenceBaseline").onclick=()=>act(async()=>{stage().sceneDataRequested=true;await client.command("baseline");});
  $("backSelected").onclick=()=>act(async()=>{
    const ids=selected(),reset_prop=$("resetProp").checked,reset_environment=$("resetWind").checked;
    if(!ids.length&&!reset_prop&&!reset_environment)throw Error("Select performers, the prop, or scene wind to return.");
    await client.command("back-to-one",{scope:"selected",performer_ids:ids,reset_prop,reset_environment});
  });
  $("backAll").onclick=()=>act(()=>client.command("back-to-one",{scope:"all"}));
  $("refreshInfluence").onclick=()=>act(()=>options.reconnect());
  function tick(now){
    refreshActors();if(now-readoutAt<500)return;readoutAt=now;refreshCapabilities();
    const p=stage().performers.find(p=>selected().includes(p.id)),r=p?.response;
    if(!r){$("influenceReadout").textContent="No wind response yet.";return;}
    const norm=value=>Math.hypot(...(value||[0,0,0]));
    $("influenceReadout").textContent=p.slot+" · "+profile(p.influence).mass_kg+" kg\n"+
      "Hair "+(norm(r.hair_offset_m)*100).toFixed(2)+" cm · face "+(norm(r.face_offset_m)*1000).toFixed(2)+" mm\n"+
      "Body travel "+norm(r.body_offset_m).toFixed(3)+" m · net force "+norm(r.body_force_n).toFixed(1)+" N"+
      (r.body_limited?" · body travel limit reached":"");
  }
  refreshSettings();
  hostState(client.state().host||{});
  return {refresh:refreshSettings,hostState,busy,message,tick,selected};
}};
})();
