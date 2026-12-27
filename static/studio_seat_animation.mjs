/** Blend a retained seat pose from the loaded rig. Other body controls take priority. */
export function advanceStudioSeat(instance, seated, poseOwnsBody, dt) {
  if (seated && !poseOwnsBody && instance.studioSeat === undefined) {
    const clip = instance.clipAssets.find(candidate =>
      /^sit[ _-]?idle$/i.test(candidate.name.split("|").at(-1)));
    // Use a distinct action so the normal gesture and held-act layers retain their own state.
    instance.studioSeat = clip && instance.mixer
      ? {action: instance.mixer.clipAction(clip.clone()), weight: 0, playing: false}
      : null;
  }
  const seat = instance.studioSeat;
  if (!seat) return 0;
  const desired = seated && !poseOwnsBody;
  if (desired && !seat.playing) {
    seat.action.reset().setEffectiveWeight(0).play();
    seat.playing = true;
  }
  seat.weight = poseOwnsBody ? 0 : desired
    ? Math.min(1, seat.weight + dt * 6)
    : Math.max(0, seat.weight - dt * 6);
  if (seat.playing) {
    seat.action.setEffectiveWeight(seat.weight);
    if (!desired && seat.weight === 0) {
      seat.action.stop();
      seat.playing = false;
    }
  }
  return seat.weight;
}

// Resolve only exact joints. A finger or upper leg is never a hand or pelvis.
const jointMaps = new WeakMap();
export function studioJoint(group, joint) {
  let map = jointMaps.get(group);
  if (!map) {
    map = new Map();
    group.traverse(node => {
      if (!node.isBone) return;
      const name = node.name.toLowerCase().replace(/[^a-z]/g,"").replace(/^mixamorig/,"");
      const key = /^(hips|pelvis)$/.test(name) ? "seat"
        : /^(lefthand|handl|lhand)$/.test(name) ? "left_hand"
        : /^(righthand|handr|rhand)$/.test(name) ? "right_hand" : null;
      if (key && !map.has(key)) map.set(key,node);
    });
    jointMaps.set(group,map);
  }
  return map.get(joint);
}

export function projectStudioJoint(group, joint, camera) {
  const bone = studioJoint(group,joint);
  if (!bone) return null;
  const point = bone.getWorldPosition(bone.position.clone()).project(camera);
  return [point.x,point.y,point.z].every(n=>Number.isFinite(n)&&Math.abs(n)<=1)
    ? {x:point.x,y:point.y} : null;
}

// Mixamo fingers share a palm plane, but the rigs use different local axes.
// Derive flexion from the current pose and undo it before the next mixer step.
const fingerMaps = new WeakMap();
function fingers(hand) {
  if (!fingerMaps.has(hand)) {
    const bones = new Map();
    hand.traverse(node=>{
      const match=node.isBone&&node.name.toLowerCase().match(/hand(index|middle|ring|pinky)([123])$/);
      if(match)bones.set(match[1]+match[2],node);
    });
    fingerMaps.set(hand,bones);
  }
  return fingerMaps.get(hand);
}

export function applyStudioGrip(group,joint,widthRatio) {
  if(!["left_hand","right_hand"].includes(joint))return null;
  const hand=studioJoint(group,joint);
  if(!hand)return null;
  const bones=fingers(hand);
  if(!bones.has("index1")||!bones.has("pinky1"))return null;
  const pos=node=>node.getWorldPosition(node.position.clone());
  const wrist=pos(hand);
  const index=pos(bones.get("index1")).sub(wrist);
  const pinky=pos(bones.get("pinky1")).sub(wrist);
  const normal=index.clone().cross(pinky);
  if(normal.lengthSq()<1e-16)return null;
  normal.normalize().multiplyScalar(joint==="left_hand"?-1:1);
  const reach=index.clone().add(pinky).multiplyScalar(.5);
  const center=wrist.addScaledVector(reach,.85).addScaledVector(normal,reach.length()*.28);
  const axis=reach.clone().cross(normal).normalize();
  const amount=Math.max(0,Math.min(1,(.95-widthRatio)/.7));
  const saved=[];
  const restore=()=>{for(const [bone,q] of saved)bone.quaternion.copy(q);hand.updateMatrixWorld(true);};
  try{
    if(amount>0)for(const name of ["index","middle","ring","pinky"]){
      for(let i=1;i<=3;i++){
        const bone=bones.get(name+i);
        if(!bone)break;
        const q=bone.quaternion.clone();
        saved.push([bone,q]);
        const parent=bone.parent.getWorldQuaternion(q.clone());
        const local=axis.clone().applyQuaternion(parent.invert());
        bone.quaternion.premultiply(q.clone().setFromAxisAngle(local,amount*[0,.42,.68,.35][i]));
        bone.updateMatrixWorld(true);
      }
    }
    return {center,restore};
  }catch(error){restore();throw error;}
}
