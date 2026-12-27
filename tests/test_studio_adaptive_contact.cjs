const assert = require("node:assert/strict");
const renderer = require("../static/production25d_renderer.js");

// Capture the prop's world translation from the genuine Studio compositor.
const translations = [];
const context = new Proxy({
  translate(x, y) { translations.push([x, y]); },
  createLinearGradient() { return {addColorStop() {}}; },
}, {get(target, key) { return target[key] ?? (() => {}); }});
const performer = {id: "fitted", position: [.5, .8]};
let seated;
const prop = {
  prop_id: "prp_0123456789", attachment_pose: "seat",
  attachment_performer_id: "fitted", attachment_height_m: .3,
  x: .5, y: .8, size: .1, angle: 0, blocks: [{x: 0, y: 0, z: 0, color: "#998877"}],
};
const state = {performers: [performer], voxelProp: prop, avatarBridge: {
  has() { return true; },
  draw(ctx, id, x, y, height, motion) { seated = motion.seated; return true; },
}};
const stage = {theme: ["#112233", "#223344", "#334455"], furnishings: []};
function drawnAt(x, y) {
  translations.length = 0;
  renderer.renderWorld(context, stage, state, {center: [.5, .5]}, 0);
  return translations.some(([tx, ty]) => Math.abs(tx - x) < 1e-8 && Math.abs(ty - y) < 1e-8);
}
function overlayDrawn() {
  return translations.some(([x, y]) => x > 100 && y > 100);
}
const y = .8 * 720 - .3 * 220 / 1.75;
assert(drawnAt(640, y));
assert.equal(seated, true);
assert.deepEqual(renderer.attachmentContact(state), {prop_id:prop.prop_id,performer:"fitted",seatRequested:true});
performer.moving = true;
assert(drawnAt(640, y));
assert.equal(seated, false);
performer.moving = false;
performer.position[0] = .53;
assert(drawnAt(.53 * 1280, y));
performer.position[0] = .7;
assert(!drawnAt(.7 * 1280, y));
assert(!overlayDrawn());
assert.equal(renderer.attachmentContact(state),null);
assert.equal(seated, false);
performer.position[0] = .5;
assert(drawnAt(640, y));
performer.id = "other";
assert(!drawnAt(640, y));
assert(!overlayDrawn());
assert.equal(renderer.attachmentContact(state),null);
state.performers = [];
assert(!drawnAt(640, y));
assert(!overlayDrawn());
assert.equal(renderer.attachmentContact(state),null);
state.performers=[performer];
performer.id="fitted";
prop.attachment_pose="right_hand";
assert.equal(renderer.attachmentContact(state),null);
state.avatarBridge.hasStudioJoint=(_,joint)=>joint==="right_hand"||joint==="seat";
state.avatarBridge.draw=(_,id,x,y,h,opts)=>{
  assert.equal(opts.contactJoint,prop.attachment_pose);
  opts.drawContact({x:617,y:430,weight:1});
  return true;
};
assert(drawnAt(617,430));
prop.attachment_pose="seat";
assert(drawnAt(617,430+.09*220/1.75));
// Single cube top center projects to (0, -.55), not its bottom edge.
assert(translations.some(([x,y])=>Math.abs(x)<1e-6&&Math.abs(y-.55)<1e-6));
