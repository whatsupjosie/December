/* Apply tracked limb directions and facial weights to the loaded actor's own rig.
   A joint arrives as [x, y, z, confidence, in_image]. A limb follows the tracker only
   when both of its ends were inside the webcam picture and clear the confidence floor;
   otherwise that limb keeps the avatar's own animation for the frame.

   Directions are turned into the performer's own body frame first, so a performer who
   stands sideways to the webcam and reaches forward makes the avatar reach forward too,
   not out to the side. The avatar keeps facing the audience. */
import { Quaternion, Vector3 } from "three";

const MIN_CONFIDENCE = 0.35;
const seen = joint => joint && joint[4] === 1 && joint[3] >= MIN_CONFIDENCE;
// Turned sideways, MediaPipe often lays the hidden far arm along the visible near one.
// Measured on the Studio's own side-on test pictures: a far arm that was really there
// scored 0.86 and 0.90, the copied one 0.56. Below this the far arm keeps its animation.
const FAR_ARM_CONFIDENCE = 0.75;
const SIDEWAYS = Math.PI / 4;
// Facing within 10 degrees of the webcam counts as facing it; the body-frame turn eases
// in up to 30 degrees, so no limb jumps when someone turns slightly.
const TURN_START = 10 * Math.PI / 180, TURN_FULL = 30 * Math.PI / 180;
const ARM = /^(Clavicle|UpperArm|LowerArm|Hand)_/;

// Which way the performer faces, as a turn about the vertical from facing the webcam.
// The hips are used when seen (they stay square while the arms reach); otherwise the shoulders.
export function facingTurn(joints) {
  for (const [left, right] of [["Thigh_L", "Thigh_R"], ["Clavicle_L", "Clavicle_R"]]) {
    const a = joints[left], b = joints[right];
    if (!seen(a) || !seen(b)) continue;
    const x = a[0] - b[0], z = -(a[2] - b[2]);       // her left minus her right; +z toward the webcam
    if (Math.hypot(x, z) < 1e-4) continue;
    return Math.atan2(-z, x);
  }
  return null;
}

const LIMBS = [
  ["spine01", "spine", "spine02", "spine1", "Pelvis", "Spine_03"],
  ["neck01", "neck", "head", "head", "Spine_03", "Ears"],
  ["upperarm", "arm", "lowerarm", "forearm", "Clavicle", "UpperArm"],
  ["lowerarm", "forearm", "hand", "hand", "UpperArm", "LowerArm"],
  ["thigh", "upleg", "calf", "leg", "Thigh", "Calf"],
  ["calf", "leg", "foot", "foot", "Calf", "Foot"],
  ["foot", "foot", "ball", "toebase", "Foot", "Toe"],
];
const FACE_ALIASES = {
  vis_open_ah: ["jawOpen"],
  vis_open_oo: ["mouthPucker"],
  expr_blink_l: ["eyeBlinkLeft"],
  expr_blink_r: ["eyeBlinkRight"],
  expr_smile: ["mouthSmileLeft", "mouthSmileRight"],
  expr_brow_up: ["browInnerUp", "browOuterUpLeft", "browOuterUpRight"],
  expr_brow_furrow: ["browDownLeft", "browDownRight"],
};

function bindLimb(bones, targets, spec, side = "") {
  const [boneName, mixamo, tipName, mixamoTip, from, to] = spec;
  const suffix = side ? "_" + side[0].toUpperCase() : "";
  const bone = bones.get(boneName + suffix.toLowerCase()) || bones.get(side + mixamo);
  const tip = bones.get(tipName + suffix.toLowerCase()) || bones.get(side + mixamoTip);
  if (!bone || !tip || tip.parent !== bone || tip.position.lengthSq() < 1e-8) return;
  targets.push({ bone, from: from + suffix, to: to + suffix, axis: tip.position.clone().normalize() });
}

function bindMorphs(root) {
  const shapes = [];
  root.traverse(mesh => {
    if (!mesh.morphTargetInfluences) return;
    for (const [name, index] of Object.entries(mesh.morphTargetDictionary || {})) {
      if (!FACE_ALIASES[name] && !/^(jawOpen|mouth|eye|brow)/.test(name)) continue;
      shapes.push({ weights: mesh.morphTargetInfluences, index, names: FACE_ALIASES[name] || [name] });
    }
  });
  return shapes;
}

const direction = new Vector3();
const parentRotation = new Quaternion();
const turn = new Quaternion();
const intoBody = new Quaternion();
const UP = new Vector3(0, 1, 0);

export function bindLivePose(root) {
  const bones = new Map();
  root.traverse(node => {
    if (node.isBone) {
      const name = node.name.toLowerCase().replace(/^mixamorig:?/, "").replace(/_(?=\d)/g, "");
      bones.set(name, node);
    }
  });
  const targets = [];
  for (const spec of LIMBS.slice(0, 2)) bindLimb(bones, targets, spec);
  for (const spec of LIMBS.slice(2)) {
    for (const side of ["left", "right"]) bindLimb(bones, targets, spec, side);
  }
  const shapes = bindMorphs(root);
  let previous = [];
  let facing = null;   // smoothed [cos, sin] of the performer's turn
  return {
    hasBody: targets.length >= 2,
    hasFace: shapes.length > 0,
    apply(frame) {
      if (!frame) return { body: 0, face: 0 };
      let body = 0, face = 0;
      const measured = facingTurn(frame.joints);
      if (measured !== null) {
        const c = Math.cos(measured), s = Math.sin(measured);
        facing = facing ? [facing[0] * 0.6 + c * 0.4, facing[1] * 0.6 + s * 0.4] : [c, s];
      }
      const yaw = facing ? Math.atan2(facing[1], facing[0]) : 0;
      const ease = Math.min(1, Math.max(0, (Math.abs(yaw) - TURN_START) / (TURN_FULL - TURN_START)));
      intoBody.setFromAxisAngle(UP, -yaw * ease);
      // The side turned away from the webcam: her left when her left shoulder is farther.
      const far = Math.abs(yaw) >= SIDEWAYS ? (yaw > 0 ? "_L" : "_R") : null;
      const limbs = {};
      for (const { bone, axis, from, to } of targets) {
        const a = frame.joints[from], b = frame.joints[to] || (to === "Ears" ? frame.joints.Head : undefined);
        if (!seen(a) || !seen(b)) continue;
        if (far && ARM.test(to) && to.endsWith(far) && Math.min(a[3], b[3]) < FAR_ARM_CONFIDENCE) continue;
        direction.set(b[0] - a[0], a[1] - b[1], a[2] - b[2]);
        if (direction.lengthSq() < 1e-8) continue;
        direction.normalize().applyQuaternion(intoBody);
        limbs[from + "->" + to] = direction.toArray().map(v => Math.round(v * 100) / 100);
        bone.parent.getWorldQuaternion(parentRotation).invert();
        direction.normalize().applyQuaternion(parentRotation);
        const before = bone.quaternion.clone();
        turn.setFromUnitVectors(axis.clone().applyQuaternion(before), direction);
        bone.quaternion.premultiply(turn);
        bone.updateWorldMatrix(false, true);
        previous.push(() => bone.quaternion.copy(before));
        body++;
      }
      for (const { weights, index, names } of shapes) {
        const samples = names.map(name => frame.face[name]).filter(Number.isFinite);
        if (!samples.length) continue;
        const before = weights[index];
        const value = samples.reduce((sum, sample) => sum + sample, 0) / samples.length;
        weights[index] = Math.max(0, Math.min(1, value));
        previous.push(() => { weights[index] = before; });
        face++;
      }
      return { body, face, boundSegments: targets.length, turnDegrees: Math.round(yaw * 180 / Math.PI), limbs };
    },
    restore() {
      for (const undo of previous) undo();
      previous = [];
    },
  };
}
