/* Avatar Foundry: both preview and final library entry are server-forged GLB assets. */
import * as THREE from "three";
import { applyAlphaEnergyLook, createRearRingDriver, createLivingEnergyDriver } from "./alpha_energy_materials.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
const $=id=>document.getElementById(id);
const fields={name:"alphaName",color:"alphaColor",halo:"alphaHalo",pattern:"alphaPattern",eyes:"alphaEyes",mouth:"alphaMouth",accessory:"alphaAccessory",mood:"alphaMood",energy:"alphaEnergy",float_speed:"alphaFloat",travel:"alphaTravel",diameter:"alphaDiameter",hover:"alphaHover"};
const numeric=new Set(["energy","float_speed","travel","diameter","hover"]);
const settings=()=>{const d=Object.fromEntries(Object.entries(fields).map(([key,id])=>[key,numeric.has(key)?Number($(id).value):$(id).value]));if($("alphaAutoRing").checked)delete d.halo;return d;};
let renderer=null,scene=null,camera=null,holder=null,model=null,mixer=null,clips=[],action=null,gestureAction=null,ringDriver=null,livingDriver=null,serial=0,saved=null,timer=0,controller=null,last=performance.now(),busy=false;
const status=(message)=>{$("alphaSaveStatus").textContent=message;};
const renderStatus=(message)=>{$("alphaRenderState").textContent=message;};
function setup(){
  try{
    renderer=new THREE.WebGLRenderer({canvas:$("alphaCanvas"),antialias:true,alpha:false});
    renderer.setClearColor(0x050604,1);
    renderer.outputColorSpace=THREE.SRGBColorSpace;
    renderer.setPixelRatio(Math.min(2,window.devicePixelRatio||1));
    scene=new THREE.Scene();camera=new THREE.PerspectiveCamera(32,1,.01,20);camera.position.set(0,0,2.5);camera.lookAt(0,0,0);
    holder=new THREE.Group();scene.add(holder);
    const resize=()=>{const canvas=$("alphaCanvas"),w=Math.max(1,canvas.clientWidth),h=Math.max(1,canvas.clientHeight);renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();};
    new ResizeObserver(resize).observe($("alphaCanvas"));resize();
    requestAnimationFrame(tick);
  }catch(e){renderer=null;renderStatus("WebGL unavailable. The Foundry can still create and save a real GLB.");}
}
function dispose(root){
  if(!root)return;
  const mats=new Set(),tex=new Set();
  root.traverse(o=>{o.geometry?.dispose();for(const m of Array.isArray(o.material)?o.material:[o.material])if(m)mats.add(m);});
  for(const m of mats){for(const value of Object.values(m))if(value?.isTexture)tex.add(value);m.dispose();}
  for(const t of tex)t.dispose();
}
function tick(now){
  requestAnimationFrame(tick);
  if(!renderer)return;
  const dt=Math.min(.1,Math.max(0,(now-last)/1000));last=now;
  holder.rotation.y=Number($("alphaTurn").value)*Math.PI/180;
  if(mixer&&$("alphaAnimate").checked){mixer.update(dt);const moving=action?.getClip().name==="Walk"?1:0;livingDriver?.step(dt,now,moving);ringDriver?.step(dt,$("alphaMood").value,undefined,moving);}
  camera.position.z=gestureAction?3.85:2.5;
  ringDriver?.orient(camera);
  renderer.render(scene,camera);
}
function play(name,once=false){
  if(!mixer)return false;
  const clip=clips.find(c=>c.name.toLowerCase()===name.toLowerCase());if(!clip)return false;
  if(action)action.stop();
  action=mixer.clipAction(clip).reset().setEffectiveWeight(1);
  action.setLoop(once?THREE.LoopOnce:THREE.LoopRepeat,once?1:Infinity);action.clampWhenFinished=once;action.play();
  return true;
}
async function mount(bytes,requestSerial){
  if(!renderer)return false;
  const gltf=await new GLTFLoader().parseAsync(bytes,location.origin+"/");
  if(requestSerial!==serial){dispose(gltf.scene);return false;}
  const newModel=gltf.scene;
  applyAlphaEnergyLook(newModel,gltf.parser?.json?.asset?.extras?.pubcast);
  ringDriver=createRearRingDriver(newModel,gltf.parser?.json?.asset?.extras?.pubcast);
  livingDriver=createLivingEnergyDriver(newModel,gltf.parser?.json?.asset?.extras?.pubcast);
  const box=new THREE.Box3().setFromObject(newModel),size=box.getSize(new THREE.Vector3()),ctr=box.getCenter(new THREE.Vector3());
  if(!(size.y>0)){dispose(newModel);throw Error("Generated GLB has no measurable geometry");}
  if(mixer)mixer.stopAllAction();
  if(model){holder.remove(model);dispose(model);}
  model=new THREE.Group();const scaled=new THREE.Group();scaled.add(newModel);ctr.z=0;newModel.position.sub(ctr);scaled.scale.setScalar(1/Math.max(size.x,size.y,size.z));model.add(scaled);holder.add(model);
  clips=gltf.animations;mixer=clips.length?new THREE.AnimationMixer(newModel):null;action=null;
  gestureAction=null;
  if(mixer){mixer.addEventListener("finished",e=>{if(e.action===gestureAction){gestureAction.stop();gestureAction=null;}else if(e.action===action)play($("alphaMovement").value);});play($("alphaMovement").value);}
  renderStatus("Actual GLB · "+clips.length+" animation clips · drag the Turn slider to inspect all sides");
  return true;
}
async function request(url,body,signal){
  const r=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body),signal});
  if(!r.ok){let msg="HTTP "+r.status;try{const j=await r.json();msg=j.detail||msg;}catch(e){}throw Error(typeof msg==="string"?msg:JSON.stringify(msg));}
  return r;
}
function setBusy(on){busy=on;$("alphaForge").disabled=on;$("alphaRegenerate").disabled=on;}
async function regenerate(){
  if(busy)return;
  controller?.abort();controller=new AbortController();const n=++serial;
  renderStatus(renderer?"Forging actual preview GLB…":"Generating actual model without WebGL preview…");
  try{
    const r=await request("/api/avatars/foundry/alpha/preview",settings(),controller.signal);
    const bytes=await r.arrayBuffer();if(n!==serial)return;
    await mount(bytes,n);
    if(!renderer)renderStatus("GLB generated. WebGL unavailable for visual preview.");
  }catch(e){if(e.name!=="AbortError"&&n===serial)renderStatus("Preview failed: "+e.message);}
}
async function forge(){
  if(busy)return;clearTimeout(timer);controller?.abort();const n=++serial;setBusy(true);
  status("Forging and registering the real GLB…");$("alphaSavedActions").hidden=true;saved=null;
  const look=settings();
  try{
    const r=await request("/api/avatars/foundry/alpha",look);
    const data=await r.json();if(!data.ok||!data.avatar?.id||!data.avatar?.url)throw Error("Avatar library did not return a model");
    saved=data.avatar;
    $("alphaDownload").href=saved.url;$("alphaDownload").download=saved.id+".glb";
    $("alphaWear").href="/walk?live=dressing&pads=0&avatar_id="+encodeURIComponent(saved.id);
    $("alphaSavedActions").hidden=false;
    status("Saved to your avatar library: "+saved.name+" · "+Math.round(saved.bytes/1024)+" KB");
    if(renderer){try{const modelResponse=await fetch(saved.url);if(!modelResponse.ok)throw Error("HTTP "+modelResponse.status);await mount(await modelResponse.arrayBuffer(),n);}catch(e){renderStatus("Model saved; preview could not load: "+e.message);}}
    else renderStatus("Actual GLB saved. WebGL unavailable for visual preview.");
  }catch(e){status("Forge failed: "+e.message);}
  finally{setBusy(false);}
}
function change(){
  if(busy)return;
  clearTimeout(timer);controller?.abort();++serial;
  if(saved){saved=null;$("alphaSavedActions").hidden=true;status("Settings changed. Forge to save this new look.");}
  timer=setTimeout(regenerate,450);
}
for(const id of Object.values(fields))$(id).addEventListener("input",change);
$("alphaAutoRing").addEventListener("change",()=>{$("alphaHalo").disabled=$("alphaAutoRing").checked;change();});
$("alphaHalo").disabled=$("alphaAutoRing").checked;
$("alphaRegenerate").addEventListener("click",()=>{clearTimeout(timer);regenerate();});
$("alphaForge").addEventListener("click",forge);
$("alphaMovement").addEventListener("change",()=>play($("alphaMovement").value));
$("alphaExpressionPlay").addEventListener("click",()=>{if(!play($("alphaMood").value,true))renderStatus("Generate a GLB first.");});
$("alphaGesturePlay").addEventListener("click",()=>{
  const clip=clips.find(c=>c.name===$("alphaGesture").value);
  if(!mixer||!clip){renderStatus("This model has no requested gesture.");return;}
  if(gestureAction)gestureAction.stop();
  gestureAction=mixer.clipAction(clip).reset().setEffectiveWeight(1);
  gestureAction.setLoop(THREE.LoopOnce,1);gestureAction.clampWhenFinished=true;gestureAction.play();
});
window.__alphaFoundry={settings,regenerate,forge,play,get saved(){return saved},get model(){return model},get clips(){return clips}};
setup();setBusy(false);regenerate();
