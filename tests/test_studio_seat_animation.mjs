import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {registerHooks} from "node:module";
import {advanceStudioSeat,projectStudioJoint,studioJoint} from "../static/studio_seat_animation.mjs";

const threeURL = new URL("../static/vendor/three-0.160.0/build/three.module.js", import.meta.url);
registerHooks({resolve(name, context, next) {
  return name === "three" ? {url: threeURL.href, shortCircuit: true} : next(name, context);
}});
const {AnimationMixer,OrthographicCamera} = await import(threeURL);
const {GLTFLoader} = await import("../static/vendor/three-0.160.0/examples/jsm/loaders/GLTFLoader.js");
// Textures are irrelevant to the actual rig animation sampled by this check.
globalThis.self = globalThis;
globalThis.createImageBitmap = async () => ({width: 1, height: 1, close() {}});
const bytes = readFileSync(new URL("../static/world/test_avatars/WalkingGirl.glb", import.meta.url));
const {scene, animations} = await new GLTFLoader().parseAsync(
  bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), "");
const mixer = new AnimationMixer(scene);
const instance = {mixer, clipAssets: animations};
const rig = [];
scene.traverse(node => {if (node.isBone) rig.push(node);});
assert(rig.length > 10);
const neutral = rig.map(bone => bone.quaternion.clone());
for (let i = 0; i < 6; i++) {
  advanceStudioSeat(instance, true, false, 1/30);
  mixer.update(1/30);
}
assert.equal(instance.studioSeat.action.getClip().name, "Sit_Idle");
assert(rig.some((bone, i) => bone.quaternion.angleTo(neutral[i]) > .1));
const camera = new OrthographicCamera(-4,4,4,-4,.01,20);
camera.position.z=5;
camera.updateMatrixWorld();
for(const joint of ["left_hand","right_hand","seat"]){
  const bone=studioJoint(scene,joint);
  assert(bone,joint);
  const point=projectStudioJoint(scene,joint,camera);
  assert(point,joint);
  const world=bone.getWorldPosition(bone.position.clone());
  assert(Math.abs(point.x-world.x/4)<1e-6 && Math.abs(point.y-world.y/4)<1e-6);
}
assert.equal(advanceStudioSeat(instance, true, true, 1/30), 0);
assert.equal(instance.studioSeat.action.isRunning(), false);
assert.equal(advanceStudioSeat({mixer, clipAssets: []}, true, false, .1), 0);
advanceStudioSeat(instance, true, false, .1);
assert.equal(advanceStudioSeat(instance, false, false, .1), 0);
assert.equal(instance.studioSeat.action.isRunning(), false);
