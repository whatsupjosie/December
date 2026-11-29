/* PubCast world walk: GLB avatars.
 *
 * Loads any rigged GLB, stands it on the floor point the walker gives it, scales it to exactly the pixel
 * height the picture's size rule says that character should be there, turns it to face where it is walking
 * and plays its Walk / Idle clips (or sways a little if the file has none).
 *
 * The model is drawn with an orthographic camera into one shared offscreen WebGL canvas and copied onto the
 * picture's 2D canvas with drawImage, so the cut-outs that go in front of avatars keep working unchanged.
 * Nothing here knows about rooms: the page hands in (character, feet x, feet y, height in picture pixels).
 */
import * as THREE from "three";
import { applyAlphaEnergyLook, createRearRingDriver, createLivingEnergyDriver } from "./alpha_energy_materials.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { clone as cloneSkinned } from "three/addons/utils/SkeletonUtils.js";

const PITCH_DEG = 8;                 // the pictures look slightly down on the floor
const PITCH = PITCH_DEG * Math.PI / 180;
const HALF = 0.53;                   // the frame is the avatar's height plus a 6% margin, centred on its middle
const FEET_ABOVE_BOTTOM = HALF - 0.5 * Math.cos(PITCH);   // the feet sit this far (in avatar heights) above the frame's bottom edge
const ASPECT = 0.8;                  // width / height of the frame each avatar is drawn in (arms out fit)
const TURN_RATE = 9;                 // how fast an avatar turns, per second
const BLEND_RATE = 7;                // how fast walk/idle weights cross-fade, per second
const MAX_PX = 1100;                 // never render bigger than this, whatever the picture says

let gl = null;                       // {renderer, scene, camera, key, fill} built on first use
const avatars = new Map();           // character id -> instance
const state = { hologram: false, lastError: "" };

function ensureGL() {
  if (gl) return gl;
  const canvas = document.createElement("canvas");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: false });
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  const hemi = new THREE.HemisphereLight(0xfff2e0, 0x5a4a40, 1.6); scene.add(hemi);
  const key = new THREE.DirectionalLight(0xffe2b8, 2.2); key.position.set(1.5, 3, 4); scene.add(key);
  const camera = new THREE.OrthographicCamera(-HALF * ASPECT, HALF * ASPECT, HALF, -HALF, 0.01, 50);   // centred on the avatar's middle
  const p = PITCH * 1, dist = 6;
  camera.position.set(0, 0.5 + dist * Math.sin(p), dist * Math.cos(p));
  camera.lookAt(0, 0.5, 0);
  gl = { renderer, scene, camera };
  return gl;
}

/* A cyan glow outline over a dark-blue body: bright where the surface turns away from the viewer. */
function hologramMaterial() {
  return new THREE.ShaderMaterial({
    transparent: true, premultipliedAlpha: true,
    vertexShader: `
      varying vec3 vN; varying vec3 vV;
      #include <common>
      #include <skinning_pars_vertex>
      void main() {
        #include <beginnormal_vertex>
        #include <skinbase_vertex>
        #include <skinnormal_vertex>
        #include <defaultnormal_vertex>
        #include <begin_vertex>
        #include <skinning_vertex>
        vec4 mv = modelViewMatrix * vec4(transformed, 1.0);
        vN = normalize(transformedNormal);
        vV = normalize(-mv.xyz);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `
      varying vec3 vN; varying vec3 vV;
      void main() {
        float f = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), 2.0);
        vec3 body = vec3(0.02, 0.28, 0.42);
        vec3 rim = vec3(0.35, 0.98, 1.0);
        float a = clamp(0.42 + 0.58 * f, 0.0, 1.0);
        vec3 col = mix(body, rim, f) * (0.85 + 0.6 * f);
        gl_FragColor = vec4(col * a, a);
      }`,
  });
}

function findClip(clips, re) { return clips.find(c => re.test(c.name)) || null; }
/* MakeHuman's bundled test bodies have a Wave clip but no Walk/Idle. Apply a lightweight
   alternating biped gait to their Mixamo-standard bones instead of freezing or playing Wave
   while the avatar moves. Other rigs keep the established bob/sway fallback. */
function makeBipedGait(root) {
  const names = ["LeftUpLeg", "RightUpLeg", "LeftArm", "RightArm"];
  // GLTFLoader sanitizes ':' out of node names for animation bindings.
  const bones = names.map(n => root.getObjectByName("mixamorig:" + n) || root.getObjectByName("mixamorig" + n));
  if (!bones[0] || !bones[1]) return null;
  return bones.map(b => b ? { bone: b, x: b.rotation.x } : null);
}

function normalise(root,alpha=false) {
  root.updateMatrixWorld(true);
  root.traverse(o => { if (o.isSkinnedMesh) o.skeleton.update(); });
  const box = new THREE.Box3().setFromObject(root, true);
  const size = box.getSize(new THREE.Vector3()), ctr = box.getCenter(new THREE.Vector3());
  if (!(size.y > 1e-6)) throw new Error("the model has no height");
  const wrap = new THREE.Group();
  root.position.set(-ctr.x, -box.min.y, alpha?0:-ctr.z);                      // feet centre at the origin
  const scaled = new THREE.Group(); scaled.add(root); scaled.scale.setScalar(1 / size.y);   // height becomes exactly 1
  wrap.add(scaled);
  return { wrap, nativeHeight: size.y, nativeWidth: size.x };
}

async function load(character, url, label, options = {}) {
  ensureGL();
  let gltf;
  try {
    if (options.signal) {
      const absolute = new URL(url, location.href);
      const response = await fetch(absolute, {signal: options.signal});
      if (!response.ok) throw new Error("GLB download HTTP " + response.status);
      if(options.signal.aborted)throw new DOMException("Avatar load cancelled","AbortError");
      const bytes=await response.arrayBuffer();
      if(options.signal.aborted)throw new DOMException("Avatar load cancelled","AbortError");
      gltf = await new GLTFLoader().parseAsync(bytes, new URL(".", absolute).href);
    } else gltf = await new GLTFLoader().loadAsync(url);
  }
  catch (e) { if(e?.name==="AbortError")throw e;throw new Error("that is not a GLB/glTF avatar I can read (" + String((e && e.message) || e).slice(0, 90) + ")"); }
  const root = cloneSkinned(gltf.scene);
  let meshCount = 0, skinned = 0;
  root.traverse(o => { if (o.isMesh) { meshCount++; if (o.isSkinnedMesh) skinned++; o.frustumCulled = false; } });
  if (!meshCount) throw new Error("that file has no mesh in it");
  // how heavy the avatar is: triangles drawn per frame and bones that move (what the host's roster shows as its complexity)
  let tris = 0; const boneSet = new Set();
  root.traverse(o => {
    if (o.isMesh && o.geometry) { const g = o.geometry; tris += g.index ? g.index.count / 3 : (g.attributes.position ? g.attributes.position.count / 3 : 0); }
    if (o.isSkinnedMesh && o.skeleton) for (const b of o.skeleton.bones) boneSet.add(b);
  });
  tris = Math.round(tris);
  const norm = normalise(root,gltf.parser?.json?.asset?.extras?.pubcast?.kind==="alpha-orb");
  // Foundry-authored portable mesh metadata; ordinary avatars keep their established sizing.
  const meta = gltf.parser?.json?.asset?.extras?.pubcast;
  applyAlphaEnergyLook(root,meta);
  const look = meta?.kind === "alpha-orb" && meta?.version === 1 ? meta.recipe : null;
  const alpha = look && Number.isFinite(look.diameter) && look.diameter >= 12 && look.diameter <= 36 &&
    Number.isFinite(look.hover) && look.hover >= 20 && look.hover <= 60 ?
    {diameter:look.diameter,hover:look.hover,travel:Number.isFinite(look.travel)?Math.max(.3,Math.min(2,look.travel)):1} : null;
  const mixer = gltf.animations.length ? new THREE.AnimationMixer(norm.wrap) : null;
  const walk = findClip(gltf.animations, /walk/i), idle = findClip(gltf.animations, /idle|stand|breath/i);
  const gait = !walk && !idle ? makeBipedGait(root) : null;
  const actions = {};
  if (mixer) {
    if (walk) { actions.walk = mixer.clipAction(walk); actions.walk.play(); actions.walk.setEffectiveWeight(0); }
    if (idle) { actions.idle = mixer.clipAction(idle); actions.idle.play(); actions.idle.setEffectiveWeight(1); }
  }
  const normalMaterials = new Map(), holo = hologramMaterial();
  root.traverse(o => { if (o.isMesh) normalMaterials.set(o, o.material); });
  const mouth = [];
  root.traverse(mesh => {
    const index = mesh.morphTargetDictionary?.vis_open_ah;
    if (Number.isInteger(index) && mesh.morphTargetInfluences) mouth.push({mesh, index, rest: mesh.morphTargetInfluences[index]});
  });
  const energyMaterials=new Map();
  if(alpha)for(const material of normalMaterials.values())for(const m of [].concat(material)){
    if(m?.color && /^(Flowing energy|Energy halo|Threads)$/.test(m.name))energyMaterials.set(m,m.color.clone());
  }
  const inst = { alpha, ringDriver:createRearRingDriver(root,meta), livingDriver:createLivingEnergyDriver(root,meta), ringMood:look?.mood || "smile", energyMaterials, actorCue:null, actorBlend:0, actorClock:0,
                 actorPhysical:{brightness:1,tremble:0,bracing:0,orienting:0}, mouth, jaw: null, character, sourceUrl: new URL(url, location.href).href, label: label || character, group: norm.wrap, mixer, actions, gait, yaw: 0, wWalk: 0, phase: 0,
                 clipAssets: gltf.animations, activeGesture: null, clips: gltf.animations.map(a => a.name), nativeHeight: norm.nativeHeight, meshCount, skinned, normalMaterials, holo,
                 tris, bones: boneSet.size };
  if(options.signal?.aborted){dispose(inst);throw new DOMException("Avatar load cancelled","AbortError");}
  if (options.requireJaw && !mouth.length) {
    dispose(inst);
    throw new Error("The avatar has no speech mouth rig");
  }
  const old = avatars.get(character); if (old) dispose(old);
  avatars.set(character, inst);
  return { clips: inst.clips, nativeHeight: inst.nativeHeight, meshes: meshCount, skinned, hasWalk: !!walk, hasIdle: !!idle, tris, bones: inst.bones };
}

function dispose(inst) {
  if (inst.frameCopy) { inst.frameCopy.width = 0; inst.frameCopy.height = 0; inst.frameCopy = null; }
  const geometries = new Set(), materials = new Set(), textures = new Set();
  inst.group.traverse(o => {
    if (o.geometry) geometries.add(o.geometry);
    for (const material of inst.normalMaterials.get(o) ? [].concat(inst.normalMaterials.get(o)) : []) {
      materials.add(material);
      for (const value of Object.values(material)) if (value?.isTexture) textures.add(value);
    }
  });
  for (const texture of textures) texture.dispose();
  for (const material of materials) material.dispose();
  for (const geometry of geometries) geometry.dispose();
  if (inst.holo) inst.holo.dispose();
  if (inst.mixer) { inst.mixer.stopAllAction(); inst.mixer.uncacheRoot(inst.group); }
}
function clear(character) { const i = avatars.get(character); if (i) { dispose(i); avatars.delete(character); } }
function has(character) { return avatars.has(character); }
function angleLerp(a, b, k) { let d = ((b - a + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI; return a + d * Math.min(1, k); }

/* Draw `character` standing at feet (cx, fy), `H` picture pixels tall, onto the 2D context ctx (already in picture space).
   motion = {vx, vy, moving, dt, pxScale}: the walk direction in picture space, whether it is walking, seconds since the
   last frame, and screen pixels per picture pixel (so the offscreen render is sharp but never wasteful). */
function draw(ctx, character, cx, fy, H, motion) {
  const inst = avatars.get(character); if (!inst || !(H > 1) || !Number.isFinite(H) || !Number.isFinite(cx) || !Number.isFinite(fy)) return false;
  const { renderer, scene, camera } = ensureGL();
  const raw = motion || {};
  const fin = (v, d) => (Number.isFinite(v) ? v : d);
  // one bad number (NaN from a zero-length step, say) must never reach the turn or the animation, or the avatar is lost for good
  const m = { vx: fin(raw.vx, 0), vy: fin(raw.vy, 0), moving: !!raw.moving, pxScale: fin(raw.pxScale, 1) };
  const dt = Math.min(0.1, Math.max(0, fin(raw.dt, 0)));
  const hr = Math.max(48, Math.min(MAX_PX, Math.round(H * (m.pxScale || 1) * (window.devicePixelRatio || 1))));
  const half = inst.alpha ? (inst.activeGesture?.overlay ? 1.05 : .66) : HALF, aspect = inst.alpha ? 1 : ASPECT;
  const wr = Math.round(hr * 2 * half * aspect);
  const fh = H * 2 * half, fw = fh * aspect;
  const feetAboveBottom = half - .5*Math.cos(PITCH);
  if(inst.alpha)fy -= H * (inst.alpha.hover / inst.alpha.diameter - .5);
  camera.left=-half*aspect;camera.right=half*aspect;camera.top=half;camera.bottom=-half;camera.updateProjectionMatrix();
  const frameKey = `${raw.frameStamp}:${wr}:${hr}:${state.hologram}`;
  // Program and Preview crop the same actor pose in one animation frame. Reuse
  // those exact rendered pixels only on an explicit, matching zero-delta draw.
  // The frame stamp prevents stale poses surviving a failed or missing render.
  if (raw.reuseFrame === true && dt === 0 && Number.isFinite(raw.frameStamp) &&
      inst.frameCopy && inst.frameKey === frameKey) {
    ctx.drawImage(inst.frameCopy, cx - fw / 2, fy + feetAboveBottom * H - fh, fw, fh);
    return true;
  }
  // turn to face where it walks: toward the viewer is +z (yaw 0), right is yaw +90 degrees, away is 180
  const moving = !!m.moving && Math.hypot(m.vx || 0, m.vy || 0) > 1e-3;
  const target = moving ? Math.atan2(m.vx, m.vy) : (inst.alpha?inst.yaw:0);
  inst.yaw = angleLerp(inst.yaw, target, TURN_RATE * dt);
  inst.group.rotation.y = inst.yaw;
  // walk / idle cross-fade, or a small bob and lean when the file has no clips
  inst.wWalk += ((moving ? 1 : 0) - inst.wWalk) * Math.min(1, BLEND_RATE * dt);
  // A gesture is real rig animation even on bodies without Walk/Idle clips.
  // Advance the mixer independently of the procedural gait branch.
  if (inst.activeGesture) {
    inst.activeGesture.elapsed += dt;
    if (inst.activeGesture.elapsed >= inst.activeGesture.duration) {
      inst.activeGesture.action.stop();
      inst.activeGesture = null;
    }
  }
  const gesturing = !!inst.activeGesture && !inst.activeGesture.overlay;
  if (inst.mixer) {
    if (inst.actions.walk) inst.actions.walk.setEffectiveWeight(gesturing ? 0 : (inst.actions.idle ? inst.wWalk : 1));
    if (inst.actions.idle) inst.actions.idle.setEffectiveWeight(gesturing ? 0 : (inst.actions.walk ? 1 - inst.wWalk : 1));
    if (inst.actions.walk && !inst.actions.idle) inst.actions.walk.paused = !moving;
    inst.mixer.update(dt);
  }
  if (inst.gait) {
    inst.phase += dt * (moving ? 8 : 1.4);
    const swing = Math.sin(inst.phase) * 0.33 * inst.wWalk;
    // Thighs swing in opposition; arms counter-swing at a smaller amplitude.
    const amounts = [swing, -swing, -swing * 0.65, swing * 0.65];
    if (!gesturing) inst.gait.forEach((g, i) => { if (g) g.bone.rotation.x = g.x + amounts[i]; });
    inst.group.position.y = Math.abs(Math.sin(inst.phase)) * 0.012 * inst.wWalk;
    inst.group.rotation.z = 0;
  } else if (inst.mixer && (inst.actions.walk || inst.actions.idle)) {
    inst.group.position.y = 0;
  } else {
    inst.phase += dt * (moving ? 9 : 1.4);
    inst.group.position.y = moving ? Math.abs(Math.sin(inst.phase)) * 0.012 : 0;
    inst.group.rotation.z = moving ? Math.sin(inst.phase) * 0.035 : 0;
  }
  // Subtle performance offsets and emission modulation live on the real GLB.
  // No screen overlay, and never animate the timeline twice for Preview/Program.
  if(inst.alpha){
    inst.actorClock+=dt;
    if(!inst.livingDriver || inst.livingDriver.step(dt,raw.frameStamp,inst.wWalk)) inst.ringDriver?.step(dt,inst.actorCue?.emotion || inst.ringMood,inst.actorCue?.rear_ring,inst.wWalk);
    const p=inst.actorPhysical, target=inst.actorCue?.physical || {brightness:1,tremble:0,bracing:0,orienting:0};
    const k=1-Math.exp(-4*dt);
    for(const name of Object.keys(p))p[name]+=(target[name]-p[name])*k;
    inst.group.position.x=.017*p.tremble*Math.sin(inst.actorClock*27);
    inst.group.position.y+=.023*p.orienting*Math.sin(inst.actorClock*12)-.035*p.bracing;
    inst.group.rotation.z=.045*p.tremble*Math.sin(inst.actorClock*19);
    for(const [material,color] of inst.energyMaterials){
      material.color.copy(color).multiplyScalar(.45+.55*p.brightness);
    }
  }
  // EVO controls expression separately from the speech-owned jaw and locomotion mixer.
  if (inst.alpha && inst.actorCue) {
    inst.actorBlend += (1-inst.actorBlend)*(1-Math.exp(-8*dt));
    inst.group.traverse(mesh => {
      if (!mesh.morphTargetDictionary || !mesh.morphTargetInfluences) return;
      for (const [name,value] of Object.entries(inst.actorCue.weights)) {
        const index=mesh.morphTargetDictionary[name];
        if(Number.isInteger(index))mesh.morphTargetInfluences[index]+=(value-mesh.morphTargetInfluences[index])*inst.actorBlend;
      }
    });
  }
  if (inst.jaw !== null) {
    for (const {mesh, index, rest} of inst.mouth) {
      const weights=mesh.morphTargetInfluences;
      if(!inst.alpha){weights[index]=rest+(1-rest)*inst.jaw;continue;}
      // Speech and emotion are absolute morphs of the same face, not additive
      // displacements. Preserve their blend and prevent overextended geometry.
      const jaw=rest+(1-rest)*inst.jaw;
      const sum=weights.reduce((n,v,i)=>n+(i===index?0:Math.max(0,v)),0);
      const scale=sum>1-jaw?(1-jaw)/sum:1;
      for(let i=0;i<weights.length;i++)if(i!==index)weights[i]*=scale;
      weights[index]=jaw;
    }
  }
  // look
  inst.group.traverse(o => { if (o.isMesh) o.material = state.hologram ? inst.holo : (inst.normalMaterials.get(o) || o.material); });

  renderer.setPixelRatio(1); renderer.setSize(wr, Math.round(hr * 2 * half), false);
  scene.add(inst.group);
  inst.ringDriver?.orient(camera);
  renderer.render(scene, camera);
  scene.remove(inst.group);
  // place the frame so the feet land exactly on (cx, fy)
  if (raw.cacheFrame === true && Number.isFinite(raw.frameStamp)) {
    const copy = inst.frameCopy || (inst.frameCopy = document.createElement('canvas'));
    if (copy.width !== renderer.domElement.width) copy.width = renderer.domElement.width;
    if (copy.height !== renderer.domElement.height) copy.height = renderer.domElement.height;
    const copyContext = copy.getContext('2d');
    copyContext.clearRect(0,0,copy.width,copy.height);
    copyContext.drawImage(renderer.domElement,0,0);
    inst.frameKey = frameKey;
    ctx.drawImage(copy, cx - fw / 2, fy + feetAboveBottom * H - fh, fw, fh);
  } else ctx.drawImage(renderer.domElement, cx - fw / 2, fy + feetAboveBottom * H - fh, fw, fh);
  return true;
}

/* Optional exact rig clip, used by studio cues. No invented gesture: report false if absent.
   Compatible with the walker: nothing changes until this method is explicitly called. */
function playClip(character, pattern) {
  const inst = avatars.get(character);
  if (!inst || !inst.mixer || typeof pattern !== "string" || pattern.length > 80) return false;
  let re;
  try { re = new RegExp(pattern, "i"); } catch (_) { return false; }
  const clip = inst.clipAssets.find(c => re.test(c.name) && !/^(walk|idle|stand)/i.test(c.name));
  if (!clip) return false;
  if (inst.activeGesture) inst.activeGesture.action.stop();
  const action = inst.mixer.clipAction(clip);
  action.reset(); action.setLoop(THREE.LoopOnce, 1); action.clampWhenFinished = true;
  action.setEffectiveWeight(1); action.play();
  inst.activeGesture = {action, elapsed: 0, duration: Math.max(.05, clip.duration), overlay: !!inst.alpha && /^(Wave|Point|Clap|HandshakeOffer)$/.test(clip.name)};
  return true;
}
function setJaw(character, weight) {
  const inst = avatars.get(character);
  if (!inst?.mouth.length || !Number.isFinite(weight)) return false;
  inst.jaw = Math.max(0, Math.min(1, weight));
  return true;
}
function applyActorPerformance(character, packet) {
  const inst=avatars.get(character);
  if(!inst?.alpha || packet?.version!==1 || packet.performer_id!==character || !packet.weights)return false;
  const keys=["happy","laugh","surprised","neutral","sad"];
  const weights={};
  for(const name of keys){
    const v=packet.weights[name];
    if(!Number.isFinite(v)||v<0||v>1)return false;
    weights[name]=v;
  }
  if(Object.values(weights).reduce((a,b)=>a+b,0)>1.001)return false;
  const bounded=(v,fallback)=>Number.isFinite(v)?Math.max(0,Math.min(1,v)):fallback;
  const physical={brightness:bounded(packet.energy?.brightness,1),tremble:bounded(packet.motion?.tremble,0),
    orienting:bounded(packet.motion?.orienting,0),bracing:bounded(packet.motion?.bracing,0)};
  inst.actorCue={weights,physical,emotion:packet.intent?.emotion || packet.expression,rear_ring:packet.rear_ring,semantic_revision:packet.semantic_revision};inst.actorBlend=0;
  const requested=packet.requested_gesture || "none";
  const names={wave:"Wave",point:"Point",clap:"Clap",handshake:"HandshakeOffer"};
  const event=packet.affect_trajectory?.event_id;
  if(requested==="none"){if(inst.activeGesture?.overlay){inst.activeGesture.action.stop();inst.activeGesture=null;}inst.gestureOutcome="none";}
  else if(event && inst.lastGestureEvent===event){inst.gestureOutcome="already_received";}
  else if(names[requested] && playClip(character,"^"+names[requested]+"$")){
    inst.lastGestureEvent=event;
    inst.gestureOutcome=requested==="handshake"?"offer_only":"playing";
  }else inst.gestureOutcome="unsupported";
  return true;
}
function clearActorPerformance(character) {
  const inst=avatars.get(character);if(!inst)return false;
  inst.actorCue=null;inst.actorBlend=0;if(inst.activeGesture?.overlay){inst.activeGesture.action.stop();inst.activeGesture=null;}inst.gestureOutcome="none";return true;
}
function setHologram(on) { state.hologram = !!on; }
function info(character) {
  const i = avatars.get(character); if (!i) return null;
  return { alpha: i.alpha, gestureOutcome: i.gestureOutcome || "none", label: i.label, sourceUrl: i.sourceUrl, clips: i.clips, nativeHeight: i.nativeHeight, meshes: i.meshCount, skinned: i.skinned, tris: i.tris, bones: i.bones, proceduralWalk: !!i.gait, hasJaw: !!i.mouth.length, jaw: i.jaw ?? 0 };
}

window.PubCastGLB = { load, clear, has, draw, playClip, setJaw, applyActorPerformance, clearActorPerformance, setHologram, info, state };
document.dispatchEvent(new Event("pubcast-glb-ready"));
