/* Operator-side recording options. The server remains authoritative. */
(function(root){const api=(function factory(){
  "use strict";
  const labels={camcorder:"Normal camcorder",data_only:"Data only",main_camera:"Main camera only"};
  function buildPayload(snapshot,mode,selected,microphone=""){
    if(!snapshot || !Array.isArray(snapshot.sources)) throw Error("Camera registry unavailable");
    if(!Object.prototype.hasOwnProperty.call(labels,mode)) throw Error("Unknown recording mode");
    const known=new Set(snapshot.sources.map(s=>String(s.id)));
    const sources=[...new Set(selected.map(String))];
    if(!sources.length) throw Error("Select at least one source");
    if(sources.some(id=>!known.has(id))) throw Error("A selected camera is no longer registered");
    if(mode==="main_camera"&&(!snapshot.program||!sources.includes(String(snapshot.program)))) throw Error("Select the current Program camera for main-camera recording");
    const input=microphone.trim();
    return {mode,sources,...(input?{audio_input:input}:{}),profile_id:"broadcast_mp4",record_data:true,countdown_seconds:0};
  }
  function errorText(body,status){
    const detail=body?.detail;
    return typeof detail==="string"?detail:Array.isArray(detail)?detail.map(x=>x?.msg||String(x)).join("; "):`HTTP ${status}`;
  }
  async function request(path,body){
    const options={cache:"no-store",signal:AbortSignal.timeout(path.endsWith("/arm-microphone")?13000:8000)};
    if(body!==undefined)Object.assign(options,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    const res=await fetch(path,options);
    const data=await res.json().catch(()=>null);
    if(!res.ok)throw Error(errorText(data,res.status));
    if(!data)throw Error("Missing server response");
    return data;
  }
  function mount(id){
    const panel=document.getElementById(id);
    if(!panel)throw Error("Missing recording options mount");
    const mode=document.createElement("select"),modeLabel=document.createElement("label");
    mode.setAttribute("aria-label","Recording mode");
    modeLabel.textContent="Recording mode ";
    for(const [value,label] of Object.entries(labels)){const opt=document.createElement("option");opt.value=value;opt.textContent=label;mode.append(opt);}
    modeLabel.append(mode);
    const sourceList=document.createElement("div"),legend=document.createElement("div");
    legend.textContent="Recording sources (select all required angles and audio sources)";
    const status=document.createElement("output");status.setAttribute("role","status");status.style.display="block";
    const check=document.createElement("button");check.type="button";check.textContent="CHECK READINESS";
    const mic=document.createElement("input"),micLabel=document.createElement("label");
    const devices=document.createElement("datalist"),discover=document.createElement("button");
    const help=document.createElement("div"),micStatus=document.createElement("output");
    devices.id=id+"MicInputs";mic.setAttribute("list",devices.id);
    mic.setAttribute("aria-label","Host microphone");mic.autocomplete="off";
    mic.placeholder="Optional device on recording host";mic.maxLength=300;
    mic.style.cssText="display:block;box-sizing:border-box;width:100%";
    micLabel.textContent="Host microphone";micLabel.append(mic);
    discover.type="button";discover.textContent="FIND MICROPHONES";
    micStatus.setAttribute("role","status");
    function explainMic(){
      help.textContent=!mic.value.trim()?"No extra microphone selected. Only available source audio will be recorded.":
        mode.value==="camcorder"?"Microphone replaces the first selected source’s audio.":
        "The microphone records to a separate WAV alongside available source audio.";
    }
    let armed="",armedRevision,expiresAt=0,expiryTimer;
    const notice=document.createElement("div");
    notice.textContent="With a host microphone, Record opens the device before confirmation. Waiting and paused audio is discarded. Stop releases it.";
    async function releaseArm(claimed=false){
      clearTimeout(expiryTimer);
      const release=armed;
      armed="";
      if(release){
        micStatus.textContent="";
        if(claimed!==true)await request("/api/recording/arm-microphone",{release}).catch(()=>{});
      }
    }
    window.addEventListener("pagehide",releaseArm);
    let scanning=false;
    discover.onclick=async()=>{
      scanning=true;setLocked(locked);micStatus.textContent=" Looking for inputs…";
      try{
        const {inputs}=await request("/api/live-sources/audio-inputs");
        devices.replaceChildren();
        for(const item of inputs){
          const option=document.createElement("option");option.value=item.input;option.label=item.label;devices.append(option);
        }
        micStatus.textContent=inputs.length?" Choose a device in the microphone field.":" No devices listed. Enter a host device name manually.";
      }catch(error){micStatus.textContent=" "+error.message;}
      finally{scanning=false;setLocked(locked);}
    };
    mic.oninput=()=>{revision++;explainMic();status.textContent="Microphone changed. Check readiness again.";};
    explainMic();
    const monitor=document.createElement("div");
    monitor.setAttribute("aria-label","Recorded input levels");
    monitor.setAttribute("role","group");
    monitor.style.cssText="white-space:pre-line;font-variant-numeric:tabular-nums";
    panel.append(modeLabel,legend,sourceList,micLabel,devices,discover,micStatus,help,notice,monitor,check,status);
    // Only the files currently being written can confirm incoming samples.
    // A late poll from before Pause or another take cannot update the display.
    let watching="",generation=0,timer;
    function renderLevels(message,warning=false){
      monitor.textContent=message;monitor.style.color=warning?"#ffba80":"";
    }
    function observe(take){
      const active=take.live&&take.verified&&take.id;
      const key=active?[take.id,take.state,take.record?.mode].join("/"):"";
      if(key===watching)return;
      watching=key;clearTimeout(timer);
      const current=++generation;
      if(!active)return renderLevels("");
      if(take.state==="paused")return renderLevels("Audio paused");
      if(take.state!=="active")return renderLevels("Waiting for recording to start");
      if(take.record?.mode==="camcorder")return renderLevels("Embedded audio · no separate WAV meter");
      const started=Date.now();
      renderLevels("Waiting for recorded audio…");
      async function poll(){
        try{
          const data=await request("/api/program-audio/meters");
          if(current!==generation)return;
          const inputs=data.recording_inputs.filter(row=>row.session_id===take.id);
          const lines=inputs.map(row=>{
            const level=row.levels;
            if(row.state!=="live")return row.source_id+" · "+row.state;
            const peak=level?.peak_dbfs;
            const signal=level?.clipped?"CLIPPING":peak==null?"waiting for samples":
              peak<=-100?"silence":peak.toFixed(1)+" dBFS";
            return row.source_id+" · "+signal+" · "+level.seconds_recorded.toFixed(1)+" s recorded";
          });
          if(!lines.length)lines.push(Date.now()-started<5000?"Waiting for recorded audio…":"No separate audio input detected");
          renderLevels(lines.join("\n"),!inputs.length||inputs.some(row=>row.stale||row.levels?.clipped||row.levels?.peak_dbfs<=-100));
        }catch(error){
          if(current===generation)renderLevels("Audio not confirmed · "+error.message,true);
        }
        if(current===generation)timer=setTimeout(poll,750);
      }
      poll();
    }
    let snapshot=null,selection=new Set(),explicit=false,signature="",locked=false,checking=false,revision=0;
    function setSnapshot(next){
      if(!next||!Array.isArray(next.sources))return;
      snapshot=next;
      const key=JSON.stringify([next.program,next.sources.map(s=>[s.id,s.name])]);
      if(key===signature)return;
      signature=key;revision++;status.textContent="Registry changed; readiness must be rechecked.";
      if(!explicit)selection=new Set(next.program?[String(next.program)]:[]);
      sourceList.replaceChildren();
      for(const src of next.sources){
        const label=document.createElement("label"),input=document.createElement("input"),sid=String(src.id);
        label.style.display="block";input.type="checkbox";input.checked=selection.has(sid);
        input.addEventListener("change",()=>{explicit=true;revision++;input.checked?selection.add(sid):selection.delete(sid);status.textContent="Selection changed; check readiness again.";});
        label.append(input,document.createTextNode(" "+(src.name||sid)+(sid===String(next.program)?" (Program)":"")));
        sourceList.append(label);
      }
      // Keep a stale explicit selection visible rather than silently removing a requested angle.
      const known=new Set(next.sources.map(s=>String(s.id)));
      for(const sid of selection)if(!known.has(sid)){
        const label=document.createElement("label"),input=document.createElement("input");
        label.style.display="block";input.type="checkbox";input.checked=true;
        input.addEventListener("change",()=>{if(!input.checked){selection.delete(sid);revision++;label.remove();status.textContent="Selection changed; check readiness again.";}});
        label.append(input,document.createTextNode(" "+sid+" (unavailable; deselect to continue)"));sourceList.append(label);
      }
      setLocked(locked);
    }
    function setLocked(value){locked=!!value;const disabled=locked||checking;mode.disabled=disabled;mic.disabled=disabled;discover.disabled=disabled||scanning;check.disabled=disabled;sourceList.querySelectorAll("input").forEach(x=>x.disabled=disabled);}
    async function prepare(phase){
      if(phase==="confirm"&&armed){
        if(performance.now()>=expiresAt)throw Error("Microphone confirmation expired. Start again.");
        if(armedRevision!==revision)throw Error("Setup changed. Check the microphone again.");
        return {...buildPayload(snapshot,mode.value,[...selection],mic.value),microphone_arm:armed};
      }
      if(checking)throw Error("Readiness check already in progress");checking=true;setLocked(locked);
      try{
      setSnapshot(await request("/api/switcher/state"));
      const payload=buildPayload(snapshot,mode.value,[...selection],mic.value);const checkedRevision=revision;
      status.textContent="Checking selected sources and recording profile...";
      const report=await request("/api/recording/preflight",{
        sources:payload.sources,profile_id:payload.profile_id,mode:payload.mode,
        record_data:payload.record_data,host_override:false,audio_input:payload.audio_input
      });
      if(checkedRevision!==revision)throw Error("Camera registry or selection changed during readiness check");
      if(typeof report.ready!=="boolean"||!Array.isArray(report.issues))throw Error("Invalid readiness report");
      // Visibility still reports picture readiness. Data-only intentionally writes no pictures.
      const issues=report.issues.filter(x=>!(payload.mode==="data_only"&&x.code==="source_not_recordable"));
      if(issues.length||(!report.ready&&report.issues.length===0))throw Error(issues.map(x=>x.message||x.code).join("; ")||"Recording preflight not ready");
      const warnings=(report.warnings||[]).map(x=>x.message||x.code).filter(Boolean);
      status.textContent=(report.ready?"Source/profile checks passed; actual capture must still be confirmed.":"Data-only: video readiness not confirmed; server must validate the data recording.")+(warnings.length?" Warnings: "+warnings.join("; "):"");
      if(phase==="arm"&&payload.audio_input){
        micStatus.textContent=" Opening microphone before confirmation…";
        try{
          const data=await request("/api/recording/arm-microphone",{audio_input:payload.audio_input});
          if(!data.arm)throw Error("No live microphone confirmed");
          armed=data.arm;armedRevision=checkedRevision;
          expiresAt=performance.now()+60000;
          expiryTimer=setTimeout(()=>{micStatus.textContent=" Microphone confirmation expired. Cancel and start again.";},60000);
          payload.microphone_arm=armed;
          micStatus.textContent=" Microphone live. Confirm within 60 seconds.";
        }catch(error){micStatus.textContent=" "+error.message;throw error;}
      }
      return payload;
      }finally{checking=false;setLocked(locked);}
    }
    mode.addEventListener("change",()=>{explainMic();revision++;status.textContent="Mode changed; check readiness again.";});
    check.addEventListener("click",async()=>{check.disabled=true;try{await prepare();}catch(e){status.textContent="Not ready: "+e.message;}finally{setLocked(locked);}});
    status.textContent="Waiting for verified camera registry.";
    return {setSnapshot,setLocked,prepare,releaseArm,observe};
  }
  return {labels,buildPayload,errorText,mount};
})();if(typeof module==="object"&&module.exports)module.exports=api;else root.PubCastRecordingControls=api;})(typeof globalThis!=="undefined"?globalThis:this);
