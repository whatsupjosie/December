/* PubCast 2.5D integrated local production desk.
 * Genuine 2.5D layer composition, independent camera viewports, real canvas MediaRecorder,
 * optional mic capture, transactional local session persistence, no forged backend/Blackbox status.
 */
(function(){
"use strict";
const Core=window.PubCast25D, Render=window.PubCast25DRenderer, Store=window.PubCast25DStore, Capture=window.PubCast25DCapture, Influence=window.PubCastInfluence;
if(!Core||!Render||!Store||!Capture||!Influence||!window.PubCastPerformanceStage){document.body.textContent="Studio dependencies could not load";return;}
const $=id=>document.getElementById(id);
const el={genre:$("genre"),description:$("description"),state:$("state"),alert:$("alert"),events:$("events"),
program:$("program"),preview:$("preview"),programShot:$("programShot"),previewShot:$("previewShot"),
camera:$("cameras"),performer:$("performer"),recBadge:$("recBadge"),audioBadge:$("audioBadge"),
record:$("record"),recordStop:$("recordStop"),start:$("start"),stop:$("stop"),mic:$("mic"),
micLevel:$("micLevel"),micMute:$("micMute"),micMeter:$("micMeter"),timecode:$("timecode"),
playback:$("playback"),sessionList:$("sessionList"),manifest:$("manifest"),download:$("download"),
assetInfo:$("assetInfo"),avatarStatus:$("avatarStatus"),switcherLink:$("switcherLink"),liveMedia:$("liveMedia")};
const world=document.createElement("canvas");world.width=Core.W;world.height=Core.H;
const lastFrame=document.createElement("canvas");lastFrame.width=Core.W;lastFrame.height=Core.H;
const state={pkg:null,voxelProp:null,performers:[],assets:{},avatarBridge:null,avatarError:"",
influence:{...Influence.defaults(),wind_mps:[15,0,0]},influenceBusy:false,sceneDataRequested:false,
programId:null,previewId:null,
session:null,startingProduction:false,media:null,mediaError:null,recorder:null,videoStream:null,micStream:null,audioContext:null,micSource:null,
micGain:null,micAnalyser:null,audioDest:null,recordingPromise:null,recordingComplete:null,recordingStarting:null,
recordingStartedAt:0,recordingId:null,recovery:null,slate:null,recordingTitle:"",
recordingMime:"",microphoneMuted:false,microphoneLevel:1,selected:null,playbackUrl:null,downloadUrl:null,
lastTick:0,blackout:false,panicActive:false,lowerThird:false,lowerText:"BELLA FAUX PAS",scores:[0,0],transition:null,
storageReady:false,assetUrls:{},assetByPackage:{},avatarChecks:0,
sharedSwitcher:null,remoteProgram:null,remotePreview:null,programMixSource:null,mediaPublisher:null,
avatarGeneration:0,avatarLoadingGeneration:-1,loadedActorIds:new Set(),
previewBars:false,lastPanicSeq:0,lastBlackoutSeq:0,lastBarsSeq:0,cuePollBusy:false};
const webcam=window.PubCastStudioWebcam.create({
 button:$("studioWebcamToggle"),camera:$("studioWebcamIndex"),status:$("studioWebcamStatus"),
 selectedActor:()=>el.performer.value,bridge:()=>state.avatarBridge,
 beforeStart:()=>{if(state.influenceBusy)throw Error("Wait for the stage restore before starting webcam performance.");},
});
let influencePanel=null;
const stageClient=window.PubCastPerformanceStage.create({snapshot:performanceSnapshot,apply:applyPerformanceStage,
 beforeControl:()=>{if(webcam.actor())throw Error("Stop webcam performance before saving or restoring replayable scene data.");
   if(state.castingPete||state.voxelSaving||state.assetLoads||state.startingProduction||state.endingProduction)
   throw Error("Wait for casting, set loading, or the production transition before changing the starting state.");},
 onBusy:value=>{state.influenceBusy=value;influencePanel?.busy(value);lockStageInputs(value);},
 onState:result=>influencePanel?.hostState(result),
 onStatus:(message,bad)=>influencePanel?.message(message,bad)});
let selectedServer=null,selectionVersion=0;
const framingOverrides=new Map();let framingControls=null;
const effectiveShot=id=>framingOverrides.get(id)||Core.shot(state.pkg,id);
const archive=window.PubCast25DArchive?.create({store:Store,onState:report=>{
 $("archiveStatus").textContent=report.message;
 $("archivePause").disabled=!(archive.status().busy||report.state==="downloading");
 $("archiveSave").disabled=!state.selected?.blob||!!selectedServer||!!state.recorder||archive.status().busy;
}});
const pr=el.program.getContext("2d"), pv=el.preview.getContext("2d"), prior=lastFrame.getContext("2d");
function status(message,error){
 el.state.textContent=message;el.state.classList.toggle("error",!!error);
}
function error(message){
 el.alert.textContent=message;status("ATTENTION",true);log("ERROR "+message);
}
function log(message){
 const time=new Date().toLocaleTimeString([], {hour12:false});
 const line=document.createElement("div");line.textContent=time+"  "+message;
 el.events.appendChild(line);el.events.scrollTop=el.events.scrollHeight;
 while(el.events.childNodes.length>85)el.events.removeChild(el.events.firstChild);
}
function emit(type,payload){
 if(!state.session)return;
 const e=Core.event(state.session,type,payload||{},Date.now());
 return e;
}
function poolSceneIssue(){
 if(state.influenceBusy)return "The stage is being restored. Camera previews are rendered locally.";
 if(framingOverrides.size)return "Adjusted camera presets are rendered locally. Reset them before creating a camera pool.";
 if(webcam.actor())return "Webcam body and face motion is rendered locally; camera workers do not receive it.";
 if(state.influence.enabled)return "Live wind response is rendered locally; camera workers do not receive it.";
 if(state.voxelProp||Object.values(state.assets).some(Boolean))return "Pooled camera jobs require the bundled set assets. This set is rendered locally.";
 for(const p of state.performers){
   const response=p.response;
   if(response&&["body_offset_m","body_velocity_mps","hair_offset_m","hair_velocity_mps","face_offset_m"].some(key=>response[key]?.some(value=>value!==0)))
     return "Retained physical response is rendered locally. Back to One can restore the saved position before creating a camera pool.";
   const info=state.avatarBridge?.info?.(p.id);
   if(info?.gesture)return "Live gesture animation is rendered locally; camera workers do not receive gesture cues.";
   if(info?.jaw)return "Mouth animation is rendered locally; camera workers do not receive mouth weights.";
   const expected=new URL("./world/test_avatars/"+(p.avatar==="female"?"WalkingGirl":"MakeHuman_Male")+".glb",location.href).href;
   if(info?.sourceUrl!==expected)return "Shared camera previews require the bundled performers to finish loading. This stage is rendered locally.";
 }
 return "";
}
function poolSnapshot(){
 const issue=poolSceneIssue();if(issue)throw Error(issue);
 return {package:state.pkg.id,performers:state.performers.map(p=>({id:p.id,slot:p.slot,avatar:p.avatar,
   position:p.position.slice(),vx:p.vx||0,vy:p.vy||0,moving:!!p.moving})),lowerThird:state.lowerThird,
   lowerText:state.lowerText,scores:state.scores.slice(),blackout:state.blackout};
}
function performanceSnapshot(){
 if(!state.pkg)throw Error("Load a studio set first.");
 if(webcam.actor())throw Error("Webcam body and face motion is captured by local Program video. Stop webcam performance, then reconnect stage data before recording a replayable scene master.");
 const assets={};
 for(const [key,img] of Object.entries(state.assets)){
   if(!img?.src)continue;
   const url=new URL(img.src,location.href);
   if(url.origin!==location.origin||!url.pathname.startsWith("/static/"))
     throw Error("Scene data needs saved set images. This local image can still be captured in the Program video.");
   assets[key]=url.pathname;
 }
 return {package:state.pkg.id,performers:state.performers.map(p=>{
   const info=state.avatarBridge?.info?.(p.id);
   const url=p.avatar_url||(info?.sourceUrl?new URL(info.sourceUrl,location.href).pathname:null);
   return {id:p.id,slot:p.slot,avatar:p.avatar,position:p.position.slice(),vx:p.vx||0,vy:p.vy||0,moving:!!p.moving,
     ...(url?{avatar_url:url}:{}),jaw:info?.jaw||0,influence:Influence.profile(p.influence),
     ...(p.response?{response:structuredClone(p.response)}:{})};
 }),influence:structuredClone(state.influence),assets,lowerThird:state.lowerThird,lowerText:state.lowerText,
 scores:state.scores.slice(),blackout:state.blackout,voxelProp:stageVoxelProp(state.voxelProp)};
}
async function applyPerformanceStage(scene,command={}){
 const partial=command.scope==="selected",ids=new Set(command.performer_ids||[]);
 const panic=state.panicActive;
 if(scene.package!==state.pkg?.id){
   if(state.session)throw Error("This saved scene uses another set. End production before restoring it.");
   loadGenre(scene.package,true);
 }
 state.panicActive=state.panicActive||panic;
 // The host omits absent optional fields. Carrying old performer fields forward
 // would retain later wind velocity or a replacement avatar through a reset.
 const received=new Map(scene.performers.map(p=>[p.id,p]));
 state.performers=(partial?state.performers:scene.performers).map(p=>{
   if(partial&&!ids.has(p.id))return p;
   const saved=received.get(p.id);return {...structuredClone(saved),motionUntil:performance.now()+(saved.moving?450:0)};
 });
 if(!partial||command.reset_environment)state.influence=scene.influence?structuredClone(scene.influence):Influence.defaults();
 if(!partial||command.reset_prop){
   ++voxelRequestGeneration;
   showVoxelPlacement(scene.voxelProp?structuredClone(scene.voxelProp):null);
 }
 if(!partial){
   state.lowerThird=!!scene.lowerThird;state.lowerText=scene.lowerText||"";
   state.scores=(scene.scores||[0,0]).slice();state.blackout=state.panicActive||!!scene.blackout;
 }
 const assets=partial?state.assets:{};
 for(const [key,url] of Object.entries(partial?{}:scene.assets||{})){
   if(state.assets[key]?.src===new URL(url,location.href).href){assets[key]=state.assets[key];continue;}
   assets[key]=await new Promise((resolve,reject)=>{const img=new Image();img.onload=()=>resolve(img);
     img.onerror=()=>reject(Error("Saved set image failed to load: "+url));img.src=url;});
 }
 state.assets=assets;state.assetByPackage[state.pkg.id]=assets;
 const selected=el.performer.value;el.performer.replaceChildren();
 for(const p of state.performers){const option=document.createElement("option");option.value=p.id;option.textContent=p.slot+" ("+p.id+")";el.performer.appendChild(option);}
 if(state.performers.some(p=>p.id===selected))el.performer.value=selected;
 state.avatarGeneration++;await loadActors(true);
 state.peteActor=state.performers.find(p=>p.avatar_url==="/assets/pete_avatar_pubcast_v56.glb")?.id||null;
 for(const p of state.performers)if(!partial||ids.has(p.id)){
   if(command.action==="back-to-one")state.avatarBridge?.stopClip?.(p.id);
   state.avatarBridge?.setJaw?.(p.id,p.jaw||0);
 }
 influencePanel?.refresh();setControls();
}
async function reconnectPerformance(){
 await stageClient.connect(true);
}
function lockStageInputs(busy){
 for(const id of ["moveLeft","moveRight","gesture","reset","scoreLeft","scoreRight","backFile","midFile","frontFile","clearAssets","lower","black"])
   $(id).disabled=busy;
 if(state.pkg)setControls();
}
function showStageSlate(slate){
 state.slate=Core.slateTake(slate);
 syncSlateSetup();
}
function syncSlateSetup(){
 const title=Core.slateTitle(state.slate);
 $("stageSlateTitle").textContent=title?(state.recorder?"Next slate: ":"")+title:"No active production slate";
 const packageId=state.slate?.packageId;
 if(Core.PACKAGES[packageId]&&!state.session&&!state.startingProduction&&!state.castingPete&&state.pkg?.id!==packageId)
   loadGenre(packageId);
 const details=$("stageSlateDetails");
 details.textContent=[state.slate?.actors&&"Cast: "+state.slate.actors,state.slate?.notes,
   Core.PACKAGES[packageId]&&state.pkg?.id!==packageId&&"Next set: "+Core.PACKAGES[packageId].title].filter(Boolean).join(" · ");
 details.hidden=!details.textContent;
 if(state.pkg)setControls();
}
async function safe(fn){
 try{await fn()}catch(e){if(e?.name==="AbortError")return;error(String(e?.message||e));console.error("PubCast 2.5D",e);}
}
function setControls(){
 const active=!!state.session&&!state.startingProduction,rec=!!state.recorder,stopping=!!state.recordingPromise,starting=!!state.recordingStarting;
 framingControls?.refresh();
 el.start.disabled=state.influenceBusy||!!state.session||state.startingProduction||state.castingPete||!!state.voxelSaving;el.genre.disabled=el.start.disabled||!!Core.PACKAGES[state.slate?.packageId];el.stop.disabled=!active||stopping||state.endingProduction;
 el.record.disabled=!active||state.endingProduction||state.panicActive||!!state.remoteProgram||rec||stopping||starting||!state.storageReady;
 el.record.disabled=el.record.disabled||!!state.checkingMic;
 $("checkMic").disabled=!el.mic.checked||!active||state.endingProduction||state.panicActive||rec||starting||stopping;
 $("checkMic").textContent=state.checkingMic?"CANCEL MIC CHECK":state.checkedMic?"RELEASE LOCAL MIC":"CHECK LOCAL MIC";
 $("cut").disabled=$("fade").disabled=!active||!!state.endingProduction;
 for(const button of el.camera.children)button.disabled=state.startingProduction||!!state.endingProduction;
 el.recordStop.disabled=(!rec&&!starting)||stopping;
 el.mic.disabled=rec||starting||stopping;
 el.recordStop.textContent=starting?"CANCEL RECORDING START":"STOP RECORDING";
 el.record.disabled=el.record.disabled||!!state.recovery;
 $("voxelPlacementControls").disabled=state.influenceBusy||!!state.session||state.startingProduction||!!state.voxelSaving;
 $("castPete").disabled=el.start.disabled||!!state.castingPete||!!state.peteActor;
 $("speakPete").disabled=!active||!state.peteActor||!!state.peteSpeaking||state.panicActive||state.endingProduction;
 $("stopPete").disabled=!state.peteSpeaking;
 $("recoveryPanel").hidden=!state.recovery;
 $("archiveSave").disabled=!state.selected?.take||!state.selected?.blob||rec||starting||stopping||!!selectedServer||!archive||archive.status().busy;
 $("archiveRefresh").disabled=rec||starting||stopping;
 $("archiveBundle").disabled=rec||starting||stopping||!selectedServer;
 el.recBadge.textContent=rec?"● REC "+(state.recordingTitle||state.recordingMime):starting?"PREPARING RECORDING":"REC OFF";
 el.recBadge.style.color=rec?"#ff7070":"";
 const microphoneLive=localInput().micStream?.getAudioTracks().some(t=>t.readyState==='live');
 el.audioBadge.textContent=microphoneLive?"MIC "+(state.microphoneMuted?"MUTED":"ACTIVE"):"MIC OFF";
 if(!microphoneLive)el.micMeter.value=0;
 el.micMute.textContent=state.microphoneMuted?"UNMUTE MIC":"MUTE MIC";
 el.micMute.disabled=!microphoneLive;
 el.micLevel.disabled=!microphoneLive;
 if(state.startingProduction)status("STARTING PRODUCTION");
 else if(active&&state.panicActive)status("PANIC: BLACKOUT",true);
 else if(!active&&el.state.textContent!=="ATTENTION")status("STANDBY");
 else if(active&&el.state.textContent!=="ATTENTION")status(state.blackout?"BLACKOUT":rec?"RECORDING":"ON AIR");
}
function buildCameras(){
 el.camera.replaceChildren();
 for(const shot of state.pkg.cameras){
  const btn=document.createElement("button");
  btn.type="button";btn.textContent=shot.label;btn.dataset.shot=shot.id;
  btn.addEventListener("click",()=>safe(()=>choosePreview(shot.id)));
  el.camera.appendChild(btn);
 }
 refreshCameraUI();
}
function refreshCameraUI(){
 if(!state.pkg)return;
 framingControls?.refresh();
 for(const btn of el.camera.children){
  const s=btn.dataset.shot;
  btn.classList.toggle("selected",!state.remotePreview&&s===state.previewId);
  btn.textContent=state.pkg.cameras.find(x=>x.id===s).label+
    (!state.remoteProgram&&s===state.programId?" [PGM]":"")+(!state.remotePreview&&s===state.previewId?" [PVW]":"");
 }
 const camera=id=>state.pkg.cameras.find(x=>x.id===id);
 el.programShot.textContent="PGM: "+(state.remoteProgram||camera(state.programId)?.label||"—");
 el.previewShot.textContent="PVW: "+(state.remotePreview||camera(state.previewId)?.label||"—");
}
let previousContact=null;
function trackContact(){
 const current=Render.attachmentContact(state);
 const changed=current?.prop_id!==previousContact?.prop_id||current?.performer!==previousContact?.performer;
 if(changed&&previousContact)emit("prop.detached",previousContact);
 if(changed&&current)emit("prop.attached",current);
 if(!changed&&current&&previousContact&&current.seatRequested!==previousContact.seatRequested)
   emit("prop.seat_request",current);
 previousContact=current;
}
function stageVoxelProp(prop){
 if(!prop)return null;
 const {prop_id,x,y,size,angle,blocks,attachment_performer_id,attachment_height_m,attachment_pose}=prop;
 return {prop_id,x,y,size,angle,blocks:blocks.map(({x,y,z,color})=>({x,y,z,color})),
   ...(attachment_performer_id?{attachment_performer_id,attachment_height_m,attachment_pose}:{})};
}
function voxelPlacementReceipt(placement){
 const {blocks,...receipt}=placement;
 return receipt;
}
async function voxelRequest(endpoint,options){
 const response=await fetch("/api/studio25d/voxel-props/"+endpoint,{
   signal:globalThis.AbortSignal?.timeout?.(5000),...options,
 });
 if(!response.ok){
   const {detail}=await response.json().catch(()=>({}));
   const error=Error(typeof detail==="string"?detail:`Voxel request failed (HTTP ${response.status})`);
   error.status=response.status;throw error;
 }
 return response.json();
}
function showVoxelPlacement(placement){
 state.voxelProp=placement;
 $("retirePrevious").disabled=!placement?.attachment_performer_id;
 $("retirePrevious").checked=false;
 const select=$("voxelProp");
 if(placement?.prop_id&&![...select.options].some(option=>option.value===placement.prop_id))
   select.add(new Option(placement.label||placement.prop_id,placement.prop_id));
 select.value=placement?.prop_id||"";
 if(placement?.attachment_performer_id&&select.selectedOptions[0])
   select.selectedOptions[0].dataset.performer=placement.attachment_performer_id;
 if(placement?.grip)select.selectedOptions[0].dataset.grip="true";
 $("voxelGrip").value=placement?.grip||"";
 $("voxelAttach").checked=!!placement?.attachment_performer_id;
 updateVoxelAttachment();
 $("voxelX").value=placement?Math.round(placement.x*100):35;
 $("voxelY").value=placement?Math.round(placement.y*100):76;
 $("voxelSize").value=placement?Math.round(placement.size*100):15;
 $("voxelAngle").value=placement?.angle??0;
 $("voxelStatus").textContent=placement?`Placed: ${placement.label||placement.prop_id}`:"No voxel prop placed.";
}
function updateVoxelAttachment(){
 const performer=$("voxelProp").selectedOptions[0]?.dataset.performer;
 const grip=$("voxelGrip");
 grip.disabled=!performer||$("voxelProp").selectedOptions[0]?.dataset.grip!=="true";
 if(grip.disabled)grip.value="";
 $("voxelAttach").disabled=!performer;
 $("voxelCenter").disabled=!performer;
 if(!performer)$("voxelAttach").checked=false;
 $("voxelAttachHelp").textContent=!grip.disabled?
   `Choose a hand for ${performer} and enable attachment. A missing hand bone hides the overlay.`:performer?
   `Fitted performer: ${performer}. Set the zone center and width. The prop hides when the performer leaves.`:
   "Choose a temporary adaptive prop fitted to a performer to enable attachment.";
}
let voxelRequestGeneration=0;
async function loadVoxelPlacement(pkg){
 const generation=++voxelRequestGeneration;
 const status=$("voxelStatus");
 const [assets,saved]=await Promise.allSettled([voxelRequest("assets"),voxelRequest(pkg.id)]);
 if(pkg!==state.pkg||generation!==voxelRequestGeneration||state.session)return;
 if(assets.status==="fulfilled"){
   const select=$("voxelProp");
   select.replaceChildren(new Option("None",""));
   for(const prop of assets.value.props){
     const option=new Option(prop.label,prop.prop_id);
     option.dataset.grip=String(!!prop.grip_performer_id);
     if(prop.grip_performer_id)option.dataset.performer=prop.grip_performer_id;
     if(prop.attachment_performer_id)option.dataset.performer=prop.attachment_performer_id;
     select.add(option);
   }
 }
 if(saved.status==="fulfilled"){
   showVoxelPlacement(saved.value.placement);
   return;
 }
 status.textContent=saved.reason.message;
 // Static/offline use has no shared placement. A known placement must be resolved.
 if(state.voxelProp||saved.reason.status===422||saved.reason.status>=500)throw saved.reason;
}
async function saveVoxelPlacement(){
 if(state.session||state.startingProduction||state.voxelSaving)return;
 const pkg=state.pkg, prop_id=$("voxelProp").value;
 const placement=prop_id?{prop_id,x:Number($("voxelX").value)/100,y:Number($("voxelY").value)/100,
   size:Number($("voxelSize").value)/100,angle:Number($("voxelAngle").value),
   attach_on_contact:$("voxelAttach").checked,grip:$("voxelAttach").checked&&$("voxelGrip").value||null}:null;
 if(placement?.attach_on_contact&&!$("voxelGrip").disabled&&!placement.grip)throw Error("Select the left or right hand.");
 if(placement?.attach_on_contact&&!state.performers.some(p=>p.id===$("voxelProp").selectedOptions[0]?.dataset.performer))
   throw Error("The fitted performer is absent. Use the exact Studio performer ID in the PubWorld fit.");
 ++voxelRequestGeneration;
 state.voxelSaving=true;setControls();
 try{
   const saved=await voxelRequest(pkg.id,{method:"PUT",headers:{"Content-Type":"application/json"},
     body:JSON.stringify({placement,...($("retirePrevious").checked&&state.voxelProp&&state.voxelProp.prop_id!==prop_id?
       {retire_previous:state.voxelProp.prop_id}:{})})});
   if(pkg===state.pkg){
     const old=state.voxelProp?.prop_id;
     showVoxelPlacement(saved.placement);
     if(saved.retirement){
       $("voxelStatus").textContent+=" "+saved.retirement;
       if(saved.retired)Array.from($("voxelProp").options).find(o=>o.value===old)?.remove();
     }
   }
 }finally{state.voxelSaving=false;setControls();}
}
let fitChannel;
function openFitChannel(performer){
 fitChannel?.close();
 if(!window.BroadcastChannel||!crypto.randomUUID)return null;
 const token=crypto.randomUUID();
 const pkg=state.pkg;
 const channel=new BroadcastChannel("pubcast-fit-"+token);
 fitChannel=channel;
 channel.onmessage=async({data})=>{
   if(!/^prp_[0-9a-f]{10}$/.test(data?.prop_id))return;
   const ready=()=>channel===fitChannel&&pkg===state.pkg&&el.performer.value===performer&&
     !state.session&&!state.startingProduction&&!state.voxelSaving&&!state.influenceBusy;
   if(!ready())return;
   const generation=voxelRequestGeneration;
   try{
     const {props}=await voxelRequest("assets");
     if(!ready()||generation!==voxelRequestGeneration)return;
     const prop=props.find(row=>row.prop_id===data.prop_id&&row.attachment_performer_id===performer);
     const actor=state.performers.find(row=>row.id===performer);
     if(!prop||!actor)return;
     const select=$("voxelProp");
     let option=[...select.options].find(item=>item.value===prop.prop_id);
     if(!option){option=new Option(prop.label,prop.prop_id);select.add(option);}
     option.dataset.performer=performer;
     select.value=prop.prop_id;
     option.dataset.grip=String(!!prop.grip_performer_id);
     if(prop.grip_performer_id)option.dataset.performer=prop.grip_performer_id;
     $("voxelGrip").value="";
     $("voxelAttach").checked=true;
     updateVoxelAttachment();
     centerVoxelZone();
     $("voxelStatus").textContent="Ready to place "+prop.label+". Check the zone and save placement.";
     channel.postMessage({selected:prop.prop_id});
     $("voxelFitDialog").close();
     $("voxelProp").focus();
   }catch(e){$("voxelStatus").textContent=e.message;}
 };
 return token;
}
function centerVoxelZone(){
 const performer=$("voxelProp").selectedOptions[0]?.dataset.performer;
 const actor=state.performers.find(row=>row.id===performer);
 if(!actor)throw Error("The fitted performer is absent from this set.");
 $("voxelX").value=Math.round(actor.position[0]*100);
 $("voxelY").value=Math.round(actor.position[1]*100);
}
function refreshVoxelPlacement(){
 loadVoxelPlacement(state.pkg).catch(error=>log("VOXEL PREFLIGHT: "+error.message));
}

function loadGenre(id,restoring=false){
 if(state.influenceBusy&&!restoring)throw Error("Wait for the stage restore before changing the set.");
 if(state.session||state.startingProduction||state.castingPete||state.voxelSaving)throw Error("Finish production, casting, or set setup before changing the set");
 const pkg=Core.PACKAGES[id];if(!pkg)throw Error("Unknown package "+id);
 Core.validate(pkg);
 stageClient.discardGestures();
 void webcam.stop();
 // All GLB actor instances belong to ONE current production package.
 // Clear before replacing; unique IDs prevent an old async loader from
 // overwriting a new package's actor with the same performer number.
 state.avatarGeneration++;
 state.peteActor=null;
 $("peteStatus").textContent="";
 if(state.avatarBridge?.clear)for(const id of state.loadedActorIds)state.avatarBridge.clear(id);
 state.loadedActorIds.clear();
 state.pkg=pkg;framingOverrides.clear();
 state.voxelProp=null;refreshVoxelPlacement();
 state.performers=pkg.performers.map(p=>({id:"p25d-"+pkg.id+"-"+p.id,slot:p.slot,position:p.position.slice(),
 avatar:p.avatar,moving:false,vx:0,vy:0,motionUntil:0,influence:Influence.profile()}));
 state.programId=pkg.cameras[0].id;state.previewId=pkg.cameras[1].id;
 state.assets=state.assetByPackage[id]||(state.assetByPackage[id]={});
 state.blackout=false;state.panicActive=false;state.lowerThird=false;state.lowerText=pkg.graphics;
 state.scores=[0,0];state.transition=null;
 el.description.textContent=pkg.title+" · "+pkg.subtitle+" — "+pkg.cameras.length+" preset shots";
 el.genre.value=id;el.performer.replaceChildren();
 for(const p of state.performers){
  const o=document.createElement("option");o.value=p.id;o.textContent=p.slot+" ("+p.id+")";el.performer.appendChild(o);
 }
 buildCameras();setControls();log("SET "+pkg.title+" / "+pkg.cameras.length+" camera configurations");
 loadActors();
 influencePanel?.refresh();
}
async function choosePreview(id){
 if(state.startingProduction||state.endingProduction)throw Error("Wait for the production transition to finish");
 Core.shot(state.pkg,id);
 if(state.sharedSwitcher?.connected()){
   await state.sharedSwitcher.choosePreview(id);
 } else {
   state.previewId=id;refreshCameraUI();
 }
 emit("camera.preview",{id,shared:!!state.sharedSwitcher?.connected()});log("PREVIEW "+id);
}
function makeTransition(duration=600,elapsedMs=0){
 prior.clearRect(0,0,Core.W,Core.H);
 prior.drawImage(el.program,0,0,Core.W,Core.H);
 state.transition={started:performance.now()-Math.max(0,elapsedMs),duration};
}
async function cut(dissolve){
 if(!state.session||state.startingProduction||state.endingProduction)throw Error("Program switching requires an active production");
 const old=state.programId, wanted=state.previewId;
 if(state.sharedSwitcher?.connected()){
   // The same canonical switcher operates the studio; never take locally on HTTP failure.
   if(dissolve)makeTransition();
   try { await state.sharedSwitcher.take(!!dissolve); }
   catch(e) {state.transition=null;throw e;}
 } else {
   if(dissolve)makeTransition();else state.transition=null;
   state.programId=wanted;state.previewId=old;
   refreshCameraUI();
 }
 emit(dissolve?"camera.dissolve":"camera.cut",{from:old,to:state.programId,durationMs:dissolve?600:0,shared:!!state.sharedSwitcher?.connected()});
 log((dissolve?"DISSOLVE ":"CUT ")+old+" → "+state.programId);
}
function sharedSwitcherState(next) {
 if(!state.session)return;
 const previous=state.programId;
 const previousRemote=state.remoteProgram;
 if(state.switcherError){
   if(el.alert.textContent===state.switcherError){el.alert.textContent="";status("ON AIR");}
   state.switcherError=null;
   el.switcherLink.textContent="VIDEO: SHARED SWITCHER";
   el.switcherLink.style.color="#79e9b0";
 }
 const transition=next.transition||{};
 if(next.program&&next.program!==previous&&transition.type==="dissolve"){
   const elapsed=Number.isFinite(Number(transition.started_at))
     ? Date.now()-Number(transition.started_at)*1000 : Number.POSITIVE_INFINITY;
   const duration=Math.min(4000,Math.max(0,Number(transition.duration_ms)||0));
   if(duration&&elapsed>=-100&&elapsed<duration){
     // A second director can trigger a real remote dissolve. Respect the
     // server timestamp so late polling does not replay a finished transition.
     makeTransition(duration,elapsed);
   }
 }
 state.remoteProgram=next.remoteProgram;
 state.remotePreview=next.remotePreview;
 if(next.program)state.programId=next.program;
 if(next.preview)state.previewId=next.preview;
 refreshCameraUI();
 if(next.remoteProgram) {
   if(previousRemote!==next.remoteProgram){
     const reason="Program switched to a source with no local video feed: "+next.remoteProgram;
     log(reason);
     emit("camera.program_unavailable",{source:next.remoteProgram});
     if(state.recorder||state.recordingStarting){
       state.mediaError=state.mediaError||Error(reason);
       stopRecording({immediate:true}).catch(e=>error(e.message));
     }
   }
 } else {
   emit("camera.shared_state",{program:state.programId,preview:state.previewId,transition:next.transition});
 }
 setControls();
}
function sharedSwitcherWarning(reason) {
 if(!state.session)return;
 state.switcherError=reason;
 el.switcherLink.textContent="VIDEO SYNC LOST";
 el.switcherLink.style.color="#ff8b8b";
 error(reason);
}
function cue(type,payload){
 emit("cue."+type,payload||{});log("CUE "+type+(payload?.performer?" "+payload.performer:""));
}
function applyLowerThird(value,shared){
 const text=String(value||"").trim().slice(0,240);
 const enabled=!!text;
 $("lower").textContent=enabled?"CLEAR LOWER THIRD":"SHOW LOWER THIRD";
 if(state.lowerThird===enabled&&(!enabled||state.lowerText===text))return;
 state.lowerThird=enabled;
 if(enabled)state.lowerText=text;
 cue("lower_third",{enabled,text,shared});
}
async function setLowerThird(value){
 const text=String(value||"").trim().slice(0,240);
 if(state.sharedSwitcher?.connected()){
   const response=await fetch("/api/state/production",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({lower_third:text}),signal:AbortSignal.timeout(8000)});
   if(!response.ok)throw Error("Lower-third command rejected: HTTP "+response.status);
   const result=await response.json();
   if(result.lower_third!==text)throw Error("Lower-third command not confirmed");
   applyLowerThird(result.lower_third,true);
 }else applyLowerThird(text,false);
}
function drawPreviewBars(c){
 const colors=["#ddd","#f0db34","#16dade","#31da4e","#d146e3","#e24f42","#225bec","#161616"];
 for(let i=0;i<colors.length;i++){c.fillStyle=colors[i];c.fillRect(i*Core.W/colors.length,0,Core.W/colors.length,Core.H*.72);}
 c.fillStyle="#121212";c.fillRect(0,Core.H*.72,Core.W,Core.H*.28);
 c.fillStyle="#ffffff";c.font="bold 26px system-ui";c.textAlign="center";
 c.fillText("PUBCAST PREVIEW TEST PATTERN — NOT A CAMERA",Core.W/2,Core.H*.84);
}
async function syncServerVideoCues(){
 if(!state.session||state.cuePollBusy)return;
 const session=state.session;
 state.cuePollBusy=true;
 try{
   const response=await fetch("/api/state/production",{cache:"no-store",signal:AbortSignal.timeout(3000)});
   if(!response.ok)return;
   const remote=await response.json();
   if(state.session!==session||!remote||typeof remote!=="object")return;
   const panicSeq=Number(remote.panic_seq)||0;
   if(panicSeq>state.lastPanicSeq&&panicSeq>Date.parse(state.session.startedAt)/1000){
     state.lastPanicSeq=panicSeq;state.blackout=true;state.panicActive=true;
     releaseMicCheck();
     void window.PubCastAudioDesk?.close();
     void webcam.stop();
     window.PubcastSpeech?.stop();
     cue("remote_panic",{panicSeq});
     status("PANIC: BLACKOUT");
     if(state.recorder||state.recordingStarting)await stopRecording({immediate:true});
     if(state.session!==session)return;
   }
   const blackSeq=Number(remote.blackout_seq)||0;
   if(blackSeq&&blackSeq!==state.lastBlackoutSeq){
     state.lastBlackoutSeq=blackSeq;
     if(blackSeq>state.lastPanicSeq){
       state.blackout=remote.blackout===true;
       if(!state.blackout)state.panicActive=false;
       if(state.blackout)state.programVideo?.submit(false);
       cue("remote_blackout",{enabled:state.blackout});
     }
   }
   const barsSeq=Number(remote.preview_bars_seq)||0;
   if(barsSeq&&barsSeq!==state.lastBarsSeq){
     state.lastBarsSeq=barsSeq;state.previewBars=remote.preview_bars===true;
     cue("preview_bars",{enabled:state.previewBars});
   }
   if(state.sharedSwitcher?.connected()&&typeof remote.lower_third==="string")applyLowerThird(remote.lower_third,true);
   setControls();
 }catch(e){if(state.sharedSwitcher?.connected())log("VIDEO CUE POLL ERROR "+e.message);}
 finally{state.cuePollBusy=false;}
}
function move(delta){
 if(state.influenceBusy)throw Error("Wait for the stage restore to finish before moving a performer.");
 const p=state.performers.find(p=>p.id===el.performer.value);if(!p)return;
 const old=p.position[0];p.position[0]=Math.min(.9,Math.max(.1,Math.round((old+delta)*100)/100));
 p.vx=delta;p.vy=0;p.moving=true;p.motionUntil=performance.now()+450;
 cue("blocking",{performer:p.id,from:old,to:p.position[0],y:p.position[1]});
}
async function animate(){
 if(state.influenceBusy)throw Error("Wait for the stage restore to finish before playing a gesture.");
 const p=state.performers.find(p=>p.id===el.performer.value);
 if(!p)return;
 const patterns="wave|gesture|talk|cheer|nod|react|point|look|greet";
 if(!state.avatarBridge?.playClip?.(p.id,patterns))return error("No matching real gesture animation in "+p.id+"'s loaded GLB");
 state.sceneDataRequested=true;
 stageClient.queueGesture(p.id,patterns);
 cue("animation",{performer:p.id,clipPattern:patterns});
 await stageClient.publish(performance.now(),true);
}
async function reset(){
 if(!el.performer.value)throw Error("Select a performer first.");
 await stageClient.command("back-to-one",{scope:"selected",performer_ids:[el.performer.value]});
 cue("blocking.reset",{performer:el.performer.value});
}
async function startProduction(){
 if(state.session||state.startingProduction||state.castingPete||state.voxelSaving)throw Error("Production, casting, or set setup is already underway");
 state.startingProduction=true;
 el.alert.textContent="";
 setControls();
 try{
  await loadVoxelPlacement(state.pkg);
  const sess=Core.makeSession(state.pkg,Date.now());state.session=sess;
  previousContact=null;
  if(state.voxelProp)sess.voxelPlacement=voxelPlacementReceipt(state.voxelProp);
  if(state.slate)sess.slate=state.slate;
  emit("production.start",{package:state.pkg.id,program:state.programId,cameraFraming:[...framingOverrides.values()].map(s=>({id:s.id,center:s.center,zoom:s.zoom}))});
  try{if(state.storageReady)await Store.save(sess)}catch(e){state.session=null;throw Error("Cannot persist session start: "+e.message);}
  state.remoteProgram=null;state.remotePreview=null;state.switcherError=null;
  const Shared=window.PubCast25DSharedSwitcher;
  if(Shared){
    const bridge=Shared.create({onState:sharedSwitcherState,onError:sharedSwitcherWarning});
    const result=await bridge.attach(state.pkg);
    state.sharedSwitcher=bridge;
    el.switcherLink.textContent=result.shared?"VIDEO: SHARED SWITCHER":"VIDEO: LOCAL ONLY";
    el.switcherLink.style.color=result.shared?"#79e9b0":"#efd18b";
    log(result.shared?"SHARED SWITCHER ATTACHED: "+result.sourceCount+" stage cameras":"LOCAL VIDEO MODE: "+result.reason);
    if(result.shared&&window.PubCast25DFramePublisher){
      state.mediaPublisher=window.PubCast25DFramePublisher.create({
        session:sess.id,sourceId:id=>Shared.sourceId(state.pkg.id,id),
        onState:feed=>{
          el.liveMedia.textContent=feed.live?"REMOTE FRAMES: CONFIRMED ("+feed.frames+")":"REMOTE FRAMES: OFF";
          el.liveMedia.style.color=feed.live?"#79e9b0":"";
        },
        onError:(reason,count)=>{
          if(count===1||count===3||count%10===0){
            el.liveMedia.textContent="REMOTE FRAMES: ERROR";
            el.liveMedia.style.color="#ff8b8b";log(reason);
          }
        }
      });
    }
  }else{
    el.switcherLink.textContent="VIDEO: LOCAL ONLY";
    log("Shared switcher adapter unavailable; local-only production");
  }
  log("PRODUCTION START "+sess.id);
 }finally{
   state.startingProduction=false;
   setControls();
 }
}
async function stopProduction(){
 if(state.startingProduction||state.endingProduction||!state.session)return;
 state.endingProduction=true;setControls();
 try{
  releaseMicCheck();
  void webcam.stop();
  window.PubcastSpeech?.stop();
  await window.PubCastAudioDesk?.close();
  if(!state.session)return;
  if(state.recorder||state.recordingStarting)await stopRecording();
  if(state.recovery)throw Error("Save the unsaved take before ending this production. A recovery copy can also be downloaded below.");
  const sess={...state.session,events:state.session.events.slice()};
  const endedAt=Date.now();
  if(previousContact)Core.event(sess,"prop.detached",{...previousContact,reason:"production_end"},endedAt);
  Core.event(sess,"production.stop",{},endedAt);
  Core.finish(sess,endedAt);
  if(state.storageReady)await Store.save(sess);
  state.clacker?.close();state.clacker=null;
  try{await window.PubCastCameraPool?.endProduction?.();}catch(e){log("POOL CLOSE WARNING "+e.message);}
  if(state.mediaPublisher){
    try{await state.mediaPublisher.stop()}catch(e){log("LIVE MEDIA RELEASE WARNING "+e.message)}
    state.mediaPublisher=null;
  }
  state.sharedSwitcher?.detach();state.sharedSwitcher=null;
  state.remoteProgram=null;state.remotePreview=null;
  el.switcherLink.textContent="VIDEO: LOCAL ONLY";
  el.liveMedia.textContent="REMOTE FRAMES: OFF";el.liveMedia.style.color="";
  state.session=null;log("PRODUCTION END "+sess.id);setControls();await refreshSessions();
 }finally{state.endingProduction=false;syncSlateSetup();setControls();}
}
function recordedMime(){
 if(typeof MediaRecorder==="undefined")throw Error("MediaRecorder is unavailable in this browser");
 const types=["video/webm;codecs=vp9,opus","video/webm;codecs=vp8,opus","video/webm;codecs=vp9","video/webm;codecs=vp8","video/webm","video/mp4"];
 return types.find(x=>MediaRecorder.isTypeSupported?.(x))||"";
}
function cleanupMedia(media=state){
 media.programVideo?.close();media.programVideo=null;
 media.micHandle?.stop();media.micHandle=null;
 for(const track of media.capturedAudioStream?.getTracks()||[])track.stop();
 for(const track of media.videoStream?.getTracks()||[])track.stop();
 for(const track of media.micStream?.getTracks()||[])track.stop();
 for(const track of media.audioDest?.stream?.getTracks()||[])track.stop();
 try{media.micSource?.disconnect()}catch(_){}
 try{media.micGain?.disconnect()}catch(_){}
 try{media.programMixSource?.disconnect()}catch(_){}
 if(media.audioContext&&media.audioContext!==window.PubcastProgramAudio?.context&&media.audioContext.state!=="closed")media.audioContext.close().catch(console.warn);
 media.videoStream=null;media.micStream=null;media.audioContext=null;
 media.micSource=null;media.micGain=null;media.micAnalyser=null;media.audioDest=null;media.programMixSource=null;
}
const captureOwner=Capture.id();
function captureLease(id,owner,onFailure=()=>{}){
 let busy=false,closed=false;
 const timer=setInterval(async()=>{
  if(busy)return;busy=true;
  try{await Store.renewCapture(id,owner);}catch(e){if(!closed)onFailure(e);}finally{busy=false;}
 },2000);
 return ()=>{closed=true;clearInterval(timer);};
}
const RECORD_ROOM=new URLSearchParams(location.search).get("room")||"studio";
function localInput(){
 return state.checkedMic||state.recordingStarting?.media||state;
}
function releaseMicCheck(){
 const media=state.checkedMic;
 if(!media)return;
 state.checkedMic=null;state.checkingMic=false;
 cleanupMedia(media);el.micMeter.value=0;
 $("checkMicStatus").textContent="Local microphone released.";
 setControls();
}
function checkLocalTrack(media){
 if(!media.micStream?.getAudioTracks().some(t=>t.readyState==="live"&&t.enabled&&!t.muted))
   throw Error("Local microphone stopped before recording");
}
async function openLocalInput(media,check){
 const programAudio=window.PubcastProgramAudio;
 if(!programAudio.allowed())throw Error("Microphones are blocked in this room");
 const stream=media.micStream=await window.PubCastAudioDesk.localMicrophone(check);check();
 media.micHandle=programAudio.attachInput('local-microphone',stream,{label:'Local microphone',
   onStop:()=>{
     stream.getTracks().forEach(t=>t.stop());
     if(state.checkedMic===media){
       state.checkedMic=null;state.checkingMic=false;
       $("checkMicStatus").textContent="Local microphone stopped. Check it again before recording.";
     }
   }});
 programAudio.configureInput(media.micHandle.id,{muted:state.microphoneMuted,volume:state.microphoneLevel});
 media.micGain=media.micHandle.gain;media.micAnalyser=media.micHandle.analyser;setControls();
 const until=performance.now()+5000,start=media.audioContext.currentTime;
 while(media.audioContext.currentTime-start<0.25||stream.getAudioTracks()[0]?.muted){
   check();
   if(performance.now()>=until)throw Error("Local microphone did not become ready");
   await new Promise(resolve=>setTimeout(resolve,50));check();
 }
 checkLocalTrack(media);
}
async function checkMic(){
 if(state.checkedMic){releaseMicCheck();return;}
 const session=state.session,mixer=window.PubcastProgramAudio;
 if(!session||!el.mic.checked||state.askingToRecord||state.recordingStarting||state.recorder||state.recordingPromise)return;
 const media=state.checkedMic={};
 const check=()=>{
   if(state.checkedMic!==media||state.session!==session||state.endingProduction||state.panicActive||!el.mic.checked||!mixer.allowed())
     throw new DOMException("Microphone check canceled","AbortError");
 };
 state.checkingMic=true;setControls();
 $("checkMicStatus").textContent="Waiting for a microphone turn and permission…";
 try{
   const permission=await window.PubCastRecordPermission.check(RECORD_ROOM);check();
   if(!permission.allowed)throw Error(permission.reason);
   media.audioContext=mixer.ensureContext();await media.audioContext.resume();check();
   await openLocalInput(media,check);check();
   state.checkingMic=false;
   $("checkMicStatus").textContent="Local mic connected to Program. Speak and check the meter. Recording is off.";
   setControls();
 }catch(e){
   if(state.checkedMic===media)releaseMicCheck();
   else cleanupMedia(media);
   throw e;
 }
}
// A cue for the director, never a second recorder or a shifted timeline.
function beginPreroll(capture,mixer){
 const inputs=Array.from(mixer.inputs.values());
 const {startFrame,sampleRate}=capture.syncWindow;
 state.preroll={id:capture.id,inputs,startFrame,sampleRate,announced:false};
 $("rollCue").textContent=inputs.length?"RECORDING ROOM TONE · Keep quiet for at least two seconds.":"RECORDING PRE-ROLL · No microphone on the mixer.";
}
function updatePreroll(capture,progress){
 const roll=state.preroll;
 if(!roll||roll.id!==capture.id||roll.announced||state.recordingPromise||state.panicActive||state.mediaError)return;
 const mixer=window.PubcastProgramAudio;
 const frame=Math.round(mixer.context.currentTime*roll.sampleRate);
 if(progress.durationMs<2000||frame-roll.startFrame<2*roll.sampleRate)return;
 const changed=roll.inputs.some(input=>mixer.inputs.get(input.id)!==input||
   (input.playoutGap&&(input.playoutGap.endFrame===null||input.playoutGap.endFrame>=roll.startFrame)));
 roll.announced=true;
 $("rollCue").textContent=changed?"HOLD · Microphone interrupted during pre-roll. Check the desk.":
   roll.inputs.length?"PRE-ROLL SAVED · Check levels, then call action.":"PRE-ROLL SAVED · No microphone was selected.";
 emit("recording.preroll",{startFrame:roll.startFrame,cueFrame:frame,sampleRate:roll.sampleRate,
   inputs:roll.inputs.length,changed,checkpointMs:progress.durationMs});
}
async function startRecording(){
 if(state.checkingMic)throw Error("Finish the microphone check before recording");
 if(!state.session||state.startingProduction||state.endingProduction)throw Error("Recording requires an active production");
 if(state.panicActive)throw Error("Clear the PANIC blackout before recording");
 if(state.remoteProgram)throw Error("Choose a Program camera with a local video feed before recording");
 if(state.recorder||state.recordingPromise||state.recordingStarting)throw Error("Already recording or preparing recording");
 if(archive?.status().busy)throw Error("Pause the server save before starting another take");
 if(archive?.status().viewBusy){archive.cancelView();$("archiveStatus").textContent="Server transfer paused for recording. Retry after the take.";}
 if(state.recovery)throw Error("Save or download the unsaved take before recording again");
 if(!state.storageReady)throw Error("Local persistent session storage is unavailable");
 if(!globalThis.crypto?.subtle)throw Error("Recording integrity checks require HTTPS or localhost");
 if(typeof el.program.captureStream!=="function")throw Error("Canvas.captureStream is unsupported");
 // Guests can't record unless the host lets everyone (static/record_permission.js, modules/positions.py).
 if(state.askingToRecord)throw Error("Already asking PubCast whether you may record");
 const requestedSession=state.session;
 state.askingToRecord=true;
 let permission;
 try{permission=await window.PubCastRecordPermission.check(RECORD_ROOM);}finally{state.askingToRecord=false;}
 if(!permission.allowed)throw Error(permission.reason);
 if(state.recorder||state.recordingPromise||state.recordingStarting||state.session!==requestedSession||state.endingProduction||state.panicActive)throw Error("Recording changed while PubCast was asked; press Record again");
 const mime=recordedMime(),sess=state.session,media=state.checkedMic||{},op={cancelled:false,media};
 if(state.checkedMic){
   state.checkedMic=null;
   $("checkMicStatus").textContent="Using the checked microphone for this take.";
 }
 const slateApi=window.PubCastSlate;
 const slateLookup=slateApi?.read().catch(error=>({error}));
 state.recordingStarting=op;state.mediaError=null;state.recordingHasData=false;state.recordingStopImmediate=false;state.finalizingTake=false;setControls();
 const check=()=>{
   if(op.cancelled||state.recordingStarting!==op||state.session!==sess||state.panicActive||state.endingProduction)
     throw new DOMException("Recording start canceled","AbortError");
   if(state.remoteProgram)throw Error("Program has no local video feed");
 };
 let capture=null,adopted=false,stopLease=()=>{};
 try{
   if(!!sess.voxelPlacement!==!!state.voxelProp)
     throw Error("Stage props changed. End production and review placement before recording.");
   if(sess.voxelPlacement){
     const {placement}=await voxelRequest(sess.packageId);check();
     if(!placement||JSON.stringify(voxelPlacementReceipt(placement))!==JSON.stringify(sess.voxelPlacement)||
        JSON.stringify(stageVoxelProp(placement))!==JSON.stringify(stageVoxelProp(state.voxelProp)))
       throw Error("The saved voxel placement changed. End production and reload the set before recording.");
   }
   const programAudio=window.PubcastProgramAudio;
   const desk=window.PubCastAudioDesk;
   if(!desk)throw Error("Audio desk unavailable. Reload the Studio before recording.");
   if(!desk.closed||el.mic.checked)$("captureStatus").textContent="Checking microphones. Waiting for the desk to bring each one live…";
   const ready=await desk.preflight(check);check();
   if(programAudio?.captureOutputStream || el.mic.checked){
     const AC=window.AudioContext||window.webkitAudioContext;
     if(!AC)throw Error("Web Audio mix-to-record unavailable");
     if(!programAudio?.attachInput)throw Error('Shared program audio input mixer unavailable');
     media.audioContext=programAudio.ensureContext();await media.audioContext.resume();check();
     if(programAudio?.captureOutputStream){
       const liveMix=programAudio.captureOutputStream();
       await programAudio.context?.resume?.();check();
       if(!liveMix.getAudioTracks().length)throw Error("Shared program mixer has no capture track");
       media.programMixSource=liveMix;
       media.capturedAudioStream=liveMix.clone();
     }
     if(el.mic.checked&&!media.micStream)await openLocalInput(media,check);
   }
   await ready();check();
   if(!desk.closed||media.micStream){
     const current=await window.PubCastRecordPermission.check(RECORD_ROOM);check();
     if(!current.allowed)throw Error(current.reason);
   }
   const checkLocal=()=>{if(el.mic.checked)checkLocalTrack(media);};
   checkLocal();
   if(state.clacker?.failed){state.clacker.close();state.clacker=null;}
   if(!state.clacker){
     const reference=await window.PubCast25DClacker.create(programAudio.context,sess,e=>{
       state.mediaError=e;error(e.message);stopRecording({immediate:true}).catch(()=>{});
     }, reference=>{
       if(reference.paint(el.program,!state.blackout&&!state.remoteProgram))
         state.videoStream?.getVideoTracks()[0]?.requestFrame?.();
       reference.paint(el.preview,!state.remotePreview,false);
     });
     try{check();}catch(e){reference.close();throw e;}
     state.clacker=reference;
   }
   const slateResponse=await slateLookup;check();
   if(slateResponse?.error){
     if(state.slate)throw Error("Could not confirm the active slate. Reconnect before recording this take.");
     log("Slate unavailable. This clip will use its local take ID.");
   }else if(slateResponse){
     showStageSlate(slateResponse.slate);
   }
   const slate=Core.slateTake(slateResponse?.slate);
   const title=Core.slateTitle(slate);
   let startedAt=Date.now();const id=sess.id+"-take-"+startedAt+"-"+Capture.id().slice(0,8);
   if(slate){
     if(slate.packageId&&slate.packageId!==sess.packageId)
       throw Error("The slate has a different studio set. End this production to load it before rolling.");
     if(!slateResponse.can_edit)throw Error("Ask the director to delegate slate editing before rolling this take.");
     await slateApi.logTake(slate,id);check();
   }
   capture={id,owner:captureOwner,session:structuredClone(sess),mime:mime||"video/webm",syncReferenceId:state.clacker.input.syncReferenceId,
     sourceId:"p25d_"+sess.packageId+"_"+state.programId,startedAt:new Date(startedAt).toISOString(),
     offsetMs:startedAt-Date.parse(sess.startedAt),...(slate?{slate,title}:{})};
   await Store.beginCapture(capture);check();
   media.sourceRecordings=new window.PubCast25DSourceRecordings({mixer:programAudio,session:sess,
     parentTakeId:id,owner:captureOwner,slate,references:[state.clacker.input],onFailure:e=>{
       if(op.cancelled||(state.recordingId!==id&&state.recordingStarting!==op))return;
       state.mediaError=state.mediaError||e;
       $("captureStatus").textContent="Recording interrupted: "+e.message+". Available chunks are retained.";
       if(state.recorder)stopRecording({immediate:true}).catch(e=>error(e.message));
     }});
   await media.sourceRecordings.prepare();check();
   await ready(true);check();checkLocal();
   if(state.mediaError)throw state.mediaError;
   // A running canvas track can queue frames during permission, slate and
   // storage waits. Create it in the same task that starts the encoders.
   media.programVideo=await state.clacker.video(el.program,e=>{
     if(state.recordingId!==id||!state.recorder)return;
     state.mediaError=state.mediaError||e;
     stopRecording({immediate:true}).catch(reason=>error(reason.message));
   });
   check();checkLocal();
   if(state.mediaError)throw state.mediaError;
   media.videoStream=media.programVideo?.stream||el.program.captureStream(30);
   if(!media.videoStream.getVideoTracks().length)throw Error("No video track from program canvas");
   const combined=new MediaStream([...media.videoStream.getVideoTracks()]);
   for(const track of media.capturedAudioStream.getAudioTracks())combined.addTrack(track);
   const rec=new MediaRecorder(combined,mime?{mimeType:mime,videoBitsPerSecond:3000000}:{videoBitsPerSecond:3000000});
   Object.assign(state,media);adopted=true;
   state.recordingSourceId=capture.sourceId;state.recordingMime=capture.mime;
   state.recordingStartedAt=startedAt;state.recordingId=id;
   state.recordingTitle=title;
   let resolve,reject,finishing=false;
   const completion=new Promise((a,b)=>{resolve=a;reject=b;});completion.catch(()=>{});
   state.recordingComplete=completion;
   const fail=e=>{
     state.mediaError=state.mediaError||e;
     $("captureStatus").textContent="Recording interrupted: "+e.message+". Available chunks are retained.";
     stopRecording({immediate:true}).catch(e=>error(e.message));
   };
   const writer=Capture.create({store:Store,id,owner:captureOwner,session:sess,timing:capture,onFailure:fail,
     onProgress:p=>{
       updatePreroll(capture,p);
       if(!state.mediaError)$("captureStatus").textContent="Saved locally: "+p.bytes+" bytes in "+p.chunks+" checkpoints · checkpoint at "+(p.durationMs/1000).toFixed(1)+" seconds";
     }});
   stopLease=captureLease(id,captureOwner,e=>{if(!finishing)fail(e);});
   state.captureWriter=writer;
   // The clacker continues across takes. Bound this take by the actual
   // shared sample clock, independent of delayed storage and Stop events.
   const frameNow=()=>Math.round(media.audioContext.currentTime*media.audioContext.sampleRate);
   function checkpoint(){
     if(capture.durationMs!=null)return capture.durationMs;
     const elapsed=Math.round(performance.now()-capture.origin);
     const bounds=capture.syncWindow;
     bounds.stopFrame=frameNow();
     const audioMs=(bounds.stopFrame-bounds.startFrame)*1000/media.audioContext.sampleRate;
     bounds.maxClockGapMs=Math.max(bounds.maxClockGapMs,Math.round(Math.abs(elapsed-audioMs)));
     return elapsed;
   }
   rec.ondataavailable=e=>{if(e.data?.size){state.recordingHasData=true;writer.push(e.data,checkpoint());}};
   rec.onerror=e=>fail(e.error||Error("MediaRecorder error"));
   rec.onstop=()=>{
    capture.durationMs??=checkpoint();
    media.sourceRecordings.end();
    if(finishing)return;finishing=true;
    state.recordingPromise=completion;setControls();
    finishRecording(rec,writer,capture,sess).then(resolve,reject).finally(()=>stopLease());
   };
   state.recorder=rec;state.recordingStarting=null;
   // The durable reservation can take time: timestamp capture at actual start.
   startedAt=Date.now();capture.startedAt=new Date(startedAt).toISOString();capture.offsetMs=startedAt-Date.parse(sess.startedAt);
   state.recordingStartedAt=startedAt;
   capture.origin=performance.now();
   capture.syncWindow={markerPath:media.programVideo?"audio-worklet":"canvas",encoder:"media-recorder",sampleRate:media.audioContext.sampleRate,startFrame:frameNow(),maxClockGapMs:0,baseLatencyMs:Math.round(1000*media.audioContext.baseLatency)};
   media.sourceRecordings.start();
   rec.start(1000);
   state.endEncoders=()=>{
     capture.durationMs??=checkpoint();
     media.sourceRecordings.end();
     if(rec.state!=="inactive")rec.stop();
   };
   state.sceneSampleFrame=capture.syncWindow.startFrame;
   beginPreroll(capture,programAudio);
   media.programVideo?.submit(!state.blackout&&!state.panicActive&&!state.remoteProgram,capture.syncWindow.startFrame);
   state.permissionWatch=window.PubCastRecordPermission.watch(RECORD_ROOM,reason=>{
    $("captureStatus").textContent="Stopped: "+reason+" What was recorded until now is kept.";
    log("REC STOPPED: "+reason);safe(stopRecording);
   });
   emit("recording.start",{mime:state.recordingMime,microphone:!!state.micStream,
     feedTiming:window.PubCastFeedClock.snapshot(window.PubcastProgramAudio),
     sharedProgramMix:!!state.programMixSource,canvas:[Core.W,Core.H],journal:id,...(slate?{slate,title}:{})});
   $("captureStatus").textContent="Recording started; waiting for the first local checkpoint.";
   log("REC START "+state.recordingMime+" / microphone "+(state.micStream?"ON":"OFF"));syncSlateSetup();setControls();
 }catch(e){
   stopLease();
   await media.sourceRecordings?.stop().catch(()=>{});
   if(adopted){cleanupMedia();state.recorder=null;state.recordingComplete=null;state.captureWriter=null;}
   if(capture)await Store.releaseCapture(capture.id,captureOwner).catch(()=>{});
   if(!adopted&&(op.cancelled||state.recordingStarting!==op||state.session!==sess))
     throw new DOMException("Recording start canceled","AbortError");
   throw e;
 }finally{
   if(!adopted)cleanupMedia(media);
   if(!adopted&&state.recordingStarting===op&&el.mic.checked)$("checkMicStatus").textContent="Local mic off.";
   if(!adopted&&state.recordingStarting===op&&!op.cancelled)$("captureStatus").textContent="Recording did not start. Check the alert before trying again.";
   if(state.recordingStarting===op)state.recordingStarting=null;
   setControls();
 }
}
async function finishRecording(rec,writer,capture,sess){
 state.permissionWatch?.();state.permissionWatch=null;
 try{
   const pending=await writer.settle();let captureError=state.mediaError||pending.error;
   try{await state.sourceRecordings?.stop();}catch(e){captureError=captureError||e;}
   const record=await Store.readCapture(capture.id);
   const blob=await Capture.assemble(record,pending.pending);
   emit("recording.stop",{bytes:blob.size,mime:blob.type,incomplete:!!captureError});
   if(!sess.recordings)sess.recordings=sess.media?[Object.assign({id:sess.id},sess.media)]:[];
   sess.media={id:capture.id,mime:blob.type,bytes:blob.size,sourceId:capture.sourceId,syncReferenceId:capture.syncReferenceId,
     startedAt:capture.startedAt,offsetMs:capture.offsetMs,durationMs:capture.durationMs,syncWindow:capture.syncWindow,
     ...(capture.slate?{slate:capture.slate,title:capture.title,timecode:Core.stageTimecode(capture.offsetMs)}:{}),
     incomplete:!!captureError,journal:{chunks:record.chunks.length,bytes:record.capture.bytes}};
   sess.recordings.push(sess.media);
   state.recovery={session:sess,blob,take:sess.media,capture:{id:capture.id,owner:captureOwner}};
   await Store.save(sess,blob,state.recovery.capture);
   state.recovery=null;
   $("captureStatus").textContent=(captureError?"Incomplete take saved locally: ":"Take saved locally: ")+blob.size+" bytes.";
   log((captureError?"PARTIAL TAKE SAVED ":"REC SAVED ")+blob.size+" bytes; "+sess.events.length+" session events");
   await refreshSessions();
   if(captureError)throw Error("Recording interrupted; available partial media was saved: "+captureError.message);
   return blob;
 }catch(e){
   state.mediaError=e;
   await Store.releaseCapture(capture.id,captureOwner).catch(()=>{});
   log("REC FAILED "+e.message+(state.recovery?"; unsaved media remains available for recovery":"; committed journal chunks are retained"));
   throw e;
 }finally{
   state.endEncoders=null;state.sourceRecordings=null;state.finalizingTake=false;
   state.preroll=null;$("rollCue").textContent="";
   if(state.micStream)$("checkMicStatus").textContent="Local mic off. Check it again for the next take.";
   cleanupMedia();state.recorder=null;state.recordingPromise=null;state.recordingComplete=null;state.captureWriter=null;syncSlateSetup();setControls();
 }
}
// Ordinary Stop gives a short take up to three seconds to produce media.
// PANIC can interrupt that wait and never waits for encoder progress.
function waitForFirstData(rec,ms){
 return new Promise(resolve=>{
  const started=Date.now();
  const look=()=>{
   if(state.recordingHasData||state.recordingStopImmediate||rec.state!=="recording"||Date.now()-started>=ms)return resolve();
   try{rec.requestData();}catch(_){}
   setTimeout(look,100);
  };
  look();
 });
}
async function stopRecording(options){
 state.preroll=null;$("rollCue").textContent="";
 if(options?.immediate===true){
  state.recordingStopImmediate=true;
  // PANIC also stops the independent voice and reference encoders now. Without
  // this they kept capturing until the program take's writer had settled.
  state.sourceRecordings?.end();
 }
 if(state.recordingStarting){
   const op=state.recordingStarting;op.cancelled=true;state.recordingStarting=null;
   if(el.mic.checked)$("checkMicStatus").textContent="Local mic off.";
   cleanupMedia(op.media);$("captureStatus").textContent="Recording start canceled.";setControls();return;
 }
 if(state.recordingPromise){
  // PANIC must not depend on the ordinary Stop's 100 ms poll: browsers slow
  // timers in background tabs to one second or more. Stop the encoder now;
  // onstop is guarded, so the waiting ordinary Stop finishes the same take once.
  if(options?.immediate===true&&state.recorder&&state.recorder.state==="recording"){
   const live=state.recorder;state.finalizingTake=true;
   try{state.endEncoders();}catch(e){state.mediaError=e;live.onstop();}
  }
  return state.recordingPromise;
 }
 if(!state.recorder)return;
 const rec=state.recorder,completion=state.recordingComplete,end=state.endEncoders;
 state.recordingPromise=completion;setControls();
 try{
  if(!state.recordingStopImmediate&&rec.state==="recording")await waitForFirstData(rec,3000);
  // stop() inactivates synchronously, before its final dataavailable and stop
  // events. PANIC may already have stopped this encoder while ordinary Stop
  // waited; only the native stop event can finalize its complete journal.
  state.finalizingTake=true;
  if(rec.state!=="inactive")end();
 }catch(e){state.mediaError=e;rec.onstop();}
 return completion;
}
async function recoverCapture(id){
 if(state.recorder||state.recordingStarting||state.recordingPromise||state.session||state.recovery)
   throw Error("Finish the current production and save its take before recovering another recording");
 const capture=await Store.claimCapture(id,captureOwner);
 const stopLease=captureLease(id,captureOwner);
 try{
   const record=await Store.readCapture(id),blob=await Capture.assemble(record);
   const sess=record.capture.session;
   if(capture.kind==='audio-source'){
     const source={id,parentTakeId:capture.parentTakeId,sourceId:capture.sourceId,label:capture.label,kind:capture.sourceKind||'voice',syncReferenceId:capture.syncReferenceId||null,
       ...(capture.feedTiming?{feedTiming:capture.feedTiming}:{}),
       ...(capture.playoutGaps?.length?{playoutGaps:capture.playoutGaps,audioInterruption:'underflow'}:{}),
       mime:blob.type,bytes:blob.size,startedAt:capture.startedAt,offsetMs:capture.offsetMs,
       ...(capture.slate?{slate:capture.slate,title:capture.title,timecode:Core.stageTimecode(capture.offsetMs)}:{}),
       durationMs:capture.durationMs,preFader:true,incomplete:true,recovered:true};
     await Store.saveSource(sess,source,blob,{id,owner:captureOwner});
     await refreshSessions();return;
   }
   const saved=await Store.read(sess.id);
   sess.sourceTracks=saved.session?.sourceTracks||sess.sourceTracks||[];
   if(!sess.recordings)sess.recordings=sess.media?[Object.assign({id:sess.id},sess.media)]:[];
   sess.media={id,mime:blob.type,bytes:blob.size,sourceId:capture.sourceId,syncReferenceId:capture.syncReferenceId||null,startedAt:capture.startedAt,
     offsetMs:capture.offsetMs,durationMs:record.capture.durationMs,incomplete:true,recovered:true,
     ...(record.capture.syncWindow?{syncWindow:record.capture.syncWindow}:{}),
     ...(capture.slate?{slate:capture.slate,title:capture.title,timecode:Core.stageTimecode(capture.offsetMs)}:{}),
     journal:{chunks:record.chunks.length,bytes:blob.size,lastCheckpointAt:record.capture.lastCheckpointAt}};
   sess.recordings.push(sess.media);
   if(!sess.endedAt){Core.event(sess,"recording.recovered",{take:id,committedBytes:blob.size},Date.now());Core.finish(sess,Date.now());}
   await Store.save(sess,blob,{id,owner:captureOwner});
   $("captureStatus").textContent="Recovered incomplete take: "+blob.size+" bytes. Material after the last checkpoint may be missing.";
   log("INTERRUPTED TAKE RECOVERED "+id);await refreshSessions();await selectSession(sess.id,id);
 }finally{stopLease();await Store.releaseCapture(id,captureOwner).catch(()=>{});}
}
let recoveryRefresh=0;
async function refreshCaptureRecovery(){
 if(!state.storageReady)return;
 const refresh=++recoveryRefresh;
 const rows=await Store.listCaptures(),list=$("captureRecoveryList");
 if(refresh!==recoveryRefresh)return;
 const visible=rows.filter(r=>r.id!==state.recordingId||(!state.recorder&&!state.recordingStarting));
 if(!visible.length){list.textContent="No interrupted recordings found.";return;}
 // Polling the lease must not remove a focused or pressed recovery target.
 // The transaction in claimCapture still rechecks ownership at activation.
 const existing=new Map(Array.from(list.children,button=>[button.dataset.captureId,button]));
 if(!existing.size)list.textContent="";
 for(const row of visible){
   const id=row.id;
   let button=existing.get(id);
   if(!button){
     button=document.createElement("button");button.type="button";button.style.cssText="width:100%;min-height:44px;text-align:left;margin:4px 0";
     button.dataset.captureId=id;
     button.onclick=()=>safe(()=>recoverCapture(id));list.appendChild(button);
   }
   existing.delete(id);
   const active=row.leaseUntil>Date.now();
   const text=(active?"Active in another tab / checking connection: ":"Recover incomplete take: ")+(row.title?row.title+" · ":"")+row.startedAt+" · "+row.bytes+" bytes saved";
   if(button.textContent!==text)button.textContent=text;
   button.disabled=active||!row.bytes||!!state.session;
 }
 for(const button of existing.values())button.remove();
}
async function refreshSessions(){
 if(!state.storageReady)return;
 await refreshCaptureRecovery();
 const sessions=await Store.list();el.sessionList.replaceChildren();
 if(!sessions.length){el.sessionList.textContent="No saved sessions yet.";return;}
 for(const session of sessions){
  const takes=session.recordings?.length?session.recordings:[session.media||null];
  for(const [index,take] of takes.entries()){
   const btn=document.createElement("button");
   const title=take?.title||session.packageId+" · Take "+(index+1);
   const started=take?.startedAt||session.startedAt;
   const interrupted=session.sourceTracks?.some(t=>t.parentTakeId===take?.id&&t.audioInterruption);
   btn.textContent=(session.endedAt?"✓ ":"● ")+(take?.incomplete?"INCOMPLETE · ":"")+(take?.syncWindow?.maxClockGapMs>=250?"CHECK SYNC · ":"")+title+" · "+started.slice(0,19).replace("T"," ")+(take?.timecode?" · "+take.timecode:"")+" · "+(take?.bytes||0)+" bytes";
   btn.addEventListener("click",()=>safe(()=>selectSession(session.id,take?.id)));
   if(interrupted)btn.textContent="VOICE INTERRUPTED · "+btn.textContent;
   el.sessionList.appendChild(btn);
  }
  for(const source of session.sourceTracks||[]){
   const btn=document.createElement('button');
   btn.textContent=(source.kind==='sync-reference'?'SYNC: ':'VOICE: ')+(source.title||source.label)+' · '+(source.incomplete?'INCOMPLETE · ':'')+source.bytes+' bytes';
   btn.onclick=()=>safe(()=>selectSession(session.id,source.id));el.sessionList.appendChild(btn);
   if(source.audioInterruption)btn.textContent+=" · VOICE INTERRUPTED ("+source.audioInterruption+")";
  }
 }
}
async function selectSession(id,takeId){
 const selection=++selectionVersion;
 if(archive?.status().viewBusy){$("archiveStatus").textContent="Server transfer paused; local take selected.";$("archivePause").disabled=!archive.status().busy;}
 archive?.cancelView();
 const item=await Store.read(id,takeId);if(!item.session)throw Error("Session not found");
 if(selection!==selectionVersion)return;
 item.takeId=takeId||item.session.media?.id||id;
 const take=item.session.sourceTracks?.find(t=>t.id===item.takeId)||item.session.recordings?.find(t=>t.id===item.takeId)||item.session.media;
 item.take=take?{...take,id:item.takeId}:null;
 selectedServer=null;$("archiveBundle").disabled=true;
 if(state.playbackUrl){URL.revokeObjectURL(state.playbackUrl);state.playbackUrl=null;}
 state.selected=item;
 window.PubCastPostTiming.show($("postTiming"),item,{save:downloadBlob,
   busy:()=>!!(state.recorder||state.recordingStarting||state.selected!==item||selection!==selectionVersion)});
 if(item.blob){state.playbackUrl=URL.createObjectURL(item.blob);el.playback.src=state.playbackUrl;}
 else {el.playback.removeAttribute("src");el.playback.load();}
 el.download.disabled=!item.blob;el.manifest.disabled=false;
 $("archiveSave").disabled=!item.blob||!archive||!!state.recorder||archive.status().busy;
 log("SESSION OPEN "+id+" / "+item.session.events.length+" events "+(item.blob?"MEDIA":"NO MEDIA"));
}
async function refreshServerTakes(){
 if(state.recorder||state.recordingStarting)throw Error("Finish recording before transferring server takes");
 if(!archive)throw Error("Server save component unavailable");
 const takes=await archive.list(),list=$("archiveList");list.replaceChildren();
 if(!takes.length)list.textContent="No server takes for this account.";
 for(const take of takes){
  const button=document.createElement("button");button.type="button";button.style.cssText="width:100%;min-height:44px;text-align:left;margin:4px 0;overflow-wrap:anywhere";
  button.textContent=(take.title||take.take_id)+" · "+take.state+" · "+take.received_bytes+" / "+take.expected_bytes+" bytes"+(Number.isFinite(take.capture_started_at)?" · captured "+new Date(take.capture_started_at*1000).toLocaleString():" · capture time unknown")+(take.timecode?" · "+take.timecode:"")+(take.capture_incomplete?" · INCOMPLETE CAPTURE":"");
  button.disabled=take.state!=="complete";
  button.onclick=()=>safe(async()=>{
   if(state.recorder||state.recordingStarting)throw Error("Finish recording before opening server media");
   selectedServer=take;$("archiveBundle").disabled=true;
   $("postTiming").hidden=true;$("postTiming").replaceChildren();
   selectionVersion++;
   state.selected=null;el.download.disabled=true;el.manifest.disabled=true;$("archiveSave").disabled=true;
   if(state.playbackUrl){URL.revokeObjectURL(state.playbackUrl);state.playbackUrl=null;}
   el.playback.removeAttribute("src");el.playback.load();
   $("archiveStatus").textContent="Loading validated server take…";
   const item=await archive.download(take.id);
   if(selectedServer!==take)return;
   if(item.sha256!==take.sha256||item.blob.size!==take.received_bytes)throw Error("Server media response does not match its saved manifest");
   if(state.playbackUrl)URL.revokeObjectURL(state.playbackUrl);
   state.selected={blob:item.blob,takeId:take.take_id,filename:take.filename};
   el.download.disabled=false;
   state.playbackUrl=URL.createObjectURL(item.blob);el.playback.src=state.playbackUrl;
   $("archiveBundle").disabled=false;$("archiveStatus").textContent="Opened server take: "+item.blob.size+" verified source bytes.";
  });list.appendChild(button);
  if(take.state==="uploading"){
   const end=document.createElement("button");end.type="button";end.textContent="End unfinished upload (keep its bytes)";
   end.onclick=()=>safe(async()=>{await archive.abandon(take.id);await refreshServerTakes();});list.appendChild(end);
  }
 }
}
function downloadBlob(blob,name){
 const url=URL.createObjectURL(blob);const a=document.createElement("a");
 a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(url),15000);
}
function chooseImage(input,key){
 if(state.influenceBusy)throw Error("Wait for the stage restore before changing set images.");
 const file=input.files?.[0];if(!file)return;
 if(file.size>24*1024*1024)throw Error("Asset too large; supply an image smaller than 24 MB");
 if(!file.type.startsWith("image/"))throw Error("Only image assets are supported");
 const url=URL.createObjectURL(file),image=new Image(),packageId=state.pkg.id;
 state.assetLoads=(state.assetLoads||0)+1;
 image.onload=()=>{
  state.assetLoads--;if(state.pkg.id!==packageId){URL.revokeObjectURL(url);return;}
  const prev=state.assetUrls[state.pkg.id+key];if(prev)URL.revokeObjectURL(prev);
  state.assetUrls[state.pkg.id+key]=url;state.assets[key]=image;
  el.assetInfo.textContent=state.pkg.title+" · "+key+" replaced with "+file.name+" ("+image.naturalWidth+"×"+image.naturalHeight+")";
  emit("set.asset",{layer:key,name:file.name,width:image.naturalWidth,height:image.naturalHeight});
  log("ART "+key+" "+file.name);
 };
 image.onerror=()=>{state.assetLoads--;URL.revokeObjectURL(url);error("Could not decode image "+file.name)};
 image.src=url;
}
async function loadActors(strict=false){
 if(!state.pkg){if(strict)throw Error("No studio set loaded for this restore.");return;}
 const bridge=window.PubCastGLB;
 if(!bridge){el.avatarStatus.textContent="3D GLB engine unavailable; stage rendering continues without substitute actors.";
   if(strict)throw Error("The saved stage is on the host, but its avatar renderer is unavailable. Reconnect after it loads.");return;}
 state.avatarBridge=bridge;state.avatarError="";
 const generation=state.avatarGeneration;
 const verify=()=>{
   if(!strict)return;
   if(generation!==state.avatarGeneration)throw Error("The set changed while its avatars were loading.");
   for(const p of state.performers){
     const source=p.avatar_url||"./world/test_avatars/"+(p.avatar==="female"?"WalkingGirl":"MakeHuman_Male")+".glb";
     if(!bridge.has(p.id)||bridge.info(p.id)?.sourceUrl!==new URL(source,location.href).href)
       throw Error("The host restored the stage, but "+p.slot+" could not be loaded. Reconnect stage data to retry.");
   }
 };
 if(state.avatarLoadingGeneration===generation){await state.avatarLoadTask;verify();return;}
 state.avatarLoadingGeneration=generation;
 const previous=state.avatarLoadTask;
 const work=async()=>{
 if(previous)await previous.catch(()=>{});
 if(generation!==state.avatarGeneration)return;
 const failures=[],loaded=[];
 for(const p of state.performers.slice()){
  if(generation!==state.avatarGeneration)break;
  const file=p.avatar==="female"?"WalkingGirl.glb":"MakeHuman_Male.glb";
  const source=p.avatar_url||"./world/test_avatars/"+file;
  if(bridge.has(p.id)&&bridge.info(p.id)?.sourceUrl===new URL(source,location.href).href){loaded.push(p.id);state.loadedActorIds.add(p.id);continue;}
  try{
    const info=await bridge.load(p.id,source,p.slot);
    if(generation!==state.avatarGeneration){bridge.clear(p.id);break;}
    state.loadedActorIds.add(p.id);
    loaded.push(p.id+" ("+info.clips.length+" animations)");
  }catch(e){if(generation===state.avatarGeneration)failures.push(p.id+": "+e.message);}
 }
 if(generation!==state.avatarGeneration)return;
 el.avatarStatus.textContent="3D GLB actors: "+loaded.join(", ")+(failures.length?" | LOAD FAILED: "+failures.join("; "):"");
 if(failures.length)log("3D ASSET FAILURE "+failures.join("; "));
 else log("3D ACTORS loaded "+loaded.length);
 };
 // Stable performer IDs can be reused when the same genre is reloaded.
 // Finish stale loaders before starting replacements, so their cleanup cannot
 // clear the new generation's live actor.
 state.avatarLoadTask=work();
 await state.avatarLoadTask;verify();
}
async function castPete(){
 if(state.session||state.castingPete||state.peteActor)return;
 const actor=el.performer.value, bridge=state.avatarBridge;
 if(webcam.actor()===actor)throw Error("Stop webcam performance before replacing this actor");
 if(!actor)throw Error("Select a performer slot first");
 if(!bridge)throw Error("Avatar renderer unavailable");
 state.castingPete=true;setControls();
 try{
  await state.avatarLoadTask;
  await bridge.load(actor,"/assets/pete_avatar_pubcast_v56.glb","Pete",{requireJaw:true});
  state.loadedActorIds.add(actor);
  state.peteActor=actor;
  state.performers.find(p=>p.id===actor).avatar_url="/assets/pete_avatar_pubcast_v56.glb";
  influencePanel?.refresh();
  $("peteStatus").textContent="Pete is cast. Start production to speak a line.";
 }finally{state.castingPete=false;setControls();}
}
async function speakPete(){
 const actor=state.peteActor, text=$("peteLine").value.trim();
 if(!state.session||!actor||state.peteSpeaking||state.panicActive||state.endingProduction)return;
 if(webcam.actor()===actor)throw Error("Stop webcam performance before giving Pete a generated line");
 if(!text){$("peteStatus").textContent="Enter a line for Pete.";return;}
 state.peteSpeaking=true;setControls();
 $("peteStatus").textContent="Preparing Pete’s line…";
 try{
  const result=await window.PubcastSpeech.speak(text,{character_id:"pete",onPlayback:handle=>{
   state.petePlayback={handle,samples:new Float32Array(handle.analyser.fftSize)};
   $("peteStatus").textContent="Pete is speaking.";
  }});
  $("peteStatus").textContent=result.canceled?"Line stopped.":"Line finished.";
 }catch(error){$("peteStatus").textContent=error.message;}
 finally{
  state.petePlayback=null;state.peteSpeaking=false;
  state.avatarBridge?.setJaw(actor,0);setControls();
 }
}
function updatePeteMouth(){
 const playback=state.petePlayback;
 if(!playback)return;
 const {handle,samples}=playback;
 if(handle.audio.paused||handle.audio.ended){state.avatarBridge.setJaw(state.peteActor,0);return;}
 handle.analyser.getFloatTimeDomainData(samples);
 const rms=Math.sqrt(samples.reduce((sum,sample)=>sum+sample*sample,0)/samples.length);
 state.avatarBridge.setJaw(state.peteActor,(rms-.012)*8);
}
// While a take is being saved the stage is redrawn at most four times a second.
// The encoders have already been told to stop, so no frame is needed for the
// take, but on a computer that draws the 3D stage in software the redraws kept
// the page's thread busy and made saving wait behind them (about 20 seconds for
// a 30 second take with three voices; 0.1 seconds with the redraws eased).
const SAVE_FRAME_MS=250;
function frame(now){
 window.requestAnimationFrame(frame);
 if(document.hidden||now-state.lastTick<(state.finalizingTake?SAVE_FRAME_MS:32))return;
 const clock=state.recorder?.state==="recording"?state.audioContext:null;
 const sample=clock?Math.round(clock.currentTime*clock.sampleRate):null;
 state.sceneSampleFrame=sample;
 const dt=state.lastTick?Math.min(.1,(now-state.lastTick)/1000):0;state.lastTick=now;
 for(const p of state.performers)if(p.moving&&now>=p.motionUntil){p.moving=false;p.vx=0;p.vy=0;}
 const pkg=state.pkg;if(!pkg)return;
 if(state.avatarError){el.avatarStatus.textContent=state.avatarError;state.avatarError="";}
 try{
  updatePeteMouth();
  if(!state.influenceBusy)Influence.advance(state,dt);
  influencePanel?.tick(now);
  state.actorFrameStamp=now;
  Render.renderCamera(pr,pkg,effectiveShot(state.programId),state,world,dt);
  if(state.session&&!state.endingProduction)trackContact();
  if(state.remoteProgram){
    pr.fillStyle="#000";pr.fillRect(0,0,Core.W,Core.H);
    pr.fillStyle="#ff8b8b";pr.font="bold 28px system-ui";pr.textAlign="center";
    pr.fillText("EXTERNAL PROGRAM SOURCE — NO LOCAL VIDEO FEED",Core.W/2,Core.H/2);
  }
  if(state.blackout||state.panicActive){state.transition=null;pr.globalAlpha=1;pr.fillStyle="#000";pr.fillRect(0,0,Core.W,Core.H);}
  if(state.transition){
   const f=1-(now-state.transition.started)/state.transition.duration;
   if(f>0){pr.globalAlpha=Math.min(1,Math.max(0,f));pr.drawImage(lastFrame,0,0);pr.globalAlpha=1;}
   else state.transition=null;
  }
  // Send the clean Program frame before drawing the UI's independent dash.
  if(state.recorder?.state==="recording")
    state.programVideo?.submit(!state.blackout&&!state.panicActive&&!state.remoteProgram,state.sceneSampleFrame);
  const previewState=Object.assign({},state,{blackout:false,lowerThird:false,reuseActorFrame:true});
  webcam.renderStatus();
  const poolIssue=poolSceneIssue();
  if(poolIssue)window.PubCastCameraPool?.renderLocally?.(poolIssue);
  const pooledPreview=!poolIssue&&window.PubCastCameraPool?.previewFor?.("p25d_"+pkg.id+"_"+state.previewId);
  if(pooledPreview)pv.drawImage(pooledPreview,0,0,Core.W,Core.H);
  else Render.renderCamera(pv,pkg,effectiveShot(state.previewId),previewState,world,0);
  if(state.previewBars)drawPreviewBars(pv);
  if(state.remotePreview){
    pv.fillStyle="#000";pv.fillRect(0,0,Core.W,Core.H);
    pv.fillStyle="#ff8b8b";pv.font="bold 28px system-ui";pv.textAlign="center";
    pv.fillText("EXTERNAL PREVIEW SOURCE — NO LOCAL VIDEO FEED",Core.W/2,Core.H/2);
  }
  if(state.clacker?.paint(el.program,!state.blackout&&!state.panicActive&&!state.remoteProgram))
    state.videoStream?.getVideoTracks()[0]?.requestFrame?.();
  state.clacker?.paint(el.preview,!state.remotePreview,false);
  if(state.mediaPublisher&&state.sharedSwitcher?.connected()){
   const assigned=window.PubCastCameraPool?.assignedSources?.()||[];
   // Program is always source-local, including while an old preview assignment
   // is still present in a delayed pool-state response after a CUT.
   if(!state.remoteProgram)state.mediaPublisher.publish(state.programId,el.program).catch(e=>log("PROGRAM PUBLISH ERROR "+e.message));
   if(!state.remotePreview&&state.previewId!==state.programId&&window.PubCastCameraPool?.localPublishingReady?.()!==false&&!assigned.includes("p25d_"+pkg.id+"_"+state.previewId))
     state.mediaPublisher.publish(state.previewId,el.preview).catch(e=>log("PREVIEW PUBLISH ERROR "+e.message));
  }
 }catch(e){state.avatarError=e.message;log("RENDER ERROR "+e.message);}
 if(state.session||state.sceneDataRequested)void stageClient.publish(now).catch(()=>{});
 if(state.session){
  const elapsed=Math.max(0,Date.now()-Date.parse(state.session.startedAt));
  el.timecode.textContent=Core.stageTimecode(elapsed);
 }
 const analyser=(state.checkedMic||state.recordingStarting?.media||state).micAnalyser;
 if(analyser){
  const data=new Uint8Array(analyser.frequencyBinCount);analyser.getByteTimeDomainData(data);
  let power=0;for(const v of data){const n=(v-128)/128;power+=n*n;}
  const rms=Math.sqrt(power/data.length);
  el.micMeter.value=Math.min(1,rms*4);
 }
}
async function inspectProduction(record=false){
 const rooms=$("productionRoom"),button=$("inspectProduction"),out=$("productionSnapshot");
 const marker=$("markProduction");
 marker.disabled=true;
 const read=async (path,method="GET")=>{
   const response=await fetch("/api/bubble-stack"+path,{method,cache:"no-store",signal:AbortSignal.timeout(6000)});
   const data=await response.json();
   if(!response.ok)throw Error(data.detail||"Production snapshot unavailable");
   return data;
 };
 button.disabled=rooms.disabled=true;
 out.textContent="Reading current host state…";
 try{
   const selected=rooms.value,ids=Object.keys((await read("")).rooms);
   rooms.replaceChildren(...ids.map(id=>new Option(id,id)));
   if(!ids.length){out.textContent="No Bubble Stack rooms configured.";return;}
   if(ids.includes(selected))rooms.value=selected;
   if(record&&selected!==rooms.value)throw Error("Selected room changed. Review before recording.");
   const path="/"+encodeURIComponent(rooms.value)+"/production";
   const result=record?await read(path+"-marker","POST"):await read(path);
   const {room,studio,program,preview,audio,jeremy}=record?result.snapshot:result;
   const levels=Object.entries(audio.rms_dbfs).filter(([,v])=>Number.isFinite(v))
      .map(([key,v])=>key+" "+v.toFixed(1)+" dBFS").join(", ");
   out.textContent=[
     ...(record?["Recorded in "+result.takes+" take(s)."]:[]),
     "Room "+room.id+" · "+room.state+" · "+(room.actors.join(", ")||"no actors observed"),
     "Host stage "+(studio.package||"unavailable")+" · "+(studio.performers.join(", ")||"no performers"),
     "Update "+studio.sequence+" · "+(studio.age_seconds==null?"no frame":studio.age_seconds+" s old at refresh"),
     "Program "+(program||"unset")+" · Preview "+(preview||"unset"),
     jeremy||"Jeremy context unavailable",
     "Mix "+audio.mix_sequence+" · "+(levels||"no fresh measured levels")
   ].join("\n");
 }catch(error){out.textContent=error.message;}
 finally{button.disabled=rooms.disabled=false;marker.disabled=!rooms.value;}
}

function initializeControls(){
 $("inspectProduction").onclick=()=>inspectProduction();
 $("productionRoom").onchange=()=>inspectProduction();
 $("markProduction").onclick=()=>inspectProduction(true);
 const selectedCamera=role=>role==="program"?state.programId:state.previewId;
 const framingReason=role=>{
   if(!state.pkg)return "Load a studio set first";
   if(state.startingProduction||state.endingProduction)return "Production transition in progress";
   if(state.panicActive)return "PANIC active";
   if(role==="program"&&state.remoteProgram||role==="preview"&&state.remotePreview)return "Selected source is external";
   if(role==="preview"&&!state.remoteProgram&&state.previewId===state.programId)return "Preview is also on air; select Program to adjust it deliberately";
   if(window.PubCastCameraPool?.isActive?.())return "Close the camera pool before adjusting local framing";
   return "";
 };
 framingControls=window.PubCastCameraFraming.mount({panel:$("cameraFraming"),
   current:role=>state.pkg&&selectedCamera(role)?effectiveShot(selectedCamera(role)):null,
   allowed:framingReason,
   change:(role,action)=>{
     const id=selectedCamera(role),shot=window.PubCastCameraFraming.adjust(effectiveShot(id),action);
     framingOverrides.set(id,shot);emit("camera.framing",{id,role,center:shot.center,zoom:shot.zoom});log("FRAME "+id+" "+shot.zoom.toFixed(2)+"x");
   },
   reset:role=>{
     const id=selectedCamera(role);framingOverrides.delete(id);const shot=effectiveShot(id);
     emit("camera.framing",{id,role,center:shot.center,zoom:shot.zoom,reset:true});log("FRAME RESET "+id);
   }
 });
 $("archiveSave").onclick=()=>safe(async()=>{
  if(state.recorder||state.recordingStarting)throw Error("Finish recording before transferring a saved take");
  const selected=state.selected;if(!selected?.blob||!selected.take)throw Error("Select a saved local take first");
  try{
   await archive.save({...selected,sourceId:selected.blob.type.startsWith('audio/')?
     'p25d_voice_'+selected.take.sourceId.replace(/[^A-Za-z0-9_]/g,'_'):
     selected.take.sourceId||"p25d_"+selected.session.packageId+"_"+Core.PACKAGES[selected.session.packageId].cameras[0].id});
   await refreshServerTakes();
  }finally{$("archivePause").disabled=true;$("archiveSave").disabled=!state.selected?.blob||!!selectedServer||!!state.recorder;}
 });
 $("archivePause").onclick=()=>archive.cancel();
 $("archiveRefresh").onclick=()=>safe(refreshServerTakes);
 $("archiveBundle").onclick=()=>safe(async()=>{
  if(!selectedServer)return;
  const take=selectedServer;
  const blob=await archive.bundle(take.id);
  downloadBlob(blob,(take.filename||take.take_id)+"-source.zip");
 });
 window.addEventListener("pagehide",()=>{archive?.close();void webcam.stop();});
 for(const [id,pkg] of Object.entries(Core.PACKAGES)){
  const option=document.createElement("option");option.value=id;option.textContent=pkg.title;el.genre.appendChild(option);
 }
 el.genre.addEventListener("change",()=>safe(()=>loadGenre(el.genre.value)));
 el.start.addEventListener("click",()=>safe(startProduction));
 el.stop.addEventListener("click",()=>safe(stopProduction));
 el.record.addEventListener("click",()=>safe(startRecording));
 el.recordStop.addEventListener("click",()=>safe(stopRecording));
 $("cut").addEventListener("click",()=>safe(()=>cut(false)));
 $("fade").addEventListener("click",()=>safe(()=>cut(true)));
 $("moveLeft").addEventListener("click",()=>safe(()=>move(-.07)));
 $("moveRight").addEventListener("click",()=>safe(()=>move(.07)));
 $("gesture").addEventListener("click",()=>safe(animate));
 $("reset").addEventListener("click",()=>safe(reset));
 $("lower").addEventListener("click",()=>safe(async()=>{const btn=$("lower");if(btn.disabled)return;btn.disabled=true;try{const text=state.lowerThird?"":$("lowerThirdText").value.trim()||state.lowerText;await setLowerThird(text);}finally{btn.disabled=false;}}));
 $("castPete").addEventListener("click",()=>safe(castPete));
 $("speakPete").addEventListener("click",()=>safe(speakPete));
 $("stopPete").addEventListener("click",()=>window.PubcastSpeech?.stop());
 $("black").addEventListener("click",()=>safe(async()=>{
   const enabled=!state.blackout;
   if(state.sharedSwitcher?.connected()){
     const response=await fetch("/api/production/video-cue",{
       method:"POST",headers:{"Content-Type":"application/json"},
       body:JSON.stringify({cue:"blackout",enabled})
     });
     if(!response.ok)throw Error("Shared blackout command HTTP "+response.status);
     const result=await response.json();
     if(!result?.ok)throw Error("Shared blackout was not confirmed");
     state.lastBlackoutSeq=Number(result.blackout_seq)||state.lastBlackoutSeq;
   }
   state.blackout=enabled;if(!enabled)state.panicActive=false;
   if(enabled)state.programVideo?.submit(false);
   setControls();cue("blackout",{enabled,shared:!!state.sharedSwitcher?.connected()});
 }));
 $("scoreLeft").addEventListener("click",()=>safe(()=>{state.scores[0]++;cue("score",{contestant:0,value:state.scores[0]})}));
 $("scoreRight").addEventListener("click",()=>safe(()=>{state.scores[1]++;cue("score",{contestant:1,value:state.scores[1]})}));
 $("voxelPlacement").addEventListener("submit",event=>{event.preventDefault();safe(saveVoxelPlacement);});
 $("voxelProp").addEventListener("change",()=>{$("voxelGrip").value="";updateVoxelAttachment();});
 $("voxelGrip").addEventListener("change",()=>{$("voxelAttach").checked=!!$("voxelGrip").value;});
 $("voxelCenter").addEventListener("click",()=>safe(centerVoxelZone));
 $("refreshVoxelProps").addEventListener("click",refreshVoxelPlacement);
 $("voxelFitDialog").addEventListener("close",()=>{
   fitChannel?.close();
   fitChannel=null;
   $("voxelFitFrame").removeAttribute("src");
 });
 $("voxelFitLink").addEventListener("click",event=>{
   const performer=el.performer.value;
   if(!performer){
     event.preventDefault();
     error("Select a Studio performer before fitting a prop.");
     return;
   }
   const query=new URLSearchParams({fit_performer:performer});
   const token=openFitChannel(performer);
   if(token)query.set("fit_channel",token);
   $("voxelFitFrame").src="/pubworld-stage?"+query.toString()+"#visual-patch";
   $("voxelFitDialog").showModal();
 });
 $("backFile").addEventListener("change",e=>safe(()=>chooseImage(e.target,"back")));
 $("frontFile").addEventListener("change",e=>safe(()=>chooseImage(e.target,"front")));
 $("midFile").addEventListener("change",e=>safe(()=>chooseImage(e.target,"mid")));
 $("clearAssets").addEventListener("click",()=>safe(()=>{
  for(const key of ["back","mid","front"]){const k=state.pkg.id+key;if(state.assetUrls[k]){URL.revokeObjectURL(state.assetUrls[k]);delete state.assetUrls[k];}delete state.assets[key];}
  el.assetInfo.textContent="Procedural fallback layers restored";emit("set.asset.reset",{});log("Placeholder scenery restored");
 }));
 $("checkMic").addEventListener("click",()=>safe(checkMic));
 el.mic.addEventListener("change",()=>{if(!el.mic.checked)releaseMicCheck();setControls();});
 window.addEventListener("pubcast:room",event=>{if(event.detail.room==="dressing")releaseMicCheck();});
 el.micLevel.addEventListener("input",()=>{state.microphoneLevel=Number(el.micLevel.value)/100;const h=localInput().micHandle;if(h)window.PubcastProgramAudio.configureInput(h.id,{volume:state.microphoneLevel});});
 el.micMute.addEventListener("click",()=>{state.microphoneMuted=!state.microphoneMuted;const h=localInput().micHandle;if(h)window.PubcastProgramAudio.configureInput(h.id,{muted:state.microphoneMuted});setControls();emit("audio.mic_mute",{muted:state.microphoneMuted})});
 el.download.addEventListener("click",()=>safe(()=>{
   const selected=state.selected;
   if(selected?.blob)downloadBlob(selected.blob,(selected.filename||Core.takeFilename(selected.take,selected.takeId))+"."+(/mp4/.test(selected.blob.type)?"mp4":"webm"));
 }));
 $("recoveryDownload").addEventListener("click",()=>safe(()=>{
   if(state.recovery)downloadBlob(state.recovery.blob,Core.takeFilename(state.recovery.take,state.recovery.take.id)+"."+(/mp4/.test(state.recovery.blob.type)?"mp4":"webm"));
 }));
 $("recoverySave").addEventListener("click",()=>safe(async()=>{
   const recovery=state.recovery;if(!recovery)return;
   await Store.save(recovery.session,recovery.blob,recovery.capture);state.recovery=null;
   el.alert.textContent="";status("ON AIR");setControls();await refreshSessions();log("RECOVERY SAVED "+recovery.take.id);
 }));
 el.manifest.addEventListener("click",()=>safe(()=>{if(state.selected?.session)downloadBlob(new Blob([JSON.stringify(state.selected.session,null,2)],{type:"application/json"}),Core.takeFilename(state.selected.take,state.selected.takeId)+".json")}));
 window.addEventListener("pagehide",()=>{
   releaseMicCheck();
   state.mediaPublisher?.stop().catch(()=>{});
   state.sharedSwitcher?.detach();
   state.avatarGeneration++;
   for(const id of state.loadedActorIds)state.avatarBridge?.clear?.(id);
   state.loadedActorIds.clear();
   if(state.recordingStarting){state.recordingStarting.cancelled=true;cleanupMedia(state.recordingStarting.media);}
   // Do not rely on unload callbacks: only committed checkpoints survive a crash.
   if(state.recorder&&state.recorder.state==="recording"){try{state.recorder.requestData()}catch(_){}}
 });
 window.addEventListener("beforeunload",e=>{if(state.recorder||state.recordingStarting||state.recovery){e.preventDefault();e.returnValue="";}});
 document.addEventListener("pubcast-glb-ready",()=>loadActors());
}
async function init(){
 initializeControls();
 influencePanel=window.PubCastInfluencePanel.mount({stage:()=>state,client:stageClient,currentActor:()=>el.performer.value,cue,reconnect:reconnectPerformance});
 window.addEventListener("pubcast:slate-change",event=>showStageSlate(event.detail));
 window.PubCastSlate?.read().then(data=>{if(data)showStageSlate(data.slate);}).catch(()=>{});
 window.PubcastProgramAudio?.onInput((type,input)=>{emit('audio.input.'+type,{id:input.id,label:input.label,
   ...(type==='timing'?{journal:state.recorder?state.recordingId:null,
     feedTiming:window.PubCastFeedClock.describe(window.PubcastProgramAudio,input)}:{}),
   ...(type==='playout'?{gap:input.playoutGap}:{}),
   volume:input.volume,muted:input.muted,solo:input.solo,eq:input.eq,connectedAt:input.connectedAt});setControls();});
 try{const db=await Store.open();db.close();state.storageReady=true;}catch(e){error("Persistent recording storage unavailable: "+e.message);}
 loadGenre(Core.PACKAGES[state.slate?.packageId]?state.slate.packageId:"news");setControls();await refreshSessions();
 void stageClient.connect(false).catch(()=>{});
 window.requestAnimationFrame(frame);
 const cuePoll=setInterval(()=>syncServerVideoCues().catch(e=>log("CUE ERROR "+e.message)),500);
 const recoveryPoll=setInterval(()=>refreshCaptureRecovery().catch(()=>{}),3000);
 window.addEventListener("pagehide",()=>{clearInterval(cuePoll);clearInterval(recoveryPoll);state.clacker?.close();stageClient.close();});
 window.PubCast25DStudio={state:()=>({package:state.pkg?.id,program:state.programId,preview:state.previewId,recording:!!state.recorder,recordingStarting:!!state.recordingStarting,journal:state.captureWriter?.status()||null,session:state.session?.id||null,storage:state.storageReady}),
 loadGenre,choosePreview,cut,startProduction,stopProduction,startRecording,stopRecording,recoverCapture,
 performanceSnapshot,performanceState:()=>stageClient.state(),
 poolSnapshot};
 document.documentElement.dataset.production25d="ready";
 window.dispatchEvent(new Event("production25d-ready"));
}
init().catch(e=>error("Studio initialization failed: "+e.message));
})();
