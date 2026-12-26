/* One publisher for the existing performance authority. Reset commands wait for
 * the last frame and block the next one until the authoritative result is applied.
 * A stale frame is never retried automatically against a new generation.
 */
(function(root,factory){
  const api=factory();
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.PubCastPerformanceStage=api;
})(typeof globalThis!=="undefined"?globalThis:this,function(){
"use strict";
const copy=value=>JSON.parse(JSON.stringify(value));
function create(options){
  const request=options.fetch||globalThis.fetch.bind(globalThis);
  const requestTimeout=options.requestTimeoutMs??10000;
  if(!Number.isFinite(requestTimeout)||requestTimeout<=0)throw Error("Stage request timeout must be positive.");
  const requests=new Set();
  let gestures=[];
  let current=null,inflight=null,connecting=null,commandBusy=false,blocked=false,closed=false,lastSent=-Infinity;
  const describe=(message,error=false)=>{if(!closed)options.onStatus?.(message,error);};
  function receive(result){
    if(!Number.isInteger(result.generation)||!Number.isInteger(result.revision))
      throw Error("The host did not return a stage generation. Update the PubCast host before using Influence.");
    current={...current,...copy(result)};options.onState?.(copy(current));return result;
  }
  async function api(path,method="GET",body){
    const controller=new AbortController();requests.add(controller);
    let rejectAbort;
    const stopped=new Promise((_,reject)=>{rejectAbort=()=>reject(controller.signal.reason||Error("Stage request cancelled."));
      controller.signal.addEventListener("abort",rejectAbort,{once:true});});
    const timer=setTimeout(()=>controller.abort(Error("Stage request timed out. Reconnect stage data before continuing.")),requestTimeout);
    let response,result;
    try{
      ({response,result}=await Promise.race([(async()=>{
        const response=await request("/api/performance/"+path,{method,signal:controller.signal,
          headers:{"Content-Type":"application/json"},...(body?{body:JSON.stringify(body)}:{})});
        const result=await response.json().catch(()=>({}));
        return {response,result};
      })(),stopped]));
    }finally{clearTimeout(timer);controller.signal.removeEventListener("abort",rejectAbort);requests.delete(controller);}
    if(closed)throw Error("Stage client is closed.");
    if(!response.ok){
      blocked=true;
      const detail=typeof result.detail==="string"?result.detail:JSON.stringify(result.detail||result.error||"Request failed");
      const error=Error(response.status===409?"Stage changed on the host. Reconnect stage data before continuing.":detail);
      error.status=response.status;throw error;
    }
    return receive(result);
  }
  function tokens(){
    if(!current)throw Error("Connect stage data before saving a starting state.");
    return {expected_generation:current.generation,expected_revision:current.revision};
  }
  function connect(adopt=false){
    if(closed)return Promise.reject(Error("Stage client is closed."));
    if(connecting)return connecting;
    if(commandBusy)return Promise.reject(Error("Wait for the stage command to finish."));
    if(adopt){try{options.beforeControl?.();}catch(error){return Promise.reject(error);}}
    commandBusy=true;options.onBusy?.(true);
    connecting=(async()=>{
      try{
        if(inflight)await inflight.catch(()=>{});
        const result=await api("state");
        if(adopt&&result.stage)await options.apply(copy(result.stage));
        // A missing receipt does not tell us whether the host kept a one-shot
        // event. Reconnecting adopts authority instead of replaying it twice.
        const discarded=gestures.length;gestures=[];
        blocked=false;
        const status=result.baseline?.available?"Stage connected. Saved starting state available.":"Stage connected. Save a starting state before Back to One.";
        describe(status+(discarded?" Unconfirmed gesture cues were not replayed; check the take before continuing.":""),!!discarded);
        return copy(result);
      }catch(error){blocked=true;describe(error.message,true);throw error;}
      finally{commandBusy=false;connecting=null;if(!closed)options.onBusy?.(false);}
    })();
    return connecting;
  }
  async function send(){
    const frame=copy(options.snapshot());
    const batch=gestures.slice(0,Math.max(0,8-(frame.gestures?.length||0)));
    if(gestures.length&&!batch.length)throw Error("The stage snapshot has no room for queued gesture cues.");
    if(batch.length)frame.gestures=[...(frame.gestures||[]),...batch.map(copy)];
    const result=await api("frame","PUT",{...frame,...tokens(),client_ms:globalThis.performance.now()});
    // Only acknowledge this request's objects. A gesture added while the
    // request was in flight belongs to the next frame, even if it is identical.
    const acknowledged=new Set(batch);gestures=gestures.filter(g=>!acknowledged.has(g));
    options.onPublished?.(copy(frame),copy(result));return result;
  }
  function queueGesture(performer,clip){
    if(closed||blocked||commandBusy||!current){
      describe("Gesture is playing locally. Reconnect stage data before recording gesture cues.",true);return false;
    }
    if(typeof performer!=="string"||!performer||performer.length>96||typeof clip!=="string"||!clip||clip.length>80||!/^[A-Za-z0-9_ .\-|()]+$/.test(clip))
      throw Error("Gesture needs a supported performer and clip pattern.");
    if(gestures.length>=64){
      blocked=true;describe("Gesture capture is behind. Reconnect stage data before recording more cues.",true);return false;
    }
    gestures.push({performer,clip});return true;
  }
  function discardGestures(ids=null){
    if(ids===null){gestures=[];return;}
    const selected=new Set(ids);gestures=gestures.filter(g=>!selected.has(g.performer));
  }
  function publish(now=0,force=false){
    if(closed||blocked||commandBusy||!current||inflight||(!force&&now-lastSent<100))return Promise.resolve(null);
    lastSent=now;
    inflight=send().catch(error=>{blocked=true;describe(error.message,true);throw error;})
      .finally(()=>{inflight=null;});
    return inflight;
  }
  async function command(kind,body={}){
    if(closed||commandBusy)throw Error("A stage command is already in progress.");
    if(blocked)throw Error("Reconnect stage data before sending another command.");
    if(!["baseline","back-to-one"].includes(kind))throw Error("Unknown stage command.");
    options.beforeControl?.();
    commandBusy=true;options.onBusy?.(true);
    try{
      if(inflight)await inflight;
      if(!current)await api("state");
      // Preserve the current unselected elements before a partial reset.
      do{await send();}while(gestures.length);
      const result=await api(kind,"POST",{...body,...tokens()});
      if(result.stage&&kind==="back-to-one")await options.apply(copy(result.stage),{action:kind,...copy(body)});
      if(kind==="back-to-one")discardGestures(body.scope==="selected"?body.performer_ids||[]:null);
      blocked=false;
      const outcome=kind==="baseline"?"Starting state saved on this host.":
        body.scope==="all"?"Back to One: the saved scene is restored.":"Back to One: selected elements restored.";
      describe(outcome+(result.recording_warning?" "+result.recording_warning:""),!!result.recording_warning);
      return copy(result);
    }catch(error){blocked=true;describe(error.message,true);throw error;}
    finally{commandBusy=false;if(!closed)options.onBusy?.(false);}
  }
  return {connect,publish,command,queueGesture,discardGestures,close:()=>{
    closed=true;gestures=[];for(const controller of requests)controller.abort(Error("Stage client is closed."));
  },state:()=>({connected:!!current,blocked,busy:commandBusy,publishing:!!inflight,pendingGestures:gestures.length,host:current&&copy(current)})};
}
return {create};
});
