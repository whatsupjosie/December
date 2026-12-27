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
